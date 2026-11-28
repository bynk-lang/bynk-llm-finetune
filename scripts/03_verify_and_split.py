import argparse
import json
import random
import subprocess
import tempfile
from pathlib import Path

from config.prompts import BYNK_SYSTEM_PROMPT


def check_bynk_code(code: str, timeout: int = 10) -> tuple[bool, str]:
    """Run `bynk check` against a temporary `src/` project directory."""
    with tempfile.TemporaryDirectory() as tmpdir:
        tmp_path = Path(tmpdir)
        (tmp_path / "bynk.toml").write_text(
            '[project]\nname = "verify_proj"\n', encoding="utf-8"
        )
        src_dir = tmp_path / "src"
        src_dir.mkdir(parents=True, exist_ok=True)
        (src_dir / "main.bynk").write_text(code.strip() + "\n", encoding="utf-8")

        proc = subprocess.run(
            ["bynk", "check", str(src_dir)],
            cwd=tmpdir,
            capture_output=True,
            text=True,
            timeout=timeout,
        )
        output = (proc.stdout + "\n" + proc.stderr).strip()
        return proc.returncode == 0, output

    
def format_bynk_code(code: str, timeout: int = 10) -> str:
    proc = subprocess.run(
        ["bynk", "fmt", "-"],
        input=code.strip() + "\n",
        capture_output=True,
        text=True,
        timeout=timeout,
    )
    return proc.stdout.strip() if proc.returncode == 0 else code.strip()


def to_chat_record(user_prompt: str, assistant_code: str) -> dict:
    return {
        "messages": [
            {"role": "system", "content": BYNK_SYSTEM_PROMPT},
            {"role": "user", "content": user_prompt.strip()},
            {"role": "assistant", "content": assistant_code.strip()},
        ]
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", type=Path, default=Path("data/raw/candidates.jsonl"))
    parser.add_argument("--show-errors", type=int, default=3, help="Print first N compiler errors.")
    args = parser.parse_args()

    out_dir = Path("data")
    out_dir.mkdir(parents=True, exist_ok=True)

    verified = []
    rejected = 0

    with args.input.open(encoding="utf-8") as f:
        for line in f:
            if not line.strip():
                continue
            item = json.loads(line)
            prompt = item["prompt"]
            code = item["code"]

            ok, diag = check_bynk_code(code)
            if ok:
                clean_code = format_bynk_code(code)
                verified.append(to_chat_record(prompt, clean_code))
            else:
                rejected += 1
                if rejected <= args.show_errors:
                    print(f"\n--- Rejected #{rejected} ({item.get('source', item.get('topic', 'candidate'))}) ---")
                    print(diag or "(no stderr/stdout)")

    random.Random(42).shuffle(verified)
    split_idx = max(1, int(len(verified) * 0.9)) if len(verified) > 1 else len(verified)
    train_set = verified[:split_idx]
    valid_set = verified[split_idx:]

    with (out_dir / "train.jsonl").open("w", encoding="utf-8") as f:
        for row in train_set:
            f.write(json.dumps(row) + "\n")

    with (out_dir / "valid.jsonl").open("w", encoding="utf-8") as f:
        for row in valid_set:
            f.write(json.dumps(row) + "\n")

    print(f"\nVerified: {len(verified)} | Rejected by `bynk check`: {rejected}")
    print(f"Wrote {len(train_set)} train and {len(valid_set)} valid records.")


if __name__ == "__main__":
    main()
    