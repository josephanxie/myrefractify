/*
 * Fast Blur Extension for Refractify
 * C++ implementation using OpenCV for maximum performance
 */

#include <pybind11/pybind11.h>
#include <pybind11/numpy.h>
#include <opencv2/opencv.hpp>

namespace py = pybind11;

// Fast Gaussian blur on a single channel
py::array_t<uint8_t> blur_channel_fast(
    py::array_t<uint8_t> channel,
    int kernel_size,
    float sigma
) {
    // Get buffer info
    py::buffer_info buf = channel.request();
    
    if (buf.ndim != 2) {
        throw std::runtime_error("Input must be 2D array");
    }
    
    // Create cv::Mat from numpy array (no copy)
    cv::Mat src(buf.shape[0], buf.shape[1], CV_8UC1, buf.ptr);
    
    // Output mat
    cv::Mat dst;
    
    // Perform Gaussian blur
    cv::GaussianBlur(src, dst, cv::Size(kernel_size, kernel_size), sigma, sigma);
    
    // Create output numpy array
    py::array_t<uint8_t> result({buf.shape[0], buf.shape[1]});
    py::buffer_info res_buf = result.request();
    
    // Copy result
    std::memcpy(res_buf.ptr, dst.data, buf.shape[0] * buf.shape[1]);
    
    return result;
}

// Process entire frame (both blue and green channels)
py::array_t<uint8_t> process_frame_fast(
    py::array_t<uint8_t> img_array,
    float blur_b,
    float blur_g,
    float strength
) {
    py::buffer_info buf = img_array.request();
    
    if (buf.ndim != 3 || buf.shape[2] != 4) {
        throw std::runtime_error("Input must be HxWx4 BGRA image");
    }
    
    int height = buf.shape[0];
    int width = buf.shape[1];
    
    // Create cv::Mat from input (no copy - shares memory)
    cv::Mat src(height, width, CV_8UC4, buf.ptr);
    
    // Create result mat (copy of input)
    cv::Mat result = src.clone();
    
    // Split channels
    std::vector<cv::Mat> channels;
    cv::split(result, channels);
    
    // Blur blue channel (index 0)
    if (blur_b > 0.1f) {
        int k = static_cast<int>(blur_b * 4) | 1;
        k = std::min(k, 31);
        cv::GaussianBlur(channels[0], channels[0], cv::Size(k, k), blur_b, blur_b);
    }
    
    // Blur green channel (index 1)
    if (blur_g > 0.1f) {
        int k = static_cast<int>(blur_g * 4) | 1;
        k = std::min(k, 31);
        cv::GaussianBlur(channels[1], channels[1], cv::Size(k, k), blur_g, blur_g);
    }
    
    // Merge channels
    cv::Mat blurred;
    cv::merge(channels, blurred);
    
    // Apply strength blending
    cv::Mat final;
    if (strength < 1.0f) {
        cv::addWeighted(src, 1.0 - strength, blurred, strength, 0, final);
    } else {
        final = blurred;
    }
    
    // Create output numpy array
    py::array_t<uint8_t> output({height, width, 4});
    py::buffer_info out_buf = output.request();
    
    // Copy result to output
    std::memcpy(out_buf.ptr, final.data, height * width * 4);
    
    return output;
}

PYBIND11_MODULE(blur_ext, m) {
    m.doc() = "Fast blur operations using C++ and OpenCV";
    
    m.def("blur_channel_fast", &blur_channel_fast,
          "Fast Gaussian blur on a single channel",
          py::arg("channel"),
          py::arg("kernel_size"),
          py::arg("sigma"));
    
    m.def("process_frame_fast", &process_frame_fast,
          "Fast frame processing with blur",
          py::arg("img_array"),
          py::arg("blur_b"),
          py::arg("blur_g"),
          py::arg("strength"));
}
