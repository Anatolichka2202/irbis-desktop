#!/bin/bash
set -euo pipefail
export LANG=ru_RU.UTF-8
dbus-update-activation-environment LANG
export XDG_SESSION_TYPE=x11
export GVFS_DISABLE_FUSE=1
dbus-update-activation-environment GVFS_DISABLE_FUSE
export MOZ_CRASHREPORTER_DISABLE=1
export XDG_RUNTIME_DIR=/tmp/irbis-runtime
mkdir -m 700 -p "$XDG_RUNTIME_DIR" /tmp/irbis-results
readonly results=/tmp/irbis-results
readonly source=/src
mkdir -p /tmp/irbis-test-bin
cat > /tmp/irbis-test-bin/systemctl <<'SH'
#!/bin/sh
case "$1" in
    poweroff|reboot) printf '%s\n' "$1" >> /tmp/irbis-results/power-dispatch.log ;;
    *) exec /usr/bin/systemctl "$@" ;;
esac
SH
chmod +x /tmp/irbis-test-bin/systemctl
export PATH="/tmp/irbis-test-bin:$PATH"
export DISPLAY=:99
geometry=1366x768
install_flags=()
if [[ "${1:-}" == --large ]]; then
    geometry=1024x600
    install_flags=(--large)
fi
Xvfb "$DISPLAY" -screen 0 "${geometry}x24" -noreset >"$results/xvfb.log" 2>&1 &
xserver=$!
trap 'kill "$xserver" 2>/dev/null || true' EXIT
for ((i=0; i<50; i++)); do
    xdpyinfo >/dev/null 2>&1 && break
    sleep .1
done
xdg-user-dirs-update
mkdir -p "$(xdg-user-dir DOWNLOAD)" "$(xdg-user-dir DOCUMENTS)" "$(xdg-user-dir VIDEOS)"
touch "$(xdg-user-dir DOCUMENTS)/Тестовый документ.txt"
mkdir -p ~/.config/{gtk-3.0,lxpanel/LXDE/panels,openbox,pcmanfm/LXDE} ~/.themes
cp /etc/xdg/lxpanel/LXDE/panels/panel ~/.config/lxpanel/LXDE/panels/panel
cp ~/.config/lxpanel/LXDE/panels/panel ~/.config/lxpanel/LXDE/panels/second-panel
cp /etc/xdg/openbox/LXDE/rc.xml ~/.config/openbox/lxde-rc.xml
cp /etc/xdg/pcmanfm/LXDE/pcmanfm.conf ~/.config/pcmanfm/LXDE/pcmanfm.conf
echo '[Settings]' > ~/original-gtk.ini
echo 'gtk-recent-files-enabled=false' >> ~/original-gtk.ini
ln -s ../../original-gtk.ini ~/.config/gtk-3.0/settings.ini
printf '%s\n' 'file:///tmp Моя закладка' > ~/.config/gtk-3.0/bookmarks
cp -a ~/.config /tmp/irbis-original
"$source/install.sh" "${install_flags[@]}"
snapshot=~/.local/state/irbis-desktop/active/manifest.json
before=$(sha256sum "$snapshot")
"$source/install.sh" "${install_flags[@]}"
test "$before" = "$(sha256sum "$snapshot")"
test ! -e ~/.config/lxpanel/LXDE/panels/second-panel
"$source/doctor.sh"
grep -q 'gtk-recent-files-enabled=false' ~/.config/gtk-3.0/settings.ini
grep -q 'Моя закладка' ~/.config/gtk-3.0/bookmarks
xmllint --noout ~/.config/openbox/lxde-rc.xml
xdg-mime default org.xfce.mousepad.desktop text/plain
echo 'PASS install/reinstall/doctor, personal config, Openbox XML'

lxde_start() {
    startlxde >"$results/session.log" 2>&1 &
    session=$!
    for ((i=0; i<70; i++)); do
        if pgrep -u "$(id -u)" -x xcape >/dev/null &&
            xprop -root _NET_CLIENT_LIST | grep -q '0x'; then
            sleep 1
            return
        fi
        sleep .1
    done
    cat "$results/session.log"
    return 1
}

shot() {
    sleep .35
    import -window root "$results/$1.png"
}

wait_window() {
    local windows
    for ((i=0; i<150; i++)); do
        if windows=$(xdotool search --onlyvisible "$@" 2>/dev/null) && [[ -n "$windows" ]]; then
            printf '%s\n' "${windows%%$'\n'*}"
            return
        fi
        sleep .1
    done
    echo "Window not found: $*" >&2
    xprop -root _NET_CLIENT_LIST >&2
    return 1
}

wait_menu() {
    wait_window --name '^Пуск$'
}

lxde_start
if error_window=$(xdotool search --onlyvisible --name "^(Error|Ошибка)$" | head -n1) && [[ -n "$error_window" ]]; then
    xdotool windowactivate --sync "$error_window" key Return
fi
if [[ "${1:-}" == --large ]]; then
    grep -F 'height=54' ~/.config/lxpanel/LXDE/panels/panel
    xdotool mousemove 18 573 click 1 mousemove 650 515
    wait_menu
    shot 08-large
    echo 'PASS large profile at 1024x600'
    exit 0
fi
xprop -root _NET_NUMBER_OF_DESKTOPS | grep -F '= 1'
pgrep -u "$(id -u)" -a lxpanel
dpkg-query -W base-files lxpanel pcmanfm openbox lxsession lightdm firefox-esr mpv 2>/dev/null >"$results/packages.txt" || true
/usr/bin/python3 - <<'PYTRAY'
import ctypes as C
x11 = C.CDLL("libX11.so.6")
x11.XOpenDisplay.argtypes = (C.c_char_p,)
x11.XOpenDisplay.restype = C.c_void_p
x11.XInternAtom.argtypes = (C.c_void_p, C.c_char_p, C.c_int)
x11.XInternAtom.restype = C.c_ulong
x11.XGetSelectionOwner.argtypes = (C.c_void_p, C.c_ulong)
x11.XGetSelectionOwner.restype = C.c_ulong
display = x11.XOpenDisplay(None)
assert display
selection = x11.XInternAtom(display, b"_NET_SYSTEM_TRAY_S0", 0)
assert x11.XGetSelectionOwner(display, selection)
print("PASS XEmbed tray selection")
PYTRAY
if "$source/uninstall.sh"; then
    echo 'Uninstall accepted despite running LXDE'
    exit 1
fi
shot 01-desktop
xdotool mousemove 18 744 click 1 mousemove 640 690
menu=$(wait_menu)
xdotool getwindowgeometry "$menu"
shot 02-start
xdotool key Escape
xdotool key Super_L
menu=$(wait_menu)
xdotool type 'mousepad'
shot 03-search
xdotool key Return
editor=$(wait_window --class mousepad)
xdotool getwindowname "$editor"
xdotool windowactivate --sync "$editor"
xdotool key super+d
sleep .4
xprop -root _NET_SHOWING_DESKTOP | grep -F '= 1'
xdotool key super+d
xdotool key alt+F4
xdotool key super+e
files=$(wait_window --name '^computer:///$')
xdotool getwindowname "$files"
sleep .7
shot 04-explorer
xdotool key super+Left
sleep .5
xdotool getwindowgeometry --shell "$files" | tee "$results/snap.log"
grep -E '^WIDTH=6[5-9][0-9]$' "$results/snap.log"
xdotool key super+Up
sleep .4
xprop -id "$files" _NET_WM_STATE | grep -F '_NET_WM_STATE_MAXIMIZED_HORZ'
xdotool key alt+F4
xdotool key ctrl+Escape
menu=$(wait_menu)
eval "$(xdotool getwindowgeometry --shell "$menu")"
xdotool mousemove "$((X + WIDTH - 64))" "$((Y + HEIGHT - 28))" click 1
shot 05-power
xdotool mousemove 520 618 click 1
confirm=$(wait_window --name '^Завершение работы$')
shot 06-shutdown-confirm
xdotool key Escape
sleep .2
test ! -e "$results/power-dispatch.log"
xdotool mousemove 560 685 click 1
sleep .25
xdotool mousemove 520 618 click 1
confirm=$(wait_window --name '^Завершение работы$')
xdotool windowactivate --sync "$confirm"
xdotool key Tab Return
for ((i=0; i<30; i++)); do
    [[ -s "$results/power-dispatch.log" ]] && break
    sleep .1
done
grep -Fx poweroff "$results/power-dispatch.log"
echo 'PASS panel Start, Super, search, application launch, Explorer, snap/maximize, power menu screenshot'
xdotool key Escape Escape

# Real browser launch via the panel followed by a page served by this test.
xdg-mime default firefox-esr.desktop x-scheme-handler/https
xdg-mime default firefox-esr.desktop x-scheme-handler/http
mkdir -p /tmp/irbis-web
printf '<!doctype html><title>IRBIS Browser Test</title><h1>IRBIS Browser Test</h1>\n' > /tmp/irbis-web/index.html
/usr/bin/python3 -m http.server 18765 --bind 127.0.0.1 --directory /tmp/irbis-web >"$results/http.log" 2>&1 &
xdotool mousemove 58 744 click 1 mousemove 640 690
browser=$(wait_window --classname "^Navigator$")
xdotool windowactivate --sync "$browser"
firefox-esr --new-tab 'http://127.0.0.1:18765/' >"$results/firefox.log" 2>&1 &
browser=$(wait_window --name 'IRBIS Browser Test')
xdotool getwindowname "$browser"
xdotool key alt+F4
echo 'PASS pinned Firefox launch and local test page'

# Open an actual H.264 sample from the pinned Videos folder.
video=$(xdg-user-dir VIDEOS)
cp "$source/tests/fixture.mp4" "$video/IRBIS-clip.mp4"
xdg-mime default mpv.desktop video/mp4
xdotool mousemove 128 744 click 1 mousemove 640 690
videos=$(wait_window --name "^$(basename "$video")$")
xdotool windowactivate --sync "$videos"
xdotool key --delay 250 Home Return
player=$(wait_window --class mpv)
xdotool getwindowname "$player"
shot 07-video
xdotool key q
echo 'PASS video folder and mpv playback'

sleep 1
ps -u "$(id -u)" -o rss,comm | sort -rn | sed -n '1,18p' >"$results/process-rss.txt"

kill "$session" "$xserver"
wait "$session" || true
for name in lxpanel pcmanfm xcape openbox; do
    pkill -u "$(id -u)" -x "$name" || true
done
sleep .5
"$source/uninstall.sh"
diff -r ~/.config/lxpanel/LXDE/panels /tmp/irbis-original/lxpanel/LXDE/panels
cmp ~/.config/pcmanfm/LXDE/pcmanfm.conf /tmp/irbis-original/pcmanfm/LXDE/pcmanfm.conf
cmp ~/.config/openbox/lxde-rc.xml /tmp/irbis-original/openbox/lxde-rc.xml
cmp ~/.config/gtk-3.0/bookmarks /tmp/irbis-original/gtk-3.0/bookmarks
test "$(readlink ~/.config/gtk-3.0/settings.ini)" = '../../original-gtk.ini'
test ! -e ~/.local/share/irbis-desktop
test ! -e ~/.themes/IRBIS-Desktop
test ! -e ~/.config/lxpanel/launchtaskbar.cfg
test ! -e ~/.config/lxpanel/LXDE/config
test ! -e ~/.local/state/irbis-desktop/active
"$source/uninstall.sh"
"$source/install.sh" --large
grep -F 'height=54' ~/.config/lxpanel/LXDE/panels/panel
grep -F 'gtk-font-name=Liberation Sans 13' ~/.config/gtk-3.0/settings.ini
"$source/cleanup.sh"
test -s ~/.local/state/irbis-desktop/active/manifest.json

"$source/uninstall.sh"
"$source/install.sh"
# Simulate interruption after the original backup was committed.
unlink ~/.local/state/irbis-desktop/active/complete
"$source/install.sh"
test -f ~/.local/state/irbis-desktop/active/complete
"$source/uninstall.sh"
"$source/cleanup.sh" --purge-backups
test ! -e ~/.local/state/irbis-desktop/history
echo 'PASS rollback/restore including symlink, large profile and cleanup'
