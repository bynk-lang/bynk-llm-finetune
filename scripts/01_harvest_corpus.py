import argparse
import json
import re
from pathlib import Path

FENCED_BYNK_RE = re.compile(r"```(?:bynk)\s*\n(.*?)```", re.DOTALL | re.IGNORECASE)


def infer_prompt_from_path(file_path: Path, repo_root: Path, index: int | None = None) -> str:
    rel = file_path.relative_to(repo_root)
    stem = file_path.stem.replace("-", " ").replace("_", " ")
    parent = rel.parent.as_posix()
    suffix = f" (example {index + 1})" if index is not None else ""
    if parent and parent != ".":
        return f"Write Bynk code for `{parent}/{file_path.name}` ({stem}){suffix}."
    return f"Write Bynk code for `{file_path.name}` ({stem}){suffix}."


def harvest_repo(repo_dir: Path) -> list[dict]:
    records: list[dict] = []
    if not repo_dir.exists():
        print(f"Skipping missing path: {repo_dir}")
        return records

    # 1. Standalone .bynk files
    for bynk_file in sorted(repo_dir.rglob("*.bynk")):
        # Skip build/dependency/target directories if present
        if any(part in {"node_modules", "target", ".git", "dist"} for part in bynk_file.parts):
            continue
        code = bynk_file.read_text(encoding="utf-8", errors="replace").strip()
        if not code:
            continue
        records.append({
            "source": f"{repo_dir.name}:{bynk_file.relative_to(repo_dir)}",
            "kind": "bynk_file",
            "prompt": infer_prompt_from_path(bynk_file, repo_dir),
            "code": code,
        })

    # 2. Fenced ```bynk blocks inside Markdown docs/guides/books
    for md_file in sorted(repo_dir.rglob("*.md")):
        if any(part in {"node_modules", "target", ".git"} for part in md_file.parts):
            continue
        text = md_file.read_text(encoding="utf-8", errors="replace")
        matches = [m.group(1).strip() for m in FENCED_BYNK_RE.finditer(text) if m.group(1).strip()]
        for idx, block in enumerate(matches):
            records.append({
                "source": f"{repo_dir.name}:{md_file.relative_to(repo_dir)}#{idx + 1}",
                "kind": "markdown_block",
                "prompt": infer_prompt_from_path(md_file, repo_dir, idx),
                "code": block,
            })

    return records


def main():
    parser = argparse.ArgumentParser(description="Harvest .bynk snippets from local Bynk repos/docs.")
    parser.add_argument(
        "paths",
        nargs="+",
        type=Path,
        help="Paths to local clones of Bynk repos or documentation folders.",
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=Path("data/raw/harvested.jsonl"),
        help="Output JSONL path.",
    )
    args = parser.parse_args()

    all_records: list[dict] = []
    for p in args.paths:
        found = harvest_repo(p.resolve())
        print(f"Harvested {len(found)} items from {p}")
        all_records.extend(found)

    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("w", encoding="utf-8") as f:
        for rec in all_records:
            f.write(json.dumps(rec) + "\n")

    print(f"Total harvested records written to {args.out}: {len(all_records)}")


if __name__ == "__main__":
    main()
    