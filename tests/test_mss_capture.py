"""Exercise the MSS decoder with generated pixels and no desktop access."""

from contextlib import nullcontext
import sys
from types import SimpleNamespace

import mss
import pytest
from mss.screenshot import ScreenShot
from PIL import Image

from freefall.capture.backends import CaptureError, MSSBackend, SCKBackend, make_backend
from freefall.capture.gate import downscale
from freefall.types import DisplayGeometry


def test_sck_backend_falls_back_when_screenshot_manager_is_missing(monkeypatch):
    monkeypatch.setitem(sys.modules, "ScreenCaptureKit", SimpleNamespace())
    with pytest.raises(CaptureError, match="macOS 14 or later"):
        SCKBackend()
    assert isinstance(make_backend("auto"), MSSBackend)


@pytest.mark.parametrize("max_edge", [3, 2])
def test_mss_reads_raw_pixels_without_retaining_the_capture_buffer(monkeypatch, max_edge):
    class Shot(ScreenShot):
        @property
        def bgra(self):
            pytest.fail("bgra copies the entire screen buffer")

    # Two rows with distinct color channels and unused fourth bytes.
    raw = bytearray([1, 2, 3, 0, 4, 5, 6, 255, 7, 8, 9, 80, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 21])
    shot = Shot.from_size(raw, 3, 2)
    expected = downscale(Image.frombytes("RGB", shot.size, bytes(raw), "raw", "BGRX"), max_edge)
    monkeypatch.setattr(mss, "MSS", lambda: nullcontext(SimpleNamespace(grab=lambda region: shot)))

    image = MSSBackend().grab(DisplayGeometry(1, 0, 0, 3, 2, scale=1), max_edge)
    raw[:] = bytes(len(raw))  # A later grab can overwrite the buffer.
    assert image.mode == "RGB" and image.size == expected.size
    assert image.tobytes() == expected.tobytes()
