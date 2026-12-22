import re
import json
import roman
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[1]
RAW_DIR = ROOT_DIR / "data" / "raw"
PROCESSED_DIR = ROOT_DIR / "data" / "processed"


def parse_numeral(numeral: str) -> int:
    numeral = numeral.strip().upper()
    if numeral.isdigit():
        return int(numeral)
    return roman.fromRoman(numeral)

def strip_gutenberg(text: str) -> str:
    start = re.search(
        r"^\*\*\* START OF THE PROJECT GUTENBERG EBOOK.*$",
        text,
        re.MULTILINE
    )

    end = re.search(
        r"^\*\*\* END OF THE PROJECT GUTENBERG EBOOK.*$",
        text,
        re.MULTILINE
    )

    if start is None or end is None or start.end() >= end.start():
        raise ValueError("Missing or invalid Gutenberg boundaries")

    return text[start.end():end.start()].strip()

HEADING_PATTERN = re.compile(
    r"^[ \t]*(CHAPTER|PART)[ \t]+([IVXLCDM]+|\d+)\.?[ \t]*$",
    re.MULTILINE
)

def strip_front_matter(text: str) -> str:
    match = HEADING_PATTERN.search(text)

    if match is None:
        raise ValueError("No valid headings found")

    return text[match.start():]

def extract_title(body: str) -> tuple[str | None, str]:
    """If the first non-blank line is an all-caps title (as in The Pillars of
    the House), split it off. Other books have no titles, so return None."""
    # Drop leading blank lines only, so the first line keeps its indentation.
    stripped = re.sub(r"\A(?:[ \t]*\n)+", "", body)
    first_line, _, rest = stripped.partition("\n")
    # A title is an all-caps line followed by a blank line. (An all-caps line
    # followed directly by more lines is verse, not a title.)
    if (any(c.isalpha() for c in first_line)
            and first_line.strip() == first_line.strip().upper()
            and re.match(r"[ \t]*(?:\n|\Z)", rest)):
        return first_line.strip().rstrip("."), rest
    return None, stripped

INDENTED_LINE = re.compile(r"^[ \t]{2,}\S", re.MULTILINE)

def normalize_whitespace(text: str) -> str:
    """Undo Gutenberg's hard line wrapping without destroying layout.

    Prose paragraphs have their wrapped lines joined with single spaces.
    Paragraphs containing indented lines (epigraphs, verse, letters, ads)
    are preformatted blocks and keep their line breaks and indentation.
    Paragraph breaks (blank lines) are kept as a single blank line."""
    paragraphs = []
    for block in re.split(r"\n(?:[ \t]*\n)+", text):
        lines = [line.rstrip() for line in block.split("\n") if line.strip()]
        if not lines:
            continue
        if INDENTED_LINE.search("\n".join(lines)):
            paragraphs.append("\n".join(lines))
        else:
            paragraphs.append(re.sub(r"\s+", " ", " ".join(lines)).strip())
    return "\n\n".join(paragraphs)

def extract_chapters(text: str) -> list[dict]:
    """Split text into chapters. PART headings are tracked as state and
    attached to each chapter as `part`, since numbering restarts within each
    part (e.g. The Daisy Chain). Returns [{part, chapter_number, title, text}]."""
    matches = list(HEADING_PATTERN.finditer(text))
    chapters = []
    part = None

    for i, match in enumerate(matches):
        kind = match.group(1)
        number = parse_numeral(match.group(2))

        if kind == "PART":
            part = number
            continue

        end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
        title, body = extract_title(text[match.end():end])

        chapters.append({
            "part": part,
            "chapter_number": number,
            "title": title,
            "text": normalize_whitespace(body),
        })

    return chapters

# Work-level metadata, keyed by raw file stem (details from the README table).
WORKS = {
    "the_daisy_chain": {
        "title": "The Daisy Chain; or, Aspirations",
        "year": 1856, "volume": None, "gutenberg_id": 3610,
    },
    "the_pillars_of_the_house_vol1": {
        "title": "The Pillars of the House",
        "year": 1873, "volume": 1, "gutenberg_id": 6331,
    },
    "the_pillars_of_the_house_vol2": {
        "title": "The Pillars of the House",
        "year": 1873, "volume": 2, "gutenberg_id": 44721,
    },
    "the_trial": {
        "title": "The Trial; or, More Links of the Daisy Chain",
        "year": 1864, "volume": None, "gutenberg_id": 3744,
    },
}

def process_file(raw_path: Path) -> Path:
    """Raw Gutenberg text -> data/processed/<stem>.json with work metadata
    and a list of chapters."""
    if raw_path.stem not in WORKS:
        raise KeyError(f"No metadata registered for {raw_path.name}")

    text = raw_path.read_text(encoding="utf-8-sig")
    text = strip_front_matter(strip_gutenberg(text))
    chapters = extract_chapters(text)

    record = {"work_id": raw_path.stem, **WORKS[raw_path.stem], "chapters": chapters}

    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    out_path = PROCESSED_DIR / f"{raw_path.stem}.json"
    out_path.write_text(
        json.dumps(record, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return out_path

def main() -> None:
    for raw_path in sorted(RAW_DIR.glob("*.txt")):
        out_path = process_file(raw_path)
        print(f"{raw_path.name} -> {out_path.relative_to(ROOT_DIR)}")

if __name__ == "__main__":
    main()
