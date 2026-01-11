"""
Test Multiprocessing vs Threading Performance
Compare ProcessPoolExecutor vs ThreadPoolExecutor
"""
import time
import numpy as np
import dxcam
from concurrent.futures import ThreadPoolExecutor, ProcessPoolExecutor
from worker_process import process_frame_multiprocess, init_worker

if __name__ == '__main__':
    # Setup
    camera = dxcam.create(output_idx=0, output_color="BGRA")
    img = camera.grab()

    config = {
        'res_x': 1920, 'res_y': 1080, 'diag_inch': 24.0,
        'dist_cm': 50.0, 'pupil_mm': 6.5, 'strength': 1.0
    }

    print(f"Image shape: {img.shape}")
    print(f"Image size: {img.nbytes / 1024 / 1024:.2f} MB\n")

    # Test 1: Single-threaded baseline
    print("="*60)
    print("Single-threaded baseline (20 frames)")
    print("="*60)
    init_worker()  # Initialize in main thread
    t1 = time.perf_counter()
    for i in range(20):
        result = process_frame_multiprocess(i, img, config)
    t2 = time.perf_counter()
    single_time = (t2 - t1) * 1000
    single_fps = 20 / (t2 - t1)
    print(f"Time: {single_time:.2f}ms")
    print(f"FPS: {single_fps:.1f}")

    # Test 2: Thread Pool (with GIL contention)
    print("\n" + "="*60)
    print("ThreadPoolExecutor with 8 workers (20 frames)")
    print("="*60)
    with ThreadPoolExecutor(max_workers=8, initializer=init_worker) as executor:
        t1 = time.perf_counter()
        futures = []
        for i in range(20):
            future = executor.submit(process_frame_multiprocess, i, img, config)
            futures.append(future)
        
        # Wait for all to complete
        results = [f.result() for f in futures]
        t2 = time.perf_counter()
        
    thread_time = (t2 - t1) * 1000
    thread_fps = 20 / (t2 - t1)
    print(f"Time: {thread_time:.2f}ms")
    print(f"FPS: {thread_fps:.1f}")
    print(f"Speedup vs single: {single_time/thread_time:.2f}x")

    # Test 3: Process Pool (bypasses GIL)
    print("\n" + "="*60)
    print("ProcessPoolExecutor with 8 workers (20 frames)")
    print("="*60)
    with ProcessPoolExecutor(max_workers=8, initializer=init_worker) as executor:
        t1 = time.perf_counter()
        futures = []
        for i in range(20):
            future = executor.submit(process_frame_multiprocess, i, img, config)
            futures.append(future)
        
        # Wait for all to complete
        results = [f.result() for f in futures]
        t2 = time.perf_counter()
        
    process_time = (t2 - t1) * 1000
    process_fps = 20 / (t2 - t1)
    print(f"Time: {process_time:.2f}ms")
    print(f"FPS: {process_fps:.1f}")
    print(f"Speedup vs single: {single_time/process_time:.2f}x")
    print(f"Speedup vs threads: {thread_time/process_time:.2f}x")

    # Summary
    print("\n" + "="*60)
    print("SUMMARY")
    print("="*60)
    print(f"{'Method':<25} {'Time (ms)':<12} {'FPS':<8} {'Speedup':<10}")
    print("-"*60)
    print(f"{'Single-threaded':<25} {single_time:>10.2f}   {single_fps:>6.1f}   {'1.00x':<10}")
    print(f"{'ThreadPool (8 workers)':<25} {thread_time:>10.2f}   {thread_fps:>6.1f}   {single_time/thread_time:>5.2f}x")
    print(f"{'ProcessPool (8 workers)':<25} {process_time:>10.2f}   {process_fps:>6.1f}   {single_time/process_time:>5.2f}x")
    print("="*60)

    if process_fps > 60:
        print("\n✓ ProcessPool achieves 60+ FPS! Ready for integration.")
    elif process_fps > thread_fps * 1.5:
        print(f"\n✓ ProcessPool is {thread_time/process_time:.1f}x faster than threads!")
    else:
        print("\n⚠ ProcessPool not significantly faster. Check for IPC overhead.")
