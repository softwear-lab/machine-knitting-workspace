# Machine Knitting Workspace (Brother KH-930 + KR-850)

A workbench of CLI tools, AI agent skills, and cloud environment setup for machine knitting with a **Brother KH-930** main bed and **Brother KR-850** ribber.

- **Original electronics first**: Workflows prioritize native KH-930 console features (555 Stitch World I ROM patterns, user memory `901`–`998`, variation keys, `KRC` mode, and `img2track` / BrotherLink / PDD1 floppy emulation).
- **AYAB as optional fallback**: Supported when specifically needed for patterns exceeding KH-930 track memory or live row-by-row computer control.

## Repository Contents

### CLI Tools (`tools/`)
- `tools/punchcard_chart_scanner.py` — Headless CLI wrapper for [softwear-lab/punchcard-scanner](https://github.com/softwear-lab/punchcard-scanner) that scans photos of punchcards, cross-stitch charts, or crochet filet patterns into exact 1-to-1 pixel binary PNGs (auto-detecting corners, rows/columns, and optimal sliders by default, with optional `--unwarp-curved` Coons-patch rectification for curved lace/book pages, `--auto-enhance` contrast normalization, `--invert`, and `--flip-output`).
- `tools/bitmap_alphabet_chart.py` — Deterministically segment a 1-bit monochrome alphabet bitmap image (auto-detecting row bands, baselines, and glyphs) or use built-in font presets (`list-fonts`, `--font <name>`) to typeset words or multi-line text into bit-exact 1-bit PNGs (readable + horizontally mirrored for KH-930), numbered Brother-style PNG/SVG stitch charts, knitted gauge previews, and float reports without generative AI.
- `tools/kh930_chart_prep.py` — Analyze image dimensions against KH-930's 200-needle bed, detect Fair Isle floats > 5 stitches, convert/dither (Atkinson or Floyd-Steinberg), mirror, tile, export 1-bit PNG/BMP + gauge-aspect preview PNG + Brother-style numbered SVG stitch charts, and generate 2–4 color Double-Bed Jacquard (DBJ) separations for the KR-850 (`krc`, `pairs`, `single`).
- `tools/kh930_pdd_upload.py` — Python 3 single-command PDD1 / FB-100 serial floppy emulator, KH-930 2 KB track packer, and L-Carriage lace compiler (`upload`, `pack`, `compile-lace`, `inspect`, `serve`) for FTDI `TTL-232R-5V` cables, with Memo nibble prompts and transfer-safe multi-track auto-splitting.
- `tools/garment_shaping.py` — Calculate swatch gauge & stitch aspect ratio (`gauge`), generate Brother row-by-row taper schedules (`taper` for sleeves, waist/hip, raglan, V-neck), short-row sloped shoulder Holding (`H`) schedules (`shoulder`), curved armhole/neckline schedules (`curve`), full sock RC schedules (`sock`, supporting both `--bed-mode single` flat and `--bed-mode double` tubular KH-930 + KR-850, with `--start-from cuff|toe|tube`), and single-bed KH-930 hood / balaclava RC schedules (`hood`, supporting `side-to-side`, `face-to-back`, `hinged`, and `three-panel` methods).
- `tools/km_book_index.py` — Parallel OCR scanner (`pymupdf` + `tesseract`) for extracting page counts and Tables of Contents from scanned machine-knitting PDF manuals and Stitch World books.
- `tools/sync_tokens.py` — Checks (`--check`) or synchronizes (`--apply`) canonical Softwear Lab Neo-CLI design tokens (`tokens.css`) from `softwear-lab.github.io` across all sibling companion web apps.

### Companion Web Apps (Softwear Lab Suite)
Browser-based tools hosted under [softwear-lab.github.io](https://softwear-lab.github.io/) and maintained as sibling repositories:
- [softwear-lab.github.io](https://github.com/softwear-lab/softwear-lab.github.io) — Softwear Lab Studio hub embedding all web tools with shared Light/Dark themes, EN/PL localization, cross-tool handoffs, blog, and resources.
- [knitting-chart-generator](https://github.com/softwear-lab/knitting-chart-generator) — Client-side image-to-knitting-chart converter (dithering, K-Means, AYAB machine lace mode, written instructions, yarn calculator, PNG/1-bit BMP/SVG/XLS/PDF export).
- [punchcard-scanner](https://github.com/softwear-lab/punchcard-scanner) — Pure-JS CV scanner for physical punchcards, cross-stitch charts, and crochet filet patterns with 1-to-1 PNG/1-bit BMP/SVG export and interactive stitch editing.
- [bitmap-alphabet-chart](https://github.com/softwear-lab/bitmap-alphabet-chart) — Interactive 1-bit bitmap alphabet typesetter with 19 active public-domain vintage fonts, Brother grid & knit gauge views, float warnings, and KH-930 exports.
- [garment-shaping-calc](https://github.com/softwear-lab/garment-shaping-calc) — Interactive gauge and Brother KH-930/KR-850 shaping calculator (Sock, Hood/Balaclava, Taper, Sloped Shoulder, and Curved Armhole/Neckline) with 1:1 parity to `tools/garment_shaping.py`.
- [stitch-library](https://github.com/softwear-lab/stitch-library) — Curated Brother KH-930 + KR-850 stitch-structure gallery (14 stitches) with SVG swatches, Brother-numbered charts, carriage diagrams, and 1-bit PNG downloads.

### Agent Skills (`.agents/skills/`)
- `brother-kh930-kr850` — Hardware profile, original-electronics-first conventions, and reference library workflow.
- `kh930-stitch-library` — Growing Brother KH-930 + KR-850 stitch library showcasing SVG example squares with dedicated per-stitch guides (`stitches/`), 1-bit KH-930 charts, and Brother-style SVG diagrams (`assets/`).
- `punchcard-chart-scanner` — Scan physical punchcards, cross-stitch charts, or crochet filet patterns into 1-to-1 pixel binary PNGs using the Punchcard Scanner CV pipeline (auto-detect + auto-adjust sliders by default, optional Coons-patch curved-edge unwarping, output polarity flipping, and Auto-Enhance Contrast).
- `bitmap-alphabet-chart` — Deterministically extract glyphs from a 1-bit monochrome alphabet bitmap (or use built-in font presets) and typeset words or multi-line text into verified 1-bit stitch charts, mirrored KH-930 bitmaps, numbered grids, and gauge previews.
- `bitmap-font-digitizer` — End-to-end deterministic pipeline for digitizing scanned vintage cross-stitch, filet crochet, or embroidery alphabet plates (single or multi-plate sets) into bit-exact 1-bit built-in font presets with exact major-grid deskewing, color/gridline separation, optional hairline recovery, visual review, and dual-repo installation.
- `pdf-pattern-book-extractor` — Audits scanned knitting, cross-stitch, filet crochet, or embroidery PDF books for public-domain/license status and duplicates, then extracts individual scanner-ready chart PNGs with contact-sheet QA.
- `drive-chart-triage` — Visually classifies extracted pattern/chart PNGs in Google Drive (e.g., separating alphabet/monogram plates from pictorial charts) and sorts them into subfolders with resumable checkpointing.
- `kh930-chart-prep` — Pattern preparation, float validation, mirroring reminders, and KR-850 DBJ color-separation workflows.
- `kh930-pdd-upload` — Python 3 PDD1 / FB-100 serial floppy upload workflow (`tools/kh930_pdd_upload.py`), L-Carriage lace + Memo compilation, emulator vs. AYAB limitations, and reference licenses.
- `garment-shaping-calc` — Gauge conversion and Brother Row Counter (`RC`) shaping workflows, including single-bed flat & double-bed tubular socks (cuff-down, toe-up, tube + afterthought heel) and single-bed hoods/balaclavas.
- `km-book-index` — Fast lookup workflow for scanned reference PDFs using a cached `KM_BOOKS_INDEX.md` index (bring your own Google Drive folder/file IDs).

### Built-in Bitmap Fonts (`tools/fonts/`)

Used with `tools/bitmap_alphabet_chart.py --font <name>` (run `python3 tools/bitmap_alphabet_chart.py list-fonts` to inspect all presets):

| Font Preset | Character Set | Polish Diacritics | Metrics (`x-height` / `cap` or `ascender` / `descender`) |
| --- | --- | --- | --- |
| `priscilla-script-lower-7` | `a–z`, `.` (27 lowercase; *Priscilla* p. 30) | `ą ć ę ł ń ó ś ź ż` (9) | `4` / `7` / `4` rows |
| `priscilla-block-lower-7` | `a–z`, `.` (27 lowercase; *Priscilla* p. 30) | `ą ć ę ł ń ó ś ź ż` (9) | `5` / `7` / `3` rows |
| `priscilla-simple-caps-7` | `A–Z`, `.` (27 uppercase; *Priscilla* p. 31) | `Ą Ć Ę Ł Ń Ó Ś Ź Ż` (9) | `7`-row cap height |
| `priscilla-block-caps-8` | `A–Z`, `.` (27 uppercase; *Priscilla* p. 31) | `Ą Ć Ę Ł Ń Ó Ś Ź Ż` (9) | `8`-row cap height |
| `priscilla-eleven-mesh-11` | `A–Z` (26 uppercase; *Priscilla* p. 32 Towels) | `Ą Ć Ę Ł Ń Ó Ś Ź Ż` (9) | `11`-row cap height |
| `brooks-numerals-6` | `0–9` (10 digits; *Brooks* 1910, Plate 1) | — | `6`-row digit height |
| `brooks-floral-caps-10` | `A–Z` (26 uppercase; *Brooks* 1910, Plate 4) | — | `10`-row cap height |
| `dmc-couture-caps-7` | `A–Z`, `0–9` (36 glyphs; *DMC Couture* p. 15) | `Ą Ć Ę Ł Ń Ó Ś Ź Ż` (9) | `7`-row cap & digit height |
| `dillmont-script-caps-26` | `A–Z`, `&` (27 glyphs; *Dillmont* Tafeln 2–3) | — | `26`-row cap height |
| `dillmont-baroque-caps-28` | `A–Z` (26 uppercase; *Dillmont* Tafeln 4–5) | — | `28`-row cap · `3`-row desc |
| `dillmont-rococo-caps-35` | `A–Z` (26 uppercase; *Dillmont* Tafeln 6–8) | — | `35`-row cap height |
| `dillmont-holbein-caps-7` | `A–Z`, `Æ`, `0–9`, `.` (38 glyphs; *Dillmont* Tafel 10) | `Ą Ć Ę Ł Ń Ó Ś Ź Ż` (9) | `7`-row cap & digit height |
| `dillmont-gothic-lower-7` | `a–z`, `0–9`, `.` (37 glyphs; *Dillmont* Tafel 10) | `ą ć ę ł ń ó ś ź ż` (9) | `7–8` / `10–12` / `3–6` rows |
| `dillmont-gothic-caps-10` | `A–Z`, `.` (27 glyphs; *Dillmont* Tafel 10) | `Ą Ć Ę Ł Ń Ó Ś Ź Ż` (9) | `9–10`-row cap · `3–5`-row desc |
| `italian-cutwork-lower-4` | `a–z` (26 lowercase; *Italian Cutwork* p. 23) | `ą ć ę ł ń ó ś ź ż` (9) | `4` / `9` / `4` rows |
| `priscilla-blackletter-lower-9` | `a–z` (26 lowercase; *Priscilla Filet* Fig. 126) | `ą ć ę ł ń ó ś ź ż` (9) | `9` / `14` / `3` rows |
| `antique-cross-stitch-lower-11` | `a–z` (26 lowercase; BSB plate `31962004370189` p. 3) | `ą ć ę ł ń ó ś ź ż` (9) | `7` / `11` / `5` rows |
| `mab-italic-serif-9` | `A–Z`, `&`, `0–9` (37 glyphs; Harvard `31962004370171` p. 9) | `Ą Ć Ę Ł Ń Ó Ś Ź Ż` (9) | `9`-row cap & digit · `12` asc · `3` desc |
| `mab-ornate-script-9` | `A–Z`, `a–z`, `.` (53 glyphs; Harvard `31962004370171` p. 7) | `Ą–Ż`, `ą–ż` (18) | `5` / `9` cap (`10` asc) / `7` desc |

<!-- Temporarily commented out: non-public-domain fonts
| `crossbar-lower-11` | `a–z` (26 lowercase; auto-lowercases uppercase input) | `ą ć ę ł ń ó ś ź ż` (9) | `7` / `11` (`12` looped `l`) / `6` rows |
| `script-italic-11` | `a–z`, `A–Z`, `0–9` (62 glyphs) | `ą ć ę ł ń ó ś ź ż` & `Ą Ć Ę Ł Ń Ó Ś Ź Ż` (18) | `6` / `11` / `5` rows (`7`-row digits) |

#### `crossbar-lower-11`
Decorative lowercase pixel alphabet with 3-pixel horizontal stroke crossbars, looped ascenders/descenders, and Polish diacritics:

![crossbar-lower-11 font specimen](tools/fonts/crossbar-lower-11/preview.png)

```bash
python3 tools/bitmap_alphabet_chart.py compose \
  --font crossbar-lower-11 --text "zażółć gęślą jaźń" --out-dir out/ --ascii
```

#### `script-italic-11`
Ornate italic script alphabet with uppercase, lowercase, digits, and full uppercase/lowercase Polish diacritics:

![script-italic-11 font specimen](tools/fonts/script-italic-11/preview.png)

```bash
python3 tools/bitmap_alphabet_chart.py compose \
  --font script-italic-11 --text "Zażółć gęślą jaźń 1984" --out-dir out/ --ascii
```
-->

#### `priscilla-script-lower-7`
[*Priscilla Juniors' Cross Stitch Book*](https://archive.org/details/PriscillaJuniorsCrossStitchBook) (1914, p. 30) **Small Script Alphabet** — slanted lowercase italic script (`a–z`, `.`) with 9 matching lowercase Polish diacritics:

![priscilla-script-lower-7 font specimen](tools/fonts/priscilla-script-lower-7/preview.png)

```bash
python3 tools/bitmap_alphabet_chart.py compose \
  --font priscilla-script-lower-7 --text "zażółć gęślą jaźń" --out-dir out/ --ascii
```

#### `priscilla-block-lower-7`
[*Priscilla Juniors' Cross Stitch Book*](https://archive.org/details/PriscillaJuniorsCrossStitchBook) (1914, p. 30) **Small Block Alphabet** — compact serifed lowercase block letters (`a–z`, `.`) with 9 matching lowercase Polish diacritics:

![priscilla-block-lower-7 font specimen](tools/fonts/priscilla-block-lower-7/preview.png)

```bash
python3 tools/bitmap_alphabet_chart.py compose \
  --font priscilla-block-lower-7 --text "zażółć gęślą jaźń" --out-dir out/ --ascii
```

#### `priscilla-simple-caps-7`
[*Priscilla Juniors' Cross Stitch Book*](https://archive.org/details/PriscillaJuniorsCrossStitchBook) (1914, p. 31) **A Simple Alphabet** — delicate 7-row eyelet-serif capitals (`A–Z`, `.`) with 9 matching uppercase Polish diacritics (auto-uppercases lowercase input):

![priscilla-simple-caps-7 font specimen](tools/fonts/priscilla-simple-caps-7/preview.png)

```bash
python3 tools/bitmap_alphabet_chart.py compose \
  --font priscilla-simple-caps-7 --text "ZAŻÓŁĆ GĘŚLĄ JAŹŃ" --out-dir out/ --ascii
```

#### `priscilla-block-caps-8`
[*Priscilla Juniors' Cross Stitch Book*](https://archive.org/details/PriscillaJuniorsCrossStitchBook) (1914, p. 31) **Capital Block Alphabet** — bold 8-row slab-serif capitals (`A–Z`, `.`) with 9 matching uppercase Polish diacritics (auto-uppercases lowercase input):

![priscilla-block-caps-8 font specimen](tools/fonts/priscilla-block-caps-8/preview.png)

```bash
python3 tools/bitmap_alphabet_chart.py compose \
  --font priscilla-block-caps-8 --text "ZAŻÓŁĆ GĘŚLĄ JAŹŃ" --out-dir out/ --ascii
```

#### `priscilla-eleven-mesh-11`
[*Priscilla Juniors' Cross Stitch Book*](https://archive.org/details/PriscillaJuniorsCrossStitchBook) (1914, p. 32) **Eleven-Mesh Alphabet (Suitable for Towels)** — ornate 11-row notched-serif capitals (`A–Z`) with 9 matching uppercase Polish diacritics (auto-uppercases lowercase input):

![priscilla-eleven-mesh-11 font specimen](tools/fonts/priscilla-eleven-mesh-11/preview.png)

```bash
python3 tools/bitmap_alphabet_chart.py compose \
  --font priscilla-eleven-mesh-11 --text "ZAŻÓŁĆ GĘŚLĄ JAŹŃ" --out-dir out/ --ascii
```

#### `brooks-numerals-6`
*Patterns for Cross Stitch, 1913* — Plate 1 (`COPYRIGHT 1910`, Jenny Brooks Co., Salem, Mass.; Museum of Fine Arts, Boston copy) — crisp 6-row cross-stitch numerals (`1–9, 0`):

![brooks-numerals-6 font specimen](tools/fonts/brooks-numerals-6/preview.png)

```bash
python3 tools/bitmap_alphabet_chart.py compose \
  --font brooks-numerals-6 --text "1910 2026" --out-dir out/ --ascii
```

#### `brooks-floral-caps-10`
*Patterns for Cross Stitch, 1913* — Plate 4 (`COPYRIGHT 1910`, Jenny Brooks Co., Salem, Mass.; Museum of Fine Arts, Boston copy) — 10-row uppercase cross-stitch capitals (`A–Z`) with centered rosette flourishes:

![brooks-floral-caps-10 font specimen](tools/fonts/brooks-floral-caps-10/preview.png)

```bash
python3 tools/bitmap_alphabet_chart.py compose \
  --font brooks-floral-caps-10 --text "SOFTWEAR" --out-dir out/ --ascii
```

#### `dmc-couture-caps-7`
[*L'ABC de la Couture*](https://archive.org/details/abc-de-la-couture) (*Bibliothèque D·M·C*, Éditions Th. de Dillmont, Mulhouse, France; printing `1034`, p. 15) — crisp 7-row French linen-marking capitals & numerals (`A–Z`, `0–9`, plus 9 uppercase Polish diacritics):

![dmc-couture-caps-7 font specimen](tools/fonts/dmc-couture-caps-7/preview.png)

```bash
python3 tools/bitmap_alphabet_chart.py compose \
  --font dmc-couture-caps-7 --text "ZAŻÓŁĆ 1935" --out-dir out/ --ascii
```

#### `dillmont-script-caps-26`
[*Alphabete für die Stickerin*](https://archive.org/details/alphabetefrdiest00dill) (*Bibliothek D·M·C*, Thérèse de Dillmont, Mulhouse, ca. 1900, `Tafeln 2–3`, pp. 6–7; Smithsonian Libraries copy) — ornate 26-row calligraphic cross-stitch script capitals (`A–Z`, `&`):

![dillmont-script-caps-26 font specimen](tools/fonts/dillmont-script-caps-26/preview.png)

```bash
python3 tools/bitmap_alphabet_chart.py compose \
  --font dillmont-script-caps-26 --text "A & B" --out-dir out/ --ascii
```

#### `dillmont-baroque-caps-28`
[*Alphabete für die Stickerin*](https://archive.org/details/alphabetefrdiest00dill) (*Bibliothek D·M·C*, Thérèse de Dillmont, Mulhouse, ca. 1900, `Tafeln 4–5`, pp. 8–9; Smithsonian Libraries copy) — bold 28-row scrolled baroque cross-stitch capitals (`A–Z`):

![dillmont-baroque-caps-28 font specimen](tools/fonts/dillmont-baroque-caps-28/preview.png)

```bash
python3 tools/bitmap_alphabet_chart.py compose \
  --font dillmont-baroque-caps-28 --text "KNIT" --out-dir out/ --ascii
```

#### `dillmont-rococo-caps-35`
[*Alphabete für die Stickerin*](https://archive.org/details/alphabetefrdiest00dill) (*Bibliothek D·M·C*, Thérèse de Dillmont, Mulhouse, ca. 1900, `Tafeln 6–8`, pp. 10–12; Smithsonian Libraries copy) — ornate 35-row Rococo leaf-medallion capitals (`A–Z`, with `J` aliased to `I` and a matching composite `Y`):

![dillmont-rococo-caps-35 font specimen](tools/fonts/dillmont-rococo-caps-35/preview.png)

```bash
python3 tools/bitmap_alphabet_chart.py compose \
  --font dillmont-rococo-caps-35 --text "LAB" --out-dir out/ --ascii
```

#### `dillmont-holbein-caps-7`
[*Alphabete für die Stickerin*](https://archive.org/details/alphabetefrdiest00dill) (*Bibliothek D·M·C*, Thérèse de Dillmont, Mulhouse, ca. 1900, `Tafel 10`, p. 14; Smithsonian Libraries copy) — 1-stitch-wide 7-row Holbein serif capitals (`A–Z`, `Æ`), matching 7-row cross-stitch numerals (`0–9`, `.`), and 9 uppercase Polish diacritics:

![dillmont-holbein-caps-7 font specimen](tools/fonts/dillmont-holbein-caps-7/preview.png)

```bash
python3 tools/bitmap_alphabet_chart.py compose \
  --font dillmont-holbein-caps-7 --text "ZAŻÓŁĆ 1900." --out-dir out/ --ascii
```

#### `dillmont-gothic-lower-7`
[*Alphabete für die Stickerin*](https://archive.org/details/alphabetefrdiest00dill) (*Bibliothek D·M·C*, Thérèse de Dillmont, Mulhouse, ca. 1900, `Tafel 10`, p. 14; Smithsonian Libraries copy) — bold cross-stitch Gothic/Blackletter lowercase (`a–z`), numerals (`0–9`, `.`), and 9 lowercase Polish diacritics:

![dillmont-gothic-lower-7 font specimen](tools/fonts/dillmont-gothic-lower-7/preview.png)

```bash
python3 tools/bitmap_alphabet_chart.py compose \
  --font dillmont-gothic-lower-7 --text "zażółć gęślą jaźń 1900." --out-dir out/ --ascii
```

#### `dillmont-gothic-caps-10`
[*Alphabete für die Stickerin*](https://archive.org/details/alphabetefrdiest00dill) (*Bibliothek D·M·C*, Thérèse de Dillmont, Mulhouse, ca. 1900, `Tafel 10`, p. 14; Smithsonian Libraries copy) — ornate 9–10 row cross-stitch Gothic/Blackletter capitals (`A–Z` with `J` aliased to `I`, `.`, plus 9 uppercase Polish diacritics):

![dillmont-gothic-caps-10 font specimen](tools/fonts/dillmont-gothic-caps-10/preview.png)

```bash
python3 tools/bitmap_alphabet_chart.py compose \
  --font dillmont-gothic-caps-10 --text "ZAŻÓŁĆ GĘŚLĄ." --out-dir out/ --ascii
```

#### `italian-cutwork-lower-4`
[*A Variety of Italian Cutwork*](https://archive.org/details/varietyitaliancu00bost) (Boston, p. 23, chart `c02`) — delicate 4-row x-height italic filet/cutwork lowercase (`a–z`, with `j`, `n`, and 9 lowercase Polish diacritics constructed from verbatim source strokes):

![italian-cutwork-lower-4 font specimen](tools/fonts/italian-cutwork-lower-4/preview.png)

```bash
python3 tools/bitmap_alphabet_chart.py compose \
  --font italian-cutwork-lower-4 --text "zażółć gęślą jaźń" --out-dir out/ --ascii
```

#### `priscilla-blackletter-lower-9`
[*The Priscilla Filet Crochet Book*](https://archive.org/details/priscillafiletc00robi) (Belle Robinson, Priscilla Publishing Co., Boston, 1911, Fig. 126, p. 56) — 9-row x-height Gothic/Blackletter filet crochet lowercase (`a–z`, plus 9 lowercase Polish diacritics):

![priscilla-blackletter-lower-9 font specimen](tools/fonts/priscilla-blackletter-lower-9/preview.png)

```bash
python3 tools/bitmap_alphabet_chart.py compose \
  --font priscilla-blackletter-lower-9 --text "zażółć gęślą jaźń" --out-dir out/ --ascii
```

#### `antique-cross-stitch-lower-11`
19th-century German cross-stitch lowercase alphabet (`a–z`, plus 9 lowercase Polish diacritics) digitized from Bayerische Staatsbibliothek plate `mab_31962004370189` p. 3:

![antique-cross-stitch-lower-11 font specimen](tools/fonts/antique-cross-stitch-lower-11/preview.png)

```bash
python3 tools/bitmap_alphabet_chart.py compose \
  --font antique-cross-stitch-lower-11 --text "zażółć gęślą jaźń" --out-dir out/ --ascii
```

#### `mab-italic-serif-9`
Vintage 9-row italic serif cross-stitch capitals, ampersand, and numerals (`A–Z`, `&`, `0–9`, plus 9 uppercase Polish diacritics) digitized from red-on-cream plate `mab_31962004370171` p. 9 (Harvard Library):

![mab-italic-serif-9 font specimen](tools/fonts/mab-italic-serif-9/preview.png)

```bash
python3 tools/bitmap_alphabet_chart.py compose \
  --font mab-italic-serif-9 --text "ZAŻÓŁĆ & 1900" --out-dir out/ --ascii
```

#### `mab-ornate-script-9`
Vintage ornate script cross-stitch capitals, lowercase, and period (`A–Z` with `J` aliased to `I`, `a–z`, `.`, plus all 18 Polish diacritics) digitized from red-on-cream plate `mab_31962004370171` p. 7 (Harvard Library):

![mab-ornate-script-9 font specimen](tools/fonts/mab-ornate-script-9/preview.png)

```bash
python3 tools/bitmap_alphabet_chart.py compose \
  --font mab-ornate-script-9 --text "Zażółć gęślą jaźń." --out-dir out/ --ascii
```

#### Font Sources & License
- **Priscilla Cross Stitch presets (`priscilla-script-lower-7`, `priscilla-block-lower-7`, `priscilla-simple-caps-7`, `priscilla-block-caps-8`, `priscilla-eleven-mesh-11`)**: Digitized from cross-stitch charts on pages 30–32 of [*Priscilla Juniors' Cross Stitch Book*](https://archive.org/details/PriscillaJuniorsCrossStitchBook) (The Priscilla Publishing Company, Boston, 1914), archived on the Internet Archive.
- **Priscilla Blackletter (`priscilla-blackletter-lower-9`)**: Digitized from Fig. 126 (p. 56) of [*The Priscilla Filet Crochet Book*](https://archive.org/details/priscillafiletc00robi) (Belle Robinson, Priscilla Publishing Co., Boston, 1911).
- **Italian Cutwork (`italian-cutwork-lower-4`)**: Digitized from p. 23 (chart `c02`) of [*A Variety of Italian Cutwork*](https://archive.org/details/varietyitaliancu00bost) (Boston, pre-1929).
- **Brooks font presets (`brooks-numerals-6`, `brooks-floral-caps-10`)**: Digitized from Plates 1 and 4 (`COPYRIGHT 1910`) of *Patterns for Cross Stitch, 1913* (Jenny Brooks Co., Salem, Mass.; Museum of Fine Arts, Boston copy).
- **DMC Couture 7 (`dmc-couture-caps-7`)**: Digitized from page 15 of [*L'ABC de la Couture*](https://archive.org/details/abc-de-la-couture) (*Bibliothèque D·M·C*, Éditions Th. de Dillmont, Mulhouse, France; printing `1034`). Public Domain in France/EU (expired 2005).
- **Dillmont font presets (`dillmont-*`)**: Digitized from `Tafeln 2–8, 10` (pp. 6–12, 14) of [*Alphabete für die Stickerin*](https://archive.org/details/alphabetefrdiest00dill) (*Bibliothek D·M·C*, Thérèse de Dillmont, Mulhouse, ca. 1900; Smithsonian Libraries copy, DOI `10.5479/sil.183208.39088003382769`). Public Domain / CC0 1.0 Universal.
- **Antique Cross-Stitch Lower (`antique-cross-stitch-lower-11`)**: Digitized from 19th-century German cross-stitch plate `mab_31962004370189` p. 3 (Bayerische Staatsbibliothek; Public Domain).
- **MAB Italic Serif & Ornate Script (`mab-italic-serif-9`, `mab-ornate-script-9`)**: Digitized from vintage red-on-cream cross-stitch/embroidery plates `mab_31962004370171` pp. 7 & 9 (Harvard Library; Public Domain).
- **License**: Original 19th-century and 1900–1914 printed needlework charts are in the **Public Domain** (pre-1931 / Smithsonian CC0 1.0); *L'ABC de la Couture* is in the **Public Domain in France/EU**. The digitized 1-bit bitmap sheets (`sheet.pbm`), glyph bounding-box definitions (`glyph_boxes.json`), specimen previews, and added Polish diacritic composites are dedicated to the public domain under [**CC0 1.0 Universal**](https://creativecommons.org/publicdomain/zero/1.0/).

### Environment Setup (`.agents/environment.json`) & Tests (`tests/`)
Automatically installs:
- **System tools**: `poppler-utils`, `tesseract-ocr`
- **Python packages** (`requirements.txt`): `pymupdf`, `pytesseract`, `pillow`, `numpy`, `matplotlib`, `opencv-python-headless`, `scikit-image`, `svgwrite`, `knit-script` (including `knit-graphs`, `virtual-knitting-machine`, `knitout-interpreter`), `playwright` (with Chromium), `pyserial`, and `pytest`
- **Reference & tool clones** (gitignored under `tools/`): `adafruit/knitting_machine`, `stg/knittington`, and [`softwear-lab/punchcard-scanner`](https://github.com/softwear-lab/punchcard-scanner)
- **Automated tests**: `tests/test_kh930_pdd_upload.py` (run via `pytest`)

## Quick Start

```bash
# Install system dependencies (Ubuntu/Debian)
sudo apt-get update && sudo apt-get install -y poppler-utils tesseract-ocr

# Install Python dependencies & Playwright Chromium
pip install -r requirements.txt
playwright install chromium

# Scan a punchcard, cross-stitch, or crochet filet photo into a 1-to-1 binary PNG
# (add --unwarp-curved for curved lace/book pages, --flip-output to invert 0/255)
python3 tools/punchcard_chart_scanner.py --image chart.jpg --type filet

# List built-in bitmap font presets and typeset a word into KH-930 stitch charts
python3 tools/bitmap_alphabet_chart.py list-fonts
python3 tools/bitmap_alphabet_chart.py compose \
  --font priscilla-script-lower-7 --text "fragile" --out-dir out/ --ascii

# Or typeset from your own 1-bit monochrome alphabet bitmap image
python3 tools/bitmap_alphabet_chart.py compose \
  --image alphabet_1bit.png --text "fragile" --out-dir out/ --ascii

# Analyze a pattern image
python3 tools/kh930_chart_prep.py analyze motif.png

# Prepare a 1-bit KH-930 chart with gauge preview and SVG grid
python3 tools/kh930_chart_prep.py prep photo.jpg \
  -o kh930_pattern.png --width 120 --aspect-compensate 1.35 \
  --dither atkinson --mirror --preview preview.png --svg chart.svg

# Pack or upload 1-bit PNG/BMP or .lace charts to a KH-930 over FTDI PDD1 serial
python3 tools/kh930_pdd_upload.py pack motif.png --out-dir track_out/
python3 tools/kh930_pdd_upload.py upload motif.png --port /dev/ttyUSB0

# Calculate sleeve taper schedule
python3 tools/garment_shaping.py taper \
  --sts-per-10cm 32 --rows-per-10cm 44 \
  --start-sts 64 --end-sts 112 --total-rows 160 --both-sides

# Generate a flat single-bed or double-bed tubular KH-930 sock RC schedule
python3 tools/garment_shaping.py sock \
  --stitches 32 --rows 44 --eu-size 39-40 --start-from toe --markdown
python3 tools/garment_shaping.py sock \
  --stitches 32 --rows 44 --eu-size 39-40 --bed-mode double --start-from tube --markdown

# Generate a single-bed KH-930 hood / balaclava RC schedule
python3 tools/garment_shaping.py hood \
  --stitches 32 --rows 44 --size M --method side-to-side --markdown

# Verify shared design token parity across sibling web repos & run unit tests
python3 tools/sync_tokens.py --check
pytest
```

## Connecting Your Own Reference Book Library

Personal Google Drive folder and file IDs are intentionally omitted from this public repository. To wire up your own scanned Brother manuals or Stitch World PDFs, set these environment variables in your private project setup or local shell (e.g., `~/.bashrc` or project-scoped `env-setup.sh`):

```bash
export KM_DRIVE_FOLDER_ID="<your-gdrive-folder-id>"
export KM_BOOKS_INDEX_ID="<your-KM_BOOKS_INDEX.md-file-id>"
```
