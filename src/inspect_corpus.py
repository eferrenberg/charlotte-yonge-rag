from pathlib import Path

DATA_DIR = Path(__file__).resolve().parents[1] / "data" / "raw"

for path in sorted(DATA_DIR.glob("*.txt")):
    text = path.read_text(encoding="utf-8-sig")

    print(f"\n{'=' * 60}")
    print(f"File: {path.name}")
    print(f"Characters: {len(text):,}")
    print(f"Words: {len(text.split()):,}")
    print(f"Lines: {len(text.splitlines()):,}")
    print("\nFirst 2,000 characters:\n")
    print(text[:2000])