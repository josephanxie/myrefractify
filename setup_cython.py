# Build script for Cython blur module
from setuptools import setup, Extension
from Cython.Build import cythonize
import numpy as np

extensions = [
    Extension(
        "blur_cython",
        ["blur_cython.pyx"],
        include_dirs=[np.get_include()],
    )
]

setup(
    name="blur_cython",
    ext_modules=cythonize(extensions, compiler_directives={'language_level': "3"}),
)
