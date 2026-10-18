"""
Ask Argon - Helper utility for PitchBox Orchestrator
Delegates heavy code generation tasks to models/gemini-4-argon using the official google-genai SDK.
"""

import argparse
import os
import sys
from pathlib import Path
from dotenv import load_dotenv

# Load environment variables (.env)
load_dotenv()

DEFAULT_MODEL = "gemini-4-argon"


def get_client():
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        sys.stderr.write("Error: GEMINI_API_KEY environment variable is not set.\n")
        sys.exit(1)
    
    try:
        from google import genai
        return genai.Client(api_key=api_key)
    except ImportError:
        sys.stderr.write("Error: 'google-genai' package is not installed. Run `pip install google-genai`.\n")
        sys.exit(1)


def assemble_context(file_paths: list[str]) -> str:
    """Read and format content from context files."""
    context_blocks = []
    for fp in file_paths:
        p = Path(fp)
        if not p.is_file():
            sys.stderr.write(f"Warning: Context file not found: {fp}\n")
            continue
        try:
            content = p.read_text(encoding="utf-8")
            context_blocks.append(f"### Context File: {fp}\n```\n{content}\n```\n")
        except Exception as e:
            sys.stderr.write(f"Warning: Failed to read {fp}: {e}\n")
    return "\n".join(context_blocks)


def ask_argon(
    prompt: str,
    context_files: list[str] = None,
    system_instruction: str = None,
    model: str = DEFAULT_MODEL,
) -> str:
    """Send prompt and context files to gemini-4-argon."""
    client = get_client()

    contents = []

    if context_files:
        context_str = assemble_context(context_files)
        if context_str:
            contents.append(f"REFERENCE / CONTEXT FILES:\n\n{context_str}\n\n---\n")

    contents.append(prompt)

    config = {}
    if system_instruction:
        from google.genai import types
        config["system_instruction"] = system_instruction

    try:
        if config:
            from google.genai import types
            gen_config = types.GenerateContentConfig(**config)
            response = client.models.generate_content(
                model=model,
                contents=contents,
                config=gen_config,
            )
        else:
            response = client.models.generate_content(
                model=model,
                contents=contents,
            )
        return response.text or ""
    except Exception as e:
        sys.stderr.write(f"Error calling {model}: {e}\n")
        sys.exit(1)


def main():
    parser = argparse.ArgumentParser(description="Query gemini-4-argon with context files.")
    parser.add_argument("--prompt", "-p", type=str, help="Instruction or prompt to send.")
    parser.add_argument("--prompt-file", "-pf", type=str, help="Path to file containing prompt text.")
    parser.add_argument("--files", "-f", nargs="*", default=[], help="List of context file paths.")
    parser.add_argument("--system", "-s", type=str, default=None, help="System instruction.")
    parser.add_argument("--output", "-o", type=str, default=None, help="File path to save response.")
    parser.add_argument("--model", "-m", type=str, default=DEFAULT_MODEL, help=f"Model name (default: {DEFAULT_MODEL}).")

    args = parser.parse_args()

    # Determine prompt content
    prompt_text = ""
    if args.prompt_file:
        p_path = Path(args.prompt_file)
        if not p_path.is_file():
            sys.stderr.write(f"Error: Prompt file not found: {args.prompt_file}\n")
            sys.exit(1)
        prompt_text = p_path.read_text(encoding="utf-8")
    elif args.prompt:
        prompt_text = args.prompt
    elif not sys.stdin.isatty():
        prompt_text = sys.stdin.read()
    else:
        sys.stderr.write("Error: Please provide --prompt, --prompt-file, or pipe input via stdin.\n")
        sys.exit(1)

    result = ask_argon(
        prompt=prompt_text,
        context_files=args.files,
        system_instruction=args.system,
        model=args.model,
    )

    if args.output:
        out_path = Path(args.output)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(result, encoding="utf-8")
        print(f"Response written to: {args.output}")
    else:
        print(result)


if __name__ == "__main__":
    main()
