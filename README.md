# Wheel of Time Dictionary Generator for KOReader & Kindle

Generates spoiler-free **StarDict** dictionaries (`.ifo`, `.idx`, `.dict`) for **KOReader** and **Kindle** dictionaries (`.mobi`) from the Wheel of Time Compendium character dataset. Built using only Python's standard library with zero external Python dependencies.

## Data Source

This tool reads per-book JSON data (`book-00.json` through `book-14.json`) from [silvermast/wheeloftime-compendium-app](https://github.com/silvermast/wheeloftime-compendium-app), derived from Karl Hammond's [Compendium of Wheel of Time Characters](https://hammondkd.github.io/WoT-compendium/).

Upstream data is not bundled in this repository. Clone the data repository alongside this project so the JSON files are available locally under `wheeloftime-compendium-app/assets/data/`.

## Setup

### Prerequisites

* **Python 3.9+**
* **Git**
* **Kindle Previewer 3 or 4** *(only required if generating Kindle `.mobi` files)*:
  * **Windows / macOS:** Download and install Amazon Kindle Previewer. The script automatically detects `kindlegen` from standard installation directories, `PATH`, or Windows MSIX (`WindowsApps`) packages.
  * If `kindlegen` is not installed, `--format kindle` exports the raw `.opf` and `.html` dictionary source files so they can be compiled manually later.

### Clone Repositories

Clone both repositories as sibling directories:

```bash
git clone https://github.com
git clone https://github.com/silvermast/wheeloftime-compendium-app.git
```

Expected directory structure:

```text
Projects/
├── wheeloftime-compendium-app/
│   └── assets/
│       └── data/
│           ├── book-00.json
│           ├── book-01.json
│           └── ...
└── wheeloftime-stardict-generator/
    └── generator.py
```

*(Optional)* Create and activate a virtual environment:

```bash
cd wheeloftime-stardict-generator
python -m venv .venv
source .venv/Scripts/activate  # Windows (Git Bash)
# source .venv/bin/activate      # macOS / Linux
```

## Usage

Run `generator.py` by passing the path to either a **single book JSON file** or the entire **`assets/data` directory**. By default, each generated book dictionary cumulatively includes characters from earlier books (updated with their latest bio up to that volume) and indexes first names, surnames, nicknames, and titled names.

### Command-Line Flags

| Flag | Description |
| :--- | :--- |
| `input_path` | *(Required)* Path to a single `book-XX.json` file or the `assets/data` directory. |
| `-f`, `--format` | Output format: `stardict` *(default)*, `kindle`, or `both`. Outputs are organized into `<output>/stardict/` and `<output>/kindle/`. |
| `--kindlegen` | Optional explicit path to the `kindlegen` executable if not installed in a standard location. |
| `--no-cumulative` | Exclude characters carried over from earlier books and include only characters explicitly listed in that book's JSON file. |
| `-o`, `--output` | Base output directory for generated dictionaries *(default: `./dist`)*. |

### Examples

**Generate KOReader StarDict files for all books (default):**
```bash
python generator.py ../wheeloftime-compendium-app/assets/data
```

**Generate Kindle `.mobi` files for all books:**
```bash
python generator.py ../wheeloftime-compendium-app/assets/data --format kindle
```

**Generate both StarDict and Kindle formats for a single book:**
```bash
python generator.py ../wheeloftime-compendium-app/assets/data/book-04.json --format both
```

**Single-book only (exclude characters from earlier books):**
```bash
python generator.py ../wheeloftime-compendium-app/assets/data/book-04.json --no-cumulative
```

**Custom output folder and explicit `kindlegen` path:**
```bash
python generator.py ../wheeloftime-compendium-app/assets/data --format kindle -o custom_dist --kindlegen "C:/path/to/kindlegen.exe"
```

### Output Structure

```text
dist/
├── stardict/
│   └── WoT_Book_04/
│       ├── WoT_Book_04.ifo
│       ├── WoT_Book_04.idx
│       └── WoT_Book_04.dict
└── kindle/
    └── WoT_Book_04.mobi
```

## Installing on KOReader

### 1. Transfer Files

1. Connect the e-reader to a computer via USB (or transfer over Wi-Fi via KOReader's SSH server or Cloud Storage/FTP).
2. Enable hidden files/folders in the file manager so dot-prefixed directories (such as `.adds`) are visible.
3. Copy the desired book folder(s) from `dist/stardict/` (e.g., `WoT_Book_04`) into KOReader's dictionary path:
   * **Kobo:** `.adds/koreader/data/dict/`
   * **Kindle:** `koreader/data/dict/`
   * **Android:** `koreader/data/dict/`
4. Safely eject the device (or restart KOReader if replacing existing dictionary files).

### 2. Enable and Configure in KOReader

1. Open any book in **KOReader**.
2. Open the top menu and navigate to **Search (magnifying glass icon) > Settings > Dictionary settings**.
3. Open **Manage dictionaries** and enable **only the dictionary for the book currently being read** (leave subsequent books unchecked to prevent cross-book spoilers).
4. Enable **Fuzzy search** in **Dictionary settings** so single-word taps and possessive forms match character entries cleanly.

### 3. Pin as Default Dictionary for a Book

1. Long-press a character name in the book to open the dictionary lookup popup.
2. Scroll to the active *Wheel of Time* dictionary card.
3. Short-tap the dictionary title bar until a circled **`1`** appears to pin it as the primary dictionary for that book.

## Installing on Kindle

1. Connect your Kindle to a computer via USB.
2. Copy the desired `.mobi` file(s) from `dist/kindle/` (e.g., `WoT_Book_04.mobi`) into the **`documents/dictionaries/`** folder on your Kindle (create the `dictionaries` folder if it does not exist).
3. Safely eject your Kindle.
4. On the Kindle, open **Settings > Language & Dictionaries > Dictionaries** (or highlight a name inside your book, tap the dictionary title at the bottom of the lookup card, and select your *Wheel of Time* dictionary).

## Notes

* Built to parse the schema from [silvermast/wheeloftime-compendium-app](https://github.com/silvermast/wheeloftime-compendium-app), based on [Karl Hammond's WoT Compendium](https://hammondkd.github.io/WoT-compendium/).
* Initial code and documentation were drafted with AI assistance and tested locally on KOReader and Kindle Previewer.
