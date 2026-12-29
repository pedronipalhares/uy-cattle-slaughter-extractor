"""Portable local paths for this extractor."""
import os
from pathlib import Path
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent


def load_environment():
    load_dotenv(ROOT / ".env", override=False)


def datasets_dir():
    return Path(os.getenv("DATASETS_DIR", ROOT / "datasets")).resolve()


def assets_dir():
    return Path(os.getenv("ASSETS_DIR", ROOT / "assets")).resolve()


def state_dir():
    return ROOT / "runtime"


def dashboard_root():
    return ROOT
