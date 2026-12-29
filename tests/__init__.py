"""Test settings, applied before the app is imported."""
import os
import tempfile

# Always a throwaway database: seeding wipes it. TEST_DATABASE_URL overrides.
os.environ["DATABASE_URL"] = os.getenv(
    "TEST_DATABASE_URL", "sqlite:///" + os.path.join(tempfile.mkdtemp(), "test.db"))
os.environ["SEED_PASSWORD"] = "test-only-password"
