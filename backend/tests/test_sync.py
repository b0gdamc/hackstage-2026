"""Sync tests on synthetic clips with known truth (see tools/make_test_clips.py).

Placement must be within one video frame (33 ms) of the truth.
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
def scenario(tmp_path_factory):
    cache = {}

    def get(name):
        if name not in cache:
            out = tmp_path_factory.mktemp(name)
            truth = make_test_clips.main(str(out), name)
            cache[name] = (out, truth)
        return cache[name]

    return get


def run(out, truth, with_song):
    paths = [str(out / c["file"]) for c in truth["clips"]]
    song = str(out / truth["song"]) if with_song else None
    result = sync_clips(paths, song=song)
    return result, {os.path.basename(c.file): c for c in result.clips}


def song_clips(truth):
    return [c for c in truth["clips"] if c["kind"] == "song"]


def test_overlap_with_song_places_on_song_time(scenario):
    out, truth = scenario("overlap")
    result, by = run(out, truth, with_song=True)
    assert result.reference == "song"
    for c in song_clips(truth):
        assert by[c["file"]].status == "ok"
        assert abs(by[c["file"]].start_s - c["start_s"]) < FRAME_S


def test_overlap_without_song_chains_clips(scenario):
    out, truth = scenario("overlap")
    result, by = run(out, truth, with_song=False)
    base = min(c["start_s"] for c in truth["clips"])
    for c in truth["clips"]:
        assert by[c["file"]].status == "ok"
        assert abs(by[c["file"]].start_s - (c["start_s"] - base)) < FRAME_S
    assert not result.warnings


def test_spread_clips_from_different_moments_with_song(scenario):
    out, truth = scenario("spread")
    _, by = run(out, truth, with_song=True)
    for c in truth["clips"]:
        assert by[c["file"]].status == "ok"
        assert abs(by[c["file"]].start_s - c["start_s"]) < FRAME_S


def test_spread_without_song_flags_unplaceable(scenario):
    out, truth = scenario("spread")
    result, by = run(out, truth, with_song=False)
    statuses = sorted(c.status for c in by.values())
    assert statuses == ["ok", "unmatched", "unmatched", "unmatched"]
    assert result.warnings  # tells the user to add the song


@pytest.mark.parametrize("with_song", [True, False])
def test_edge_cases_get_a_status_not_a_crash(scenario, with_song):
    out, truth = scenario("edge")
    _, by = run(out, truth, with_song=with_song)
    assert by["cam5.mp4"].status == "unmatched"   # another song
    assert by["cam6.mp4"].status == "silent"
    assert by["cam7.mp4"].status == "no_audio"
    good = song_clips(truth)
    if not with_song:  # the 2 s clip is too short to chain safely: flagged, not misplaced
        assert by["cam8.mp4"].status == "unmatched"
        good = [c for c in good if c["file"] != "cam8.mp4"]
    base = 0.0 if with_song else min(c["start_s"] for c in good)
    for c in good:  # with the song this includes the 2 s clip
        assert by[c["file"]].status == "ok", c["file"]
        assert abs(by[c["file"]].start_s - (c["start_s"] - base)) < FRAME_S, c["file"]


def test_unreadable_and_missing_files(scenario, tmp_path):
    out, truth = scenario("overlap")
    bad = tmp_path / "broken.mp4"
    bad.write_bytes(b"not a video")
    paths = [str(out / "cam1.mp4"), str(out / "cam2.mp4"), str(bad), str(tmp_path / "missing.mp4")]
    result = sync_clips(paths, song=str(out / truth["song"]))
    by = {os.path.basename(c.file): c for c in result.clips}
    assert by["broken.mp4"].status == "error"
    assert by["missing.mp4"].status == "error"
    assert by["cam1.mp4"].status == by["cam2.mp4"].status == "ok"


def test_no_clips():
    result = sync_clips([])
    assert result.clips == [] and result.warnings


def test_result_is_json_serializable(scenario):
    out, truth = scenario("edge")
    result, _ = run(out, truth, with_song=True)
    json.dumps(result.to_dict())
