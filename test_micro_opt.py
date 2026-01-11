import time
import numpy as np
import cv2
import dxcam

# Test different copy methods
camera = dxcam.create(output_idx=0, output_color="BGRA")
img = camera.grab()

print("Testing copy performance...")
print(f"Image shape: {img.shape}, dtype: {img.dtype}")
print(f"Image size: {img.nbytes / 1024 / 1024:.2f} MB\n")

# Method 1: Direct copy
times1 = []
for _ in range(100):
    t1 = time.perf_counter()
    result = img.copy()
    t2 = time.perf_counter()
    times1.append((t2-t1)*1000)

# Method 2: np.copy
times2 = []
for _ in range(100):
    t1 = time.perf_counter()
    result = np.copy(img)
    t2 = time.perf_counter()
    times2.append((t2-t1)*1000)

# Method 3: ascontiguousarray (might help with memory layout)
times3 = []
for _ in range(100):
    t1 = time.perf_counter()
    result = np.ascontiguousarray(img)
    t2 = time.perf_counter()
    times3.append((t2-t1)*1000)

# Method 4: Empty + copyto (pre-allocate)
result_buf = np.empty_like(img)
times4 = []
for _ in range(100):
    t1 = time.perf_counter()
    np.copyto(result_buf, img)
    t2 = time.perf_counter()
    times4.append((t2-t1)*1000)

import statistics
print(f"Method 1 (img.copy):             {statistics.mean(times1):.3f}ms")
print(f"Method 2 (np.copy):              {statistics.mean(times2):.3f}ms")
print(f"Method 3 (ascontiguousarray):    {statistics.mean(times3):.3f}ms")
print(f"Method 4 (np.copyto):            {statistics.mean(times4):.3f}ms")

# Test GaussianBlur with different border types
print("\nTesting GaussianBlur border types...")
channel = img[:, :, 0].copy()
k = 21
sigma = 5.0

border_types = [
    ('BORDER_DEFAULT', cv2.BORDER_DEFAULT),
    ('BORDER_CONSTANT', cv2.BORDER_CONSTANT),
    ('BORDER_REPLICATE', cv2.BORDER_REPLICATE),
]

for name, border in border_types:
    times = []
    for _ in range(50):
        t1 = time.perf_counter()
        blurred = cv2.GaussianBlur(channel, (k, k), sigma, borderType=border)
        t2 = time.perf_counter()
        times.append((t2-t1)*1000)
    print(f"{name:20s}: {statistics.mean(times):.3f}ms")
