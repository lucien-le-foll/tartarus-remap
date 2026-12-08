import asyncio
import errno
import json
import os
from collections import namedtuple

import pytest
from evdev import ecodes as e

from tartarus_remap import daemon as module
from tartarus_remap.model import Config, save_config

Event = namedtuple("Event", "type code value")


class FakeDevice:
    def __init__(self, caps, grab_error=None):
        self.caps, self.grab_error = caps, grab_error
        self.fd, self.writer = os.pipe()
        self.queue, self.grabbed, self.closed, self.gone = [], False, False, False
        self.active = []

    def capabilities(self):
        return self.caps

    def active_keys(self):
        return self.active

    def grab(self):
        if self.grab_error:
            raise OSError(self.grab_error, "")
        self.grabbed = True

    def send(self, *events):
        self.queue += [Event(*ev) for ev in events]
        os.write(self.writer, b"x")

    def read(self):
        os.read(self.fd, 100)
        if self.gone:
            raise OSError(errno.ENODEV, "")
        queue, self.queue = self.queue, []
        return queue

    def close(self):
        self.closed = True


class FakeOutput:
    def __init__(self):
        self.log, self.closed = [], False

    def key(self, code, down):
        self.log.append((code, down))

    def wheel(self, notches):
        self.log.append(("wheel", notches))

    def move(self, code, value):
        pass

    def close(self):
        self.closed = True


KEYS = {e.EV_KEY: [e.KEY_W, e.KEY_UP]}


@pytest.fixture(autouse=True)
def dirs(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    monkeypatch.setenv("XDG_RUNTIME_DIR", str(tmp_path))
    monkeypatch.setattr(module, "SCAN_SECONDS", 0.02)


def run(test, devices, output=None):
    async def wrapper():
        out = output or FakeOutput()

        def opened(path):
            device = devices[path]
            if isinstance(device, Exception):
                raise device
            return device

        def open_output():
            if isinstance(out, Exception):
                raise out
            return out
        daemon = module.Daemon(opened, open_output, lambda: sorted(devices))
        stop = asyncio.Event()
        task = asyncio.create_task(daemon.run(stop))
        await asyncio.sleep(0.05)
        try:
            await test(daemon, out)
        finally:
            stop.set()
            await task
        return daemon, out
    return asyncio.run(wrapper())


async def connect():
    reader, writer = await asyncio.open_unix_connection(str(module.socket_path()))

    async def receive():
        return json.loads(await asyncio.wait_for(reader.readline(), 1))

    def send(**data):
        writer.write(json.dumps(data).encode() + b"\n")
    return receive, send, writer


def test_remappe_recharge_et_rend_la_main():
    device = FakeDevice(KEYS)

    async def test(daemon, out):
        assert device.grabbed and daemon.state == "ok"
        receive, send, _ = await connect()
        assert (await receive())["device"] == "ok"
        config = Config()
        config.assign(1, "08", "KEY_F5")
        save_config(config)
        send(cmd="reload")
        assert (await receive())["config_error"] is None
        device.send((e.EV_KEY, e.KEY_W, 1), (e.EV_SYN, 0, 0))
        await asyncio.sleep(0.02)
        assert out.log == [(e.KEY_F5, True)]
        # Réglages cassés : on continue avec les derniers valides.
        module.load_config.__globals__["config_path"]().write_text("{")
        send(cmd="reload")
        assert (await receive())["config_error"]
        assert daemon.config.layers[1] == {"08": "KEY_F5"}
    _, out = run(test, {"/dev/a": device})
    assert out.log == [(e.KEY_F5, True), (e.KEY_F5, False)]
    assert device.closed and out.closed and not module.socket_path().exists()


def test_edition_se_termine_si_l_app_disparait():
    device = FakeDevice(KEYS)

    async def test(daemon, out):
        receive, send, writer = await connect()
        await receive()
        send(cmd="edit", on=True)
        await asyncio.sleep(0.02)
        device.send((e.EV_KEY, e.KEY_W, 1), (e.EV_KEY, e.KEY_W, 0))
        assert await receive() == {"type": "pick", "id": "08"}
        device.send((e.EV_KEY, e.KEY_UP, 1))
        assert await receive() == {"type": "pick", "id": "pad_n"}
        device.send((e.EV_KEY, e.KEY_UP, 0))
        assert out.log == []
        writer.close()
        await asyncio.sleep(0.03)
        device.send((e.EV_KEY, e.KEY_W, 1))
        await asyncio.sleep(0.02)
        assert out.log == [(e.KEY_W, True)]
    run(test, {"/dev/a": device})


def test_debranchement_puis_rebranchement():
    first = FakeDevice(KEYS)
    devices = {"/dev/a": first}

    async def test(daemon, out):
        first.send((e.EV_KEY, e.KEY_W, 1))
        await asyncio.sleep(0.01)
        del devices["/dev/a"]
        first.gone = True
        first.send()
        await asyncio.sleep(0.05)
        assert daemon.state == "absent" and first.closed
        assert out.log == [(e.KEY_W, True), (e.KEY_W, False)]
        devices["/dev/a"] = second = FakeDevice(KEYS)
        await asyncio.sleep(0.05)
        assert daemon.state == "ok" and second.grabbed
    run(test, devices)


@pytest.mark.parametrize("device, state", [
    (PermissionError(), "denied"), (FakeDevice(KEYS, errno.EBUSY), "busy"),
])
def test_etats_de_blocage(device, state):
    async def test(daemon, out):
        assert daemon.state == state
    run(test, {"/dev/a": device})


def test_sans_uinput_le_tartarus_reste_libre():
    device = FakeDevice(KEYS)

    async def test(daemon, out):
        assert daemon.state == "no_uinput" and not device.grabbed
    run(test, {"/dev/a": device}, PermissionError())


def test_attend_que_les_touches_soient_relachees():
    device = FakeDevice(KEYS)
    device.active = [e.KEY_W]

    async def test(daemon, out):
        assert not device.grabbed
        device.active = []
        await asyncio.sleep(0.05)
        assert device.grabbed
    run(test, {"/dev/a": device})
