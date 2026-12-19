import re
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Chunk:
    id: str  # "<article>#<section-slug>", stable across restarts so eval labels can point at it
    article: str
    section: str
    text: str

    @property
    def search_text(self) -> str:
        # Section bodies often never repeat the topic named in their headings.
        return f"{self.article}: {self.section}. {self.text}"


def _slug(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")


def load_chunks(kb_dir: Path) -> list[Chunk]:
    """One chunk per '## ' section: the articles are written so a section is a self-contained answer."""
    chunks: list[Chunk] = []
    for path in sorted(kb_dir.glob("*.md")):
        head, *sections = re.split(r"^## ", path.read_text(encoding="utf-8"), flags=re.MULTILINE)
        article = head.strip().removeprefix("# ").strip()
        for section in sections:
            title, _, body = section.partition("\n")
            chunks.append(
                Chunk(f"{path.stem}#{_slug(title)}", article, title.strip(), " ".join(body.split()))
            )
    if not chunks:
        raise RuntimeError(f"no knowledge base sections found in {kb_dir}")
    return chunks
