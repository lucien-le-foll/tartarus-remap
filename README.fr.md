# Tartarus Remap

Change les touches du Razer Tartarus Pro sous Linux : 20 touches, la croix, la molette et le
bouton du pouce, sur trois layers. Fait pour Pond, marche sur tout système basé sur Arch avec
Niri.

![Fenêtre principale de Tartarus Remap](docs/main.png)

## Installer

```sh
./install.sh     # ./uninstall.sh l'enlève et garde tes réglages
```

Le script construit un paquet Arch, l'installe avec pacman, démarre le service et ajoute la
règle de fenêtre dans Niri. Ferme input-remapper, ou tout autre remappeur, avant de commencer :
un seul programme à la fois peut prendre la main sur le Tartarus.

## Utiliser

Clique sur une touche, ou appuie dessus sur le Tartarus, puis appuie sur la nouvelle touche ou
combinaison de ton clavier. C'est appliqué aussitôt.

![Choix d'une nouvelle touche sur le layer 2](docs/picker.png)

- Tant que la fenêtre est au premier plan, le Tartarus désigne les touches et ne tape rien.
- **Layer 2** est actif tant que tu maintiens, **Bascule 2** l'active ou le quitte. Une touche
  grise reprend le layer 1.
- Au départ, le bouton du pouce ouvre le layer 2 et la touche 11 le layer 3.
- Une diagonale de la croix actionne ses deux directions, sauf si tu lui donnes une action. Les
  directions voisines attendent alors 30 ms, le temps de savoir si tu vises la diagonale.

## En cas de souci

| Message | Que faire |
|---|---|
| Le service de remappage est arrêté | Bouton « Démarrer » |
| Accès au Tartarus refusé | Rebranche-le, ou redémarre |
| Un autre programme utilise déjà le Tartarus | Ferme l'autre remappeur |
| Le clavier virtuel n'est pas accessible | Redémarre l'ordinateur |

Journal : `journalctl --user -u tartarus-remap -f`. Si le service s'arrête, le Tartarus reprend
son fonctionnement d'origine.

## Comment ça marche

Un service utilisateur, `tartarus-remapd`, lit le Tartarus (evdev) et tape via un clavier et une
souris virtuels (uinput), sans droits administrateur. Une règle udev ouvre les deux à la
personne connectée : les programmes lancés avec ton compte peuvent donc eux aussi simuler des
frappes. Les réglages sont dans `~/.config/tartarus-remap/config.json`.

## Développer

```sh
python -m tartarus_remap.daemon --debug   # le service
python -m tartarus_remap.app              # l'app
python -m pytest                          # les tests
```

## Licence

MIT, voir [LICENSE](LICENSE). Les polices fournies (Newsreader, Onest) sont sous licence SIL
OFL. Projet indépendant, sans lien avec Razer.
