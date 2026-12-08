"""Ce qui est écrit sur les touches, d'après la disposition du clavier du système."""

from __future__ import annotations

import ctypes
import ctypes.util
import os
import re
from pathlib import Path

from .model import NONE, TOKENS, parse_shift

FIXED = {
    "KEY_ESC": "Échap", "KEY_BACKSPACE": "Retour", "KEY_TAB": "Tab", "KEY_CAPSLOCK": "Verr Maj",
    "KEY_ENTER": "Entrée", "KEY_LEFTSHIFT": "Maj", "KEY_RIGHTSHIFT": "Maj droite",
    "KEY_LEFTCTRL": "Ctrl", "KEY_RIGHTCTRL": "Ctrl droite", "KEY_LEFTMETA": "Super",
    "KEY_RIGHTMETA": "Super droite", "KEY_LEFTALT": "Alt", "KEY_RIGHTALT": "AltGr",
    "KEY_COMPOSE": "Menu", "KEY_SPACE": "Espace", "KEY_SYSRQ": "Impr", "KEY_SCROLLLOCK": "Défil",
    "KEY_PAUSE": "Pause", "KEY_INSERT": "Inser", "KEY_HOME": "Début", "KEY_PAGEUP": "Pg ↑",
    "KEY_DELETE": "Suppr", "KEY_END": "Fin", "KEY_PAGEDOWN": "Pg ↓", "KEY_UP": "↑",
    "KEY_DOWN": "↓", "KEY_LEFT": "←", "KEY_RIGHT": "→", "KEY_NUMLOCK": "Verr Num",
    "KEY_KPENTER": "Num Entrée", "KEY_KPPLUS": "Num +", "KEY_KPMINUS": "Num -",
    "KEY_KPASTERISK": "Num *", "KEY_KPSLASH": "Num /", "KEY_KPDOT": "Num .",
    "KEY_MUTE": "Muet", "KEY_VOLUMEUP": "Son +", "KEY_VOLUMEDOWN": "Son -",
    "KEY_PLAYPAUSE": "Lecture", "KEY_NEXTSONG": "Suivant", "KEY_PREVIOUSSONG": "Précédent",
    "BTN_LEFT": "Clic gauche", "BTN_RIGHT": "Clic droit", "BTN_MIDDLE": "Clic milieu",
    "BTN_SIDE": "Clic retour", "BTN_EXTRA": "Clic avance",
    "WHEEL_UP": "Molette ↑", "WHEEL_DOWN": "Molette ↓",
    **{f"KEY_KP{n}": f"Num {n}" for n in range(10)},
    **{f"KEY_F{n}": f"F{n}" for n in range(1, 25)},
}

DIAGONALS = {"pad_ne": "↗", "pad_se": "↘", "pad_sw": "↙", "pad_nw": "↖"}

# Repli QWERTY si libxkbcommon est absente.
QWERTY = {
    "KEY_GRAVE": "`", "KEY_MINUS": "-", "KEY_EQUAL": "=", "KEY_LEFTBRACE": "[",
    "KEY_RIGHTBRACE": "]", "KEY_BACKSLASH": "\\", "KEY_SEMICOLON": ";", "KEY_APOSTROPHE": "'",
    "KEY_102ND": "<", "KEY_COMMA": ",", "KEY_DOT": ".", "KEY_SLASH": "/",
    **{f"KEY_{c}": c for c in "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789"},
}

DEAD = {
    "dead_circumflex": "^", "dead_diaeresis": "¨", "dead_grave": "`", "dead_acute": "´",
    "dead_tilde": "~", "dead_cedilla": "¸", "dead_caron": "ˇ", "dead_abovering": "°",
}


def system_layout(home: Path | None = None, etc: Path = Path("/etc")) -> tuple[str, str]:
    """Disposition et variante du clavier, dans l'ordre où Niri les cherche."""
    home = home or Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config")
    files = [home / "niri" / "config.kdl", *sorted((home / "niri").glob("*/*.kdl"))]
    for path in files:
        try:
            text = re.sub(r"//[^\n]*", "", path.read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError):
            continue
        block = re.search(r"\bxkb\s*\{([^}]*)\}", text)
        if block and (layout := re.search(r'\blayout\s+"([^"]+)"', block[1])):
            variant = re.search(r'\bvariant\s+"([^"]*)"', block[1])
            return _first(layout[1]), _first(variant[1]) if variant else ""
    try:
        text = (etc / "X11/xorg.conf.d/00-keyboard.conf").read_text(encoding="utf-8")
        options = dict(re.findall(r'Option\s+"Xkb(\w+)"\s+"([^"]*)"', text))
        if options.get("Layout"):
            return _first(options["Layout"]), _first(options.get("Variant", ""))
    except (OSError, UnicodeDecodeError):
        pass
    return "us", ""


def _first(value: str) -> str:
    return value.split(",")[0].strip()


class _RuleNames(ctypes.Structure):
    _fields_ = [(n, ctypes.c_char_p) for n in ("rules", "model", "layout", "variant", "options")]


def xkb_labels(layout: str, variant: str = "") -> dict[str, str]:
    """Le caractère gravé sur chaque touche, demandé à libxkbcommon."""
    library = ctypes.util.find_library("xkbcommon") or "libxkbcommon.so.0"
    try:
        xkb = ctypes.CDLL(library)
    except OSError:
        return {}
    pointer = ctypes.c_void_p
    xkb.xkb_context_new.restype = pointer
    xkb.xkb_keymap_new_from_names.restype = pointer
    xkb.xkb_keymap_new_from_names.argtypes = [pointer, ctypes.POINTER(_RuleNames), ctypes.c_int]
    xkb.xkb_keymap_key_get_syms_by_level.argtypes = [
        pointer, ctypes.c_uint32, ctypes.c_uint32, ctypes.c_uint32,
        ctypes.POINTER(ctypes.POINTER(ctypes.c_uint32))]
    xkb.xkb_keysym_to_utf32.restype = ctypes.c_uint32
    xkb.xkb_keysym_to_utf32.argtypes = [ctypes.c_uint32]
    xkb.xkb_keysym_get_name.argtypes = [ctypes.c_uint32, ctypes.c_char_p, ctypes.c_size_t]
    xkb.xkb_keymap_unref.argtypes = [pointer]
    xkb.xkb_context_unref.argtypes = [pointer]

    context = xkb.xkb_context_new(0)
    if not context:
        return {}
    names = _RuleNames(None, None, layout.encode(), variant.encode(), None)
    keymap = xkb.xkb_keymap_new_from_names(context, ctypes.byref(names), 0)
    if not keymap:
        xkb.xkb_context_unref(context)
        return {}

    def character(code: int, level: int) -> str:
        symbols = ctypes.POINTER(ctypes.c_uint32)()
        # Les codes XKB valent toujours ceux d'evdev plus 8.
        if xkb.xkb_keymap_key_get_syms_by_level(
                keymap, code + 8, 0, level, ctypes.byref(symbols)) != 1:
            return ""
        buffer = ctypes.create_string_buffer(64)
        xkb.xkb_keysym_get_name(symbols[0], buffer, 64)
        if (dead := DEAD.get(buffer.value.decode())):
            return dead
        point = xkb.xkb_keysym_to_utf32(symbols[0])
        text = chr(point) if point > 32 else ""
        return text if text.isprintable() else ""

    result = {}
    for name in QWERTY:
        code = TOKENS[name]
        plain, shifted = character(code, 0), character(code, 1)
        if shifted.isdigit():
            # En AZERTY, la rangée du haut porte des chiffres avec Maj.
            result[name] = shifted
        elif plain:
            upper = plain.upper()
            result[name] = upper if shifted == upper and len(upper) == 1 else plain
    xkb.xkb_keymap_unref(keymap)
    xkb.xkb_context_unref(context)
    return result


class Labels:
    def __init__(self, layout: str | None = None, variant: str = ""):
        if layout is None:
            layout, variant = system_layout()
        self.letters = {**QWERTY, **xkb_labels(layout, variant)}

    def token(self, token: str) -> str:
        return FIXED.get(token) or self.letters.get(token) or _plain(token)

    def text(self, action: str | None, ident: str = "") -> str:
        if action is None:
            return DIAGONALS.get(ident, "")
        if action == NONE:
            return "–"
        shift = parse_shift(action)
        if shift:
            return ("Layer " if shift[1] == "hold" else "Bascule ") + str(shift[0])
        return "+".join(self.token(t) for t in action.split("+"))


def _plain(token: str) -> str:
    return token.split("_", 1)[-1].capitalize()


