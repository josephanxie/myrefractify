
import sys
import cv2
import numpy as np
import mss
from PyQt6.QtWidgets import QMainWindow, QApplication, QLabel
from PyQt6.QtCore import Qt, QTimer, QPoint
from PyQt6.QtGui import QImage, QPixmap, QColor
import win32gui
import win32con
import win32api
import ctypes
from logic import RefractifyLogic

# Windows API constants
WDA_NONE = 0x00000000
WDA_MONITOR = 0x00000001
WDA_EXCLUDEFROMCAPTURE = 0x00000011 # This is the magic constant for Windows 10 Vers 2004+

class RefractifyOverlay(QMainWindow):
    def __init__(self, screen_index=0, target_screen=None):
        super().__init__()
        self.logic = RefractifyLogic()
        self.sct = mss.mss()
        self.screen_index = screen_index
        
        # Configuration (Default values, will be updated by Main controller)
        self.config_res_x = 1920
        self.config_res_y = 1080
        self.config_diag_inch = 24
        self.config_dist_cm = 50
        self.config_pupil_mm = 6.5
        self.config_strength = 0.0 # 0.0 to 1.0
        
        # Monitor setup (Capture Source)
        self.monitor = self.sct.monitors[screen_index + 1] # +1 because 0 is "all monitors"
        
        # Physical Geometry from MSS
        self.phys_x = self.monitor['left']
        self.phys_y = self.monitor['top']
        self.phys_w = self.monitor['width']
        self.phys_h = self.monitor['height']
        
        print(f"Overlay {screen_index} Physical Geometry: x={self.phys_x}, y={self.phys_y}, w={self.phys_w}, h={self.phys_h}")

        # Detect Refresh Rate (Simplified for now, default 60 or try to query)
        self.refresh_rate = 60 
        if target_screen:
             self.refresh_rate = target_screen.refreshRate()
        
        # Window Flags
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint |
            Qt.WindowType.WindowStaysOnTopHint |
            Qt.WindowType.Tool |
            Qt.WindowType.WindowTransparentForInput
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground)

        # UI Setup
        self.label = QLabel(self)
        self.label.setScaledContents(True) 
        self.setCentralWidget(self.label)
        
        # Initial Show (Qt tries to place it)
        self.show()
        
        # Apply Geometry with High DPI Logic
        self.current_scale = 1.0
        self.apply_geometry_scaling()

        # Render Timer
        self.is_processing = False
        self.timer = QTimer()
        self.timer.timeout.connect(self.update_frame)
        
        # Interval = 1000 / Hz. 
        # e.g. 60Hz -> 16ms, 144Hz -> 6ms
        interval = int(1000 / max(30, self.refresh_rate))
        self.timer.start(interval)
        
        # Post-Show Window Style Fixes (WinAPI)
        self.setup_window_ex_style()

    def apply_geometry_scaling(self):
        # High DPI Fix:
        # MSS returns Physical Pixels.
        # Qt setGeometry expects Logical Pixels (Physical / DPR).
        
        dpr = self.devicePixelRatio()
        if dpr == 0: dpr = 1.0
        
        print(f"Applying Geometry. Physical: {self.phys_w}x{self.phys_h}, DPR: {dpr}")
        
        # Calculate Logical Geometry
        log_x = int(self.phys_x / dpr)
        log_y = int(self.phys_y / dpr)
        # Use current_scale as a tweak multiplier
        log_w = int((self.phys_w / dpr) * self.current_scale)
        log_h = int((self.phys_h / dpr) * self.current_scale)
        
        self.move(log_x, log_y)
        self.resize(log_w, log_h)
        self.label.setGeometry(0, 0, log_w, log_h)
        print(f"Overlay Resized to Logical: {log_w}x{log_h} (at {log_x},{log_y})")

    def resizeEvent(self, event):
        # ensure label covers window on resize
        self.label.setGeometry(0, 0, self.width(), self.height())
        super().resizeEvent(event)
        
    def setup_window_ex_style(self):
        hwnd = int(self.winId())
        
        # 1. Make Click-Through (Transparent to Input)
        ex_style = win32gui.GetWindowLong(hwnd, win32con.GWL_EXSTYLE)
        win32gui.SetWindowLong(hwnd, win32con.GWL_EXSTYLE, ex_style | win32con.WS_EX_LAYERED | win32con.WS_EX_TRANSPARENT)
        
        # 2. Exclude from Capture (Prevent infinite mirror effect)
        try:
            user32 = ctypes.windll.user32
            # WDA_EXCLUDEFROMCAPTURE = 0x00000011
            user32.SetWindowDisplayAffinity(hwnd, 0x00000011)
            # print("Successfully excluded window from capture.")
        except Exception as e:
            pass # print(f"Failed to set display affinity: {e}")

    def update_config(self, res_x, res_y, diag_inch, dist_cm, pupil_mm, strength, scale=1.0, fps_limit=60):
        self.config_res_x = res_x
        self.config_res_y = res_y
        self.config_diag_inch = diag_inch
        self.config_dist_cm = dist_cm
        self.config_pupil_mm = pupil_mm
        self.config_strength = float(strength)
        
        # Check scaling change
        if not hasattr(self, 'current_scale'):
            self.current_scale = 1.0
            
        if abs(scale - self.current_scale) > 0.01:
            self.current_scale = scale
            self.apply_geometry_scaling()

        # Update FPS Timer
        target_fps = min(fps_limit, self.refresh_rate)
        if target_fps < 1: target_fps = 1
        
        interval = int(1000 / target_fps)
        if self.timer.interval() != interval:
            self.timer.start(interval)
            print(f"Overlay Timer updated to {target_fps} FPS ({interval}ms)")

    def update_frame(self):
        # Latency Control: "Discard Strategy"
        # If we are strictly single-threaded, QTimer won't re-enter.
        # But if we did async work or process events improperly, it might.
        # Just in case, and to make the logic explicit:
        if self.is_processing:
            return # Drop this frame, we are too slow
            
        self.is_processing = True
        
        if self.config_strength <= 0.01:
            self.label.clear()
            self.is_processing = False
            return
            
        # 1. Capture Screen
        # mss grab returns raw bytes BGRA
        try:
            sct_img = self.sct.grab(self.monitor)
            img = np.array(sct_img) 
            # Img is BGRA (Height, Width, 4)
        except Exception as e:
            self.is_processing = False
            print(f"Capture failed: {e}")
            return

        # 2. Process Image
        # Calculate blur radii
        blur_b_rad, blur_g_rad = self.logic.calculate_blur_radii(
            self.config_res_x, self.config_res_y, 
            self.config_diag_inch, self.config_dist_cm, self.config_pupil_mm
        )
        
        sigma_b = blur_b_rad
        sigma_g = blur_g_rad
        
        # Split channels
        # mss gives BGRA. Refractify modifies Blue and Green.
        b, g, r, a = cv2.split(img)
        
        if sigma_b > 0.1:
            # optimize: if kernel is too large, it's slow. Cap?
             ksize_b = int(sigma_b * 6) | 1 # ensure odd
             b = cv2.GaussianBlur(b, (ksize_b, ksize_b), sigma_b)
             
        if sigma_g > 0.1:
             ksize_g = int(sigma_g * 6) | 1
             g = cv2.GaussianBlur(g, (ksize_g, ksize_g), sigma_g)

        # Merge back
        merged = cv2.merge([b, g, r, a])
        
        if self.config_strength < 1.0:
            # Use beta blending for speed if possible
            alpha = 1.0 - self.config_strength
            beta = self.config_strength
            
            final_bgr = cv2.addWeighted(img, alpha, merged, beta, 0)
            img = final_bgr
        else:
            img = merged

        # 3. Convert to QImage
        height, width, channel = img.shape
        bytesPerLine = 4 * width
        
        qImg = QImage(img.data, width, height, bytesPerLine, QImage.Format.Format_ARGB32)
        
        # CRITICAL FIX: Tell Qt this image has High DPI content
        dpr = self.devicePixelRatio()
        qImg.setDevicePixelRatio(dpr)
        
        self.label.setPixmap(QPixmap.fromImage(qImg))
        self.is_processing = False

    def closeEvent(self, event):
        self.timer.stop()
        super().closeEvent(event)
