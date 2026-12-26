import argparse
import json
import re
import struct
import sys
import html
import shutil
import subprocess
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

def find_kindlegen(explicit_path: Path | None) -> Path | None:
    if explicit_path:
        return explicit_path if explicit_path.exists() else None

    which_kg = shutil.which("kindlegen")
    if which_kg:
        return Path(which_kg)

    search_roots = [
        Path.home() / "AppData/Local/Amazon",
        Path("C:/Program Files/Amazon"),
        Path("C:/Program Files (x86)/Amazon"),
        Path("/Applications"),
    ]
    for root in search_roots:
        if root.exists():
            for m in sorted(root.rglob("kindlegen*"), reverse=True):
                if m.is_file() and m.name.lower() in ("kindlegen.exe", "kindlegen"):
                    return m

    # Auto-detect Kindle Previewer 4 MSIX install on Windows
    # Auto-detect Kindle Previewer 4 MSIX install on Windows and cache outside WindowsApps
    if sys.platform == "win32":
        cached_kg = Path.home() / "AppData/Local/Amazon/kindlegen.exe"
        if cached_kg.exists():
            return cached_kg
        try:
            ps_cmd = (
                'Get-ChildItem -Path (Get-AppxPackage | Where-Object {$_.Name -like "*Kindle*"}).InstallLocation '
                '-Recurse -Filter "kindlegen.exe" -ErrorAction SilentlyContinue | Select-Object -First 1 -ExpandProperty FullName'
            )
            res = subprocess.run(
                ["powershell.exe", "-NoProfile", "-Command", ps_cmd],
                capture_output=True,
                text=True,
                timeout=15,
            )
            found = res.stdout.strip()
            if found and Path(found).exists():
                cached_kg.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(found, cached_kg)
                return cached_kg
        except Exception as e:
            print(f"Warning: Could not auto-cache kindlegen.exe from WindowsApps: {e}")


    return None


def write_kindle(
    records: list[dict],
    output_root: Path,
    base_name: str,
    dict_title: str,
    kindlegen_path: Path | None,
):
    src_dir = output_root / f"{base_name}_kindle_src"
    src_dir.mkdir(parents=True, exist_ok=True)

    html_name = f"{base_name}.html"
    opf_name = f"{base_name}.opf"
    mobi_name = f"{base_name}.mobi"

    entry_blocks = []
    for item in records:
        name = item["name"]
        chapter = item.get("chapter", "").strip()
        source_book = item.get("_source_book", "")
        info = clean_markdown(item.get("info", ""))

        context_parts = [p for p in (source_book, chapter) if p]
        context_str = f" <i>({html.escape(', '.join(context_parts))})</i>" if context_parts else ""

        aliases = sorted(generate_aliases(name))
        primary_orth = html.escape(name)
        infl_tags = "\n".join(
            f'        <idx:iform value="{html.escape(alias, quote=True)}" />'
            for alias in aliases
            if alias != name
        )

        if infl_tags:
            orth_block = (
                f'      <idx:orth value="{primary_orth}">\n'
                f"        <idx:infl>\n{infl_tags}\n        </idx:infl>\n"
                f"      </idx:orth>"
            )
        else:
            orth_block = f'      <idx:orth value="{primary_orth}" />'

        entry_blocks.append(
            f'    <idx:entry name="character" scriptable="yes" spell="yes">\n'
            f"{orth_block}\n"
            f"      <p><b>{primary_orth}</b>{context_str}<br/>{info}</p>\n"
            f"    </idx:entry>\n    <hr/>"
        )

    ns_idx = "https://" + "https://mobipocket.com"
    ns_mbp = "https://" + "https://mobipocket.com"
    ns_opf = "http://" + "www.idpf.org/2007/opf"
    ns_dc = "http://" + "purl.org/dc/elements/1.1/"

    content_html = (
        '<?xml version="1.0" encoding="utf-8"?>\n'
        f'<html xmlns:idx="{ns_idx}" xmlns:mbp="{ns_mbp}">\n'
        "  <head>\n"
        '    <meta http-equiv="Content-Type" content="text/html; charset=utf-8" />\n'
        f"    <title>{html.escape(dict_title)}</title>\n"
        "  </head>\n"
        "  <body>\n"
        "    <mbp:frameset>\n"
        + "\n".join(entry_blocks)
        + "\n    </mbp:frameset>\n"
        "  </body>\n"
        "</html>\n"
    )
    (src_dir / html_name).write_text(content_html, encoding="utf-8", newline="\n")

    opf_content = (
        '<?xml version="1.0" encoding="utf-8"?>\n'
        f'<package unique-identifier="uid" version="2.0" xmlns="{ns_opf}">\n'
        f'  <metadata xmlns:dc="{ns_dc}">\n'
        f'    <dc:identifier id="uid">{base_name}</dc:identifier>\n'
        f"    <dc:title>{html.escape(dict_title)}</dc:title>\n"
        "    <dc:language>en</dc:language>\n"
        "    <x-metadata>\n"
        "      <DictionaryInLanguage>en</DictionaryInLanguage>\n"
        "      <DictionaryOutLanguage>en</DictionaryOutLanguage>\n"
        "      <DefaultLookupIndex>character</DefaultLookupIndex>\n"
        "    </x-metadata>\n"
        "  </metadata>\n"
        "  <manifest>\n"
        f'    <item id="content" href="{html_name}" media-type="application/xhtml+xml" />\n'
        "  </manifest>\n"
        "  <spine>\n"
        '    <itemref idref="content" />\n'
        "  </spine>\n"
        "</package>\n"
    )
    (src_dir / opf_name).write_text(opf_content, encoding="utf-8", newline="\n")

    if not kindlegen_path:
        print(f"  [KINDLE SRC] Saved OPF/HTML to {src_dir} (install Kindle Previewer 3 / kindlegen to compile .mobi)")
        return

    res = subprocess.run(
        [str(kindlegen_path), opf_name, "-o", mobi_name],
        cwd=src_dir,
        capture_output=True,
        text=True,
    )

    built_mobi = src_dir / mobi_name
    if built_mobi.exists():
        final_mobi = output_root / mobi_name
        shutil.move(str(built_mobi), str(final_mobi))
        shutil.rmtree(src_dir)
        print(f"  [KINDLE MOBI] Built {final_mobi}")
    else:
        print(f"  [KINDLE ERROR] kindlegen failed (code {res.returncode}):\n{res.stdout}\n{res.stderr}")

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


def process_book_file(
    json_path: Path,
    output_root: Path,
    cumulative: bool,
    out_format: str,
    kindlegen_path: Path | None,
):
    if cumulative and re.search(r"book-\d+", json_path.stem, re.IGNORECASE):
        records = load_cumulative_records(json_path)
    else:
        with open(json_path, "r", encoding="utf-8") as f:
            records = json.load(f)

    dict_title, folder_name = format_book_meta(json_path.stem)
    mode_label = "cumulative" if cumulative else "book-only"
    print(f"[BUILD] {json_path.name} ({mode_label}) -> {dict_title} ({len(records)} characters)")

    if out_format in ("stardict", "both"):
        entries = build_entries(records)
        book_out_dir = output_root / "stardict" / folder_name
        book_out_dir.mkdir(parents=True, exist_ok=True)
        write_stardict(entries, book_out_dir, folder_name, dict_title)
        print(f"  [STARDICT] Built {book_out_dir} ({len(entries)} lookup keys)")

    if out_format in ("kindle", "both"):
        kindle_out_dir = output_root / "kindle"
        kindle_out_dir.mkdir(parents=True, exist_ok=True)
        write_kindle(records, kindle_out_dir, folder_name, dict_title, kindlegen_path)



def main():
    parser = argparse.ArgumentParser(
        description="Convert SilverMast WoT Compendium JSON files into KOReader StarDict and Kindle dictionaries."
    )
    parser.add_argument(
        "input_path",
        type=Path,
        help="Path to a book-XX.json file or the assets/data folder",
    )
    parser.add_argument(
        "-f",
        "--format",
        choices=["stardict", "kindle", "both"],
        default="stardict",
        help="Output dictionary format: 'stardict' (default), 'kindle', or 'both'",
    )
    parser.add_argument(
        "--kindlegen",
        type=Path,
        default=None,
        help="Optional path to kindlegen executable (auto-detected from PATH or Kindle Previewer 3 if omitted)",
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
        help="Output directory for generated dictionaries (default: ./dist)",
    )
    args = parser.parse_args()

    if not args.input_path.exists():
        print(f"Error: Path not found -> {args.input_path}")
        sys.exit(1)

    kindlegen_path = None
    if args.format in ("kindle", "both"):
        kindlegen_path = find_kindlegen(args.kindlegen)

    args.output.mkdir(parents=True, exist_ok=True)

    if args.input_path.is_file():
        files = [args.input_path]
    else:
        files = sorted(args.input_path.glob("book-*.json"))

    if not files:
        print(f"No book-*.json files found in {args.input_path}")
        sys.exit(1)

    for json_file in files:
        process_book_file(
            json_file,
            args.output,
            cumulative=not args.no_cumulative,
            out_format=args.format,
            kindlegen_path=kindlegen_path,
        )

    print(f"\nSuccess! Generated dictionaries are saved in: {args.output.resolve()}")


if __name__ == "__main__":
    main()