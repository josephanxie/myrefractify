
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
from fps_monitor import FPSMonitor

# Try importing DXCam for high-speed capture
try:
    import dxcam
    HAS_DXCAM = True
except ImportError:
    HAS_DXCAM = False

# Setup Logging
logging.basicConfig(filename='refractify_debug_gpu.log', level=logging.DEBUG, 
                    format='%(asctime)s %(levelname)s: %(message)s')

# GPU Acceleration - ENABLED (User has installed CUDA)
# Falls back to CPU if CUDA verification fails
HAS_GPU = False
# GPU mode enabled - will verify CUDA functionality on startup
ENABLE_GPU_EXPERIMENTAL = True

if ENABLE_GPU_EXPERIMENTAL:
    try:
        import cupy as cp
        from cupyx.scipy.ndimage import gaussian_filter
        
        # Rigorous test including compilation (nvrtc)
        try:
            # Simple kernel to test NVRTC
            kernel = cp.ElementwiseKernel(
                'float32 x', 'float32 y', 'y = x * x', 'test_kernel')
            x = cp.array([1, 2, 3], dtype=cp.float32)
            y = kernel(x)
            HAS_GPU = True
            logging.info("CuPy & NVRTC VERIFIED. GPU Acceleration AVAILABLE.")
        except Exception as e:
            logging.error(f"CuPy verified failed (NVRTC missing?): {e}. Fallback to CPU.")
            HAS_GPU = False

    except ImportError:
        logging.info("CuPy not found. GPU Acceleration UNAVAILABLE.")
    except Exception as e:
        logging.error(f"CuPy import error: {e}")


# Windows API constants
WDA_NONE = 0x00000000
WDA_MONITOR = 0x00000001
WDA_EXCLUDEFROMCAPTURE = 0x00000011

NUM_WORKERS_CPU = 8  # Increased from 4 for better parallelism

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
            
            # MICRO-OPTIMIZATION: Faster copy using np.array with copy=True
            # This ensures we always get a copy while being faster than .copy()
            result = np.array(img_array, copy=True)
            
            # Apply GaussianBlur directly to channels (no split/merge overhead)
            # OPTIMIZED: Smaller kernel size for speed (4x instead of 6x)
            if blur_b > 0.1:
                k = int(blur_b * 4) | 1  # Reduced from 6 to 4 for speed
                k = min(k, 31)  # Cap kernel size to prevent extreme slowdown
                result[:, :, 0] = cv2.GaussianBlur(result[:, :, 0], (k, k), blur_b)
            
            if blur_g > 0.1:
                k = int(blur_g * 4) | 1  # Reduced from 6 to 4 for speed  
                k = min(k, 31)
                result[:, :, 1] = cv2.GaussianBlur(result[:, :, 1], (k, k), blur_g)
            
            # Blending: result is the blurred version
            # CRITICAL OPTIMIZATION: Only blend if strength < 1.0
            if strength < 1.0:
                # Use cv2.addWeighted (optimized in C++) instead of NumPy
                # dst = src1*alpha + src2*beta + gamma
                processed = cv2.addWeighted(img_array, 1.0 - strength, result, strength, 0)
            else:
                # strength == 1.0: use blurred version directly (no blending needed)
                processed = result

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
        
        # Initialize DXCam if available
        self.dxcam = None
        self.use_dxcam = False
        if HAS_DXCAM:
            try:
                # dxcam uses 0-based index for outputs
                # Output color BGRA matches our pipeline
                self.dxcam = dxcam.create(output_idx=screen_index, output_color="BGRA")
                self.use_dxcam = True
                logging.info(f"Initialized DXCam for screen {screen_index}")
            except Exception as e:
                logging.error(f"Failed to init DXCam for screen {screen_index}: {e}")
                self.use_dxcam = False
        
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
        
        # FPS Monitoring
        self.fps_monitor = FPSMonitor(window_size=60)
        self.fps_log_counter = 0
        
        # DXCam failure tracking for auto-fallback
        self.dxcam_fail_count = 0
        self.dxcam_max_fails = 10  # Switch to MSS after 10 consecutive failures
        
        # Capture Timer
        self.timer = QTimer()
        self.timer.timeout.connect(self.capture_tick)
        self.update_timer_interval()
        self.timer.start()
        
        self.setup_window_ex_style()

    # Signals for up to 8 workers (for high-performance CPU processing)
    sig_w0 = pyqtSignal(int, np.ndarray, dict)
    sig_w1 = pyqtSignal(int, np.ndarray, dict)
    sig_w2 = pyqtSignal(int, np.ndarray, dict)
    sig_w3 = pyqtSignal(int, np.ndarray, dict)
    sig_w4 = pyqtSignal(int, np.ndarray, dict)
    sig_w5 = pyqtSignal(int, np.ndarray, dict)
    sig_w6 = pyqtSignal(int, np.ndarray, dict)
    sig_w7 = pyqtSignal(int, np.ndarray, dict)
    
    def init_signals(self):
        if self.num_workers >= 1: self.sig_w0.connect(self.workers[0].process_frame)
        if self.num_workers >= 2: self.sig_w1.connect(self.workers[1].process_frame)
        if self.num_workers >= 3: self.sig_w2.connect(self.workers[2].process_frame)
        if self.num_workers >= 4: self.sig_w3.connect(self.workers[3].process_frame)
        if self.num_workers >= 5: self.sig_w4.connect(self.workers[4].process_frame)
        if self.num_workers >= 6: self.sig_w5.connect(self.workers[5].process_frame)
        if self.num_workers >= 7: self.sig_w6.connect(self.workers[6].process_frame)
        if self.num_workers >= 8: self.sig_w7.connect(self.workers[7].process_frame)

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
            img = None
            if self.use_dxcam:
                # DXCam capture (returns numpy array directly)
                try:
                    img = self.dxcam.grab()
                    if img is None:
                        # No new frame from DXCam
                        self.dxcam_fail_count += 1
                        if self.dxcam_fail_count >= self.dxcam_max_fails:
                            logging.warning(f"DXCam failed {self.dxcam_fail_count} times. Switching to MSS.")
                            self.use_dxcam = False
                            self.dxcam = None
                        self.worker_ready[chosen_worker] = True
                        return
                    else:
                        # Reset fail counter on success
                        self.dxcam_fail_count = 0
                except Exception as e:
                    # DXCam error, fallback to MSS
                    logging.error(f"DXCam capture error: {e}. Falling back to MSS.")
                    self.use_dxcam = False
                    self.dxcam = None
                    
            if not self.use_dxcam:
                # MSS Capture (Fallback or initial)
                sct_img = self.sct.grab(self.monitor)
                img = np.array(sct_img)
            
            self.frame_counter += 1
            fid = self.frame_counter
            
            if chosen_worker == 0: self.sig_w0.emit(fid, img, self.current_config)
            elif chosen_worker == 1: self.sig_w1.emit(fid, img, self.current_config)
            elif chosen_worker == 2: self.sig_w2.emit(fid, img, self.current_config)
            elif chosen_worker == 3: self.sig_w3.emit(fid, img, self.current_config)
            elif chosen_worker == 4: self.sig_w4.emit(fid, img, self.current_config)
            elif chosen_worker == 5: self.sig_w5.emit(fid, img, self.current_config)
            elif chosen_worker == 6: self.sig_w6.emit(fid, img, self.current_config)
            elif chosen_worker == 7: self.sig_w7.emit(fid, img, self.current_config)
            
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
            
            # Update FPS monitoring
            fps = self.fps_monitor.update()
            self.fps_log_counter += 1
            
            # Log FPS every 5 seconds (~300 frames at 60fps, ~150 at 30fps)
            if self.fps_log_counter >= 150:
                stats = self.fps_monitor.get_stats()
                logging.info(f"Screen {self.screen_index} - FPS: {fps:.1f} | "
                           f"Avg: {stats['avg_ms']:.1f}ms | "
                           f"Min/Max: {stats['min_ms']:.1f}/{stats['max_ms']:.1f}ms")
                self.fps_log_counter = 0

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
