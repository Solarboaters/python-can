"""Channel preservation and legacy CSV compatibility."""

import io

import pytest

import can


@pytest.mark.parametrize("channel", [None, 0, 2, "vcan0", "can1"])
def test_channel_roundtrip(tmp_path, channel):
    path = tmp_path / "messages.csv"
    original = can.Message(
        timestamp=1700000000.125, arbitration_id=0x123, data=b"abc", channel=channel
    )
    with can.CSVWriter(path) as writer:
        writer.on_message_received(original)
    with can.CSVReader(path) as reader:
        actual = list(reader)
    assert len(actual) == 1
    assert actual[0].equals(original)


def test_legacy_seven_column_channel_remains_unspecified():
    with can.CSVReader(io.StringIO("header\n1,0x123,0,0,0,1,YQ==\n")) as reader:
        (message,) = reader
    assert message.channel is None
    assert message.data == b"a"


@pytest.mark.parametrize("row", ["1,0x123,0", "1,0x123,0,0,0,1,YQ==,0,extra"])
def test_malformed_rows_are_not_silently_discarded(row):
    with (
        can.CSVReader(io.StringIO("header\n" + row + "\n")) as reader,
        pytest.raises(ValueError),
    ):
        list(reader)
