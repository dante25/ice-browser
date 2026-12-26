"""Prepare the native variant from an overlaid, disposable Android checkout."""
from pathlib import Path
import runpy, os, sys, tempfile, shutil, hashlib, re
here=Path(__file__).resolve().parent
recipe=runpy.run_path(str(here/'prepare-native-sync.py'))
def build(src, target, provider=None):
    if provider:
        code=provider.read_bytes()
        if not re.search(rb'(?m)^package org\.chromium\.components\.signin;',code) or not re.search(
            rb'public\s+(?:final\s+)?class\s+IceAccountManagerDelegate\s+implements\s+AccountManagerDelegate\b',code):
            raise ValueError('Expected IceAccountManagerDelegate implementing AccountManagerDelegate')
    recipe['prepare'](src,target)
    hook=target/'ice-android/hook.sh'
    loader=here/'wire-provider.py'
    shutil.copyfile(loader,target/'ice-android'/loader.name)
    if provider:
        (target/'ice-android/IceAccountManagerDelegate.java').write_bytes(code)
    with hook.open('a') as f:
        f.write('\npython3 ice-android/wire-provider.py src\n')
    # The upstream resume fingerprint includes build.sh but not ice-android.
    digest=hashlib.sha256(loader.read_bytes())
    if provider:digest.update(code)
    with (target/'build.sh').open('a') as f:f.write('\n# Ice Android account provider '+digest.hexdigest()+'\n')
    if not provider:print('Android compile test only. No account provider configured.')
def ci(src):
    # Only replace selected files in the disposable Actions checkout.
    if os.environ.get('GITHUB_ACTIONS')!='true' or Path(os.environ['GITHUB_WORKSPACE']).resolve()!=src:
        raise ValueError('Use --ci only inside the disposable Actions checkout')
    with tempfile.TemporaryDirectory(dir=os.environ.get('RUNNER_TEMP')) as tmp:
        target=Path(tmp)/'trial'
        build(src,target)
        for f in [*recipe['TRIMS'],recipe['PASSWORD_GN'],'patches/series','build.sh','ice-android/hook.sh',
                  'ice-android/prepare-core-sync.py','ice-android/wire-provider.py']:
            shutil.copy2(target/f,src/f)
        for f in (recipe['DISC'],recipe['BUTTON']):
            (src/f).rename(src/(Path(f).stem+'.ice-original'))
if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('checkout',type=Path)
    modes=parser.add_mutually_exclusive_group(required=True)
    modes.add_argument('--output',type=Path)
    modes.add_argument('--ci',action='store_true')
    parser.add_argument('--provider',type=Path,help='Approved Ice Android account implementation, Java source only')
    a=parser.parse_args()
    if a.ci:
        if a.provider:parser.error('Custom providers are only supported on private local builds')
        ci(a.checkout.resolve())
    else:build(a.checkout.resolve(),a.output.resolve(),a.provider)
