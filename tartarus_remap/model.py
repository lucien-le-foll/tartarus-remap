"""Les entrées du Tartarus Pro, les actions possibles et le fichier de réglages."""

from __future__ import annotations

import json
import os
import tempfile
from dataclasses import dataclass, field
from pathlib import Path

from evdev import ecodes as e

USB_VENDOR = 0x1532
USB_PRODUCT = 0x0244

LAYERS = (1, 2, 3)

# Code émis par le matériel -> identifiant de la touche physique.
KEY_INPUTS: dict[int, str] = {
    e.KEY_1: "01", e.KEY_2: "02", e.KEY_3: "03", e.KEY_4: "04", e.KEY_5: "05",
    e.KEY_TAB: "06", e.KEY_Q: "07", e.KEY_W: "08", e.KEY_E: "09", e.KEY_R: "10",
    e.KEY_CAPSLOCK: "11", e.KEY_A: "12", e.KEY_S: "13", e.KEY_D: "14", e.KEY_F: "15",
    e.KEY_LEFTSHIFT: "16", e.KEY_Z: "17", e.KEY_X: "18", e.KEY_C: "19",
    e.KEY_SPACE: "20",
    e.KEY_LEFTALT: "thumb",
    e.BTN_MIDDLE: "wheel_click",
}

# La croix émet quatre flèches. Une diagonale, c'est deux flèches à la fois.
PAD_INPUTS: dict[int, str] = {
    e.KEY_UP: "pad_n", e.KEY_RIGHT: "pad_e", e.KEY_DOWN: "pad_s", e.KEY_LEFT: "pad_w",
}
PAD_DIAGONALS: dict[frozenset[str], str] = {
    frozenset(("pad_n", "pad_e")): "pad_ne",
    frozenset(("pad_s", "pad_e")): "pad_se",
    frozenset(("pad_s", "pad_w")): "pad_sw",
    frozenset(("pad_n", "pad_w")): "pad_nw",
}

WHEEL_TURNS = ("wheel_up", "wheel_down")

NONE = "none"


def _name(code: int) -> str:
    """Nom evdev d'un code, toujours le même quand il a plusieurs alias."""
    names = e.BTN[code] if code in e.BTN else e.KEY[code]
    if isinstance(names, str):
        return names
    if "BTN_LEFT" in names:
        return "BTN_LEFT"
    return next(name for name in names if name != "KEY_MIN_INTERESTING")


DEFAULTS: dict[str, str | None] = {
    **{ident: _name(code) for code, ident in KEY_INPUTS.items()},
    **{ident: _name(code) for code, ident in PAD_INPUTS.items()},
    # None : la diagonale actionne ses deux directions, comme sans remappage.
    **{ident: None for ident in PAD_DIAGONALS.values()},
    "wheel_up": "WHEEL_UP",
    "wheel_down": "WHEEL_DOWN",
}
INPUTS = tuple(DEFAULTS)

MODIFIERS = (
    "KEY_LEFTCTRL", "KEY_RIGHTCTRL", "KEY_LEFTALT", "KEY_RIGHTALT",
    "KEY_LEFTSHIFT", "KEY_RIGHTSHIFT", "KEY_LEFTMETA", "KEY_RIGHTMETA",
)

MOUSE_BUTTONS = ("BTN_LEFT", "BTN_RIGHT", "BTN_MIDDLE", "BTN_SIDE", "BTN_EXTRA")
WHEELS = {"WHEEL_UP": 1, "WHEEL_DOWN": -1}

# Touches de clavier classiques (1 à 248), le reste n'a pas de sens dans Wayland.
KEYBOARD_CODES = tuple(c for c in range(1, 249) if c in e.KEY)

TOKENS: dict[str, int] = {
    **{name: code for name, code in e.ecodes.items()
       if name.startswith("KEY_") and code in KEYBOARD_CODES},
    **{name: e.ecodes[name] for name in MOUSE_BUTTONS},
}


def name_of(code: int) -> str | None:
    return _name(code) if code in KEYBOARD_CODES else None


def is_action(value: object) -> bool:
    """Une action : « none », « WHEEL_UP », « KEY_C » ou « KEY_LEFTCTRL+KEY_C »."""
    if not isinstance(value, str) or not value:
        return False
    if value == NONE or value in WHEELS:
        return True
    *mods, last = value.split("+")
    return all(m in MODIFIERS for m in mods) and len(set(mods)) == len(mods) and last in TOKENS


def parse_shift(value: object) -> tuple[int, str] | None:
    """« layer2:hold » -> (2, "hold")."""
    for layer in LAYERS[1:]:
        for mode in ("hold", "lock"):
            if value == f"layer{layer}:{mode}":
                return layer, mode
    return None


@dataclass
class Config:
    layers: dict[int, dict[str, str]] = field(default_factory=lambda: {n: {} for n in LAYERS})
    shifts: dict[str, str] = field(default_factory=dict)

    @classmethod
    def initial(cls) -> "Config":
        return cls(shifts={"thumb": "layer2:hold", "11": "layer3:hold"})

    @classmethod
    def from_dict(cls, data: object) -> "Config":
        """Lit des réglages en ignorant ce qui n'est pas reconnu."""
        if not isinstance(data, dict):
            raise ValueError("le fichier doit contenir un objet JSON")
        config = cls()
        layers = data.get("layers", {})
        shifts = data.get("shifts", {})
        if not isinstance(layers, dict) or not isinstance(shifts, dict):
            raise ValueError("« layers » et « shifts » doivent être des objets JSON")
        for n in LAYERS:
            entries = layers.get(str(n), {})
            if not isinstance(entries, dict):
                raise ValueError(f"le layer {n} doit être un objet JSON")
            config.layers[n] = {
                i: a for i, a in entries.items() if i in DEFAULTS and is_action(a)
            }
        for ident, value in shifts.items():
            if ident in DEFAULTS and config.can_shift(ident, value):
                config.shifts[ident] = value
        return config

    def to_dict(self) -> dict:
        return {
            "version": 1,
            "shifts": dict(sorted(self.shifts.items())),
            "layers": {str(n): dict(sorted(self.layers[n].items())) for n in LAYERS},
        }

    @staticmethod
    def can_shift(ident: str, value: object) -> bool:
        parsed = parse_shift(value)
        # Un cran de molette ne se maintient pas.
        return parsed is not None and not (parsed[1] == "hold" and ident in WHEEL_TURNS)

    def action(self, layer: int, ident: str) -> str | None:
        own = self.layers[layer].get(ident)
        if own is not None:
            return own
        return self.layers[1].get(ident, DEFAULTS[ident])

    def inherited(self, layer: int, ident: str) -> bool:
        return layer > 1 and ident not in self.layers[layer]

    def assign(self, layer: int, ident: str, value: str) -> bool:
        if ident not in DEFAULTS:
            return False
        if parse_shift(value):
            if not self.can_shift(ident, value):
                return False
            self.shifts[ident] = value
            return True
        if not is_action(value):
            return False
        self.shifts.pop(ident, None)
        self.layers[layer][ident] = value
        return True

    def reset(self, layer: int, ident: str) -> None:
        self.shifts.pop(ident, None)
        self.layers[layer].pop(ident, None)


def config_path() -> Path:
    base = os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config"
    return Path(base) / "tartarus-remap" / "config.json"


def socket_path() -> Path:
    base = os.environ.get("XDG_RUNTIME_DIR") or f"/run/user/{os.getuid()}"
    return Path(base) / "tartarus-remap.sock"


def load_config(path: Path | None = None) -> Config:
    """Réglages enregistrés, ou réglages de départ s'il n'y en a pas encore.

    Lève ValueError si le fichier existe mais n'est pas lisible.
    """
    path = path or config_path()
    try:
        text = path.read_text(encoding="utf-8")
    except FileNotFoundError:
        return Config.initial()
    return Config.from_dict(json.loads(text))


def save_config(config: Config, path: Path | None = None) -> None:
    """Écrit d'un seul coup : le fichier n'est jamais à moitié enregistré."""
    path = path or config_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    handle, temporary = tempfile.mkstemp(dir=path.parent, prefix=".config-")
    try:
        with os.fdopen(handle, "w", encoding="utf-8") as stream:
            json.dump(config.to_dict(), stream, ensure_ascii=False, indent=2)
            stream.write("\n")
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
    except BaseException:
        Path(temporary).unlink(missing_ok=True)
        raise
