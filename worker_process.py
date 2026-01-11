"""
Multiprocessing Worker for Refractify
Standalone processing function that runs in separate processes to bypass GIL
"""
import numpy as np
import cv2
from logic import RefractifyLogic

# Global logic instance (per process)
_logic = None

def init_worker():
    """Initialize worker process - called once per process"""
    global _logic
    _logic = RefractifyLogic()

def process_frame_multiprocess(frame_id, img_array, config):
    """
    Process a single frame with blur effects.
    This function must be picklable (no closures, no QObjects).
    
    Args:
        frame_id: Frame identifier
        img_array: numpy array (H, W, 4) BGRA format
        config: dict with processing parameters
        
    Returns:
        tuple: (frame_id, processed_array)
    """
    global _logic
    
    # Extract config
    res_x = config['res_x']
    res_y = config['res_y']
    diag_inch = config['diag_inch']
    dist_cm = config['dist_cm']
    pupil_mm = config['pupil_mm']
    strength = config['strength']
    
    # Calculate blur parameters
    blur_b, blur_g = _logic.calculate_blur_radii(
        res_x, res_y, diag_inch, dist_cm, pupil_mm)
    
    # Copy image buffer
    result = np.array(img_array, copy=True)
    
    # Apply Gaussian blur to blue channel
    if blur_b > 0.1:
        k = int(blur_b * 4) | 1
        k = min(k, 31)
        result[:, :, 0] = cv2.GaussianBlur(result[:, :, 0], (k, k), blur_b)
    
    # Apply Gaussian blur to green channel
    if blur_g > 0.1:
        k = int(blur_g * 4) | 1
        k = min(k, 31)
        result[:, :, 1] = cv2.GaussianBlur(result[:, :, 1], (k, k), blur_g)
    
    # Apply blending if needed
    if strength < 1.0:
        processed = cv2.addWeighted(img_array, 1.0 - strength, result, strength, 0)
    else:
        processed = result
    
    return (frame_id, processed)
