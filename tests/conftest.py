"""Settings every test shares."""

import os

from hypothesis import settings


# Hypothesis profiles. "default" is every run. "thorough" searches far longer, for a change to the
# planner: HYPOTHESIS_PROFILE=thorough uv run poe test tests/test_properties.py. "mutation" is what
# mutmut runs, once per mutant. No deadline: each example writes files, and a busy disk makes
# timings meaningless.
settings.register_profile("default", max_examples=100, deadline=None)
settings.register_profile("mutation", max_examples=30, deadline=None)
settings.register_profile("thorough", max_examples=3_000, deadline=None)
settings.load_profile(os.environ.get("HYPOTHESIS_PROFILE", "default"))
