# Аудит исходников и лицензий

| Репозиторий | Проверенный коммит | Решение для релиза |
|---|---|---|
| [C-EO/Windows-10-Remastered](https://github.com/C-EO/Windows-10-Remastered/tree/16dc8b402a942a8cfd83d3d518200ef239de8bcc) | `16dc8b402a942a8cfd83d3d518200ef239de8bcc` | Адаптированы профиль панели, схема окон и настройки PCManFM/LibFM. Верхняя панель Tint2 и плагины Raspberry Pi заменены штатным объединённым LXPanel. GPL-3.0. |
| [Botspot/Windows-10](https://github.com/Botspot/Windows-10/tree/77f7755d1d26554973ff292f54cc9eadf1c29de4) | `77f7755d1d26554973ff292f54cc9eadf1c29de4` | Изучены оригинальная схема двух панелей, порядок автозапуска, упаковка и откат. Отдельные файлы из Botspot в релиз не перенесены. Общей лицензии в корне репозитория нет. Вложенные темы имеют отдельные уведомления. |
| [B00merang-Project/Windows-10](https://github.com/B00merang-Project/Windows-10/tree/3a4116603b66a9adcb78f3987d7ea6f01de1cbce) | `3a4116603b66a9adcb78f3987d7ea6f01de1cbce` | Перенесены GTK 2, GTK 3.20+ и Openbox 3 вместе с исходными CSS, XBM и ресурсами. Дополнены стили панели и заголовков, имя темы изменено на IRBIS Desktop. Копии лицензии и авторских уведомлений находятся в `payload/theme`. GPL-3.0. |
| [B00merang-Artwork/Windows-10](https://github.com/B00merang-Artwork/Windows-10/tree/9f199c6b7c6050f36d0d15aaa6e9f4847e8b9066) | `9f199c6b7c6050f36d0d15aaa6e9f4847e8b9066` | README указывает на использование графики Windows 10. В проверенном дереве нет лицензии с условиями распространения. Графика из репозитория исключена. |

Созданные для IRBIS обои, пиктограммы, код и конфигурации распространяются по GPL-3.0-only. В поставке есть исходник SVG и готовый JPEG. DMZ White, Adwaita и Liberation Sans поставляются штатными пакетами Debian со своими лицензиями в `/usr/share/doc/*/copyright`. Захваченные вендорские курсоры, фоны Windows, Product Sans, Pi-меню и Pi-плагины в архив не включены.

Оба исходных установщика копируют дерево в `/`, используют конфигурацию `LXDE-pi`, завершают процессы по имени, рассчитывают на `/home/pi` и частично удаляют общесистемные темы при откате. Новый установщик берёт Debian-профиль из `/etc/xdg`, добавляет пользовательское оформление, сохраняет существующие файлы и откатывает изменения по манифесту. Python и оболочка без архитектурно-зависимых бинарников в архиве. Целевой amd64 проверяется перед установкой.

| Механизм | Компонент Debian |
|---|---|
| Бар и трей | `lxpanel`, `launchtaskbar`, XEmbed, `batt`, `dclock` |
| Пользовательская тема | `lxsession`/XSettings, GTK 2 Murrine, GTK 3, Openbox, DMZ White |
| Меню и приложения | `python3-gi`, `gir1.2-gtk-3.0`, Gio, xcape и существующие Desktop Entry |
| Проводник | PCManFM/LibFM, GVfs, XDG user dirs и GTK Bookmarks |
| Питание | `systemctl reboot/poweroff` через штатную политику systemd/logind, выход через `lxsession-logout` |
| Звук | существующий `wpctl` и `pavucontrol` |

Для внешнего вида использованы белые заголовки с правыми кнопками, тёмная одиночная панель, русские подписи, собственный значок «Пуск» и пейзаж IRBIS.
