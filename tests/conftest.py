"""Shared pytest configuration: Hypothesis profiles for the fuzz tests.

default   300 examples per property, deterministic (used by `pytest` and CI)
thorough  5,000 examples per property: HYPOTHESIS_PROFILE=thorough pytest -m fuzz
"""

import os

from hypothesis import settings

settings.register_profile("default", max_examples=300, derandomize=True, database=None, deadline=None)
settings.register_profile("thorough", max_examples=5000, derandomize=True, database=None, deadline=None)
settings.load_profile(os.environ.get("HYPOTHESIS_PROFILE", "default"))
