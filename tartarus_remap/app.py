"""L'app : la fenêtre QML et ce qui la relie aux réglages et au service."""

from __future__ import annotations

import json
import os
import signal
import sys
from pathlib import Path

from PySide6.QtCore import Property, QObject, QProcess, QTimer, QUrl, Signal, Slot
from PySide6.QtGui import QFontDatabase, QGuiApplication, QIcon
from PySide6.QtNetwork import QLocalSocket
from PySide6.QtQml import QQmlApplicationEngine

from . import __version__
from .labels import Labels
from .model import (
    INPUTS, LAYERS, MODIFIERS, NONE, WHEEL_TURNS, Config, config_path, load_config, name_of,
    parse_shift, save_config, socket_path,
)

HERE = Path(__file__).parent
SERVICE = "tartarus-remap.service"

NAMES = {
    "thumb": "Bouton du pouce",
    "wheel_up": "Molette vers le haut", "wheel_click": "Clic de la molette",
    "wheel_down": "Molette vers le bas",
    "pad_n": "Croix haut", "pad_ne": "Croix haut droite", "pad_e": "Croix droite",
    "pad_se": "Croix bas droite", "pad_s": "Croix bas", "pad_sw": "Croix bas gauche",
    "pad_w": "Croix gauche", "pad_nw": "Croix haut gauche",
}

PROBLEMS = {
    "off": "Le service de remappage est arrêté : tes réglages ne s'appliquent pas.",
    "absent": "Tartarus Pro non détecté. Branche-le, tes réglages sont gardés.",
    "denied": "Accès au Tartarus refusé. Débranche-le puis rebranche-le, ou redémarre.",
    "busy": "Un autre programme utilise déjà le Tartarus, par exemple input-remapper. Ferme-le.",
    "no_uinput": "Le clavier virtuel (uinput) n'est pas accessible. Redémarre l'ordinateur.",
}


def _letters(text: str) -> list[tuple[str, float]]:
    return [(f"KEY_{c}", 1) for c in text]


ROWS: list[list[tuple[str, float]]] = [
    [("KEY_ESC", 1)] + [(f"KEY_F{n}", 14 / 12) for n in range(1, 13)],
    [("KEY_GRAVE", 1), *_letters("1234567890"), ("KEY_MINUS", 1), ("KEY_EQUAL", 1),
     ("KEY_BACKSPACE", 2)],
    [("KEY_TAB", 1.5), *_letters("QWERTYUIOP"), ("KEY_LEFTBRACE", 1), ("KEY_RIGHTBRACE", 1),
     ("KEY_BACKSLASH", 1.5)],
    [("KEY_CAPSLOCK", 1.75), *_letters("ASDFGHJKL"), ("KEY_SEMICOLON", 1),
     ("KEY_APOSTROPHE", 1), ("KEY_ENTER", 2.25)],
    [("KEY_LEFTSHIFT", 1.25), ("KEY_102ND", 1), *_letters("ZXCVBNM"), ("KEY_COMMA", 1),
     ("KEY_DOT", 1), ("KEY_SLASH", 1), ("KEY_RIGHTSHIFT", 2.75)],
    [("KEY_LEFTCTRL", 1.25), ("KEY_LEFTMETA", 1.25), ("KEY_LEFTALT", 1.25), ("KEY_SPACE", 6.25),
     ("KEY_RIGHTALT", 1.5), ("KEY_COMPOSE", 1.5), ("KEY_RIGHTCTRL", 2)],
]
NAVIGATION = [
    ["KEY_SYSRQ", "KEY_SCROLLLOCK", "KEY_PAUSE"], ["KEY_INSERT", "KEY_HOME", "KEY_PAGEUP"],
    ["KEY_DELETE", "KEY_END", "KEY_PAGEDOWN"], [], [None, "KEY_UP", None],
    ["KEY_LEFT", "KEY_DOWN", "KEY_RIGHT"],
]
EXTRAS = [
    ["BTN_LEFT", "BTN_RIGHT"], ["BTN_MIDDLE", "BTN_SIDE"], ["WHEEL_UP", "WHEEL_DOWN"], [],
    ["layer2:hold", "layer3:hold"], ["layer2:lock", "layer3:lock"],
]


def choices(labels: Labels) -> list[dict]:
    """Le clavier de choix : chaque touche avec sa place, en pixels de la maquette."""
    result = []

    def add(action: str, x: float, row: int, width: float) -> None:
        shift = parse_shift(action)
        result.append({
            "action": action, "x": x, "y": row * 43, "w": width, "text": labels.text(action),
            "target": shift[0] if shift else 0, "hold": bool(shift) and shift[1] == "hold",
        })

    for r, row in enumerate(ROWS):
        x = 0.0
        for action, width in row:
            add(action, x * 44, r, width * 44 - 4)
            x += width
    for r, row in enumerate(NAVIGATION):
        for c, action in enumerate(row):
            if action:
                add(action, 680 + c * 44, r, 40)
    for r, row in enumerate(EXTRAS):
        for c, action in enumerate(row):
            add(action, 832 + c * 101, r, 97)
    return result


class Backend(QObject):
    changed = Signal()
    selectionChanged = Signal()
    statusChanged = Signal()

    def __init__(self, labels: Labels | None = None):
        super().__init__()
        self.labels = labels or Labels()
        self._choices = choices(self.labels)
        self._layer = 1
        self._selected = ""
        self._error = ""
        self._service_error = ""
        self._status = "off"
        self._stamp: int | None = None
        self._readable = True
        self._editing = False
        self._mods: list[str] = []
        self._lone_mod: str | None = None
        self.config = Config.initial()
        self.read_config()

        self._buffer = b""
        self.socket = QLocalSocket(self)
        self.socket.connected.connect(self._connected)
        self.socket.disconnected.connect(self._disconnected)
        self.socket.readyRead.connect(self._receive)
        self.retry = QTimer(self, interval=1000)
        self.retry.timeout.connect(self._connect)
        self.retry.start()
        self._connect()

    # -- réglages -----------------------------------------------------------

    def read_config(self) -> None:
        path = config_path()
        stamp = path.stat().st_mtime_ns if path.exists() else None
        if stamp == self._stamp and self._stamp is not None:
            return
        self._stamp = stamp
        try:
            self.config = load_config(path)
            self._readable = True
            self._error = ""
        except (OSError, ValueError) as error:
            self._readable = False
            self._error = f"Réglages illisibles ({error}). L'ancien fichier sera mis de côté."
        self.changed.emit()

    def write_config(self) -> None:
        path = config_path()
        try:
            if not self._readable and path.exists():
                # On ne jette pas un fichier qu'on n'a pas su lire.
                os.replace(path, path.with_suffix(".json.ancien"))
            save_config(self.config, path)
            self._readable = True
            self._stamp = path.stat().st_mtime_ns
            self._error = ""
        except OSError as error:
            self._error = f"Enregistrement impossible : {error.strerror or error}."
        self.changed.emit()
        self._send(cmd="reload")

    # -- ce que la fenêtre affiche --------------------------------------------

    def view(self, ident: str) -> dict:
        shift = parse_shift(self.config.shifts.get(ident))
        action = self.config.shifts[ident] if shift else self.config.action(self._layer, ident)
        text = self.labels.text(action, ident)
        inherited = not shift and self.config.inherited(self._layer, ident)
        spoken = "désactivée" if action == NONE else text
        return {
            "text": text, "target": shift[0] if shift else 0, "inherited": inherited,
            "held": bool(shift) and shift[0] == self._layer,
            "name": f"{self.name(ident)} : {spoken}" + (", repris du layer 1" if inherited else ""),
        }

    @staticmethod
    def name(ident: str) -> str:
        return NAMES.get(ident) or f"Touche {ident}"

    @Property("QVariantMap", notify=changed)
    def views(self) -> dict:
        return {ident: self.view(ident) for ident in INPUTS}

    @Property("QVariantList", constant=True)
    def choices(self) -> list:
        return self._choices

    @Property(int, notify=changed)
    def layer(self) -> int:
        return self._layer

    @layer.setter
    def layer(self, value: int) -> None:
        if value in LAYERS and value != self._layer:
            self._layer = value
            self.changed.emit()

    @Property(str, notify=selectionChanged)
    def selected(self) -> str:
        return self._selected

    @Property(str, notify=changed)
    def error(self) -> str:
        return self._error or self._service_error

    @Property(str, notify=statusChanged)
    def problem(self) -> str:
        return PROBLEMS.get(self._status, "")

    @Property(bool, notify=statusChanged)
    def stopped(self) -> bool:
        return self._status == "off"

    def _current(self) -> str | None:
        ident = self._selected
        return self.config.shifts.get(ident) or self.config.action(self._layer, ident)

    @Slot(str, result=str)
    def currentAction(self, ident: str) -> str:
        return (self._current() or "") if ident else ""

    @Slot(str, result=str)
    def title(self, ident: str) -> str:
        if not ident:
            return ""
        text = "désactivé" if self._current() == NONE else self.view(ident)["text"]
        return f"{self.name(ident)} : {text}"

    @Slot(str, result=bool)
    def canHold(self, ident: str) -> bool:
        return ident not in WHEEL_TURNS

    @Slot(int, result=str)
    def hint(self, layer: int) -> str:
        if layer == 1:
            return "Clique sur une touche pour la changer, ou appuie dessus sur le Tartarus."
        keys = [i for i, v in self.config.shifts.items() if parse_shift(v)[0] == layer]
        if not keys:
            return (f"Aucune touche ne mène au layer {layer}. "
                    "Clique sur une touche pour lui donner ce rôle.")
        hold = parse_shift(self.config.shifts[keys[0]])[1] == "hold"
        how = "actif tant que tu maintiens" if hold else "activé ou quitté avec"
        return (f"Layer {layer}, {how} : {self.name(keys[0]).lower()}. "
                "En gris, ce qui vient du layer 1.")

    # -- actions --------------------------------------------------------------

    @Slot(str)
    def select(self, ident: str) -> None:
        self._mods.clear()
        self._lone_mod = None
        if ident != self._selected and (ident in INPUTS or not ident):
            self._selected = ident
            self.selectionChanged.emit()

    @Slot(str)
    def assign(self, action: str) -> None:
        if self._selected and self.config.assign(self._layer, self._selected, action):
            self.write_config()

    @Slot()
    def disable(self) -> None:
        self.assign(NONE)

    @Slot()
    def reset(self) -> None:
        if self._selected:
            self.config.reset(self._layer, self._selected)
            self.write_config()

    @Slot(int)
    def keyDown(self, scan_code: int) -> None:
        """Touche physique pressée sur le clavier pendant un choix."""
        token = name_of(scan_code - 8)
        if not self._selected or token is None:
            return
        if token == "KEY_ESC" and not self._mods:
            self.select("")
        elif token in MODIFIERS:
            if token not in self._mods:
                self._mods.append(token)
            self._lone_mod = token
        else:
            self._lone_mod = None
            self.assign("+".join([m for m in MODIFIERS if m in self._mods] + [token]))

    @Slot(int)
    def keyUp(self, scan_code: int) -> None:
        token = name_of(scan_code - 8)
        if token in self._mods:
            others = [m for m in MODIFIERS if m in self._mods and m != token]
            self._mods.remove(token)
            if self._lone_mod:
                # Aucune autre touche entre-temps : c'est le modificateur qu'on voulait.
                self._lone_mod = None
                self.assign("+".join([*others, token]))

    # -- service --------------------------------------------------------------

    @Slot(bool)
    def setActive(self, active: bool) -> None:
        """Fenêtre au premier plan : le Tartarus sert à désigner les touches."""
        self._editing = active
        self._mods.clear()
        self._lone_mod = None
        if active:
            self.read_config()
        self._send(cmd="edit", on=active)

    @Slot()
    def startService(self) -> None:
        process = QProcess(self)

        def finished(code: int = 1, *_: object) -> None:
            if code:
                detail = bytes(process.readAllStandardError()).decode(errors="replace").strip()
                self._service_error = "Le service n'a pas démarré. " + (detail.splitlines() or [""])[0]
                self.changed.emit()
            process.deleteLater()
        process.finished.connect(finished)
        process.errorOccurred.connect(
            lambda kind: finished() if kind == QProcess.ProcessError.FailedToStart else None)
        process.start("systemctl", ["--user", "enable", "--now", SERVICE])

    def _connect(self) -> None:
        if self.socket.state() == QLocalSocket.LocalSocketState.UnconnectedState:
            self.socket.connectToServer(str(socket_path()))

    def _connected(self) -> None:
        self._buffer = b""
        self._service_error = ""
        self.changed.emit()
        self._send(cmd="edit", on=self._editing)

    def _disconnected(self) -> None:
        self._set_status("off")

    def _send(self, **data: object) -> None:
        if self.socket.state() == QLocalSocket.LocalSocketState.ConnectedState:
            self.socket.write(json.dumps(data).encode() + b"\n")
            self.socket.flush()

    def _receive(self) -> None:
        self._buffer += bytes(self.socket.readAll())
        *lines, self._buffer = self._buffer.split(b"\n")
        for line in lines:
            data = json.loads(line)
            if data.get("type") == "state":
                self._set_status(data.get("device", "absent"))
            elif data.get("type") == "pick" and self._editing:
                self.select(data.get("id", ""))

    def _set_status(self, status: str) -> None:
        if status != self._status:
            self._status = status
            self.statusChanged.emit()


def title_font() -> str:
    """La police des titres de Pond si elle est là, sinon une serif libre fournie."""
    for path in (HERE / "fonts").glob("*.ttf"):
        QFontDatabase.addApplicationFont(str(path))
    families = QFontDatabase.families()
    return "Pond Gramercy" if "Pond Gramercy" in families else "Newsreader"


def build(app: QGuiApplication, backend: Backend) -> QQmlApplicationEngine:
    engine = QQmlApplicationEngine()
    engine.setInitialProperties({"backend": backend, "serif": title_font()})
    engine.load(QUrl.fromLocalFile(str(HERE / "qml" / "Main.qml")))
    return engine


def main() -> int:
    if "--version" in sys.argv:
        print(__version__)
        return 0
    signal.signal(signal.SIGINT, signal.SIG_DFL)
    app = QGuiApplication(sys.argv)
    app.setApplicationName("tartarus-remap")
    app.setApplicationDisplayName("Tartarus Remap")
    app.setDesktopFileName("tartarus-remap")
    app.setWindowIcon(QIcon.fromTheme("tartarus-remap"))
    backend = Backend()
    engine = build(app, backend)
    if not engine.rootObjects():
        return 1
    code = app.exec()
    # La fenêtre doit disparaître avant les objets Python qu'elle utilise.
    del engine
    return code


if __name__ == "__main__":
    sys.exit(main())
