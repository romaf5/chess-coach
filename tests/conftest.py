"""Tests run against a throwaway profile, never your real progress."""

import os
import tempfile

os.environ["COACH_DATA"] = tempfile.mkdtemp(prefix="coach-test-")
