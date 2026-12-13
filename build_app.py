"""Build the native package in a fresh project directory, smoke test the ZIP, then checksum it."""
import hashlib
import json
import os
import shutil
import stat
import subprocess
import sys
import tempfile
import time
import zipfile
from pathlib import Path

from core import APP_NAME, LICENSE_FILES, VERSION_TEXT
from core.cancel import CancelToken
from core.platform import bundle
from core.updates import archive, transaction

ROOT = Path(__file__).resolve().parent


def write_zip(source, destination):
    with zipfile.ZipFile(destination, 'x', zipfile.ZIP_DEFLATED, compresslevel=6) as out:
        for path in sorted(source.rglob('*')):
            name = path.relative_to(source.parent).as_posix()
            if path.is_symlink():
                entry = zipfile.ZipInfo(name)
                entry.create_system = 3
                entry.external_attr = (stat.S_IFLNK | 0o777) << 16
                out.writestr(entry, os.readlink(path))
            elif path.is_file():
                out.write(path, name)


def build():
    os.chdir(ROOT)
    layout = bundle.native()
    if not layout or sys.prefix == sys.base_prefix:
        raise SystemExit('Use a native x64 Windows or arm64 Mac project virtual environment.')
    stamp = time.strftime('%Y%m%d-%H%M%S')
    work = ROOT / 'build' / stamp
    out = ROOT / 'dist' / stamp
    work.mkdir(parents=True)
    out.mkdir(parents=True)
    os.environ.update(PYINSTALLER_CONFIG_DIR=str(work / 'cache'), HM_WORK=str(work),
                      HEALTH_MULTITOOL_DATA=str(work / 'data'), QT_QPA_PLATFORM='offscreen')
    from PySide6.QtGui import QGuiApplication
    from core import theme
    app = QGuiApplication([])
    if layout == bundle.WIN:
        theme.save_ico(work / 'app.ico')
    else:
        icons = work / 'app.iconset'
        icons.mkdir()
        for size in [16, 32, 128, 256, 512]:
            for scale, suffix in [(1, ''), (2, '@2x')]:
                if not theme.icon_image(size * scale).save(str(icons / f'icon_{size}x{size}{suffix}.png')):
                    raise RuntimeError('icon')
        subprocess.run(['/usr/bin/iconutil', '-c', 'icns', str(icons)], check=True)
    modules = [p.parent.name for p in sorted((ROOT / 'features').glob('*/feature.py'))
               if not p.parent.name.startswith(('_', '.'))]
    manifest = dict(format=1, version=VERSION_TEXT, platform=layout.key, tools=modules)
    (work / archive.MANIFEST).write_text(json.dumps(manifest), encoding='utf-8')
    freeze = [sys.executable, '-m', 'PyInstaller', '--workpath', str(work), '--distpath', str(work / 'frozen'),
              '--log-level', 'WARN']
    subsystem = '--windowed' if layout == bundle.WIN else '--console'
    subprocess.run([*freeze, '--onefile', subsystem, '--noupx', '--name', 'Updater',
                    '--specpath', str(work), '--paths', str(ROOT), '--hidden-import', 'core.updates.texts_es_mx',
                    '--hidden-import', 'core.texts_es_mx', str(ROOT / 'packaging/updater.py')], check=True)
    (work / 'frozen' / layout.helper).rename(work / 'updater.bin')
    subprocess.run([*freeze, 'packaging/Health.spec'], check=True)
    package = work / 'frozen' / layout.folder
    if layout == bundle.WIN:        # visible beside the program; on the Mac the .app's own Resources folder is the place
        for name in LICENSE_FILES:
            shutil.copyfile(ROOT / name, package / name)
    filename = out / layout.archive(VERSION_TEXT)
    write_zip(package, filename)
    print('Checking extracted package...', flush=True)
    with tempfile.TemporaryDirectory(prefix='hm-build-') as temp:
        root = archive.unpack(filename, Path(temp), layout, VERSION_TEXT, CancelToken())
        for name in LICENSE_FILES:
            if not (root / layout.resources / name).is_file():
                raise RuntimeError(f'{name} is missing from the package.')
        if layout == bundle.MAC:
            subprocess.run(['/usr/bin/codesign', '--verify', '--deep', '--strict', str(root)], check=True)
        helper = Path(temp) / layout.helper
        shutil.copyfile(root / layout.resources / 'updater.bin', helper)
        helper.chmod(0o755)
        if bundle.launch(helper).wait(timeout=40) != 2:
            raise RuntimeError('The updater did not start and reject missing arguments.')
        transaction.trial(root, layout, VERSION_TEXT)
    with filename.open('rb') as stream:
        checksum = hashlib.file_digest(stream, 'sha256').hexdigest()
    filename.with_suffix('.zip.sha256').write_text(f'{checksum}  {filename.name}\n', encoding='ascii')
    print('Passed:', filename.relative_to(ROOT), checksum)


if __name__ == '__main__':
    build()
