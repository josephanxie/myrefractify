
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
logging.basicConfig(filename='refractify_debug_gpu.log', level=logging.DEBUG, 
                    format='%(asctime)s %(levelname)s: %(message)s')

# Try importing CuPy for GPU Acceleration
HAS_GPU = False
try:
    import cupy as cp
    from cupyx.scipy.ndimage import gaussian_filter
    HAS_GPU = True
    logging.info("CuPy imported successfully. GPU Acceleration AVAILABLE.")
except ImportError:
    logging.info("CuPy not found. GPU Acceleration UNAVAILABLE. Falling back to CPU.")
except Exception as e:
    logging.error(f"CuPy import error: {e}")

# Windows API constants
WDA_NONE = 0x00000000
WDA_MONITOR = 0x00000001
WDA_EXCLUDEFROMCAPTURE = 0x00000011

NUM_WORKERS_CPU = 4

class ProcessingWorkerCPU(QObject):
    result_ready = pyqtSignal(int, QImage)
    finished_processing = pyqtSignal(int)
    
    def __init__(self, worker_index):
        super().__init__()
        self.worker_index = worker_index
        self.logic = RefractifyLogic()

    def process_frame(self, frame_id, img_array, config):
        try:
            res_x, res_y, diag, dist, pupil, strength = (
                config['res_x'], config['res_y'], config['diag_inch'], 
                config['dist_cm'], config['pupil_mm'], config['strength']
            )
            blur_b, blur_g = self.logic.calculate_blur_radii(res_x, res_y, diag, dist, pupil)
            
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

            h, w, c = processed.shape
            qImg = QImage(processed.data, w, h, 4 * w, QImage.Format.Format_ARGB32).copy()
            self.result_ready.emit(frame_id, qImg)
        except Exception as e:
            logging.error(f"CPU Worker {self.worker_index} Error: {e}")
        finally:
            self.finished_processing.emit(self.worker_index)

class ProcessingWorkerGPU(QObject):
    result_ready = pyqtSignal(int, QImage)
    finished_processing = pyqtSignal(int)
    
    def __init__(self, worker_index):
        super().__init__()
        self.worker_index = worker_index
        self.logic = RefractifyLogic()

    def process_frame(self, frame_id, img_array, config):
        try:
            res_x, res_y, diag, dist, pupil, strength = (
                config['res_x'], config['res_y'], config['diag_inch'], 
                config['dist_cm'], config['pupil_mm'], config['strength']
            )
            blur_b, blur_g = self.logic.calculate_blur_radii(res_x, res_y, diag, dist, pupil)
            
            # GPU Code
            # 1. Upload to GPU
            img_gpu = cp.asarray(img_array)
            
            # 2. Split (Slice on GPU is fast)
            # img_gpu is (H, W, 4) -> BGRA
            b_gpu = img_gpu[:, :, 0]
            g_gpu = img_gpu[:, :, 1]
            r_gpu = img_gpu[:, :, 2]
            a_gpu = img_gpu[:, :, 3]
            
            # 3. Blur
            if blur_b > 0.1:
                b_gpu = gaussian_filter(b_gpu, sigma=blur_b)
            if blur_g > 0.1:
                g_gpu = gaussian_filter(g_gpu, sigma=blur_g)
                
            # 4. Merge & Blend
            # We can stack them back
            merged_gpu = cp.stack([b_gpu, g_gpu, r_gpu, a_gpu], axis=2)
            
            if strength < 1.0:
                # Weighted add: dst = src1*alpha + src2*beta
                # img_gpu * (1-strength) + merged_gpu * strength
                # CuPy supports element-wise ops
                final_gpu = img_gpu * (1.0 - strength) + merged_gpu * strength
                processed_gpu = final_gpu.astype(cp.uint8)
            else:
                processed_gpu = merged_gpu
                
            # 5. Download to CPU
            processed = cp.asnumpy(processed_gpu)
            
            # 6. QImage
            h, w, c = processed.shape
            # Must ensure data type is uint8 and contiguous
            if processed.dtype != np.uint8:
                processed = processed.astype(np.uint8)
            
            qImg = QImage(processed.data, w, h, 4 * w, QImage.Format.Format_ARGB32).copy()
            self.result_ready.emit(frame_id, qImg)
            
        except Exception as e:
            logging.error(f"GPU Worker {self.worker_index} Error: {e}")
        finally:
            self.finished_processing.emit(self.worker_index)


class RefractifyOverlay(QMainWindow):
    def __init__(self, screen_index=0, target_screen=None):
        super().__init__()
        
        # Decide Mode
        self.use_gpu = HAS_GPU
        self.num_workers = 1 if self.use_gpu else NUM_WORKERS_CPU
        # GPU is usually fast enough with 1 worker pipeline (upload/compute/download).
        # Multiple GPU workers might contend for VRAM or context, but CuPy handles streams.
        # Let's start with 1 GPU worker or 2? 
        # Upload/Download is the bottleneck (PCIe). 
        # Let's try 2 GPU workers to pipeline transfer and compute.
        if self.use_gpu:
            self.num_workers = 2
            
        logging.info(f"Overlay Init. GPU Mode: {self.use_gpu}. Workers: {self.num_workers}")
        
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
        
        for i in range(self.num_workers):
            thread = QThread()
            if self.use_gpu:
                worker = ProcessingWorkerGPU(i)
            else:
                worker = ProcessingWorkerCPU(i)
                
            worker.moveToThread(thread)
            worker.finished_processing.connect(self.worker_finished)
            worker.result_ready.connect(self.handle_frame_result)
            thread.start()
            
            self.threads.append(thread)
            self.workers.append(worker)
            
        self.init_signals()
        
        self.worker_ready = [True] * self.num_workers
        self.next_worker_idx = 0
        self.frame_counter = 0
        self.last_displayed_frame = -1
        
        # Capture Timer
        self.timer = QTimer()
        self.timer.timeout.connect(self.capture_tick)
        self.update_timer_interval()
        self.timer.start()
        
        self.setup_window_ex_style()

    # Signals for up to 4 workers (reused for GPU or CPU)
    sig_w0 = pyqtSignal(int, np.ndarray, dict)
    sig_w1 = pyqtSignal(int, np.ndarray, dict)
    sig_w2 = pyqtSignal(int, np.ndarray, dict)
    sig_w3 = pyqtSignal(int, np.ndarray, dict)
    
    def init_signals(self):
        if self.num_workers >= 1: self.sig_w0.connect(self.workers[0].process_frame)
        if self.num_workers >= 2: self.sig_w1.connect(self.workers[1].process_frame)
        if self.num_workers >= 3: self.sig_w2.connect(self.workers[2].process_frame)
        if self.num_workers >= 4: self.sig_w3.connect(self.workers[3].process_frame)

    def update_timer_interval(self):
        fps_limit = self.current_config['fps_limit']
        interval = int(1000 / max(1, fps_limit))
        if self.timer.interval() != interval:
            self.timer.setInterval(interval)

    def capture_tick(self):
        if self.current_config['strength'] <= 0.01:
            return

        start_idx = self.next_worker_idx
        chosen_worker = -1
        
        for i in range(self.num_workers):
            idx = (start_idx + i) % self.num_workers
            if self.worker_ready[idx]:
                chosen_worker = idx
                break
        
        if chosen_worker == -1:
            return
            
        self.worker_ready[chosen_worker] = False
        self.next_worker_idx = (chosen_worker + 1) % self.num_workers
        
        try:
            sct_img = self.sct.grab(self.monitor)
            img = np.array(sct_img)
            
            self.frame_counter += 1
            fid = self.frame_counter
            
            if chosen_worker == 0: self.sig_w0.emit(fid, img, self.current_config)
            elif chosen_worker == 1: self.sig_w1.emit(fid, img, self.current_config)
            elif chosen_worker == 2: self.sig_w2.emit(fid, img, self.current_config)
            elif chosen_worker == 3: self.sig_w3.emit(fid, img, self.current_config)
            
        except Exception as e:
            logging.error(f"Capture Error: {e}")
            self.worker_ready[chosen_worker] = True

    def worker_finished(self, worker_idx):
        if 0 <= worker_idx < self.num_workers:
            self.worker_ready[worker_idx] = True

    def handle_frame_result(self, frame_id, qImg):
        if frame_id > self.last_displayed_frame:
            self.last_displayed_frame = frame_id
            qImg.setDevicePixelRatio(self.devicePixelRatio())
            self.label.setPixmap(QPixmap.fromImage(qImg))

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
