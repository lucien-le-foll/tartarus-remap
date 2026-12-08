"""Service : lit le Tartarus, applique le remappage, écrit sur des périphériques virtuels."""

from __future__ import annotations

import asyncio
import errno
import json
import logging
import os
import signal
import socket
import sys
from pathlib import Path

from evdev import InputDevice, UInput, UInputError, ecodes as e

from .engine import Engine
from .model import (
    KEY_INPUTS, KEYBOARD_CODES, MOUSE_BUTTONS, PAD_INPUTS, USB_PRODUCT, USB_VENDOR,
    Config, load_config, socket_path,
)

log = logging.getLogger("tartarus-remap")

SCAN_SECONDS = 1.5
SYSFS_INPUT = Path("/sys/class/input")


def find_nodes() -> list[str]:
    """Chemins /dev/input/eventN du Tartarus, même ceux qu'on n'a pas le droit d'ouvrir."""
    nodes = []
    for entry in SYSFS_INPUT.glob("event*"):
        try:
            # Les copies virtuelles créées par d'autres remappeurs ne comptent pas.
            if "/virtual/" in os.path.realpath(entry):
                continue
            ids = entry / "device" / "id"
            vendor = int((ids / "vendor").read_text(), 16)
            product = int((ids / "product").read_text(), 16)
        except (OSError, ValueError):
            continue
        if (vendor, product) == (USB_VENDOR, USB_PRODUCT):
            nodes.append(f"/dev/input/{entry.name}")
    return sorted(nodes)


class VirtualOutput:
    """Un clavier et une souris virtuels, séparés pour être bien reconnus."""

    def __init__(self) -> None:
        self.keyboard = UInput({e.EV_KEY: list(KEYBOARD_CODES)},
                               name="Tartarus Remap clavier")
        try:
            self.mouse = UInput({
                e.EV_KEY: [e.ecodes[name] for name in MOUSE_BUTTONS],
                e.EV_REL: [e.REL_X, e.REL_Y, e.REL_WHEEL, e.REL_HWHEEL,
                           e.REL_WHEEL_HI_RES, e.REL_HWHEEL_HI_RES],
            }, name="Tartarus Remap souris")
        except BaseException:
            self.keyboard.close()
            raise

    def key(self, code: int, down: bool) -> None:
        device = self.keyboard if code in KEYBOARD_CODES else self.mouse
        device.write(e.EV_KEY, code, int(down))
        device.syn()

    def wheel(self, notches: int) -> None:
        self.mouse.write(e.EV_REL, e.REL_WHEEL, notches)
        self.mouse.write(e.EV_REL, e.REL_WHEEL_HI_RES, notches * 120)
        self.mouse.syn()

    def move(self, code: int, value: int) -> None:
        self.mouse.write(e.EV_REL, code, value)
        self.mouse.syn()

    def close(self) -> None:
        self.keyboard.close()
        self.mouse.close()


class Daemon:
    def __init__(self, open_device=InputDevice, open_output=VirtualOutput, find=find_nodes):
        self.open_device = open_device
        self.open_output = open_output
        self.find = find
        self.loop = asyncio.get_running_loop()
        self.devices: dict[str, InputDevice] = {}
        self.ignored: set[str] = set()
        self.output = None
        self.engine: Engine | None = None
        self.state = "absent"
        self.config_error: str | None = None
        self.config = Config.initial()
        self.clients: dict[asyncio.StreamWriter, bool] = {}
        self.timer: asyncio.TimerHandle | None = None
        self.load()

    # -- réglages -----------------------------------------------------------

    def load(self) -> None:
        try:
            self.config = load_config()
            self.config_error = None
        except (OSError, ValueError) as error:
            # On garde les derniers réglages valides.
            self.config_error = str(error)
            log.error("Réglages illisibles : %s", error)
        if self.engine:
            self.engine.set_config(self.config)
            self.schedule()

    # -- matériel -----------------------------------------------------------

    def scan(self) -> None:
        nodes = self.find()
        self.ignored &= set(nodes)
        for path in set(self.devices) - set(nodes):
            self.drop(path)
        state = "ok" if self.devices else "absent"

        if nodes and not self.output:
            try:
                self.output = self.open_output()
                self.engine = Engine(self.config, self.output, self.send_pick)
                self.engine.set_editing(any(self.clients.values()))
            except (UInputError, OSError) as error:
                # Sans sortie, on ne touche pas au Tartarus : il garde son
                # fonctionnement d'origine au lieu de devenir muet.
                log.debug("uinput indisponible : %s", error)
                self.set_state("no_uinput")
                return

        for path in nodes:
            if path in self.devices or path in self.ignored:
                continue
            problem = self.attach(path)
            if problem:
                state = problem
            elif path in self.devices and state == "absent":
                state = "ok"
        self.set_state(state)

    def attach(self, path: str) -> str | None:
        try:
            device = self.open_device(path)
        except PermissionError:
            return "denied"
        except OSError:
            return None
        try:
            caps = device.capabilities()
            useful = (set(caps.get(e.EV_KEY, ())) & (set(KEY_INPUTS) | set(PAD_INPUTS))
                      or e.REL_WHEEL in caps.get(e.EV_REL, ()))
            if not useful:
                self.ignored.add(path)
                device.close()
                return None
            if device.active_keys():
                # Prendre la main pendant un appui laisserait la touche coincée.
                device.close()
                return None
            device.grab()
        except OSError as error:
            device.close()
            return "busy" if error.errno == errno.EBUSY else None
        self.devices[path] = device
        self.loop.add_reader(device.fd, self.read, path)
        log.info("Tartarus pris en charge : %s", path)
        return None

    def drop(self, path: str) -> None:
        device = self.devices.pop(path)
        self.loop.remove_reader(device.fd)
        try:
            device.close()
        except OSError:
            pass
        if self.engine:
            self.engine.release_all()
            self.schedule()
        log.info("Tartarus débranché : %s", path)

    def read(self, path: str) -> None:
        device = self.devices.get(path)
        if not device:
            return
        try:
            for event in device.read():
                if event.type == e.EV_SYN:
                    if event.code == e.SYN_DROPPED:
                        self.engine.release_all()
                else:
                    self.engine.handle(event.type, event.code, event.value, self.loop.time())
        except BlockingIOError:
            pass
        except OSError:
            self.drop(path)
            self.set_state("ok" if self.devices else "absent")
        self.schedule()

    def schedule(self) -> None:
        if self.timer:
            self.timer.cancel()
            self.timer = None
        if self.engine and self.engine.deadline is not None:
            self.timer = self.loop.call_at(self.engine.deadline, self.tick)

    def tick(self) -> None:
        self.timer = None
        self.engine.tick(self.loop.time())
        self.schedule()

    # -- dialogue avec l'app --------------------------------------------------

    def set_state(self, state: str) -> None:
        if state != self.state:
            self.state = state
            log.info("État : %s", state)
            self.broadcast()

    def message(self) -> dict:
        return {"type": "state", "device": self.state, "config_error": self.config_error}

    def send_pick(self, ident: str) -> None:
        for writer, editing in self.clients.items():
            if editing:
                self.send(writer, {"type": "pick", "id": ident})

    def broadcast(self) -> None:
        for writer in self.clients:
            self.send(writer, self.message())

    @staticmethod
    def send(writer: asyncio.StreamWriter, data: dict) -> None:
        if not writer.is_closing():
            writer.write(json.dumps(data).encode() + b"\n")

    def update_editing(self) -> None:
        if self.engine:
            self.engine.set_editing(any(self.clients.values()))
            self.schedule()

    async def client(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        self.clients[writer] = False
        self.send(writer, self.message())
        try:
            while line := await reader.readline():
                try:
                    data = json.loads(line)
                    command = data.get("cmd")
                except (ValueError, AttributeError):
                    continue
                if command == "reload":
                    self.load()
                    self.broadcast()
                elif command == "edit":
                    self.clients[writer] = bool(data.get("on"))
                    self.update_editing()
        except (ConnectionError, ValueError):
            pass
        finally:
            # Si l'app se ferme ou plante, le Tartarus se remet à taper.
            self.clients.pop(writer, None)
            self.update_editing()
            writer.close()

    # -- vie du service -------------------------------------------------------

    async def run(self, stop: asyncio.Event) -> None:
        path = socket_path()
        if already_running(path):
            raise SystemExit("Le service tourne déjà.")
        path.unlink(missing_ok=True)
        server = await asyncio.start_unix_server(self.client, path=str(path))
        os.chmod(path, 0o600)
        try:
            while not stop.is_set():
                self.scan()
                try:
                    await asyncio.wait_for(stop.wait(), SCAN_SECONDS)
                except TimeoutError:
                    pass
        finally:
            server.close()
            path.unlink(missing_ok=True)
            for device in list(self.devices):
                self.drop(device)
            if self.output:
                self.output.close()


def already_running(path: Path) -> bool:
    with socket.socket(socket.AF_UNIX) as probe:
        try:
            probe.connect(str(path))
            return True
        except OSError:
            return False


async def _main() -> None:
    stop = asyncio.Event()
    daemon = Daemon()
    loop = asyncio.get_running_loop()
    for number in (signal.SIGTERM, signal.SIGINT):
        loop.add_signal_handler(number, stop.set)
    loop.add_signal_handler(signal.SIGHUP, daemon.load)
    await daemon.run(stop)


def main() -> None:
    level = logging.DEBUG if "--debug" in sys.argv else logging.INFO
    logging.basicConfig(level=level, format="%(message)s")
    asyncio.run(_main())


if __name__ == "__main__":
    main()
