#!/bin/bash
set -euo pipefail
export DISPLAY=:97
Xvfb "$DISPLAY" -screen 0 1024x600x24 -noreset >/tmp/irbis-deb-xvfb.log 2>&1 &
xserver=$!
trap 'kill "$xserver" 2>/dev/null || true' EXIT
for ((i=0; i<50; i++)); do
    xdpyinfo >/dev/null 2>&1 && break
    sleep .1
done
apt-get -y --no-install-recommends install /src/release/irbis-desktop_1.0.1_amd64.deb
test ! -e /home/nina/.local/state/irbis-desktop
useradd -m irbis-other
runuser -u irbis-other -- sh -c 'STARTUP=/usr/bin/startlxde; . /etc/X11/Xsession.d/51irbis-desktop'
test ! -e /home/irbis-other/.local/state/irbis-desktop
runuser -u nina -- sh -c 'STARTUP=/usr/bin/openbox-session; . /etc/X11/Xsession.d/51irbis-desktop'
test ! -e /home/nina/.local/state/irbis-desktop
runuser -u nina -- env LANG=ru_RU.UTF-8 dbus-run-session -- /etc/X11/Xsession /usr/bin/startlxde &
session=$!
for ((i=0; i<150; i++)); do
    if test -f /home/nina/.local/state/irbis-desktop/package-applied &&
        xprop -root _NET_NUMBER_OF_DESKTOPS | grep -q '= 1'; then
        break
    fi
    sleep .1
done
test -f /home/nina/.local/state/irbis-desktop/package-applied
test -f /home/nina/.local/state/irbis-desktop/active/complete
grep -F 'height=54' /home/nina/.config/lxpanel/LXDE/panels/panel
xprop -root _NET_NUMBER_OF_DESKTOPS | grep -F '= 1'
echo 'PASS apt installation and automatic activation via Debian Xsession'
kill "$xserver"
wait "$session" || true
for ((i=0; i<50; i++)); do
    if runuser -u nina -- irbis-desktop-restore; then
        break
    fi
    sleep .1
done
test ! -e /home/nina/.local/state/irbis-desktop/active
runuser -u nina -- sh -c 'STARTUP=/usr/bin/startlxde; . /etc/X11/Xsession.d/51irbis-desktop'
test ! -e /home/nina/.local/state/irbis-desktop/active
apt-get -y purge irbis-desktop
test ! -e /etc/X11/Xsession.d/51irbis-desktop
echo 'PASS rollback survives the next login and package purge removes the hook'
