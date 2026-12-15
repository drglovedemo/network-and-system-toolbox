# -*- mode: python ; coding: utf-8 -*-
import json
import os
import sys
from pathlib import Path

root = Path(SPECPATH).parent
sys.path.insert(0, str(root))
from core import APP_NAME, LICENSE_FILES, __version__
from core.platform.bundle import IDENTITY

work = Path(os.environ['HM_WORK'])
manifest = work / 'health-package.json'
tools = json.loads(manifest.read_text())['tools']
mac = sys.platform == 'darwin'
icon = str(work / ('app.icns' if mac else 'app.ico'))
datas = [(str(manifest), '.'), (str(work / 'updater.bin'), '.')]
datas += [(str(root / name), '.') for name in LICENSE_FILES]
# The bundled IBM Plex fonts and Lucide icons, each folder with its licence text (OFL.txt, LICENSE): core.paths.assets_dir.
for folder in ('fonts', 'icons'):
    datas.append((str(root / 'core' / 'assets' / folder), f'core/assets/{folder}'))
hidden = ['PySide6.QtCharts', 'PySide6.QtSvg']
for name in tools:
    # Loose discovery markers for registry.discover, compiled modules for all lazy imports.
    folder = Path('features') / name
    datas.append((str(root / folder / 'feature.py'), folder.as_posix()))
    hidden.append(f'features.{name}.feature')
for package in ['core', 'features', 'app']:
    for path in (root / package).rglob('texts_es_mx.py'):
        hidden.append('.'.join(path.relative_to(root).with_suffix('').parts))

# Mac purpose strings. Location: macOS asks for it before showing Wi-Fi details; the same sentence under both keys
# (NSLocationWhenInUseUsageDescription is the one current macOS reads, NSLocationUsageDescription the older one).
location = 'Read the Wi-Fi signal, channel and nearby networks to diagnose a slow connection.'
ubicacion = 'Leer la señal, el canal y las redes Wi-Fi cercanas para diagnosticar una conexión lenta.'
privacy = dict(NSLocalNetworkUsageDescription='Check whether your router responds, measure local network delay and list '
                                              'the devices on your home network.',
               NSLocationUsageDescription=location, NSLocationWhenInUseUsageDescription=location)
if mac:
    for locale, messages in [('en', privacy), ('es', dict(
            NSLocalNetworkUsageDescription='Comprobar si tu router responde, medir la latencia de la red local y '
                                           'mostrar los dispositivos de la red de tu casa.',
            NSLocationUsageDescription=ubicacion, NSLocationWhenInUseUsageDescription=ubicacion))]:
        folder = work / (locale + '.lproj')
        folder.mkdir()
        strings = folder / 'InfoPlist.strings'
        strings.write_text(''.join(f'"{k}" = "{v}";\n' for k, v in messages.items()), encoding='utf-16')
        datas.append((str(strings), folder.name))

a = Analysis([str(root / 'run.pyw')], pathex=[str(root)], datas=datas,
             hiddenimports=hidden, excludes=['pytest', 'pytestqt', 'tkinter', 'PySide6.QtWebEngineCore'])
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name=APP_NAME, console=False, upx=False,
          icon=icon, target_arch='arm64' if mac else None)
coll = COLLECT(exe, a.binaries, a.datas, strip=False, upx=False, name=APP_NAME)
if mac:
    app = BUNDLE(coll, name=APP_NAME + '.app', icon=icon, bundle_identifier=IDENTITY,
                 info_plist=dict(CFBundleShortVersionString=__version__, CFBundleVersion=__version__,
                                 CFBundleDisplayName=APP_NAME, CFBundleDevelopmentRegion='en',
                                 CFBundleLocalizations=['en', 'es'], **privacy))
