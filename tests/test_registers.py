import pytest

from pypluggit import registers as r


def test_decode_float_low_word_first() -> None:
    assert r.decode([34338, 16697], r.DataType.FLOAT32) == pytest.approx(11.6, 0.01)


def test_decode_uint32_and_int32() -> None:
    assert r.decode([360, 0], r.DataType.UINT32) == 360
    assert r.decode([0xFFFF, 0xFFFF], r.DataType.INT32) == -1
    assert r.decode([0, 1], r.DataType.UINT32) == 65536


def test_decode_uint64() -> None:
    assert r.decode([12450, 5814, 443, 0], r.DataType.UINT64) == 1903051550882


def test_decode_string_swaps_bytes_and_strips_padding() -> None:
    words = [25942, 29806, 27753, 29793, 28521, 8302, 28277, 29801] + [0] * 8
    assert r.decode(words, r.DataType.STRING32) == "Ventilation unit"


def test_decode_rejects_wrong_length() -> None:
    with pytest.raises(ValueError, match="needs 2 registers"):
        r.decode([1], r.DataType.UINT32)


def test_encode_roundtrip() -> None:
    assert r.encode(0x8010, r.DataType.UINT32) == [0x8010, 0]
    assert r.decode(r.encode(-5, r.DataType.INT32), r.DataType.INT32) == -5


def test_encode_rejects_float() -> None:
    with pytest.raises(ValueError, match="not supported"):
        r.encode(1, r.DataType.FLOAT32)


def test_plan_reads_merges_nearby_registers() -> None:
    blocks = r.plan_reads(r.STATE_REGISTERS)
    assert [(b.address, b.count) for b in blocks] == [
        (100, 62),
        (196, 4),
        (324, 2),
        (430, 44),
        (516, 2),
        (554, 4),
        (624, 2),
    ]
    assert sum(len(b.registers) for b in blocks) == len(r.STATE_REGISTERS)


def test_plan_reads_respects_max_count() -> None:
    regs = (
        r.Register("a", 0, r.DataType.UINT32),
        r.Register("b", 10, r.DataType.UINT32),
        r.Register("c", 124, r.DataType.UINT32),
    )
    blocks = r.plan_reads(regs, max_gap=200)
    assert [(b.address, b.count) for b in blocks] == [(0, 12), (124, 2)]


def test_plan_reads_empty() -> None:
    assert r.plan_reads(()) == ()
