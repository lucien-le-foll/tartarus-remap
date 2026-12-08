import json

import pytest
from evdev import ecodes as e

from tartarus_remap.engine import PAD_DELAY, Engine
from tartarus_remap.model import Config, is_action, load_config, save_config


class Recorder:
    def __init__(self):
        self.log = []

    def key(self, code, down):
        self.log.append(("+" if down else "-") + e.bytype[e.EV_KEY][code] if isinstance(
            e.bytype[e.EV_KEY][code], str) else ("+" if down else "-") + "BTN")

    def wheel(self, notches):
        self.log.append(f"wheel{notches:+d}")

    def move(self, code, value):
        self.log.append(f"move{code}:{value}")

    def take(self):
        log, self.log = self.log, []
        return log


def make(shifts=None, **layers):
    config = Config(shifts=shifts or {})
    for name, entries in layers.items():
        config.layers[int(name[1])] = entries
    out, picks = Recorder(), []
    engine = Engine(config, out, picks.append)
    engine.picks = picks

    def send(code, value, now=0.0, kind=e.EV_KEY):
        engine.handle(kind, code, value, now)
        return out.take()
    return engine, out, send


def test_sans_reglage_tout_passe_a_l_identique():
    _, _, send = make()
    assert send(e.KEY_W, 1) == ["+KEY_W"]
    assert send(e.KEY_W, 2) == []
    assert send(e.KEY_W, 0) == ["-KEY_W"]
    assert send(e.REL_WHEEL, 1, kind=e.EV_REL) == ["wheel+1"]
    assert send(e.REL_WHEEL_HI_RES, 120, kind=e.EV_REL) == []
    assert send(e.REL_WHEEL, -2, kind=e.EV_REL) == ["wheel-1", "wheel-1"]


def test_combinaison_et_desactivation():
    _, _, send = make(l1={"08": "KEY_LEFTCTRL+KEY_C", "07": "none"})
    assert send(e.KEY_W, 1) == ["+KEY_LEFTCTRL", "+KEY_C"]
    assert send(e.KEY_W, 0) == ["-KEY_C", "-KEY_LEFTCTRL"]
    assert send(e.KEY_Q, 1) + send(e.KEY_Q, 0) == []


def test_layer_maintenu_et_heritage():
    engine, _, send = make({"thumb": "layer2:hold"}, l1={"07": "KEY_B"}, l2={"08": "KEY_F1"})
    assert send(e.KEY_LEFTALT, 1) == []
    assert engine.layer == 2
    assert send(e.KEY_W, 1) == ["+KEY_F1"]
    assert send(e.KEY_Q, 1) == ["+KEY_B"]
    # Relâcher le shift avant la touche : c'est bien F1 qui est relâchée.
    assert send(e.KEY_LEFTALT, 0) == []
    assert engine.layer == 1
    assert send(e.KEY_W, 0) == ["-KEY_F1"]
    assert send(e.KEY_W, 1) == ["+KEY_W"]


def test_bascule_et_maintien_par_dessus():
    engine, _, send = make({"thumb": "layer2:hold", "11": "layer3:lock"})
    send(e.KEY_CAPSLOCK, 1), send(e.KEY_CAPSLOCK, 0)
    assert engine.layer == 3
    send(e.KEY_LEFTALT, 1)
    assert engine.layer == 2
    send(e.KEY_LEFTALT, 0)
    assert engine.layer == 3
    send(e.KEY_CAPSLOCK, 1), send(e.KEY_CAPSLOCK, 0)
    assert engine.layer == 1


def test_deux_touches_vers_la_meme_sortie():
    _, _, send = make(l1={"07": "KEY_B", "08": "KEY_B"})
    assert send(e.KEY_Q, 1) == ["+KEY_B"]
    assert send(e.KEY_W, 1) == []
    assert send(e.KEY_Q, 0) == []
    assert send(e.KEY_W, 0) == ["-KEY_B"]


def test_molette_vers_touche_et_touche_vers_molette():
    _, _, send = make(l1={"wheel_up": "KEY_PAGEUP", "08": "WHEEL_DOWN"})
    assert send(e.REL_WHEEL, 1, kind=e.EV_REL) == ["+KEY_PAGEUP", "-KEY_PAGEUP"]
    assert send(e.KEY_W, 1) == ["wheel-1"]
    assert send(e.KEY_W, 2) == ["wheel-1"]
    assert send(e.KEY_W, 0) == []


def test_croix_sans_diagonale_est_immediate():
    engine, _, send = make()
    assert send(e.KEY_UP, 1) == ["+KEY_UP"]
    assert send(e.KEY_RIGHT, 1) == ["+KEY_RIGHT"]
    assert send(e.KEY_UP, 0) == ["-KEY_UP"]
    assert send(e.KEY_RIGHT, 0) == ["-KEY_RIGHT"]
    assert engine.deadline is None


def test_diagonale_dediee_ne_declenche_pas_les_directions():
    engine, out, send = make(l1={"pad_ne": "KEY_B"})
    assert send(e.KEY_UP, 1, 0.0) == []
    assert send(e.KEY_RIGHT, 1, 0.01) == []
    engine.tick(PAD_DELAY)
    assert out.take() == ["+KEY_B"]
    assert send(e.KEY_UP, 0, 1.0) == []
    assert send(e.KEY_RIGHT, 0, 1.01) == ["-KEY_B"]
    # Le bas et la gauche n'ont pas de diagonale dédiée à côté d'eux deux.
    assert send(e.KEY_DOWN, 1, 2.0) == ["+KEY_DOWN"]
    assert send(e.KEY_DOWN, 0, 2.1) == ["-KEY_DOWN"]


def test_direction_seule_et_coup_bref_avec_diagonale_dediee():
    engine, out, send = make(l1={"pad_ne": "KEY_B"})
    send(e.KEY_UP, 1, 0.0)
    engine.tick(PAD_DELAY)
    assert out.take() == ["+KEY_UP"]
    assert send(e.KEY_UP, 0, 1.0) == ["-KEY_UP"]
    assert send(e.KEY_UP, 1, 2.0) == []
    assert send(e.KEY_UP, 0, 2.01) == ["+KEY_UP", "-KEY_UP"]
    send(e.KEY_UP, 1, 3.0), send(e.KEY_RIGHT, 1, 3.005), send(e.KEY_UP, 0, 3.01)
    assert send(e.KEY_RIGHT, 0, 3.015) == ["+KEY_B", "-KEY_B"]
    engine.tick(9)
    assert out.take() == []


def test_glisser_de_la_diagonale_vers_une_direction():
    engine, out, send = make(l1={"pad_ne": "KEY_B"})
    send(e.KEY_UP, 1, 0.0), send(e.KEY_RIGHT, 1, 0.0)
    engine.tick(0.1)
    out.take()
    assert send(e.KEY_UP, 0, 1.0) == []
    engine.tick(1.0 + PAD_DELAY)
    assert out.take() == ["-KEY_B", "+KEY_RIGHT"]


def test_edition_designe_sans_taper():
    engine, out, send = make({"thumb": "layer2:hold"})
    send(e.KEY_W, 1)
    engine.set_editing(True)
    assert out.take() == ["-KEY_W"]
    assert send(e.KEY_W, 0) == []
    assert send(e.KEY_Q, 1) + send(e.KEY_Q, 0) == []
    assert send(e.KEY_LEFTALT, 1) + send(e.KEY_LEFTALT, 0) == []
    assert send(e.REL_WHEEL, -3, kind=e.EV_REL) == []
    send(e.KEY_UP, 1, 0.0), send(e.KEY_LEFT, 1, 0.01)
    engine.tick(1)
    send(e.KEY_UP, 0, 2.0)
    engine.tick(3)
    send(e.KEY_LEFT, 0, 4.0)
    assert engine.picks == ["07", "thumb", "wheel_down", "pad_nw"]
    assert engine.layer == 1 and out.take() == []
    engine.set_editing(False)
    assert send(e.KEY_W, 1) == ["+KEY_W"]


def test_rien_ne_reste_coince_quand_les_reglages_changent():
    engine, out, send = make({"thumb": "layer2:hold"}, l1={"08": "KEY_LEFTCTRL+KEY_C"})
    send(e.KEY_W, 1), send(e.KEY_LEFTALT, 1)
    engine.set_config(Config())
    assert sorted(out.take()) == ["-KEY_C", "-KEY_LEFTCTRL"]
    assert engine.layer == 1
    assert send(e.KEY_W, 0) == []


def test_suite_aleatoire_ne_laisse_jamais_de_touche_enfoncee():
    import random
    from tartarus_remap.model import INPUTS, KEY_INPUTS, PAD_INPUTS
    rng = random.Random(4)
    actions = ["KEY_A", "KEY_B", "KEY_LEFTCTRL+KEY_A", "KEY_LEFTCTRL", "none", "WHEEL_UP"]
    for _ in range(300):
        shifts = {i: rng.choice(["layer2:hold", "layer3:lock", "layer3:hold"])
                  for i in rng.sample([i for i in INPUTS if "wheel_" not in i], 3)}
        engine, out, send = make(shifts, **{
            f"l{n}": {i: rng.choice(actions) for i in rng.sample(INPUTS, 12)} for n in (1, 2, 3)})
        down, held, now = set(), set(), 0.0
        codes = [*KEY_INPUTS, *PAD_INPUTS]

        def follow(log):
            for entry in log:
                if entry[0] == "+":
                    assert entry[1:] not in held
                    held.add(entry[1:])
                elif entry[0] == "-":
                    held.remove(entry[1:])
        for _ in range(120):
            now += rng.random() * 0.05
            engine.tick(now)
            follow(out.take())
            code = rng.choice(codes)
            follow(send(code, 0 if code in down else 1, now))
            down ^= {code}
        for code in list(down):
            follow(send(code, 0, now))
        engine.tick(now + 1)
        follow(out.take())
        assert not held


@pytest.mark.parametrize("value, ok", [
    ("KEY_C", True), ("KEY_LEFTCTRL+KEY_LEFTSHIFT+KEY_C", True), ("KEY_LEFTCTRL", True),
    ("BTN_SIDE", True), ("KEY_LEFTCTRL+BTN_LEFT", True), ("WHEEL_UP", True), ("none", True),
    ("KEY_C+KEY_V", False), ("KEY_BIDON", False), ("", False), (None, False), (3, False),
    ("KEY_LEFTCTRL+KEY_LEFTCTRL+KEY_C", False), ("BTN_TRIGGER", False),
])
def test_actions_reconnues(value, ok):
    assert is_action(value) is ok


def test_reglages_aller_retour_et_valeurs_inconnues(tmp_path):
    path = tmp_path / "a" / "config.json"
    config = load_config(path)
    assert config.shifts == {"thumb": "layer2:hold", "11": "layer3:hold"}
    assert config.assign(2, "08", "KEY_F5")
    assert not config.assign(1, "wheel_up", "layer2:hold")
    assert config.assign(1, "wheel_up", "layer2:lock")
    save_config(config, path)
    assert load_config(path) == config
    assert [p.name for p in path.parent.iterdir()] == ["config.json"]
    path.write_text(json.dumps({"layers": {"1": {"08": "KEY_X", "99": "KEY_X", "07": "??"}}}))
    assert load_config(path).layers[1] == {"08": "KEY_X"}
    for broken in ("{", "[]", '{"layers": []}', '{"layers": {"1": 3}}'):
        path.write_text(broken)
        with pytest.raises(ValueError):
            load_config(path)
