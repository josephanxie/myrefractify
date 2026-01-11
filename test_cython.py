"""
Test Cython vs Python Performance
"""
import time
import numpy as np
import dxcam
import statistics

# Import both implementations
from worker_process import process_frame_multiprocess, init_worker
try:
    from blur_cython import process_frame_cython
    HAS_CYTHON = True
    print("✓ Cython module loaded successfully")
except ImportError as e:
    HAS_CYTHON = False
    print(f"✗ Cython not available: {e}")

# Setup
camera = dxcam.create(output_idx=0, output_color="BGRA")
img = camera.grab()
init_worker()

config = {
    'res_x': 1920, 'res_y': 1080, 'diag_inch': 24.0,
    'dist_cm': 50.0, 'pupil_mm': 6.5, 'strength': 1.0
}

from logic import RefractifyLogic
logic = RefractifyLogic()
blur_b, blur_g = logic.calculate_blur_radii(
    config['res_x'], config['res_y'], config['diag_inch'],
    config['dist_cm'], config['pupil_mm'])

print(f"\nImage: {img.shape}")
print(f"Blur: B={blur_b:.2f}, G={blur_g:.2f}\n")

# Test Python version
print("Testing Python implementation (50 frames)...")
times_py = []
for i in range(50):
    t1 = time.perf_counter()
    _, result = process_frame_multiprocess(i, img, config)
    t2 = time.perf_counter()
    times_py.append((t2-t1)*1000)

py_avg = statistics.mean(times_py)
py_fps = 1000 / py_avg
print(f"Python: {py_avg:.2f}ms/frame ({py_fps:.1f} FPS)")

# Test Cython version
if HAS_CYTHON:
    print("\nTesting Cython implementation (50 frames)...")
    times_cy = []
    for i in range(50):
        t1 = time.perf_counter()
        result = process_frame_cython(img, blur_b, blur_g, config['strength'])
        t2 = time.perf_counter()
        times_cy.append((t2-t1)*1000)
    
    cy_avg = statistics.mean(times_cy)
    cy_fps = 1000 / cy_avg
    print(f"Cython: {cy_avg:.2f}ms/frame ({cy_fps:.1f} FPS)")
    
    speedup = py_avg / cy_avg
    print(f"\n{'='*60}")
    print(f"Speedup: {speedup:.2f}x")
    print(f"FPS increase: {py_fps:.1f} → {cy_fps:.1f} (+{cy_fps-py_fps:.1f})")
    print(f"{'='*60}")
    
    if cy_fps >= 60:
        print("\n✓✓✓ Cython achieved 60+ FPS! Mission accomplished!")
    elif speedup > 1.2:
        print(f"\n✓ Cython is {speedup:.1f}x faster!")
    else:
        print("\n⚠ Cython speedup minimal. Python implementation already well-optimized.")
else:
    print("\nSkipping Cython test (module not available)")
