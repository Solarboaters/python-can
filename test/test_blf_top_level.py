"""Read uncontained BLF records without dropping mixed-layout messages."""

import zlib

import pytest

import can
from can.io import blf


@pytest.mark.parametrize("compression", [0, 6])
@pytest.mark.parametrize("layout", ["direct", "container-direct", "direct-container"])
def test_top_level_records(tmp_path, compression, layout):
    source = tmp_path / "source.blf"
    expected = [
        can.Message(
            timestamp=1700000000.0, arbitration_id=0x123, data=b"abc", channel=0
        ),
        can.Message(
            timestamp=1700000000.25,
            arbitration_id=0x456,
            data=bytes(range(12)),
            is_fd=True,
            bitrate_switch=True,
            channel=1,
        ),
    ]
    with can.BLFWriter(source, compression_level=compression) as writer:
        for message in expected:
            writer.on_message_received(message)
    original = source.read_bytes()
    header = list(blf.FILE_HEADER_STRUCT.unpack_from(original))
    container = original[header[1] :]
    _, _, _, object_size, object_type = blf.OBJ_HEADER_BASE_STRUCT.unpack_from(
        container
    )
    assert object_type == blf.LOG_CONTAINER
    offset = blf.OBJ_HEADER_BASE_STRUCT.size
    method, _ = blf.LOG_CONTAINER_STRUCT.unpack_from(container, offset)
    records = container[offset + blf.LOG_CONTAINER_STRUCT.size : object_size]
    if method == blf.ZLIB_DEFLATE:
        records = zlib.decompress(records)
    bodies = {
        "direct": records,
        "container-direct": container + records,
        "direct-container": records + container,
    }
    body = bodies[layout]
    repetitions = 1 if layout == "direct" else 2
    header[10] = header[1] + len(body)
    header[12] *= repetitions
    fixture = tmp_path / "mixed.blf"
    fixture.write_bytes(
        blf.FILE_HEADER_STRUCT.pack(*header)
        + original[blf.FILE_HEADER_STRUCT.size : header[1]]
        + body
    )
    with can.BLFReader(fixture) as reader:
        actual = list(reader)
    assert len(actual) == len(expected) * repetitions
    for received, sent in zip(actual, expected * repetitions, strict=True):
        assert received.equals(sent, timestamp_delta=1e-6)
