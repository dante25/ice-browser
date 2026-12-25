#!/usr/bin/env python3
"""Keep Chromium's native Sync sources in a dedicated Ice build tree only."""
import argparse
import re
import hashlib
from pathlib import Path
import tempfile
import os

SERIES = '6f65a6fd9c7c0c66a12d9bf5dda4c5bfc9d36bb76fd09c24756ea92d7f2a2577'
DOMAINS = '01ae6864e6f1e0fb1edd6d6c59756f2b7063d270c2464757fbfd7229f5cf762e'
SKIP = {'core/ungoogled-chromium/'+s+'.patch' for s in (
    'disable-gaia','disable-gcm','disable-google-host-detection','remove-unused-preferences-fields'
)} | {'extra/ungoogled-chromium/remove-uneeded-ui.patch'}
KEEP = ('components/sync/', 'components/signin/', 'components/gcm_driver/',
        'components/invalidation/', 'components/trusted_vault/',
        'google_apis/gaia/', 'google_apis/gcm/', 'google_apis/google_api_keys.',
        'chrome/browser/signin/', 'chrome/browser/sync/', 'chrome/browser/invalidation/',
        'chrome/browser/ui/signin/', 'chrome/browser/ui/webui/signin/',
        'chrome/browser/android/signin/', 'chrome/browser/gcm/',
        'chrome/android/java/src/org/chromium/chrome/browser/signin/',
        'chrome/android/java/src/org/chromium/chrome/browser/sync/',
        'components/google/core/common/google_util.cc','chrome/common/google_url_loader_throttle.cc')

def replace(path, text):
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as f:
        f.write(text)
        os.fchmod(f.fileno(),0o644)
    os.replace(f.name,path)

def prepare(uc):
    uc=uc.resolve()
    series=uc/'patches/series'
    domains=uc/'domain_substitution.list'
    marker=uc/'.ice-sync-v2'
    if (uc/'chromium_version.txt').read_text().strip()!='156.0.8078.79' or (uc/'revision.txt').read_text().strip()!='1':
        raise ValueError('Wrong Chromium revision')
    raw=[series.read_bytes(),domains.read_bytes()]
    ids=[hashlib.sha256(b).hexdigest() for b in raw]
    if marker.exists():
        if (marker.read_text().split()!=ids or
            any(s.startswith(KEEP) for s in raw[1].decode().splitlines())):
            raise ValueError('Modified Sync inputs; use a clean checkout')
        return
    if ids!=[SERIES,DOMAINS]:
        raise ValueError('Expected pristine 156.0.8078.79-1 patch and domain lists')
    lines,files=[b.decode().splitlines(keepends=True) for b in raw]
    if not SKIP.issubset({s.strip() for s in lines}):raise ValueError('Unexpected patch selection')
    # One unrelated include removal is required by move-js-optimizer-unfamiliar-sites.
    original='core/ungoogled-chromium/remove-unused-preferences-fields.patch'
    prefs=(uc/'patches'/original).read_bytes()
    if hashlib.sha256(prefs).hexdigest()!='b00d48aa7b8053220fbb7c22cbe06dbb28faf41faefdd8d6aa69500a3be21133':
        raise ValueError('Unexpected preferences patch')
    piece,=[v for v in re.split(rb'(?m)(?=^--- a/)',prefs)
            if v.startswith(b'--- a/chrome/browser/content_settings/generated_javascript_optimizer_pref.cc\n')]
    dep='ice-optimizer-include.patch'
    replace(uc/'patches'/dep,piece)
    out=[''.join(dep+'\n' if s.strip()==original else s for s in lines if s.strip() not in SKIP or s.strip()==original).encode(),
         ''.join(s for s in files if not s.startswith(KEEP)).encode()]
    for path,b in zip((series,domains),out):replace(path,b)
    replace(marker,(' '.join(hashlib.sha256(b).hexdigest() for b in out)+'\n').encode())
    print('Ice: keeping native Chromium sign-in and Sync sources. Google authorization still required.')

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('uc',type=Path)
    prepare(parser.parse_args().uc)
