"""Select an owner-provided Android account delegate after patches, before GN."""
from pathlib import Path
import shutil, sys

def wire(src, provider):
    module=src/'components/signin/public/android'
    package=module/'java/src/org/chromium/components/signin'
    factory=package/'AccountManagerFacadeProvider.java'
    gn=module/'BUILD.gn'
    old='delegate = new NullAccountManagerDelegate();'
    entry='    "java/src/org/chromium/components/signin/NullAccountManagerDelegate.java",'
    text=factory.read_text()
    rules=gn.read_text()
    if text.count(old)!=1 or rules.count(entry)!=1:
        raise ValueError('Unexpected Chromium Android account factory or Android build rules')
    if not provider.is_file():
        print('::warning::Chromium Android has only the empty account fallback. This APK cannot validate Google Sync.')
        return False
    dest=package/provider.name
    if dest.exists():raise ValueError('Account implementation already exists')
    shutil.copyfile(provider,dest)
    # Preserve the upstream ServiceLoader and policy checks. Only replace its empty fallback.
    factory.write_text(text.replace(old,'delegate = new IceAccountManagerDelegate();'))
    gn.write_text(rules.replace(entry,entry+'\n'+entry.replace('NullAccountManagerDelegate','IceAccountManagerDelegate')))
    print('Ice account delegate registered. Google access and OAuth consent must be tested separately.')
    return True
if __name__=='__main__':
    wire(Path(sys.argv[1]),Path(__file__).resolve().with_name('IceAccountManagerDelegate.java'))
