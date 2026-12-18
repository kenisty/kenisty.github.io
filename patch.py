# v7 changes to Kenisty.html (applied before split.py / APK build):
#  - main screen without the background photo
#  - larger date beside the title
#  - lighter, faster reader (fewer pages kept rendered, renders cancelled when scrolled away,
#    canvas memory freed, faster file decoding, smoother scrolling)
#  - full screen and rotate work inside the Android app
import re, sys

src = sys.argv[1]
dst = sys.argv[2] if len(sys.argv) > 2 else src
s = open(src, encoding='utf8').read()

# v7.1 fixes, for a file that already has the v7 changes:
#  if the Android full-screen/rotate call fails, fall back to the browser way; no crash if no book is open
V71 = [
    ("async function enterFull(){if(APP){try{APP.setFull(true)}catch(e){}return}try{",
     "async function enterFull(){if(APP){try{APP.setFull(true);return}catch(e){console.warn('native full failed',e)}}try{"),
    ("function exitFull(){if(APP){try{APP.setFull(false)}catch(e){}return}try{",
     "function exitFull(){if(APP){try{APP.setFull(false);return}catch(e){console.warn('native exitFull failed',e)}}try{"),
    ("async function rotate(){if(APP){try{APP.orient(window.innerWidth<window.innerHeight?'landscape':'portrait')}catch(e){}return}try{",
     "async function rotate(){if(APP){try{APP.orient(window.innerWidth<window.innerHeight?'landscape':'portrait');return}catch(e){console.warn('native orient failed',e)}}try{"),
    ("function layoutPages(){const P=$('#pages');if(R.tasks)for(const k in R.tasks){try{R.tasks[k].cancel()}catch(e){}}R.tasks={};R.els.forEach(freeCv);",
     "function layoutPages(){const P=$('#pages');if(R){if(R.tasks)for(const k in R.tasks){try{R.tasks[k].cancel()}catch(e){}}R.tasks={};R.els.forEach(freeCv)}"),
]
if '/* v7:' in s:
    if '/* v7.1 */' in s:
        print('already patched (v7.1)'); sys.exit(0)
    for o, n in V71:
        if s.count(o) != 1:
            sys.exit('v7.1 pattern found %d times: %s' % (s.count(o), o[:80]))
        s = s.replace(o, n)
    s = s.replace('</style>', '/* v7.1 */\n</style>', 1)
    open(dst, 'w', encoding='utf8').write(s)
    print('upgraded to v7.1 ->', dst); sys.exit(0)

def rep(old, new, n=1):
    global s
    c = s.count(old)
    if c != n:
        sys.exit('pattern found %d times (want %d): %s' % (c, n, old[:80]))
    s = s.replace(old, new)

def resub(pat, new):
    global s
    s2, c = re.subn(pat, new, s, count=1, flags=re.S)
    if c != 1:
        sys.exit('regex not found: ' + pat[:80])
    s = s2

# ---- drop the main-screen photo (and the unused banner photo) from the page ----
resub(r'#home\{background:url\(data:image/jpeg;base64,[A-Za-z0-9+/=]+\) center/cover\}', '#home{background:var(--paper)}')
resub(r'\.fhead\{height:130px;background:url\(data:image/jpeg;base64,[A-Za-z0-9+/=]+\) center top/cover;', '.fhead{height:130px;')

# ---- styles ----
rep('@media (max-width:360px){#hDate{font-size:10.5px}}\n</style>',
    '@media (max-width:360px){#hDate{font-size:10.5px}}\n'
    '/* v7: plain main screen (no background photo), larger date */\n'
    '#home{background:var(--paper)!important}\n'
    '#home .wrap{background:none!important;padding-top:14px}\n'
    '.cont{background:#fff;box-shadow:0 1px 4px #5a40201a,0 0 0 1px #5a40200d}\n'
    '.folder{box-shadow:0 3px 10px #5a402040}\n'
    'header .t{min-width:0}\n'
    '#hDate{font-size:16px;line-height:1.25;gap:1px}\n'
    '#hDate #dG{font-weight:700}\n'
    '@media (max-width:420px){#hDate{font-size:14.5px}header .t{font-size:17px}}\n'
    '@media (max-width:360px){#hDate{font-size:13px}header .t{font-size:15.5px}}\n'
    '.pg{contain:strict}\n'
    '/* v7.1 */\n'
    '</style>')

# ---- faster base64 decoding ----
rep('function b64buf(s){const bin=atob(s);',
    'function b64buf(s){if(s instanceof ArrayBuffer)return s;if(Uint8Array.fromBase64)return Uint8Array.fromBase64(s).buffer;const bin=atob(s);')

# ---- full screen / rotate inside the Android app ----
rep("async function enterFull(){try{",
    "const APP=window.AndroidApp||null;\n"
    "function isFull(){try{return APP?APP.isFull():!!document.fullscreenElement}catch(e){return false}}\n"
    "async function enterFull(){if(APP){try{APP.setFull(true);return}catch(e){console.warn('native full failed',e)}}try{")
rep("function exitFull(){try{",
    "function exitFull(){if(APP){try{APP.setFull(false);return}catch(e){console.warn('native exitFull failed',e)}}try{")
rep("async function rotate(){try{",
    "async function rotate(){if(APP){try{APP.orient(window.innerWidth<window.innerHeight?'landscape':'portrait');return}catch(e){console.warn('native orient failed',e)}}try{")
rep("else if(a=='full'){document.fullscreenElement?exitFull():enterFull()}",
    "else if(a=='full'){isFull()?exitFull():enterFull()}")

# keep the screen on (setting) inside the Android app
rep("let wake=null;async function holdWake(){if(!S.wake)return;try{",
    "let wake=null;async function holdWake(){if(!S.wake)return;if(APP){try{APP.keepOn(true)}catch(e){}return}try{")
rep("function releaseWake(){try{",
    "function releaseWake(){if(APP){try{APP.keepOn(false)}catch(e){}}try{")

# ---- reader: keep fewer pages rendered, cancel and free what scrolled away ----
rep("const dpr=Math.min(window.devicePixelRatio||1,2.5);", "const dpr=Math.min(window.devicePixelRatio||1,2);")
rep("await pg.render({canvasContext:cv.getContext('2d'),viewport:vp}).promise;",
    "const task=pg.render({canvasContext:cv.getContext('2d',{alpha:false}),viewport:vp});R.tasks[i]=task;"
    "try{await task.promise}finally{if(R&&R.tasks[i]===task)delete R.tasks[i]}")
rep("R.rendered.set(i,'done')}catch(e){R&&R.rendered.delete(i)}}",
    "R.rendered.set(i,'done');try{pg.cleanup()}catch(e){}}catch(e){R&&R.rendered.delete(i)}}")
rep("function unrender(i){if(!R.rendered.has(i))return;R.rendered.delete(i);R.els[i].querySelectorAll('canvas,a.lk').forEach(x=>x.remove())}",
    "const freeCv=el=>el.querySelectorAll('canvas,a.lk').forEach(x=>{if(x.width){x.width=0;x.height=0}x.remove()});\n"
    "function unrender(i){if(!R.rendered.has(i))return;R.rendered.delete(i);const t=R.tasks[i];if(t){try{t.cancel()}catch(e){}delete R.tasks[i]}freeCv(R.els[i])}")
rep("el.querySelectorAll('canvas,a.lk').forEach(x=>x.remove());el.appendChild(cv);",
    "freeCv(el);el.appendChild(cv);")
rep("function layoutPages(){const P=$('#pages');P.innerHTML='';R.els=[];R.rendered.clear();",
    "function layoutPages(){const P=$('#pages');"
    "if(R){if(R.tasks)for(const k in R.tasks){try{R.tasks[k].cancel()}catch(e){}}R.tasks={};R.els.forEach(freeCv)}"
    "P.innerHTML='';R.els=[];R.rendered.clear();")
rep("{root:$('#rv'),rootMargin:'150% 0px'}", "{root:$('#rv'),rootMargin:'100% 0px'}")
rep("R={id,pdf:null,n:b.pages,els:[],rendered:new Map(),",
    "R={id,pdf:null,n:b.pages,els:[],tasks:{},rendered:new Map(),")
rep("if(R){savePos();saveTpos();try{R.pdf&&R.pdf.destroy()}catch(e){}}",
    "if(R){savePos();saveTpos();try{for(const k in R.tasks)R.tasks[k].cancel()}catch(e){}try{R.els.forEach(freeCv)}catch(e){}try{R.pdf&&R.pdf.destroy()}catch(e){}}")
# smoother scrolling: page counter updated once per frame
rep("let st;$('#rv').addEventListener('scroll',()=>{updPnum();",
    "let st,pnRaf=0;$('#rv').addEventListener('scroll',()=>{if(!pnRaf)pnRaf=requestAnimationFrame(()=>{pnRaf=0;updPnum()});")
# home pictures decode off the main thread
rep("b.innerHTML='<img class=\"n\" src=\"'+c.icon+'\" alt=\"\">",
    "b.innerHTML='<img class=\"n\" decoding=\"async\" src=\"'+c.icon+'\" alt=\"\">")
rep("<img loading=\"lazy\"'+(b.sq?", "<img loading=\"lazy\" decoding=\"async\"'+(b.sq?")

open(dst, 'w', encoding='utf8').write(s)
print('patched ->', dst, round(len(s.encode()) / 1048576, 1), 'MB')
