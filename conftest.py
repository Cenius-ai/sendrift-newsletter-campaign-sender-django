"""Pytest configuration hook: keep the test suite fast without touching runtime settings."""
import os

# Swap in a cheap password hasher for throwaway test users only.
os.environ.setdefault("SENDRIFT_FAST_HASHERS", "1")
