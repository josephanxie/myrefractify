# Performance Optimization Log

## Timeline

### Stage 1: Baseline
- FPS: 16.8
- Latency: 59.5ms avg
- Main bottleneck: Blend operation (92ms, 75%)

### Stage 2: Fix Blend Bottleneck
- Changed NumPy blend to cv2.addWeighted
- Skip blend when strength=1.0
- **Result**: 31.4 FPS, 31.8ms avg
- **Improvement**: 87% faster

### Stage 3: Reduce Blur Kernel Size
- Changed kernel multiplier from 6x to 4x
- Added kernel size cap at 31
- Blue blur: 17.15ms → 6.87ms
- Green blur: 6.03ms → 4.82ms
- **Result**: 45.9 FPS, 21.8ms avg (theoretical)
- **Improvement**: 59% faster than Stage 2

### Current Status
- Theoretical single-thread: 45.9 FPS
- With 8 workers: Should achieve 50-60 FPS
- Remaining bottlenecks:
  1. Blue blur: 6.87ms (31.6%)
  2. Green blur: 4.82ms (22.1%)
  3. DXCam capture: 3.29ms (15.1%)
  4. QImage creation: 2.68ms (12.3%)

### Next Steps
- Consider box filter instead of Gaussian for even more speed
- Optimize QImage creation
- Profile actual multi-threaded performance
