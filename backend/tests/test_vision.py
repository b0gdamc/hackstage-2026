"""AI vision blending: a fake client stands in for Claude, so no network or key is needed."""
import json
from types import SimpleNamespace

import pytest

from pipeline import edit, vision


class FakeClient:
    def __init__(self, notes_by_label, fail=False):
        self.notes, self.fail, self.calls = notes_by_label, fail, 0
        self.beta = SimpleNamespace(messages=SimpleNamespace(create=self.create))

    def create(self, **kw):
        self.calls += 1
        if self.fail:
            raise ConnectionError("offline")
        labels = [b["text"].split()[1].rstrip(":") for b in kw["messages"][0]["content"]
                  if b["type"] == "text" and b["text"].startswith("Cadrul ")]
        clips = [{"label": l, **self.notes[l]} for l in labels]
        return SimpleNamespace(stop_reason="end_turn",
                               content=[SimpleNamespace(type="text", text=json.dumps({"clips": clips}))])


@pytest.fixture
def setup(tmp_path, monkeypatch):
    monkeypatch.setenv("CROWDCUT_VISION", "on")
    monkeypatch.setattr(vision, "CACHE_DIR", tmp_path / "cache")
    monkeypatch.setattr(vision, "grab_frame", lambda path, t: b"\xff\xd8fake")
    paths = {}
    for name in ("a.mp4", "b.mp4"):
        p = tmp_path / name
        p.write_bytes(b"x")
        paths[name] = str(p)
    # OpenCV prefers a.mp4 slightly; the AI strongly prefers b.mp4
    w = edit.Window(0.0, 2.0, {paths["a.mp4"]: {"score": 0.6}, paths["b.mp4"]: {"score": 0.5}})
    notes = {"A": {"artist": 1, "public": 2, "cadru": 2, "motiv": "doar lumini"},
             "B": {"artist": 9, "public": 8, "cadru": 9, "motiv": "artist centrat, public sus"}}
    return w, {p: p for p in paths.values()}, {p: 0.0 for p in paths.values()}, notes


def test_ai_notes_change_the_pick(setup):
    w, paths, starts, notes = setup
    client, warnings = FakeClient(notes), []
    stats = vision.score_windows([w], paths, starts, warnings, client=client)
    edit.choose_angles([w])
    assert stats["used"] and client.calls == 1 and not warnings
    assert w.chosen.endswith("b.mp4")
    b = w.candidates[w.chosen]
    assert b["artist"] == 9 and b["motiv"].startswith("artist") and b["score_cv"] == 0.5


def test_answers_are_cached(setup):
    w, paths, starts, notes = setup
    vision.score_windows([w], paths, starts, [], client=FakeClient(notes))
    w2 = edit.Window(0.0, 2.0, {p: {"score": 0.5} for p in paths})
    again = FakeClient(notes)
    stats = vision.score_windows([w2], paths, starts, [], client=again)
    assert again.calls == 0 and stats["cached"] == 1 and w2.candidates[next(iter(paths))]["artist"] in (1, 9)


def test_failure_keeps_opencv_scores(setup):
    w, paths, starts, notes = setup
    warnings = []
    stats = vision.score_windows([w], paths, starts, warnings, client=FakeClient(notes, fail=True))
    assert not stats["used"] and warnings and "artist" not in w.candidates[next(iter(paths))]


def test_off_by_default_without_key(setup, monkeypatch):
    w, paths, starts, notes = setup
    monkeypatch.setenv("CROWDCUT_VISION", "off")
    client = FakeClient(notes)
    assert not vision.score_windows([w], paths, starts, [], client=client)["used"] and client.calls == 0
