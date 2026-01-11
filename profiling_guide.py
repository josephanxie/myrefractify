"""
Real-world performance profiling
Add detailed timing to understand the 31.6 FPS bottleneck
"""
import time
import logging

# Add this class to overlay.py for detailed profiling
class DetailedProfiler:
    def __init__(self):
        self.times = {
            'capture': [],
            'signal_emit': [],
            'total_tick': []
        }
        self.last_log = time.time()
        
    def log(self, name, duration_ms):
        if name not in self.times:
            self.times[name] = []
        self.times[name].append(duration_ms)
        
        # Log every 5 seconds
        if time.time() - self.last_log > 5:
            self.print_stats()
            self.last_log = time.time()
    
    def print_stats(self):
        import statistics
        logging.info("=== Detailed Performance Stats ===")
        for name, data in self.times.items():
            if data:
                avg = statistics.mean(data)
                logging.info(f"{name}: avg={avg:.2f}ms, min={min(data):.2f}ms, max={max(data):.2f}ms")
        self.times.clear()


# Modification to capture_tick():
# Add timing instrumentation
def capture_tick_profiled(self):
    tick_start = time.perf_counter()
    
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
        # All workers busy - this is a sign of bottleneck
        if not hasattr(self, 'busy_count'):
            self.busy_count = 0
        self.busy_count += 1
        if self.busy_count % 100 == 0:
            logging.warning(f"All workers busy {self.busy_count} times")
        return
        
    self.worker_ready[chosen_worker] = False
    self.next_worker_idx = (chosen_worker + 1) % self.num_workers
    
    try:
        # DXCam capture timing
        capture_start = time.perf_counter()
        img = None
        if self.use_dxcam:
            try:
                img = self.dxcam.grab()
                if img is None:
                    self.dxcam_fail_count += 1
                    if self.dxcam_fail_count >= self.dxcam_max_fails:
                        logging.warning(f"DXCam failed {self.dxcam_fail_count} times. Switching to MSS.")
                        self.use_dxcam = False
                        self.dxcam = None
                    self.worker_ready[chosen_worker] = True
                    return
                else:
                    self.dxcam_fail_count = 0
            except Exception as e:
                logging.error(f"DXCam capture error: {e}. Falling back to MSS.")
                self.use_dxcam = False
                self.dxcam = None
                
        if not self.use_dxcam:
            sct_img = self.sct.grab(self.monitor)
            img = np.array(sct_img)
        
        capture_time = (time.perf_counter() - capture_start) * 1000
        self.profiler.log('capture', capture_time)
        
        self.frame_counter += 1
        fid = self.frame_counter
        
        # Signal emit timing
        signal_start = time.perf_counter()
        if chosen_worker == 0: self.sig_w0.emit(fid, img, self.current_config)
        elif chosen_worker == 1: self.sig_w1.emit(fid, img, self.current_config)
        # ... etc
        
        signal_time = (time.perf_counter() - signal_start) * 1000
        self.profiler.log('signal_emit', signal_time)
        
    except Exception as e:
        logging.error(f"Capture Error: {e}")
        self.worker_ready[chosen_worker] = True
    
    tick_time = (time.perf_counter() - tick_start) * 1000
    self.profiler.log('total_tick', tick_time)

print("Summary:")
print("- Add DetailedProfiler class to overlay.py")
print("- Add profiler = DetailedProfiler() to __init__")
print("- Instrument capture_tick with timing")
print("- Check logs for 'All workers busy' warnings")
print("- This will reveal if:")
print("  1. DXCam is slow")
print("  2. Signal emission is slow")
print("  3. Workers can't keep up")
