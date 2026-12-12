"""Sincronizarea clipurilor după sunet.

Ideea, pe pași:
1. Din sunetul fiecărui clip calculăm „anvelopa onseturilor”: un semnal care sare în sus la fiecare
   lovitură de tobă sau notă nouă. E mult mai robust decât sunetul brut, pentru că nu-l interesează
   cum a colorat microfonul telefonului sunetul, ci doar CÂND se întâmplă lucrurile.
2. Pentru fiecare pereche de clipuri facem corelație încrucișată (cu FFT, deci rapid): glisăm un semnal
   peste celălalt și căutăm decalajul la care se potrivesc cel mai bine. Nota potrivirii = încrederea.
3. Clipurile nu se suprapun neapărat toate cu toate (fanii pornesc camera la momente diferite), așa că
   facem un graf: noduri = clipuri, muchii = perechi bine potrivite. Luăm arborele de încredere maximă
   și așezăm fiecare clip pe o linie temporală comună, din aproape în aproape.
4. Clipurile care nu se leagă de nimeni cu încredere suficientă (altă piesă, doar zgomot) sunt respinse.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
from scipy.ndimage import uniform_filter1d
from scipy.signal import correlate, stft

from .media import load_audio

SR = 11025
HOP = 128  # ~11.6 ms pe cadru de anvelopă
MIN_OVERLAP_S = 3.0
MIN_CONFIDENCE = 0.15  # test: perechi adevărate >= 0.16, false <= 0.075; pe 42 de clipuri reale, false până la 0.13
TRI_MIN = 0.09  # perechile mai slabe de atât nu se pot confirma nici prin triunghi
TRI_TOL = 0.05  # s: cât de exact trebuie să se închidă triunghiul
VOTE_TOL = 0.15  # s: propunerile de poziție la mai puțin de atât una de alta se confirmă reciproc


@dataclass
class Placement:
    start: float  # secunde pe linia temporală comună
    duration: float
    confidence: float


@dataclass
class SyncResult:
    placed: dict[str, Placement] = field(default_factory=dict)
    rejected: dict[str, str] = field(default_factory=dict)  # clip -> motiv
    pairs: list[tuple[str, str, float, float]] = field(default_factory=list)  # (a, b, decalaj b față de a, încredere)
    peaks: dict[tuple[str, str], float] = field(default_factory=dict)  # (a, b) -> corelația la vârf

    @property
    def timeline_length(self) -> float:
        return max((p.start + p.duration for p in self.placed.values()), default=0.0)


N_BANDS = 16


def onset_envelope(y: np.ndarray) -> np.ndarray:
    """„Amprenta” sunetului în timp, pe 16 benzi de frecvență. Rezultat: matrice (benzi × cadre).

    Pașii și de ce:
    - Spectrogramă pe benzi logaritmice (100–5000 Hz, unde stă muzica; telefoanele taie oricum restul).
    - La fiecare cadru scădem media pe toate benzile: rămâne doar FORMA spectrului (ce note/acorduri sună),
      nu cât de tare e. Așa tobele, care lovesc toate benzile deodată, nu mai domină.
    - Pe fiecare bandă scădem media pe ~1 s: rămân doar schimbările, nu culoarea microfonului telefonului.

    De ce contează: tobele bat la fel la fiecare beat, deci o amprentă bazată doar pe ritm se potrivește
    aproape la fel de bine decalată cu un beat. Am măsurat pe clipurile de test: fără normalizarea pe
    cadru, perechile false ajungeau la fel de sus ca cele adevărate; cu ea se separă clar."""
    f, _, Z = stft(y, fs=SR, nperseg=1024, noverlap=1024 - HOP, boundary=None, padded=False)
    S = np.log1p(100 * np.abs(Z))  # compresie logaritmică, ca urechea
    edges = np.geomspace(100, 5000, N_BANDS + 1)
    B = np.stack([S[(f >= lo) & (f < hi)].mean(axis=0) for lo, hi in zip(edges[:-1], edges[1:])])
    B = B - B.mean(axis=0, keepdims=True)  # forma spectrului, nu volumul
    env = B - uniform_filter1d(B, 87, axis=1, mode="nearest")  # doar schimbările (~1 s fereastră)
    edge = int(0.25 * SR / HOP)
    env[:, :edge] = 0  # pornirea/oprirea înregistrării dau vârfuri false
    env[:, -edge:] = 0
    med = np.median(env, axis=1, keepdims=True)
    mad = np.median(np.abs(env - med), axis=1, keepdims=True) * 1.4826 + 1e-9
    return np.clip((env - med) / mad, -4, 6)  # un „pocnet” în microfon nu are voie să domine potrivirea


def best_lag(a: np.ndarray, b: np.ndarray) -> tuple[float, float, float]:
    """Decalajul lui b față de a (în cadre de anvelopă, cu precizie sub-cadru), încrederea (marja vârfului)
    și corelația la vârf (cu cât e mai mare, cu atât ambele microfoane sunt mai curate).
    a, b: matrici (benzi × cadre). Încrederea = corelația Pearson pe porțiunea comună, toate benzile la un loc
    (între -1 și 1), deci nu depinde de cât de lungă e suprapunerea."""
    K, la, lb = a.shape[0], a.shape[1], b.shape[1]
    c = sum(correlate(a[k], b[k], mode="full", method="fft") for k in range(K))
    lags = np.arange(-(lb - 1), la)
    a0, a1 = np.maximum(0, lags), np.minimum(la, lags + lb)  # porțiunea din a care se suprapune
    b0, b1 = a0 - lags, a1 - lags  # porțiunea corespunzătoare din b
    ca = np.concatenate([[0], np.cumsum(a.sum(0))])
    cb = np.concatenate([[0], np.cumsum(b.sum(0))])
    ca2 = np.concatenate([[0], np.cumsum((a * a).sum(0))])
    cb2 = np.concatenate([[0], np.cumsum((b * b).sum(0))])
    n = (a1 - a0) * K
    sa, sb = ca[a1] - ca[a0], cb[b1] - cb[b0]
    va = ca2[a1] - ca2[a0] - sa * sa / np.maximum(n, 1)
    vb = cb2[b1] - cb2[b0] - sb * sb / np.maximum(n, 1)
    cov = c - sa * sb / np.maximum(n, 1)
    # Porțiunile aproape liniștite (sunet tăiat, înlocuit sau „digital silence”) au varianță ~0 și ar da
    # corelații absurde (> 1). Varianța nu are voie să scadă sub 10% din cât ar avea clipul în mod normal.
    va = np.maximum(va, 0.1 * a.var() * n)
    vb = np.maximum(vb, 0.1 * b.var() * n)
    n = n // K
    min_ov = int(MIN_OVERLAP_S * SR / HOP)
    score = np.where(n >= min_ov, np.clip(cov / np.sqrt(np.maximum(va * vb, 1e-12)), -1, 1), -np.inf)
    k = int(np.argmax(score))
    peak = float(score[k])
    # interpolare parabolică în jurul vârfului, pentru precizie sub un cadru
    frac = 0.0
    if 0 < k < len(score) - 1 and np.isfinite(score[k - 1]) and np.isfinite(score[k + 1]):
        y0, y1, y2 = score[k - 1], score[k], score[k + 1]
        den = y0 - 2 * y1 + y2
        if den != 0:
            frac = 0.5 * (y0 - y2) / den
    # Încrederea = cât de clar iese vârful ales peste cel mai bun ALT decalaj (la peste 0,25 s distanță).
    # O potrivire reală are un vârf unic; una falsă are multe vârfuri aproape egale (fiecare beat).
    far = np.abs(lags - lags[k]) > 0.25 * SR / HOP
    second = float(score[far].max()) if far.any() and np.isfinite(score[far]).any() else 0.0
    return float(lags[k] + frac), peak - second, peak


def sync_clips(paths: dict[str, Path]) -> SyncResult:
    names = list(paths)
    envs = {n: onset_envelope(load_audio(p, SR)) for n, p in paths.items()}
    durs = {n: envs[n].shape[1] * HOP / SR for n in names}
    res = SyncResult()

    edges: dict[tuple[str, str], tuple[float, float]] = {}
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            lag, conf, peak = best_lag(envs[a], envs[b])
            res.peaks[(a, b)] = peak
            off = lag * HOP / SR  # b începe la (start a + off)
            edges[(a, b)] = (off, conf)
            res.pairs.append((a, b, round(off, 3), round(conf, 3)))

    # Confirmare prin triunghi: într-un stadion (ecou, microfoane saturate) și perechile adevărate pot avea
    # încredere mică. Dar dacă A→C + C→B dă exact A→B (sub TRI_TOL), trei măsurători independente spun
    # același lucru, ceea ce aproape nu se poate întâmpla din întâmplare. Perechea primește încrederea minimă.
    def off_ab(a: str, b: str) -> float:
        return edges[(a, b)][0] if (a, b) in edges else -edges[(b, a)][0]

    def conf_ab(a: str, b: str) -> float:
        return edges[(a, b)][1] if (a, b) in edges else edges[(b, a)][1]

    boosted = {}
    for (a, b), (off, c) in edges.items():
        if TRI_MIN <= c < MIN_CONFIDENCE:
            for m in names:
                if m in (a, b) or conf_ab(a, m) < TRI_MIN or conf_ab(m, b) < TRI_MIN:
                    continue
                if abs(off_ab(a, m) + off_ab(m, b) - off) < TRI_TOL:
                    boosted[(a, b)] = (off, MIN_CONFIDENCE)
                    break
    edges.update(boosted)

    # arbore de încredere maximă (Prim), pornind de la clipul cel mai bine legat de restul
    def conf(a: str, b: str) -> float:
        return edges[(a, b)][1] if (a, b) in edges else edges[(b, a)][1]

    def offset(a: str, b: str) -> float:  # start b - start a
        return edges[(a, b)][0] if (a, b) in edges else -edges[(b, a)][0]

    def vote(b: str, start: dict[str, float]) -> tuple[float, float, float] | None:
        """Unde ar trebui să înceapă b, după toate clipurile deja plasate: fiecare propune o poziție,
        cu greutatea egală cu încrederea perechii; câștigă grupul de propuneri care se confirmă reciproc
        (la ±VOTE_TOL). Contează la piese cu refren repetat, unde o singură pereche poate nimeri
        refrenul greșit (decalaj de zeci de secunde), dar majoritatea nu.
        Întoarce (poziție, susținere totală, cea mai bună încredere din grup)."""
        props = [(start[a] + offset(a, b), conf(a, b)) for a in start if a != b and conf(a, b) >= MIN_CONFIDENCE]
        if not props:
            return None
        best = None
        for p, _ in props:
            grp = [(q, c) for q, c in props if abs(q - p) <= VOTE_TOL]
            sup = sum(c for _, c in grp)
            if best is None or sup > best[1]:
                pos = sum(q * c for q, c in grp) / sup
                best = (pos, sup, max(c for _, c in grp))
        return best

    def grow(root: str) -> tuple[dict[str, float], dict[str, float]]:
        start = {root: 0.0}
        best_conf = {root: 1.0}
        while True:
            votes = [(v, b) for b in names if b not in start and (v := vote(b, start)) is not None]
            if not votes:
                break
            (pos, _, c), b = max(votes, key=lambda vb: vb[0][1])  # cel mai susținut clip intră primul
            start[b] = pos
            best_conf[b] = c
        # a doua trecere: fiecare clip e reverificat față de toți ceilalți (și cei plasați după el)
        for _ in range(2):
            for b in list(start):
                if b == root:
                    continue
                v = vote(b, {k: s for k, s in start.items() if k != b})
                if v is not None:
                    start[b], best_conf[b] = v[0], v[2]
        return start, best_conf

    # Clipurile se pot rupe în „insule” care se potrivesc între ele, dar nu și cu restul
    # (de ex. două grupuri care au filmat momente diferite). Păstrăm insula cea mai mare;
    # la egalitate, pe cea mai bine legată.
    def strength(n: str) -> float:
        return sum(max(conf(n, m), 0) for m in names if m != n)

    start, best_conf = max(
        (grow(r) for r in names),
        key=lambda sc: (len(sc[0]), sum(strength(n) for n in sc[0])),
    )

    # Clip ambiguu: o pereche mai sigură decât propria lui plasare îl pune în alt loc (ex. alt refren,
    # sau un clip montat din mai multe interpretări ale piesei). Îl scoatem, apoi reverificăm restul.
    ambiguous: dict[str, str] = {}
    while True:
        worst = None
        for b in start:
            for a in start:
                if a == b:
                    continue
                c = conf(a, b)
                err = abs((start[b] - start[a]) - offset(a, b))
                if c >= 0.3 and err > 1.0 and c > best_conf[b] and (worst is None or c - best_conf[b] > worst[0]):
                    worst = (c - best_conf[b], b, a, c, err)
        if worst is None:
            break
        _, b, a, c, err = worst
        ambiguous[b] = (f"poziție ambiguă: {a} ({c:.2f}) îl pune cu {err:.0f} s în altă parte decât restul "
                        f"clipurilor (refren repetat sau clip montat)")
        del start[b], best_conf[b]

    t0 = min(start.values())
    for n in names:
        if n in ambiguous:
            res.rejected[n] = ambiguous[n]
            continue
        if n in start:
            res.placed[n] = Placement(round(start[n] - t0, 3), round(durs[n], 3), round(best_conf[n], 3))
            continue
        top, mate = max(((conf(n, m), m) for m in names if m != n), default=(0.0, ""))
        if top >= MIN_CONFIDENCE:
            res.rejected[n] = (f"se potrivește cu {mate} ({top:.2f}), dar grupul lor nu se suprapune "
                               f"destul cu restul clipurilor")
        else:
            res.rejected[n] = f"nu se potrivește cu niciun alt clip (cea mai bună potrivire {top:.2f} < {MIN_CONFIDENCE})"
    return res
