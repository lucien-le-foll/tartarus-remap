#!/usr/bin/env bash
# Construit le paquet, l'installe, démarre le service et règle la fenêtre dans Niri.
set -euo pipefail
cd "$(dirname "$(readlink -f "$0")")"

if [[ $EUID -eq 0 ]]; then
    echo "Lance ce script sans sudo, il demandera ton mot de passe quand il en aura besoin." >&2
    exit 1
fi
if ! command -v pacman > /dev/null; then
    echo "Ce script est fait pour Pond et les autres systèmes basés sur Arch." >&2
    exit 1
fi

sudo pacman -S --needed --noconfirm base-devel
makepkg --syncdeps --install --force --cleanbuild --clean

systemctl --user daemon-reload
systemctl --user enable tartarus-remap.service
systemctl --user restart tartarus-remap.service
tartarus-remap-niri || true

echo
echo "C'est prêt. Ouvre « Tartarus Remap » depuis le lanceur (Super+Espace)."
