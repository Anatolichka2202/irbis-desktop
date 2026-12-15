FROM debian:trixie-slim
RUN --mount=type=secret,id=proxy_ca,required=false,mode=0444 sed -i 's@http://deb.debian.org@https://deb.debian.org@g' /etc/apt/sources.list.d/debian.sources \
 && if [ -f /run/secrets/proxy_ca ]; then echo 'Acquire::https::CAInfo "/run/secrets/proxy_ca";' > /etc/apt/apt.conf.d/99temp-ca; fi \
 && printf "%s\n" "path-include /usr/share/locale/ru/*" > /etc/dpkg/dpkg.cfg.d/zz-irbis-test-translations \
 && apt-get update \
 && apt-get install -y --no-install-recommends \
    lxde-core lxsession-logout lightdm lightdm-gtk-greeter dbus-x11 \
    python3-gi gir1.2-gtk-3.0 gtk2-engines-murrine fonts-liberation dmz-cursor-theme librsvg2-common \
    xcape x11-xserver-utils x11-utils xdg-user-dirs gvfs gvfs-backends gvfs-fuse xdg-utils \
    pavucontrol locales xvfb xdotool imagemagick xterm mousepad libxml2-utils \
    firefox-esr firefox-esr-l10n-ru mpv xclip at-spi2-core \
 && localedef -i ru_RU -f UTF-8 ru_RU.UTF-8 \
 && useradd -m -s /bin/bash nina \
 && rm -rf /var/lib/apt/lists/* /etc/apt/apt.conf.d/99temp-ca
