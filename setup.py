# Project metadata now lives in pyproject.toml (PEP 621).
# This thin shim remains only for tooling that still invokes setup.py directly
# (e.g. `python setup.py ...` or older pip/build chains).
from setuptools import setup

setup()
