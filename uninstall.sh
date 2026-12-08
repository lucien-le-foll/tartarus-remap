#!/usr/bin/env bash
# Enlève tout sauf tes réglages (~/.config/tartarus-remap).
set -euo pipefail

systemctl --user disable --now tartarus-remap.service || true
tartarus-remap-niri --remove || true
sudo pacman -Rs tartarus-remap
