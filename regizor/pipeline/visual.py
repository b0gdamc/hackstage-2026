"""Metrici vizuale „clasice” (fără AI), calculate pe fiecare cadru al fiecărui clip.

- claritate: varianța laplacianului. Laplacianul scoate în evidență muchiile; o imagine clară are
  muchii puternice, deci varianță mare. Una mișcată sau nefocalizată are muchii moi, varianță mică.
- tremur: urmărim ~200 de puncte de la un cadru la altul (optical flow Lucas–Kanade) și luăm MEDIANA
  deplasării. Mediana ignoră ce se mișcă singur în cadru (artistul, ecranul LED, mâinile publicului) și
  prinde doar mișcarea camerei. Apoi scădem mișcarea lentă (o panoramare e ok) și rămâne tremurul.
  Dacă nu găsim destule puncte (imagine neagră sau complet neclară), considerăm cadrul instabil.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np
from scipy.ndimage import uniform_filter1d

ANALYSIS_WIDTH = 360  # destul pentru claritate, rapid de calculat


@dataclass
class ClipFrames:
    fps: float
    sharp: np.ndarray  # varianța laplacianului, pe cadru
    shake: np.ndarray  # deplasare în pixeli (la lățimea de analiză) față de cadrul anterior
    bright: np.ndarray  # luminozitate medie 0..255

    def at(self, t: float) -> int:
        return int(np.clip(round(t * self.fps), 0, len(self.sharp) - 1))


def analyze_clip(path: Path) -> ClipFrames:
    """Analiza e lentă pe clipuri lungi la 1080p, așa că rezultatul se salvează lângă clip (.frames.npz)
    și se refolosește cât timp fișierul video nu s-a schimbat."""
    path = Path(path)
    st = path.stat()
    cache = path.with_suffix(".frames.npz")
    key = np.array([st.st_size, int(st.st_mtime), ANALYSIS_WIDTH], dtype=np.int64)
    if cache.exists():
        z = np.load(cache)
        if np.array_equal(z["key"], key):
            return ClipFrames(float(z["fps"]), z["sharp"], z["shake"], z["bright"])
    cf = _analyze(path)
    np.savez(cache, key=key, fps=cf.fps, sharp=cf.sharp, shake=cf.shake, bright=cf.bright)
    return cf


def _analyze(path: Path) -> ClipFrames:
    cap = cv2.VideoCapture(str(path))
    fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
    sharp, bright, motion = [], [], []
    prev = None
    while True:
        ok, frame = cap.read()
        if not ok:
            break
        h, w = frame.shape[:2]
        small = cv2.resize(frame, (ANALYSIS_WIDTH, int(h * ANALYSIS_WIDTH / w)), interpolation=cv2.INTER_AREA)
        gray = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY)
        sharp.append(cv2.Laplacian(gray, cv2.CV_64F).var())
        bright.append(gray.mean())
        motion.append(camera_motion(prev, gray) if prev is not None else (0.0, 0.0))
        prev = gray
    cap.release()
    m = np.array(motion, dtype=float)  # (cadre, 2): dx, dy; NaN = necunoscut
    smooth = np.stack([uniform_filter1d(np.nan_to_num(m[:, k]), 9, mode="nearest") for k in range(2)], 1)
    shake = np.hypot(*(m - smooth).T)
    shake = np.where(np.isnan(shake), 30.0, shake)  # fără puncte urmăribile = tratăm ca foarte instabil
    return ClipFrames(fps, np.array(sharp), shake, np.array(bright))


def camera_motion(prev: np.ndarray, cur: np.ndarray) -> tuple[float, float]:
    pts = cv2.goodFeaturesToTrack(prev, maxCorners=200, qualityLevel=0.01, minDistance=8)
    if pts is None or len(pts) < 12:
        return (np.nan, np.nan)
    nxt, st, _ = cv2.calcOpticalFlowPyrLK(prev, cur, pts, None, winSize=(21, 21), maxLevel=3)
    good = st.ravel() == 1
    if good.sum() < 12:
        return (np.nan, np.nan)
    d = (nxt[good] - pts[good]).reshape(-1, 2)
    return float(np.median(d[:, 0])), float(np.median(d[:, 1]))


def grab_frame(path: Path, t: float, width: int = 270) -> np.ndarray | None:
    """Un cadru la momentul t (secunde, în timpul clipului), micșorat. Pentru AI și pentru pagina de rezultat."""
    cap = cv2.VideoCapture(str(path))
    cap.set(cv2.CAP_PROP_POS_MSEC, t * 1000)
    ok, frame = cap.read()
    cap.release()
    if not ok:
        return None
    h, w = frame.shape[:2]
    return cv2.resize(frame, (width, int(h * width / w)), interpolation=cv2.INTER_AREA)
