from pathlib import Path
import argparse


def parse(path: Path) -> list[tuple[str, str, str]]:
    """Split Markdown into one database row per level-two heading."""
    entries = []
    for block in path.read_text(encoding="utf-8").split("\n## ")[1:]:
        title, _, content = block.partition("\n")
        if not title.strip() or not content.strip():
            raise ValueError(f"Empty knowledge entry in {path.name}")
        entries.append((path.stem, title.strip(), content.strip()))
    return entries


def main(*, overwrite: bool = False) -> None:
    from app import db

    root = Path(__file__).resolve().parents[1] / "knowledge_base"
    rows = [row for path in sorted(root.glob("*.md")) for row in parse(path)]
    if not rows:
        raise ValueError("Knowledge base has no entries")
    with db.connect() as conn, conn.transaction(), conn.cursor() as cursor:
        conflict = (
            "on conflict (section, title) do update set content = excluded.content, updated_at = now()"
            if overwrite else "on conflict (section, title) do nothing"
        )
        cursor.executemany(
            "insert into knowledge_base (section, title, content) values (%s, %s, %s) " + conflict,
            rows,
        )
    mode = "overwrite enabled" if overwrite else "existing entries preserved"
    print(f"Seeded up to {len(rows)} knowledge entries ({mode})")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Load knowledge articles without replacing maintained content by default.")
    parser.add_argument("--overwrite", action="store_true", help="Explicitly replace matching database articles with repository content")
    main(overwrite=parser.parse_args().overwrite)
