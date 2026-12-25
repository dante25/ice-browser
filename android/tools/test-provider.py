"""Structural test only. Does not request accounts, permissions, or tokens."""
from pathlib import Path
import tempfile,runpy,sys,shutil
tools=Path(__file__).resolve().parent
wire=runpy.run_path(str(tools/'wire-provider.py'))['wire']
build=runpy.run_path(str(tools/'native-build.py'))['build']
src=Path(sys.argv[1]).resolve()
fixture=Path(sys.argv[2]).resolve()
with tempfile.TemporaryDirectory() as t:
    temp=Path(t)
    module=Path('components/signin/public/android')
    shutil.copytree(fixture/module,temp/module)
    provider=temp/'IceAccountManagerDelegate.java'
    assert not wire(temp,provider)
    provider.write_text('invalid')
    try:build(src,temp/'bad',provider)
    except ValueError:pass
    else:raise AssertionError()
    # A fixture for testing source registration only, never included in an APK.
    provider.write_text('package org.chromium.components.signin;\npublic final class IceAccountManagerDelegate implements AccountManagerDelegate {}')
    out=temp/'out'
    build(src,out,provider)
    assert provider.read_bytes()==(out/'ice-android'/provider.name).read_bytes()
    assert wire(temp,provider)
    java=temp/module/'java/src/org/chromium/components/signin'
    assert (java/provider.name).read_bytes()==provider.read_bytes()
    factory=(java/'AccountManagerFacadeProvider.java').read_text()
    assert 'ServiceLoaderUtil.maybeCreate(AccountManagerDelegate.class)' in factory
    assert 'delegate = new IceAccountManagerDelegate();' in factory
    assert (temp/module/'BUILD.gn').read_text().count('/IceAccountManagerDelegate.java')==1
    try:wire(temp,provider)
    except ValueError:pass
    else:raise AssertionError()
print('PASS: missing, invalid, supplied and duplicate Android provider registration')
