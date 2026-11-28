import argparse
import json
import os
import subprocess
import tempfile
from pathlib import Path

from openai import OpenAI

from config.prompts import REPAIR_SYSTEM_PROMPT, SYNTHESIS_SYSTEM_PROMPT


def check_bynk_code(code: str, timeout: int = 10) -> tuple[bool, str]:
    with tempfile.TemporaryDirectory() as tmpdir:
        tmp_path = Path(tmpdir)
        (tmp_path / "bynk.toml").write_text('[project]\nname = "synth_check"\n', encoding="utf-8")
        src = tmp_path / "main.bynk"
        src.write_text(code.strip() + "\n", encoding="utf-8")
        try:
            proc = subprocess.run(
                ["bynk", "check", str(src)],
                cwd=tmpdir,
                capture_output=True,
                text=True,
                timeout=timeout,
            )
            return proc.returncode == 0, (proc.stdout + "\n" + proc.stderr).strip()
        except FileNotFoundError:
            # If `bynk` CLI isn't in PATH yet during dry runs, skip local check
            return True, "bynk CLI not found; skipped pre-check"


def load_reference_context(harvested_path: Path, max_chars: int = 24000) -> str:
    if not harvested_path.exists():
        return ""
    chunks: list[str] = []
    total = 0
    with harvested_path.open("r", encoding="utf-8") as f:
        for line in f:
            if not line.strip():
                continue
            rec = json.loads(line)
            snippet = f"--- SOURCE: {rec['source']} ---\n{rec['code']}\n"
            if total + len(snippet) > max_chars:
                break
            chunks.append(snippet)
            total += len(snippet)
    return "\n".join(chunks)


def main():
    parser = argparse.ArgumentParser(description="Synthesize Bynk prompt/code pairs.")
    parser.add_argument("--harvested", type=Path, default=Path("data/raw/harvested.jsonl"))
    parser.add_argument("--out", type=Path, default=Path("data/raw/candidates.jsonl"))
    parser.add_argument("--count", type=int, default=50, help="Number of synthetic pairs to generate.")
    parser.add_argument("--model", type=str, default="gpt-4o-mini")
    parser.add_argument("--base-url", type=str, default=os.environ.get("OPENAI_BASE_URL"))
    parser.add_argument("--repair-errors", action="store_true", help="Ask model to fix `bynk check` errors once.")
    args = parser.parse_args()

    api_key = os.environ.get("OPENAI_API_KEY")
    if not api_key:
        raise SystemExit("Set OPENAI_API_KEY before running 02_synthesize_pairs.py")

    client = OpenAI(api_key=api_key, base_url=args.base_url) if args.base_url else OpenAI(api_key=api_key)
    ref_context = load_reference_context(args.harvested)

    topics = [
        "refined types with string length and non-empty predicates",
        "domain records, enums, and union types",
        "pure functions and contract checks",
        "application contexts and service definitions",
        "stateful agents and message/event handling",
        "capability declarations and provider wiring",
        "validation and error handling patterns",
        "small end-to-end Bynk modules combining types and a service",
    ]

    args.out.parent.mkdir(parents=True, exist_ok=True)
    written = 0

    with args.out.open("a", encoding="utf-8") as out_f:
        for i in range(args.count):
            topic = topics[i % len(topics)]
            user_msg = (
                f"Reference Bynk examples:\n{ref_context}\n\n"
                f"Create example #{i + 1} focusing on: {topic}. "
                "Make the prompt specific and realistic, and ensure the Bynk code is complete."
            )
            resp = client.chat.completions.create(
                model=args.model,
                temperature=0.7,
                response_format={"type": "json_object"},
                messages=[
                    {"role": "system", "content": SYNTHESIS_SYSTEM_PROMPT},
                    {"role": "user", "content": user_msg},
                ],
            )
            raw_content = resp.choices[0].message.content or "{}"
            try:
                payload = json.loads(raw_content)
                prompt = str(payload["prompt"]).strip()
                code = str(payload["code"]).strip()
            except (KeyError, json.JSONDecodeError):
                continue

            ok, diag = check_bynk_code(code)
            if not ok and args.repair_errors:
                repair_msg = (
                    f"Prompt: {prompt}\n\n"
                    f"Initial Bynk code:\n{code}\n\n"
                    f"`bynk check` output:\n{diag}"
                )
                r_resp = client.chat.completions.create(
                    model=args.model,
                    temperature=0.2,
                    response_format={"type": "json_object"},
                    messages=[
                        {"role": "system", "content": REPAIR_SYSTEM_PROMPT},
                        {"role": "user", "content": repair_msg},
                    ],
                )
                try:
                    r_payload = json.loads(r_resp.choices[0].message.content or "{}")
                    if "code" in r_payload and str(r_payload["code"]).strip():
                        code = str(r_payload["code"]).strip()
                        if "prompt" in r_payload and str(r_payload["prompt"]).strip():
                            prompt = str(r_payload["prompt"]).strip()
                except json.JSONDecodeError:
                    pass

            record = {"prompt": prompt, "code": code, "topic": topic}
            out_f.write(json.dumps(record) + "\n")
            written += 1
            print(f"[{written}/{args.count}] Generated ({topic})")

    print(f"Done. Wrote {written} candidate pairs to {args.out}")


if __name__ == "__main__":
    main()
    