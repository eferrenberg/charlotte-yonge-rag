from pathlib import Path
import re

DATA_DIR = Path(__file__).resolve().parents[1] / "data" / "raw"

pattern = re.compile(
    r"^[ \t]*(?:CHAPTER|PART|VOLUME|VOL\.?)[ \t]+[IVXLCDM0-9]+\b[^\n]*",
    re.MULTILINE | re.IGNORECASE
)

for path in sorted(DATA_DIR.glob("*.txt")):
    text = path.read_text(encoding="utf-8-sig")
    matches = list(pattern.finditer(text))

    print(f"\n{'=' * 60}")
    print(path.name)
    print(f"Potential headings: {len(matches)}")

    for match in matches:
        print(match.group().strip())