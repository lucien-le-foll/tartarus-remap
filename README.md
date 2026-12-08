# Tartarus Remap

Remap the Razer Tartarus Pro on Linux: 20 keys, d-pad, scroll wheel and thumb button, on three
layers. Made for Pond, works on any Arch-based system running Niri.

![Tartarus Remap main window](docs/main.png)

> The interface is in French. Version française : [README.fr.md](README.fr.md).

## Install

```sh
./install.sh     # ./uninstall.sh removes it and keeps your settings
```

This builds an Arch package, installs it with pacman, starts the service and adds a window rule
to Niri. Close input-remapper or any other remapper first: only one program at a time can grab
the Tartarus.

## Usage

Click a key, or press it on the Tartarus, then press the new key or shortcut on your keyboard.
Changes apply immediately.

![Choosing a new key on layer 2](docs/picker.png)

- While the window is focused, the Tartarus selects keys instead of typing.
- **Layer 2** is active while held, **Bascule 2** toggles it. Grey keys fall back to layer 1.
- By default, the thumb button holds layer 2 and key 11 holds layer 3.
- A d-pad diagonal presses both directions, unless you give it its own action. Neighbouring
  directions then wait 30 ms to tell whether you meant the diagonal.

## Troubleshooting

| Message | Fix |
|---|---|
| Le service de remappage est arrêté *(stopped)* | Click « Démarrer » |
| Accès au Tartarus refusé *(access denied)* | Replug it, or reboot |
| Un autre programme utilise déjà le Tartarus *(busy)* | Close the other remapper |
| Le clavier virtuel n'est pas accessible *(no uinput)* | Reboot |

Logs: `journalctl --user -u tartarus-remap -f`. If the service stops, the Tartarus goes back to
its stock behaviour.

## How it works

A user service, `tartarus-remapd`, reads the Tartarus through evdev and types through a virtual
keyboard and mouse (uinput), without root. A udev rule gives the logged-in user access to both,
so any program running as you can also simulate keystrokes. Settings are stored in
`~/.config/tartarus-remap/config.json`.

## Development

```sh
python -m tartarus_remap.daemon --debug   # service
python -m tartarus_remap.app              # app
python -m pytest                          # tests
```

## License

MIT, see [LICENSE](LICENSE). Bundled fonts (Newsreader, Onest) are under the SIL Open Font
License. Not affiliated with Razer.
