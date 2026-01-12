# Known Issues (Refractify Windows V2)

## 1. Screen Orientation (Upside Down)
**Status:** Bug.
**Description:** The overlay displays the captured screen content upside down.
**Cause:** Mismatch between DirectX texture coordinates (Top-Left origin) and OpenGL texture coordinates (Bottom-Left origin).
**Fix:** In `src/ShaderManager.cpp`, function `InitGeometry`, the Texture Coordinates need to be flipped vertically.
- Current: `0.0, 1.0` (Top-Left in GL) -> Maps to D3D Top-Left?
- Required: Flip the V component (y-axis) of the texture coordinates.

## 2. Static Overlay (Freezing)
**Status:** Methodological Issue.
**Description:** The overlay captures a screenshot but fails to update in real-time when background windows move. It only updates when the mouse moves (sometimes).
**Potential Causes:**
1.  **Timeout:** `AcquireNextFrame(0)` is non-blocking and might miss updates if the capture rate doesn't match the refresh rate or if the system is idle.
2.  **Occlusion Culling:** Windows DWM might stop rendering the desktop behind the full-screen overlay because it thinks the desktop is obscured, even though the overlay is transparent.
3.  **Desktop Duplication API nuances:** DDA requires `ReleaseFrame` to be called strictly. While logic was added to handle Pointer Updates, the "Static" behavior suggests frames are not being delivered.

**Proposed Solutions:**
- Increase `AcquireNextFrame` timeout to `10ms` or `33ms` (blocking wait) to ensure synchronization.
- Temporarily disable `SetWindowDisplayAffinity(WDA_EXCLUDEFROMCAPTURE)` to see if it fixes the update loop (at the risk of visual recursion).

## 3. Blur Quality
**Status:** Implemented (2-Pass FBO).
**Description:** A 2-Pass Gaussian Blur (Horizontal + Vertical) has been implemented using `QOpenGLFramebufferObject`.
**Verification:** User reported "Upside Down" image, which confirms the FBO pipeline is rendering *something*. Once orientation is fixed, the blur quality (smoothness vs streaks) needs final verification.

## 4. Initial "Black Screen" / Transparency
**Status:** Mostly Fixed.
**Description:** The overlay works (shows content), but there were report of it starting Black.
**Fix Implemented:** `QTimer::singleShot` in `showEvent` forces an update and sets affinity after a delay. This seems to have resolved the "Pure Color" starting state.

## Next Steps
1.  Flip UVs in `ShaderManager.cpp`.
2.  Increase Capture Timeout in `OverlayWindow.cpp`.
3.  Test Live Updates (Video/Typing).
