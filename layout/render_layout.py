#!/usr/bin/env python3
"""render_layout.py - draw the AJAZZ AKS068 Pro with the mac-claude remap applied.

Reads the keyboard geometry from layout/AKS068-via-24g.json (the Pro / tri-mode
VIA definition, see credit in the README) and the list of writes from
profile-mac-claude.json, then renders a vector "virtual keyboard" where:

  * coral keys are the keys this profile remaps (compared with the stock keymap)
  * teal legends are what the key does while Fn is held
  * the knob replaces the three logical encoder keys (Vol-, Mute, Vol+)

Usage:
  python3 layout/render_layout.py                      # writes assets/aks068-pro-mac-claude.svg
  python3 layout/render_layout.py --png                # also rasterises a 2560x1440 PNG (needs Chrome/Edge)
  python3 layout/render_layout.py --out some.svg

Only the Python standard library is needed.
"""
import argparse
import html
import json
import math
import os
import shutil
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
KLE_PATH = os.path.join(ROOT, "layout", "AKS068-via-24g.json")
PROFILE_PATH = os.path.join(ROOT, "profile-mac-claude.json")
DEFAULT_SVG = os.path.join(ROOT, "assets", "aks068-pro-mac-claude.svg")
DEFAULT_PNG = os.path.join(ROOT, "assets", "aks068-pro-mac-claude.png")

W, H = 2560, 1440  # canvas in px

# Logical encoder keys in the VIA layout: they become the single knob.
KNOB_REFS = {"7,0", "1,14", "7,1"}
KNOB_CENTER = (16.04, 0.27)
KNOB_R = 0.62

# --- keycap legends ---------------------------------------------------------
# main: big legend | top: shifted symbol | sub: small note under the legend
# fn: what the key does while Fn is held | remap: highlighted as changed by the profile
FONT = "'Segoe UI', 'Inter', 'SF Pro Display', 'Segoe UI Symbol', 'Helvetica Neue', Arial, sans-serif"

KEYS = {
    # row 1 - number row
    "1,0": dict(main="Esc"),
    "1,1": dict(top="!", main="1", fn="F1"),
    "1,2": dict(top="@", main="2", fn="F2"),
    "1,3": dict(top="#", main="3", fn="F3"),
    "1,4": dict(top="$", main="4", fn="F4"),
    "1,5": dict(top="%", main="5", fn="F5"),
    "1,6": dict(top="^", main="6", fn="F6"),
    "1,7": dict(top="&", main="7", fn="F7"),
    "1,8": dict(top="*", main="8", fn="F8"),
    "1,9": dict(top="(", main="9", fn="F9"),
    "1,10": dict(top=")", main="0", fn="F10"),
    "1,11": dict(top="_", main="-", fn="F11"),
    "1,12": dict(top="+", main="=", fn="F12"),
    "1,13": dict(main="Backspace", fn="Fwd Delete"),
    # row 2
    "2,0": dict(main="Tab"),
    "2,1": dict(main="Q"), "2,2": dict(main="W"), "2,3": dict(main="E"),
    "2,4": dict(main="R"), "2,5": dict(main="T"), "2,6": dict(main="Y"),
    "2,7": dict(main="U"), "2,8": dict(main="I"), "2,9": dict(main="O"),
    "2,10": dict(main="P"),
    "2,11": dict(top="{", main="["),
    "2,12": dict(top="}", main="]"),
    "2,13": dict(top="|", main="\\"),
    "2,14": dict(main="Del", fn="side-light|mode"),
    # row 3
    "3,0": dict(main="Caps Lock"),
    "3,1": dict(main="A"), "3,2": dict(main="S"), "3,3": dict(main="D"),
    "3,4": dict(main="F"), "3,5": dict(main="G"), "3,6": dict(main="H"),
    "3,7": dict(main="J"), "3,8": dict(main="K"), "3,9": dict(main="L"),
    "3,10": dict(top=":", main=";"),
    "3,11": dict(top='"', main="'"),
    "3,13": dict(main="\u21e7 Enter", sub="Shift+Enter \u00b7 line break", remap=True, main_size=0.30),
    "3,14": dict(main="F18", sub="Quick Write", fn="side-light +", remap=True, main_size=0.33),
    "3,15": dict(main="Enter", sub="send", fn="side-light \u2212", remap=True, main_size=0.25),
    # row 4
    "4,0": dict(main="\u21e7 Shift"),
    "4,2": dict(main="Z"), "4,3": dict(main="X"), "4,4": dict(main="C"),
    "4,5": dict(main="V"), "4,6": dict(main="B"), "4,7": dict(main="N"),
    "4,8": dict(main="M"),
    "4,9": dict(top="<", main=","),
    "4,10": dict(top=">", main="."),
    "4,11": dict(top="?", main="/"),
    "4,13": dict(main="\u21e7 Shift"),
    "4,14": dict(main="\u2191"),
    # row 5
    "5,0": dict(main="Ctrl"),
    "5,1": dict(main="\u2325 Option", sub="was Win", remap=True, main_size=0.185),
    "5,2": dict(main="\u2318 Cmd", sub="was Alt", remap=True, main_size=0.20),
    "5,5": dict(main="Space"),
    "5,7": dict(main="Space"),
    "5,9": dict(main="\u2318 Cmd", sub="was Alt", remap=True, main_size=0.185),
    "5,10": dict(main="Fn"),
    "5,12": dict(main="Ctrl"),
    "5,13": dict(main="\u2190"),
    "5,14": dict(main="\u2193"),
    "5,15": dict(main="\u2192"),
}

# Bottom panel: the changes the profile makes, straight from README's profile table.
CHANGES = [
    ("\u21e7 Enter", "Main Enter \u2192 Shift+Enter", "Line break, so you can\u2019t send by accident"),
    ("F18", "PgUp key \u2192 F18", "Claude Desktop Quick Write \u2014 hold to dictate"),
    ("Enter", "PgDn key \u2192 Enter", "Send"),
    ("\u2325 \u2318", "Win / Alt (left) \u2192 Option / Cmd", "Mac modifier order: Ctrl \u00b7 Option \u00b7 Cmd"),
    ("\u2318", "Alt (right of spacebar) \u2192 Cmd", "Right Cmd sits next to Fn and Ctrl"),
    ("Knob", "Knob turn \u2192 Scroll", "Fn + turn: Volume \u00b7 Knob press: Mute"),
]
FN_NOTE = ("Teal legends are the Fn layer: F1\u2013F12 on the number row \u00b7 Forward Delete on Backspace \u00b7 "
           "side-light mode and brightness + / \u2212 on the knob column \u00b7 Volume on the knob.")


# --- geometry ---------------------------------------------------------------
def parse_kle(kle_rows):
    """Parse a KLE keymap using the VIA reader's rules (rotation may change mid-row).

    Returns keys with x, y, w, h, r (rotation), rx, ry (rotation origin) in key units.
    """
    keys = []
    cx = cy = r = rx = ry = 0.0
    w = h = 1.0
    for row in kle_rows:
        cx = 0.0
        cy += 1.0
        for item in row:
            if isinstance(item, dict):
                if "r" in item:
                    r = float(item["r"])
                if "rx" in item:
                    rx = float(item["rx"])
                if "ry" in item:
                    ry = float(item["ry"])
                if "w" in item:
                    w = float(item["w"])
                if "h" in item:
                    h = float(item["h"])
                if "rx" in item or "ry" in item:
                    cy = ry
                if "y" in item:
                    cy += float(item["y"])
                if "x" in item:
                    cx += float(item["x"])
            elif isinstance(item, str):
                keys.append(dict(ref=item, x=cx + rx, y=cy, w=w, h=h, r=r, rx=rx, ry=ry))
                cx += w
                w = h = 1.0
    return keys


def corners(k):
    a = math.radians(k["r"])
    ca, sa = math.cos(a), math.sin(a)
    pts = []
    for dx, dy in ((0, 0), (k["w"], 0), (k["w"], k["h"]), (0, k["h"])):
        lx = k["x"] + dx - k["rx"]
        ly = k["y"] + dy - k["ry"]
        pts.append((k["rx"] + lx * ca - ly * sa, k["ry"] + lx * sa + ly * ca))
    return pts


def center(k):
    p = corners(k)
    return (sum(q[0] for q in p) / 4.0, sum(q[1] for q in p) / 4.0)


def key_xform(k):
    """SVG transform placing key-local coordinates (x, y, w, h) into keyboard space."""
    return f'translate({k["rx"]:.3f} {k["ry"]:.3f}) rotate({k["r"]:.3f}) translate({-k["rx"]:.3f} {-k["ry"]:.3f})'


def fmt(v):
    s = f"{v:.3f}".rstrip("0").rstrip(".")
    return "0" if s in ("-0", "") else s


def esc(s):
    return html.escape(str(s), quote=True)


# --- SVG pieces -------------------------------------------------------------
def build():
    kle = json.load(open(KLE_PATH, encoding="utf-8"))["layouts"]["keymap"]
    profile = json.load(open(PROFILE_PATH, encoding="utf-8"))
    writes = profile["writes"]
    base_writes = [w for w in writes if w["layer"] == 0]
    remap_refs = {f'{w["row"]},{w["col"]}' for w in base_writes}

    keys = parse_kle(kle)
    # The 24g VIA file leaves Backspace at 1u; the physical AKS068 Pro has a 2u Backspace.
    for k in keys:
        if k["ref"] == "1,13":
            k["w"] = 2.0
    by_ref = {k["ref"]: k for k in keys}
    drawn = [k for k in keys if k["ref"] not in KNOB_REFS]

    # Sanity checks so the picture can't silently drift from the profile / keymap.
    missing = [k["ref"] for k in drawn if k["ref"] not in KEYS]
    if missing:
        sys.exit(f"no legend defined for keys: {missing}")
    drawn_remaps = {k["ref"] for k in drawn if KEYS[k["ref"]].get("remap")}
    profile_remaps = (remap_refs & set(by_ref)) - KNOB_REFS
    if drawn_remaps != profile_remaps:
        sys.exit(f"remap mismatch: legend {sorted(drawn_remaps)} vs profile {sorted(profile_remaps)}")

    xs = [p[0] for k in drawn for p in corners(k)]
    ys = [p[1] for k in drawn for p in corners(k)]
    kminx, kmaxx, kminy, kmaxy = min(xs), max(xs), min(ys), max(ys)

    PADL, PADR, PADT, PADB = 0.60, 0.66, 0.60, 0.66
    case_x, case_y = kminx - PADL, kminy - PADT
    case_w, case_h = (kmaxx - kminx) + PADL + PADR, (kmaxy - kminy) + PADT + PADB
    # make sure the knob sits inside the case
    case_r = KNOB_CENTER[0] + 0.72
    case_w = max(case_w, case_r - case_x)

    S = 124.0  # px per key unit
    case_px_w, case_px_h = case_w * S, case_h * S
    tx = (W - case_px_w) / 2.0 - case_x * S
    ty = 214.0 - case_y * S

    o = []
    a = o.append
    a(f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" '
      f'font-family="{esc(FONT)}">')
    a("<title>AJAZZ AKS068 Pro — Mac + Claude remap</title>")
    a("<desc>Virtual layout of the AJAZZ AKS068 Pro with the mac-claude profile applied: "
      "remapped keys in coral, Fn-layer legends in teal, knob shows scroll / mute.</desc>")

    # ---- defs
    a("<defs>")
    a('<radialGradient id="bg" cx="50%" cy="42%" r="78%">'
      '<stop offset="0" stop-color="#1b2333"/><stop offset="0.55" stop-color="#101521"/>'
      '<stop offset="1" stop-color="#080b11"/></radialGradient>')
    a('<radialGradient id="glow" cx="50%" cy="50%" r="50%">'
      '<stop offset="0" stop-color="#d97757" stop-opacity="0.20"/>'
      '<stop offset="0.6" stop-color="#3f6ad8" stop-opacity="0.07"/>'
      '<stop offset="1" stop-color="#000000" stop-opacity="0"/></radialGradient>')
    a('<linearGradient id="caseG" x1="0" y1="0" x2="0" y2="1">'
      '<stop offset="0" stop-color="#333b49"/><stop offset="0.5" stop-color="#20252f"/>'
      '<stop offset="1" stop-color="#161a21"/></linearGradient>')
    a('<linearGradient id="caseRim" x1="0" y1="0" x2="0" y2="1">'
      '<stop offset="0" stop-color="#5b6678" stop-opacity="0.9"/>'
      '<stop offset="0.12" stop-color="#2c3340" stop-opacity="0.2"/>'
      '<stop offset="0.9" stop-color="#0b0d12" stop-opacity="0.5"/>'
      '<stop offset="1" stop-color="#000000" stop-opacity="0.8"/></linearGradient>')
    a('<linearGradient id="cap" x1="0" y1="0" x2="0" y2="1">'
      '<stop offset="0" stop-color="#3e4755"/><stop offset="0.55" stop-color="#2c333e"/>'
      '<stop offset="1" stop-color="#232830"/></linearGradient>')
    a('<linearGradient id="capR" x1="0" y1="0" x2="0" y2="1">'
      '<stop offset="0" stop-color="#f6a07a"/><stop offset="0.55" stop-color="#e67f56"/>'
      '<stop offset="1" stop-color="#d4683f"/></linearGradient>')
    a('<radialGradient id="knobFace" cx="38%" cy="30%" r="80%">'
      '<stop offset="0" stop-color="#f2f4f7"/><stop offset="0.45" stop-color="#b9c0cb"/>'
      '<stop offset="0.85" stop-color="#7e8796"/><stop offset="1" stop-color="#5d6675"/></radialGradient>')
    a('<linearGradient id="knobRim" x1="0" y1="0" x2="0" y2="1">'
      '<stop offset="0" stop-color="#6a7383"/><stop offset="1" stop-color="#262c36"/></linearGradient>')
    a('<filter id="blur28" x="-30%" y="-30%" width="160%" height="160%">'
      '<feGaussianBlur stdDeviation="28"/></filter>')
    a("</defs>")

    # ---- background
    a(f'<rect width="{W}" height="{H}" fill="url(#bg)"/>')
    a(f'<ellipse cx="{W/2:.0f}" cy="{ty + 3.3*S:.0f}" rx="1150" ry="420" fill="url(#glow)"/>')

    # ---- header
    a('<g>')
    a(f'<text x="118" y="70" font-size="20" font-weight="600" letter-spacing="3.2" fill="#9aa6ba">'
      f'AJAZZ AKS068 PRO  \u00b7  STOCK FIRMWARE  \u00b7  VIA v9 OVER RAW HID  \u00b7  USB 0x320F:0x5055</text>')
    a(f'<text x="116" y="142" font-size="64" font-weight="800" fill="#f4f6f9">Mac + Claude remap</text>')
    a(f'<text x="118" y="184" font-size="23" font-weight="500" fill="#97a3b6">'
      f'What every key does after <tspan fill="#d9dfe8" font-weight="700">aks068.py apply profile-mac-claude.json</tspan>'
      f' \u00b7 68 keys + knob \u00b7 written to the keyboard, no driver needed</text>')
    # legend chips, top right
    lx, ly = 2046, 66
    a(f'<rect x="{lx}" y="{ly}" width="30" height="30" rx="8" fill="url(#capR)" stroke="#ffb999" stroke-opacity="0.55"/>')
    a(f'<text x="{lx+42}" y="{ly+22}" font-size="21" font-weight="600" fill="#d3dae5">Remapped</text>')
    lx2 = lx + 182
    a(f'<rect x="{lx2}" y="{ly}" width="30" height="30" rx="8" fill="#2b323d" stroke="#ffffff" stroke-opacity="0.12"/>')
    a(f'<text x="{lx2+15}" y="{ly+21}" font-size="14" font-weight="700" fill="#6fd3e0" text-anchor="middle">F1</text>')
    a(f'<text x="{lx2+42}" y="{ly+22}" font-size="21" font-weight="600" fill="#d3dae5">Fn layer</text>')
    lx3 = lx2 + 160
    a(f'<rect x="{lx3}" y="{ly}" width="30" height="30" rx="8" fill="#2b323d" stroke="#ffffff" stroke-opacity="0.12"/>')
    a(f'<text x="{lx3+42}" y="{ly+22}" font-size="21" font-weight="600" fill="#d3dae5">Unchanged</text>')
    a("</g>")

    # ---- keyboard
    a(f'<g transform="translate({tx:.2f} {ty:.2f}) scale({S})">')

    # shadow + case
    a(f'<rect x="{fmt(case_x+0.05)}" y="{fmt(case_y+0.22)}" width="{fmt(case_w)}" height="{fmt(case_h)}" '
      f'rx="0.9" fill="#000000" opacity="0.55" filter="url(#blur28)"/>')
    a(f'<rect x="{fmt(case_x)}" y="{fmt(case_y)}" width="{fmt(case_w)}" height="{fmt(case_h)}" '
      f'rx="0.88" fill="url(#caseG)"/>')
    a(f'<rect x="{fmt(case_x+0.035)}" y="{fmt(case_y+0.035)}" width="{fmt(case_w-0.07)}" height="{fmt(case_h-0.07)}" '
      f'rx="0.85" fill="none" stroke="url(#caseRim)" stroke-width="0.07"/>')
    a(f'<rect x="{fmt(case_x+0.16)}" y="{fmt(case_y+0.16)}" width="{fmt(case_w-0.32)}" height="{fmt(case_h-0.32)}" '
      f'rx="0.74" fill="#12161d" opacity="0.55"/>')

    # top bezel: indicator labels like the real board
    bez_y = case_y + 0.30
    for label, dx in (("Mac", -0.42), ("Win", -0.14), ("BT", 0.12), ("USB", 0.36), ("2.4G", 0.64)):
        cx_b = 6.05 + dx
        a(f'<circle cx="{fmt(cx_b)}" cy="{fmt(bez_y-0.085)}" r="0.026" fill="{("#f2b263" if label=="Mac" else "#3a4453")}"/>')
        a(f'<text x="{fmt(cx_b)}" y="{fmt(bez_y+0.055)}" font-size="0.085" font-weight="600" fill="#7d889b" '
          f'text-anchor="middle" letter-spacing="0.01">{label}</text>')

    # keycaps
    G = 0.052      # half gap between keycaps
    LIP = 0.058    # how far the keycap base sticks out below the cap
    for k in drawn:
        d = KEYS[k["ref"]]
        remap = bool(d.get("remap"))
        x, y, w, h = k["x"], k["y"], k["w"], k["h"]
        x0, y0 = x + G, y + G
        cw, ch = w - 2 * G, h - 2 * G
        rad = min(0.15, 0.24 * min(cw, ch))
        cx, cy = x + w / 2.0, y + h / 2.0
        cap_fill = "url(#capR)" if remap else "url(#cap)"
        lip_fill = "#8a3d20" if remap else "#0a0d12"
        stroke = "#ffd2bb" if remap else "#ffffff"
        stroke_op = "0.42" if remap else "0.09"
        hi = "#fff3ea" if remap else "#ffffff"
        hi_op = "0.55" if remap else "0.14"
        ink = "#1c0d07" if remap else "#f1f4f8"
        sub_ink = "#3a1809" if remap else "#93a0b4"
        fn_ink = "#173f49" if remap else "#6fd3e0"

        a(f'<g transform="{key_xform(k)}">')
        # keycap base / lip
        a(f'<rect x="{fmt(x0)}" y="{fmt(y0+LIP)}" width="{fmt(cw)}" height="{fmt(ch)}" rx="{fmt(rad)}" fill="{lip_fill}"/>')
        # cap
        a(f'<rect x="{fmt(x0)}" y="{fmt(y0)}" width="{fmt(cw)}" height="{fmt(ch)}" rx="{fmt(rad)}" '
          f'fill="{cap_fill}" stroke="{stroke}" stroke-opacity="{stroke_op}" stroke-width="0.016"/>')
        # top highlight
        a(f'<path d="M {fmt(x0+rad*0.9)} {fmt(y0+0.028)} H {fmt(x0+cw-rad*0.9)}" stroke="{hi}" '
          f'stroke-opacity="{hi_op}" stroke-width="0.022" stroke-linecap="round" fill="none"/>')

        main = d.get("main", "")
        top = d.get("top")
        sub = d.get("sub")
        fn = d.get("fn")
        is_letter = (len(main) == 1 and main.isalnum()) or main in ("\u2190", "\u2191", "\u2193", "\u2192")
        msize = d.get("main_size")
        if msize is None:
            if is_letter:
                msize = 0.30 if main.isalnum() else 0.34
            elif len(main) >= 9:
                msize = 0.20
            elif len(main) >= 5:
                msize = 0.205
            else:
                msize = 0.225

        # layout of the legend stack inside the key
        if main in ("\u2190", "\u2191", "\u2193", "\u2192"):
            a(f'<text x="{fmt(cx)}" y="{fmt(cy+0.012)}" font-size="{fmt(msize)}" font-weight="700" fill="{ink}" '
              f'text-anchor="middle" dominant-baseline="central">{esc(main)}</text>')
        elif top and fn and not remap:
            # number row: shifted symbol top-left, big number centre, Fn legend at the bottom
            a(f'<text x="{fmt(x0+0.155)}" y="{fmt(y0+0.235)}" font-size="0.155" font-weight="600" fill="{sub_ink}" '
              f'text-anchor="middle">{esc(top)}</text>')
            a(f'<text x="{fmt(cx)}" y="{fmt(cy-0.005)}" font-size="{fmt(msize)}" font-weight="700" fill="{ink}" '
              f'text-anchor="middle" dominant-baseline="central">{esc(main)}</text>')
            a(f'<text x="{fmt(cx)}" y="{fmt(y0+ch-0.135)}" font-size="0.118" font-weight="700" fill="{fn_ink}" '
              f'text-anchor="middle">{esc(fn)}</text>')
        elif top:
            a(f'<text x="{fmt(x0+0.16)}" y="{fmt(y0+0.25)}" font-size="0.16" font-weight="600" fill="{sub_ink}" '
              f'text-anchor="middle">{esc(top)}</text>')
            a(f'<text x="{fmt(cx)}" y="{fmt(cy+0.075)}" font-size="{fmt(msize)}" font-weight="700" fill="{ink}" '
              f'text-anchor="middle" dominant-baseline="central">{esc(main)}</text>')
            if fn:
                a(f'<text x="{fmt(cx)}" y="{fmt(y0+ch-0.135)}" font-size="0.118" font-weight="700" fill="{fn_ink}" '
                  f'text-anchor="middle">{esc(fn)}</text>')
        elif fn and sub:
            # remapped key with a note and an Fn legend (F18 / Enter-send)
            a(f'<text x="{fmt(cx)}" y="{fmt(y0+0.36)}" font-size="{fmt(msize)}" font-weight="800" fill="{ink}" '
              f'text-anchor="middle" dominant-baseline="central">{esc(main)}</text>')
            a(f'<text x="{fmt(cx)}" y="{fmt(y0+0.615)}" font-size="0.108" font-weight="700" fill="{sub_ink}" '
              f'text-anchor="middle">{esc(sub)}</text>')
            a(f'<text x="{fmt(cx)}" y="{fmt(y0+ch-0.12)}" font-size="0.102" font-weight="700" fill="{fn_ink}" '
              f'text-anchor="middle">{esc(fn)}</text>')
        elif fn:
            # word key with an Fn legend: Backspace, Del
            lines = fn.split("|")
            a(f'<text x="{fmt(cx)}" y="{fmt(cy-0.105)}" font-size="{fmt(msize)}" font-weight="700" fill="{ink}" '
              f'text-anchor="middle" dominant-baseline="central">{esc(main)}</text>')
            for i, ln in enumerate(lines):
                fy = y0 + ch - 0.135 - (len(lines) - 1 - i) * 0.145
                a(f'<text x="{fmt(cx)}" y="{fmt(fy)}" font-size="0.112" font-weight="700" fill="{fn_ink}" '
                  f'text-anchor="middle">{esc(ln)}</text>')
        elif sub:
            # remapped word key with a note under the legend (modifiers, main Enter)
            a(f'<text x="{fmt(cx)}" y="{fmt(cy-0.095)}" font-size="{fmt(msize)}" font-weight="800" fill="{ink}" '
              f'text-anchor="middle" dominant-baseline="central">{esc(main)}</text>')
            ssize = 0.118 if len(sub) > 14 else 0.10
            a(f'<text x="{fmt(cx)}" y="{fmt(cy+0.175)}" font-size="{fmt(ssize)}" font-weight="600" fill="{sub_ink}" '
              f'text-anchor="middle" opacity="0.9">{esc(sub)}</text>')
        else:
            # plain key
            a(f'<text x="{fmt(cx)}" y="{fmt(cy+0.008)}" font-size="{fmt(msize)}" font-weight="700" fill="{ink}" '
              f'text-anchor="middle" dominant-baseline="central">{esc(main)}</text>')
        a("</g>")

    # ---- knob
    kx, ky = KNOB_CENTER
    a(f'<g transform="translate({fmt(kx)} {fmt(ky)})">')
    a(f'<circle cx="0" cy="0.05" r="{fmt(KNOB_R+0.06)}" fill="#05070a" opacity="0.65"/>')
    a(f'<circle cx="0" cy="0" r="{fmt(KNOB_R)}" fill="url(#knobRim)" stroke="#ffd2bb" stroke-opacity="0.45" stroke-width="0.02"/>')
    a(f'<circle cx="0" cy="0" r="{fmt(KNOB_R-0.045)}" fill="url(#knobFace)"/>')
    # knurling
    a(f'<circle cx="0" cy="0" r="{fmt(KNOB_R-0.075)}" fill="none" stroke="#ffffff" stroke-opacity="0.35" '
      f'stroke-width="0.05" stroke-dasharray="0.035 0.05"/>')
    # indicator notch at the top (slightly turned)
    a('<g transform="rotate(-24)">'
      f'<rect x="-0.028" y="{fmt(-KNOB_R+0.075)}" width="0.056" height="0.2" rx="0.028" fill="#1b212b"/></g>')
    # rotation arrows on the knob face
    def arc_arrow(a0, a1, r=0.40):
        pts = []
        n = 18
        for i in range(n + 1):
            ang = math.radians(a0 + (a1 - a0) * i / n)
            pts.append((r * math.cos(ang), r * math.sin(ang)))
        dpath = "M " + " L ".join(f"{px:.3f} {py:.3f}" for px, py in pts)
        # arrowhead at the end, tangent direction
        ex, ey = pts[-1]
        dirsign = 1 if a1 > a0 else -1
        tang = math.radians(a1 + 90 * dirsign)
        tx_, ty_ = math.cos(tang), math.sin(tang)
        nx_, ny_ = -ty_, tx_
        hl, hw = 0.105, 0.062
        p1 = (ex - tx_ * hl + nx_ * hw, ey - ty_ * hl + ny_ * hw)
        p2 = (ex - tx_ * hl - nx_ * hw, ey - ty_ * hl - ny_ * hw)
        head = f"M {ex:.3f} {ey:.3f} L {p1[0]:.3f} {p1[1]:.3f} L {p2[0]:.3f} {p2[1]:.3f} Z"
        return dpath, head
    d1, h1 = arc_arrow(205, 340)      # top arc, clockwise to the right
    d2, h2 = arc_arrow(25, 160)       # bottom arc, clockwise to the left
    a(f'<path d="{d1}" fill="none" stroke="#222a35" stroke-opacity="0.8" stroke-width="0.035" stroke-linecap="round"/>')
    a(f'<path d="{h1}" fill="#222a35" fill-opacity="0.8"/>')
    a(f'<path d="{d2}" fill="none" stroke="#222a35" stroke-opacity="0.8" stroke-width="0.035" stroke-linecap="round"/>')
    a(f'<path d="{h2}" fill="#222a35" fill-opacity="0.8"/>')
    a('<text x="0" y="-0.09" font-size="0.092" font-weight="700" fill="#232b37" text-anchor="middle">scroll</text>')
    a('<text x="0" y="0.045" font-size="0.12" font-weight="800" fill="#11151c" text-anchor="middle">MUTE</text>')
    a('<text x="0" y="0.16" font-size="0.072" font-weight="600" fill="#333c49" text-anchor="middle">press</text>')
    a("</g>")

    a("</g>")  # keyboard group

    # ---- bottom panel: what changed
    px, pw, ph = 120, 2320, 300
    py = H - 38 - ph  # sits just above the footer line
    a(f'<rect x="{px}" y="{py}" width="{pw}" height="{ph}" rx="26" fill="#10141b" stroke="#263040" stroke-width="2"/>')
    a(f'<text x="{px+44}" y="{py+40}" font-size="18" font-weight="700" letter-spacing="2.6" fill="#d97757">'
      f'WHAT THE PROFILE CHANGES</text>')
    a(f'<text x="{px+pw-44}" y="{py+40}" font-size="18" font-weight="600" letter-spacing="1.6" fill="#7f8b9e" '
      f'text-anchor="end">apply = {len(writes)} writes, each read back</text>')
    col_x = [px + 44, px + 1200]
    row_y = [py + 88, py + 142, py + 196]
    for i, (chip, title, desc) in enumerate(CHANGES):
        cx0 = col_x[i // 3]
        cy0 = row_y[i % 3]
        cwid = max(74, 30 + len(chip) * 15)
        if chip == "Knob":
            cwid = 88
        a(f'<rect x="{cx0}" y="{cy0-27}" width="{cwid}" height="40" rx="10" fill="url(#capR)" stroke="#ffd2bb" stroke-opacity="0.45" stroke-width="1.5"/>')
        a(f'<text x="{cx0+cwid/2}" y="{cy0+0.5}" font-size="20" font-weight="800" fill="#1c0d07" '
          f'text-anchor="middle" dominant-baseline="central">{esc(chip)}</text>')
        a(f'<text x="{cx0+cwid+22}" y="{cy0-1}" font-size="23" font-weight="700" fill="#eef1f6">{esc(title)}</text>')
        a(f'<text x="{cx0+cwid+22}" y="{cy0+23}" font-size="18" font-weight="500" fill="#93a0b4">{esc(desc)}</text>')
    a(f'<line x1="{px+44}" y1="{py+232}" x2="{px+pw-44}" y2="{py+232}" stroke="#222b39" stroke-width="2"/>')
    a(f'<text x="{px+44}" y="{py+265}" font-size="18.5" font-weight="500" fill="#7fc9d4">'
      f'<tspan font-weight="700" fill="#6fd3e0">Fn layer (teal)</tspan>  F1\u2013F12 on the number row \u00b7 '
      f'Forward Delete on Backspace \u00b7 side-light mode and brightness + / \u2212 on the knob column \u00b7 '
      f'Volume on the knob</text>')

    # footer
    a(f'<text x="120" y="{H-14}" font-size="16.5" font-weight="500" fill="#5f6b7d">'
      f'AKS068 Pro \u00b7 VIA v9 over raw HID (0x320F:0x5055) \u00b7 source: keymaps/mac-claude.json + profile-mac-claude.json '
      f'\u00b7 drawn with layout/render_layout.py</text>')
    a("</svg>")
    return "\n".join(o)


def rasterise(svg_path, png_path):
    chrome = None
    for cand in ("chrome", "google-chrome", "chromium", "msedge"):
        found = shutil.which(cand)
        if found:
            chrome = found
            break
    if not chrome:
        for cand in (r"C:\Program Files\Google\Chrome\Application\chrome.exe",
                     r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
                     r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
                     r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
                     "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"):
            if os.path.exists(cand):
                chrome = cand
                break
    if not chrome:
        sys.exit("Chrome/Edge not found; open the SVG in a browser instead, or pass --no-png")
    svg = open(svg_path, encoding="utf-8").read()
    html_doc = ("<!doctype html><html><head><meta charset='utf-8'><style>html,body{margin:0;padding:0;"
                f"background:#0b0e14;overflow:hidden}}svg{{display:block}}</style></head><body>{svg}</body></html>")
    with tempfile.TemporaryDirectory() as td:
        hp = os.path.join(td, "layout.html")
        open(hp, "w", encoding="utf-8").write(html_doc)
        cmd = [chrome, "--headless=new", "--disable-gpu", "--hide-scrollbars",
               f"--window-size={W},{H}", "--force-device-scale-factor=1",
               f"--screenshot={os.path.abspath(png_path)}", "file:///" + hp.replace("\\", "/")]
        subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=120)


def main():
    ap = argparse.ArgumentParser(description="Render the AKS068 Pro remap layout as SVG/PNG.")
    ap.add_argument("--out", default=DEFAULT_SVG, help="output SVG path")
    ap.add_argument("--png", nargs="?", const=DEFAULT_PNG, default=None,
                    help="also rasterise a PNG (optional path; needs Chrome or Edge)")
    ap.add_argument("--no-png", action="store_true", help=argparse.SUPPRESS)
    args = ap.parse_args()
    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    svg = build()
    open(args.out, "w", encoding="utf-8", newline="\n").write(svg)
    print("wrote", args.out, f"({len(svg)} bytes)")
    if args.png and not args.no_png:
        os.makedirs(os.path.dirname(os.path.abspath(args.png)), exist_ok=True)
        rasterise(args.out, args.png)
        print("wrote", args.png)


if __name__ == "__main__":
    main()
