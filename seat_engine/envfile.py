"""Load ANTHROPIC_API_KEY (and other settings) from a local .env file if not already set.
The .env file stays on this machine: never commit it, never put it in the submission zip."""
import os

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def load_env(path: str = os.path.join(_ROOT, ".env")) -> bool:
    if not os.path.exists(path):
        return False
    with open(path, encoding="utf-8-sig") as fh:
        for line in fh:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, _, value = line.partition("=")
            key, value = key.strip(), value.strip().strip('"').strip("'")
            if key and value and not os.environ.get(key):
                os.environ[key] = value
    return True


load_env()
