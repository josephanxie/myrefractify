import mss
import mss.tools
import cv2
import numpy as np
import ctypes
from logic import RefractifyLogic

# DPI Awareness
try:
    ctypes.windll.shcore.SetProcessDpiAwareness(2)
    print("Set Per-Monitor V2 DPI Awareness")
except:
    try:
        ctypes.windll.user32.SetProcessDPIAware()
        print("Set System DPI Awareness")
    except:
        pass

logic = RefractifyLogic()

# Config to simulate
res_x = 2560
res_y = 1600
diag = 24.0
dist = 50.0
pupil = 6.5
strength = 1.0 # Max strength to see effect clearly

with mss.mss() as sct:
    monitor = sct.monitors[1] # Primary
    print(f"Capturing Monitor: {monitor}")
    
    sct_img = sct.grab(monitor)
    img = np.array(sct_img)
    print(f"Capture Shape: {img.shape}")
    
    # Process
    blur_b_rad, blur_g_rad = logic.calculate_blur_radii(res_x, res_y, diag, dist, pupil)
    print(f"Blur Radii: Blue={blur_b_rad}, Green={blur_g_rad}")
    
    sigma_b = blur_b_rad
    sigma_g = blur_g_rad
    
    b, g, r, a = cv2.split(img)
    
    if sigma_b > 0.1:
         ksize_b = int(sigma_b * 6) | 1
         b = cv2.GaussianBlur(b, (ksize_b, ksize_b), sigma_b)
         print("Blurred Blue")
         
    if sigma_g > 0.1:
         ksize_g = int(sigma_g * 6) | 1
         g = cv2.GaussianBlur(g, (ksize_g, ksize_g), sigma_g)
         print("Blurred Green")

    merged = cv2.merge([b, g, r, a])
    
    output_filename = "debug_processed_full.png"
    cv2.imwrite(output_filename, merged)
    print(f"Saved processed image to {output_filename} with shape {merged.shape}")
