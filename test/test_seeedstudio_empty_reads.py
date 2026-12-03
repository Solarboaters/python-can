"""Timeout boundaries in the production Seeed Studio receive parser."""

from unittest.mock import Mock, patch

import pytest

from can.interfaces.seeedstudio.seeedstudio import SeeedBus


@pytest.mark.parametrize("filtered", [False, True])
@pytest.mark.parametrize(
    "reads", [[b"\xaa", b""], [b"\xaa", b"\xc1", b"\x23\x01", b"x", b""]]
)
def test_empty_header_or_trailer_returns_no_message(filtered, reads):
    port = Mock()
    port.read.side_effect = reads
    filters = [{"can_id": 0x123, "can_mask": 0x7FF}] if filtered else None
    with (
        patch(
            "can.interfaces.seeedstudio.seeedstudio.serial.Serial", return_value=port
        ),
        SeeedBus(channel="test-port", can_filters=filters) as bus,
    ):
        assert bus._recv_internal(0) == (None, filtered)
    port.close.assert_called_once()


@pytest.mark.parametrize(
    "header,identifier,extended",
    [(b"\xc1", b"\x23\x01", False), (b"\xe1", b"\x23\x01\x00\x00", True)],
)
def test_complete_frame_still_decodes(header, identifier, extended):
    port = Mock()
    port.read.side_effect = [b"\xaa", header, identifier, b"x", b"\x55"]
    with (
        patch(
            "can.interfaces.seeedstudio.seeedstudio.serial.Serial", return_value=port
        ),
        SeeedBus(channel="test-port") as bus,
    ):
        message, filtered = bus._recv_internal(0)
    assert not filtered
    assert message.arbitration_id == 0x123
    assert message.is_extended_id == extended
    assert message.data == b"x"
    assert message.dlc == 1
