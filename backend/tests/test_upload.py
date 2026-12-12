"""Upload endpoint tests. Run from backend/: python -m pytest tests/test_upload.py"""
import importlib

import pytest
from fastapi.testclient import TestClient

MP4_HEAD = b"\x00\x00\x00\x18ftypmp42" + b"\x00" * 100


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("CROWDCUT_UPLOAD_DIR", str(tmp_path))
    monkeypatch.setenv("CROWDCUT_MAX_MB", "1")
    import main
    importlib.reload(main)
    return TestClient(main.app), tmp_path


def test_page_served(client):
    c, _ = client
    r = c.get("/")
    assert r.status_code == 200 and "CrowdCut" in r.text


def test_upload_ok(client):
    c, d = client
    r = c.post("/upload", files={"file": ("concert clip!.mp4", MP4_HEAD, "video/mp4")})
    assert r.status_code == 201
    body = r.json()
    saved = d / body["file"]
    assert saved.read_bytes() == MP4_HEAD and body["bytes"] == len(MP4_HEAD)
    assert "/" not in body["file"] and "!" not in body["file"]
    assert not list(d.glob("*.part"))
    assert c.get("/uploads").json()["clips"][0]["file"] == body["file"]


def test_two_uploads_same_name_do_not_overwrite(client):
    c, d = client
    for _ in range(2):
        assert c.post("/upload", files={"file": ("a.mp4", MP4_HEAD, "video/mp4")}).status_code == 201
    assert len(list(d.glob("*.mp4"))) == 2


def test_path_traversal_name_stays_in_folder(client):
    c, d = client
    r = c.post("/upload", files={"file": ("../../evil.mp4", MP4_HEAD, "video/mp4")})
    assert r.status_code == 201
    assert (d / r.json()["file"]).exists()
    assert not (d.parent / "evil.mp4").exists()


@pytest.mark.parametrize("name,data,code", [
    ("notes.txt", b"hello", 415),              # wrong extension
    ("fake.mp4", b"not a video at all", 415),  # right extension, wrong content
    ("empty.mp4", b"", 400),
    ("big.mp4", MP4_HEAD + b"\x00" * (2 * 1024 * 1024), 413),
])
def test_rejects_bad_files(client, name, data, code):
    c, d = client
    r = c.post("/upload", files={"file": (name, data, "application/octet-stream")})
    assert r.status_code == code
    assert "detail" in r.json()
    assert not list(d.iterdir())  # nothing left behind, not even .part


def test_webm_accepted(client):
    c, _ = client
    r = c.post("/upload", files={"file": ("x.webm", b"\x1a\x45\xdf\xa3" + b"\x00" * 50, "video/webm")})
    assert r.status_code == 201


def test_qr_only_when_tunnel_url_known(client, tmp_path, monkeypatch):
    c, _ = client
    import main
    monkeypatch.setattr(main, "TUNNEL_URL_FILE", tmp_path / "none.txt")
    assert c.get("/public-url").json() == {"url": None}
    assert c.get("/qr.svg").status_code == 404
    f = tmp_path / "url.txt"
    f.write_text("https://abc-def.trycloudflare.com\n")
    monkeypatch.setattr(main, "TUNNEL_URL_FILE", f)
    assert c.get("/public-url").json() == {"url": "https://abc-def.trycloudflare.com"}
    r = c.get("/qr.svg")
    assert r.status_code == 200 and r.text.startswith("<svg") and "xmlns=" in r.text
    f.write_text("https://evil.example.com")          # only tunnel addresses are trusted from the file
    assert c.get("/public-url").json() == {"url": None}
