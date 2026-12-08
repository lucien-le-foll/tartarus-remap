import json

import pytest
from evdev import ecodes as e

pytest.importorskip("PySide6.QtQuick")

from PySide6.QtGui import QGuiApplication  # noqa: E402

from tartarus_remap.app import Backend, build  # noqa: E402
from tartarus_remap.labels import Labels, system_layout, xkb_labels  # noqa: E402
from tartarus_remap.model import INPUTS, config_path, is_action, load_config, parse_shift  # noqa: E402


@pytest.fixture
def backend(tmp_path, monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    monkeypatch.setenv("XDG_RUNTIME_DIR", str(tmp_path))
    QGuiApplication.instance() or QGuiApplication([])
    return Backend(Labels("us"))


def test_la_fenetre_se_charge(backend):
    warnings = []
    engine = build(QGuiApplication.instance(), backend)
    engine.warnings.connect(warnings.extend)
    window, = engine.rootObjects()
    for ident in INPUTS:
        backend.select(ident)
        QGuiApplication.processEvents()
    assert window.property("choosing") is True
    assert not warnings
    window.close()
    del window, engine


def test_toutes_les_touches_proposees_sont_valides(backend):
    actions = [c["action"] for c in backend.choices]
    assert len(actions) == len(set(actions))
    assert all(is_action(a) or parse_shift(a) for a in actions)


def test_capture_au_clavier(backend):
    backend.select("08")
    key = lambda code: (backend.keyDown(code + 8), backend.keyUp(code + 8))  # noqa: E731
    saved = lambda: load_config().layers[1].get("08")  # noqa: E731
    key(e.KEY_F5)
    assert saved() == "KEY_F5"
    key(e.KEY_LEFTALT)
    assert saved() == "KEY_LEFTALT"
    backend.keyDown(e.KEY_LEFTSHIFT + 8), backend.keyDown(e.KEY_LEFTCTRL + 8)
    key(e.KEY_V)
    backend.keyUp(e.KEY_LEFTCTRL + 8), backend.keyUp(e.KEY_LEFTSHIFT + 8)
    assert saved() == "KEY_LEFTCTRL+KEY_LEFTSHIFT+KEY_V"
    key(e.KEY_ESC)
    assert backend.selected == "" and saved() == "KEY_LEFTCTRL+KEY_LEFTSHIFT+KEY_V"
    key(e.KEY_A)
    assert saved() == "KEY_LEFTCTRL+KEY_LEFTSHIFT+KEY_V"


def test_layers_et_retour_en_arriere(backend):
    backend.layer = 2
    assert backend.view("08")["inherited"]
    backend.select("08")
    backend.assign("KEY_F1")
    assert not backend.view("08")["inherited"]
    backend.layer = 1
    assert backend.view("08")["text"] == "W"
    backend.select("thumb")
    backend.reset()
    assert backend.view("thumb")["text"] == "Alt"
    assert backend.hint(2).startswith("Aucune touche")


def test_un_fichier_illisible_est_mis_de_cote(backend):
    path = config_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("{oups")
    backend.read_config()
    assert "illisibles" in backend.error
    backend.select("08")
    backend.assign("KEY_F5")
    assert backend.error == ""
    assert path.with_suffix(".json.ancien").read_text() == "{oups"
    assert json.loads(path.read_text())["layers"]["1"] == {"08": "KEY_F5"}


def test_disposition_du_clavier(tmp_path):
    etc, home = tmp_path / "etc", tmp_path / "home"
    (etc / "X11/xorg.conf.d").mkdir(parents=True)
    (home / "niri/cfg").mkdir(parents=True)
    assert system_layout(home, etc) == ("us", "")
    (etc / "X11/xorg.conf.d/00-keyboard.conf").write_text(
        'Section "InputClass"\n Option "XkbLayout" "be,us"\n Option "XkbVariant" "oss,"\n')
    (home / "niri/cfg/input.kdl").write_text(
        'input { keyboard { xkb {\n //layout "us" // défaut\n } } }')
    assert system_layout(home, etc) == ("be", "oss")
    (home / "niri/cfg/input.kdl").write_text('input { keyboard { xkb {\n layout "fr"\n } } }')
    assert system_layout(home, etc) == ("fr", "")


@pytest.mark.skipif(not xkb_labels("us"), reason="libxkbcommon absente")
def test_libelles_azerty():
    labels = Labels("fr")
    assert [labels.text(k) for k in ("KEY_Q", "KEY_W", "KEY_1", "KEY_SEMICOLON")] == list("AZ1M")
    assert labels.text("KEY_LEFTCTRL+KEY_W") == "Ctrl+Z"
