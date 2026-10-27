"""
Unpacks files from Argon's output using === FILE: <path> === delimiters or <file path="...">...</file> XML tags.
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
    
    # 1. Try === FILE: <path> ===\n<content>\n=== END FILE ===
    pattern = re.compile(
        r"===\s*FILE:\s*([^\s\n\r]+)\s*===\r?\n(.*?)\r?\n===\s*END FILE\s*===",
        re.DOTALL
    )
    matches = pattern.findall(content)

    # 2. Try XML style <file path="...">...</file>
    if not matches:
        pattern_xml = re.compile(
            r'<file\s+path=["\']([^"\']+)["\']>\r?\n(.*?)\r?\n</file>',
            re.DOTALL
        )
        matches = pattern_xml.findall(content)

    # 3. Fallback to alternate matching if END FILE wasn't used strictly
    if not matches:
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
    if len(sys.argv) < 2:
        print("Usage: python unpack_argon.py <path_to_argon_output.txt>")
        sys.exit(1)

    unpack_output(sys.argv[1])
