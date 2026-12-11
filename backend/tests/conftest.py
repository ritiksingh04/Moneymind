import os
import sys
from pathlib import Path

os.environ.setdefault("JWT_SECRET", "test-secret-that-is-long-enough-for-hs256")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
