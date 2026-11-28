import json
import random
import subprocess
import tempfile
from pathlib import Path

SYSTEM_PROMPT = (
    "You are an expert Bynk programmer. Write valid, idiomatic Bynk code "
    "that passes `bynk check`."
)


def check_bynk_code(code: str, timeout: int = 10) -> tuple[bool, str]:
    """Run `bynk check` on a snippet in an isolated temp directory."""
    with tempfile.TemporaryDirectory() as tmpdir:
        tmp_path = Path(tmpdir)
        # Minimal bynk.toml so single-file/unit checks have a project root
        (tmp_path / "bynk.toml").write_text('[project]\nname = "verify_proj"\n')
        src_file = tmp_path / "main.bynk"
        src_file.write_text(code.strip() + "\n")

        proc = subprocess.run(
            ["bynk", "check", str(src_file)],
            cwd=tmpdir,
            capture_output=True,
            text=True,
            timeout=timeout,
        )
        output = (proc.stdout + "\n" + proc.stderr).strip()
        return proc.returncode == 0, output


def format_bynk_code(code: str, timeout: int = 10) -> str:
    """Format valid Bynk code via `bynk fmt -` if available."""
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
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_prompt.strip()},
            {"role": "assistant", "content": assistant_code.strip()},
        ]
    }


def main():
    candidates_path = Path("data/raw/candidates.jsonl")
    out_dir = Path("data")
    out_dir.mkdir(parents=True, exist_ok=True)

    verified = []
    rejected = 0

    with candidates_path.open() as f:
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

    random.Random(42).shuffle(verified)
    split_idx = max(1, int(len(verified) * 0.9)) if len(verified) > 1 else len(verified)
    train_set = verified[:split_idx]
    valid_set = verified[split_idx:]

    with (out_dir / "train.jsonl").open("w") as f:
        for row in train_set:
            f.write(json.dumps(row) + "\n")

    with (out_dir / "valid.jsonl").open("w") as f:
        for row in valid_set:
            f.write(json.dumps(row) + "\n")

    print(f"Verified: {len(verified)} | Rejected by `bynk check`: {rejected}")
    print(f"Wrote {len(train_set)} train and {len(valid_set)} valid records.")


if __name__ == "__main__":
    main()
    