"""POST /process + job status + video, on synthetic clips. Run from backend/: python -m pytest tests -q"""
import importlib
import os
import sys
import time

import pytest
from fastapi.testclient import TestClient

BACKEND = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BACKEND)
from tools import make_test_clips  # noqa: E402


@pytest.fixture(scope="module")
def app_env(tmp_path_factory):
    root = tmp_path_factory.mktemp("srv")
    mp = pytest.MonkeyPatch()
    for k in ("UPLOAD", "SONG", "RENDER"):
        mp.setenv(f"CROWDCUT_{k}_DIR", str(root / k.lower()))
    import main
    importlib.reload(main)
    src = tmp_path_factory.mktemp("clips")
    truth = make_test_clips.main(str(src), "quality")
    yield TestClient(main.app), src, truth
    mp.undo()


def wait(c, job_id, timeout=120):
    t = time.time()
    while time.time() - t < timeout:
        j = c.get(f"/jobs/{job_id}").json()
        if j["status"] in ("done", "error"):
            return j
        time.sleep(0.3)
    raise AssertionError("job did not finish")


def test_full_flow_upload_process_video(app_env):
    c, src, truth = app_env
    names = []
    for clip in truth["clips"]:
        with open(src / clip["file"], "rb") as f:
            r = c.post("/upload", files={"file": (clip["file"], f, "video/mp4")})
        assert r.status_code == 201
        names.append(r.json()["file"])
    with open(src / truth["song"], "rb") as f:
        r = c.post("/songs", files={"file": ("song.wav", f, "audio/wav")})
    assert r.status_code == 201
    song = r.json()["file"]

    r = c.post("/process", json={"clips": names, "song": song})
    assert r.status_code == 202
    job = wait(c, r.json()["job_id"])
    assert job["status"] == "done", job
    res = job["result"]
    # server paths never leak; clip ids are the upload names
    text = str(res)
    assert ":\\" not in text and "/tmp" not in text
    assert {s["file"] for s in res["segments"]} <= set(names)
    assert all(set(w["scores"]) <= set(names) for w in res["windows"])
    used = {c_["file"]: c_["used_s"] for c_ in res["clips"]}
    blurred = next(n for n in names if "cam2" in n)
    assert used[blurred] == 0
    v = c.get(job["video_url"])
    assert v.status_code == 200 and v.headers["content-type"] == "video/mp4" and len(v.content) > 10000


@pytest.mark.parametrize("body,code", [
    ({"clips": []}, 400),
    ({"clips": ["../main.py"]}, 400),
    ({"clips": ["..\\\\main.py"]}, 400),
    ({"clips": ["nope.mp4"]}, 404),
    ({"clips": ["x.mp4"], "song": "../../etc/passwd"}, (400, 404)),
    ({"clips": "notalist"}, 422),
])
def test_process_rejects_bad_requests(app_env, body, code):
    c, _, _ = app_env
    got = c.post("/process", json=body).status_code
    assert got in (code if isinstance(code, tuple) else (code,))


def test_unknown_or_bad_job_ids(app_env):
    c, _, _ = app_env
    assert c.get("/jobs/000000000000").status_code == 404
    assert c.get("/jobs/..%2F..%2Fmain").status_code == 404
    assert c.get("/jobs/000000000000/video").status_code == 404


def test_job_error_is_reported(app_env):
    c, _, _ = app_env
    junk = b"\x00\x00\x00\x18ftypmp42" + b"\x00" * 200   # passes the upload sniff, not decodable
    name = c.post("/upload", files={"file": ("junk.mp4", junk, "video/mp4")}).json()["file"]
    job = wait(c, c.post("/process", json={"clips": [name]}).json()["job_id"])
    assert job["status"] == "error" and job["error"]
    assert c.get(f"/jobs/{job['job_id']}/video").status_code == 404


def test_song_upload_rejects_non_audio(app_env):
    c, _, _ = app_env
    assert c.post("/songs", files={"file": ("x.mp3", b"hello world, not audio", "audio/mpeg")}).status_code == 415


def test_latest_job_is_the_newest(app_env):
    c, _, _ = app_env
    junk = b"\x00\x00\x00\x18ftypmp42" + b"\x00" * 200
    name = c.post("/upload", files={"file": ("junk2.mp4", junk, "video/mp4")}).json()["file"]
    jid = c.post("/process", json={"clips": [name]}).json()["job_id"]
    wait(c, jid)
    latest = c.get("/jobs/latest").json()
    assert latest["job_id"] == jid and name in latest["clips"]
