# Refractify Windows - Project Overview & Requirements

## 1. 项目概况 (Project Overview)
**Refractify Windows** 是一个独立的桌面应用程序，旨在通过模拟 **近视离焦 (Myopic Defocus)** 也就是纵向色差 (Longitudinal Chromatic Aberration, LCA) 来帮助减少眼睛疲劳，并在这个过程中可能延缓近视的发展。

该程序通过实时捕获屏幕内容，对图像的蓝色和绿色通道应用科学计算出的模糊效果（相对于红色通道），从而在视网膜前形成离焦信号。

---

## 2. 核心需求与功能 (Core Requirements & Features)

### 2.1 视觉处理 (Visual Processing)
*   **实时离焦模拟**: 根据用户的屏幕参数和生理参数，使用光学物理公式实时计算蓝绿通道的模糊半径。
*   **低延迟与高性能**:
    *   **CPU模式**: 利用多线程 (4 Workers) 并行处理图像，确保在普通PC上也能流畅运行。
    *   **GPU一般加速 (NVIDIA)**: 检测到支持CUDA的NVIDIA显卡时，自动切换到 `CuPy` 进行GPU加速处理，极大降低CPU占用并提高帧率。
*   **丢帧策略 (Smart Saving)**: 当处理速度跟不上显示刷新率时，自动丢弃旧帧，优先保证鼠标移动和操作的实时响应性，防止画面滞后。

### 2.2 硬件与显示兼容性 (Hardware & Display Compatibility)
*   **多显示器支持**: 自动检测所有连接的显示器，并为每个显示器创建一个独立的覆盖层 (Overlay) 窗口。
    *   利用 `mss` 库进行屏幕捕获。
    *   利用 `PyQt6` 进行全屏覆盖显示。
*   **高DPI (High DPI) 支持**: 完美适配 4K 显示器及 Windows 的各类缩放比例 (125%, 150%, 200%)，防止画面错位或模糊不清晰。
*   **输入穿透 (Click-through)**: 覆盖层窗口完全透明且不拦截鼠标/键盘事件，用户可以正常操作电脑。

### 2.3 用户配置 (Configuration)
用户可以通过图形界面配置以下参数，以调整模糊强度和准确度：
*   **屏幕尺寸 (Screen Diagonal)**: 显示器对角线英寸数。
*   **观看距离 (Viewing Distance)**: 眼睛到屏幕的距离 (cm)。
*   **瞳孔大小 (Pupil Size)**: 瞳孔直径 (mm)。
*   **强度 (Strength)**: 模糊效果的混合强度 (0.0 - 1.0)。
*   **FPS限制**: 可配置最大帧率以节省电量。

---

## 3. 技术实现概览 (Technical Implementation)

### 3.1 架构 (Architecture)
*   **语言**: Python 3
*   **GUI框架**: PyQt6
*   **屏幕捕获**: `mss` (高性能跨平台截屏)
*   **图像处理**:
    *   `Opencv-python` (CPU处理)
    *   `CuPy` + `cupyx.scipy.ndimage` (GPU CUDA加速)
    *   **算法**: 基于薄透镜公式 (Thin Lens Equation) 和人眼纵向色差数据 (LCA Diopters) 计算模糊圈 (Circle of Confusion)。
        *   红色通道作为基准 (In-Focus)。
        *   计算蓝色和绿色通道在给定观看距离下的离焦程度。
        *   将物理模糊半径转换为像素半径进行高斯模糊。

### 3.2 关键模块 (Key Modules)
*   **`main.py`**: 程序入口与控制器。负责处理 DPI 缩放策略，检测 MSS 屏幕与 PyQt 屏幕的对应关系，并管理 Overlay 实例。
*   **`overlay.py`**: 核心逻辑。
    *   **Overlay 窗口**: 无边框、透明背景、置顶、忽略鼠标输入。
    *   **Worker 线程池**: 包含 CPU 和 GPU 两种 Worker 实现。负责将截取的原生图像拆分通道，计算模糊半径，应用高斯模糊，再合并回 RGBA 格式。
    *   **信号与槽**: 利用 PyQt 的信号机制在 Capture 线程、Processing 线程和 GUI 主线程之间传递图像数据。
*   **`logic.py`**: 物理计算模块。定义了红绿蓝三色的屈光度差值，并负责根据屏幕PPI和观看距离计算具体的模糊参数。

### 3.3 构建与发布 (Build & Deployment)
*   **工具**: PyInstaller
*   **配置文件**: 
    *   `RefractifyWindows_v2.7_Pool.spec`: 标准CPU版构建配置。
    *   `RefractifyWindows_GPU.spec`: 包含CUDA/CuPy依赖的GPU版构建配置。

### 3.4 目录结构
根目录下 `windows_v1/` 包含主要源代码。
