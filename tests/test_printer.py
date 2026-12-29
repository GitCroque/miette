import pytest
from PIL import Image

from miette import printer

READY = (0x16, 0x12, 0x12, 0x12)  # relevé sur la TM-T88VI le 2026-09-26


def test_ready():
    state = printer.decode(*READY)
    assert state.ready and not state.paper_low


def test_paper_end():
    state = printer.decode(0x16, 0x12, 0x12, 0x12 | 0b01100000)
    assert not state.ready and state.message == "Plus de papier."


def test_paper_near_end_still_prints():
    state = printer.decode(0x16, 0x12, 0x12, 0x12 | 0b00001100)
    assert state.ready and state.paper_low


def test_cover_open():
    assert printer.decode(0x16, 0x12 | 0b100, 0x12, 0x12).message == "Le capot est ouvert."


def test_cutter_error():
    assert printer.decode(0x16, 0x12, 0x12 | 0b1000, 0x12).message == "Le massicot est bloqué."


def test_offline():
    assert not printer.decode(0x16 | 0b1000, 0x12, 0x12, 0x12).ready


def test_garbage_is_not_a_printer():
    assert not printer.decode(0xFF, 0x12, 0x12, 0x12).ready


def test_missing_host():
    assert "MIETTE_IMPRIMANTE" in printer.status("").message


class _Device:
    """Une imprimante qui lâche en plein ticket, ou pas."""

    def __init__(self, error=None):
        self.error, self.calls = error, []

    def image(self, *args, **kwargs):
        self.calls.append("image")
        if self.error:
            raise self.error

    def cut(self):
        self.calls.append("cut")

    def close(self):
        self.calls.append("close")


@pytest.mark.parametrize("error", [TimeoutError("bloquée"), OSError("coupée"), ValueError("bug")])
def test_a_failed_print_frees_the_printer(monkeypatch, error):
    # Elle ne sert qu'une connexion à la fois : laissée ouverte, elle bloque le ticket suivant.
    device = _Device(error)
    monkeypatch.setattr(printer, "connect", lambda host, port: device)
    expected = printer.PrinterError if isinstance(error, OSError) else ValueError
    with pytest.raises(expected):
        printer.print_image("imprimante.test", 9100, Image.new("1", (8, 8)))
    assert device.calls == ["image", "close"]


def test_a_ticket_is_cut_then_the_printer_freed(monkeypatch):
    device = _Device()
    monkeypatch.setattr(printer, "connect", lambda host, port: device)
    printer.print_image("imprimante.test", 9100, Image.new("1", (8, 8)))
    assert device.calls == ["image", "cut", "close"]
