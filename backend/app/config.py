import os
from dataclasses import dataclass
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
KEY_PLACEHOLDER = "replace-with-your-key"


def load_env_file(path: Path = BACKEND_DIR / ".env") -> None:
    """Minimal KEY=value loader; real environment variables take precedence."""
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        key, sep, value = line.partition("=")
        if sep and not key.lstrip().startswith("#"):
            os.environ.setdefault(key.strip(), value.strip())


@dataclass(frozen=True)
class Settings:
    provider: str = "extractive"
    anthropic_model: str = "claude-opus-5-5"
    embed_model: str = "BAAI/bge-small-en-v1.5"
    model_cache: Path = BACKEND_DIR / ".models"
    kb_dir: Path = BACKEND_DIR / "kb"
    db_path: Path = BACKEND_DIR / "data" / "reviews.db"
    static_dir: Path = BACKEND_DIR.parent / "frontend" / "dist"
    top_k: int = 4
    # Abstention gates, calibrated on the "dev" half of eval/questions.jsonl
    # (python eval/run_eval.py prints the sweep).
    min_similarity: float = 0.64
    min_coverage: float = 0.14

    @classmethod
    def from_env(cls) -> "Settings":
        load_env_file()
        return cls(
            provider=os.environ.get("SUPPORT_PROVIDER", cls.provider),
            anthropic_model=os.environ.get("ANTHROPIC_MODEL", cls.anthropic_model),
            db_path=Path(os.environ.get("SUPPORT_DB", cls.db_path)),
        )
