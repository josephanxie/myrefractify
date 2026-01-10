
import sys
import cv2
import numpy as np
import mss
from PyQt6.QtWidgets import QMainWindow, QApplication, QLabel
from PyQt6.QtCore import Qt, QTimer, QPoint, QThread, pyqtSignal, QObject
from PyQt6.QtGui import QImage, QPixmap, QColor
import win32gui
import win32con
import win32api
import ctypes
from logic import RefractifyLogic

# Windows API constants
WDA_NONE = 0x00000000
WDA_MONITOR = 0x00000001
WDA_EXCLUDEFROMCAPTURE = 0x00000011

class CaptureWorker(QObject):
    # Signal to send processed frame back to Main Thread
    frame_ready = pyqtSignal(QImage)
    
    def __init__(self, monitor_index, initial_config):
        super().__init__()
        self.monitor_index = monitor_index
        # Deep copy config to ensure thread safety
        self.config = initial_config.copy()
        self.running = True
        self.logic = RefractifyLogic()
        self.sct = mss.mss()
        self.monitor = self.sct.monitors[monitor_index + 1]

    def update_config(self, new_config):
        # Called from Main Thread via Signal (usually) or direct if careful
        # Since this is a simple dict replace, atomic enough for Python
        self.config = new_config

    def process_loop(self):
        # We can use a while loop with QThread.msleep or a QTimer within the QThread.
        # A while loop is clearer for a dedicated worker.
        while self.running:
            # Throttle logic
            fps_limit = self.config.get('fps_limit', 60)
            target_interval = 1.0 / max(1, fps_limit)
            
            # Start timer
            start_time = cv2.getTickCount()
            
            if self.config['strength'] <= 0.01:
                # If effect is off, we can sleep longer or send empty/transparent
                # For overlay, best to just send nothing or clear?
                # The main thread handles clear if strength is 0. 
                # We just verify here to save CPU.
                QThread.msleep(100)
                continue

            try:
                # 1. Capture
                sct_img = self.sct.grab(self.monitor)
                img = np.array(sct_img) 
                
                # 2. Process
                res_x = self.config['res_x']
                res_y = self.config['res_y']
                diag = self.config['diag_inch']
                dist = self.config['dist_cm']
                pupil = self.config['pupil_mm']
                strength = self.config['strength']
                
                blur_b, blur_g = self.logic.calculate_blur_radii(res_x, res_y, diag, dist, pupil)
                
                # OpenCV Blur
                b, g, r, a = cv2.split(img)
                if blur_b > 0.1:
                    k = int(blur_b * 6) | 1
                    b = cv2.GaussianBlur(b, (k, k), blur_b)
                if blur_g > 0.1:
                    k = int(blur_g * 6) | 1
                    g = cv2.GaussianBlur(g, (k, k), blur_g)
                
                merged = cv2.merge([b, g, r, a])
                
                if strength < 1.0:
                    final = cv2.addWeighted(img, 1.0 - strength, merged, strength, 0)
                    img = final
                else:
                    img = merged

                # 3. Convert to QImage
                h, w, c = img.shape
                qImg = QImage(img.data, w, h, 4 * w, QImage.Format.Format_ARGB32)
                # Need distinct copy because numpy array might be reused/GC'd? 
                # QImage(data...) shares buffer. 
                # .copy() creates deep copy safe to send across threads.
                qImg_copy = qImg.copy()
                
                # Device Pixel Ratio is handled in Main Thread display (setPixmap)
                # OR we can set it here if we pass DPR config.
                # Usually best to set it on receive.
                
                self.frame_ready.emit(qImg_copy)

            except Exception as e:
                print(f"Worker Error: {e}")

            # Smart Sleep for FPS Cap
            end_time = cv2.getTickCount()
            elapsed_sec = (end_time - start_time) / cv2.getTickFrequency()
            sleep_sec = target_interval - elapsed_sec
            
            if sleep_sec > 0:
                QThread.msleep(int(sleep_sec * 1000))
    
    def stop(self):
        self.running = False


class RefractifyOverlay(QMainWindow):
    # Internal signal to safely pass config to worker
    update_worker_config_signal = pyqtSignal(dict)
    
    def __init__(self, screen_index=0, target_screen=None):
        super().__init__()
        self.screen_index = screen_index
        self.sct = mss.mss()
        self.monitor = self.sct.monitors[screen_index + 1]
        
        # Initial Geometry Setup
        self.phys_x = self.monitor['left']
        self.phys_y = self.monitor['top']
        self.phys_w = self.monitor['width']
        self.phys_h = self.monitor['height']
        
        # Init Config Dictionary
        self.worker_config = {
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
        
        # High DPI Geometry
        self.current_scale = 1.0
        self.apply_geometry_scaling()
        
        # Thread Setup
        self.thread = QThread()
        self.worker = CaptureWorker(screen_index, self.worker_config)
        self.worker.moveToThread(self.thread)
        
        self.thread.started.connect(self.worker.process_loop)
        self.worker.frame_ready.connect(self.handle_frame)
        self.update_worker_config_signal.connect(self.worker.update_config)
        
        # Start Thread
        self.thread.start()
        
        self.setup_window_ex_style()

    def handle_frame(self, qImg):
        # Update device Pixel Ratio on the received image
        # Because DPR belongs to the window context which is in Main Thread
        qImg.setDevicePixelRatio(self.devicePixelRatio())
        self.label.setPixmap(QPixmap.fromImage(qImg))

    def update_config(self, res_x, res_y, diag_inch, dist_cm, pupil_mm, strength, scale=1.0, fps_limit=60):
        # Main Thread Config Update
        
        # Geometry check
        if abs(scale - self.current_scale) > 0.01:
            self.current_scale = scale
            self.apply_geometry_scaling()
            
        # Clear label if disabled (save drawing cost)
        if float(strength) <= 0.01:
            self.label.clear()
        
        # Update Worker Config
        new_conf = {
            'res_x': res_x, 'res_y': res_y,
            'diag_inch': diag_inch, 'dist_cm': dist_cm,
            'pupil_mm': pupil_mm, 'strength': float(strength),
            'fps_limit': fps_limit
        }
        self.update_worker_config_signal.emit(new_conf)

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
        self.worker.stop()
        self.thread.quit()
        self.thread.wait()
        super().closeEvent(event)
