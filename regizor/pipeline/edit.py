"""Montajul: împărțim linia temporală în ferestre pe beat, notăm fiecare clip în fiecare fereastră
și alegem secvența de unghiuri ca un regizor.

Alegerea nu e „cel mai bun clip în fiecare fereastră”, pentru că asta ar tăia nervos la fiecare 2 s.
Folosim programare dinamică (algoritmul Viterbi): căutăm secvența cu nota totală cea mai mare, unde
fiecare tăietură costă puțin, iar a sta prea mult pe același unghi costă și el. Rezultatul: tăieturi
doar când un alt unghi e clar mai bun, și pe beat.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
from scipy.ndimage import uniform_filter1d
from scipy.signal import stft

from .sync import SyncResult
from .visual import ClipFrames

# ponderi pentru nota totală (0–10)
W_SHARP, W_STAB, W_ARTIST, W_CROWD, W_LOOK = 0.15, 0.20, 0.30, 0.20, 0.15
CUT_COST = 1.2  # cât „costă” o tăietură, în puncte de notă
STALE_AFTER = 3  # după atâtea ferestre pe același unghi, începe să coste să rămâi
STALE_COST = 0.6
HOLD_S = 6.0  # s: după atât pe același unghi, rămânerea costă din ce în ce mai mult
HOLD_COST = 1.0
REUSE_COST = 1.5  # penalizare pentru un telefon folosit peste partea lui din montaj
# Pe drop (energie mare) un editor taie mai des: tăietura e mai ieftină și unghiul „se învechește” mai repede.
CUT_COST_PEAK = 0.4
STALE_AFTER_PEAK = 1
WIN_MAX_S = 3.2  # fereastra are 4 beat-uri dacă încap în atât, altfel 2

# Ritmul montajului depinde de artist (research-ul de meserie: 1–2 beat-uri pe cadru în secțiunile intense,
# 2–4 la momentele emoționale; un artist minimalist ține cadrele lungi).
PACES = {
    "lent": dict(WIN_MAX_S=3.2, CUT_COST=1.2, CUT_COST_PEAK=0.6, HOLD_S=6.0, STALE_AFTER=3, STALE_AFTER_PEAK=2),
    "mediu": dict(WIN_MAX_S=3.2, CUT_COST=1.2, CUT_COST_PEAK=0.4, HOLD_S=6.0, STALE_AFTER=3, STALE_AFTER_PEAK=1),
    "rapid": dict(WIN_MAX_S=1.0, CUT_COST=0.5, CUT_COST_PEAK=0.2, HOLD_S=2.4, STALE_AFTER=2, STALE_AFTER_PEAK=1),
}


def set_pace(name: str) -> None:
    globals().update(PACES[name])


@dataclass
class Window:
    i: int
    t0: float
    t1: float
    peak: bool  # moment de vârf al piesei (energie mare): publicul contează mai mult
    scores: dict[str, dict] = field(default_factory=dict)  # clip -> note
    chosen: str | None = None


def estimate_beat(y: np.ndarray, sr: int) -> tuple[float, float]:
    """Tempo și fază, din autocorelația fluxului spectral. Întoarce (durata unui beat în s, primul beat în s)."""
    hop = 256
    _, _, Z = stft(y, fs=sr, nperseg=1024, noverlap=1024 - hop, boundary=None, padded=False)
    flux = np.maximum(0, np.diff(np.log1p(100 * np.abs(Z)), axis=1)).mean(0)
    flux -= uniform_filter1d(flux, 43, mode="nearest")
    fr = sr / hop
    ac = np.correlate(flux, flux, "full")[len(flux) - 1:]
    lo, hi = int(fr * 60 / 170), int(fr * 60 / 75)  # 75–170 BPM
    lag = lo + int(np.argmax(ac[lo:hi]))
    beat = lag / fr
    phases = [flux[p::lag].sum() for p in range(lag)]
    return beat, int(np.argmax(phases)) / fr


def make_windows(t_lo: float, t_hi: float, beat: float, phase: float, energy) -> list[Window]:
    """Ferestre de câte 4 beat-uri (sau 2, dacă tempo-ul e lent), cu marginile pe beat."""
    span = 4 * beat if 4 * beat <= WIN_MAX_S else 2 * beat
    start = t_lo + ((phase - t_lo) % beat)
    edges = [t_lo] + list(np.arange(start + span, t_hi - 0.5 * span, span)) + [t_hi]
    wins = [Window(i, a, b, False) for i, (a, b) in enumerate(zip(edges[:-1], edges[1:]))]
    e = np.array([energy(w.t0, w.t1) for w in wins])
    if len(e) > 2:
        thr = np.percentile(e, 65)
        for w, v in zip(wins, e):
            w.peak = bool(v >= thr)
    return wins


def covered_span(sync: SyncResult) -> tuple[float, float]:
    """Cea mai lungă porțiune continuă acoperită de cel puțin un clip."""
    iv = sorted((p.start, p.start + p.duration) for p in sync.placed.values())
    best, cur = (0.0, 0.0), list(iv[0])
    for a, b in iv[1:]:
        if a <= cur[1]:
            cur[1] = max(cur[1], b)
        else:
            best = max(best, tuple(cur), key=lambda x: x[1] - x[0])
            cur = [a, b]
    best = max(best, tuple(cur), key=lambda x: x[1] - x[0])
    return best


def visual_scores(win: Window, name: str, start: float, fr: ClipFrames) -> dict | None:
    """Note OpenCV pentru clip în fereastră; None dacă clipul nu acoperă fereastra (cu 0,1 s toleranță)."""
    a, b = win.t0 - start, win.t1 - start
    if a < -0.1 or b > len(fr.sharp) / fr.fps + 0.1:
        return None
    i0, i1 = fr.at(max(a, 0)), fr.at(b)
    sl = slice(i0, max(i1, i0 + 1))
    return {
        "sharp_raw": float(np.median(fr.sharp[sl])),
        "shake_px": float(np.mean(fr.shake[sl][1:] if i1 - i0 > 1 else fr.shake[sl])),
        "dark": bool(np.mean(fr.bright[sl]) < 25),
    }


def finalize_scores(wins: list[Window]) -> None:
    """Transformă metricile brute în note 0–10 și calculează nota totală."""
    raw = [s["sharp_raw"] for w in wins for s in w.scores.values()]
    lo, hi = np.percentile(np.log1p(raw), [10, 90]) if raw else (0, 1)
    med = float(np.median(raw)) if raw else 1.0
    for w in wins:
        for s in w.scores.values():
            s["claritate"] = round(float(np.clip(10 * (np.log1p(s["sharp_raw"]) - lo) / max(hi - lo, 1e-6), 0, 10)), 1)
            s["stabilitate"] = round(float(10 * np.exp(-s["shake_px"] / 6)), 1)
            wa, wc = (W_ARTIST - 0.05, W_CROWD + 0.05) if w.peak else (W_ARTIST, W_CROWD)
            total = (W_SHARP * s["claritate"] + W_STAB * s["stabilitate"] + wa * s["artist"]
                     + wc * s["public"] + W_LOOK * s["cadru"])
            # „inutilizabil” se judecă față de mediana setului, nu după nota relativă: într-un set mic,
            # cel mai moale clip ar lua automat claritate 0, chiar dacă arată bine
            if s.get("cadru", 5) <= 3:
                total -= 3  # text/sticker/benzi peste imagine: nu intră în montajul oficial decât dacă n-ai altceva
            if s["stabilitate"] < 2 or s["sharp_raw"] < 0.3 * med or s["dark"]:
                total -= 4  # inutilizabil: zgâlțâit, neclar sau negru
            s["total"] = round(float(total), 2)


def choose_angles(wins: list[Window]) -> None:
    """Alege unghiurile, apoi le reechilibrează: un telefon care ia mai mult decât partea lui din montaj
    primește o penalizare și se reface alegerea. Așa montajul trece prin mai multe telefoane din public,
    nu stă pe cele două cele mai clare."""
    base = {(i, c): s["total"] for i, w in enumerate(wins) for c, s in w.scores.items()}
    avail = np.mean([len(w.scores) for w in wins]) if wins else 1
    fair = max(2.0, len(wins) / min(avail, 6))  # câte ferestre „merită” un telefon
    for _ in range(4):
        _viterbi(wins)
        used: dict[str, int] = {}
        for w in wins:
            used[w.chosen] = used.get(w.chosen, 0) + 1
        for (i, c), t in base.items():
            over = max(0.0, used.get(c, 0) - fair)
            wins[i].scores[c]["total"] = round(t - REUSE_COST * over / max(used.get(c, 1), 1) * 2, 2)
    for (i, c), t in base.items():
        wins[i].scores[c]["total"] = t


def _viterbi(wins: list[Window]) -> None:
    """Viterbi pe stări (clip, câte ferestre la rând pe el)."""
    INF = -1e9
    n = len(wins)
    best: list[dict] = [{} for _ in range(n)]  # (clip, run) -> (scor, stare anterioară)
    for c, s in wins[0].scores.items():
        best[0][(c, 1)] = (s["total"], None)
    for i in range(1, n):
        for c, s in wins[i].scores.items():
            for (pc, run), (val, _) in best[i - 1].items():
                peak = wins[i].peak
                if pc == c:
                    nr = min(run + 1, 12)
                    stale = run >= (STALE_AFTER_PEAK if peak else STALE_AFTER)
                    # cu cât stai mai mult pe același unghi, cu atât costă mai mult (crește cu timpul, nu cu
                    # numărul de ferestre: pe o piesă lentă ferestrele sunt lungi)
                    held = run * (wins[i].t1 - wins[i].t0)
                    hold = HOLD_S / 2 if peak else HOLD_S
                    v = val + s["total"] - (STALE_COST if stale else 0) - (HOLD_COST * held / hold if held >= hold else 0)
                else:
                    nr = 1
                    v = val + s["total"] - (CUT_COST_PEAK if peak else CUT_COST)
                if v > best[i].get((c, nr), (INF, None))[0]:
                    best[i][(c, nr)] = (v, (pc, run))
        if not best[i]:  # nicio acoperire (n-ar trebui să se întâmple în porțiunea acoperită)
            best[i] = {k: (v, k) for k, (v, _) in best[i - 1].items()}
    state = max(best[-1], key=lambda k: best[-1][k][0])
    for i in range(n - 1, -1, -1):
        wins[i].chosen = state[0]
        state = best[i][state][1]


def shots(wins: list[Window]) -> list[dict]:
    out: list[dict] = []
    for w in wins:
        if out and out[-1]["clip"] == w.chosen:
            out[-1]["t1"] = w.t1
            out[-1]["windows"].append(w.i)
        else:
            out.append({"clip": w.chosen, "t0": w.t0, "t1": w.t1, "windows": [w.i]})
    for sh in out:
        ws = [wins[i].scores[sh["clip"]] for i in sh["windows"]]
        best_w = max(ws, key=lambda s: s["total"])
        sh["de_ce"] = why(best_w, [wins[i] for i in sh["windows"]], sh["clip"])
    return out


def why(s: dict, ws: list[Window], clip: str) -> str:
    parts = []
    if s.get("ai"):
        parts.append(s["motiv"])
    others = [o for w in ws for k, o in w.scores.items() if k != clip]
    if others:
        margin = s["total"] - max(o["total"] for o in others)
        if margin > 0:
            parts.append(f"cu {margin:.1f} puncte peste următorul unghi")
    if any(w.peak for w in ws) and s["public"] >= 7:
        parts.append("moment de vârf, publicul în cadru")
    return "; ".join(parts) or "cel mai bun unghi disponibil"
