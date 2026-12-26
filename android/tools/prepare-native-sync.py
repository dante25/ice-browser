#!/usr/bin/env python3
"""Experimental Android preparation for authorized Chromium sign-in tests.

Run AFTER android/overlay/apply.sh on a fresh upstream 156.0.8078.79-1 checkout
and BEFORE build.sh. Dry run by default. --output DIR creates a disposable
sibling checkout. Upstream and normal Ice builds stay untouched.

The coordinated GMS changes also restore other Play dependencies (including
Firebase), account manifest permissions, and Chromium's original profile UI.
This is a build experiment only. No credentials are provided. Google must
authorize the client/account. No promise of a successful APK or server sync.
"""
import argparse
import hashlib
from pathlib import Path
import shutil

SERIES = '34fbc0a841bb7b30a2a151fea3aa4d18660c18d61ebc66e9a282a0522f996584'
PASSWORD_GN = 'ice-files/chrome/browser/password_manager/android/BUILD.gn'
BUTTON = 'ice-files/chrome/browser/ui/android/toolbar/java/src/org/chromium/chrome/browser/toolbar/signin_button/SigninButtonMediator.java'
DISC = 'ice-files/chrome/android/java/src/org/chromium/chrome/browser/identity_disc/IdentityDiscController.java'
# Removing only Auth leaves overlapping BUILD.gn deletions and Java stubs.
# Upstream's 10 dependency removals are a sequence, not independent options.
# Shared preparation retains Chromium's original registration and prefs library.
# Android's compatibility patches would register the same prefs a second time
# and look for the empty stub target which is no longer present.
RESTORE = 'patches/src-fix/restore-sync-service-154.patch'
RESTORE_HASH = '1e54f2ab005de6e3db6a24a80b8a9f9f026b284f507d70023ad1eee79787186d'
PROMO = 'patches/src-fix/fix-prefs.patch'
FOOTER = 'patches/Unobtainium/kill-TOS-and-metrics-opt-out.patch'
# The first hunks participate in later patch context or preserve privacy.
# Stop before the upstream exceptions that disable sign-in or hide consent.
TRIMS = {
    RESTORE: (RESTORE_HASH, b'--- a/chrome/browser/sync/sync_service_factory.cc'),
    PROMO: ('eba2621928460961e5a2d4b68692d830c2c0e4e9f99b4fc9f36734230fc7effe',
            b'--- a/chrome/browser/ui/android/signin/'),
    FOOTER: ('8d70d4f85b441c3d0da1ff91d965e56f0d0135076465bc67e303836f5586835a',
             b'@@ -973,7 +972,7 @@'),
}
EXTRA = {'src-fix/fix-android-read-prefs-registration.patch',
         'src-fix/fix-safebrowsing-prefs-lib-android.patch',
         'src-fix/fix-held-gms-dangling-deps.patch',
         'src-fix/fix-gms-consumer-stubs.patch',
         'src-fix/fix-gms-dangling-deps-154.patch',
         'src-fix/fix-gms-dangling-deps-155.patch',
         'Bromite/Remove-account-permissions-from-manifest.patch'}
# Insert immediately before pruning, after upstream's GN/pruning patch. Keep
# endpoint exclusions narrow, including both rounds of domain substitution.
CORE_TOOL = Path(__file__).resolve().parents[2] / 'core-build/tools/prepare-native-sync.py'
HOOK = """  python3 ice-android/prepare-core-sync.py ungoogled-chromium || exit 1
  python3 - <<'ICE_NATIVE_PREP' || exit 1
from pathlib import Path
import runpy
endpoints = runpy.run_path('ice-android/prepare-core-sync.py')['KEEP']
endpoints += ('chrome/browser/android/signin/', 'chrome/browser/gcm/',
              'chrome/android/java/src/org/chromium/chrome/browser/signin/',
              'chrome/android/java/src/org/chromium/chrome/browser/sync/')
p = Path('domain_sub_2.list')
lines = p.read_text().splitlines(True)
def keep(line):
    path = line.strip().removeprefix('./')
    return not path.startswith(endpoints)
p.write_text(''.join(line for line in lines if keep(line)))
ICE_NATIVE_PREP
"""

def prepare(src, dest=None):
    if (src/'src').exists() or (src/'ungoogled-chromium').exists():
        raise ValueError('Use a clean checkout after the Ice overlay, before source download')
    config = (src/'.build_config').read_text().splitlines()
    for setting in ('chromium_version=156.0.8078.79', 'ungoogled_chromium_version=156.0.8078.79',
                    'ungoogled_chromium_revision=1', 'ungoogled_chromium_android_revision=1'):
        if config.count(setting) != 1:
            raise ValueError('Unexpected Android version')
    series = (src/'patches/series').read_text()
    i = series.find('Ice/')
    if i < 0 or hashlib.sha256(series[:i].encode()).hexdigest() != SERIES:
        raise ValueError('Unexpected series or missing overlay')
    if not all(s.startswith('Ice/') for s in series[i:].splitlines()):
        raise ValueError('Unexpected extra patches')
    paths = series.splitlines()
    skip = EXTRA | {s for s in paths if s.startswith('ungoogled-chromium-android/Remove-dependency-on-')}
    if len(skip) != 17 or not skip.issubset(paths):
        raise ValueError('Unexpected GMS group')
    trimmed = {}
    for patch, (expected, boundary) in TRIMS.items():
        raw = (src/patch).read_bytes()
        if hashlib.sha256(raw).hexdigest() != expected or raw.count(boundary) != 1:
            raise ValueError('Unexpected Android patch: ' + patch)
        trimmed[patch] = raw.split(boundary, 1)[0]
    if any('no Google account' not in (src/f).read_text() for f in (BUTTON, DISC)):
        raise ValueError('Unexpected Ice profile overlay')
    # Ice overlays this entire target after Chromium patches. Restore the
    # dependencies for the non-stub GMS consumers only in the native build.
    password = (src/PASSWORD_GN).read_text()
    base = '    "$google_play_services_package:google_play_services_base_java",\n'
    basement = '    "$google_play_services_package:google_play_services_basement_java",\n'
    utils = '    ":utils_java",\n'
    resources = '    ":java_resources",\n    "//base:base_java",'
    if (password.count(utils)!=2 or password.count(resources)!=1 or
            'google_play_services_package' in password or 'IcePasswordSettings.java' not in password):
        raise ValueError('Unexpected Ice password manager overlay')
    password = password.replace(utils,utils+base+basement).replace(
        resources,'    ":java_resources",\n'+base+'    "//base:base_java",')
    build = (src/'build.sh').read_text()
    marker = '  # Ignore the pruning error'
    if build.count(marker) != 1 or '  bash ice-android/hook.sh' not in build:
        raise ValueError('Unexpected build hook')
    if dest is not None:
        if not CORE_TOOL.is_file():
            raise ValueError('Missing shared Chromium preparation script')
        if dest.exists() or dest.is_relative_to(src):
            raise ValueError('Choose a new directory outside the source checkout')
        # A symlink in a writable path could point back at the input checkout.
        for f in (*TRIMS, PASSWORD_GN, 'patches', 'domain_sub_2.list', 'patches/series', 'build.sh', 'ice-android', 'ice-android/prepare-core-sync.py', DISC, BUTTON, 'SigninButtonMediator.ice-original', 'IdentityDiscController.ice-original'):
            if (src/f).resolve() != src/f:
                raise ValueError('Unexpected symlink in ' + f)
        shutil.copytree(src, dest, symlinks=True, ignore=shutil.ignore_patterns('.git'))
        shutil.copyfile(CORE_TOOL, dest/'ice-android/prepare-core-sync.py')
        (dest/PASSWORD_GN).write_text(password)
        for name, body in trimmed.items():
            (dest/name).write_bytes(body)
        (dest/'patches/series').write_text(''.join(s for s in series.splitlines(True) if s.strip() not in skip))
        (dest/'build.sh').write_text(build.replace('  bash ../ice-android/compile-check.sh',
            '  ICE_NATIVE_SYNC=1 bash ../ice-android/compile-check.sh').replace(marker, HOOK + marker + " (core prep " + hashlib.sha256(CORE_TOOL.read_bytes()).hexdigest() + ")"))
        # Retain Chromium's profile button and toolbar sign-in controller.
        (dest/BUTTON).rename(dest/'SigninButtonMediator.ice-original')
        (dest/DISC).rename(dest/'IdentityDiscController.ice-original')
    return sorted(skip)

if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('upstream', type=Path)
    p.add_argument('--output', type=Path, help='Create experimental copy with Play dependencies and account permissions')
    a = p.parse_args()
    try:
        removed = prepare(a.upstream.resolve(), a.output.resolve() if a.output else None)
    except (ValueError, OSError) as exc:
        p.error(str(exc))
    print('Experimental copy prepared' if a.output else 'Dry run. No changes.')
    print('Restores Play dependencies, account permissions and original profile UI. No credentials or access granted.')
    print('Chromium falls back to NullAccountManagerDelegate without an authorized Android account provider.')
    print('No Google API key or OAuth settings are injected. Debug and release defaults remain empty.')
    print('Retained only required build and metrics hunks:', *TRIMS, sep='\n')
    print('Omitted patches:', *removed, sep='\n')
