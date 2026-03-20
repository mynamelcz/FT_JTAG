from setuptools import setup, find_packages

with open("README.md", "r", encoding="utf-8") as fh:
    long_description = fh.read()

setup(
    name="FT_JTAG",
    version="0.68",
    author="lcz",
    description="RISC-V JTAG debug interface library using FTDI devices",
    long_description=long_description,
    long_description_content_type="text/markdown",
    url="https://github.com/mynamelcz/FT_JTAG",
    packages=find_packages(),
    classifiers=[
        "Development Status :: 4 - Beta",
        "Intended Audience :: Developers",
        "Topic :: Software Development :: Embedded Systems",
        "Topic :: Software Development :: Debuggers",
        "License :: OSI Approved :: MIT License",
        "Programming Language :: Python :: 3",
        "Programming Language :: Python :: 3.8",
        "Programming Language :: Python :: 3.9",
        "Programming Language :: Python :: 3.10",
        "Programming Language :: Python :: 3.11",
        "Programming Language :: Python :: 3.12",
    ],
    python_requires=">=3.8",
    install_requires=[
        "ftd2xx>=1.3.0",
    ],
    entry_points={
        "console_scripts": [
            "ft-jtag-debug-server=FT_JTAG.api_server:main",
        ],
    },
    keywords="JTAG RISC-V debug FTDI embedded",
)
