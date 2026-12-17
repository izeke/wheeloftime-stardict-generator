import argparse
import gzip
import json
import re
import struct
import sys
from collections import defaultdict
from pathlib import Path

BOOK_TITLES = {
    "00": "New Spring",
    "01": "The Eye of the World",
    "02": "The Great Hunt",
    "03": "The Dragon Reborn",
    "04": "The Shadow Rising",
    "05": "The Fires of Heaven",
    "06": "Lord of Chaos",
    "07": "A Crown of Swords",
    "08": "The Path of Daggers",
    "09": "Winter's Heart",
    "10": "Crossroads of Twilight",
    "11": "Knife of Dreams",
    "12": "The Gathering Storm",
    "13": "Towers of Midnight",
    "14": "A Memory of Light",
}

MD_LINK_RE = re.compile(r"\[([^\]]+)\]\(#[^)]+\)")


def clean_markdown(text: str) -> str:
    text = MD_LINK_RE.sub(r"<b>\1</b>", text)
    return text.replace("\r\n", "<br>").replace("\n", "<br>").replace("\t", " ").strip()


def format_book_meta(stem: str) -> tuple[str, str]:
    match = re.search(r"book-(\d+)", stem, re.IGNORECASE)
    if match:
        num = match.group(1).zfill(2)
        title = BOOK_TITLES.get(num, f"Book {int(num)}")
        return f"WoT {num} - {title}", f"WoT_Book_{num}"
    return f"WoT - {stem}", f"WoT_{stem}"


def extract_ch_label(chapter_str: str) -> str:
    match = re.search(r"Chapter\s+(\d+)", chapter_str, re.IGNORECASE)
    if match:
        return f"Ch {match.group(1).zfill(2)}"
    first_word = chapter_str.split(":")[0].strip()
    return first_word if first_word else "Intro"


def generate_aliases(name: str) -> set[str]:
    aliases = {name}
    quoted = re.findall(r'["“]([^"”]+)["”]', name)
    for q in quoted:
        if len(q) > 2:
            aliases.add(q.strip())

    clean_name = re.sub(r'["“][^"”]+["”]', "", name).strip()
    parts = [p for p in clean_name.split() if len(p) > 2]

    titles = {"Lord", "Lady", "King", "Queen", "Master", "Mistress", "Aes", "Sedai"}
    if parts and parts[0] not in titles:
        aliases.add(parts[0])

    return aliases


def build_grouped_entries(records: list[dict]) -> list[tuple[str, str]]:
    grouped = defaultdict(list)
    char_names = {}

    for item in records:
        char_id = item["id"]
        char_names[char_id] = item["name"]
        chapter = item.get("chapter", "").strip()
        info = clean_markdown(item.get("info", ""))
        if chapter:
            grouped[char_id].append(f"<i>({chapter})</i> {info}")
        else:
            grouped[char_id].append(info)

    entries = []
    for char_id, blurbs in grouped.items():
        name = char_names[char_id]
        body = "<br><br>".join(blurbs)
        definition = f"<b>{name}</b><br>{body}"

        for lookup_key in sorted(generate_aliases(name)):
            entries.append((lookup_key, definition))

    return entries


def build_per_chapter_entries(records: list[dict]) -> list[tuple[str, str]]:
    entries = []
    for item in records:
        name = item["name"]
        chapter = item.get("chapter", "").strip()
        ch_short = extract_ch_label(chapter)
        info = clean_markdown(item.get("info", ""))

        header = f"<b>{name}</b> <i>({chapter})</i>" if chapter else f"<b>{name}</b>"
        definition = f"{header}<br>{info}"

        for alias in sorted(generate_aliases(name)):
            headword = f"{alias} ({ch_short})"
            entries.append((headword, definition))

    return entries


def write_stardict(entries: list[tuple[str, str]], out_dir: Path, base_name: str, dict_title: str):
    parsed = defaultdict(list)
    for word, defn in entries:
        if defn not in parsed[word]:
            parsed[word].append(defn)

    sorted_words = sorted(parsed.keys(), key=lambda w: (w.lower(), w))

    dict_bytes = bytearray()
    idx_bytes = bytearray()

    for word in sorted_words:
        combined_def = "<hr>".join(parsed[word]).encode("utf-8")
        offset = len(dict_bytes)
        size = len(combined_def)
        dict_bytes.extend(combined_def)

        idx_bytes.extend(word.encode("utf-8") + b"\x00")
        idx_bytes.extend(struct.pack(">II", offset, size))

    dict_path = out_dir / f"{base_name}.dict.dz"
    idx_path = out_dir / f"{base_name}.idx"
    ifo_path = out_dir / f"{base_name}.ifo"

    with gzip.open(dict_path, "wb") as f_dict:
        f_dict.write(dict_bytes)
    idx_path.write_bytes(idx_bytes)

    ifo_content = (
        "StarDict's dict ifo file\n"
        "version=2.4.2\n"
        f"wordcount={len(sorted_words)}\n"
        f"idxfilesize={len(idx_bytes)}\n"
        f"bookname={dict_title}\n"
        "sametypesequence=h\n"
    )
    ifo_path.write_text(ifo_content, encoding="utf-8", newline="\n")


def process_book_file(json_path: Path, output_root: Path, mode: str):
    with open(json_path, "r", encoding="utf-8") as f:
        records = json.load(f)

    if mode == "per-chapter":
        entries = build_per_chapter_entries(records)
    else:
        entries = build_grouped_entries(records)

    dict_title, folder_name = format_book_meta(json_path.stem)
    book_out_dir = output_root / folder_name
    book_out_dir.mkdir(parents=True, exist_ok=True)

    write_stardict(entries, book_out_dir, folder_name, dict_title)
    print(f"[BUILD] {json_path.name} [{mode}] -> {dict_title} ({len(entries)} lookup keys)")


def main():
    parser = argparse.ArgumentParser(
        description="Convert SilverMast WoT Compendium JSON files into KOReader StarDict dictionaries."
    )
    parser.add_argument(
        "input_path",
        type=Path,
        help="Path to a book-XX.json file or the assets/data folder",
    )
    parser.add_argument(
        "-m",
        "--mode",
        choices=["grouped", "per-chapter"],
        default="grouped",
        help="Layout mode: 'grouped' combines chapters into one card per character (default); 'per-chapter' creates separate entries per chapter",
    )
    parser.add_argument(
        "-o",
        "--output",
        type=Path,
        default=Path("dist"),
        help="Output directory for StarDict folders (default: ./dist)",
    )
    args = parser.parse_args()

    if not args.input_path.exists():
        print(f"Error: Path not found -> {args.input_path}")
        sys.exit(1)

    args.output.mkdir(parents=True, exist_ok=True)

    if args.input_path.is_file():
        files = [args.input_path]
    else:
        files = sorted(args.input_path.glob("book-*.json"))

    if not files:
        print(f"No book-*.json files found in {args.input_path}")
        sys.exit(1)

    for json_file in files:
        process_book_file(json_file, args.output, args.mode)

    print(f"\nSuccess! All StarDict folders are ready in: {args.output.resolve()}")


if __name__ == "__main__":
    main()
