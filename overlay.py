
import sys
import cv2
import numpy as np
import mss
import logging
from PyQt6.QtWidgets import QMainWindow, QApplication, QLabel
from PyQt6.QtCore import Qt, QTimer, QPoint, QThread, pyqtSignal, QObject
from PyQt6.QtGui import QImage, QPixmap, QColor
import win32gui
import win32con
import win32api
import ctypes
from logic import RefractifyLogic

# Setup Logging
logging.basicConfig(filename='refractify_debug_pool.log', level=logging.DEBUG, 
                    format='%(asctime)s %(levelname)s: %(message)s')

# Windows API constants
WDA_NONE = 0x00000000
WDA_MONITOR = 0x00000001
WDA_EXCLUDEFROMCAPTURE = 0x00000011

NUM_WORKERS = 4

class ProcessingWorker(QObject):
    # Signals
    result_ready = pyqtSignal(int, QImage) # frame_id, image
    finished_processing = pyqtSignal(int) # worker_index
    
    def __init__(self, worker_index):
        super().__init__()
        self.worker_index = worker_index
        self.logic = RefractifyLogic()

    def process_frame(self, frame_id, img_array, config):
        try:
            # 2. Process
            res_x = config['res_x']
            res_y = config['res_y']
            diag = config['diag_inch']
            dist = config['dist_cm']
            pupil = config['pupil_mm']
            strength = config['strength']
            
            blur_b, blur_g = self.logic.calculate_blur_radii(res_x, res_y, diag, dist, pupil)
            
            # OpenCV Blur
            b, g, r, a = cv2.split(img_array)
            
            if blur_b > 0.1:
                k = int(blur_b * 6) | 1
                b = cv2.GaussianBlur(b, (k, k), blur_b)
            if blur_g > 0.1:
                k = int(blur_g * 6) | 1
                g = cv2.GaussianBlur(g, (k, k), blur_g)
            
            merged = cv2.merge([b, g, r, a])
            
            if strength < 1.0:
                final = cv2.addWeighted(img_array, 1.0 - strength, merged, strength, 0)
                processed = final
            else:
                processed = merged

            # 3. Convert to QImage
            h, w, c = processed.shape
            qImg = QImage(processed.data, w, h, 4 * w, QImage.Format.Format_ARGB32)
            qImg_copy = qImg.copy() # Deep copy
            
            self.result_ready.emit(frame_id, qImg_copy)
            
        except Exception as e:
            logging.error(f"Worker {self.worker_index} Error: {e}")
        finally:
            self.finished_processing.emit(self.worker_index)

class RefractifyOverlay(QMainWindow):
    request_process_signal = pyqtSignal(int, np.ndarray, dict)
    
    def __init__(self, screen_index=0, target_screen=None):
        super().__init__()
        logging.info(f"Overlay Limit: {NUM_WORKERS} Threads")
        
        self.screen_index = screen_index
        self.sct = mss.mss()
        self.monitor = self.sct.monitors[screen_index + 1]
        
        self.phys_x = self.monitor['left']
        self.phys_y = self.monitor['top']
        self.phys_w = self.monitor['width']
        self.phys_h = self.monitor['height']
        
        self.current_config = {
            'res_x': 1920, 'res_y': 1080,
            'diag_inch': 24, 'dist_cm': 50,
            'pupil_mm': 6.5, 'strength': 0.0,
            'fps_limit': 60
        }

        # Window Setup
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint | Qt.WindowType.Tool | Qt.WindowType.WindowTransparentForInput)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground)
        
        self.label = QLabel(self)
        self.label.setScaledContents(True)
        self.setCentralWidget(self.label)
        self.show()
        
        self.current_scale = 1.0
        self.apply_geometry_scaling()
        
        # Thread Pool Setup
        self.threads = []
        self.workers = []
        self.worker_signals = [] # List of signals to specific workers
        
        # To round-robin, we need specific signals for each worker so they don't ALL grab the task
        # OR we use separate QObjects.
        # Yes, standard QThread pattern: 1 Worker per Thread.
        
        for i in range(NUM_WORKERS):
            thread = QThread()
            worker = ProcessingWorker(i)
            worker.moveToThread(thread)
            
            worker.finished_processing.connect(self.worker_finished)
            worker.result_ready.connect(self.handle_frame_result)
            
            thread.start()
            
            self.threads.append(thread)
            self.workers.append(worker)
            
        self.init_signals()
            
        # We need a way to emit to specific worker.
        # Let's create a list of Bound Signals? No, signals are class attributes.
        # Workaround:
        # We keep it simple. We will use `QMetaObject.invokeMethod` which is thread-safe for Slots if connection type is Queued.
        # But invokeMethod from Python PyQt6 is verbose.
        # Alternative: Just have N signals on THIS class.
        
        self.worker_ready = [True] * NUM_WORKERS
        self.next_worker_idx = 0
        self.frame_counter = 0
        self.last_displayed_frame = -1
        
        # Capture Timer
        self.timer = QTimer()
        self.timer.timeout.connect(self.capture_tick)
        self.update_timer_interval()
        self.timer.start()
        
        self.setup_window_ex_style()

    # Define signals for each worker (static)
    # 4 workers max for now
    sig_w0 = pyqtSignal(int, np.ndarray, dict)
    sig_w1 = pyqtSignal(int, np.ndarray, dict)
    sig_w2 = pyqtSignal(int, np.ndarray, dict)
    sig_w3 = pyqtSignal(int, np.ndarray, dict)
    
    # In init, connect them
    # Override Init to connect signals
    
    def init_signals(self):
        # Called after workers created
        if NUM_WORKERS >= 1: self.sig_w0.connect(self.workers[0].process_frame)
        if NUM_WORKERS >= 2: self.sig_w1.connect(self.workers[1].process_frame)
        if NUM_WORKERS >= 3: self.sig_w2.connect(self.workers[2].process_frame)
        if NUM_WORKERS >= 4: self.sig_w3.connect(self.workers[3].process_frame)

    def update_timer_interval(self):
        fps_limit = self.current_config['fps_limit']
        interval = int(1000 / max(1, fps_limit))
        if self.timer.interval() != interval:
            self.timer.setInterval(interval)

    def capture_tick(self):
        if self.current_config['strength'] <= 0.01:
            return

        # Find next available worker
        # Round robin check
        start_idx = self.next_worker_idx
        chosen_worker = -1
        
        for i in range(NUM_WORKERS):
            idx = (start_idx + i) % NUM_WORKERS
            if self.worker_ready[idx]:
                chosen_worker = idx
                break
        
        if chosen_worker == -1:
            # All busy, drop frame (or queue it? Drop for latency)
            # logging.debug("All workers busy, dropping frame")
            return
            
        self.worker_ready[chosen_worker] = False
        self.next_worker_idx = (chosen_worker + 1) % NUM_WORKERS
        
        try:
            sct_img = self.sct.grab(self.monitor)
            img = np.array(sct_img)
            
            self.frame_counter += 1
            fid = self.frame_counter
            
            # Dispatch
            if chosen_worker == 0: self.sig_w0.emit(fid, img, self.current_config)
            elif chosen_worker == 1: self.sig_w1.emit(fid, img, self.current_config)
            elif chosen_worker == 2: self.sig_w2.emit(fid, img, self.current_config)
            elif chosen_worker == 3: self.sig_w3.emit(fid, img, self.current_config)
            
        except Exception as e:
            logging.error(f"Capture Error: {e}")
            self.worker_ready[chosen_worker] = True # Release on fail

    def worker_finished(self, worker_idx):
        if 0 <= worker_idx < NUM_WORKERS:
            self.worker_ready[worker_idx] = True

    def handle_frame_result(self, frame_id, qImg):
        # Discard old frames
        if frame_id > self.last_displayed_frame:
            self.last_displayed_frame = frame_id
            
            qImg.setDevicePixelRatio(self.devicePixelRatio())
            self.label.setPixmap(QPixmap.fromImage(qImg))
        else:
             pass # logging.debug(f"Dropped out-of-order frame {frame_id}")

    def update_config(self, res_x, res_y, diag_inch, dist_cm, pupil_mm, strength, scale=1.0, fps_limit=60):
        if abs(scale - self.current_scale) > 0.01:
            self.current_scale = scale
            self.apply_geometry_scaling()
            
        if float(strength) <= 0.01:
            self.label.clear()
        
        self.current_config.update({
            'res_x': res_x, 'res_y': res_y,
            'diag_inch': diag_inch, 'dist_cm': dist_cm,
            'pupil_mm': pupil_mm, 'strength': float(strength),
            'fps_limit': fps_limit
        })
        self.update_timer_interval()

    def apply_geometry_scaling(self):
        dpr = self.devicePixelRatio()
        if dpr == 0: dpr = 1.0
        
        log_x = int(self.phys_x / dpr)
        log_y = int(self.phys_y / dpr)
        log_w = int((self.phys_w / dpr) * self.current_scale)
        log_h = int((self.phys_h / dpr) * self.current_scale)
        
        self.move(log_x, log_y)
        self.resize(log_w, log_h)
        self.label.setGeometry(0, 0, log_w, log_h)

    def resizeEvent(self, event):
        self.label.setGeometry(0, 0, self.width(), self.height())
        super().resizeEvent(event)
        
    def setup_window_ex_style(self):
        hwnd = int(self.winId())
        ex_style = win32gui.GetWindowLong(hwnd, win32con.GWL_EXSTYLE)
        win32gui.SetWindowLong(hwnd, win32con.GWL_EXSTYLE, ex_style | win32con.WS_EX_LAYERED | win32con.WS_EX_TRANSPARENT)
        try:
            ctypes.windll.user32.SetWindowDisplayAffinity(hwnd, 0x00000011)
        except:
            pass

    def closeEvent(self, event):
        for t in self.threads:
            t.quit()
        for t in self.threads:
            t.wait()
        super().closeEvent(event)
    
    # Important: Call init_signals in __init__
    # But wait, we define signals as class attribute.
    # self.sig_w0 is valid in __init__.
        
