#!/usr/bin/env python3
"""Brother KH-930 Python 3 PDD1 / FB-100 serial floppy emulator and pattern packer.

Replaces the legacy Python 2 Adafruit PDDemulate.py + insertpattern.py +
splitfile2track.py workflow with a single Python 3 CLI for original KH-930
electronics using an FTDI TTL-232R-5V USB-to-serial cable.

Subcommands:
  pack     Pack PNG/BMP image(s) into KH-930 2048-byte track files + PDD1 sectors
           (with automatic multi-track band splitting for oversized motifs).
  inspect  Inspect patterns stored in a 2048-byte KH-930 .dat track file.
  serve    Run the PDD1 / FB-100 serial floppy emulator against a disk directory.
  upload   Single-command workflow: pack image(s) into a virtual disk and launch
           the PDD1 emulator so you can press 551 -> STEP -> 1 -> STEP on KH-930.
"""

from __future__ import annotations

import argparse
import tempfile
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

import numpy as np
from PIL import Image

# Brother KH-930 hardware & memory constants (2 KB RAM = 2 x 1024-byte sectors)
KH930_MAX_NEEDLES = 200
KH930_TRACK_BYTES = 2048
KH930_SECTOR_BYTES = 1024
KH930_NUM_SECTORS = 80  # 40 tracks (sectors 0..79, paired even/odd)
KH930_MAX_TRACKS = KH930_NUM_SECTORS // 2
KH930_SECTOR_ID_BYTES = 12

KH930_HEADER_SIZE = 7
KH930_MAX_HEADERS = 98  # Patterns 901..998
KH930_PATTERN_MEM_START = 0x02AE  # First byte after 98 x 7-byte header table
KH930_INIT_PATTERN_OFFSET = 0x06DF  # Pattern stack grows downward from here
KH930_SAFE_PATTERN_BYTES = (
    KH930_INIT_PATTERN_OFFSET - KH930_PATTERN_MEM_START + 1
)  # 1074 bytes
KH930_CONTROL_OFFSET = 0x0700
KH930_LOADED_PATTERN_OFFSET = 0x07EA
KH930_LAST_BYTE_OFFSET = 0x07FF

PDD1_FORMAT_SECTOR_SIZES = {
    "0": 64,
    "1": 80,
    "2": 128,
    "3": 256,
    "4": 512,
    "5": 1024,
    "6": 1280,
}


class SerialLike(Protocol):
    """Minimal byte-stream interface compatible with pyserial.Serial and test doubles."""

    def read(self, size: int = 1) -> bytes: ...
    def write(self, data: bytes) -> int | None: ...
    def flush(self) -> None: ...
    def close(self) -> None: ...


@dataclass(frozen=True)
class PatternEntry:
    """Metadata and decoded stitch grid for a single KH-930 custom pattern."""

    number: int
    width: int
    height: int
    memo_offset: int
    pattern_offset: int
    pattern_end: int
    grid: np.ndarray  # shape (height, width), uint8, top-to-bottom (row 0 = top)


def nibbles_per_row(width: int) -> int:
    """Return the number of 4-stitch nibbles per row (nibble-aligned)."""
    return (width + 3) // 4


def bytes_for_memo(height: int) -> int:
    """Return memo table byte length: 1 nibble per row, rounded up to bytes."""
    return (height + 1) // 2


def bytes_for_pattern(width: int, height: int) -> int:
    """Return packed stitch-data byte length."""
    total_nibbles = height * nibbles_per_row(width)
    return (total_nibbles + 1) // 2


def bytes_for_pattern_and_memo(width: int, height: int) -> int:
    """Return total KH-930 RAM bytes required for one pattern (memo + stitch bits)."""
    return bytes_for_memo(height) + bytes_for_pattern(width, height)


def encode_bcd3(value: int) -> tuple[int, int, int]:
    """Encode an integer 0..999 into three BCD nibbles (hundreds, tens, ones)."""
    if not 0 <= value <= 999:
        raise ValueError(f"BCD value out of range 0..999: {value}")
    return value // 100, (value // 10) % 10, value % 10


def decode_bcd3(hundreds: int, tens: int, ones: int) -> int:
    """Decode three BCD nibbles into an integer."""
    return hundreds * 100 + tens * 10 + ones


def load_image_grid(
    image_path: Path,
    *,
    threshold: int = 128,
    invert: bool = False,
    mirror: bool = False,
) -> np.ndarray:
    """Load an image into a binary uint8 grid (1 = black/selected, 0 = white/unselected)."""
    img = Image.open(image_path).convert("L")
    arr = np.array(img, dtype=np.uint8)
    grid = (arr < threshold).astype(np.uint8)
    if invert:
        grid = 1 - grid
    if mirror:
        grid = np.fliplr(grid)
    height, width = grid.shape
    if width < 1 or width > KH930_MAX_NEEDLES:
        raise ValueError(
            f"Pattern width {width} must be between 1 and {KH930_MAX_NEEDLES} needles."
        )
    if height < 1 or height > 999:
        raise ValueError(f"Pattern height {height} must be between 1 and 999 rows.")
    return grid


def max_rows_per_track(width: int, max_bytes: int = KH930_SAFE_PATTERN_BYTES) -> int:
    """Return the maximum number of knit rows of `width` stitches that fit in one KH-930 track."""
    if width < 1 or width > KH930_MAX_NEEDLES:
        raise ValueError(f"Invalid width {width}; expected 1..{KH930_MAX_NEEDLES}")
    # Binary search for exact maximum height (accounts for nibble/byte rounding)
    lo, hi = 1, 999
    best = 0
    while lo <= hi:
        mid = (lo + hi) // 2
        if bytes_for_pattern_and_memo(width, mid) <= max_bytes:
            best = mid
            lo = mid + 1
        else:
            hi = mid - 1
    return best


def split_grid_for_tracks(
    grid: np.ndarray,
    *,
    max_bytes: int = KH930_SAFE_PATTERN_BYTES,
) -> list[tuple[int, int, np.ndarray]]:
    """Split a tall grid into bottom-up horizontal bands that each fit in one KH-930 track.

    Returns a list of (knit_row_start_1based, knit_row_end_1based, band_grid) ordered
    in knitting order (bottom band first = Track 1).
    """
    height, width = grid.shape
    if bytes_for_pattern_and_memo(width, height) <= max_bytes:
        return [(1, height, grid)]

    rows_per_band = max_rows_per_track(width, max_bytes=max_bytes)
    if rows_per_band < 1:
        raise ValueError(f"Width {width} cannot fit even 1 row in {max_bytes} bytes.")

    # Flip to bottom-up knitting order, slice into bands, then flip each band back to top-down
    bottom_up = np.flipud(grid)
    bands: list[tuple[int, int, np.ndarray]] = []
    for start_0 in range(0, height, rows_per_band):
        end_0 = min(height, start_0 + rows_per_band)
        band_top_down = np.flipud(bottom_up[start_0:end_0]).copy()
        bands.append((start_0 + 1, end_0, band_top_down))
    return bands


def encode_pattern_bytes(grid: np.ndarray) -> bytes:
    """Encode a top-down binary grid into Brother KH-930 packed pattern bytes.

    Matches brother.py / insertpattern.py layout:
      - Row 0 packed first is the BOTTOM knit row (grid[-1]).
      - Each row is padded to 4-stitch nibbles; bit 0 = stitch 0 .. bit 3 = stitch 3.
      - Nibbles are paired into bytes (even nibble = low nibble, odd nibble = high nibble).
      - Returned bytes are ordered from pattern_offset downward (index 0 written at
        pattern_offset, index 1 at pattern_offset - 1, etc.).
    """
    height, width = grid.shape
    nibs_row = nibbles_per_row(width)
    nibbles_list: list[int] = []

    for row_idx in range(height - 1, -1, -1):
        row = grid[row_idx]
        for s in range(nibs_row):
            nib = 0
            for bit in range(4):
                col = s * 4 + bit
                if col >= width:
                    break
                if int(row[col]):
                    nib |= 1 << bit
            nibbles_list.append(nib)

    if len(nibbles_list) % 2 == 1:
        nibbles_list.append(0)

    out = bytearray()
    for i in range(0, len(nibbles_list), 2):
        out.append(nibbles_list[i] | (nibbles_list[i + 1] << 4))
    return bytes(out)


def build_kh930_track(
    patterns: Sequence[tuple[int, np.ndarray]],
) -> bytes:
    """Build a complete, valid 2,048-byte Brother KH-930 track binary image.

    `patterns` is a sequence of `(pattern_number, grid)` tuples where
    `pattern_number` is in 901..998.
    """
    if not patterns:
        raise ValueError("At least one pattern is required to build a KH-930 track.")
    if len(patterns) > KH930_MAX_HEADERS:
        raise ValueError(
            f"KH-930 supports at most {KH930_MAX_HEADERS} patterns per track."
        )

    buf = bytearray([0x55] * KH930_TRACK_BYTES)
    # Zero out working/control areas per kh940_format.txt (scaled to 0x0800)
    for addr in range(0x06E7, KH930_TRACK_BYTES):
        buf[addr] = 0x00

    pptr = KH930_INIT_PATTERN_OFFSET
    last_top_offset = 0
    last_bottom_offset = 0
    last_pat_num = 901

    for idx, (pat_num, grid) in enumerate(patterns):
        if not 901 <= pat_num <= 998:
            raise ValueError(f"Pattern number must be 901..998, got {pat_num}")
        height, width = grid.shape
        if not 1 <= width <= KH930_MAX_NEEDLES:
            raise ValueError(
                f"Pattern {pat_num} width {width} out of 1..{KH930_MAX_NEEDLES}"
            )
        if not 1 <= height <= 999:
            raise ValueError(f"Pattern {pat_num} height {height} out of 1..999")

        memo_len = bytes_for_memo(height)
        patt_bytes = encode_pattern_bytes(grid)
        total_len = memo_len + len(patt_bytes)

        memo_addr = pptr
        patt_addr = pptr - memo_len
        end_addr = pptr - total_len  # byte immediately below this pattern

        min_safe_addr = (len(patterns) + 1) * KH930_HEADER_SIZE
        if end_addr + 1 < min_safe_addr:
            raise ValueError(
                f"Pattern {pat_num} ({width}x{height}, {total_len} B) overflows KH-930 track RAM "
                f"(would reach 0x{end_addr + 1:04X}, colliding with header table end 0x{min_safe_addr:04X}). "
                "Use --auto-split to split across multiple tracks."
            )

        # Write 7-byte header entry
        # DATA_OFFSET is offset from LAST_BYTE (0x07FF) to memo_addr
        data_offset = KH930_LAST_BYTE_OFFSET - memo_addr
        rh, rt, ro = encode_bcd3(height)
        sh, st, so = encode_bcd3(width)
        ph, pt, po = encode_bcd3(pat_num)

        hdr_base = idx * KH930_HEADER_SIZE
        buf[hdr_base + 0] = (data_offset >> 8) & 0xFF
        buf[hdr_base + 1] = data_offset & 0xFF
        buf[hdr_base + 2] = (rh << 4) | rt
        buf[hdr_base + 3] = (ro << 4) | sh
        buf[hdr_base + 4] = (st << 4) | so
        buf[hdr_base + 5] = ph & 0x0F  # high nibble XX = 0x0
        buf[hdr_base + 6] = (pt << 4) | po

        # Write memo (all 0x00 = memo OFF) downward from memo_addr
        for m in range(memo_len):
            buf[memo_addr - m] = 0x00

        # Write pattern bytes downward from patt_addr
        for b_idx, b_val in enumerate(patt_bytes):
            buf[patt_addr - b_idx] = b_val

        last_bottom_offset = data_offset
        last_top_offset = KH930_LAST_BYTE_OFFSET - (end_addr + 1)
        last_pat_num = pat_num
        pptr = end_addr

    # Write FINHDR terminator entry (0x00 flag, next unused pattern number)
    next_pat_num = min(999, max(p[0] for p in patterns) + 1)
    nph, npt, npo = encode_bcd3(next_pat_num)
    fin_base = len(patterns) * KH930_HEADER_SIZE
    buf[fin_base + 0] = 0x00
    buf[fin_base + 1] = 0x00
    buf[fin_base + 2] = 0x55
    buf[fin_base + 3] = 0x55
    buf[fin_base + 4] = 0x55
    buf[fin_base + 5] = nph & 0x0F
    buf[fin_base + 6] = (npt << 4) | npo

    # Populate CONTROL_DATA block at 0x0700 (offsets relative to 0x07FF)
    next_free_offset = last_top_offset + 1
    header_end_offset = KH930_LAST_BYTE_OFFSET - (fin_base + KH930_HEADER_SIZE)

    def put_u16(addr: int, val: int) -> None:
        buf[addr] = (val >> 8) & 0xFF
        buf[addr + 1] = val & 0xFF

    put_u16(KH930_CONTROL_OFFSET + 0x00, next_free_offset)  # PATTERN_PTR1
    put_u16(KH930_CONTROL_OFFSET + 0x02, 0x0001)  # UNK1
    put_u16(KH930_CONTROL_OFFSET + 0x04, next_free_offset)  # PATTERN_PTR0
    put_u16(KH930_CONTROL_OFFSET + 0x06, last_bottom_offset)  # LAST_BOTTOM
    put_u16(KH930_CONTROL_OFFSET + 0x08, 0x0000)  # UNK2
    put_u16(KH930_CONTROL_OFFSET + 0x0A, last_top_offset)  # LAST_TOP
    put_u16(KH930_CONTROL_OFFSET + 0x0C, 0x0000)  # UNK3 hi
    put_u16(KH930_CONTROL_OFFSET + 0x0E, 0x8100)  # UNK3 lo
    put_u16(KH930_CONTROL_OFFSET + 0x10, header_end_offset)  # HEADER_PTR

    # LOADED_PATTERN at 0x07EA (high nibble 0x1 + 3-nibble BCD pattern number)
    lph, lpt, lpo = encode_bcd3(last_pat_num)
    buf[KH930_LOADED_PATTERN_OFFSET] = (0x1 << 4) | lph
    buf[KH930_LOADED_PATTERN_OFFSET + 1] = (lpt << 4) | lpo
    buf[KH930_LAST_BYTE_OFFSET] = 0x02

    return bytes(buf)


def parse_kh930_track(data: bytes) -> list[PatternEntry]:
    """Parse a 2,048-byte Brother KH-930 track image and decode all stored patterns."""
    if len(data) != KH930_TRACK_BYTES:
        raise ValueError(
            f"Expected {KH930_TRACK_BYTES}-byte KH-930 track, got {len(data)} bytes."
        )

    entries: list[PatternEntry] = []
    last_idx = len(data) - 1

    for idx in range(KH930_MAX_HEADERS):
        base = idx * KH930_HEADER_SIZE
        flag = data[base]
        if flag == 0x00 or flag == 0x55:
            break

        data_offset = (flag << 8) | data[base + 1]
        rh, rt = (data[base + 2] >> 4) & 0x0F, data[base + 2] & 0x0F
        ro, sh = (data[base + 3] >> 4) & 0x0F, data[base + 3] & 0x0F
        st, so = (data[base + 4] >> 4) & 0x0F, data[base + 4] & 0x0F
        ph = data[base + 5] & 0x0F
        pt, po = (data[base + 6] >> 4) & 0x0F, data[base + 6] & 0x0F

        height = decode_bcd3(rh, rt, ro)
        width = decode_bcd3(sh, st, so)
        pat_num = decode_bcd3(ph, pt, po)

        memo_addr = last_idx - data_offset
        patt_addr = memo_addr - bytes_for_memo(height)
        patt_end = memo_addr - bytes_for_pattern_and_memo(width, height)

        # Decode stitch grid (bottom-up in memory -> top-down in numpy array)
        nibs_row = nibbles_per_row(width)
        grid = np.zeros((height, width), dtype=np.uint8)
        for knit_row in range(height):
            start_nib = knit_row * nibs_row
            arr_row = height - 1 - knit_row
            col = 0
            for n_idx in range(start_nib, start_nib + nibs_row):
                byte_val = data[patt_addr - (n_idx // 2)]
                nib = (byte_val >> 4) & 0x0F if (n_idx % 2 == 1) else (byte_val & 0x0F)
                for bit in range(4):
                    if col >= width:
                        break
                    grid[arr_row, col] = (nib >> bit) & 0x01
                    col += 1

        entries.append(
            PatternEntry(
                number=pat_num,
                width=width,
                height=height,
                memo_offset=memo_addr,
                pattern_offset=patt_addr,
                pattern_end=patt_end,
                grid=grid,
            )
        )
    return entries


class VirtualPDD1Disk:
    """Filesystem-backed 80-sector (40-track) Tandy PDD1 / Brother FB-100 virtual floppy."""

    def __init__(self, base_dir: Path) -> None:
        self.base_dir = Path(base_dir)
        self.base_dir.mkdir(parents=True, exist_ok=True)
        self.sectors: list[bytes] = [
            b"\x00" * KH930_SECTOR_BYTES for _ in range(KH930_NUM_SECTORS)
        ]
        self.ids: list[bytes] = [
            b"\x00" * KH930_SECTOR_ID_BYTES for _ in range(KH930_NUM_SECTORS)
        ]
        self.last_dat_path: Path | None = None
        self._load_or_init()

    def _sector_path(self, psn: int) -> Path:
        return self.base_dir / f"{psn:02d}.dat"

    def _id_path(self, psn: int) -> Path:
        return self.base_dir / f"{psn:02d}.id"

    def track_dat_path(self, track_num: int) -> Path:
        return self.base_dir / f"file-{track_num:02d}.dat"

    def _load_or_init(self) -> None:
        for psn in range(KH930_NUM_SECTORS):
            sp = self._sector_path(psn)
            ip = self._id_path(psn)
            if sp.is_file():
                raw = sp.read_bytes()
                self.sectors[psn] = raw[:KH930_SECTOR_BYTES].ljust(
                    KH930_SECTOR_BYTES, b"\x00"
                )
            else:
                sp.write_bytes(self.sectors[psn])
            if ip.is_file():
                raw_id = ip.read_bytes()
                self.ids[psn] = raw_id[:KH930_SECTOR_ID_BYTES].ljust(
                    KH930_SECTOR_ID_BYTES, b"\x00"
                )
            else:
                ip.write_bytes(self.ids[psn])

    def format_disk(self) -> None:
        """Zero all 80 sectors and sector IDs (KH-930 command 550)."""
        for psn in range(KH930_NUM_SECTORS):
            self.sectors[psn] = b"\x00" * KH930_SECTOR_BYTES
            self.ids[psn] = b"\x00" * KH930_SECTOR_ID_BYTES
            self._sector_path(psn).write_bytes(self.sectors[psn])
            self._id_path(psn).write_bytes(self.ids[psn])

    def write_track(self, track_num: int, track_bytes: bytes) -> Path:
        """Write a 2,048-byte KH-930 track into its paired even/odd sectors + file-TT.dat."""
        if not 1 <= track_num <= KH930_MAX_TRACKS:
            raise ValueError(
                f"Track number must be 1..{KH930_MAX_TRACKS}, got {track_num}"
            )
        if len(track_bytes) != KH930_TRACK_BYTES:
            raise ValueError(
                f"Track data must be {KH930_TRACK_BYTES} bytes, got {len(track_bytes)}"
            )
        even_psn = (track_num - 1) * 2
        odd_psn = even_psn + 1
        self.sectors[even_psn] = track_bytes[:KH930_SECTOR_BYTES]
        self.sectors[odd_psn] = track_bytes[KH930_SECTOR_BYTES:]
        self._sector_path(even_psn).write_bytes(self.sectors[even_psn])
        self._sector_path(odd_psn).write_bytes(self.sectors[odd_psn])

        dat_path = self.track_dat_path(track_num)
        dat_path.write_bytes(track_bytes)
        self.last_dat_path = dat_path
        return dat_path

    def read_sector(self, psn: int) -> bytes:
        if not 0 <= psn < KH930_NUM_SECTORS:
            raise ValueError(f"Sector out of range: {psn}")
        return self.sectors[psn]

    def write_sector(self, psn: int, data: bytes) -> None:
        if not 0 <= psn < KH930_NUM_SECTORS:
            raise ValueError(f"Sector out of range: {psn}")
        if len(data) != KH930_SECTOR_BYTES:
            raise ValueError(
                f"Expected {KH930_SECTOR_BYTES} sector bytes, got {len(data)}"
            )
        self.sectors[psn] = data
        self._sector_path(psn).write_bytes(data)
        # Whenever the odd sector of a track pair is written, sync concatenated file-TT.dat
        if psn % 2 == 1:
            track_num = (psn // 2) + 1
            dat_path = self.track_dat_path(track_num)
            dat_path.write_bytes(self.sectors[psn - 1] + self.sectors[psn])
            self.last_dat_path = dat_path

    def get_sector_id(self, psn: int) -> bytes:
        if not 0 <= psn < KH930_NUM_SECTORS:
            raise ValueError(f"Sector out of range: {psn}")
        return self.ids[psn]

    def set_sector_id(self, psn: int, sector_id: bytes) -> None:
        if not 0 <= psn < KH930_NUM_SECTORS:
            raise ValueError(f"Sector out of range: {psn}")
        padded = sector_id[:KH930_SECTOR_ID_BYTES].ljust(KH930_SECTOR_ID_BYTES, b"\x00")
        self.ids[psn] = padded
        self._id_path(psn).write_bytes(padded)

    def find_sector_id(self, start_psn: int, target_id: bytes) -> bytes:
        """Return 8-byte uppercase ASCII status matching PDD1 'S' (Search ID) command."""
        if not 0 <= start_psn < KH930_NUM_SECTORS:
            return b"40000000"
        if self.ids[start_psn] == target_id:
            return f"00{start_psn:02X}0000".encode("ascii")
        return b"40000000"


class PDD1Emulator:
    """Python 3 Tandy PDD1 / Brother FB-100 serial protocol emulator."""

    def __init__(
        self,
        disk: VirtualPDD1Disk,
        stream: SerialLike,
        *,
        verbose: bool = True,
    ) -> None:
        self.disk = disk
        self.stream = stream
        self.verbose = verbose
        self.fdc_mode = False
        self.bytes_per_sector = KH930_SECTOR_BYTES

    def _log(self, msg: str) -> None:
        if self.verbose:
            print(f"[PDD1] {msg}", flush=True)

    def _read_exact(self, count: int) -> bytes:
        buf = bytearray()
        while len(buf) < count:
            chunk = self.stream.read(count - len(buf))
            if not chunk:
                raise EOFError("Serial stream closed while waiting for data.")
            buf.extend(chunk)
        return bytes(buf)

    def _read_fdc_params(self) -> list[str]:
        chars: list[str] = []
        while True:
            ch = self._read_exact(1)
            if ch == b"\r":
                break
            if ch == b" ":
                continue
            chars.append(ch.decode("ascii", errors="ignore"))
        joined = "".join(chars)
        return joined.split(",") if joined else []

    @staticmethod
    def _parse_psn(params: list[str]) -> int:
        if params and params[0]:
            val = int(params[0])
            if 0 <= val < KH930_NUM_SECTORS:
                return val
        return 0

    def _handle_op_mode_request(self) -> None:
        req = self._read_exact(1)[0]
        req_len = self._read_exact(1)[0]
        payload = self._read_exact(req_len) if req_len > 0 else b""
        checksum = self._read_exact(1)[0]

        expected = ((req + req_len + sum(payload)) % 0x100) ^ 0xFF
        if checksum != expected:
            self._log(
                f"OpMode checksum mismatch (got 0x{checksum:02X}, expected 0x{expected:02X})"
            )
            return

        if req == 0x08:
            self.fdc_mode = True
            self._log("Switched to FDC emulation mode")
        else:
            self._log(f"Ignored unsupported OpMode request 0x{req:02X}")

    def handle_one_command(self) -> None:
        """Read and process a single PDD1 OpMode or FDC-mode command."""
        first = self._read_exact(1)
        if not self.fdc_mode:
            if first == b"Z" and self._read_exact(1) == b"Z":
                self._handle_op_mode_request()
            return

        if first == b"\r":
            return
        if first == b"Z":
            if self._read_exact(1) == b"Z":
                self.fdc_mode = False
                self._handle_op_mode_request()
            return

        cmd = first.decode("ascii", errors="ignore")
        if cmd in ("F", "G"):
            params = self._read_fdc_params()
            code = params[0] if params else "5"
            self.bytes_per_sector = PDD1_FORMAT_SECTOR_SIZES.get(
                code, KH930_SECTOR_BYTES
            )
            self.disk.format_disk()
            self.stream.write(b"00000000")
            self.stream.flush()
            self.fdc_mode = False
            self._log(f"Formatted virtual disk (sector size {self.bytes_per_sector} B)")

        elif cmd == "A":
            psn = self._parse_psn(self._read_fdc_params())
            sector_id = self.disk.get_sector_id(psn)
            self.stream.write(f"00{psn:02X}0000".encode("ascii"))
            self.stream.flush()
            if self._read_exact(1) == b"\r":
                self.stream.write(sector_id)
                self.stream.flush()

        elif cmd == "R":
            psn = self._parse_psn(self._read_fdc_params())
            sector_data = self.disk.read_sector(psn)
            self.stream.write(f"00{psn:02X}0000".encode("ascii"))
            self.stream.flush()
            if self._read_exact(1) == b"\r":
                self.stream.write(sector_data)
                self.stream.flush()
            self._log(f"Sent sector {psn:02d} (Track {(psn // 2) + 1}) -> KH-930")

        elif cmd == "S":
            psn = self._parse_psn(self._read_fdc_params())
            self.stream.write(f"00{psn:02X}0000".encode("ascii"))
            self.stream.flush()
            target_id = self._read_exact(KH930_SECTOR_ID_BYTES)
            status = self.disk.find_sector_id(psn, target_id)
            self.stream.write(status)
            self.stream.flush()

        elif cmd in ("B", "C"):
            psn = self._parse_psn(self._read_fdc_params())
            self.stream.write(f"00{psn:02X}0000".encode("ascii"))
            self.stream.flush()
            sector_id = self._read_exact(KH930_SECTOR_ID_BYTES)
            self.disk.set_sector_id(psn, sector_id)
            self.stream.write(f"00{psn:02X}0000".encode("ascii"))
            self.stream.flush()

        elif cmd in ("W", "X"):
            psn = self._parse_psn(self._read_fdc_params())
            self.stream.write(f"00{psn:02X}0000".encode("ascii"))
            self.stream.flush()
            sector_data = self._read_exact(KH930_SECTOR_BYTES)
            self.disk.write_sector(psn, sector_data)
            self.stream.write(f"00{psn:02X}0000".encode("ascii"))
            self.stream.flush()
            self._log(f"Received sector {psn:02d} (Track {(psn // 2) + 1}) <- KH-930")

        else:
            self._log(f"Unknown FDC command: {first!r}")

    def serve_forever(self) -> None:
        self._log(
            "Emulator ready. Waiting for KH-930 (551 Load / 552 Save)... Press Ctrl+C to stop."
        )
        try:
            while True:
                self.handle_one_command()
        except (KeyboardInterrupt, EOFError):
            self._log("Stopping emulator.")


def open_serial_port(
    port: str, baudrate: int = 9600, rtscts: bool = True
) -> SerialLike:
    """Open an FTDI serial port via pyserial (imported lazily so offline commands work without it)."""
    try:
        import serial  # type: ignore[import-untyped]
    except ModuleNotFoundError as exc:
        raise RuntimeError(
            "pyserial is required for hardware serial communication. "
            "Install it with: pip install pyserial"
        ) from exc

    return serial.Serial(
        port=port,
        baudrate=baudrate,
        bytesize=serial.EIGHTBITS,
        parity=serial.PARITY_NONE,
        stopbits=serial.STOPBITS_ONE,
        timeout=None,
        xonxoff=False,
        rtscts=rtscts,
        dsrdtr=False,
    )


def pack_images_to_disk(
    image_paths: Sequence[Path],
    disk_dir: Path,
    *,
    start_track: int = 1,
    start_slot: int = 901,
    threshold: int = 128,
    invert: bool = False,
    mirror: bool = False,
    auto_split: bool = True,
) -> list[tuple[int, int, int, int, str]]:
    """Pack one or more PNG/BMP images into a VirtualPDD1Disk.

    Returns a list of `(track_num, slot_num, width, height, label)` records.
    """
    disk = VirtualPDD1Disk(disk_dir)
    summary: list[tuple[int, int, int, int, str]] = []
    cur_track = start_track

    if len(image_paths) == 1:
        img_path = image_paths[0]
        grid = load_image_grid(
            img_path, threshold=threshold, invert=invert, mirror=mirror
        )
        height, width = grid.shape
        needed = bytes_for_pattern_and_memo(width, height)

        if needed > KH930_SAFE_PATTERN_BYTES:
            if not auto_split:
                raise ValueError(
                    f"{img_path.name} ({width}x{height}) needs {needed} B, exceeding "
                    f"KH-930 single-track safe limit ({KH930_SAFE_PATTERN_BYTES} B). "
                    "Pass --auto-split to divide into sequential tracks."
                )
            bands = split_grid_for_tracks(grid)
            for band_idx, (r_start, r_end, band_grid) in enumerate(bands, start=1):
                track_bytes = build_kh930_track([(start_slot, band_grid)])
                disk.write_track(cur_track, track_bytes)
                bh, bw = band_grid.shape
                summary.append(
                    (
                        cur_track,
                        start_slot,
                        bw,
                        bh,
                        f"{img_path.name} [part {band_idx}/{len(bands)}: knit rows {r_start}-{r_end}]",
                    )
                )
                cur_track += 1
        else:
            track_bytes = build_kh930_track([(start_slot, grid)])
            disk.write_track(cur_track, track_bytes)
            summary.append((cur_track, start_slot, width, height, img_path.name))
    else:
        # Pack multiple images into one track if they fit, otherwise spill onto next track
        batch: list[tuple[int, np.ndarray, str]] = []
        batch_bytes = 0
        cur_slot = start_slot

        def flush_batch() -> None:
            nonlocal cur_track, batch, batch_bytes, cur_slot
            if not batch:
                return
            track_bytes = build_kh930_track([(s, g) for s, g, _ in batch])
            disk.write_track(cur_track, track_bytes)
            for s, g, name in batch:
                gh, gw = g.shape
                summary.append((cur_track, s, gw, gh, name))
            cur_track += 1
            batch = []
            batch_bytes = 0
            cur_slot = start_slot

        for img_path in image_paths:
            grid = load_image_grid(
                img_path, threshold=threshold, invert=invert, mirror=mirror
            )
            gh, gw = grid.shape
            needed = bytes_for_pattern_and_memo(gw, gh)
            if needed > KH930_SAFE_PATTERN_BYTES:
                flush_batch()
                if not auto_split:
                    raise ValueError(
                        f"{img_path.name} ({gw}x{gh}) exceeds single-track RAM ({needed} > {KH930_SAFE_PATTERN_BYTES} B)."
                    )
                bands = split_grid_for_tracks(grid)
                for band_idx, (r_start, r_end, band_grid) in enumerate(bands, start=1):
                    track_bytes = build_kh930_track([(start_slot, band_grid)])
                    disk.write_track(cur_track, track_bytes)
                    bh, bw = band_grid.shape
                    summary.append(
                        (
                            cur_track,
                            start_slot,
                            bw,
                            bh,
                            f"{img_path.name} [part {band_idx}/{len(bands)}: knit rows {r_start}-{r_end}]",
                        )
                    )
                    cur_track += 1
                continue

            if batch and (
                batch_bytes + needed > KH930_SAFE_PATTERN_BYTES or cur_slot > 998
            ):
                flush_batch()
            batch.append((cur_slot, grid, img_path.name))
            batch_bytes += needed
            cur_slot += 1

        flush_batch()

    return summary


def format_ascii_grid(grid: np.ndarray) -> str:
    """Render a binary stitch grid as an ASCII preview."""
    return "\n".join(
        "".join("██" if int(cell) else "··" for cell in row) for row in grid
    )


def cmd_pack(args: argparse.Namespace) -> int:
    images = [Path(p) for p in args.images]
    summary = pack_images_to_disk(
        images,
        Path(args.disk_dir),
        start_track=args.track,
        start_slot=args.slot,
        threshold=args.threshold,
        invert=args.invert,
        mirror=args.mirror,
        auto_split=not args.no_auto_split,
    )
    print(f"Packed {len(summary)} pattern entry(s) into virtual disk: {args.disk_dir}")
    for track_num, slot_num, w, h, label in summary:
        ram_b = bytes_for_pattern_and_memo(w, h)
        print(
            f"  Track {track_num:02d} -> Slot {slot_num} ({w} sts x {h} rows, {ram_b} B): {label}"
        )
    print("\nTo load on Brother KH-930:")
    print(
        f"  1. Run: python3 tools/kh930_pdd_upload.py serve --disk-dir {args.disk_dir} --port <YOUR_PORT>"
    )
    print(f"  2. On KH-930 console: CE -> 551 -> STEP -> {args.track} -> STEP")
    return 0


def cmd_inspect(args: argparse.Namespace) -> int:
    raw = Path(args.track_file).read_bytes()
    entries = parse_kh930_track(raw)
    print(
        f"Track file: {args.track_file} ({len(raw)} bytes, {len(entries)} pattern(s))"
    )
    for entry in entries:
        used = bytes_for_pattern_and_memo(entry.width, entry.height)
        print(
            f"  Pattern {entry.number}: {entry.width} sts x {entry.height} rows "
            f"({used} B, memo=0x{entry.memo_offset:04X}, data=0x{entry.pattern_offset:04X})"
        )
        if args.ascii:
            print(format_ascii_grid(entry.grid))
    return 0


def cmd_serve(args: argparse.Namespace) -> int:
    disk = VirtualPDD1Disk(Path(args.disk_dir))
    stream = open_serial_port(
        args.port, baudrate=args.baudrate, rtscts=not args.no_rtscts
    )
    try:
        emu = PDD1Emulator(disk, stream, verbose=not args.quiet)
        emu.serve_forever()
    finally:
        stream.close()
    return 0


def cmd_upload(args: argparse.Namespace) -> int:
    images = [Path(p) for p in args.images]
    if args.disk_dir:
        disk_dir = Path(args.disk_dir)
        tmp_ctx = None
    else:
        tmp_ctx = tempfile.TemporaryDirectory(prefix="kh930_pdd_")
        disk_dir = Path(tmp_ctx.name)

    try:
        summary = pack_images_to_disk(
            images,
            disk_dir,
            start_track=args.track,
            start_slot=args.slot,
            threshold=args.threshold,
            invert=args.invert,
            mirror=args.mirror,
            auto_split=not args.no_auto_split,
        )
        print(f"Prepared {len(summary)} entry(s) on virtual disk ({disk_dir}):")
        for track_num, slot_num, w, h, label in summary:
            print(
                f"  Track {track_num:02d} -> Slot {slot_num} ({w} sts x {h} rows): {label}"
            )
        print("\nKH-930 Console Steps:")
        tracks = sorted({row[0] for row in summary})
        for tr in tracks:
            print(f"  CE -> 551 -> STEP -> {tr} -> STEP   (loads Track {tr})")

        stream = open_serial_port(
            args.port, baudrate=args.baudrate, rtscts=not args.no_rtscts
        )
        try:
            emu = PDD1Emulator(
                VirtualPDD1Disk(disk_dir), stream, verbose=not args.quiet
            )
            emu.serve_forever()
        finally:
            stream.close()
    finally:
        if tmp_ctx is not None:
            tmp_ctx.cleanup()
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Brother KH-930 Python 3 PDD1 serial floppy emulator & 1-bit pattern packer"
    )
    sub = parser.add_subparsers(dest="command", required=True)

    def add_pack_args(p: argparse.ArgumentParser) -> None:
        p.add_argument(
            "images", nargs="+", help="1-bit/grayscale PNG or BMP stitch chart(s)"
        )
        p.add_argument(
            "--track",
            type=int,
            default=1,
            help="Starting virtual floppy track 1..40 (default: 1)",
        )
        p.add_argument(
            "--slot",
            type=int,
            default=901,
            help="Starting KH-930 pattern slot 901..998 (default: 901)",
        )
        p.add_argument(
            "--threshold",
            type=int,
            default=128,
            help="Grayscale threshold 0..255 (default: 128)",
        )
        p.add_argument(
            "--invert",
            action="store_true",
            help="Swap selected (black) and unselected (white) pixels",
        )
        p.add_argument(
            "--mirror",
            action="store_true",
            help="Mirror pattern horizontally before packing",
        )
        p.add_argument(
            "--no-auto-split",
            action="store_true",
            help="Fail instead of splitting patterns larger than one KH-930 track across multiple tracks",
        )

    p_pack = sub.add_parser(
        "pack", help="Pack PNG/BMP chart(s) into KH-930 track & PDD1 sector files"
    )
    add_pack_args(p_pack)
    p_pack.add_argument(
        "--disk-dir",
        required=True,
        help="Virtual floppy directory to write 00.dat..79.dat & file-TT.dat",
    )
    p_pack.set_defaults(func=cmd_pack)

    p_insp = sub.add_parser(
        "inspect", help="Inspect patterns inside a 2048-byte KH-930 .dat track file"
    )
    p_insp.add_argument(
        "track_file", help="Path to a 2048-byte KH-930 .dat file (e.g. file-01.dat)"
    )
    p_insp.add_argument(
        "--ascii",
        action="store_true",
        help="Print ASCII stitch preview for each pattern",
    )
    p_insp.set_defaults(func=cmd_inspect)

    p_serve = sub.add_parser(
        "serve",
        help="Run PDD1 / FB-100 serial floppy emulator for an existing disk dir",
    )
    p_serve.add_argument("--disk-dir", required=True, help="Virtual floppy directory")
    p_serve.add_argument(
        "--port",
        required=True,
        help="Serial port (e.g. COM3, /dev/ttyUSB0, /dev/cu.usbserial-...)",
    )
    p_serve.add_argument(
        "--baudrate", type=int, default=9600, help="Serial baudrate (default: 9600)"
    )
    p_serve.add_argument(
        "--no-rtscts", action="store_true", help="Disable hardware RTS/CTS flow control"
    )
    p_serve.add_argument("--quiet", action="store_true", help="Suppress transfer logs")
    p_serve.set_defaults(func=cmd_serve)

    p_up = sub.add_parser(
        "upload",
        help="Single-command: pack PNG/BMP chart(s) and immediately serve over FTDI serial",
    )
    add_pack_args(p_up)
    p_up.add_argument(
        "--port",
        required=True,
        help="Serial port (e.g. COM3, /dev/ttyUSB0, /dev/cu.usbserial-...)",
    )
    p_up.add_argument(
        "--disk-dir",
        default=None,
        help="Optional persistent virtual disk dir (defaults to temp dir)",
    )
    p_up.add_argument(
        "--baudrate", type=int, default=9600, help="Serial baudrate (default: 9600)"
    )
    p_up.add_argument(
        "--no-rtscts", action="store_true", help="Disable hardware RTS/CTS flow control"
    )
    p_up.add_argument("--quiet", action="store_true", help="Suppress transfer logs")
    p_up.set_defaults(func=cmd_upload)

    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
