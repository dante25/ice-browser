"""Select an owner-provided Android account delegate after patches, before GN."""
from pathlib import Path
import shutil, sys

def allow_unavailable_add_account(fallback):
    source = fallback.read_text(encoding="utf-8")
    callback_import = 'import org.chromium.base.Callback;\n'
    thread_import = 'import org.chromium.base.ThreadUtils;\n'
    old = (
        '        throw new UnsupportedOperationException(\n'
        '                "NullAccountManagerDelegate does not implement createAddAccountIntent");\n'
    )
    replacement = '        ThreadUtils.runOnUiThread(() -> callback.onResult(null));\n'
    if old not in source and source.count(replacement) == 1 and source.count(thread_import) == 1:
        return
    if (source.count(old) != 1 or source.count(callback_import) != 1
            or thread_import in source or replacement in source):
        raise ValueError('Unexpected Chromium Android add-account fallback')
    # The delegate contract uses a null intent to report that no intent is available.
    source = source.replace(callback_import, callback_import + thread_import, 1)
    fallback.write_text(source.replace(old, replacement, 1), encoding="utf-8")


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
        allow_unavailable_add_account(package/'NullAccountManagerDelegate.java')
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
