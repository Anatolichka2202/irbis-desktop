#!/bin/sh
set -eu
root=$(CDPATH='' cd -- "$(dirname -- "$0")/.." && pwd)
out=${1:-"$root/release"}
mkdir -p -- "$out"
stage=$(mktemp -d)
trap 'rm -r -- "$stage"' EXIT
app="$stage/usr/share/irbis-desktop"
mkdir -p "$stage/DEBIAN" "$stage/etc/X11/Xsession.d" "$stage/usr/bin" "$app"
install -m 644 "$root/packaging/51irbis-desktop" "$stage/etc/X11/Xsession.d/51irbis-desktop"
for name in bin payload; do
    cp -a "$root/$name" "$app/"
done
install -m 644 "$root/LICENSE" "$root/README.md" "$app/"
for script in install uninstall doctor cleanup; do
    install -m 755 "$root/$script.sh" "$app/"
done
cat > "$stage/usr/bin/irbis-desktop-restore" <<'SCRIPT'
#!/bin/sh
exec /usr/share/irbis-desktop/uninstall.sh "$@"
SCRIPT
chmod 755 "$stage/usr/bin/irbis-desktop-restore"
mkdir -p "$stage/usr/share/doc/irbis-desktop"
install -m 644 "$root/LICENSE" "$stage/usr/share/doc/irbis-desktop/copyright"
core_deps=$("$root/install.sh" --packages | sed 's/ /, /g')
cat > "$stage/DEBIAN/control" <<CONTROL
Package: irbis-desktop
Version: 1.0.1
Architecture: amd64
Maintainer: IRBIS Desktop <irbis-desktop@users.noreply.github.com>
Section: x11
Priority: optional
Depends: $core_deps, x11-common, firefox-esr, firefox-esr-l10n-ru, mpv
Description: Russian-language LXDE appearance for the IRBIS NB132
 Applies the IRBIS desktop profile at the next X11 LXDE login for nina.
 Includes a large taskbar, a Start menu, file manager shortcuts and
 Windows-style keyboard bindings. Original settings are backed up.
CONTROL
chmod -R a+rX "$stage"
chmod 755 "$stage"
dpkg-deb --root-owner-group --build "$stage" "$out/irbis-desktop_1.0.1_amd64.deb"
