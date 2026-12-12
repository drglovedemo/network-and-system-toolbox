"""Independent, small PyInstaller helper. Its location determines the private staging folder."""
import sys
import time
from pathlib import Path

import psutil

from core import VERSION_TEXT, language
from core.platform import bundle
from core.updates import texts, transaction


def main():
    work = Path(sys.executable).parent
    if len(sys.argv) != 4 or not work.name.startswith('Health Multitool recovery-'):
        return 2
    pid, tag, locale = sys.argv[1:]
    language.use(locale)
    try:
        parent = psutil.Process(int(pid))
        (work / 'ready').touch(exist_ok=False)
        for _ in range(400):
            if (work / 'go').is_file():
                break
            if not parent.is_running():
                return 1
            time.sleep(.1)
        else:
            return 1
        parent.wait(timeout=45)
        transaction.replace(work, bundle.native(), tag, first_install=tag == VERSION_TEXT)
        return 0
    except Exception:
        bundle.alert(texts.FAILED.format(folder=work))
        return 1


if __name__ == '__main__':
    sys.exit(main())
