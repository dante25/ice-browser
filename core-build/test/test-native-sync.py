"""Check the real pinned UC inputs and, optionally, pristine Chromium sources."""
import hashlib
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile
import shutil
m=runpy.run_path(str(Path(__file__).resolve().parents[1]/'tools/prepare-native-sync.py'))
with tempfile.TemporaryDirectory() as t:
    src=Path(sys.argv[1]).resolve()
    root=Path(t)/'uc'
    (root/'patches').mkdir(parents=True)
    for f in ('chromium_version.txt','revision.txt','patches/series','domain_substitution.list','pruning.list'):
        shutil.copyfile(src/f,root/f)
    pref='patches/core/ungoogled-chromium/move-js-optimizer-unfamiliar-sites.patch'
    (root/pref).parent.mkdir(parents=True)
    shutil.copyfile(src/pref,root/pref)
    sb='patches/core/ungoogled-chromium/fix-building-without-safebrowsing.patch'
    shutil.copyfile(src/sb,root/sb)
    m['prepare'](root, linux=True)
    m['prepare'](root, linux=True)
    listing=(root/'patches/series').read_text().splitlines()
    assert not set(listing).intersection(m['SKIP'])
    assert len(listing)==len((src/'patches/series').read_text().splitlines())-5
    assert pref.removeprefix('patches/') not in listing
    assert 'ice-optimizer-ui.patch' in listing
    assert 'ice-safebrowsing.patch' in listing and sb[8:] not in listing
    patched=(root/'patches/ice-safebrowsing.patch').read_bytes()
    assert b'v4_update_protocol_manager.cc' not in patched
    assert b'sb_local_database_manager.cc' not in patched and b'sb_local_database_manager.h' not in patched
    assert b'components/device_signals/core/browser/browser_utils.cc' not in patched
    assert b'components/device_signals/core/browser/browser_utils.h' not in patched
    assert patched.count(b'--- a/')==(src/sb).read_bytes().count(b'--- a/')-5
    ui=(root/'patches/ice-optimizer-ui.patch').read_text()
    assert 'v8_page.ts' in ui and ui.count('--- a/')==1
    assert len(m['PREFS'])==4
    assert (root/'pruning.list').read_text().splitlines()==[
        f for f in (src/'pruning.list').read_text().splitlines() if f not in m['PREFS']]
    domains=(root/'domain_substitution.list').read_text().splitlines()
    assert 'components/sync/base/sync_util.h' not in domains
    assert 'google_apis/gaia/gaia_urls.cc' not in domains
    assert 'google_apis/drive/drive_api_url_generator.cc' in domains
    if len(sys.argv)>2:
        pinned=Path(sys.argv[2]).resolve()
        for f in ('disable-gaia.patch','disable-gcm.patch'):
            p=src/'patches/core/ungoogled-chromium'/f
            subprocess.run(['patch','--batch','--dry-run','-p1','-i',str(p)],cwd=pinned,check=True)
        for f in ['components/sync/base/sync_util.h','google_apis/gaia/gaia_auth_fetcher.cc','components/signin/public/base/signin_pref_names.h','chrome/browser/signin/account_consistency_mode_manager.cc']:
            assert (pinned/f).is_file() and f not in domains
        assert 'https://clients4.google.com/chrome-sync"' in (pinned/'components/sync/base/sync_util.h').read_text()
        assert 'HasOAuthClientConfigured' in (pinned/'chrome/browser/signin/account_consistency_mode_manager.cc').read_text()
    (root/'patches/series').write_text('unexpected')
    try:m['prepare'](root, linux=True)
    except ValueError:pass
    else:raise AssertionError('Changed tree accepted')
    print('PASS: native input selection, domain scope, revision and drift checks')
