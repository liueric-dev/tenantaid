"""Settings and paths. Keys are read from the repo-root .env and never logged."""
import os
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
VAR = ROOT / "var"  # build outputs (SQLite file, caches, results); git-ignored
DB_PATH = VAR / "tenant.db"

load_dotenv(ROOT / ".env")

# The model, and who serves it. Every model call goes through app/llm.py. Chosen in Task 004 from the trial in
# eval/results/deepseek-trial.md. Before deploying, decide who serves production traffic: DeepSeek's own API is run
# from China. Changing host is this URL (and the key).
MODEL = "deepseek-flash"
LLM_BASE_URL = "https://api.deepseek.com"
MODEL_TIMEOUT_S = 60
# Thinking per kind of job, as measured in the trial: photos read better with some thinking; text doesn't need it.
PHOTO_THINKING = "low"
TEXT_THINKING = "off"
# Bump when the proposing prompt changes, so cached evaluation results are not reused.
# p1: "list only the problems that are clearly visible" (74% exact on 220 dev photos with Gemini). p2: "list every
# problem that is visible" scored 69%, with more false reports, so p1 was kept.
PROPOSE_VERSION = "p1"

REQUIRED_KEYS = ["DEEPSEEK_API_KEY", "NYC_OPENDATA_APP_TOKEN"]


def key(name: str) -> str:
    value = os.environ.get(name, "")
    if not value:
        raise RuntimeError(f"{name} is not set. Add it to {ROOT / '.env'} (see .env.example).")
    return value


def missing_keys() -> list[str]:
    return [k for k in REQUIRED_KEYS if not os.environ.get(k)]
