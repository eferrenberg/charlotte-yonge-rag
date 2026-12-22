import json
import re
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[1]
PROCESSED_DIR = ROOT_DIR / "data" / "processed"
CHUNKS_DIR = ROOT_DIR / "data" / "chunks"

# Tunable chunking parameters (sizes are in words).
TARGET_WORDS = 280
OVERLAP_WORDS = 50

PARAGRAPH_SPLIT = re.compile(r"\n\s*\n")
# Split after . ! ? (optionally followed by a closing quote) and whitespace.
SENTENCE_SPLIT = re.compile(r"(?:(?<=[.!?])|(?<=[.!?][\"'\u201d\u2019]))\s+")


def word_count(text: str) -> int:
    return len(text.split())

def split_oversized(paragraph: str, target: int) -> list[str]:
    """Break a paragraph longer than `target` words into pieces at sentence
    boundaries. A single sentence longer than target is kept whole."""
    pieces, current, current_words = [], [], 0

    for sentence in SENTENCE_SPLIT.split(paragraph):
        n = word_count(sentence)
        if current and current_words + n > target:
            pieces.append(" ".join(current))
            current, current_words = [], 0
        current.append(sentence)
        current_words += n

    if current:
        pieces.append(" ".join(current))
    return pieces

def carry_overlap(units: list[str], overlap: int) -> tuple[list[str], int]:
    """Choose the text to repeat at the start of the next chunk.

    Prefer whole trailing paragraphs up to `overlap` words. If even the last
    paragraph is too long, fall back to its trailing sentences, so overlap
    never cuts a sentence in half. If a single sentence is too long, carry
    nothing."""
    carried, carried_words = [], 0
    for prev in reversed(units):
        w = word_count(prev)
        if carried_words + w > overlap:
            break
        carried.insert(0, prev)
        carried_words += w

    if carried:
        return carried, carried_words

    # Never flatten an indented block (verse etc.) into a one-line sentence.
    if re.search(r"^[ \t]{2,}\S", units[-1], re.MULTILINE):
        return [], 0

    sentences, words = [], 0
    for sentence in reversed(SENTENCE_SPLIT.split(units[-1])):
        w = word_count(sentence)
        if words + w > overlap:
            break
        sentences.insert(0, sentence)
        words += w
    if sentences:
        return [" ".join(sentences)], words
    return [], 0

def chunk_chapter(
    text: str,
    target: int = TARGET_WORDS,
    overlap: int = OVERLAP_WORDS,
) -> list[str]:
    """Pack consecutive paragraphs into chunks of about `target` words.

    Each new chunk starts with the trailing whole paragraphs of the previous
    chunk (up to `overlap` words) so context carries across boundaries.
    Epigraphs are part of the chapter text, so they land in the first chunk.
    """
    units = []
    for paragraph in PARAGRAPH_SPLIT.split(text):
        paragraph = paragraph.rstrip()  # keep leading indentation of verse blocks
        if not paragraph.strip():
            continue
        if word_count(paragraph) > target:
            units.extend(split_oversized(paragraph, target))
        else:
            units.append(paragraph)

    chunks = []
    current: list[str] = []
    current_words = 0
    new_units = 0  # units in `current` that were not carried over as overlap

    for unit in units:
        n = word_count(unit)
        if current and current_words + n > target:
            chunks.append("\n\n".join(current))

            carried, carried_words = carry_overlap(current, overlap)
            if carried_words + n > target:  # overlap would push chunk over target
                carried, carried_words = [], 0

            current, current_words, new_units = carried, carried_words, 0

        current.append(unit)
        current_words += n
        new_units += 1

    if new_units:
        chunks.append("\n\n".join(current))
    return chunks


def make_chunk_id(work_id: str, part: int | None, chapter_number: int, index: int) -> str:
    """Stable, human-readable ID, e.g. the_daisy_chain-p2-c05-003.
    Works without parts (most books) omit the `p` segment."""
    part_tag = f"p{part}-" if part is not None else ""
    return f"{work_id}-{part_tag}c{chapter_number:02d}-{index:03d}"

def chunk_work(record: dict) -> list[dict]:
    """Chunk every chapter of a processed work (the JSON written by
    preprocess.py) and attach the metadata needed to cite each passage."""
    chunks = []
    for chapter in record["chapters"]:
        pieces = chunk_chapter(chapter["text"])
        for index, text in enumerate(pieces):
            chunks.append({
                "chunk_id": make_chunk_id(
                    record["work_id"], chapter["part"], chapter["chapter_number"], index
                ),
                "work_id": record["work_id"],
                "work_title": record["title"],
                "volume": record["volume"],
                "part": chapter["part"],
                "chapter_number": chapter["chapter_number"],
                "chapter_title": chapter["title"],
                "chunk_index": index,
                "word_count": word_count(text),
                "text": text,
            })
    return chunks


def write_chunks(processed_path: Path) -> Path:
    """data/processed/<work>.json -> data/chunks/<work>.jsonl (one chunk per line)."""
    record = json.loads(processed_path.read_text(encoding="utf-8"))
    chunks = chunk_work(record)

    CHUNKS_DIR.mkdir(parents=True, exist_ok=True)
    out_path = CHUNKS_DIR / f"{processed_path.stem}.jsonl"
    with out_path.open("w", encoding="utf-8") as f:
        for chunk in chunks:
            f.write(json.dumps(chunk, ensure_ascii=False) + "\n")
    return out_path

def main() -> None:
    for processed_path in sorted(PROCESSED_DIR.glob("*.json")):
        out_path = write_chunks(processed_path)
        print(f"{processed_path.name} -> {out_path.relative_to(ROOT_DIR)}")

if __name__ == "__main__":
    main()
