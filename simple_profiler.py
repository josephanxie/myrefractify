"""
Simple Performance Profiler - No Unicode Issues
"""
import time
import cv2
import numpy as np
import mss
import statistics
from collections import defaultdict
from logic import RefractifyLogic

# Try CuPy
HAS_GPU = False
try:
    import cupy as cp
    from cupyx.scipy.ndimage import gaussian_filter
    HAS_GPU = True
    print("GPU Available: YES")
except:
    print("GPU Available: NO")

timings = defaultdict(list)

def time_step(name):
    """Context manager for timing"""
    class Timer:
        def __enter__(self):
            self.start = time.perf_counter()
            return self
        def __exit__(self, *args):
            elapsed_ms = (time.perf_counter() - self.start) * 1000
            timings[name].append(elapsed_ms)
    return Timer()

# Test CPU
print("\n=== CPU Processing Test (100 frames) ===")
logic = RefractifyLogic()
config = {'res_x': 1920, 'res_y': 1080, 'diag_inch': 24.0, 
          'dist_cm': 50.0, 'pupil_mm': 6.5, 'strength': 1.0}

with mss.mss() as sct:
    monitor = sct.monitors[1]
    for i in range(100):
        if (i+1) % 20 == 0:
            print(f"Progress: {i+1}/100")
        
        with time_step('1.Screen_Capture'):
            sct_img = sct.grab(monitor)
        
        with time_step('2.Array_Convert'):
            img_array = np.array(sct_img)
        
        with time_step('3.Calculate_Blur'):
            blur_b, blur_g = logic.calculate_blur_radii(
                config['res_x'], config['res_y'], config['diag_inch'], 
                config['dist_cm'], config['pupil_mm'])
        
        with time_step('4.Split_Channels'):
            b, g, r, a = cv2.split(img_array)
        
        if blur_b > 0.1:
            with time_step('5.Blur_Blue'):
                k = int(blur_b * 6) | 1
                b = cv2.GaussianBlur(b, (k, k), blur_b)
        
        if blur_g > 0.1:
            with time_step('6.Blur_Green'):
                k = int(blur_g * 6) | 1
                g = cv2.GaussianBlur(g, (k, k), blur_g)
        
        with time_step('7.Merge_Channels'):
            merged = cv2.merge([b, g, r, a])

# GPU Test
if HAS_GPU:
    print("\n=== GPU Processing Test (100 frames) ===")
    try:
        with mss.mss() as sct:
            monitor = sct.monitors[1]
            for i in range(100):
                if (i+1) % 20 == 0:
                    print(f"Progress: {i+1}/100")
                
                with time_step('GPU_1.Capture'):
                    sct_img = sct.grab(monitor)
                
                with time_step('GPU_2.Array'):
                    img_array = np.array(sct_img)
                
                with time_step('GPU_3.Blur_Calc'):
                    blur_b, blur_g = logic.calculate_blur_radii(
                        config['res_x'], config['res_y'], config['diag_inch'],
                        config['dist_cm'], config['pupil_mm'])
                
                with time_step('GPU_4.Upload'):
                    img_gpu = cp.asarray(img_array)
                
                with time_step('GPU_5.Split'):
                    b_gpu = img_gpu[:, :, 0]
                    g_gpu = img_gpu[:, :, 1]
                    r_gpu = img_gpu[:, :, 2]
                    a_gpu = img_gpu[:, :, 3]
                
                if blur_b > 0.1:
                    with time_step('GPU_6.Blur_Blue'):
                        b_gpu = gaussian_filter(b_gpu, sigma=blur_b)
                
                if blur_g > 0.1:
                    with time_step('GPU_7.Blur_Green'):
                        g_gpu = gaussian_filter(g_gpu, sigma=blur_g)
                
                with time_step('GPU_8.Merge'):
                    merged_gpu = cp.stack([b_gpu, g_gpu, r_gpu, a_gpu], axis=2)
                
                with time_step('GPU_9.Download'):
                    processed = cp.asnumpy(merged_gpu)
    except Exception as e:
        print(f"GPU test failed: {e}")
        print("Continuing with CPU results only...")

# Print Results
print("\n" + "="*70)
print("PERFORMANCE RESULTS")
print("="*70)
print(f"{'Step':<30} {'Avg(ms)':<10} {'Min(ms)':<10} {'Max(ms)':<10}")
print("-"*70)

sorted_steps = sorted(timings.keys(), 
                     key=lambda x: statistics.mean(timings[x]), 
                     reverse=True)

for step in sorted_steps:
    data = timings[step]
    avg = statistics.mean(data)
    min_t = min(data)
    max_t = max(data)
    print(f"{step:<30} {avg:>8.2f}   {min_t:>8.2f}   {max_t:>8.2f}")

# Calculate total time
cpu_steps = [k for k in timings.keys() if not k.startswith('GPU_')]
if cpu_steps:
    total_cpu = sum(statistics.mean(timings[k]) for k in cpu_steps)
    print("-"*70)
    print(f"{'CPU TOTAL':<30} {total_cpu:>8.2f}")
    print(f"{'Theoretical FPS':<30} {1000/total_cpu:>8.1f}")

if HAS_GPU:
    gpu_steps = [k for k in timings.keys() if k.startswith('GPU_')]
    if gpu_steps:
        total_gpu = sum(statistics.mean(timings[k]) for k in gpu_steps)
        print(f"{'GPU TOTAL':<30} {total_gpu:>8.2f}")
        print(f"{'Theoretical FPS':<30} {1000/total_gpu:>8.1f}")

print("="*70)
print("\nBOTTLENECK ANALYSIS:")
print("-" * 70)
print("Top 5 slowest steps:")
for i, step in enumerate(sorted_steps[:5], 1):
    avg = statistics.mean(timings[step])
    print(f"  {i}. {step}: {avg:.2f} ms")

print("\n" + "="*70)
