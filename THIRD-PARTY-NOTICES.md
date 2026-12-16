# Third-party notices

Copyright (C) 2026 drglovedemo

Health Multitool is free software under the **GNU General Public License, version 3 or (at your option) any later
version** (see `LICENSE`). Its source code is public at https://github.com/drglovedemo/network-and-system-toolbox;
anyone who receives the packaged app can get the matching source there.

The packaged app contains these programs and libraries. Each keeps its own licence.

| Part | Used for | Licence |
|---|---|---|
| Python | runs the app | Python Software Foundation License |
| PySide6 / Qt 6 (shiboken6) | the windows, charts and live timeline | used under GPL-3.0 (offered by Qt as LGPL-3.0, GPL-2.0 or GPL-3.0) |
| psutil | processor, memory, drives, network and connection numbers | BSD-3-Clause |
| dnspython | the DNS tool | ISC |
| PyInstaller (build tool, its small start-up program is in the app) | makes the packaged app | GPL-2.0-or-later with an exception that allows any licence for the app |
| certifi (Mac packaged app only) | HTTPS certificate list | MPL-2.0 |
| IBM Plex Sans (Regular, Medium, SemiBold) and IBM Plex Mono (Regular), release `@ibm/plex-sans@1.3.6` / `@ibm/plex-mono@2.5.0`, unmodified TTF files from https://github.com/IBM/plex | the app's fonts | SIL Open Font License 1.1, Reserved Font Name "Plex" (text: `core/assets/fonts/OFL.txt`) |
| Lucide icons (`lucide-static` 1.91.0, 22 SVG files, from https://lucide.dev, plus the `chevron-down` shape written by the app as its drop-down arrow), recoloured while drawing | the icons in the sidebar, buttons and status badges | ISC; the parts that come from Feather are MIT (text: `core/assets/icons/LICENSE`) |

Exact versions: `requirements-build.txt`. The fonts and icons ship inside the app in `core/assets/` with their licence
texts beside them. Each package's own licence text is in its folder inside the app, in the
`*.dist-info` folders.

**Not part of the app.** librespeed-cli (the speed test helper, LGPL-3.0, from
https://github.com/librespeed/speedtest-cli) is not in the download. It is fetched from its publisher into the app's
own folder only when you click **Install**, and it stays under its own licence. nvidia-smi comes with the NVIDIA
driver and is only detected, never copied. smartctl (optional; part of smartmontools, GPL-2.0-or-later, from
https://www.smartmontools.org) is not in the download and the app never downloads or installs it: when you have
installed it yourself (for example with Homebrew on a Mac), Disk health only runs it as a separate program to read the
drives' health numbers.
