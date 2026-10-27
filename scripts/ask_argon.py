#!/usr/bin/env python3
"""
ask_argon.py — Lightweight helper to delegate code generation to models/gemini-4-argon.

Usage:
  python scripts/ask_argon.py --prompt "Your prompt here"
  python scripts/ask_argon.py --prompt-file prompts/my_prompt.txt --context file1.py file2.md
  python scripts/ask_argon.py --prompt "Build X" --context AGENTS.md Doc/SAD.md --output out.txt
"""
import argparse
import os
import sys
from pathlib import Path

def load_env():
    """Load .env from project root (one level up from scripts/)."""
    env_path = Path(__file__).parent.parent / ".env"
    if env_path.exists():
        with open(env_path, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith("#") and "=" in line:
                    key, _, val = line.partition("=")
                    os.environ.setdefault(key.strip(), val.strip())

def build_context_xml(context_files: list[str]) -> str:
    """Wrap each context file in <file path="...">...</file> XML tags."""
    parts = []
    for path_str in context_files:
        p = Path(path_str)
        if not p.exists():
            print(f"[WARN] Context file not found, skipping: {path_str}", file=sys.stderr)
            continue
        try:
            content = p.read_text(encoding="utf-8", errors="replace")
            parts.append(f'<file path="{p.as_posix()}">\n{content}\n</file>')
        except Exception as e:
            print(f"[WARN] Could not read {path_str}: {e}", file=sys.stderr)
    return "\n\n".join(parts)

def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    if hasattr(sys.stderr, "reconfigure"):
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")

    load_env()

    parser = argparse.ArgumentParser(description="Send a prompt (+ optional context files) to models/gemini-4-argon.")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--prompt", type=str, help="Inline prompt string.")
    group.add_argument("--prompt-file", type=str, help="Path to a plain-text file containing the prompt.")
    parser.add_argument("--context", nargs="*", default=[], metavar="FILE",
                        help="List of local file paths to include as XML-tagged context.")
    parser.add_argument("--model", type=str, default="models/gemini-4-argon",
                        help="Gemini model to use (default: models/gemini-4-argon).")
    parser.add_argument("--output", type=str, default=None,
                        help="Optional file path to save the full response text.")
    parser.add_argument("--max-tokens", type=int, default=65536,
                        help="Max output tokens (default: 65536).")
    args = parser.parse_args()

    # Resolve prompt text
    if args.prompt:
        prompt_text = args.prompt
    else:
        pf = Path(args.prompt_file)
        if not pf.exists():
            print(f"[ERROR] Prompt file not found: {args.prompt_file}", file=sys.stderr)
            sys.exit(1)
        prompt_text = pf.read_text(encoding="utf-8")

    # Build full message
    api_key = os.environ.get("GEMINI_API_KEY", "")
    if not api_key:
        print("[ERROR] GEMINI_API_KEY is not set in environment or .env", file=sys.stderr)
        sys.exit(1)

    context_xml = build_context_xml(args.context) if args.context else ""
    full_prompt = f"{context_xml}\n\n{prompt_text}".strip() if context_xml else prompt_text

    # Call Gemini API via google-genai SDK
    try:
        from google import genai
        from google.genai import types
    except ImportError:
        print("[ERROR] google-genai not installed. Run: pip install google-genai", file=sys.stderr)
        sys.exit(1)

    client = genai.Client(api_key=api_key)

    print(f"[INFO] Sending to {args.model} ({len(full_prompt):,} chars)...", file=sys.stderr)

    response = client.models.generate_content(
        model=args.model,
        contents=full_prompt,
        config=types.GenerateContentConfig(
            max_output_tokens=args.max_tokens,
            temperature=0.2,
        ),
    )

    result_text = response.text

    if args.output:
        out_path = Path(args.output)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(result_text, encoding="utf-8")
        print(f"[INFO] Response saved to {args.output}", file=sys.stderr)

    print(result_text)

if __name__ == "__main__":
    main()
