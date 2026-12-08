"""Le remappage lui-même, sans aucun accès au matériel (donc testable partout)."""

from __future__ import annotations

from typing import Callable, Protocol

from evdev import ecodes as e

from .model import (
    KEY_INPUTS, NONE, PAD_DIAGONALS, PAD_INPUTS, TOKENS, WHEELS, Config, parse_shift,
)

# Les deux flèches d'une diagonale n'arrivent pas exactement ensemble. Quand une
# diagonale a sa propre action, on attend ce court délai avant de trancher.
PAD_DELAY = 0.03


class Output(Protocol):
    def key(self, code: int, down: bool) -> None: ...
    def wheel(self, notches: int) -> None: ...
    def move(self, code: int, value: int) -> None: ...


class Engine:
    def __init__(self, config: Config, out: Output,
                 on_pick: Callable[[str], None] = lambda ident: None):
        self.config = config
        self.out = out
        self.on_pick = on_pick
        self.editing = False
        self.deadline: float | None = None

        self._active: dict[str, str | None] = {}
        self._count: dict[int, int] = {}
        self._held: list[tuple[str, int]] = []
        self._locked = 1
        self._pad_dirs: set[str] = set()
        self._pad_active: set[str] = set()
        self._pad_peak: set[str] = set()

    # -- état ---------------------------------------------------------------

    @property
    def layer(self) -> int:
        return self._held[-1][1] if self._held else self._locked

    def set_config(self, config: Config) -> None:
        self.release_all()
        self._locked = 1
        self.config = config

    def set_editing(self, on: bool) -> None:
        """Pendant l'édition, le Tartarus désigne des touches au lieu de taper."""
        if on != self.editing:
            self.release_all()
            self.editing = on

    def release_all(self) -> None:
        for code, count in list(self._count.items()):
            if count:
                self.out.key(code, False)
        self._count.clear()
        self._active.clear()
        self._held.clear()
        self._pad_dirs.clear()
        self._pad_active.clear()
        self._pad_peak.clear()
        self.deadline = None

    # -- entrée -------------------------------------------------------------

    def handle(self, kind: int, code: int, value: int, now: float) -> None:
        if kind == e.EV_KEY:
            if code in PAD_INPUTS:
                self._pad_event(PAD_INPUTS[code], value, now)
            elif code in KEY_INPUTS:
                ident = KEY_INPUTS[code]
                if value == 1:
                    self._press(ident)
                elif value == 0:
                    self._release(ident)
                else:
                    self._repeat(ident)
            elif value != 2 and not self.editing:
                self._down_up(code, value == 1)
        elif kind == e.EV_REL:
            if code == e.REL_WHEEL:
                ident = "wheel_up" if value > 0 else "wheel_down"
                for _ in range(1 if self.editing else abs(value)):
                    self._press(ident)
                    self._release(ident)
            elif code != e.REL_WHEEL_HI_RES and not self.editing:
                # REL_WHEEL_HI_RES répète REL_WHEEL, la sortie le recrée.
                self.out.move(code, value)

    def tick(self, now: float) -> None:
        if self.deadline is not None and now >= self.deadline:
            self.deadline = None
            self._pad_apply(self._pad_wanted())

    # -- touches ------------------------------------------------------------

    def _press(self, ident: str) -> None:
        if ident in self._active:
            return
        if self.editing:
            self.on_pick(ident)
            return
        shift = parse_shift(self.config.shifts.get(ident))
        if shift:
            layer, mode = shift
            self._active[ident] = None
            if mode == "hold":
                self._held.append((ident, layer))
            else:
                self._locked = 1 if self._locked == layer else layer
            return
        # L'action est retenue jusqu'au relâchement : changer de layer avec une
        # touche enfoncée ne la laisse jamais coincée.
        action = self.config.action(self.layer, ident)
        self._active[ident] = action
        self._play(action, True)

    def _release(self, ident: str) -> None:
        self._held = [h for h in self._held if h[0] != ident]
        self._play(self._active.pop(ident, None), False)

    def _repeat(self, ident: str) -> None:
        # Le système répète déjà les touches. Seul le défilement est à relancer.
        action = self._active.get(ident)
        if action in WHEELS:
            self.out.wheel(WHEELS[action])

    def _play(self, action: str | None, down: bool) -> None:
        if action is None or action == NONE:
            return
        if action in WHEELS:
            if down:
                self.out.wheel(WHEELS[action])
            return
        codes = [TOKENS[token] for token in action.split("+")]
        for code in codes if down else reversed(codes):
            self._down_up(code, down)

    def _down_up(self, code: int, down: bool) -> None:
        # Deux touches physiques peuvent actionner la même sortie : elle n'est
        # relâchée qu'avec la dernière.
        count = self._count.get(code, 0)
        if down:
            self._count[code] = count + 1
            if count == 0:
                self.out.key(code, True)
        elif count:
            self._count[code] = count - 1
            if count == 1:
                self.out.key(code, False)

    # -- croix --------------------------------------------------------------

    def _diagonal_used(self, ident: str) -> bool:
        return (self.editing or ident in self.config.shifts
                or self.config.action(self.layer, ident) is not None)

    def _pad_wanted(self) -> set[str]:
        diagonal = PAD_DIAGONALS.get(frozenset(self._pad_dirs))
        if diagonal and self._diagonal_used(diagonal):
            return {diagonal}
        return set(self._pad_dirs)

    def _pad_event(self, direction: str, value: int, now: float) -> None:
        if value == 2:
            for ident in self._pad_active:
                self._repeat(ident)
            return
        if value == 1:
            self._pad_dirs.add(direction)
        else:
            self._pad_dirs.discard(direction)

        wanted = self._pad_wanted()
        if not wanted:
            if self.deadline is not None and not self._pad_active:
                # Coup de pouce plus bref que le délai : il compte quand même.
                self._pad_apply(self._pad_peak)
            self.deadline = None
            self._pad_apply(set())
            return

        waits = self._pad_active & set(PAD_DIAGONALS.values()) or any(
            self._diagonal_used(ident)
            for pair, ident in PAD_DIAGONALS.items() if pair & self._pad_dirs
        )
        if not waits:
            self.deadline = None
            self._pad_apply(wanted)
            return
        if self.deadline is None:
            self.deadline = now + PAD_DELAY
            self._pad_peak = wanted
        elif value == 1:
            self._pad_peak = wanted

    def _pad_apply(self, wanted: set[str]) -> None:
        before = self._pad_active
        self._pad_active = set(wanted)
        for ident in before - wanted:
            self._release(ident)
        for ident in sorted(wanted - before):
            # En édition, quitter une diagonale ne désigne pas la direction restante.
            if self.editing and before and ident not in PAD_DIAGONALS.values():
                continue
            self._press(ident)
