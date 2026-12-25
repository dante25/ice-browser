from pathlib import Path
import re, json,subprocess,sys
root=Path(sys.argv[1])/'chrome'
text=(root/'browser/extensions/ice_android_assets.inc').read_text()
files={name:(root/'android/ice_assets/files'/num) for num,name in re.findall(r'\{"ice/(\d+)", "dodaci/video-sniffer/([^"]+)"\}',text)}
assert files and all('helper/' not in k and 'sites.js' not in k for k in files)
m=json.loads(files['manifest.json'].read_text())
assert m['version']=='1.7.0'
for key in [m['background']['service_worker'],m['action']['default_popup']]+[f for e in m['content_scripts'] for f in e['js']]:
 assert key in files
for name,p in files.items():
 if name.endswith('.js'):
  code=p.read_bytes()
  subprocess.run(['node','--check'],check=True,input=code)
  for pattern in (b'47655',b'viaHelper',b'helperCall',b'ythelper',b'if (helper)'):
   assert pattern not in code,(pattern,name)
bg=files['background.js'].read_text()
fn=bg[bg.index('async function runOffscreen'):bg.index('chrome.runtime.onMessage',bg.index('async function runOffscreen'))]
subprocess.run(['node'],check=True,input=(fn+"""
const assert = require('node:assert')
let tab
const chrome={tabs:{create:async({url})=>tab=url},runtime:{getURL:v=>'chrome-extension://test/'+v}}
;(async()=>{
 for(const mode of ['file','hls']){
  const url='https://example.org/a?b=c&d=e'
  await runOffscreen({mode,url})
  const opened=new URL(tab)
  assert.equal(opened.pathname,'/downloader.html')
  assert.equal(opened.searchParams.get('url'),url)
  assert.equal(opened.searchParams.get('mode'),mode)
 }
 await assert.rejects(runOffscreen({mode:'dash'}),/ne podržava/)
 console.log('fallback PASS')
})()
""").encode())
print('PASS',len(files),'assets')
