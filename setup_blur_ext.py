# Build script for blur_ext C++ extension
from setuptools import setup, Extension
from setuptools.command.build_ext import build_ext
import sys
import os
import pybind11

# OpenCV paths (adjust if needed)
opencv_include = r"C:\opencv\build\include"
opencv_lib = r"C:\opencv\build\x64\vc16\lib"

class get_pybind_include:
    def __str__(self):
        return pybind11.get_include()

ext_modules = [
    Extension(
        'blur_ext',
        ['blur_ext.cpp'],
        include_dirs=[
            get_pybind_include(),
            opencv_include,
        ],
        library_dirs=[opencv_lib],
        libraries=['opencv_world4100'],  # Adjust version number
        language='c++',
        extra_compile_args=['/O2', '/std:c++17'] if sys.platform == 'win32' else ['-O3', '-std=c++17'],
    ),
]

setup(
    name='blur_ext',
    version='1.0',
    author='Refractify',
    description='Fast blur extension',
    ext_modules=ext_modules,
    zip_safe=False,
)
