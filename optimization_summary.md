# Refractify Windows - 优化实施总结

## 已实施的优化（阶段1）

### 1. 增加Worker线程数量
- **修改**: `NUM_WORKERS_CPU = 4` → `NUM_WORKERS_CPU = 8`
- **位置**: `overlay.py` 第37行
- **预期效果**: 并行处理能力提升 2倍
- **理论FPS提升**: ~80-100%

### 2. 消除split/merge开销
- **修改前**: 使用 `cv2.split()` 和 `cv2.merge()`
- **修改后**: 直接使用NumPy切片操作 `result[:, :, 0]`
- **位置**: `overlay.py` ProcessingWorkerCPU.process_frame()
- **测试结果**: 
  - split操作: 6.89ms → 2.85ms (2.42x加速)
  - merge操作: 2.86ms → 0ms (完全消除)
  - **总节省**: ~7ms/帧

### 3. 添加8个Worker信号支持
- **新增**: sig_w4, sig_w5, sig_w6, sig_w7
- **位置**: `overlay.py` 第235-242行, 245-250行, 279-284行
- **效果**: 完整支持8线程并行处理

## 性能提升预测

### 单Worker性能
| 指标 | 优化前 | 优化后 | 提升 |
|------|--------|--------|------|
| split/merge开销 | 9.75ms | 2.85ms | 2.4x |
| 总处理时间 | 42.94ms | ~36ms | 19% |
| 单线程FPS | 23.3 | ~28 | 20% |

### 多Worker性能（8线程）
- **有效并行度**: ~5-6倍(考虑屏幕捕获无法并行)
- **瓶颈**: 屏幕捕获 25ms (无法并行化)
- **预期FPS**: **40-50 FPS** (目标60 FPS的67-83%)

## 进一步优化建议

### 选项A: 降采样捕获（如果帧率仍不够）
```python
# 以0.75x分辨率捕获
capture_scale = 0.75
monitor_scaled = {
    'left': monitor['left'],
    'top': monitor['top'],
    'width': int(monitor['width'] * capture_scale),
    'height': int(monitor['height'] * capture_scale)
}
# 然后缩放回原始大小
img_scaled = cv2.resize(img_small, (full_width, full_height))
```
**预期**: 屏幕捕获时间从25ms降至~14ms → **55-65 FPS**

### 选项B: 优化模糊算法
- 使用可分离的高斯核（先水平后垂直）
- 预计算模糊核并缓存
- 使用OpenCV的优化函数如 `sepFilter2D`

### 选项C: 修复GPU支持
- 当前问题: CuPy缺少CUDA 12.0库
- 解决方案: 安装匹配的CUDA toolkit 或降级CuPy
- 预期效果: GPU处理后可达 **80-120 FPS**

## 测试验证

### 运行性能测试
```bash
# 测试优化效果
python test_optimizations.py

# 运行实际应用查看FPS
python main.py
# (在GUI界面观察实际帧率)
```

### 预期结果
- ✅ 消除split/merge开销: ~7ms节省
- ✅ 8个Worker并行: 提升吞吐量
- ✅ 目标: 40-50 FPS (当前硬件)
- ⏳ 如需60+ FPS: 实施选项A或C

## 代码修改文件列表
1. `overlay.py` - 主要性能优化
   - 第37行: Worker数量
   - 第54-75行: 优化处理逻辑
   - 第235-242行: 新增信号
   - 第245-250行: 信号连接
   - 第279-284行: 信号发射

## 下一步
1. ✅ 运行应用程序测试实际FPS
2. ⏳ 如果FPS < 50，考虑实施选项A (降采样)
3. ⏳ 如果FPS < 60，考虑实施选项C (修复GPU)
