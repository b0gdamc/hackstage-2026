"""Regizorul AI: transformă montajul brut într-un edit în esteticul artistului.

Pașii, toți cu Claude:
  0. meserie – (o singură dată) research pe web: cum lucrează editorii profesioniști la recap-uri de concert
               (ierarhia textului, zone sigure, tracking, animație, tranziții). Se salvează în data/styles/_meserie.json
               și devine „manualul” regizorului.
  1. research – caută pe web esteticul actual al artistului (album, turneu, scenă, coperți, videoclipuri);
  2. stil     – din research + cadrele noastre face un profil de stil (grade, culori, fonturi, tranziții permise);
  3. plan     – pe montajul nostru alege tranziția și efectul la fiecare tăietură și blocurile de text.
Regulile de meserie care se pot verifica (câte flash-uri, unde stă textul, când intră pe beat) sunt impuse și în
cod, nu doar cerute în prompt. Din același plan randăm două variante:
  - artist.mp4  : curat, fără text, doar esteticul (pentru „Trimite artistului”);
  - postare.mp4 : cu titlu, metadate, credite pentru fani și end card (pentru „Postează pe …”).

Rulare:
  .venv/Scripts/python -m pipeline.director data/events/apt --artist "Bruno Mars" --song "APT." \
      --context "..." [--handle @beachplease] [--restyle]
"""

from __future__ import annotations

import argparse
import base64
import json
import math
import re
import subprocess
import sys
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

from pipeline.vision import MODEL  # încarcă și cheia din .env

STYLES = Path("data/styles")
FONT_DIR = Path("C:/Windows/Fonts")
FONTS = {  # numele pe care le vede AI-ul -> (fișier, instanța fontului variabil)
    "Bahnschrift Light": ("bahnschrift.ttf", "Light"), "Bahnschrift": ("bahnschrift.ttf", "Regular"),
    "Bahnschrift SemiBold": ("bahnschrift.ttf", "SemiBold"), "Bahnschrift Bold": ("bahnschrift.ttf", "Bold"),
    "Bahnschrift Condensed": ("bahnschrift.ttf", "Condensed"),
    "Bahnschrift Bold Condensed": ("bahnschrift.ttf", "Bold Condensed"),
    "Segoe UI Light": ("segoeuil.ttf", None), "Segoe UI Semilight": ("segoeuisl.ttf", None),
    "Segoe UI Semibold": ("seguisb.ttf", None), "Segoe UI Black": ("seguibl.ttf", None),
    "Franklin Gothic Demi": ("framd.ttf", None), "Franklin Gothic Demi Cond": ("FRAMDCN.TTF", None),
    "Gill Sans Ultra Bold Condensed": ("GILLUBCD.TTF", None), "Gill Sans": ("GIL_____.TTF", None),
    "Bodoni": ("BOD_R.TTF", None), "Bodoni Bold": ("BOD_B.TTF", None), "Bodoni Italic": ("BOD_I.TTF", None),
    "Palatino": ("pala.ttf", None), "Palatino Italic": ("palai.ttf", None), "Georgia Italic": ("georgiai.ttf", None),
    "Impact": ("impact.ttf", None), "Arial Black": ("ariblk.ttf", None), "Consolas": ("consola.ttf", None),
}
FONTS = {k: v for k, v in FONTS.items() if (FONT_DIR / v[0]).exists()}
TRANSITIONS = ["taietura", "flash", "fade_negru", "zoom_punch", "whip", "glitch"]
EFFECTS = ["nimic", "push_lent", "punch_in", "puls_pe_beat", "tremur", "rgb_split"]
TEXT_ANIM = ["mask_reveal", "fade_blur", "tracking_in", "cut_pe_beat"]
ANCHORS = ["stanga_jos", "stanga_sus", "centru"]

# Regulile de meserie din research (data/styles/_meserie.json), pe 1080×1920
SAFE_X0, SAFE_X1, SAFE_Y0, SAFE_Y1 = 100, 900, 280, 1300   # dreapta și jos sunt acoperite de interfața aplicației
SIZES = {"kicker": 36, "titlu": 150, "meta": 40, "credit": 30, "end_titlu": 120}
TRACK_EM = {"kicker": 0.2, "titlu": -0.01, "meta": 0.08, "credit": 0.12}
IN_S, OUT_S, STAGGER_S = 0.45, 0.2, 0.08
MAX_FLASH, MAX_BIG = 3, 2   # flash-uri / whip+zoom+glitch pe clip; restul tăieturilor sunt seci


# ---------------------------------------------------------------- Claude

def _client():
    import anthropic

    return anthropic.Anthropic()


def _img_block(jpg: bytes) -> dict:
    return {"type": "image", "source": {"type": "base64", "media_type": "image/jpeg",
                                        "data": base64.standard_b64encode(jpg).decode()}}


def _json_call(system: str, content: list, schema: dict, max_tokens: int = 10000) -> dict:
    r = _client().messages.create(
        model=MODEL, max_tokens=max_tokens, system=system,
        thinking={"type": "adaptive"},
        output_config={"effort": "medium", "format": {"type": "json_schema", "schema": schema}},
        messages=[{"role": "user", "content": content}],
    )
    if r.stop_reason == "refusal":
        raise RuntimeError("AI-ul a refuzat cererea")
    return json.loads(next(b.text for b in r.content if b.type == "text"))


def web_research(prompt: str, max_tokens: int = 14000) -> dict:
    """Claude cu căutare web. Întoarce {notes, sources}."""
    client = _client()
    msgs = [{"role": "user", "content": prompt}]
    # căutările făcute din cod (dynamic filtering) consumă și ele din limită, deci limita e generoasă
    tools = [{"type": "web_search_20260209", "name": "web_search", "max_uses": 15}]
    r = None
    for _ in range(4):
        r = client.messages.create(model=MODEL, max_tokens=max_tokens, tools=tools, messages=msgs,
                                   thinking={"type": "adaptive"}, output_config={"effort": "medium"})
        if r.stop_reason != "pause_turn":
            break
        msgs.append({"role": "assistant", "content": r.content})
    notes = "\n".join(b.text for b in r.content if b.type == "text").strip()
    sources = []
    for b in r.content:
        if b.type == "web_search_tool_result" and isinstance(getattr(b, "content", None), list):
            for it in b.content:
                url = getattr(it, "url", None)
                if url and url not in [s["url"] for s in sources]:
                    sources.append({"url": url, "title": getattr(it, "title", "")})
    return {"notes": notes, "sources": sources}


def research_artist(artist: str, song: str, context: str) -> dict:
    return web_research(
        f"Fac un montaj vertical (TikTok/Reels) din filmările fanilor la {artist} – „{song}” ({context}). "
        "Vreau ca editul să arate ca și cum l-ar fi făcut echipa artistului, nu un fan. Caută pe web și descrie "
        "concret esteticul ACTUAL al artistului în era asta: coperta și identitatea vizuală a albumului/proiectului "
        "curent, designul scenei, culorile și grade-ul din videoclipurile oficiale recente, TIPOGRAFIA din promo-uri "
        "și de pe conturile oficiale (familie de font: serif/sans/condensat/script, majuscule sau nu, cât text, cum e "
        "așezat), ritmul de montaj, ce evită. Dă detalii vizuale verificabile (culori, texturi, fonturi, mișcări de "
        "cameră), nu adjective generale. Marchează ce e confirmat din surse și ce e deducție. Răspunde în română, ca "
        "note scurte.")


def craft_notes() -> str:
    p = STYLES / "_meserie.json"
    return json.loads(p.read_text(encoding="utf-8"))["notes"] if p.exists() else ""


STYLE_SCHEMA = {
    "type": "object", "additionalProperties": False,
    "required": ["estetic", "cuvinte_cheie", "paleta", "grade", "tipografie", "tranzitii", "efecte",
                 "benzi_cinema", "ritm", "de_ce"],
    "properties": {
        "estetic": {"type": "string"},
        "cuvinte_cheie": {"type": "array", "items": {"type": "string"}},
        "paleta": {"type": "array", "items": {"type": "string"}},
        "grade": {"type": "object", "additionalProperties": False,
                  "required": ["contrast", "saturatie", "gamma", "temperatura", "nuanta_umbre", "nuanta_lumini",
                               "intensitate_nuante", "negru_ridicat", "grain", "vigneta"],
                  "properties": {
                      "contrast": {"type": "number"}, "saturatie": {"type": "number"}, "gamma": {"type": "number"},
                      "temperatura": {"type": "number"}, "nuanta_umbre": {"type": "string"},
                      "nuanta_lumini": {"type": "string"}, "intensitate_nuante": {"type": "number"},
                      "negru_ridicat": {"type": "number"}, "grain": {"type": "number"}, "vigneta": {"type": "number"}}},
        "tipografie": {"type": "object", "additionalProperties": False,
                       "required": ["font_titlu", "font_text", "culoare", "accent", "majuscule_titlu", "majuscule_text"],
                       "properties": {
                           "font_titlu": {"type": "string", "enum": list(FONTS)},
                           "font_text": {"type": "string", "enum": list(FONTS)},
                           "culoare": {"type": "string"}, "accent": {"type": "string"},
                           "majuscule_titlu": {"type": "boolean"}, "majuscule_text": {"type": "boolean"}}},
        "tranzitii": {"type": "array", "items": {"type": "string", "enum": TRANSITIONS}},
        "efecte": {"type": "array", "items": {"type": "string", "enum": EFFECTS}},
        "benzi_cinema": {"type": "boolean"},
        "ritm": {"type": "string"},
        "de_ce": {"type": "string"},
    },
}

STYLE_SYSTEM = (
    "Ești colorist și designer de titluri senior. Transformi un research despre esteticul unui artist într-un profil "
    "de stil pe care un program îl aplică automat pe filmări de telefon din public, noaptea, la concert. Valori grade: "
    "contrast 0.8–1.5 (1 = neschimbat), saturatie 0–1.5 (0 = alb-negru), gamma 0.7–1.3, temperatura -1 (rece) … 1 "
    "(cald), nuanta_umbre și nuanta_lumini în hex (split-toning), intensitate_nuante 0–1, negru_ridicat 0–0.15, grain "
    "0–1, vigneta 0–1. Paleta: 3–5 culori hex. Tipografie: exact două fonturi din listă (titlu + text mic), alese după "
    "identitatea vizuală a artistului; culoarea textului aproape albă (ex. #F5F5F5) sau din paleta artistului; accent "
    "= o culoare din paletă pentru detalii mici. Tranziții și efecte: doar ce se potrivește artistului; tăietura seacă "
    "e mereu inclusă. Textele (estetic, ritm, de_ce) în română, scurte; de_ce leagă alegerile de research."
)


def style_profile(notes: str, sheet: bytes, artist: str) -> dict:
    content = [_img_block(sheet), {"type": "text", "text": (
        f"Artist: {artist}. Imaginea: cadre din filmările fanilor pe care le vom monta.\n\n"
        f"Research despre estetic:\n{notes}\n\nFă profilul de stil.")}]
    st = _json_call(STYLE_SYSTEM, content, STYLE_SCHEMA)
    if "taietura" not in st["tranzitii"]:
        st["tranzitii"].insert(0, "taietura")
    return st


PLAN_SCHEMA = {
    "type": "object", "additionalProperties": False,
    "required": ["cadre", "blocuri", "descriere_postare", "hashtaguri", "mesaj_artist", "explicatie"],
    "properties": {
        "cadre": {"type": "array", "items": {"type": "object", "additionalProperties": False,
                                             "required": ["nr", "efect", "tranzitie_intrare"],
                                             "properties": {"nr": {"type": "integer"},
                                                            "efect": {"type": "string", "enum": EFFECTS},
                                                            "tranzitie_intrare": {"type": "string", "enum": TRANSITIONS}}}},
        "blocuri": {"type": "array", "items": {"type": "object", "additionalProperties": False,
                                               "required": ["tip", "la_secunda", "kicker", "titlu", "subtitlu", "ancora",
                                                            "animatie"],
                                               "properties": {
                                                   "tip": {"type": "string", "enum": ["titlu", "meta", "credit", "end_card"]},
                                                   "la_secunda": {"type": "number"},
                                                   "kicker": {"type": "string"}, "titlu": {"type": "string"},
                                                   "subtitlu": {"type": "string"},
                                                   "ancora": {"type": "string", "enum": ANCHORS},
                                                   "animatie": {"type": "string", "enum": TEXT_ANIM}}}},
        "descriere_postare": {"type": "string"},
        "hashtaguri": {"type": "array", "items": {"type": "string"}},
        "mesaj_artist": {"type": "string"},
        "explicatie": {"type": "string"},
    },
}

PLAN_SYSTEM = (
    "Ești regizorul de montaj al echipei artistului. Primești: un montaj deja tăiat pe beat din filmările fanilor "
    "(cadrele numerotate, cu ce se vede în ele și imaginea lor), profilul de stil al artistului, beat-ul și MANUALUL DE "
    "MESERIE (research despre cum lucrează editorii profesioniști). Respectă manualul.\n"
    "Tranziții: marea majoritate tăieturi seci; cel mult 3 flash-uri și 2 tranziții mari (whip/zoom/glitch), doar pe "
    "momente de impact și doar dacă profilul le permite. Primul cadru intră cu 'taietura' (hook-ul e chiar imaginea).\n"
    "Text (doar pentru varianta de postare): 2–4 blocuri, fiecare cu rol clar:\n"
    "- 'titlu': kicker mic (ex. LIVE · LOS ANGELES) + titlul piesei/momentului (1–3 cuvinte) + subtitlu opțional; "
    "apare între 0.5 și 2.5 s, peste un cadru larg;\n"
    "- 'meta': locație și dată, mic;\n"
    "- 'credit': „filmat de” + handle-urile fanilor, exact cum sunt date;\n"
    "- 'end_card': la final (ultimele ~2 s), titlu + subtitlu, centrat.\n"
    "kicker/titlu/subtitlu pot fi goale. Alege ancora fiecărui bloc privind imaginea cadrului de la acel moment: textul "
    "stă în zona liberă (cer, fum, întuneric), nu peste artist sau fețe. Animatie: mask_reveal pentru titluri, fade_blur "
    "pentru meta/credit, tracking_in maximum o dată (kicker sau end card), cut_pe_beat pentru edituri energice. Nu pune "
    "blocuri care se suprapun în timp. Programul aliniază singur intrările pe downbeat.\n"
    "Textele de pe ecran în limba publicului artistului (de obicei engleză); descrierea postării, mesajul pentru artist "
    "(2–3 propoziții de la organizator, care prezintă pachetul) și explicația (de ce ai ales așa, legat de stil și "
    "manual) în română."
)


def plan_edit(style: dict, shots: list[dict], beat: float, dur: float, sheet: bytes, artist: str, song: str,
              context: str, credits: list[str], handle: str | None) -> dict:
    lines = [f"{i + 1}. {s['t0']:.2f}–{s['t1']:.2f} s, telefonul {s['clip']}: {s['why']}" for i, s in enumerate(shots)]
    txt = (f"Artist: {artist}. Piesa: {song}. Context: {context}. Durata montajului: {dur:.1f} s. "
           f"Beat: {beat:.3f} s ({60 / beat:.0f} BPM).\nFanii care au filmat (în ordinea timpului pe ecran): "
           f"{', '.join(credits) if credits else 'necunoscuți'}.\n"
           f"{'Contul organizatorului: ' + handle if handle else 'Nu menționa niciun cont de organizator.'}\n\n"
           f"MANUAL DE MESERIE:\n{craft_notes()}\n\n"
           f"Profilul de stil:\n{json.dumps(style, ensure_ascii=False)}\n\nCadrele (imaginea le arată în ordine):\n"
           + "\n".join(lines))
    return _json_call(PLAN_SYSTEM, [_img_block(sheet), {"type": "text", "text": txt}], PLAN_SCHEMA, max_tokens=14000)


def enforce_craft(plan: dict, style: dict, bars: list[float], dur: float) -> dict:
    """Regulile verificabile din manual, impuse în cod: tranziții rare, text pe downbeat, fără suprapuneri."""
    allowed = set(style.get("tranzitii", [])) | {"taietura"}
    nf = nb = 0
    for i, c in enumerate(sorted(plan["cadre"], key=lambda c: c["nr"])):
        tr = c["tranzitie_intrare"] if c["tranzitie_intrare"] in allowed else "taietura"
        if i == 0 and tr not in ("taietura", "fade_negru"):
            tr = "taietura"
        if tr == "flash":
            nf += 1
            tr = tr if nf <= MAX_FLASH else "taietura"
        elif tr in ("whip", "zoom_punch", "glitch"):
            nb += 1
            tr = tr if nb <= MAX_BIG else "taietura"
        c["tranzitie_intrare"] = tr
    # blocuri de text: intrarea se termină pe un downbeat, ieșirea se termină pe un downbeat
    blocks, busy_until = [], -1.0
    for b in sorted(plan["blocuri"], key=lambda b: b["la_secunda"]):
        for f in ("kicker", "titlu", "subtitlu"):  # credite: cel mult 3 handle-uri, restul „+N”
            hs = re.findall(r"@[\w.]+", b[f])
            if len(hs) > 3:
                b[f] = b[f][:b[f].index(hs[3])].rstrip(" ·,") + f" +{len(hs) - 3}"
        words = len((b["kicker"] + " " + b["titlu"] + " " + b["subtitlu"]).split())
        if not words:
            continue
        hold = max(1.2, 0.35 * words + 0.5)
        if b["tip"] == "end_card":
            t_on = max(dur - max(2.0, hold) - IN_S, busy_until + 0.1)
            t_off = dur
        else:
            land = min(bars, key=lambda x: abs(x - (b["la_secunda"] + IN_S))) if bars else b["la_secunda"] + IN_S
            t_on = max(land - IN_S, 0.5, busy_until + 0.1)
            want = t_on + IN_S + hold
            later = [x for x in bars if x >= want]
            t_off = (later[0] if later else want + OUT_S)
            if t_off > dur - 2.2:  # lăsăm loc pentru end card
                continue
        if t_on >= dur - 0.5:
            continue
        blocks.append({**b, "t_on": round(t_on, 3), "t_off": round(min(t_off, dur), 3)})
        busy_until = t_off
    plan["blocuri_randate"] = blocks
    return plan


NEUTRAL_STYLE = {
    "estetic": "neutru, curat (profil de rezervă, fără research)", "cuvinte_cheie": [], "paleta": ["#F5F5F5"],
    "grade": {"contrast": 1.08, "saturatie": 1.05, "gamma": 1.0, "temperatura": 0.1, "nuanta_umbre": "#202838",
              "nuanta_lumini": "#F0E0C8", "intensitate_nuante": 0.25, "negru_ridicat": 0.02, "grain": 0.15,
              "vigneta": 0.35},
    "tipografie": {"font_titlu": "Bahnschrift SemiBold", "font_text": "Bahnschrift Light", "culoare": "#F5F5F5",
                   "accent": "#F5F5F5", "majuscule_titlu": True, "majuscule_text": True},
    "tranzitii": ["taietura", "flash"], "efecte": ["nimic", "push_lent"], "benzi_cinema": False,
    "ritm": "tăieturi seci pe beat", "de_ce": "Profil neutru folosit când AI-ul nu e disponibil.",
}


def fallback_plan(shots: list[dict], artist: str, song: str, kicker: str, place: str, credits: list[str]) -> dict:
    """Plan fără AI, doar din regulile de meserie: tăieturi seci, un singur flash pe cadrul de vârf,
    titlu stânga-sus, credite stânga-jos, end card. Demo-ul nu are voie să se blocheze dacă API-ul cade."""
    peak = max(range(len(shots)), key=lambda i: ("vârf" in shots[i]["why"], shots[i]["t0"]))
    cadre = [{"nr": i + 1, "efect": "push_lent" if i == len(shots) - 1 else "nimic",
              "tranzitie_intrare": "flash" if i == peak and i > 0 else "taietura"} for i in range(len(shots))]
    blocuri = [{"tip": "titlu", "la_secunda": 0.8, "kicker": kicker, "titlu": song, "subtitlu": "",
                "ancora": "stanga_sus", "animatie": "mask_reveal"}]
    if credits:
        blocuri.append({"tip": "credit", "la_secunda": shots[len(shots) // 2]["t0"], "kicker": "", "titlu": "",
                        "subtitlu": "filmed by " + "  ".join(credits[:3]), "ancora": "stanga_jos",
                        "animatie": "fade_blur"})
    blocuri.append({"tip": "end_card", "la_secunda": shots[-1]["t1"] - 2, "kicker": place, "titlu": artist,
                    "subtitlu": "", "ancora": "centru", "animatie": "tracking_in"})
    return {"cadre": cadre, "blocuri": blocuri, "descriere_postare": f"{artist} – {song}, filmat de public.",
            "hashtaguri": [], "mesaj_artist": "", "explicatie": "Plan de rezervă din regulile de meserie (AI indisponibil)."}


# ---------------------------------------------------------------- tipografie

def _font(name: str, size: int) -> ImageFont.FreeTypeFont:
    file, inst = FONTS.get(name, ("bahnschrift.ttf", "Regular"))
    f = ImageFont.truetype(str(FONT_DIR / file), size)
    if inst:
        try:
            f.set_variation_by_name(inst)
        except Exception:
            pass
    return f


def _hex(h: str, default=(245, 245, 245)) -> tuple[int, int, int]:
    m = re.fullmatch(r"#?([0-9a-fA-F]{6})", (h or "").strip())
    if not m:
        return default
    v = m.group(1)
    return int(v[0:2], 16), int(v[2:4], 16), int(v[4:6], 16)


def _line_img(text: str, font: ImageFont.FreeTypeFont, track_px: float, color: tuple, alpha: float) -> Image.Image:
    """Un rând de text cu tracking (spațiere între litere), pe fundal transparent."""
    asc, desc = font.getmetrics()
    if abs(track_px) < 0.5:
        w = int(font.getlength(text)) + 4
    else:
        w = int(sum(font.getlength(ch) + track_px for ch in text) - track_px) + 4
    img = Image.new("RGBA", (max(w, 1), asc + desc + 4), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    fill = color + (int(255 * alpha),)
    if abs(track_px) < 0.5:
        d.text((2, 2), text, font=font, fill=fill)
    else:
        x = 2.0
        for ch in text:
            d.text((x, 2), ch, font=font, fill=fill)
            x += font.getlength(ch) + track_px
    return img


class TextBlock:
    """Un bloc de text (kicker / titlu / subtitlu) așezat după regulile de meserie și animat cadru cu cadru."""

    def __init__(self, b: dict, typo: dict, W: int, H: int):
        self.b, self.W, self.H = b, W, H
        self.t_on, self.t_off = b["t_on"], b["t_off"]
        sx = W / 1080
        end = b["tip"] == "end_card"
        col = _hex(typo.get("culoare"))
        acc = _hex(typo.get("accent"), col)
        up_t, up_x = typo.get("majuscule_titlu", True), typo.get("majuscule_text", True)
        ft, fx = typo.get("font_titlu"), typo.get("font_text")
        items = []  # (rol, text, font, tracking_em, culoare, alfa)
        if b["kicker"]:
            items.append(("kicker", b["kicker"].upper() if up_x else b["kicker"], fx, SIZES["kicker"], TRACK_EM["kicker"], acc, 0.9))
        if b["titlu"]:
            size = SIZES["end_titlu"] if end else (SIZES["titlu"] if b["tip"] == "titlu" else SIZES["meta"] * 1.1)
            role = "titlu" if b["tip"] in ("titlu", "end_card") else "meta"
            fnt = ft if role == "titlu" else fx
            txt = b["titlu"].upper() if (up_t if role == "titlu" else up_x) else b["titlu"]
            items.append(("titlu", txt, fnt, size, TRACK_EM["titlu"] if role == "titlu" else TRACK_EM["meta"], col, 1.0))
        if b["subtitlu"]:
            role = "credit" if b["tip"] == "credit" else "meta"
            items.append(("sub", b["subtitlu"].upper() if up_x and role != "credit" else b["subtitlu"], fx,
                          SIZES[role], TRACK_EM[role], col, 0.78 if role == "credit" else 0.9))
        maxw = (SAFE_X1 - SAFE_X0) * sx
        self.lines = []  # (rol, PIL img, tracking_px, font, text, culoare, alfa) — un element poate avea 2 rânduri
        for rol, txt, fnt, size, tr_em, c, a in items:
            size = int(size * sx)
            while True:  # titlul se micșorează până încape în maximum 2 rânduri
                font = _font(fnt, size)
                tr = tr_em * size
                rows = self._wrap(txt, font, tr, maxw)
                widest = max(sum(font.getlength(ch) + tr for ch in r) for r in rows)
                if (len(rows) <= 2 and widest <= maxw) or size <= 24:
                    break
                size = int(size * 0.88)
            for r in rows:
                self.lines.append([rol, _line_img(r, font, tr, c, a), tr_em, fnt, size, r, c, a])
        gap = int(14 * sx)
        heights = [ln[1].height for ln in self.lines]
        total = sum(heights) + gap * (len(self.lines) - 1)
        anchor = "centru" if end else b["ancora"]
        if anchor == "centru":
            y = (self.H - total) // 2 if end else int(((SAFE_Y0 + SAFE_Y1) / 2) * H / 1920 - total / 2)
        elif anchor == "stanga_sus":
            y = int(SAFE_Y0 * H / 1920)
        else:
            y = int(SAFE_Y1 * H / 1920) - total
        self.pos = []
        for ln, h in zip(self.lines, heights):
            w = ln[1].width
            x = (W - w) // 2 if anchor == "centru" else int(SAFE_X0 * sx)
            self.pos.append((x, y))
            y += h + gap
        self.anim = "tracking_in" if (end and b["animatie"] == "tracking_in") else b["animatie"]
        self.end = end

    @staticmethod
    def _wrap(txt: str, font, tr: float, maxw: float) -> list[str]:
        rows, cur = [], ""
        # „·” se lipește de cuvântul dinainte; dacă rândul se rupe acolo, separatorul dispare
        for w in txt.replace(" · ", " · ").split(" "):
            if not w:
                continue
            t = (cur + " " + w).strip()
            if sum(font.getlength(ch) + tr for ch in t) <= maxw or not cur:
                cur = t
            else:
                rows.append(cur)
                cur = w
        rows.append(cur)
        rows = [r.replace(" ", " ") for r in rows]
        return [r[:-2] if r.endswith(" ·") else r for r in rows]

    def draw(self, img: np.ndarray, t: float) -> np.ndarray:
        if not (self.t_on <= t < self.t_off):
            return img
        out_p = min(1.0, max(0.0, (self.t_off - t) / OUT_S))
        out_a = out_p ** 3 if out_p < 1 else 1.0   # ease-in la ieșire
        if self.end:  # end card: imaginea se întunecă sub text
            dim = min(1.0, (t - self.t_on) / 0.6) * 0.62
            img = (img.astype(np.float32) * (1 - dim)).astype(np.uint8)
        layer = Image.new("RGBA", (self.W, self.H), (0, 0, 0, 0))
        for i, ((rol, im, tr_em, fnt, size, txt, c, a), (x, y)) in enumerate(zip(self.lines, self.pos)):
            p = (t - self.t_on - i * STAGGER_S) / IN_S
            if p <= 0 and self.anim != "cut_pe_beat":
                continue
            e = 1 - (1 - min(max(p, 0), 1)) ** 4   # ease-out puternic, ca cubic-bezier(0.16, 1, 0.3, 1)
            if self.anim == "cut_pe_beat":
                e = 1.0 if t >= self.t_on else 0.0
            el = im
            if self.anim == "tracking_in" and rol in ("kicker", "titlu") and e < 1:
                pt = min(max((t - self.t_on) / 1.2, 0), 1)
                et = 1 - (1 - pt) ** 3
                font = _font(fnt, size)
                el = _line_img(txt, font, (tr_em + 0.25 * (1 - et)) * size, c, a)
                x = (self.W - el.width) // 2 if self.b["ancora"] == "centru" or self.end else x
            alpha = e * out_a
            dy = 0
            if self.anim == "mask_reveal":
                dy = int(34 * (1 - e))
                el = el.crop((0, 0, el.width, el.height - dy)) if dy else el
            elif self.anim == "fade_blur" and e < 1:
                el = el.filter(ImageFilter.GaussianBlur(10 * (1 - e)))
            if alpha < 1:
                r_, g_, b_, a_ = el.split()
                el = Image.merge("RGBA", (r_, g_, b_, a_.point(lambda v: int(v * alpha))))
            layer.alpha_composite(el, (max(0, x), max(0, y + dy)))
        # umbră moale în loc de contur: blur ~45 px, negru la ~32%, fără offset
        a_ch = np.array(layer.getchannel("A"))
        if not a_ch.any():
            return img
        ys, xs = np.nonzero(a_ch)
        pad = 60
        y0, y1, x0, x1 = max(ys.min() - pad, 0), min(ys.max() + pad, self.H), max(xs.min() - pad, 0), min(xs.max() + pad, self.W)
        # pe fundal luminos (fum, ecran alb) umbra devine scrim: opacitatea crește cu luminozitatea de sub text
        # luminozitatea zonelor cele mai deschise de sub text (percentila 85), nu media, care e trasă în jos de cer
        lum = float(np.percentile(cv2.cvtColor(img[y0:y1, x0:x1], cv2.COLOR_BGR2GRAY), 85)) / 255
        sh = np.clip(cv2.GaussianBlur(a_ch[y0:y1, x0:x1].astype(np.float32), (0, 0), 22) / 255 * 0.7, 0, 0.32)
        scrim = 0.6 * float(np.clip((lum - 0.3) / 0.4, 0, 1))
        if scrim > 0.02:  # scrim: pată neagră moale sub tot blocul, ca la titlurile de televiziune
            box = np.zeros_like(sh)
            box[pad // 2:-pad // 2 or None, pad // 2:-pad // 2 or None] = 1
            box = cv2.GaussianBlur(box, (0, 0), pad / 2.5) * scrim
            sh = np.maximum(sh, box)
        roi = img[y0:y1, x0:x1].astype(np.float32) * (1 - sh[:, :, None])
        lr = np.array(layer.crop((x0, y0, x1, y1)), dtype=np.float32)
        al = lr[:, :, 3:4] / 255
        roi = roi * (1 - al) + lr[:, :, 2::-1] * al
        img = img.copy()
        img[y0:y1, x0:x1] = np.clip(roi, 0, 255).astype(np.uint8)
        return img


# ---------------------------------------------------------------- randare

def grade_luts(g: dict) -> tuple[list[np.ndarray], float]:
    """LUT-uri pe canal (B, G, R) din profilul de grade; saturația se aplică separat."""
    x = np.arange(256, dtype=np.float32) / 255
    c = float(np.clip(g.get("contrast", 1), 0.7, 1.6))
    gam = float(np.clip(g.get("gamma", 1), 0.6, 1.4))
    lift = float(np.clip(g.get("negru_ridicat", 0), 0, 0.2))
    temp = float(np.clip(g.get("temperatura", 0), -1, 1))
    k = float(np.clip(g.get("intensitate_nuante", 0.3), 0, 1))
    sh = np.array(_hex(g.get("nuanta_umbre"), (128, 128, 128))) / 255
    hi = np.array(_hex(g.get("nuanta_lumini"), (128, 128, 128))) / 255
    y = np.clip(0.5 + (x - 0.5) * c, 0, 1) ** gam
    y = lift + (1 - lift) * y
    luts = []
    for ch, rgb_i in ((0, 2), (1, 1), (2, 0)):  # B, G, R
        v = y.copy()
        v += k * 0.5 * (sh[rgb_i] - 0.5) * (1 - x) ** 2
        v += k * 0.5 * (hi[rgb_i] - 0.5) * x ** 2
        v += 0.06 * temp * (1 if ch == 2 else -1 if ch == 0 else 0)
        luts.append((np.clip(v, 0, 1) * 255).astype(np.uint8))
    return luts, float(np.clip(g.get("saturatie", 1), 0, 1.6))


def render(src: Path, out: Path, style: dict, plan: dict, shots: list[dict], beat: float, phase: float,
           with_text: bool) -> None:
    cap = cv2.VideoCapture(str(src))
    fps = cap.get(cv2.CAP_PROP_FPS) or 30
    W, H = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)), int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    cap.release()
    g = style["grade"]
    luts, sat = grade_luts(g)
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    rr = np.sqrt(((xx - W / 2) / (W / 2)) ** 2 + ((yy - H / 2) / (H / 2)) ** 2) / math.sqrt(2)
    vig = 1 - float(np.clip(g.get("vigneta", 0), 0, 1)) * 0.55 * np.clip((rr - 0.35) / 0.65, 0, 1) ** 1.6
    vig3 = np.repeat(vig[:, :, None], 3, axis=2)
    rng = np.random.default_rng(7)
    gamt = float(np.clip(g.get("grain", 0), 0, 1)) * 22
    grains = [cv2.resize(rng.normal(0, 1, (H // 2, W // 2)).astype(np.float32), (W, H))[:, :, None] for _ in range(6)]
    bars = int(H * 0.07) if style.get("benzi_cinema") else 0

    by_nr = {c["nr"]: c for c in plan["cadre"]}
    fx = [by_nr.get(i + 1, {"efect": "nimic", "tranzitie_intrare": "taietura"}) for i in range(len(shots))]
    blocks = [TextBlock(b, style["tipografie"], W, H) for b in plan.get("blocuri_randate", [])] if with_text else []

    dec = subprocess.Popen(["ffmpeg", "-v", "error", "-i", str(src), "-f", "rawvideo", "-pix_fmt", "bgr24", "-"],
                           stdout=subprocess.PIPE, stdin=subprocess.DEVNULL)
    enc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{H}",
                            "-r", f"{fps}", "-i", "-", "-i", str(src), "-map", "0:v", "-map", "1:a", "-c:v", "libx264",
                            "-preset", "veryfast", "-crf", "20", "-maxrate", "14M", "-bufsize", "28M", "-pix_fmt", "yuv420p", "-c:a", "copy", "-shortest",
                            str(out)], stdin=subprocess.PIPE)
    n = 0
    fsize = W * H * 3
    while True:
        buf = dec.stdout.read(fsize)
        if len(buf) < fsize:
            break
        img = np.frombuffer(buf, np.uint8).reshape(H, W, 3)
        t = n / fps
        k = max(i for i, s in enumerate(shots) if s["t0"] <= t + 1e-6) if t >= shots[0]["t0"] else 0
        s, f = shots[k], fx[k]
        a, b = s["t0"], s["t1"]
        since_beat = (t - phase) % beat
        bpulse = math.exp(-since_beat / 0.12)
        z, dx, dy, rgb, white, dark, blur = 1.0, 0.0, 0.0, 0, 0.0, 0.0, 0
        e = f["efect"]
        if e == "push_lent":
            z += 0.07 * (t - a) / max(b - a, 0.1)
        elif e == "punch_in":
            z += 0.05 + 0.08 * math.exp(-(t - a) / 0.25)
        elif e == "puls_pe_beat":
            z += 0.035 * bpulse
        elif e == "tremur":
            dx, dy = 9 * bpulse * math.sin(t * 41), 9 * bpulse * math.cos(t * 33)
            z += 0.03
        elif e == "rgb_split":
            rgb = int(7 * bpulse)
        tr = f["tranzitie_intrare"] if k > 0 or f["tranzitie_intrare"] == "fade_negru" else "taietura"
        nxt = fx[k + 1]["tranzitie_intrare"] if k + 1 < len(shots) else None
        if tr == "flash":
            white = max(white, 0.8 * math.exp(-(t - a) / 0.05))   # ~3 cadre, ieșire exponențială
        elif tr == "fade_negru":
            dark = max(dark, max(0.0, 1 - (t - a) / (0.25 if k else 0.6)))
        elif tr == "zoom_punch":
            z += 0.16 * math.exp(-(t - a) / 0.12)
        elif tr == "whip" and t - a < 0.12:
            p = 1 - (t - a) / 0.12
            dx += W * 0.45 * p * p
            blur = int(60 * p)
        elif tr == "glitch" and t - a < 0.16:
            rgb = max(rgb, 18)
        if nxt == "whip" and b - t < 0.12:
            p = 1 - (b - t) / 0.12
            dx -= W * 0.45 * p * p
            blur = int(60 * p)
        elif nxt == "fade_negru" and b - t < 0.25:
            dark = max(dark, 1 - (b - t) / 0.25)

        if z != 1 or dx or dy:
            M = np.float32([[z, 0, (1 - z) * W / 2 + dx], [0, z, (1 - z) * H / 2 + dy]])
            img = cv2.warpAffine(img, M, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
        if blur > 2:
            img = cv2.blur(img, (blur, 1))
        if rgb:
            bch, gch, rch = cv2.split(img)
            img = cv2.merge([np.roll(bch, -rgb, axis=1), gch, np.roll(rch, rgb, axis=1)])
        if tr == "glitch" and t - a < 0.16:
            img = img.copy()
            rs = np.random.default_rng(n)
            for _ in range(6):
                y0 = int(rs.integers(0, H - 80))
                hgt = int(rs.integers(20, 80))
                img[y0:y0 + hgt] = np.roll(img[y0:y0 + hgt], int(rs.integers(-60, 60)), axis=1)
        img = cv2.merge([cv2.LUT(ch, lut) for ch, lut in zip(cv2.split(img), luts)])
        if abs(sat - 1) > 0.02:
            gray = cv2.cvtColor(cv2.cvtColor(img, cv2.COLOR_BGR2GRAY), cv2.COLOR_GRAY2BGR)
            img = cv2.addWeighted(img, sat, gray, 1 - sat, 0)
        fimg = img.astype(np.float32) * vig3
        if gamt > 0:
            fimg += grains[n % len(grains)] * gamt
        if white > 0.01:
            fimg = fimg * (1 - white) + 255 * white
        if dark > 0.01:
            fimg *= 1 - dark
        img = np.clip(fimg, 0, 255).astype(np.uint8)
        if bars:
            img[:bars] = 0
            img[H - bars:] = 0
        for blk in blocks:
            img = blk.draw(img, t)
        enc.stdin.write(np.ascontiguousarray(img).tobytes())
        n += 1
    enc.stdin.close()
    enc.wait()
    dec.wait()


# ---------------------------------------------------------------- foaie de cadre

def shot_sheet(src: Path, shots: list[dict], tw: int = 216, th: int = 384, cols: int = 6) -> bytes:
    cap = cv2.VideoCapture(str(src))
    rows = (len(shots) + cols - 1) // cols
    sheet = np.zeros((rows * th, cols * tw, 3), np.uint8)
    for i, s in enumerate(shots):
        cap.set(cv2.CAP_PROP_POS_MSEC, (s["t0"] + s["t1"]) / 2 * 1000)
        ok, f = cap.read()
        if not ok:
            continue
        f = cv2.resize(f, (tw, th))
        cv2.rectangle(f, (0, 0), (44, 34), (0, 0, 0), -1)
        cv2.putText(f, str(i + 1), (6, 27), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (255, 255, 255), 2)
        r, c = divmod(i, cols)
        sheet[r * th:(r + 1) * th, c * tw:(c + 1) * tw] = f
    cap.release()
    return cv2.imencode(".jpg", sheet, [cv2.IMWRITE_JPEG_QUALITY, 85])[1].tobytes()


def slug(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("event")
    ap.add_argument("--artist", required=True)
    ap.add_argument("--song", required=True)
    ap.add_argument("--context", default="")
    ap.add_argument("--handle", default=None)
    ap.add_argument("--kicker", default="LIVE", help="pentru planul de rezervă, ex. 'LIVE · LOS ANGELES'")
    ap.add_argument("--place", default="", help="pentru end card-ul de rezervă, ex. 'SoFi Stadium · 07.2025'")
    ap.add_argument("--rerender", action="store_true", help="randează din plan.json salvat, fără AI")
    ap.add_argument("--restyle", action="store_true", help="refă profilul de stil din research-ul salvat")
    args = ap.parse_args()

    ev = Path(args.event)
    out = ev / "out"
    rep = json.loads((out / "raport.json").read_text(encoding="utf-8"))
    t_lo = rep["interval"][0]
    shots = [{"clip": c["clip"], "t0": c["t0"] - t_lo, "t1": c["t1"] - t_lo, "why": c["de_ce"].split(";")[0]}
             for c in rep["cadre"]]
    dur = shots[-1]["t1"]
    beat = 60 / rep["tempo_bpm"]
    bars = [w["t0"] - t_lo for w in rep["ferestre"]] + [dur]
    phase = bars[1] if len(bars) > 1 else 0.0
    credits_map = json.loads((ev / "credits.json").read_text(encoding="utf-8")) if (ev / "credits.json").exists() else {}
    screen: dict[str, float] = {}
    for s in shots:
        screen[s["clip"]] = screen.get(s["clip"], 0) + s["t1"] - s["t0"]
    credits = ["@" + credits_map[c] for c in sorted(screen, key=lambda c: -screen[c]) if c in credits_map]

    src = out / "montaj.mp4"
    sheet = shot_sheet(src, shots)
    dd = out / "director"
    dd.mkdir(exist_ok=True)
    (dd / "cadre.jpg").write_bytes(sheet)

    STYLES.mkdir(parents=True, exist_ok=True)
    sp = STYLES / f"{slug(args.artist)}.json"
    prof = json.loads(sp.read_text(encoding="utf-8")) if sp.exists() else None
    if args.rerender and (dd / "plan.json").exists():  # doar randare din planul salvat, fără apeluri AI
        plan = json.loads((dd / "plan.json").read_text(encoding="utf-8"))
        style = dict((prof or {}).get("style") or NEUTRAL_STYLE)
        if "font_titlu" not in style.get("tipografie", {}):
            style["tipografie"] = NEUTRAL_STYLE["tipografie"]
        plan = enforce_craft(plan, style, bars, dur)
        for blk in plan["blocuri_randate"]:
            print(f"    text {blk['t_on']:.2f}-{blk['t_off']:.2f}s {blk['kicker']} | {blk['titlu']} | {blk['subtitlu']}")
        render(src, dd / "artist.mp4", style, plan, shots, beat, phase, with_text=False)
        render(src, dd / "postare.mp4", style, plan, shots, beat, phase, with_text=True)
        print(f"Gata (re-randare): {dd}")
        return
    try:
        if prof is None:
            print("1/3 AI-ul caută pe web esteticul artistului...")
            res = research_artist(args.artist, args.song, args.context)
            print(f"    {len(res['sources'])} surse")
            prof = {"artist": args.artist, "research": res}
        else:
            print(f"1/3 Research din cache: {sp}")
        if "style" not in prof or args.restyle or "font_titlu" not in prof["style"].get("tipografie", {}):
            print("2/3 AI-ul face profilul de stil...")
            prof["style"] = style_profile(prof["research"]["notes"], sheet, args.artist)
            sp.write_text(json.dumps(prof, ensure_ascii=False, indent=1), encoding="utf-8")
        style = prof["style"]
        print(f"    estetic: {style['estetic']}")
        print("3/3 AI-ul regizează montajul...")
        plan = plan_edit(style, shots, beat, dur, sheet, args.artist, args.song, args.context, credits, args.handle)
    except Exception as e:  # API indisponibil (rețea, credit): mergem pe regulile de meserie, fără AI
        print(f"    AI indisponibil ({type(e).__name__}: {str(e)[:90]}). Folosesc planul de rezervă.")
        style = dict((prof or {}).get("style") or NEUTRAL_STYLE)  # păstrăm grade-ul artistului dacă e în cache
        if "font_titlu" not in style.get("tipografie", {}):
            style["tipografie"] = NEUTRAL_STYLE["tipografie"]
        plan = fallback_plan(shots, args.artist, args.song, args.kicker, args.place, credits)
    ty = style["tipografie"]
    print(f"    fonturi: {ty['font_titlu']} + {ty['font_text']}; tranziții {style['tranzitii']}; efecte {style['efecte']}")
    plan = enforce_craft(plan, style, bars, dur)
    (dd / "plan.json").write_text(json.dumps(plan, ensure_ascii=False, indent=1), encoding="utf-8")
    for c in sorted(plan["cadre"], key=lambda c: c["nr"]):
        s = shots[c["nr"] - 1] if 0 < c["nr"] <= len(shots) else None
        if s:
            print(f"    {s['t0']:5.1f}s {s['clip']}: {c['tranzitie_intrare']}, {c['efect']}")
    for b in plan["blocuri_randate"]:
        print(f"    text {b['t_on']:.2f}-{b['t_off']:.2f}s [{b['tip']}/{b['ancora']}/{b['animatie']}] "
              f"{b['kicker']} | {b['titlu']} | {b['subtitlu']}")

    print("Randez varianta pentru artist (fără text)...")
    render(src, dd / "artist.mp4", style, plan, shots, beat, phase, with_text=False)
    print("Randez varianta de postare...")
    render(src, dd / "postare.mp4", style, plan, shots, beat, phase, with_text=True)
    print(f"Gata: {dd}")


if __name__ == "__main__":
    sys.exit(main())
