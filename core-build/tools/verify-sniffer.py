"""Verify the bundled Video Sniffer at the DEB/APK boundary, before artifact upload."""
import json, re, sys, tarfile, zipfile
from pathlib import Path

def check(package, source):
    files={}
    if package.suffix=='.apk':
        inc=source/'chrome/browser/extensions/ice_android_assets.inc'
        pairs=re.findall(r'\{"ice/(\d+)", "dodaci/video-sniffer/([^"]+)"\}',inc.read_text())
        with zipfile.ZipFile(package) as z:
            for index,name in pairs:
                data=z.read('assets/ice/'+index)
                if data!=(source/'chrome/android/ice_assets/files'/index).read_bytes():
                    raise ValueError('Stale Video Sniffer in APK: '+name)
                files[name]=data
        if any(n.startswith('helper/') for n in files):
            raise ValueError('Desktop helper included in Android package')
    elif package.suffix=='.deb':
        prefix='opt/ice-browser/dodaci/video-sniffer/'
        with tarfile.open(fileobj=sys.stdin.buffer,mode='r|*') as tar:
            for item in tar:
                path=item.name.removeprefix('./')
                if item.isfile() and path.startswith(prefix):
                    files[path[len(prefix):]]=tar.extractfile(item).read()
            # Drain the dpkg stream including any final padding.
            while sys.stdin.buffer.read(65536): pass
        for f in source.rglob('*'):
            name=f.relative_to(source).as_posix()
            if f.is_file() and not name.startswith('tests/') and name!='README.md':
                if files.get(name)!=f.read_bytes():raise ValueError('Missing or stale packaged file: '+name)
        if 'helper/video-sniffer-helper.py' not in files:raise ValueError('Missing helper')
    else: raise ValueError('Expected .deb or .apk')
    manifest=json.loads(files['manifest.json'])
    if manifest['version']!='1.7.0' or manifest['name']!='Video Sniffer':raise ValueError('Unexpected extension version')
    needed={manifest['background']['service_worker'],manifest['action']['default_popup'],'background.js','inject.js'}
    needed.update(f for script in manifest['content_scripts'] for f in script['js'])
    if needed-files.keys():raise ValueError('Missing '+str(needed-files.keys()))
    print('Ice: verified bundled Video Sniffer 1.7.0 in',package.name,len(files),'files')

if __name__=='__main__':check(Path(sys.argv[1]),Path(sys.argv[2]))
