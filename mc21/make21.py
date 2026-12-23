# My Church 2.1 - makes the site, the Android project and the offline PC folder
#   python3 mc21/make21.py BOOKS_DIR OUT_DIR
import sys, os, re, io, json, glob, base64, shutil, zlib, hashlib, zipfile
import numpy as np, pypdfium2 as P, pymupdf
from PIL import Image, ImageDraw
pymupdf.TOOLS.mupdf_display_errors(False)
HERE = os.path.dirname(os.path.abspath(__file__)); BOOKS, ROOT = sys.argv[1:3]
NAME, PKG, VERSION = 'My Church', 'io.github.kenisty.church', '2.1'
ICON = os.path.join(HERE, '..', 'churchpdf', 'icon.png')
b64 = lambda b: base64.b64encode(b).decode()
rd = lambda p: open(p, 'rb').read()
clean = lambda s: re.sub(r'^\s*\d+\s*[_\-. ]*', '', s).strip()

# ---- the pages must be exactly the ones that were compared with the PDFs ----
def pix(m):                                   # small pictures count by their pixels, not by how they were packed
    im = Image.open(io.BytesIO(base64.b64decode(m[1]))); q = np.asarray(im.convert('RGBA')).copy(); q[q[..., 3] == 0] = 0
    return b'px:' + hashlib.sha256(repr(q.shape).encode() + q.tobytes()).hexdigest().encode()
def digest(b):
    h = hashlib.sha256()
    for x in sorted(glob.glob(f'{ROOT}/data/{b}/*')):
        d = rd(x); h.update(os.path.basename(x).encode())
        h.update(re.sub(rb'data:image/(?:png|webp);base64,([A-Za-z0-9+/=]+)', pix, json.dumps(json.loads(zlib.decompress(d)), sort_keys=True).encode()) if x.endswith('.z') else d if x.endswith('jpg') else pix((b'', base64.b64encode(d))))
    return h.hexdigest()
ids = sorted(os.listdir(ROOT + '/data')); got = dict(zip(ids, __import__('multiprocessing').Pool().map(digest, ids)))
if '--manifest' in sys.argv:
    json.dump(got, open(os.path.join(HERE, 'manifest.json'), 'w'), indent=0); print('manifest', len(got)); sys.exit()
want = json.load(open(os.path.join(HERE, 'manifest.json')))
bad = [b for b in want if got.get(b) != want[b]]
if bad or len(got) != len(want): sys.exit('pages differ from the checked ones: ' + ' '.join(bad))
print('all', len(got), 'books are identical to the checked ones')

# ---- drawings in black or grey (not photos) that must turn light in night mode ----
def inv(b):
    U = lambda p: json.loads(zlib.decompress(rd(p))); D = f'{ROOT}/data/{b}'; im = {}; tx = []
    for x in glob.glob(D + '/*.z'):
        z = U(x); im.update(z['im']); tx += z.get('p', []) + z.get('frames', [])
    get = lambda n: Image.open(io.BytesIO(base64.b64decode(im[n].split(',')[1]) if n in im else rd(D + '/' + n)))
    t = '\n'.join(tx); mk = {}; o = {}
    for m in re.finditer(r'<mask id="([^"]+)">(.*?)</mask>', t, re.S):
        q = re.search(r'@@([\d.a-z]+)@@', m[2])
        if q: mk[m[1]] = q[1]
    seen = set()
    for m in re.finditer(r'(?:<g mask="url\(#([^)]+)\)">\s*)?(?:<g transform="[^"]*">\s*)?<image [^>]*@@([\d.]+(?:png|jpg))@@', re.sub(r'<mask.*?</mask>', '', t, flags=re.S)):
        a, n = mk.get(m[1]), m[2]
        if (a, n) in seen: continue
        seen.add((a, n)); c = get(n).convert('RGBA'); q = np.asarray(c).astype(int); al = q[..., 3] / 255
        if a:
            k = get(a).convert('L'); k = k.resize(c.size) if k.size != c.size else k; al = al * np.asarray(k) / 255
        on = al > .4
        if on.sum() < 12: continue
        p = q[on][:, :3]; M = p.max(1); sat = float(((M - p.min(1)) / np.maximum(M, 1) * (M > 40)).mean())
        if sat < .12 and ((M < 70).mean() > .8 or ((M < 70) | (M > 200)).mean() > .82): o[n] = 1
    return o
# ---- list of books ----
old = json.load(open(os.path.join(HERE, '..', 'churchpdf', 'cats.json'), encoding='utf8'))
pdfs = sorted(glob.glob(BOOKS + '/*/*/*.pdf')); dirs = sorted({p.split('/')[-2] for p in pdfs})
cats = [{'i': i, 'name': clean(d), 'icon': old[i]['icon']} for i, d in enumerate(dirs)]; books = []
for k, p in enumerate(pdfs):
    d = P.PdfDocument(p); w, _ = d[0].get_size(); im = d[0].render(scale=170 / w).to_pil().convert('RGB')
    o = io.BytesIO(); im.save(o, 'JPEG', quality=74, optimize=True)
    toc = [[min(max(x[0], 1), 3), re.sub(r'\s+', ' ', x[1]).strip(), x[2] - 1] for x in pymupdf.open(p).get_toc() if x[1].strip() and x[2] >= 1]
    books.append({'id': 'b%03d' % k, 'title': clean(os.path.basename(p)[:-4]), 'cat': dirs.index(p.split('/')[-2]), 'pages': len(d), 'cover': 'data:image/jpeg;base64,' + b64(o.getvalue()), 'toc': toc})
    e = inv('b%03d' % k)
    if e: books[-1]['nv'] = e
assert len(books) == len(ids)
meta = json.dumps({'cats': cats, 'books': books}, ensure_ascii=False, separators=(',', ':')).replace('</', '<\\/')
html = open(os.path.join(HERE, 'app.html'), encoding='utf8').read(); assert html.count('__META__') == 1
html = html.replace('__META__', meta)
print('books', len(books), 'pages', sum(b['pages'] for b in books))

# ---- icons ----
src = Image.open(ICON).convert('RGB'); s = min(src.size)
src = src.crop(((src.width - s) // 2, (src.height - s) // 2, (src.width + s) // 2, (src.height + s) // 2))
def icon(px, r=.22):
    im = src.resize((px * 4, px * 4), Image.LANCZOS).convert('RGBA'); m = Image.new('L', im.size, 0)
    ImageDraw.Draw(m).rounded_rectangle((0, 0, im.width - 1, im.height - 1), radius=int(im.width * r), fill=255); im.putalpha(m)
    return im.resize((px, px), Image.LANCZOS)

# ---- offline PC folder: one HTML file with every book inside ----
PC = 'My Church'; shutil.rmtree(PC, ignore_errors=True); os.makedirs(PC)
J = '''<script>
{const T=id=>{const e=document.getElementById(id);if(!e)throw new Error('ملف غير موجود');return e.textContent};
window.__getZ=async u=>{const[,id,f]=u.split('/');const s=atob(T('z-'+id+'-'+f)),a=new Uint8Array(s.length);for(let i=0;i<s.length;i++)a[i]=s.charCodeAt(i);
 return JSON.parse(await new Response(new Blob([a]).stream().pipeThrough(new DecompressionStream('deflate'))).text())};
window.__imgUrl=(id,n)=>'data:image/'+(n.endsWith('jpg')?'jpeg':n.split('.').pop())+';base64,'+T('z-'+id+'-'+n);}
</script>
'''
i = html.index('<svg width="0" height="0"')
with open(PC + '/My Church.html', 'w', encoding='utf8') as f:
    f.write(html[:i])
    for b in ids:
        for x in sorted(glob.glob(f'{ROOT}/data/{b}/*')): f.write('<script type="text/plain" id="z-%s-%s">%s</script>\n' % (b, os.path.basename(x), b64(rd(x))))
    f.write(J + html[i:])
icon(256).save(PC + '/icon.ico', sizes=[(k, k) for k in (16, 24, 32, 48, 64, 128, 256)])
bat = r'''@echo off
powershell -NoProfile -ExecutionPolicy Bypass -Command "$d='%~dp0'.TrimEnd('\'); $w=New-Object -ComObject WScript.Shell; $s=$w.CreateShortcut([Environment]::GetFolderPath('Desktop')+'\My Church.lnk'); $s.TargetPath=$d+'\My Church.html'; $s.IconLocation=$d+'\icon.ico'; $s.WorkingDirectory=$d; $s.Save()"
echo.
echo   My Church is now on your desktop.
echo.
pause
'''
open(PC + '/Create desktop shortcut.bat', 'w', newline='').write(bat.replace('\n', '\r\n'))
with zipfile.ZipFile('MyChurch-PC.zip', 'w', zipfile.ZIP_DEFLATED, compresslevel=6) as z:
    for x in sorted(os.listdir(PC)): z.write(PC + '/' + x, PC + '/' + x)
print('PC zip MB', os.path.getsize('MyChurch-PC.zip') / 1e6)

# ---- android ----
A = 'android/app/src/main'; shutil.rmtree('android', ignore_errors=True)
shutil.copytree(ROOT + '/data', A + '/assets/www/data'); open(A + '/assets/www/index.html', 'w', encoding='utf8').write(html)
for dn, px in {'mdpi': 48, 'hdpi': 72, 'xhdpi': 96, 'xxhdpi': 144, 'xxxhdpi': 192}.items():
    os.makedirs(f'{A}/res/mipmap-{dn}'); icon(px).save(f'{A}/res/mipmap-{dn}/ic_launcher.png'); icon(px, .5).save(f'{A}/res/mipmap-{dn}/ic_launcher_round.png')
def w(p, t):
    os.makedirs(os.path.dirname(p), exist_ok=True); open(p, 'w', encoding='utf8').write(t.lstrip('\n'))
w('android/settings.gradle', '''
pluginManagement { repositories { google(); mavenCentral(); gradlePluginPortal() } }
dependencyResolutionManagement { repositories { google(); mavenCentral() } }
rootProject.name = "MyChurch"
include ':app'
''')
w('android/build.gradle', "plugins { id 'com.android.application' version '8.5.2' apply false }\n")
w('android/gradle.properties', 'android.useAndroidX=true\norg.gradle.jvmargs=-Xmx4g\n')
w('android/app/build.gradle', f'''
plugins {{ id 'com.android.application' }}
android {{
    namespace '{PKG}'
    compileSdk 34
    defaultConfig {{
        applicationId '{PKG}'
        minSdk 24
        targetSdk 34
        versionCode 2100 + Integer.parseInt(System.getenv('GITHUB_RUN_NUMBER') ?: '1')
        versionName "{VERSION}"
    }}
    compileOptions {{ sourceCompatibility JavaVersion.VERSION_17; targetCompatibility JavaVersion.VERSION_17 }}
    androidResources {{ noCompress 'z', 'jpg', 'png', 'webp' }}
    signingConfigs {{ release {{
        storeFile file(System.getenv('KS_FILE') ?: 'missing.p12'); storeType 'pkcs12'
        storePassword System.getenv('KS_PASS'); keyAlias 'kenisty'; keyPassword System.getenv('KS_PASS')
    }} }}
    buildTypes {{ release {{ minifyEnabled false; signingConfig signingConfigs.release }} }}
    lint {{ checkReleaseBuilds false; abortOnError false }}
}}
dependencies {{
    implementation 'androidx.webkit:webkit:1.11.0'
    implementation 'androidx.core:core:1.13.1'
}}
''')
w(A + '/res/values/strings.xml', f'<resources><string name="app_name">{NAME}</string></resources>\n')
w(A + '/res/xml/files.xml', '<paths><cache-path name="share" path="share/"/></paths>\n')
w(A + '/AndroidManifest.xml', f'''
<manifest xmlns:android="http://schemas.android.com/apk/res/android">
    <application android:label="@string/app_name" android:icon="@mipmap/ic_launcher"
        android:roundIcon="@mipmap/ic_launcher_round" android:allowBackup="true"
        android:hardwareAccelerated="true" android:largeHeap="true"
        android:theme="@android:style/Theme.Material.Light.NoActionBar">
        <activity android:name=".MainActivity" android:exported="true"
            android:configChanges="orientation|screenSize|screenLayout|smallestScreenSize|keyboardHidden|uiMode">
            <intent-filter>
                <action android:name="android.intent.action.MAIN"/>
                <category android:name="android.intent.category.LAUNCHER"/>
            </intent-filter>
        </activity>
        <provider android:name="androidx.core.content.FileProvider"
            android:authorities="{PKG}.files" android:exported="false" android:grantUriPermissions="true">
            <meta-data android:name="android.support.FILE_PROVIDER_PATHS" android:resource="@xml/files"/>
        </provider>
    </application>
</manifest>
''')
w(A + '/java/' + PKG.replace('.', '/') + '/MainActivity.java', open(os.path.join(HERE, 'MainActivity.java'), encoding='utf8').read().replace('__PKG__', PKG))
print('android project ready')
