from pathlib import Path
import tempfile, subprocess, shutil
import runpy, sys
module=runpy.run_path(str(Path(__file__).resolve().with_name('prepare-native-sync.py')))
src=Path(sys.argv[1]).resolve()
prepare=module['prepare']
snapshot=(src/'patches/series').read_bytes()
assert len(prepare(src))==17
with tempfile.TemporaryDirectory() as tmp:
    d=Path(tmp).resolve()/'trial'
    prepare(src,d)
    assert (src/'patches/series').read_bytes()==snapshot
    password=(d/module['PASSWORD_GN']).read_text()
    assert password.count('google_play_services_basement_java')==2
    assert password.count('google_play_services_base_java')==3
    assert 'IcePasswordSettings.java' in password
    assert 'google_play_services_package' not in (src/module['PASSWORD_GN']).read_text()
    assert (src/module['DISC']).exists()
    assert not (d/module['DISC']).exists()
    assert (src/module['BUTTON']).exists()
    assert not (d/module['BUTTON']).exists()
    assert (d/'SigninButtonMediator.ice-original').read_bytes()==(src/module['BUTTON']).read_bytes()
    assert 'Remove-dependency' not in (d/'patches/series').read_text()
    assert 'restore-sync-service' in (d/'patches/series').read_text()
    assert 'fix-android-read-prefs-registration' not in (d/'patches/series').read_text()
    assert 'fix-safebrowsing-prefs-lib-android' not in (d/'patches/series').read_text()
    restore=(d/module['RESTORE']).read_text()
    assert 'sync_service_factory.cc' not in restore and 'security_events' in restore
    assert 'sync_service_factory.cc' in (src/module['RESTORE']).read_text()
    for patch in module['TRIMS']:
        subprocess.run(['git','apply','--numstat',patch],cwd=d,check=True)
    promo=(d/module['PROMO']).read_text()
    assert '+++ b/chrome/browser/preferences/BUILD.gn' in promo and '+        if (true)' not in promo
    consent=(d/module['FOOTER']).read_text()
    assert 'mAllowMetricsAndCrashUploading = false' in consent and 'getFooterString' not in consent
    if len(sys.argv)>3:
        # Optional pinned Chromium fixture: test surviving Android hunks in
        # actual order without modifying the checkout or requiring all of src.
        tree=d.parent/'chromium'
        ui='chrome/browser/ui/android/signin/java/src/org/chromium/chrome/browser/ui/signin/'
        gn='chrome/browser/preferences/BUILD.gn'
        launcher=ui+'FullscreenSigninPromoLauncher.java'
        mediator=ui+'fullscreen_signin/FullscreenSigninMediator.java'
        for f in (gn,launcher,mediator):
            (tree/f).parent.mkdir(parents=True,exist_ok=True)
            shutil.copyfile(Path(sys.argv[3])/f,tree/f)
        for name in (d/'patches/series').read_text().splitlines():
            patch=d/'patches'/name
            if not name or not patch.is_file():continue
            text=patch.read_text()
            if any('+++ b/'+f+'\n' in text for f in (gn,launcher,mediator)):
                subprocess.run(['git','apply','--include='+gn,'--include='+launcher,
                                '--include='+mediator,str(patch)],cwd=tree,check=True)
        for entry in ('signin_pref_names.cc','safe_browsing_prefs.h'):
            assert (tree/gn).read_text().count(entry)==1
        assert 'Pref.GOOGLE_SERVICES_LAST_SYNCING_USERNAME' in (tree/launcher).read_text()
        assert 'if (!mDelegate.shouldDisplayFooterText())' in (tree/mediator).read_text()
        assert 'mAllowMetricsAndCrashUploading = false' in (tree/mediator).read_text()
    subprocess.run(['bash','-n','build.sh'],cwd=d,check=True)
    shutil.copytree(sys.argv[2],d/'ungoogled-chromium')
    domain=d/'domain_sub_2.list'
    original=domain.read_text().splitlines()
    preserved=['./chrome/browser/android/signin/signin_manager_android.cc',
               './chrome/browser/gcm/gcm_profile_service_factory.cc',
               './chrome/android/java/src/org/chromium/chrome/browser/signin/SigninBridge.java',
               './chrome/android/java/src/org/chromium/chrome/browser/sync/settings/SyncSettingsUtils.java']
    assert all(f in original for f in preserved)
    domain.write_text(domain.read_text()+'\n./google_apis/gaia/example.cc\n./example.cc\n')
    subprocess.run(['bash','-c',module['HOOK']],cwd=d,check=True)
    assert 'disable-gaia.patch' not in (d/'ungoogled-chromium/patches/series').read_text()
    filtered=domain.read_text().splitlines()
    assert './example.cc' in filtered and './google_apis/gaia/example.cc' not in filtered
    assert all(f not in filtered for f in preserved) and len(filtered)>len(original)*0.9
    for dr in [src,d,src/'subfolder']:
        try:prepare(src,dr)
        except ValueError:pass
        else:raise AssertionError()
    bad=d.parent/'bad'
    shutil.copytree(src,bad)
    (bad/'patches/series').write_text('invalid\n')
    try:prepare(bad)
    except ValueError:pass
    else:raise AssertionError()
print('PASS: dry run, isolated output, shared UC prep, Android endpoints, shell syntax, drift and overwrite guards')
