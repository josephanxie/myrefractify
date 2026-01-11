"""
Add FPS monitoring to overlay
在overlay窗口上显示实时FPS
"""
import time

class FPSMonitor:
    def __init__(self, window_size=30):
        """
        Args:
            window_size: Number of frames to average over
        """
        self.window_size = window_size
        self.frame_times = []
        self.last_frame_time = time.perf_counter()
        self.fps = 0
        
    def update(self):
        """Call this every frame to update FPS"""
        current_time = time.perf_counter()
        frame_time = current_time - self.last_frame_time
        self.last_frame_time = current_time
        
        self.frame_times.append(frame_time)
        if len(self.frame_times) > self.window_size:
            self.frame_times.pop(0)
        
        if len(self.frame_times) > 0:
            avg_frame_time = sum(self.frame_times) / len(self.frame_times)
            self.fps = 1.0 / avg_frame_time if avg_frame_time > 0 else 0
            
        return self.fps
    
    def get_fps(self):
        """Get current FPS"""
        return self.fps
    
    def get_stats(self):
        """Get detailed statistics"""
        if not self.frame_times:
            return {
                'fps': 0,
                'avg_ms': 0,
                'min_ms': 0,
                'max_ms': 0
            }
        
        times_ms = [t * 1000 for t in self.frame_times]
        return {
            'fps': self.fps,
            'avg_ms': sum(times_ms) / len(times_ms),
            'min_ms': min(times_ms),
            'max_ms': max(times_ms)
        }
