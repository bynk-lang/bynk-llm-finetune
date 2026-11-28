import argparse
import json
import re
import subprocess
import tempfile
from pathlib import Path

from openai import OpenAI

from config.prompts import BYNK_SYSTEM_PROMPT

FENCE_RE = re.compile(r"```(?:bynk)?\s*\n(.*?)```", re.DOTALL | re.IGNORECASE)


def extract_bynk_code(text: str) -> str:
    match = FENCE_RE.search(text)
    if match:
        return match.group(1).strip()
    return text.strip()


def check_bynk_code(code: str, timeout: int = 10) -> tuple[bool, str]:
    with tempfile.TemporaryDirectory() as tmpdir:
        tmp_path = Path(tmpdir)
        (tmp_path / "bynk.toml").write_text('[project]\nname = "eval_check"\n', encoding="utf-8")
        src = tmp_path / "main.bynk"
        src.write_text(code.strip() + "\n", encoding="utf-8")
        proc = subprocess.run(
            ["bynk", "check", str(src)],
            cwd=tmpdir,
            capture_output=True,
            text=True,
            timeout=timeout,
        )
        return proc.returncode == 0, (proc.stdout + "\n" + proc.stderr).strip()


def generate_via_server(base_url: str, model: str, prompt: str) -> str:
    client = OpenAI(base_url=base_url, api_key="lm-studio")
    resp = client.chat.completions.create(
        model=model,
        temperature=0.1,
        max_tokens=1024,
        messages=[
            {"role": "system", "content": BYNK_SYSTEM_PROMPT},
            {"role": "user", "content": prompt},
        ],
    )
    return resp.choices[0].message.content or ""


def main():
    parser = argparse.ArgumentParser(description="Evaluate Bynk generation pass rate with `bynk check`.")
    parser.add_argument("--dataset", type=Path, default=Path("data/valid.jsonl"))
    parser.add_argument("--base-url", type=str, default="http://localhost:1234/v1")
    parser.add_argument("--model", type=str, required=True, help="Model identifier in LM Studio / server.")
    parser.add_argument("--limit", type=int, default=25)
    args = parser.parse_args()

    if not args.dataset.exists():
        raise SystemExit(f"Dataset not found: {args.dataset}")

    prompts: list[str] = []
    with args.dataset.open("r", encoding="utf-8") as f:
        for line in f:
            if not line.strip():
                continue
            row = json.loads(line)
            msgs = row.get("messages", [])
            user_msgs = [m["content"] for m in msgs if m.get("role") == "user"]
            if user_msgs:
                prompts.append(user_msgs[-1])
            if len(prompts) >= args.limit:
                break

    passed = 0
    total = len(prompts)

    for idx, prompt in enumerate(prompts, start=1):
        raw_out = generate_via_server(args.base_url, args.model, prompt)
        code = extract_bynk_code(raw_out)
        ok, diag = check_bynk_code(code)
        if ok:
            passed += 1
            status = "PASS"
        else:
            status = "FAIL"
        print(f"[{idx}/{total}] {status}: {prompt[:65]}...")
        if not ok:
            first_err = diag.splitlines()[0] if diag else "unknown error"
            print(f"    diag: {first_err}")

    rate = (passed / total * 100.0) if total else 0.0
    print(f"\nPass@1 `bynk check`: {passed}/{total} ({rate:.1f}%)")


if __name__ == "__main__":
    main()
    