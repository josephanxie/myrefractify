
import sys
import ctypes
# Fix High DPI Scaling issues (Standard Windows DPI workaround)
# Try Per-Monitor V2 (2) first, then falls back
try:
    ctypes.windll.shcore.SetProcessDpiAwareness(2) # Per Monitor v2
except Exception:
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1) # System Aware
    except Exception:
        ctypes.windll.user32.SetProcessDPIAware()

from PyQt6.QtWidgets import QApplication
from PyQt6.QtGui import QScreen

from gui import RefractifyConfig
from overlay import RefractifyOverlay

class RefractifyController:
    def __init__(self):
        self.overlays = [] # List of overlay windows
        self.config_window = RefractifyConfig(self)
        self.config_window.show()
        
        # Cache text settings
        self.last_res_x = 1920 # Default, will be ignored by overlay auto-detect
        self.last_res_y = 1080
        self.last_diag = 24.0
        self.last_dist = 50.0
        self.last_pupil = 6.5
        self.last_strength = 0.0
        self.last_scale = 1.0
        self.last_fps = 60

    def start_overlay(self):
        if not self.overlays:
            # Detect monitors using MSS
            import mss
            with mss.mss() as sct:
                # sct.monitors[0] is 'All', [1...] are individual
                # MSS monitors are dicts: {'left': x, 'top': y, 'width': w, 'height': h}
                mss_monitors = sct.monitors[1:]
                
            qt_screens = QApplication.screens()
            
            print(f"Detected {len(mss_monitors)} MSS monitors and {len(qt_screens)} Qt screens.")
            
            # We iterate MSS monitors (because they drive the Capture Logic)
            # And try to find the matching Qt Screen (to drive the Display Logic)
            for i, m_info in enumerate(mss_monitors):
                # Find matching QScreen by (x,y)
                # Allow small tolerance
                target_screen = None
                mx, my = m_info['left'], m_info['top']
                
                for qscr in qt_screens:
                    geo = qscr.geometry()
                    # Check distance
                    dist = abs(geo.x() - mx) + abs(geo.y() - my)
                    if dist < 50: # Tolerance
                        target_screen = qscr
                        break
                
                if target_screen:
                    print(f"Matched MSS Monitor {i} to Qt Screen {target_screen.name()}")
                    # Pass both the MSS index (for capture) and QScreen (for native fullscreen)
                    ov = RefractifyOverlay(screen_index=i, target_screen=target_screen)
                    self.overlays.append(ov)
                else:
                    print(f"Warning: Could not match MSS Monitor {i} at {mx},{my} to a Qt Screen. Using geometry fallback.")
                    # Fallback to old geometry method
                    ov = RefractifyOverlay(screen_index=i, target_screen=None)
                    self.overlays.append(ov)
            
            # Sync config to all
            self.update_config(self.last_diag, self.last_dist, self.last_pupil, self.last_strength, self.last_scale, self.last_fps)
            
    def stop_overlay(self):
        for ov in self.overlays:
            ov.close()
        self.overlays = []

    def update_config(self, diag, dist, pupil, strength, scale=1.0, fps_limit=60):
        self.last_diag = diag
        self.last_dist = dist
        self.last_pupil = pupil
        self.last_strength = strength
        self.last_scale = scale
        self.last_fps = fps_limit
        
        for ov in self.overlays:
            # Get screen resolution from the overlay's monitor info
            monitor = ov.monitor
            res_x = monitor['width']
            res_y = monitor['height']
            
            # Note: diag_inch is currently global. 
            # In a perfect world, we'd detect physical size per monitor.
            # For now, we apply the user's setting to all (assuming same model or close enough)
            
            ov.update_config(res_x, res_y, diag, dist, pupil, strength, scale, fps_limit)


def main():
    app = QApplication(sys.argv)
    controller = RefractifyController()
    sys.exit(app.exec())

if __name__ == "__main__":
    main()
