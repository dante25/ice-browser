"""Inspect native Sync after all Linux patches and domain substitutions."""
import argparse
from pathlib import Path
import re
import sys

# These also feed the existing ice_compile_check ninja target list.
FILES = {
    'chrome/browser/signin/account_consistency_mode_manager.cc': (
        'google_apis::HasOAuthClientConfigured()', 'BUILDFLAG(ENABLE_DICE_SUPPORT)'),
    'components/sync/service/sync_service_impl.cc': (
        'SyncServiceImpl::Initialize(', 'IsSyncAllowedByFlag()'),
    'components/gcm_driver/gcm_client_impl.cc': ('gcm_store_->Load(',),
    'components/gcm_driver/gcm_driver_desktop.cc': ('&GCMDriverDesktop::IOWorker::Start,',),
    'google_apis/gaia/gaia_auth_fetcher.cc': ('resource_request->url = gaia_gurl;',),
    'google_apis/gaia/gaia_urls.cc': (
        '"https://accounts.google.com"', '"https://www.googleapis.com"', '"signin/chrome/sync?ssp=1"'),
    'components/sync/base/sync_util.h': (
        '"https://clients4.google.com/chrome-sync"', '"https://clients4.google.com/chrome-sync/dev"'),
}


def check(root, *, built=False):
    for name, needles in FILES.items():
        source = (root / name).read_text(encoding='utf-8')
        for needle in needles:
            if needle not in source:
                raise ValueError(f'{name} missing native Sync source fragment {needle!r}')
    if built:
        out = root / 'out/Default'
        for target in ('chrome', 'chrome_sandbox', 'chromedriver'):
            if not (out / target).is_file():
                raise ValueError(f'Missing build output {target}')
        flags = (out / 'gen/components/signin/public/base/signin_buildflags.h').read_text()
        if not re.search(r'^#define\s+BUILDFLAG_INTERNAL_ENABLE_DICE_SUPPORT\(\)\s+\(1\)', flags, re.M):
            raise ValueError('Linux binary built without DICE sign-in support')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--targets', action='store_true')
    parser.add_argument('--built', action='store_true')
    parser.add_argument('src', nargs='?', type=Path)
    args = parser.parse_args()
    if args.targets:
        print(' '.join('../../' + name + '^' for name in FILES if name.endswith('.cc')))
    elif args.src is None:
        parser.error('Supply the patched build/src directory')
    else:
        try:
            check(args.src, built=args.built)
        except (ValueError, OSError) as exc:
            sys.exit(f'Ice Sync check failed: {exc}')
        print('Linux Sync source checks passed. Google access and live sync remain untested.')
