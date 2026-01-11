import time
import dxcam
import numpy as np

print("Testing DXCam...")
try:
    # Try creating camera for primary monitor
    camera = dxcam.create(output_idx=0, output_color="BGRA")
    print("Camera created with BGRA.")
except Exception as e:
    print(f"BGRA creation failed: {e}")
    try:
        camera = dxcam.create(output_idx=0, output_color="BGR")
        print("Camera created with BGR.")
    except Exception as e2:
        print(f"BGR creation failed: {e2}")
        exit(1)

# Warmup
print("Warming up...")
camera.grab()
time.sleep(1)

print("Starting benchmark (100 frames)...")
start = time.perf_counter()
for _ in range(100):
    img = camera.grab()
    if img is None:
        continue
end = time.perf_counter()

total_time = (end - start) * 1000
avg_time = total_time / 100
fps = 1000 / avg_time

print(f"Total time: {total_time:.2f}ms")
print(f"Avg per frame: {avg_time:.2f}ms")
print(f"FPS: {fps:.2f}")

if img is not None:
    print(f"Shape: {img.shape}")
    print(f"Dtype: {img.dtype}")
