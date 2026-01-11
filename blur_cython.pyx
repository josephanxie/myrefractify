# cython: language_level=3
# cython: boundscheck=False
# cython: wraparound=False

"""
Cython-optimized blur operations
Faster than pure Python, easier to build than C++
"""

import numpy as np
cimport numpy as np
import cv2

cpdef np.ndarray[np.uint8_t, ndim=3] process_frame_cython(
    np.ndarray[np.uint8_t, ndim=3] img_array,
    float blur_b,
    float blur_g,
    float strength
):
    """
    Fast frame processing with Cython
    """
    cdef int height = img_array.shape[0]
    cdef int width = img_array.shape[1]
    cdef int k
    cdef np.ndarray[np.uint8_t, ndim=3] result
    cdef np.ndarray[np.uint8_t, ndim=3] processed
    
    # Copy input
    result = np.array(img_array, copy=True, dtype=np.uint8)
    
    # Blur blue channel
    if blur_b > 0.1:
        k = int(blur_b * 4) | 1
        if k > 31:
            k = 31
        result[:, :, 0] = cv2.GaussianBlur(result[:, :, 0], (k, k), blur_b)
    
    # Blur green channel
    if blur_g > 0.1:
        k = int(blur_g * 4) | 1
        if k > 31:
            k = 31
        result[:, :, 1] = cv2.GaussianBlur(result[:, :, 1], (k, k), blur_g)
    
    # Blending
    if strength < 1.0:
        processed = cv2.addWeighted(img_array, 1.0 - strength, result, strength, 0)
    else:
        processed = result
    
    return processed
