"""Use pinned files or a complete upstream Chromium checkout as test inputs."""
from pathlib import Path
import runpy
import sys
import tempfile
import shutil

mod = runpy.run_path(str(Path(__file__).resolve().parents[1] / 'tools/check-linux-sync.py'))
check = mod['check']
source = Path(sys.argv[1])


def reject(root, built=False):
    try:
        check(root, built=built)
    except ValueError:
        return
    raise AssertionError('Invalid native build accepted')


with tempfile.TemporaryDirectory() as d:
    root = Path(d)
    for name in mod['FILES']:
        target = root / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source / name, target)
    check(root)
    for name, needles in mod['FILES'].items():
        target = root / name
        original = target.read_text()
        target.write_text(original.replace(needles[0], 'disabled'))
        reject(root)
        target.write_text(original)
    out = root / 'out/Default'
    flag = out / 'gen/components/signin/public/base/signin_buildflags.h'
    flag.parent.mkdir(parents=True)
    for target in ('chrome', 'chrome_sandbox', 'chromedriver'):
        (out / target).touch()
    flag.write_text('#define BUILDFLAG_INTERNAL_ENABLE_DICE_SUPPORT() (0)\n')
    reject(root, built=True)
    flag.write_text('#define BUILDFLAG_INTERNAL_ENABLE_DICE_SUPPORT() (1)\n')
    check(root, built=True)
    print('PASS: native sources, disabled modules, substituted domains and synthetic DICE flags')
