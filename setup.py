#!/usr/bin/env python3
"""Legacy setuptools shim — works on old Intel Macs (setuptools 58) AND modern systems.

Kept as setup.py (instead of pyproject [project] table / PEP 621) so `pip install`
works on machines with pre-61 setuptools — exactly the throttling Intel MacBooks
mac-pilot targets.
"""
from setuptools import setup

setup(
    name="mac-pilot",
    version="0.2.0",
    description="Zero-dependency macOS automation for AI agents",
    long_description=open("README.md", encoding="utf-8").read(),
    long_description_content_type="text/markdown",
    author="Lovre Mišlov",
    license="MIT",
    py_modules=["mac_pilot", "mac_pilot_mcp"],
    python_requires=">=3.9",
    entry_points={
        "console_scripts": [
            "mac-pilot=mac_pilot:main",
            "mac-pilot-mcp=mac_pilot_mcp:main",
        ],
    },
    classifiers=[
        "Programming Language :: Python :: 3",
        "Operating System :: MacOS",
        "License :: OSI Approved :: MIT License",
        "Topic :: Desktop Environment",
    ],
)
