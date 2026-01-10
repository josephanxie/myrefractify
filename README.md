# Refractify Windows

Refractify Windows is a standalone desktop application that simulates **Myopic Defocus** (Longitudinal Chromatic Aberration) to help reduce eye strain and potentially slow the progression of myopia.

## 🌟 Features

*   **Real-time Defocus**: Applies a scientifically calculated blur to the Blue and Green channels relative to Red.
*   **High DPI Support**: Works correctly on 4K monitors with 125%, 150%, 200% Windows scaling.
*   **Multi-Monitor**: Automatically detects and applies the effect to all connected screens.
*   **Adaptive Frame Rate**: Syncs to your monitor's refresh rate (Hz) for smooth performance.
*   **Smart Saving**: Discards dropped frames to ensure low latency and responsive mouse movement.
*   **Max FPS Control**: Configurable frame rate limit to save battery and CPU.
*   **GPU Acceleration (NVIDIA)**: Automatically detects and uses NVIDIA GPUs (via CUDA) for massive performance gains.

## 🚀 How to Use

### Standard (CPU)
1.  Run `RefractifyWindows_v2.7_Pool.exe`.
2.  Works on ANY Windows PC.
3.  Uses 4-core CPU processing.

### Performance (GPU)
1.  **Requirements**: NVIDIA Graphics Card + CUDA Drivers.
2.  Run `RefractifyWindows_GPU.exe`.
3.  Offloads all blur processing to the GPU, leaving CPU free for other tasks.
4.  *Note: If no GPU is found, it falls back to CPU mode automatically.*

## ⚙️ Configuration
1.  Configure your screen settings:
    *   **Screen Diagonal**: The size of your monitor in inches.
    *   **Viewing Distance**: How far away you sit (cm).
    *   **Pupil Size**: Your estimated pupil size (default 6.5mm).
3.  Adjust **Strength** to control the intensity of the blur.
4.  Click **Start Overlay**.
5.  If the display looks correct, click the **Confirm (Green Button)** within 10 seconds.

## ⚖️ 免责声明 (Disclaimer)

**English:**
The author of this software accepts **NO RESPONSIBILITY** for any issues, damages, or data loss arising from the use of this program. Users use this software entirely at their own risk. If you believe this software infringes on your rights, please contact the author immediately for removal.

**中文:**
1.  **免责声明**：本程序仅供学习交流使用。作者不对使用本程序造成的任何问题（包括但不限于系统故障、硬件损坏、视力健康问题等）承担负责。用户需自行承担使用风险。
2.  **版权声明**：如果有认为本程序侵犯了您的权益，请联系作者，我们将立即配合删除相关内容。
