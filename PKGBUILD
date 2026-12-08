pkgname=tartarus-remap
pkgver=0.1.0
pkgrel=1
pkgdesc="Remappage du Razer Tartarus Pro : touches, croix, molette et layers"
arch=('any')
license=('MIT' 'OFL-1.1')
depends=('python' 'python-evdev' 'pyside6' 'qt6-declarative' 'qt6-wayland'
         'libxkbcommon' 'hicolor-icon-theme')
install=tartarus-remap.install

package() {
    cd "$startdir"
    local lib="$pkgdir/usr/lib/tartarus-remap/tartarus_remap"

    install -Dm644 -t "$lib" tartarus_remap/*.py
    install -Dm644 -t "$lib/qml" tartarus_remap/qml/*
    install -Dm644 -t "$lib/fonts" tartarus_remap/fonts/*
    python3 -m compileall -q -s "$pkgdir" "$lib"

    install -Dm755 data/tartarus-remap -t "$pkgdir/usr/bin"
    install -Dm755 data/tartarus-remapd -t "$pkgdir/usr/bin"
    install -Dm755 data/tartarus-remap-niri -t "$pkgdir/usr/bin"

    install -Dm644 data/70-tartarus-remap.rules -t "$pkgdir/usr/lib/udev/rules.d"
    install -Dm644 data/tartarus-remap.modules.conf "$pkgdir/usr/lib/modules-load.d/tartarus-remap.conf"
    install -Dm644 data/tartarus-remap.service -t "$pkgdir/usr/lib/systemd/user"
    install -Dm644 data/tartarus-remap.desktop -t "$pkgdir/usr/share/applications"
    install -Dm644 data/tartarus-remap.svg -t "$pkgdir/usr/share/icons/hicolor/scalable/apps"
    install -Dm644 data/niri.kdl -t "$pkgdir/usr/share/tartarus-remap"
    install -Dm644 README.md -t "$pkgdir/usr/share/doc/tartarus-remap"
    install -Dm644 -t "$pkgdir/usr/share/licenses/tartarus-remap" LICENSE tartarus_remap/fonts/OFL-*.txt
}
