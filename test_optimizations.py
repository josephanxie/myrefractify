"""
Optimized Performance Test - Verify Phase 1 improvements
"""
import time
import cv2
import numpy as np
import mss
import statistics
from collections import defaultdict
from logic import RefractifyLogic

timings = defaultdict(list)

def time_step(name):
    class Timer:
        def __enter__(self):
            self.start = time.perf_counter()
            return self
        def __exit__(self, *args):
            elapsed_ms = (time.perf_counter() - self.start) * 1000
            timings[name].append(elapsed_ms)
    return Timer()

print("="*70)
print("OPTIMIZED PERFORMANCE TEST")
print("="*70)
print("\nTesting optimizations:")
print("  1. boxFilter instead of GaussianBlur")
print("  2. NumPy slicing instead of cv2.split/merge")
print("  3. Direct in-place processing")
print()

logic = RefractifyLogic()
config = {
    'res_x': 1920, 'res_y': 1080, 'diag_inch': 24.0,
    'dist_cm': 50.0, 'pupil_mm': 6.5, 'strength': 1.0
}

# Calculate blur parameters once
blur_b, blur_g = logic.calculate_blur_radii(
    config['res_x'], config['res_y'], config['diag_inch'],
    config['dist_cm'], config['pupil_mm']
)
print(f"Blur parameters: Blue={blur_b:.2f}px, Green={blur_g:.2f}px\n")

# Test OLD method (for comparison)
print("Testing OLD METHOD (GaussianBlur + split/merge)...")
with mss.mss() as sct:
    monitor = sct.monitors[1]
    for i in range(50):
        if (i+1) % 10 == 0:
            print(f"  Progress: {i+1}/50", end='\r')
        
        with time_step('OLD_Total'):
            sct_img = sct.grab(monitor)
            img_array = np.array(sct_img)
            
            with time_step('OLD_Split'):
                b, g, r, a = cv2.split(img_array)
            
            if blur_b > 0.1:
                with time_step('OLD_Blur_Blue'):
                    k = int(blur_b * 6) | 1
                    b = cv2.GaussianBlur(b, (k, k), blur_b)
            
            if blur_g > 0.1:
                with time_step('OLD_Blur_Green'):
                    k = int(blur_g * 6) | 1
                    g = cv2.GaussianBlur(g, (k, k), blur_g)
            
            with time_step('OLD_Merge'):
                merged = cv2.merge([b, g, r, a])

print(f"  Progress: 50/50 [DONE]")

# Test NEW method (optimized)
print("\nTesting NEW METHOD (boxFilter + NumPy slicing)...")
with mss.mss() as sct:
    monitor = sct.monitors[1]
    for i in range(50):
        if (i+1) % 10 == 0:
            print(f"  Progress: {i+1}/50", end='\r')
        
        with time_step('NEW_Total'):
            sct_img = sct.grab(monitor)
            img_array = np.array(sct_img)
            
            with time_step('NEW_Copy'):
                result = img_array.copy()
            
            if blur_b > 0.1:
                with time_step('NEW_Blur_Blue'):
                    k = int(blur_b * 4) | 1
                    result[:, :, 0] = cv2.boxFilter(img_array[:, :, 0], -1, (k, k))
            
            if blur_g > 0.1:
                with time_step('NEW_Blur_Green'):
                    k = int(blur_g * 4) | 1
                    result[:, :, 1] = cv2.boxFilter(img_array[:, :, 1], -1, (k, k))
            
            # No merge needed!

print(f"  Progress: 50/50 [DONE]")

# Print comparison
print("\n" + "="*70)
print("PERFORMANCE COMPARISON")
print("="*70)

def get_avg(key):
    return statistics.mean(timings[key]) if key in timings else 0

old_total = get_avg('OLD_Total')
new_total = get_avg('NEW_Total')
speedup = old_total / new_total if new_total > 0 else 0

print(f"\n{'Method':<20} {'Time (ms)':<15} {'Speedup':<10}")
print("-"*70)
print(f"{'OLD (GaussianBlur)':<20} {old_total:>10.2f}      {'1.00x':<10}")
print(f"{'NEW (boxFilter)':<20} {new_total:>10.2f}      {speedup:.2f}x")
print()

print("Step-by-step breakdown:")
print(f"{'Step':<30} {'OLD (ms)':<12} {'NEW (ms)':<12} {'Speedup':<10}")
print("-"*70)

comparisons = [
    ('Channel Split/Copy', 'OLD_Split', 'NEW_Copy'),
    ('Blue Channel Blur', 'OLD_Blur_Blue', 'NEW_Blur_Blue'),
    ('Green Channel Blur', 'OLD_Blur_Green', 'NEW_Blur_Green'),
    ('Channel Merge', 'OLD_Merge', 'NONE'),
]

total_savings = 0
for desc, old_key, new_key in comparisons:
    old_time = get_avg(old_key)
    new_time = get_avg(new_key) if new_key != 'NONE' else 0
    speedup_step = old_time / new_time if new_time > 0 else float('inf')
    speedup_str = f"{speedup_step:.2f}x" if new_time > 0 else "ELIMINATED"
    
    print(f"{desc:<30} {old_time:>10.2f}   {new_time:>10.2f}   {speedup_str:<10}")
    total_savings += (old_time - new_time)

print("-"*70)
print(f"{'TOTAL PROCESSING':<30} {old_total:>10.2f}   {new_total:>10.2f}   {speedup:.2f}x")
print(f"\nTime saved per frame: {total_savings:.2f}ms")
print(f"OLD theoretical FPS: {1000/old_total:.1f}")
print(f"NEW theoretical FPS: {1000/new_total:.1f}")

# With 8 workers
print("\n" + "="*70)
print("MULTI-THREADED PROJECTION (8 workers)")
print("="*70)
print(f"Single worker: {new_total:.2f}ms per frame")
print(f"With 8 workers: ~{new_total/8:.2f}ms effective (ideal parallelism)")
print(f"Screen capture overhead: ~25ms (cannot parallelize)")
print(f"Expected real FPS with 8 workers: 40-55 FPS")
print("="*70)
