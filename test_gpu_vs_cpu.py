"""
GPU vs CPU Performance Test
Direct comparison of GPU and CPU processing speeds
"""
import time
import numpy as np
import cv2
import dxcam
from logic import RefractifyLogic

# Try GPU
try:
    import cupy as cp
    from cupyx.scipy.ndimage import gaussian_filter as gpu_gaussian
    HAS_GPU = True
    print("GPU (CuPy) Available: YES")
    print(f"CUDA Device: {cp.cuda.Device()}")
except Exception as e:
    HAS_GPU = False
    print(f"GPU Available: NO ({e})")

# Setup
camera = dxcam.create(output_idx=0, output_color="BGRA")
img = camera.grab()
logic = RefractifyLogic()

config = {'res_x': 1920, 'res_y': 1080, 'diag_inch': 24.0,
          'dist_cm': 50.0, 'pupil_mm': 6.5, 'strength': 1.0}

blur_b, blur_g = logic.calculate_blur_radii(
    config['res_x'], config['res_y'], config['diag_inch'],
    config['dist_cm'], config['pupil_mm'])

print(f"\nImage shape: {img.shape}")
print(f"Blur params: B={blur_b:.2f}, G={blur_g:.2f}\n")

# Test CPU
print("="*60)
print("CPU Processing (10 frames)")
print("="*60)
cpu_times = []
for i in range(10):
    t1 = time.perf_counter()
    
    result = np.array(img, copy=True)
    
    if blur_b > 0.1:
        k = int(blur_b * 4) | 1
        k = min(k, 31)
        result[:, :, 0] = cv2.GaussianBlur(result[:, :, 0], (k, k), blur_b)
    
    if blur_g > 0.1:
        k = int(blur_g * 4) | 1
        k = min(k, 31)
        result[:, :, 1] = cv2.GaussianBlur(result[:, :, 1], (k, k), blur_g)
    
    t2 = time.perf_counter()
    cpu_times.append((t2-t1)*1000)
    if (i+1) % 5 == 0:
        print(f"  {i+1}/10 frames")

import statistics
cpu_avg = statistics.mean(cpu_times)
print(f"\nCPU Average: {cpu_avg:.2f}ms ({1000/cpu_avg:.1f} FPS)")

# Test GPU
if HAS_GPU:
    print("\n" + "="*60)
    print("GPU Processing (10 frames)")
    print("="*60)
    
    gpu_times = []
    for i in range(10):
        t1 = time.perf_counter()
        
        # Upload to GPU
        img_gpu = cp.asarray(img)
        
        # Split channels
        b_gpu = img_gpu[:, :, 0].astype(cp.float32)
        g_gpu = img_gpu[:, :, 1].astype(cp.float32)
        r_gpu = img_gpu[:, :, 2]
        a_gpu = img_gpu[:, :, 3]
        
        # Blur on GPU
        if blur_b > 0.1:
            b_gpu = gpu_gaussian(b_gpu, sigma=blur_b)
        
        if blur_g > 0.1:
            g_gpu = gpu_gaussian(g_gpu, sigma=blur_g)
        
        # Merge and download
        merged_gpu = cp.stack([b_gpu.astype(cp.uint8), 
                              g_gpu.astype(cp.uint8), r_gpu, a_gpu], axis=2)
        result = cp.asnumpy(merged_gpu)
        
        t2 = time.perf_counter()
        gpu_times.append((t2-t1)*1000)
        if (i+1) % 5 == 0:
            print(f"  {i+1}/10 frames")
    
    gpu_avg = statistics.mean(gpu_times)
    print(f"\nGPU Average: {gpu_avg:.2f}ms ({1000/gpu_avg:.1f} FPS)")
    
    print("\n" + "="*60)
    print("COMPARISON")
    print("="*60)
    speedup = cpu_avg / gpu_avg
    print(f"CPU: {cpu_avg:.2f}ms")
    print(f"GPU: {gpu_avg:.2f}ms")
    print(f"Speedup: {speedup:.2f}x")
    
    if speedup > 1.5:
        print("\n✓ GPU is SIGNIFICANTLY faster! Use GPU mode.")
    elif speedup > 1.1:
        print("\n~ GPU is slightly faster. Consider using GPU.")
    else:
        print("\n✗ GPU is not faster. Stick with CPU mode.")
else:
    print("\n[!] GPU test skipped (CuPy not available)")

print("\n" + "="*60)
