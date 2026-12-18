# Optional: compile _udp_fast.c C extension for higher UDP throughput
# Usage: python3 setup_udp.py build_ext --inplace
from setuptools import setup, Extension

setup(
    name="_udp_fast",
    version="1.0",
    ext_modules=[Extension("_udp_fast", sources=["_udp_fast.c"], extra_compile_args=["-O3"])],
)
