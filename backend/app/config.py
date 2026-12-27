import os
from pathlib import Path
from dotenv import load_dotenv

# Find backend directory
BASE_DIR = Path(__file__).resolve().parents[2]

# Load environment variables
load_dotenv(BASE_DIR / ".env")

# Get Neon connection string
DATABASE_URL = os.getenv("DATABASE_URL")

if not DATABASE_URL:
    raise RuntimeError("DATABASE_URL is missing from .env")

# P1 - Perception & Speech service (see API_CONTRACT_p1.md)
P1_BASE_URL = os.getenv("P1_BASE_URL", "http://127.0.0.1:8001").rstrip("/")
# P1 loads its models lazily on the first request -> contract says 180 s
P1_TIMEOUT_S = float(os.getenv("P1_TIMEOUT_S", "180"))