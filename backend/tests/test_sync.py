"""Sync must recover the known offsets of the synthetic clips within 1 video frame.

Run from backend/:  python -m pytest tests -q
"""
import json
import os
import sys

import pytest

BACKEND = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BACKEND)

from pipeline.sync import sync_clips  # noqa: E402
from tools import make_test_clips  # noqa: E402

FRAME_S = 1 / 30


@pytest.fixture(scope="session")
def synth_dir(tmp_path_factory):
    out = tmp_path_factory.mktemp("synth")
    make_test_clips.main(str(out))
    return out


def test_sync_recovers_offsets(synth_dir):
    truth = json.loads((synth_dir / "truth.json").read_text())["clips"]
    paths = [str(synth_dir / c["file"]) for c in truth]
    result = {os.path.basename(c.file): c.start_s for c in sync_clips(paths)}

    base = min(c["start_s"] for c in truth)
    for c in truth:
        expected = c["start_s"] - base
        assert abs(result[c["file"]] - expected) < FRAME_S, (c["file"], result[c["file"]], expected)
