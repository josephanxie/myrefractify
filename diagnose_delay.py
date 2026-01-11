"""
Real-time performance diagnosis
找出每个步骤的实际耗时
"""
import time
import cv2
import numpy as np
import dxcam
from logic import RefractifyLogic
from PyQt6.QtGui import QImage

# Test configuration
config = {'res_x': 1920, 'res_y': 1080, 'diag_inch': 24.0,
          'dist_cm': 50.0, 'pupil_mm': 6.5, 'strength': 1.0}

print("Initializing DXCam...")
camera = dxcam.create(output_idx=0, output_color="BGRA")
logic = RefractifyLogic()

# Calculate blur once
blur_b, blur_g = logic.calculate_blur_radii(
    config['res_x'], config['res_y'], config['diag_inch'],
    config['dist_cm'], config['pupil_mm'])

print(f"Blur: B={blur_b:.2f}, G={blur_g:.2f}\n")

print("Testing 20 complete cycles...")
times = {
    'capture': [],
    'copy': [],
    'blur_b': [],
    'blur_g': [],
    'blend': [],
    'qimage': [],
    'total': []
}

for i in range(20):
    t_start = time.perf_counter()
    
    # 1. Capture
    t1 = time.perf_counter()
    img_array = camera.grab()
    t2 = time.perf_counter()
    times['capture'].append((t2 - t1) * 1000)
    
    if img_array is None:
        print(f"Frame {i}: Capture returned None!")
        continue
    
    # 2. Copy
    t1 = time.perf_counter()
    result = img_array.copy()
    t2 = time.perf_counter()
    times['copy'].append((t2 - t1) * 1000)
    
    # 3. Blur Blue
    if blur_b > 0.1:
        t1 = time.perf_counter()
        k = int(blur_b * 6) | 1
        result[:, :, 0] = cv2.GaussianBlur(result[:, :, 0], (k, k), blur_b)
        t2 = time.perf_counter()
        times['blur_b'].append((t2 - t1) * 1000)
    
    # 4. Blur Green
    if blur_g > 0.1:
        t1 = time.perf_counter()
        k = int(blur_g * 6) | 1
        result[:, :, 1] = cv2.GaussianBlur(result[:, :, 1], (k, k), blur_g)
        t2 = time.perf_counter()
        times['blur_g'].append((t2 - t1) * 1000)
    
    # 5. Blend (only if strength < 1.0)
    if config['strength'] < 1.0:
        t1 = time.perf_counter()
        processed = cv2.addWeighted(img_array, 1.0 - config['strength'], result, config['strength'], 0)
        t2 = time.perf_counter()
        times['blend'].append((t2 - t1) * 1000)
    else:
        # No blend needed when strength = 1.0
        processed = result
        times['blend'].append(0.0)
    
    # 6. QImage creation
    t1 = time.perf_counter()
    h, w, c = processed.shape
    qImg = QImage(processed.data, w, h, 4 * w, QImage.Format.Format_ARGB32).copy()
    t2 = time.perf_counter()
    times['qimage'].append((t2 - t1) * 1000)
    
    t_end = time.perf_counter()
    times['total'].append((t_end - t_start) * 1000)
    
    if (i + 1) % 5 == 0:
        print(f"{i+1}/20 completed")

print("\n" + "="*60)
print("PERFORMANCE BREAKDOWN")
print("="*60)

def avg(lst):
    return sum(lst) / len(lst) if lst else 0

print(f"{'Step':<20} {'Avg (ms)':<12} {'Min (ms)':<12} {'Max (ms)':<12}")
print("-"*60)

for key in ['capture', 'copy', 'blur_b', 'blur_g', 'blend', 'qimage', 'total']:
    data = times[key]
    if data:
        print(f"{key:<20} {avg(data):>10.2f}   {min(data):>10.2f}   {max(data):>10.2f}")

total_avg = avg(times['total'])
print("="*60)
print(f"Total Average: {total_avg:.2f}ms")
print(f"Theoretical FPS: {1000/total_avg:.1f}")
print("="*60)

# Find the bottleneck
bottlenecks = [(key, avg(times[key])) for key in ['capture', 'copy', 'blur_b', 'blur_g', 'blend', 'qimage'] if times[key]]
bottlenecks.sort(key=lambda x: x[1], reverse=True)

print("\nBottlenecks (sorted by time):")
for i, (step, time_ms) in enumerate(bottlenecks, 1):
    pct = (time_ms / total_avg) * 100
    print(f"  {i}. {step}: {time_ms:.2f}ms ({pct:.1f}%)")
