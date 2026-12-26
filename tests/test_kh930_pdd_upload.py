"""Unit tests for tools/kh930_pdd_upload.py (Brother KH-930 binary format & PDD1 emulator)."""

from __future__ import annotations

import io
import sys
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))

import kh930_pdd_upload as pdd


class FakeSerial:
    """In-memory serial stream for testing PDD1Emulator without physical hardware."""

    def __init__(self, incoming: bytes) -> None:
        self._in = io.BytesIO(incoming)
        self._out = io.BytesIO()
        self.closed = False

    def read(self, size: int = 1) -> bytes:
        return self._in.read(size)

    def write(self, data: bytes) -> int:
        return self._out.write(data)

    def flush(self) -> None:
        pass

    def close(self) -> None:
        self.closed = True

    @property
    def written(self) -> bytes:
        return self._out.getvalue()


def make_opmode_packet(req: int, payload: bytes = b"") -> bytes:
    """Build a valid PDD1 OpMode packet: b'ZZ' + req + len + payload + checksum."""
    checksum = ((req + len(payload) + sum(payload)) % 0x100) ^ 0xFF
    return b"ZZ" + bytes([req, len(payload)]) + payload + bytes([checksum])


@pytest.mark.parametrize(
    "width,height",
    [
        (4, 4),
        (6, 5),
        (9, 9),  # odd nibbles per row & odd total nibbles
        (24, 24),
        (200, 10),  # full KH-930 bed width
        (1, 1),
    ],
)
def test_encode_decode_roundtrip(width: int, height: int) -> None:
    rng = np.random.default_rng(seed=width * 1000 + height)
    grid = rng.integers(0, 2, size=(height, width), dtype=np.uint8)

    track = pdd.build_kh930_track([(901, grid)])
    assert len(track) == pdd.KH930_TRACK_BYTES

    # Verify LOADED_PATTERN header at 0x07EA = 0x19 0x01 (slot 901)
    assert track[0x07EA] == 0x19
    assert track[0x07EB] == 0x01
    assert track[0x07FF] == 0x02

    entries = pdd.parse_kh930_track(track)
    assert len(entries) == 1
    entry = entries[0]
    assert entry.number == 901
    assert entry.width == width
    assert entry.height == height
    assert np.array_equal(entry.grid, grid)


def test_multiple_patterns_single_track() -> None:
    g1 = np.array([[1, 0, 1, 0], [0, 1, 0, 1]], dtype=np.uint8)
    g2 = np.array([[1, 1, 1], [1, 0, 1], [1, 1, 1]], dtype=np.uint8)
    g3 = np.ones((5, 7), dtype=np.uint8)

    track = pdd.build_kh930_track([(901, g1), (902, g2), (903, g3)])
    entries = pdd.parse_kh930_track(track)
    assert [e.number for e in entries] == [901, 902, 903]
    assert np.array_equal(entries[0].grid, g1)
    assert np.array_equal(entries[1].grid, g2)
    assert np.array_equal(entries[2].grid, g3)
    # LOADED_PATTERN reflects last written pattern (903)
    assert track[0x07EA] == 0x19
    assert track[0x07EB] == 0x03


def test_real_waffle_stitch_chart_roundtrip(tmp_path: Path) -> None:
    waffle_png = (
        Path(__file__).resolve().parent.parent
        / ".agents/skills/kh930-stitch-library/assets/waffle-stitch-chart.png"
    )
    assert waffle_png.is_file()

    summary = pdd.pack_images_to_disk(
        [waffle_png], tmp_path, start_track=1, start_slot=901
    )
    assert len(summary) == 1
    track_num, slot_num, w, h, _ = summary[0]
    assert (track_num, slot_num, w, h) == (1, 901, 24, 24)

    # Paired sectors 00.dat + 01.dat must equal file-01.dat
    s0 = (tmp_path / "00.dat").read_bytes()
    s1 = (tmp_path / "01.dat").read_bytes()
    f1 = (tmp_path / "file-01.dat").read_bytes()
    assert len(s0) == 1024 and len(s1) == 1024
    assert s0 + s1 == f1

    entries = pdd.parse_kh930_track(f1)
    assert len(entries) == 1
    expected = pdd.load_image_grid(waffle_png)
    assert np.array_equal(entries[0].grid, expected)


def test_auto_split_oversized_pattern_across_tracks(tmp_path: Path) -> None:
    # 160 stitches x 120 rows needs ~2460 bytes -> must auto-split across 3 KH-930 tracks
    rng = np.random.default_rng(42)
    big = rng.integers(0, 2, size=(120, 160), dtype=np.uint8)
    img_path = tmp_path / "big_sweater.png"
    Image.fromarray(((1 - big) * 255).astype(np.uint8), mode="L").convert("1").save(
        img_path
    )

    disk_dir = tmp_path / "disk"
    summary = pdd.pack_images_to_disk([img_path], disk_dir, auto_split=True)
    assert len(summary) >= 3

    # Reconstruct full image from tracks in bottom-up knitting order
    bottom_up_bands = []
    for track_num, slot_num, _, _, _ in summary:
        raw = (disk_dir / f"file-{track_num:02d}.dat").read_bytes()
        entries = pdd.parse_kh930_track(raw)
        assert len(entries) == 1
        assert entries[0].number == slot_num
        bottom_up_bands.append(np.flipud(entries[0].grid))

    reconstructed = np.flipud(np.vstack(bottom_up_bands))
    assert np.array_equal(reconstructed, big)


def test_no_auto_split_raises_on_oversized(tmp_path: Path) -> None:
    big = np.zeros((120, 160), dtype=np.uint8)
    img_path = tmp_path / "too_big.png"
    Image.fromarray(((1 - big) * 255).astype(np.uint8), mode="L").convert("1").save(
        img_path
    )

    with pytest.raises(ValueError, match="exceeding KH-930 single-track safe limit"):
        pdd.pack_images_to_disk([img_path], tmp_path / "disk", auto_split=False)


def test_pdd1_emulator_load_551_and_save_552(tmp_path: Path) -> None:
    disk = pdd.VirtualPDD1Disk(tmp_path / "disk")
    grid = np.array([[1, 0, 1, 1], [0, 1, 0, 0], [1, 1, 0, 1]], dtype=np.uint8)
    track1 = pdd.build_kh930_track([(901, grid)])
    disk.write_track(1, track1)

    # Simulate KH-930 sequence:
    # 1) OpMode ZZ 0x08 -> switch to FDC mode
    # 2) Read Sector 0 & Sector 1 (KH-930 551 Load Track 1)
    # 3) Write Sector 2 & Sector 3 (KH-930 552 Save Track 2)
    sector2_payload = bytes([0xAA] * 1024)
    sector3_payload = bytes([0xBB] * 1024)
    tx_stream = (
        make_opmode_packet(0x08)
        + b"R 0\r\r"
        + b"R 1\r\r"
        + b"W 2\r"
        + sector2_payload
        + b"W 3\r"
        + sector3_payload
    )

    fake_ser = FakeSerial(tx_stream)
    emu = pdd.PDD1Emulator(disk, fake_ser, verbose=False)
    emu.serve_forever()

    assert emu.fdc_mode is True
    expected_rx = (
        b"00000000"
        + track1[:1024]
        + b"00010000"
        + track1[1024:]
        + b"00020000"
        + b"00020000"
        + b"00030000"
        + b"00030000"
    )
    assert fake_ser.written == expected_rx
    assert (
        tmp_path / "disk" / "file-02.dat"
    ).read_bytes() == sector2_payload + sector3_payload


def test_pdd1_emulator_id_and_format_commands(tmp_path: Path) -> None:
    disk = pdd.VirtualPDD1Disk(tmp_path / "disk")
    id_bytes = b"BROTHER930ID"

    tx_stream = (
        make_opmode_packet(0x08)
        + b"B 0\r"
        + id_bytes  # Write ID for sector 0
        + b"A 0\r\r"  # Read ID for sector 0
        + b"S 0\r"
        + id_bytes  # Search ID (match -> 00000000)
        + b"S 0\r"
        + b"WRONG_ID_123"  # Search ID (miss -> 40000000)
        + b"F 5\r"  # Format disk (1024 B/sector)
    )
    fake_ser = FakeSerial(tx_stream)
    emu = pdd.PDD1Emulator(disk, fake_ser, verbose=False)
    emu.serve_forever()

    expected_rx = (
        b"00000000"
        + b"00000000"  # B 0
        + b"00000000"
        + id_bytes  # A 0
        + b"00000000"
        + b"00000000"  # S 0 match
        + b"00000000"
        + b"40000000"  # S 0 miss
        + b"00000000"  # F 5
    )
    assert fake_ser.written == expected_rx
    # After Format, emulator resets to OpMode and wipes sector 0 ID
    assert emu.fdc_mode is False
    assert disk.get_sector_id(0) == b"\x00" * 12


def test_cli_pack_and_inspect(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    waffle_png = (
        Path(__file__).resolve().parent.parent
        / ".agents/skills/kh930-stitch-library/assets/waffle-stitch-repeat-4x4.png"
    )
    disk_dir = tmp_path / "vdisk"

    rc_pack = pdd.main(
        ["pack", str(waffle_png), "--disk-dir", str(disk_dir), "--mirror"]
    )
    assert rc_pack == 0
    out_pack = capsys.readouterr().out
    assert "Track 01 -> Slot 901 (4 sts x 4 rows" in out_pack

    rc_insp = pdd.main(["inspect", str(disk_dir / "file-01.dat"), "--ascii"])
    assert rc_insp == 0
    out_insp = capsys.readouterr().out
    assert "Pattern 901: 4 sts x 4 rows" in out_insp
    assert "██" in out_insp


def test_memo_nibble_encode_decode_roundtrip() -> None:
    grid = np.zeros((5, 8), dtype=np.uint8)
    memos = (
        pdd.MEMO_NORMAL_LACE,
        pdd.MEMO_NORMAL_LACE,
        pdd.MEMO_K_CARRIAGE,
        pdd.MEMO_FINE_LACE,
        pdd.MEMO_K_CARRIAGE,
    )
    track = pdd.build_kh930_track([(901, grid, memos)])
    entries = pdd.parse_kh930_track(track)
    assert len(entries) == 1
    assert entries[0].memos == memos


def test_parse_memo_spec_string_and_file(tmp_path: Path) -> None:
    parsed = pdd.parse_memo_spec("L*, L, K2, F*, 0, 4", expected_rows=6)
    assert parsed == (0xA, 0xA, 0x2, 0xB, 0x0, 0x4)

    memo_file = tmp_path / "sample.memo"
    memo_file.write_text("L* # pass 1\nK2 # pass 2\nF* # pass 3\n", encoding="utf-8")
    assert pdd.parse_memo_spec(str(memo_file), expected_rows=3) == (0xA, 0x2, 0xB)

    with pytest.raises(ValueError, match="Memo length"):
        pdd.parse_memo_spec("L, K2", expected_rows=4)


def test_compile_lace_normal_and_fine_plus_validation() -> None:
    lace_src = "# Simple eyelet & fine-lace test\n..>..<..\n../..\\..\n........"
    grid, memos = pdd.compile_lace_text(lace_src)
    assert grid.shape[1] == 8
    # Bottom line "........" -> 1 K2 pass
    # Middle line "../..\\.." -> 2 transfer passes + 1 empty fine pass + 1 K2 = 4 passes
    # Top line "..>..<.." -> 2 transfer passes + 1 empty normal pass + 1 K2 = 4 passes
    assert grid.shape[0] == 9
    assert memos == (
        pdd.MEMO_K_CARRIAGE,
        pdd.MEMO_FINE_LACE,
        pdd.MEMO_FINE_LACE,
        pdd.MEMO_FINE_LACE,
        pdd.MEMO_K_CARRIAGE,
        pdd.MEMO_NORMAL_LACE,
        pdd.MEMO_NORMAL_LACE,
        pdd.MEMO_NORMAL_LACE,
        pdd.MEMO_K_CARRIAGE,
    )

    # Invalid adjacent double transfer must be rejected
    with pytest.raises(ValueError, match="invalid adjacent transfer"):
        pdd.compile_lace_text("..<<....\n")
    with pytest.raises(ValueError, match="invalid adjacent transfer"):
        pdd.compile_lace_text("..//....\n")


def test_lace_auto_split_snaps_to_k_carriage_boundaries() -> None:
    # Build a 160-stitch wide lace chart with 30 lace rows -> 120 passes (~2460 B -> 3 tracks)
    row_pattern = ("..>..<.." * 20)[:160]
    lace_src = "\n".join([row_pattern] * 30)
    grid, memos = pdd.compile_lace_text(lace_src)
    assert grid.shape == (120, 160)

    bands = pdd.split_grid_for_tracks(grid, memos=memos)
    assert len(bands) >= 3
    for _, _, band_grid, band_memos in bands:
        assert band_memos is not None
        assert len(band_memos) == band_grid.shape[0]
        # Every band must end cleanly on a K-Carriage knit pass (never mid-L-Carriage transfer)
        assert band_memos[-1] == pdd.MEMO_K_CARRIAGE


def test_cli_compile_lace_and_pack_inspect(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    lace_file = tmp_path / "eyelet.lace"
    lace_file.write_text("..>..<..\n........\n", encoding="utf-8")

    out_png = tmp_path / "eyelet.png"
    assert (
        pdd.main(["compile-lace", str(lace_file), "-o", str(out_png), "--ascii"]) == 0
    )
    assert out_png.is_file()
    assert out_png.with_suffix(".memo").is_file()

    # Packing the .lace file directly should preserve memos in the KH-930 track
    disk_dir = tmp_path / "disk"
    assert pdd.main(["pack", str(lace_file), "--disk-dir", str(disk_dir)]) == 0
    capsys.readouterr()

    assert pdd.main(["inspect", str(disk_dir / "file-01.dat"), "--ascii"]) == 0
    insp_out = capsys.readouterr().out
    assert "+ memos" in insp_out
    assert "[L*]" in insp_out
    assert "[K2]" in insp_out
