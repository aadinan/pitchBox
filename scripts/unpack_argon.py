"""
Unpacks files from Argon's output using === FILE: <path> === delimiters.
"""

import re
import sys
from pathlib import Path


def unpack_output(file_path: str):
    p = Path(file_path)
    if not p.is_file():
        print(f"Error: {file_path} not found.")
        sys.exit(1)

    content = p.read_text(encoding="utf-8")
    
    # Pattern to match === FILE: <path> ===\n<content>\n=== END FILE ===
    pattern = re.compile(
        r"===\s*FILE:\s*([^\s\n\r]+)\s*===\r?\n(.*?)\r?\n===\s*END FILE\s*===",
        re.DOTALL
    )

    matches = pattern.findall(content)
    if not matches:
        # Fallback to alternate matching if END FILE wasn't used strictly
        pattern_fallback = re.compile(
            r"===\s*FILE:\s*([^\s\n\r]+)\s*===\r?\n(.*?)(?====\s*FILE:|\Z)",
            re.DOTALL
        )
        matches = pattern_fallback.findall(content)

    print(f"Found {len(matches)} files to unpack.")

    for target_path_str, file_content in matches:
        target_path = Path(target_path_str.strip())
        target_path.parent.mkdir(parents=True, exist_ok=True)
        # Strip potential markdown code fences if wrapped inside
        cleaned = file_content.strip()
        if cleaned.startswith("```"):
            lines = cleaned.splitlines()
            if lines[0].startswith("```"):
                lines = lines[1:]
            if lines and lines[-1].startswith("```"):
                lines = lines[:-1]
            cleaned = "\n".join(lines)
            
        target_path.write_text(cleaned + "\n", encoding="utf-8")
        print(f"  Wrote: {target_path_str} ({len(cleaned)} bytes)")


if __name__ == "__main__":
    src = sys.argv[1] if len(sys.argv) > 1 else "scripts/argon_pwa_output.txt"
    unpack_output(src)
