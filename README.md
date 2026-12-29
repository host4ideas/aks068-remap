# AJAZZ AKS068: a Mac + Claude profile, written straight to the keyboard

![AJAZZ AKS068 Pro with the mac-claude remap applied](assets/aks068-pro-mac-claude.png)

*Virtual image of the AJAZZ AKS068 Pro with the remapped keys: coral keys are changed by the profile, teal legends are the Fn layer, and the knob shows its new job (scroll, Mute on press, Volume with Fn). Vector version: [`assets/aks068-pro-mac-claude.svg`](assets/aks068-pro-mac-claude.svg).*

The AJAZZ AKS068 (68-key, knob, "VIA/QMK programmable") ships with AJAZZ's own firmware that only *emulates* part of the VIA protocol. The VIA app can't load it on macOS. This repo is a small Python tool that talks to the keyboard directly, plus the profile we built with it: Mac modifier order, a knob that scrolls, and three keys set up for chatting with Claude (dictate, send, line break).

Everything is stored on the keyboard itself. No driver or background app is needed once it's written.

## The profile

| Control | Does | With Fn held |
|---|---|---|
| Bottom-left modifiers | Ctrl · Option · Cmd (Mac order) | |
| Right of the spacebar | Cmd · Fn · Ctrl | |
| Knob turn | Scroll | Volume |
| Knob press | Mute | |
| Number row | Numbers | F1–F12 |
| Backspace | Backspace | Forward Delete |
| Knob column, top | Delete | Side-light mode |
| Knob column, middle | **F18**, set as Claude Desktop's Quick Write (hold-to-dictate) key | Side-light brightness + |
| Knob column, bottom | **Enter** (send) | Side-light brightness − |
| Main Enter | **Shift+Enter** (line break, so you can't send by accident) | |

Lighting stays stock: Fn + `\` cycles effects, Fn + arrows for brightness/hue, Fn + `;` `'` `[` `]` for saturation and speed, Fn + X / Z for backlight / side light on-off, Fn + V B N M , . for side-light speed, saturation and hue.

Note: the main Enter sends Shift+Enter everywhere, so in a spreadsheet it moves up a cell. Use the knob-column Enter there.

## Use it

```sh
python3 -m pip install hidapi
python3 aks068.py backup my-stock.json          # always first
python3 aks068.py apply profile-mac-claude.json # 11 writes, each read back
python3 aks068.py restore my-stock.json         # undo
```

Then in Claude Desktop: Settings → Desktop app → Quick write → set the hold key to F18.

`keymaps/stock.json` is the factory keymap (all 4 layers) and `keymaps/mac-claude.json` is the result, both as `layer → row → col` keycodes.

## The virtual keyboard image

`assets/aks068-pro-mac-claude.png` (2560×1440) and `assets/aks068-pro-mac-claude.svg` are drawn by [`layout/render_layout.py`](layout/render_layout.py):

```sh
python3 layout/render_layout.py            # rewrites the SVG (standard library only)
python3 layout/render_layout.py --png      # also rasterises the PNG (needs Chrome or Edge)
```

The script reads the keycap geometry from [`layout/AKS068-via-24g.json`](layout/AKS068-via-24g.json), the Pro / 2.4G VIA definition from [xero/aks068-via](https://github.com/xero/aks068-via) (CC0), and cross-checks its highlighted keys against `profile-mac-claude.json`, so the picture can't drift from the profile: six remapped keys on layer 0 (main Enter, the PgUp and PgDn keys, and the three modifiers) plus the knob.

## AKS068 Pro notes

The profile was written on a wired AKS068, but the same `apply` works on the **AKS068 Pro** (tri-mode, `0x320F:0x5055` over USB): the PgUp/PgDn keys and the modifiers are at the same matrix slots (`3,14`, `3,15`, `5,1`, `5,2`, `5,9`), so the table above is what you get on the Pro as well.

Extra files from the Pro working folder:

- `keymaps/stock-pro.json` — 4-layer backup read from an AKS068 Pro before remapping. Compared with the wired `stock.json` it differs in a few places: layer 0 has Home/End on the PgUp/PgDn slots (`3,14`/`3,15`), Right Ctrl on `5,9` and `0x59` on `5,12`; layer 1 carries the Pro's side-light keycodes.
- `keymaps/after-altgr.json` — an intermediate Pro dump from the same session: identical to `stock-pro.json` except layer 0 `r5c12` = `0x0064` (an AltGr / non-US-backslash experiment).
- `tools/list_hid.py` — lists the AJAZZ raw-HID interfaces (PID, usage page, product string).
- `tools/keytest.py` — tiny Tk window that prints what a key press sends (keycode, keysym, char, shift state).

On the Pro the right-hand keys sit in different matrix columns than in the wired VIA JSON: PgDn is `3,15` (drawn in the fourth row), Right Shift `4,13`, ↑ `4,14`, Right Ctrl `5,12`, ← ↓ → `5,13`–`5,15`, the second spacebar `5,7`. That is why the diagram is drawn from the 24G definition — and why the profile's `3,14` / `3,15` writes land on the keys labelled PgUp and PgDn.

## What we found about this firmware

Tested on the wired AKS068, USB `0x320F:0x5055`, raw HID usage page `0xFF60`, which reports VIA protocol v9 with 4 layers of 8×16.

| | Result |
|---|---|
| `0x12` get keymap buffer | works, so use it for all reads |
| `0x05` set one keycode | works and persists, so use it for all writes |
| `0x04` get one keycode | returns stale replies |
| `0x13` set buffer | silently ignored |
| `0x0D` macro buffer size | unsupported, which is what makes the VIA app loop "loading device failed" |
| Modified keycodes, e.g. `LSFT(KC_ENT)` = `0x0228` | work |
| Mouse wheel `0xF9` / `0xFA` (old QMK) | work, which is how the knob scrolls |
| Layer toggles `TG(n)`, old `0x530n` or new `0x526n` | do nothing, so there are no tap toggles in firmware |
| Fn and Right Ctrl keys | hard-wired; remapping their slots has no effect |
| Layers | 0 = Windows base (boot default), 1 = Fn, 2–3 = Mac-mode copies (left stock) |
| AJAZZ custom codes `0x5F8x` | lighting controls on the Fn layer; `0x5F10` is Fn |

macOS swallows F14 and F15 as brightness keys, so use F13 or F16–F19 as test markers or custom keys.

For tap-to-toggle behaviour (F-row lock, knob mode switch), the firmware can't do it; a per-device Karabiner-Elements rule is the way.

## Credit

Built in one sitting on 2026-12-25 by Phil Nacionales ([Secret Menu](https://secretme.nu)) working with Claude. Community VIA definitions that helped map the matrix: [xero/aks068-via](https://github.com/xero/aks068-via) and [vzhny/aks068-via](https://github.com/vzhny/aks068-via).

Upstream repository: [secretme-nu/aks068-mac-profile](https://github.com/secretme-nu/aks068-mac-profile). This copy adds the AKS068 Pro backups, the small helper scripts and the virtual keyboard image; the keycap geometry in `layout/AKS068-via-24g.json` is xero's CC0 VIA definition.

Use at your own risk; always back up first. MIT licensed (see [`LICENSE`](LICENSE)).
