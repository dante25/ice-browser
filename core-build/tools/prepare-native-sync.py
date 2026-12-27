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
PREFS = {base + ext for base in (
    'components/safe_browsing/core/common/safe_browsing_prefs',
    'components/signin/public/base/signin_pref_names') for ext in ('.cc','.h')}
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

def prepare(uc, *, linux=False):
    uc=uc.resolve()
    series=uc/'patches/series'
    domains=uc/'domain_substitution.list'
    marker=uc/'.ice-sync-v2'
    if (uc/'chromium_version.txt').read_text().strip()!='156.0.8078.79' or (uc/'revision.txt').read_text().strip()!='1':
        raise ValueError('Wrong Chromium revision')
    inputs=(series,domains,uc/'pruning.list')
    raw=[path.read_bytes() for path in inputs]
    ids=[hashlib.sha256(b).hexdigest() for b in raw]
    if marker.exists():
        if (marker.read_text().split()!=ids or
            any(s.startswith(KEEP) for s in raw[1].decode().splitlines())):
            raise ValueError('Modified Sync inputs; use a clean checkout')
        return
    if ids[:2]!=[SERIES,DOMAINS]:
        raise ValueError('Expected pristine 156.0.8078.79-1 patch and domain lists')
    lines,files,pruning=[b.decode().splitlines(keepends=True) for b in raw]
    if not SKIP.issubset({s.strip() for s in lines}):raise ValueError('Unexpected patch selection')
    # Keeping the preference targets also requires their sources on Linux.
    # Android edits unrelated jar entries before this step.
    paths=[s.strip() for s in pruning]
    if any(paths.count(f)!=1 for f in PREFS):
        raise ValueError('Unexpected preference pruning list')
    # The original Safe Browsing preference now owns the optimizer setting.
    # Keep only the UI hunk, avoiding duplicate declaration and registration.
    original='core/ungoogled-chromium/move-js-optimizer-unfamiliar-sites.patch'
    prefs=(uc/'patches'/original).read_bytes()
    if hashlib.sha256(prefs).hexdigest()!='05960ff43b77d1b7b4ad335aaeb94d773b500573537f6cc1388b8a995f711bdf':
        raise ValueError('Unexpected optimizer patch')
    piece,=[v for v in re.split(rb'(?m)(?=^--- a/)',prefs)
            if v.startswith(b'--- a/chrome/browser/resources/settings/site_settings/v8_page.ts\n')]
    dep='ice-optimizer-ui.patch'
    replace(uc/'patches'/dep,piece)
    # The restored v4 reporting switch needs both the prefs header and
    # using enum. Keep all other Safe Browsing changes from upstream.
    sb='core/ungoogled-chromium/fix-building-without-safebrowsing.patch'
    raw_sb=(uc/'patches'/sb).read_bytes()
    if hashlib.sha256(raw_sb).hexdigest()!='8a95adc5a6770ccf8db2a184c2e07f84df704968d3a52d8dd6e01055314ba059':
        raise ValueError('Unexpected Safe Browsing patch')
    # Retain the reporting callback constructors and the device signal
    # helpers required by the native ContextInfoFetcher.
    keep_sections = (
        'components/safe_browsing/core/browser/db/v4_update_protocol_manager.cc',
        'components/safe_browsing/core/browser/db/sb_local_database_manager.cc',
        'components/safe_browsing/core/browser/db/sb_local_database_manager.h',
    )
    if linux:
        keep_sections += (
            'components/device_signals/core/browser/browser_utils.cc',
            'components/device_signals/core/browser/browser_utils.h',
        )
    for name in keep_sections:
        header=b'--- a/'+name.encode()+b'\n'
        section,=[v for v in re.split(rb'(?m)(?=^--- a/)',raw_sb) if v.startswith(header)]
        raw_sb=raw_sb.replace(section,b'')
    sb_dep='ice-safebrowsing.patch'
    replace(uc/'patches'/sb_dep,raw_sb)
    replacements={original:dep+'\n',sb:sb_dep+'\n'}
    out=[''.join(replacements.get(s.strip(),s) for s in lines if s.strip() not in SKIP).encode(),
         ''.join(s for s in files if not s.startswith(KEEP)).encode(),
         ''.join(s for s in pruning if s.strip() not in PREFS).encode()]
    for path,b in zip(inputs,out):replace(path,b)
    replace(marker,(' '.join(hashlib.sha256(b).hexdigest() for b in out)+'\n').encode())
    print('Ice: keeping native Chromium sign-in and Sync sources. Google authorization still required.')

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('uc',type=Path)
    parser.add_argument('--linux', action='store_true',
                        help='Keep Safe Browsing preference readers used by Linux')
    args = parser.parse_args()
    prepare(args.uc, linux=args.linux)
