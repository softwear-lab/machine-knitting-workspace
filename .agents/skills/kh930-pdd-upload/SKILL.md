---
name: kh930-pdd-upload
description: Uploads 1-bit PNG/BMP stitch charts and directional L-Carriage .lace patterns to a Brother KH-930 (original electronics) over an FTDI TTL-232R-5V USB-to-serial cable using Python 3 PDD1 / FB-100 floppy emulation (tools/kh930_pdd_upload.py). Covers single-command upload, offline track packing, L-Carriage Memo prompts, transfer-safe multi-track splitting, emulator vs. AYAB trade-offs, and reference sources/licenses. Use whenever the user wants to transfer patterns to a KH-930 without AYAB, inspect .dat track files, or compile directional lace charts.
---
# Brother KH-930 Serial Floppy Upload (`tools/kh930_pdd_upload.py`)

Use `tools/kh930_pdd_upload.py` to pack 1-bit PNG/BMP charts or directional `.lace` files into 2,048-byte Brother KH-930 tracks and upload them over an **FTDI `TTL-232R-5V` USB-to-serial cable** using original KH-930 electronics (**no AYAB hardware modification**).

> **Cloud vs. Local**: Cloud workspaces do not attach directly to a physical USB serial cable. Use `pack`, `compile-lace`, and `inspect` here to generate and verify `.dat` track files, then run `upload` or `serve` on your local machine connected to the KH-930.

---

## Hardware & Safety Checklist

- **Cable**: Genuine **FTDI `FT232R` 5V TTL (`TTL-232R-5V`)** wired for the Brother **KH-930 / KH-940 / KH-950i** FB-100 floppy port (not 3.3V, not ±12V RS-232, not CH340/Prolific clones).
- **Power safety**: Always turn the KH-930 **POWER OFF** before plugging or unplugging the 4-pin serial connector on the back of the machine.
- **Backup first**: Loading a track with **`551` overwrites all custom patterns (`901`–`998`)** currently in KH-930 RAM (built-in Stitch World ROM `1`–`555` is never touched). Run **`CE` → `552` → `STEP` → `1` → `STEP`** first if you want to back up existing keypad patterns.

---

## CLI Workflow (`tools/kh930_pdd_upload.py`)

### 1. Single-Command Upload (PNG/BMP or `.lace`)
```bash
# K-Carriage 1-bit chart (Fair Isle, Tuck, Slip, Thread/Punch Lace, DBJ)
python3 tools/kh930_pdd_upload.py upload \
  .agents/skills/kh930-stitch-library/assets/waffle-stitch-chart.png \
  --port /dev/ttyUSB0 --mirror

# Directional L-Carriage .lace chart (auto-compiles passes + Memo prompts)
python3 tools/kh930_pdd_upload.py upload my_eyelet.lace --port COM3

# Pre-expanded lace PNG with explicit Memo string or .memo sidecar file
python3 tools/kh930_pdd_upload.py upload lace_passes.png \
  --memo "L*,L*,K2,L*,L*,K2" --port /dev/cu.usbserial-XXXX
```
Then on the **KH-930 console**:
- **`CE` → `551` → `STEP` → `1` → `STEP`** (loads Track 1 into slot `901`+; repeats for Track 2, 3… if auto-split).

### 2. Offline Track Packing (Generate Virtual Floppy Disk)
```bash
python3 tools/kh930_pdd_upload.py pack pattern1.png pattern2.png \
  --disk-dir ./kh930_disk --track 1 --slot 901 --mirror
```
Writes 1,024-byte PDD1 sector files (`00.dat`–`79.dat`) plus concatenated 2,048-byte track files (`file-01.dat`, `file-02.dat`, …). Oversized motifs are automatically sliced bottom-up across sequential tracks (pass `--no-auto-split` to fail instead).

### 3. Compile Directional ASCII Lace Charts (`.lace`)
```bash
python3 tools/kh930_pdd_upload.py compile-lace my_eyelet.lace --ascii
```
- **Notation**: `.` or space (plain), `<` (Normal Lace left), `>` (Normal Lace right), `\` (Fine Lace left), `/` (Fine Lace right).
- Validates against illegal adjacent double transfers (`<<`, `>>`, `<>`, `\\`, `//`).
- Outputs a 1-bit pass PNG + matching `.memo` sidecar (`L*` = `0xA` blinking `0` Normal Lace, `F*` = `0xB` blinking `1` Fine Lace, `K2` = `0x2` K-Carriage 2 rows).
- Oversized lace charts auto-split **only on `K2` K-Carriage boundaries** so L-Carriage transfer sequences are never cut mid-pass.

### 4. Inspect Any 2,048-Byte `.dat` Track File
```bash
python3 tools/kh930_pdd_upload.py inspect ./kh930_disk/file-01.dat --ascii
```
Lists every stored pattern (`901`–`998`), dimensions, byte size, memory offsets, and optional ASCII stitch + Memo preview.

### 5. Serve an Existing Virtual Disk (Load `551` & Save `552`)
```bash
python3 tools/kh930_pdd_upload.py serve --disk-dir ./kh930_disk --port /dev/ttyUSB0
```
KH-930 console floppy codes: `550` Format · `551` **Load** track → KH-930 · `552` **Save** KH-930 → computer · `553` Delete track.

---

## Limitations: Serial Floppy Emulator vs. AYAB

| Feature / Constraint | PDD1 Serial Floppy Emulator (`kh930_pdd_upload.py`) | AYAB (Arduino / Shield Replacement) |
| --- | --- | --- |
| **Hardware modification** | **None** — plugs into stock FB-100 port; KH-930 stays 100% original | Opens machine and replaces/bypasses original controller board |
| **Built-in ROM & console keys** | **All preserved** (555 Stitch World I patterns, `Mirror`, `Double Width/Length`, `Upside Down`, `KHC`, `KRC`) | Original console & built-in ROM patterns are bypassed while AYAB runs |
| **Single-track RAM limit** | **~1,074 bytes safe RAM per track** (~8,000–8,500 stitches, e.g. `100×80` or `200×40`); larger motifs require loading sequential tracks (`551` → Track 1, 2, 3…) | **Virtually unlimited** — streams needle selections live row-by-row from host PC |
| **Laptop tethered while knitting?** | **No** — unplug after `551` load and knit standalone from KH-930 RAM | **Yes** — computer must stay connected for every carriage pass |
| **L-Carriage Lace & Memo prompts** | **Supported** via `.lace` compiler & Memo nibbles (`L*`, `F*`, `K2`) shown on KH-930 LEDs | Supported in AYAB software on the host PC screen |
| **Multi-color DBJ (3–4 colors)** | Works via pre-separated 1-bit bitmaps (`kh930_chart_prep.py dbj-sep`) or native 2-color `KRC`, within track RAM | Native multi-color streaming with no per-track RAM ceiling |
| **Interactive row tracking / shaping** | No live carriage feedback to PC (use KH-930 row counter + `garment-shaping-calc` RC table) | Live carriage position tracking on PC screen |

**When to choose which**: Default to **`kh930-pdd-upload`** (original electronics) for stitch repeats, Fair Isle, Tuck/Slip, Thread/L-Carriage Lace, 2-color `KRC` DBJ, and moderate motifs. Fall back to **AYAB** only when knitting huge full-garment non-repeating images where reloading multiple tracks via `551` would be impractical, or when you specifically need live PC row-by-row control.

---

## Sources & Licenses

`tools/kh930_pdd_upload.py` is a clean-room Python 3 implementation written for `softwear-lab/machine-knitting-workspace`, informed by the following open technical references (cloned into `tools/kh930-ref/`):

1. **Adafruit / Steve Conklin — `knitting_machine` (`Electroknit`)**
   - Source: [github.com/adafruit/knitting_machine](https://github.com/adafruit/knitting_machine) (`PDDemulate.py`, `brother.py`, `insertpattern.py`; Copyright 2009 Steve Conklin)
   - License: **GNU General Public License v2.0 or later (`GPL-2.0-or-later`)**
   - Used as reference for the Tandy PDD1 / Brother FB-100 FDC serial protocol (`ZZ 0x08`, `R`, `W`/`X`, `A`, `B`/`C`, `S`, `F`/`G`) and KH-930 bottom-up nibble & memo memory layout.
2. **`stg/knittington` Format & Lace Documentation**
   - Source: [github.com/stg/knittington](https://github.com/stg/knittington) (`doc/kh940_format.txt`, `doc/lace_format.rst`, `lace/lace_compiler.py`)
   - License: **No explicit license file in upstream repository** (all rights reserved by upstream author; consulted solely as a technical format specification for KH-930/KH-940 RAM offsets, BCD headers, `CONTROL_DATA`, Memo nibble codes `0x0`–`0xE`, and directional ASCII lace transfer conventions — no upstream code was copied).
3. **Runtime Python Dependencies**
   - `Pillow` (MIT-CMU / HPND) · `NumPy` (BSD-3-Clause) · `pyserial` (BSD-3-Clause) · `pytest` (MIT, dev/tests).
