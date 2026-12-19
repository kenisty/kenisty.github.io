# Church PDF - builds the app from Church-PDF-books.zip
#   python3 churchpdf/build.py Church-PDF-books.zip
# Makes:  site/  (index.html + pdf.worker.min.js + data/<id>.pdf)
#         android/ (WebView project, PDF only, every book inside)
# Page numbers and each book's index come from the PDF files themselves.
import io, json, os, re, shutil, sys, zipfile
import pymupdf
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
ZIP = sys.argv[1]
NAME = 'Church PDF'
PKG = 'io.github.kenisty.churchpdf'
VERSION = os.environ.get('APP_VERSION', '3.0')
SITE, AND = 'site', 'android'
A = AND + '/app/src/main'

# ---------------- books from the zip ----------------
def fixname(info):
    n = info.filename
    if not info.flag_bits & 0x800:
        try:
            n = n.encode('cp437').decode('utf-8')
        except Exception:
            pass
    return n

z = zipfile.ZipFile(ZIP)
items = []
for info in z.infolist():
    n = fixname(info)
    if info.is_dir() or not n.lower().endswith('.pdf'):
        continue
    parts = [p for p in n.split('/') if p]
    if len(parts) < 2:
        continue
    items.append((parts[-2], parts[-1], info))

num = lambda s: (int(re.match(r'\s*(\d+)', s).group(1)) if re.match(r'\s*(\d+)', s) else 9999, s)
cat_dirs = sorted({c for c, _, _ in items}, key=num)
clean = lambda s: re.sub(r'^\s*\d+\s*[_\-. ]*', '', s).strip()
old_cats = json.load(open(os.path.join(HERE, 'cats.json'), encoding='utf8'))
old_icon = {c['name']: c['icon'] for c in old_cats}

shutil.rmtree(SITE, ignore_errors=True)
os.makedirs(SITE + '/data')
cats, books = [], []
for ci, cd in enumerate(cat_dirs):
    cname = clean(cd)
    icon = old_icon.get(cname) or (old_cats[ci]['icon'] if ci < len(old_cats) else old_cats[0]['icon'])
    cats.append({'i': ci, 'name': cname, 'icon': icon})
    for _, fn, info in sorted([x for x in items if x[0] == cd], key=lambda x: num(x[1])):
        bid = 'b%03d' % len(books)
        dst = os.path.join(SITE, 'data', bid + '.pdf')
        with z.open(info) as src, open(dst, 'wb') as out:
            shutil.copyfileobj(src, out, 1 << 20)
        doc = pymupdf.open(dst)
        toc = []
        for lv, title, page in doc.get_toc(simple=True):
            title = re.sub(r'\s+', ' ', title or '').strip()
            if title and page >= 1:
                toc.append([min(max(lv, 1), 3), title, page - 1])
        pg = doc[0]
        zoom = 170 / pg.rect.width
        pix = pg.get_pixmap(matrix=pymupdf.Matrix(zoom, zoom), alpha=False)
        im = Image.open(io.BytesIO(pix.tobytes('png'))).convert('RGB')
        buf = io.BytesIO()
        im.save(buf, 'JPEG', quality=72, optimize=True)
        cover = 'data:image/jpeg;base64,' + __import__('base64').b64encode(buf.getvalue()).decode()
        title = clean(os.path.splitext(fn)[0])
        books.append({'id': bid, 'title': title, 'cat': ci, 'pages': doc.page_count, 'cover': cover, 'toc': toc})
        print('%s  %-45s %5d pages  %4d index  %6.1f MB' % (bid, title[:45], doc.page_count, len(toc), os.path.getsize(dst) / 1e6), flush=True)
        doc.close()
if not books:
    sys.exit('no PDF books found in ' + ZIP)

meta = json.dumps({'cats': cats, 'books': books}, ensure_ascii=False, separators=(',', ':')).replace('</', '<\\/')
html = open(os.path.join(HERE, 'app.html'), encoding='utf8').read()
assert html.count('__META__') == 1
open(os.path.join(SITE, 'index.html'), 'w', encoding='utf8').write(html.replace('__META__', meta))
shutil.copy(os.path.join(HERE, 'pdf.worker.min.js'), SITE)
print('books:', len(books), ' categories:', len(cats), ' pages:', sum(b['pages'] for b in books))

# ---------------- android project ----------------
shutil.rmtree(AND, ignore_errors=True)
shutil.copytree(SITE, A + '/assets/www')

src = Image.open(os.path.join(HERE, 'icon.png')).convert('RGB')
s = min(src.size)
src = src.crop(((src.width - s) // 2, (src.height - s) // 2, (src.width + s) // 2, (src.height + s) // 2))
def badge_font(px):
    for f in ('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf', '/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf'):
        if os.path.isfile(f):
            return ImageFont.truetype(f, px)
    try:
        return ImageFont.load_default(px)
    except TypeError:
        return ImageFont.load_default()
def icon(px, r):
    S = px * 4
    im = src.resize((S, S), Image.LANCZOS).convert('RGBA')
    d = ImageDraw.Draw(im)
    bh = int(S * 0.27)                       # "PDF" on the photo itself (no band), outlined so it reads on any colour
    f = badge_font(int(bh * 0.45))
    d.text((S / 2, S - bh / 2 + S * 0.02), 'PDF', font=f, fill=(255, 243, 214, 255), anchor='mm',
           stroke_width=max(2, int(S * 0.013)), stroke_fill=(40, 25, 8, 255))
    m = Image.new('L', im.size, 0)
    ImageDraw.Draw(m).rounded_rectangle((0, 0, S - 1, S - 1), radius=int(S * r), fill=255)
    im.putalpha(m)
    return im.resize((px, px), Image.LANCZOS)
for dn, px in {'mdpi': 48, 'hdpi': 72, 'xhdpi': 96, 'xxhdpi': 144, 'xxxhdpi': 192}.items():
    os.makedirs(f'{A}/res/mipmap-{dn}', exist_ok=True)
    icon(px, 0.22).save(f'{A}/res/mipmap-{dn}/ic_launcher.png')
    icon(px, 0.5).save(f'{A}/res/mipmap-{dn}/ic_launcher_round.png')

def w(p, t):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    open(p, 'w', encoding='utf8').write(t.lstrip('\n'))
w(AND + '/settings.gradle', '''
pluginManagement { repositories { google(); mavenCentral(); gradlePluginPortal() } }
dependencyResolutionManagement { repositories { google(); mavenCentral() } }
rootProject.name = "ChurchPDF"
include ':app'
''')
w(AND + '/build.gradle', "plugins { id 'com.android.application' version '8.5.2' apply false }\n")
w(AND + '/gradle.properties', 'android.useAndroidX=true\norg.gradle.jvmargs=-Xmx4g\n')
w(AND + '/app/build.gradle', f'''
plugins {{ id 'com.android.application' }}
android {{
    namespace '{PKG}'
    compileSdk 34
    defaultConfig {{
        applicationId '{PKG}'
        minSdk 24
        targetSdk 34
        versionCode Integer.parseInt(System.getenv('GITHUB_RUN_NUMBER') ?: '1')
        versionName "{VERSION}"
    }}
    compileOptions {{ sourceCompatibility JavaVersion.VERSION_17; targetCompatibility JavaVersion.VERSION_17 }}
    androidResources {{ noCompress 'pdf' }}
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
java = open(os.path.join(HERE, 'MainActivity.java'), encoding='utf8').read().replace('__PKG__', PKG)
w(A + '/java/' + PKG.replace('.', '/') + '/MainActivity.java', java)
print('android project ready')
