# Wheel of Time StarDict Generator for KOReader

Generates spoiler-free **StarDict** dictionaries (`.ifo`, `.idx`, `.dict.dz`) for **KOReader** from the Wheel of Time Compendium character dataset. Built using only Python's standard library with zero external dependencies.

## Data Source

This tool reads per-book JSON data (`book-00.json` through `book-14.json`) from [silvermast/wheeloftime-compendium-app](https://github.com/silvermast/wheeloftime-compendium-app), derived from Karl Hammond's [Compendium of Wheel of Time Characters](https://hammondkd.github.io/WoT-compendium/).

Upstream data is not bundled in this repository. Clone the data repository alongside this project so the JSON files are available locally under `wheeloftime-compendium-app/assets/data/`.

## Setup

### Prerequisites

* Python 3.9+
* Git

### Clone Repositories

Clone both repositories as sibling directories:

```bash
git clone https://github.com/izeke/wheeloftime-stardict-generator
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

Pass the path to either a single `book-XX.json` file or the entire `assets/data` directory to `generator.py`.

### Convert All Books

Generates one StarDict folder per book in `./dist` using the default `grouped` mode:

```bash
python generator.py ../wheeloftime-compendium-app/assets/data
```

### Convert a Single Book

```bash
python generator.py ../wheeloftime-compendium-app/assets/data/book-04.json
```

### CLI Options

| Flag | Description | Default |
| :--- | :--- | :--- |
| `input_path` | Path to a `book-XX.json` file or the `assets/data` folder | *(Required)* |
| `-m`, `--mode` | Entry layout mode: `grouped` or `per-chapter` | `grouped` |
| `-o`, `--output` | Output directory for generated StarDict folders | `./dist` |

#### Layout Modes (`--mode`)

* **`grouped`** *(default)*: Combines all chapter entries for a character within a book into a single dictionary card, ordered chronologically with chapter headers.
* **`per-chapter`**: Creates separate headword entries for each chapter update (e.g., `Rand (Ch 01)`, `Rand (Ch 14)`), allowing chapter-level spoiler isolation when paired with fuzzy search.

```bash
# Generate per-chapter entries
python generator.py ../wheeloftime-compendium-app/assets/data --mode per-chapter

# Output to a custom directory
python generator.py ../wheeloftime-compendium-app/assets/data --mode per-chapter -o dist_chapters
```

## Installing on KOReader

### 1. Transfer Files

1. Connect the e-reader to a computer via USB.
2. Enable hidden files/folders in the file manager so dot-prefixed directories (such as `.adds`) are visible.
3. Copy the desired book folder(s) (e.g., `dist/WoT_Book_01`) into KOReader's dictionary path:
   * **Kobo:** `.adds/koreader/data/dict/`
   * **Kindle:** `koreader/data/dict/`
   * **Android:** `koreader/data/dict/`
4. Safely eject the device.

### 2. Enable and Configure in KOReader

1. Open any book in **KOReader**.
2. Open the top menu and navigate to **Search (magnifying glass icon) > Settings > Dictionary settings**.
3. Open **Manage dictionaries** and enable **only the dictionary for the book currently being read** (leave subsequent books unchecked to prevent cross-book spoilers).
4. Enable **Fuzzy search** in **Dictionary settings** so single-word lookups match full names, nicknames, and `(Ch XX)` headwords.

### 3. Pin as Default Dictionary for a Book

1. Long-press a character name in the book to open the dictionary lookup popup.
2. Scroll to the active *Wheel of Time* dictionary card.
3. Short-tap the dictionary title bar until a circled **`1`** appears to pin it as the primary dictionary for that book.

## Notes

* Built to parse the schema from [silvermast/wheeloftime-compendium-app](https://github.com), based on [Karl Hammond's WoT Compendium](https://github.io).
* Initial code and documentation were drafted with AI assistance and tested locally on KOReader.