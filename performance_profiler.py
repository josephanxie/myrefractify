"""
Performance Profiler for Refractify Windows
实时测量每个处理步骤的耗时，找出性能瓶颈
"""

import sys
import io
import time
import cv2
import numpy as np
import mss
import logging
import statistics
from collections import defaultdict
from logic import RefractifyLogic

# Fix Windows console encoding
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

# Setup detailed logging
logging.basicConfig(
    filename='performance_profile.log', 
    level=logging.INFO,
    format='%(asctime)s %(message)s'
)

# Try importing CuPy for GPU Testing
HAS_GPU = False
try:
    import cupy as cp
    from cupyx.scipy.ndimage import gaussian_filter
    HAS_GPU = True
    print("[OK] CuPy 可用 - 将测试 GPU 性能")
except ImportError:
    print("[X] CuPy 不可用 - 仅测试 CPU 性能")

class PerformanceTimer:
    """高精度计时器类"""
    def __init__(self):
        self.timings = defaultdict(list)
        self.current_frame_timings = {}
    
    def start(self, name):
        """开始计时"""
        self.current_frame_timings[name] = time.perf_counter()
    
    def end(self, name):
        """结束计时并记录"""
        if name in self.current_frame_timings:
            elapsed = (time.perf_counter() - self.current_frame_timings[name]) * 1000  # 转换为毫秒
            self.timings[name].append(elapsed)
            return elapsed
        return 0
    
    def get_stats(self, name):
        """获取统计信息"""
        if name not in self.timings or not self.timings[name]:
            return None
        
        data = self.timings[name]
        return {
            'mean': statistics.mean(data),
            'median': statistics.median(data),
            'min': min(data),
            'max': max(data),
            'stdev': statistics.stdev(data) if len(data) > 1 else 0,
            'count': len(data)
        }
    
    def print_report(self):
        """打印性能报告"""
        print("\n" + "="*80)
        print("性能测试报告 - Performance Profiling Report")
        print("="*80)
        
        # 按平均时间排序
        sorted_names = sorted(
            self.timings.keys(), 
            key=lambda x: statistics.mean(self.timings[x]), 
            reverse=True
        )
        
        print(f"\n{'步骤名称':<30} {'平均':<10} {'中位数':<10} {'最小':<10} {'最大':<10} {'标准差':<10}")
        print("-"*80)
        
        total_time = 0
        for name in sorted_names:
            stats = self.get_stats(name)
            if stats:
                print(f"{name:<30} {stats['mean']:>8.2f}ms {stats['median']:>8.2f}ms "
                      f"{stats['min']:>8.2f}ms {stats['max']:>8.2f}ms {stats['stdev']:>8.2f}ms")
                total_time += stats['mean']
        
        print("-"*80)
        print(f"{'总计处理时间':<30} {total_time:>8.2f}ms")
        print(f"{'理论最大帧率':<30} {1000/total_time:>8.1f} FPS\n")


def profile_cpu_processing(timer, num_frames=100):
    """测试 CPU 处理性能"""
    print("\n[CPU] 开始 CPU 处理性能测试...")
    print(f"   将处理 {num_frames} 帧图像\n")
    
    logic = RefractifyLogic()
    
    # 测试配置
    config = {
        'res_x': 1920,
        'res_y': 1080,
        'diag_inch': 24.0,
        'dist_cm': 50.0,
        'pupil_mm': 6.5,
        'strength': 1.0
    }
    
    with mss.mss() as sct:
        monitor = sct.monitors[1]  # 主显示器
        
        for i in range(num_frames):
            if (i + 1) % 10 == 0:
                print(f"   处理进度: {i+1}/{num_frames} 帧", end='\r')
            
            # 1. 屏幕捕获
            timer.start('1_屏幕捕获_mss.grab')
            sct_img = sct.grab(monitor)
            timer.end('1_屏幕捕获_mss.grab')
            
            # 2. 数组转换
            timer.start('2_数组转换_np.array')
            img_array = np.array(sct_img)
            timer.end('2_数组转换_np.array')
            
            # 3. 计算模糊半径
            timer.start('3_计算模糊参数_calculate_blur')
            blur_b, blur_g = logic.calculate_blur_radii(
                config['res_x'], config['res_y'],
                config['diag_inch'], config['dist_cm'],
                config['pupil_mm']
            )
            timer.end('3_计算模糊参数_calculate_blur')
            
            # 4. 通道分离
            timer.start('4_通道分离_cv2.split')
            b, g, r, a = cv2.split(img_array)
            timer.end('4_通道分离_cv2.split')
            
            # 5. 蓝色通道模糊
            if blur_b > 0.1:
                timer.start('5_蓝色通道模糊_GaussianBlur')
                k = int(blur_b * 6) | 1
                b = cv2.GaussianBlur(b, (k, k), blur_b)
                timer.end('5_蓝色通道模糊_GaussianBlur')
            
            # 6. 绿色通道模糊
            if blur_g > 0.1:
                timer.start('6_绿色通道模糊_GaussianBlur')
                k = int(blur_g * 6) | 1
                g = cv2.GaussianBlur(g, (k, k), blur_g)
                timer.end('6_绿色通道模糊_GaussianBlur')
            
            # 7. 通道合并
            timer.start('7_通道合并_cv2.merge')
            merged = cv2.merge([b, g, r, a])
            timer.end('7_通道合并_cv2.merge')
            
            # 8. 混合处理
            if config['strength'] < 1.0:
                timer.start('8_混合处理_addWeighted')
                final = cv2.addWeighted(img_array, 1.0 - config['strength'], merged, config['strength'], 0)
                timer.end('8_混合处理_addWeighted')
            else:
                final = merged
    
    print(f"   处理进度: {num_frames}/{num_frames} 帧 ✓")


def profile_gpu_processing(timer, num_frames=100):
    """测试 GPU 处理性能"""
    if not HAS_GPU:
        print("\n[!] GPU 不可用，跳过 GPU 测试")
        return
    
    print("\n[GPU] 开始 GPU 处理性能测试...")
    print(f"   将处理 {num_frames} 帧图像\n")
    
    logic = RefractifyLogic()
    
    config = {
        'res_x': 1920,
        'res_y': 1080,
        'diag_inch': 24.0,
        'dist_cm': 50.0,
        'pupil_mm': 6.5,
        'strength': 1.0
    }
    
    with mss.mss() as sct:
        monitor = sct.monitors[1]
        
        for i in range(num_frames):
            if (i + 1) % 10 == 0:
                print(f"   处理进度: {i+1}/{num_frames} 帧", end='\r')
            
            # 1. 屏幕捕获
            timer.start('GPU_1_屏幕捕获_mss.grab')
            sct_img = sct.grab(monitor)
            timer.end('GPU_1_屏幕捕获_mss.grab')
            
            # 2. 数组转换
            timer.start('GPU_2_数组转换_np.array')
            img_array = np.array(sct_img)
            timer.end('GPU_2_数组转换_np.array')
            
            # 3. 计算模糊半径
            timer.start('GPU_3_计算模糊参数')
            blur_b, blur_g = logic.calculate_blur_radii(
                config['res_x'], config['res_y'],
                config['diag_inch'], config['dist_cm'],
                config['pupil_mm']
            )
            timer.end('GPU_3_计算模糊参数')
            
            # 4. 上传到 GPU
            timer.start('GPU_4_上传数据_CPU→GPU')
            img_gpu = cp.asarray(img_array)
            timer.end('GPU_4_上传数据_CPU→GPU')
            
            # 5. GPU 通道分离
            timer.start('GPU_5_通道分离_slice')
            b_gpu = img_gpu[:, :, 0]
            g_gpu = img_gpu[:, :, 1]
            r_gpu = img_gpu[:, :, 2]
            a_gpu = img_gpu[:, :, 3]
            timer.end('GPU_5_通道分离_slice')
            
            # 6. GPU 蓝色通道模糊
            if blur_b > 0.1:
                timer.start('GPU_6_蓝色通道模糊')
                b_gpu = gaussian_filter(b_gpu, sigma=blur_b)
                timer.end('GPU_6_蓝色通道模糊')
            
            # 7. GPU 绿色通道模糊
            if blur_g > 0.1:
                timer.start('GPU_7_绿色通道模糊')
                g_gpu = gaussian_filter(g_gpu, sigma=blur_g)
                timer.end('GPU_7_绿色通道模糊')
            
            # 8. GPU 通道合并
            timer.start('GPU_8_通道合并_stack')
            merged_gpu = cp.stack([b_gpu, g_gpu, r_gpu, a_gpu], axis=2)
            timer.end('GPU_8_通道合并_stack')
            
            # 9. GPU 混合
            if config['strength'] < 1.0:
                timer.start('GPU_9_混合处理')
                final_gpu = img_gpu * (1.0 - config['strength']) + merged_gpu * config['strength']
                processed_gpu = final_gpu.astype(cp.uint8)
                timer.end('GPU_9_混合处理')
            else:
                processed_gpu = merged_gpu
            
            # 10. 下载回 CPU
            timer.start('GPU_10_下载数据_GPU→CPU')
            processed = cp.asnumpy(processed_gpu)
            timer.end('GPU_10_下载数据_GPU→CPU')
    
    print(f"   处理进度: {num_frames}/{num_frames} 帧 ✓")


def profile_capture_only(timer, num_frames=200):
    """单独测试屏幕捕获性能"""
    print("\n[CAPTURE] 测试纯屏幕捕获性能...")
    print(f"   将捕获 {num_frames} 帧\n")
    
    with mss.mss() as sct:
        monitor = sct.monitors[1]
        
        for i in range(num_frames):
            if (i + 1) % 20 == 0:
                print(f"   捕获进度: {i+1}/{num_frames} 帧", end='\r')
            
            timer.start('纯捕获_mss.grab')
            sct_img = sct.grab(monitor)
            timer.end('纯捕获_mss.grab')
    
    print(f"   捕获进度: {num_frames}/{num_frames} 帧 [完成]")


def main():
    print("\n" + "="*80)
    print("Refractify Windows - 性能分析工具")
    print("Performance Profiling Tool")
    print("="*80)
    
    timer = PerformanceTimer()
    
    # 测试 1: 纯屏幕捕获
    profile_capture_only(timer, num_frames=200)
    
    # 测试 2: CPU 完整处理
    profile_cpu_processing(timer, num_frames=100)
    
    # 测试 3: GPU 完整处理
    if HAS_GPU:
        profile_gpu_processing(timer, num_frames=100)
    
    # 打印报告
    timer.print_report()
    
    # 详细分析
    print("\n" + "="*80)
    print("瓶颈分析 - Bottleneck Analysis")
    print("="*80)
    
    # 找出最耗时的步骤
    all_steps = [(name, timer.get_stats(name)['mean']) 
                 for name in timer.timings.keys() 
                 if timer.get_stats(name) is not None]
    all_steps.sort(key=lambda x: x[1], reverse=True)
    
    print("\n[!] 最耗时的 5 个步骤:")
    for i, (name, avg_time) in enumerate(all_steps[:5], 1):
        percentage = (avg_time / sum(t for _, t in all_steps)) * 100
        print(f"   {i}. {name}")
        print(f"      平均耗时: {avg_time:.2f}ms ({percentage:.1f}%)")
    
    # GPU vs CPU 对比
    if HAS_GPU:
        print("\n[COMPARE] GPU vs CPU 性能对比:")
        
        # 找到对应的步骤进行比较
        comparisons = [
            ('蓝色通道模糊', '5_蓝色通道模糊_GaussianBlur', 'GPU_6_蓝色通道模糊'),
            ('绿色通道模糊', '6_绿色通道模糊_GaussianBlur', 'GPU_7_绿色通道模糊'),
        ]
        
        for desc, cpu_key, gpu_key in comparisons:
            cpu_stats = timer.get_stats(cpu_key)
            gpu_stats = timer.get_stats(gpu_key)
            
            if cpu_stats and gpu_stats:
                speedup = cpu_stats['mean'] / gpu_stats['mean']
                print(f"\n   {desc}:")
                print(f"      CPU: {cpu_stats['mean']:.2f}ms")
                print(f"      GPU: {gpu_stats['mean']:.2f}ms")
                print(f"      加速比: {speedup:.2f}x")
    
    print("\n" + "="*80)
    print("[OK] 性能分析完成! 详细日志已保存到 performance_profile.log")
    print("="*80 + "\n")


if __name__ == "__main__":
    main()
