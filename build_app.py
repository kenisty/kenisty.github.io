# Prepares the Android project (offline WebView app with every book inside)
# and the offline PC folder (one HTML file + icon + desktop-shortcut maker).
#   python3 build_app.py <patched Kenisty folder> <split site folder>
import os, re, shutil, sys, zipfile
from PIL import Image, ImageDraw

KDIR, SITE = sys.argv[1], sys.argv[2]
NAME = 'كنيستى My Church'
PKG = 'io.github.kenisty.church'
A = 'android/app/src/main'

# ---------- web files ----------
W = A + '/assets/www'
shutil.rmtree(W, ignore_errors=True)
shutil.copytree(SITE, W, ignore=shutil.ignore_patterns('.nojekyll', '*.ico'))

# pdf.js worker as its own file, not a 1 MB text block inside the page (less memory in the WebView)
_ix = os.path.join(W, 'index.html'); _h = open(_ix, encoding='utf8').read()
if '"data/"+id+".b64"' in _h:
    sys.exit('index.html still loads .b64 - run binary.py before build_app.py')
_data = os.path.join(W, 'data')
if not os.path.isdir(_data) or not any(f.endswith('.bin') for f in os.listdir(_data)):
    sys.exit('no data/*.bin in site - run split.py then binary.py before build_app.py')
_m = re.search(r'<script id="pdfjs-worker" type="text/plain">(.*?)</script>\n?', _h, flags=re.S)
if not _m:
    sys.exit('pdfjs-worker script tag not found in index.html')
open(os.path.join(W, 'pdf.worker.min.js'), 'w', encoding='utf8').write(_m.group(1))
_h = _h.replace(_m.group(0), '', 1)
_old = "pdfjsLib.GlobalWorkerOptions.workerSrc=URL.createObjectURL(new Blob([$('#pdfjs-worker').textContent],{type:'text/javascript'}));"
if _old not in _h:
    sys.exit('workerSrc line not found - patch.py version mismatch?')
_h = _h.replace(_old, "pdfjsLib.GlobalWorkerOptions.workerSrc='pdf.worker.min.js';", 1)
open(_ix, 'w', encoding='utf8').write(_h)

# ---------- icons: rounded square from the church photo ----------
src = Image.open(os.path.join(KDIR, 'icon.png')).convert('RGB')
s = min(src.size)
src = src.crop(((src.width - s) // 2, (src.height - s) // 2, (src.width + s) // 2, (src.height + s) // 2))
def rounded(px, r=0.22):
    im = src.resize((px * 4, px * 4), Image.LANCZOS).convert('RGBA')
    m = Image.new('L', im.size, 0)
    ImageDraw.Draw(m).rounded_rectangle((0, 0, im.width - 1, im.height - 1), radius=int(im.width * r), fill=255)
    im.putalpha(m)
    return im.resize((px, px), Image.LANCZOS)
for d, px in {'mdpi': 48, 'hdpi': 72, 'xhdpi': 96, 'xxhdpi': 144, 'xxxhdpi': 192}.items():
    os.makedirs(f'{A}/res/mipmap-{d}', exist_ok=True)
    rounded(px).save(f'{A}/res/mipmap-{d}/ic_launcher.png')
    rounded(px, 0.5).save(f'{A}/res/mipmap-{d}/ic_launcher_round.png')

# ---------- android project ----------
J = f'{A}/java/' + PKG.replace('.', '/')
os.makedirs(J, exist_ok=True); os.makedirs(A + '/res/values', exist_ok=True)
def w(p, t): open(p, 'w', encoding='utf8').write(t.lstrip('\n'))
w('android/settings.gradle', '''
pluginManagement { repositories { google(); mavenCentral(); gradlePluginPortal() } }
dependencyResolutionManagement { repositories { google(); mavenCentral() } }
rootProject.name = "Kenisty"
include ':app'
''')
w('android/build.gradle', "plugins { id 'com.android.application' version '8.5.2' apply false }\n")
w('android/gradle.properties', 'android.useAndroidX=true\norg.gradle.jvmargs=-Xmx3g\n')
w('android/app/build.gradle', f'''
plugins {{ id 'com.android.application' }}
android {{
    namespace '{PKG}'
    compileSdk 34
    defaultConfig {{
        applicationId '{PKG}'
        minSdk 24
        targetSdk 34
        versionCode Integer.parseInt(System.getenv('GITHUB_RUN_NUMBER') ?: '1')
        versionName "1.${{System.getenv('GITHUB_RUN_NUMBER') ?: '0'}}"
    }}
    compileOptions {{ sourceCompatibility JavaVersion.VERSION_17; targetCompatibility JavaVersion.VERSION_17 }}
    androidResources {{ noCompress 'bin' }}
    signingConfigs {{ release {{
        storeFile file(System.getenv('KS_FILE') ?: 'missing.p12'); storeType 'pkcs12'
        storePassword System.getenv('KS_PASS'); keyAlias 'kenisty'; keyPassword System.getenv('KS_PASS')
    }} }}
    buildTypes {{ release {{ minifyEnabled false; signingConfig signingConfigs.release }} }}
    lint {{ checkReleaseBuilds false; abortOnError false }}
}}
dependencies {{ implementation 'androidx.webkit:webkit:1.11.0' }}
''')
w(A + '/res/values/strings.xml', f'<resources><string name="app_name">{NAME}</string></resources>\n')
w(A + '/AndroidManifest.xml', '''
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
    </application>
</manifest>
''')
w(J + '/MainActivity.java', f'''
package {PKG};

import android.app.Activity;
import android.app.AlertDialog;
import android.content.ClipData;
import android.content.ClipboardManager;
import android.content.SharedPreferences;
import android.content.Intent;
import android.content.pm.ActivityInfo;
import android.graphics.Color;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.view.View;
import android.view.ViewGroup;
import android.webkit.RenderProcessGoneDetail;
import java.io.PrintWriter;
import java.io.StringWriter;
import android.view.Window;
import android.view.WindowManager;
import android.webkit.JavascriptInterface;
import android.webkit.WebResourceRequest;
import android.webkit.WebResourceResponse;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import androidx.webkit.WebViewAssetLoader;

public class MainActivity extends Activity {{
    private static final String HOST = "appassets.androidplatform.net";
    private WebView web;
    private volatile boolean full = false;

    @Override
    protected void onCreate(Bundle b) {{
        super.onCreate(b);
        final SharedPreferences sp = getSharedPreferences("crash", MODE_PRIVATE);
        Thread.setDefaultUncaughtExceptionHandler((t, e) -> {{
            StringWriter sw = new StringWriter(); e.printStackTrace(new PrintWriter(sw));
            sp.edit().putString("last", sw.toString()).commit();
            android.os.Process.killProcess(android.os.Process.myPid()); System.exit(10);
        }});
        final String last = sp.getString("last", null);
        if (last != null) {{
            sp.edit().remove("last").apply();
            new AlertDialog.Builder(this).setTitle("حدث خطأ في المرة السابقة")
                .setMessage(last.length() > 2500 ? last.substring(0, 2500) : last)
                .setPositiveButton("نسخ الرسالة", (d, i) -> ((ClipboardManager) getSystemService(CLIPBOARD_SERVICE)).setPrimaryClip(ClipData.newPlainText("crash", last)))
                .setNegativeButton("إغلاق", null).show();
        }}
        Window w = getWindow();
        w.setStatusBarColor(Color.parseColor("#7d5a2a"));
        w.setNavigationBarColor(Color.parseColor("#fdf8ea"));
        if (Build.VERSION.SDK_INT >= 28) {{
            WindowManager.LayoutParams lp = w.getAttributes();
            lp.layoutInDisplayCutoutMode = WindowManager.LayoutParams.LAYOUT_IN_DISPLAY_CUTOUT_MODE_SHORT_EDGES;
            w.setAttributes(lp);
        }}
        final WebViewAssetLoader loader = new WebViewAssetLoader.Builder()
            .addPathHandler("/assets/", new WebViewAssetLoader.AssetsPathHandler(this)).build();
        web = new WebView(this);
        web.setBackgroundColor(Color.parseColor("#fdf8ea"));
        WebSettings s = web.getSettings();
        s.setJavaScriptEnabled(true);
        s.setDomStorageEnabled(true);
        s.setSupportZoom(false);
        s.setAllowFileAccess(false);
        s.setMediaPlaybackRequiresUserGesture(true);
        s.setTextZoom(100);
        web.setWebViewClient(new WebViewClient() {{
            @Override
            public WebResourceResponse shouldInterceptRequest(WebView v, WebResourceRequest r) {{
                return loader.shouldInterceptRequest(r.getUrl());
            }}
            @Override
            public boolean onRenderProcessGone(WebView v, RenderProcessGoneDetail d) {{
                // the page ran out of memory: start the page again instead of closing the app
                ViewGroup p = (ViewGroup) v.getParent(); if (p != null) p.removeView(v);
                v.destroy(); if (v == web) web = null;
                long now = System.currentTimeMillis();
                if (now - sp.getLong("gone", 0) > 15000) {{ sp.edit().putLong("gone", now).apply(); recreate(); }}
                else {{ sp.edit().putString("last", "WebView renderer stopped twice (out of memory?)").commit(); finish(); }}
                return true;
            }}
            @Override
            public boolean shouldOverrideUrlLoading(WebView v, WebResourceRequest r) {{
                Uri u = r.getUrl();
                if (HOST.equals(u.getHost())) return false;
                try {{ startActivity(new Intent(Intent.ACTION_VIEW, u)); }} catch (Exception e) {{ }}
                return true;
            }}
        }});
        web.addJavascriptInterface(new Bridge(), "AndroidApp");
        setContentView(web);
        if (b != null) web.restoreState(b);
        else web.loadUrl("https://" + HOST + "/assets/www/index.html");
    }}

    @Override protected void onSaveInstanceState(Bundle o) {{ super.onSaveInstanceState(o); if (web != null) web.saveState(o); }}
    @Override protected void onPause() {{ super.onPause(); if (web != null) web.onPause(); }}
    @Override protected void onResume() {{ super.onResume(); if (web != null) web.onResume(); }}

    @Override
    public void onBackPressed() {{
        if (web != null && web.canGoBack()) web.goBack(); else super.onBackPressed();
    }}

    @Override
    public void onWindowFocusChanged(boolean f) {{
        super.onWindowFocusChanged(f);
        if (f && full) immersive(true);
    }}

    private void immersive(boolean on) {{
        full = on;
        View d = getWindow().getDecorView();
        d.setSystemUiVisibility(on
            ? View.SYSTEM_UI_FLAG_IMMERSIVE_STICKY | View.SYSTEM_UI_FLAG_FULLSCREEN
              | View.SYSTEM_UI_FLAG_HIDE_NAVIGATION | View.SYSTEM_UI_FLAG_LAYOUT_STABLE
              | View.SYSTEM_UI_FLAG_LAYOUT_FULLSCREEN | View.SYSTEM_UI_FLAG_LAYOUT_HIDE_NAVIGATION
            : View.SYSTEM_UI_FLAG_VISIBLE);
    }}

    class Bridge {{
        @JavascriptInterface public boolean isFull() {{ return full; }}
        @JavascriptInterface public void setFull(final boolean on) {{ runOnUiThread(() -> immersive(on)); }}
        @JavascriptInterface public void keepOn(final boolean on) {{
            runOnUiThread(() -> {{
                if (on) getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
                else getWindow().clearFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
            }});
        }}
        @JavascriptInterface
        public void orient(final String o) {{
            runOnUiThread(() -> {{
                if ("landscape".equals(o)) setRequestedOrientation(ActivityInfo.SCREEN_ORIENTATION_SENSOR_LANDSCAPE);
                else if ("portrait".equals(o)) setRequestedOrientation(ActivityInfo.SCREEN_ORIENTATION_SENSOR_PORTRAIT);
                else setRequestedOrientation(ActivityInfo.SCREEN_ORIENTATION_UNSPECIFIED);
                if (full) immersive(true);
            }});
        }}
    }}
}}
''')

# ---------- offline PC folder ----------
D = 'pack/Kenisty'
shutil.rmtree('pack', ignore_errors=True); os.makedirs(D)
for _f in ('Kenisty.html', 'Kenisty.ico', 'icon.png'):
    _p = os.path.join(KDIR, _f)
    if not os.path.isfile(_p):
        sys.exit('missing ' + _p)
    shutil.copy(_p, os.path.join(D, _f))
bat = ['@echo off',
       'rem Creates a "My Church" shortcut on your Desktop that opens this offline copy.',
       'set "DIR=%~dp0"',
       "powershell -NoProfile -ExecutionPolicy Bypass -Command \"$d=[Environment]::GetFolderPath('Desktop'); "
       "$s=(New-Object -ComObject WScript.Shell).CreateShortcut((Join-Path $d 'My Church.lnk')); "
       "$s.TargetPath='%DIR%Kenisty.html'; $s.IconLocation='%DIR%Kenisty.ico'; $s.WorkingDirectory='%DIR%'; "
       "$s.Description='My Church - offline'; $s.Save()\"",
       'echo.', 'echo  The "My Church" shortcut is now on your Desktop.',
       'echo  Keep this folder where it is - the shortcut opens it from here.', 'echo.', 'pause']
open(D + '/Create Desktop Shortcut.bat', 'w', newline='').write('\r\n'.join(bat) + '\r\n')
rd = ['My Church - offline (no internet needed)', '',
      '1. Put this "Kenisty" folder where you want to keep it (for example Documents or D:\\).',
      '2. Double-click "Create Desktop Shortcut.bat" once.',
      '3. Open "My Church" from your Desktop. It opens in Chrome or Edge.', '',
      'Everything is inside the one file "Kenisty.html".',
      'If you move the folder later, run "Create Desktop Shortcut.bat" again.']
open(D + '/README.txt', 'w', newline='').write('\r\n'.join(rd) + '\r\n')
with zipfile.ZipFile('Kenisty-PC.zip', 'w', zipfile.ZIP_DEFLATED, compresslevel=6) as z:
    for f in sorted(os.listdir(D)):
        z.write(os.path.join(D, f), 'Kenisty/' + f)
print('android project ready; Kenisty-PC.zip', round(os.path.getsize('Kenisty-PC.zip') / 1048576, 1), 'MB')
