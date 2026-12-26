import argparse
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

IGNORE_WORDS = {
    "lord", "lady", "king", "queen", "prince", "princess", "high",
    "master", "mistress", "captain", "general", "commander", "banner-general",
    "aes", "sedai", "wisdom", "accepted", "novice", "asha'man", "amyrlin",
    "keeper", "chronicles", "first", "sister", "brother", "father", "mother",
    "the", "of", "and", "al", "el", "na", "ni", "bin", "son", "daughter",
}

MD_LINK_RE = re.compile(r"\[([^\]]+)\]\(#[^)]+\)")
MD_BOLD_RE = re.compile(r"\*\*([^*]+)\*\*")
MD_ITALIC_RE = re.compile(r"(?<!\w)_([^_]+)_(?!\w)")


def clean_markdown(text: str) -> str:
    text = MD_LINK_RE.sub(r"<b>\1</b>", text)
    text = MD_BOLD_RE.sub(r"<b>\1</b>", text)
    text = MD_ITALIC_RE.sub(r"<i>\1</i>", text)
    return text.replace("\r\n", "<br>").replace("\n", "<br>").replace("\t", " ").strip()


def format_book_meta(stem: str) -> tuple[str, str]:
    match = re.search(r"book-(\d+)", stem, re.IGNORECASE)
    if match:
        num = match.group(1).zfill(2)
        title = BOOK_TITLES.get(num, f"Book {int(num)}")
        return f"WoT {num} - {title}", f"WoT_Book_{num}"
    return f"WoT - {stem}", f"WoT_{stem}"


def generate_aliases(name: str) -> set[str]:
    aliases = {name}

    # Extract quoted nicknames, e.g., Matrim "Mat" Cauthon -> Mat
    quoted = re.findall(r'["“]([^"”]+)["”]', name)
    for q in quoted:
        if len(q.strip()) > 2:
            aliases.add(q.strip())

    # Strip parentheses and quotes to index all individual name parts (first, middle, last)
    clean_name = re.sub(r"\([^)]*\)", "", name)
    clean_name = re.sub(r'["“][^"”]+["”]', "", clean_name).strip()

    for raw_part in clean_name.split():
        part = raw_part.strip(",.:;\"'“”")
        if len(part) <= 2 or part.lower() in IGNORE_WORDS:
            continue

        aliases.add(part)

        # Index root surname after prefixes like al'Thor -> Thor
        if "'" in part:
            after_apos = part.split("'", 1)[1]
            if len(after_apos) > 2 and after_apos.lower() not in IGNORE_WORDS:
                aliases.add(after_apos)

    return aliases


def build_entries(records: list[dict]) -> list[tuple[str, str]]:
    entries = []
    for item in records:
        name = item["name"]
        chapter = item.get("chapter", "").strip()
        source_book = item.get("_source_book", "")
        info = clean_markdown(item.get("info", ""))

        context_parts = [p for p in (source_book, chapter) if p]
        context_str = f" <i>({', '.join(context_parts)})</i>" if context_parts else ""
        definition = f"<b>{name}</b>{context_str}<br>{info}"

        for lookup_key in sorted(generate_aliases(name)):
            entries.append((lookup_key, definition))

    return entries


def stardict_sort_key(word: str) -> tuple[bytes, bytes]:
    b = word.encode("utf-8")
    ascii_lower = bytes(c + 32 if 65 <= c <= 90 else c for c in b)
    return (ascii_lower, b)


def write_stardict(entries: list[tuple[str, str]], out_dir: Path, base_name: str, dict_title: str):
    parsed = defaultdict(list)
    for word, defn in entries:
        if defn not in parsed[word]:
            parsed[word].append(defn)

    sorted_words = sorted(parsed.keys(), key=stardict_sort_key)

    dict_bytes = bytearray()
    idx_bytes = bytearray()

    for word in sorted_words:
        for defn in parsed[word]:
            encoded_def = defn.encode("utf-8")
            offset = len(dict_bytes)
            size = len(encoded_def)
            dict_bytes.extend(encoded_def)

            idx_bytes.extend(word.encode("utf-8") + b"\x00")
            idx_bytes.extend(struct.pack(">II", offset, size))

    dict_path = out_dir / f"{base_name}.dict"
    idx_path = out_dir / f"{base_name}.idx"
    ifo_path = out_dir / f"{base_name}.ifo"

    dict_path.write_bytes(dict_bytes)
    idx_path.write_bytes(idx_bytes)

    ifo_content = (
        "StarDict's dict ifo file\n"
        "version=2.4.2\n"
        f"wordcount={sum(len(v) for v in parsed.values())}\n"
        f"idxfilesize={len(idx_bytes)}\n"
        f"bookname={dict_title}\n"
        "sametypesequence=h\n"
    )
    ifo_path.write_text(ifo_content, encoding="utf-8", newline="\n")


def load_cumulative_records(target_file: Path) -> list[dict]:
    """Merges book-00.json up through target_file, keeping each character's latest bio."""
    all_book_files = sorted(target_file.parent.glob("book-*.json"))
    merged_by_id: dict[str, dict] = {}

    for bf in all_book_files:
        match = re.search(r"book-(\d+)", bf.stem, re.IGNORECASE)
        book_label = f"Book {int(match.group(1))}" if match else bf.stem

        with open(bf, "r", encoding="utf-8") as f:
            records = json.load(f)

        for item in records:
            entry = dict(item)
            # Tag entries carried over from earlier books so you know which book the bio is from
            entry["_source_book"] = "" if bf == target_file else book_label
            merged_by_id[item["id"]] = entry

        if bf == target_file:
            break

    return list(merged_by_id.values())


def process_book_file(json_path: Path, output_root: Path, cumulative: bool):
    if cumulative and re.search(r"book-\d+", json_path.stem, re.IGNORECASE):
        records = load_cumulative_records(json_path)
    else:
        with open(json_path, "r", encoding="utf-8") as f:
            records = json.load(f)

    entries = build_entries(records)
    dict_title, folder_name = format_book_meta(json_path.stem)
    book_out_dir = output_root / folder_name
    book_out_dir.mkdir(parents=True, exist_ok=True)

    write_stardict(entries, book_out_dir, folder_name, dict_title)
    mode_label = "cumulative" if cumulative else "book-only"
    print(f"[BUILD] {json_path.name} ({mode_label}) -> {dict_title} ({len(records)} characters, {len(entries)} lookup keys)")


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
        "--no-cumulative",
        action="store_true",
        help="Only include characters explicitly listed in each individual book file (do not carry over earlier books)",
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
        process_book_file(json_file, args.output, cumulative=not args.no_cumulative)

    print(f"\nSuccess! All StarDict folders are ready in: {args.output.resolve()}")


if __name__ == "__main__":
    main()
