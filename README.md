# Tartarus Remap

Change les touches du Razer Tartarus Pro sous Pond, et plus largement sous Arch avec Niri.

## Installer

```sh
./install.sh
```

Le script construit un paquet Arch et l'installe avec pacman. Il démarre ensuite le service
et ajoute la règle de fenêtre dans Niri. Si pacman ne trouve pas un paquet, mets d'abord le
système à jour avec `sudo pacman -Syu`.

Ferme input-remapper, ou tout autre remappeur, avant de commencer : un seul programme à la
fois peut prendre la main sur le Tartarus.

## Utiliser

- Clique sur une touche, ou appuie dessus sur le Tartarus, puis appuie sur la nouvelle touche
  de ton clavier. Les combinaisons comme Ctrl+C marchent aussi.
- Tant que la fenêtre est au premier plan, le Tartarus sert à désigner les touches et ne tape
  rien. Il retrouve ses réglages dès que tu passes à une autre fenêtre.
- « Layer 2 » active le layer tant que tu maintiens la touche. « Bascule 2 » l'active ou le
  quitte à chaque appui.
- Sur les layers 2 et 3, une touche grise reprend le layer 1.
- Chaque changement est enregistré et appliqué aussitôt.

Au départ, le bouton du pouce ouvre le layer 2 et la touche 11 le layer 3. Tout le reste est
comme d'origine.

Une diagonale de la croix actionne ses deux directions, sauf si tu lui donnes une action. Les
directions voisines attendent alors 30 ms, le temps de savoir si tu vises la diagonale.

## En cas de souci

| Message | Que faire |
|---|---|
| Le service de remappage est arrêté | Bouton « Démarrer » |
| Accès au Tartarus refusé | Débranche-le puis rebranche-le, ou redémarre |
| Un autre programme utilise déjà le Tartarus | Ferme l'autre remappeur |
| Le clavier virtuel n'est pas accessible | Redémarre l'ordinateur |

Journal du service : `journalctl --user -u tartarus-remap -f`

Si le service s'arrête, le Tartarus reprend tout seul son fonctionnement d'origine.

## Ce qui est installé

- `tartarus-remapd`, le service : il lit le Tartarus (evdev) et écrit sur un clavier et une
  souris virtuels (uinput). Il tourne avec ton compte, sans droits administrateur.
- `tartarus-remap`, l'app.
- `tartarus-remap-niri`, qui ajoute la règle de fenêtre (flou, coins, taille) dans
  `~/.config/niri`. Elle est vérifiée avec `niri validate`, et annulée si Niri la refuse.
- Une règle udev qui ouvre le Tartarus et uinput à la personne connectée à l'écran. Les
  programmes lancés avec ton compte peuvent donc eux aussi simuler des frappes.

Les réglages sont dans `~/.config/tartarus-remap/config.json`.

## Désinstaller

```sh
./uninstall.sh
```

## Développer

```sh
python -m tartarus_remap.daemon --debug   # le service
python -m tartarus_remap.app              # l'app
python -m pytest                          # les tests
```

Polices fournies : Newsreader et Onest, sous licence SIL OFL. Si « Pond Gramercy » est
installée, l'app l'utilise pour les titres et les touches.

## Licence

Code sous licence MIT (voir `LICENSE`). Les polices gardent leur licence SIL OFL.
