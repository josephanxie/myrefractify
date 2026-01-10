import mss
import mss.tools
import ctypes
import os

# Try to set DPI awareness to allow MSS to see full resolution
try:
    ctypes.windll.user32.SetProcessDPIAware()
    print("DPI Awareness set to user32.SetProcessDPIAware()")
except Exception as e:
    print(f"Failed to set DPI awareness: {e}")

with mss.mss() as sct:
    print(f"Monitors detected: {len(sct.monitors)}")
    for i, monitor in enumerate(sct.monitors):
        # 0 is 'All monitors combined', 1+ are individual
        print(f"Monitor {i}: {monitor}")
        
        # Grab the screenshot
        output = f"debug_monitor_{i}.png"
        sct_img = sct.grab(monitor)
        
        # Save to file
        mss.tools.to_png(sct_img.rgb, sct_img.size, output=output)
        print(f"Saved {output} - Size: {sct_img.width}x{sct_img.height}")
