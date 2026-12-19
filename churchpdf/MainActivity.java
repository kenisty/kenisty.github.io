package __PKG__;

import android.annotation.TargetApi;
import android.app.Activity;
import android.app.AlertDialog;
import android.content.ClipData;
import android.content.ClipboardManager;
import android.content.ContentResolver;
import android.content.ContentValues;
import android.content.Intent;
import android.content.SharedPreferences;
import android.content.pm.ActivityInfo;
import android.content.res.AssetFileDescriptor;
import android.graphics.Bitmap;
import android.graphics.BitmapFactory;
import android.graphics.Color;
import android.graphics.Paint;
import android.graphics.Rect;
import android.graphics.pdf.PdfDocument;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.os.Environment;
import android.provider.MediaStore;
import android.util.Base64;
import android.view.View;
import android.view.ViewGroup;
import android.view.Window;
import android.view.WindowManager;
import android.webkit.JavascriptInterface;
import android.webkit.RenderProcessGoneDetail;
import android.webkit.WebResourceRequest;
import android.webkit.WebResourceResponse;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.Toast;
import androidx.core.content.FileProvider;
import androidx.webkit.WebViewAssetLoader;
import java.io.File;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.io.PrintWriter;
import java.io.StringWriter;
import java.util.HashMap;
import java.util.Map;

public class MainActivity extends Activity {
    private static final String HOST = "appassets.androidplatform.net";
    private WebView web;
    private volatile boolean full = false;

    @Override
    protected void onCreate(Bundle b) {
        super.onCreate(b);
        final SharedPreferences sp = getSharedPreferences("crash", MODE_PRIVATE);
        Thread.setDefaultUncaughtExceptionHandler((t, e) -> {
            StringWriter sw = new StringWriter(); e.printStackTrace(new PrintWriter(sw));
            sp.edit().putString("last", sw.toString()).commit();
            android.os.Process.killProcess(android.os.Process.myPid()); System.exit(10);
        });
        final String last = sp.getString("last", null);
        if (last != null) {
            sp.edit().remove("last").apply();
            new AlertDialog.Builder(this).setTitle("حدث خطأ في المرة السابقة")
                .setMessage(last.length() > 2500 ? last.substring(0, 2500) : last)
                .setPositiveButton("نسخ الرسالة", (d, i) -> ((ClipboardManager) getSystemService(CLIPBOARD_SERVICE)).setPrimaryClip(ClipData.newPlainText("crash", last)))
                .setNegativeButton("إغلاق", null).show();
        }
        Window w = getWindow();
        w.setStatusBarColor(Color.parseColor("#7d5a2a"));
        w.setNavigationBarColor(Color.parseColor("#fdf8ea"));
        if (Build.VERSION.SDK_INT >= 28) {
            WindowManager.LayoutParams lp = w.getAttributes();
            lp.layoutInDisplayCutoutMode = WindowManager.LayoutParams.LAYOUT_IN_DISPLAY_CUTOUT_MODE_SHORT_EDGES;
            w.setAttributes(lp);
        }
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
        web.setWebViewClient(new WebViewClient() {
            @Override
            public WebResourceResponse shouldInterceptRequest(WebView v, WebResourceRequest r) {
                Uri u = r.getUrl();
                String p = u.getPath();
                if (HOST.equals(u.getHost()) && p != null && p.startsWith("/assets/www/data/") && p.endsWith(".pdf")) {
                    WebResourceResponse x = pdfResponse(p.substring("/assets/".length()), r.getRequestHeaders());
                    if (x != null) return x;
                }
                return loader.shouldInterceptRequest(u);
            }
            @Override
            public boolean onRenderProcessGone(WebView v, RenderProcessGoneDetail d) {
                ViewGroup g = (ViewGroup) v.getParent(); if (g != null) g.removeView(v);
                v.destroy(); if (v == web) web = null;
                long now = System.currentTimeMillis();
                if (now - sp.getLong("gone", 0) > 15000) { sp.edit().putLong("gone", now).apply(); recreate(); }
                else { sp.edit().putString("last", "WebView renderer stopped twice (out of memory?)").commit(); finish(); }
                return true;
            }
            @Override
            public boolean shouldOverrideUrlLoading(WebView v, WebResourceRequest r) {
                Uri u = r.getUrl();
                if (HOST.equals(u.getHost())) return false;
                try { startActivity(new Intent(Intent.ACTION_VIEW, u)); } catch (Exception e) { }
                return true;
            }
        });
        web.addJavascriptInterface(new Bridge(), "AndroidApp");
        setContentView(web);
        if (b != null) web.restoreState(b);
        else web.loadUrl("https://" + HOST + "/assets/www/index.html");
    }

    // A book PDF, served in pieces (HTTP range requests) so big books open fast and use little memory.
    private WebResourceResponse pdfResponse(String asset, Map<String, String> hdr) {
        try {
            AssetFileDescriptor afd = getAssets().openFd(asset);
            long len = afd.getLength();
            long a = 0, z = len - 1;
            boolean range = false;
            String rg = null;
            if (hdr != null) for (Map.Entry<String, String> e : hdr.entrySet())
                if ("range".equalsIgnoreCase(e.getKey())) rg = e.getValue();
            if (rg != null && rg.startsWith("bytes=")) {
                try {
                    String[] q = rg.substring(6).split(",")[0].split("-", 2);
                    if (q[0].trim().length() > 0) {
                        a = Long.parseLong(q[0].trim());
                        if (q.length > 1 && q[1].trim().length() > 0) z = Math.min(len - 1, Long.parseLong(q[1].trim()));
                    } else if (q.length > 1) {
                        a = Math.max(0, len - Long.parseLong(q[1].trim()));
                    }
                    range = a <= z && a < len;
                } catch (NumberFormatException ex) { range = false; }
            }
            if (!range) { a = 0; z = len - 1; }
            InputStream in = afd.createInputStream();
            long skip = a;
            while (skip > 0) { long k = in.skip(skip); if (k <= 0) break; skip -= k; }
            long count = z - a + 1;
            Map<String, String> h = new HashMap<>();
            h.put("Accept-Ranges", "bytes");
            h.put("Content-Length", String.valueOf(count));
            h.put("Cache-Control", "no-store");
            if (range) h.put("Content-Range", "bytes " + a + "-" + z + "/" + len);
            return new WebResourceResponse("application/pdf", null, range ? 206 : 200, range ? "Partial Content" : "OK", h, new Limited(in, count));
        } catch (IOException e) {
            return null;
        }
    }

    static class Limited extends InputStream {
        private final InputStream in; private long left;
        Limited(InputStream in, long n) { this.in = in; this.left = n; }
        @Override public int read() throws IOException { if (left <= 0) return -1; int c = in.read(); if (c >= 0) left--; return c; }
        @Override public int read(byte[] b, int off, int len) throws IOException {
            if (left <= 0) return -1; int n = in.read(b, off, (int) Math.min(len, left)); if (n > 0) left -= n; return n; }
        @Override public void close() throws IOException { in.close(); }
    }

    @Override protected void onSaveInstanceState(Bundle o) { super.onSaveInstanceState(o); if (web != null) web.saveState(o); }
    @Override protected void onPause() { super.onPause(); if (web != null) web.onPause(); }
    @Override protected void onResume() { super.onResume(); if (web != null) web.onResume(); }

    @Override
    public void onBackPressed() {
        if (web != null && web.canGoBack()) web.goBack(); else super.onBackPressed();
    }

    @Override
    public void onWindowFocusChanged(boolean f) {
        super.onWindowFocusChanged(f);
        if (f && full) immersive(true);
    }

    private void immersive(boolean on) {
        full = on;
        View d = getWindow().getDecorView();
        d.setSystemUiVisibility(on
            ? View.SYSTEM_UI_FLAG_IMMERSIVE_STICKY | View.SYSTEM_UI_FLAG_FULLSCREEN
              | View.SYSTEM_UI_FLAG_HIDE_NAVIGATION | View.SYSTEM_UI_FLAG_LAYOUT_STABLE
              | View.SYSTEM_UI_FLAG_LAYOUT_FULLSCREEN | View.SYSTEM_UI_FLAG_LAYOUT_HIDE_NAVIGATION
            : View.SYSTEM_UI_FLAG_VISIBLE);
    }

    // ---------- sharing and saving ----------
    private static String safe(String s) {
        String t = s == null ? "" : s.replaceAll("[\\\\/:*?\"<>|]", " ").trim();
        return t.isEmpty() ? "book" : t;
    }
    private static boolean okId(String id) { return id != null && id.matches("b\\d{3}"); }
    private File shareDir() { File d = new File(getCacheDir(), "share"); d.mkdirs(); return d; }
    private static void copy(InputStream in, OutputStream o) throws IOException {
        byte[] b = new byte[1 << 16]; int n; while ((n = in.read(b)) > 0) o.write(b, 0, n);
    }
    private void msg(final String m) {
        runOnUiThread(() -> {
            if (web != null) web.evaluateJavascript("window.__appMsg&&window.__appMsg(" + org.json.JSONObject.quote(m) + ")", null);
            else Toast.makeText(this, m, Toast.LENGTH_LONG).show();
        });
    }
    private void shareFile(File f, String type) {
        try {
            Uri uri = FileProvider.getUriForFile(this, getPackageName() + ".files", f);
            Intent i = new Intent(Intent.ACTION_SEND);
            i.setType(type);
            i.putExtra(Intent.EXTRA_STREAM, uri);
            i.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION);
            i.setClipData(ClipData.newRawUri("", uri));
            startActivity(Intent.createChooser(i, "مشاركة"));
        } catch (Exception e) { msg("تعذّرت المشاركة"); }
    }
    private File copyBook(String id, String name) throws IOException {
        File dir = shareDir();
        File f = new File(dir, safe(name) + ".pdf");
        File[] old = dir.listFiles();
        if (old != null) for (File x : old) if (!x.getName().equals(f.getName())) x.delete();
        if (f.exists() && f.length() > 0) return f;
        File tmp = new File(dir, id + ".part");
        try (InputStream in = getAssets().open("www/data/" + id + ".pdf"); OutputStream o = new FileOutputStream(tmp)) { copy(in, o); }
        if (!tmp.renameTo(f)) throw new IOException("rename");
        return f;
    }
    @TargetApi(29)
    private void saveToDownloads(String id, String name) throws IOException {
        ContentValues v = new ContentValues();
        v.put(MediaStore.MediaColumns.DISPLAY_NAME, safe(name) + ".pdf");
        v.put(MediaStore.MediaColumns.MIME_TYPE, "application/pdf");
        v.put(MediaStore.MediaColumns.RELATIVE_PATH, Environment.DIRECTORY_DOWNLOADS + "/Church PDF");
        v.put(MediaStore.MediaColumns.IS_PENDING, 1);
        ContentResolver cr = getContentResolver();
        Uri uri = cr.insert(MediaStore.Downloads.EXTERNAL_CONTENT_URI, v);
        if (uri == null) throw new IOException("insert");
        try (InputStream in = getAssets().open("www/data/" + id + ".pdf"); OutputStream o = cr.openOutputStream(uri)) {
            if (o == null) throw new IOException("open");
            copy(in, o);
        }
        v.clear();
        v.put(MediaStore.MediaColumns.IS_PENDING, 0);
        cr.update(uri, v, null, null);
    }

    class Bridge {
        @JavascriptInterface public boolean isFull() { return full; }
        @JavascriptInterface public void setFull(final boolean on) { runOnUiThread(() -> immersive(on)); }
        @JavascriptInterface public void keepOn(final boolean on) {
            runOnUiThread(() -> {
                if (on) getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
                else getWindow().clearFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
            });
        }
        @JavascriptInterface
        public void orient(final String o) {
            runOnUiThread(() -> {
                if ("landscape".equals(o)) setRequestedOrientation(ActivityInfo.SCREEN_ORIENTATION_SENSOR_LANDSCAPE);
                else if ("portrait".equals(o)) setRequestedOrientation(ActivityInfo.SCREEN_ORIENTATION_SENSOR_PORTRAIT);
                else setRequestedOrientation(ActivityInfo.SCREEN_ORIENTATION_UNSPECIFIED);
                if (full) immersive(true);
            });
        }
        @JavascriptInterface
        public void sharePdf(final String id, final String name) {
            if (!okId(id)) return;
            new Thread(() -> {
                try { final File f = copyBook(id, name); runOnUiThread(() -> shareFile(f, "application/pdf")); }
                catch (Exception e) { msg("تعذّر تجهيز الكتاب للمشاركة"); }
            }).start();
        }
        @JavascriptInterface
        public void savePdf(final String id, final String name) {
            if (!okId(id)) return;
            if (Build.VERSION.SDK_INT < 29) { sharePdf(id, name); return; }
            new Thread(() -> {
                try { saveToDownloads(id, name); msg("تم حفظ الكتاب في التنزيلات: Download/Church PDF"); }
                catch (Exception e) { msg("تعذّر حفظ الكتاب"); }
            }).start();
        }
        @JavascriptInterface
        public void sharePage(final String b64, final String name, final boolean pdf, final double w, final double h) {
            new Thread(() -> {
                try {
                    byte[] img = Base64.decode(b64, Base64.DEFAULT);
                    File dir = shareDir();
                    File f; String type;
                    if (pdf) {
                        f = new File(dir, safe(name) + ".pdf");
                        Bitmap bm = BitmapFactory.decodeByteArray(img, 0, img.length);
                        int pw = Math.max(1, (int) Math.round(w)), ph = Math.max(1, (int) Math.round(h));
                        PdfDocument doc = new PdfDocument();
                        PdfDocument.Page pg = doc.startPage(new PdfDocument.PageInfo.Builder(pw, ph, 1).create());
                        pg.getCanvas().drawBitmap(bm, null, new Rect(0, 0, pw, ph), new Paint(Paint.FILTER_BITMAP_FLAG));
                        doc.finishPage(pg);
                        try (FileOutputStream o = new FileOutputStream(f)) { doc.writeTo(o); }
                        doc.close();
                        bm.recycle();
                        type = "application/pdf";
                    } else {
                        f = new File(dir, safe(name) + ".jpg");
                        try (FileOutputStream o = new FileOutputStream(f)) { o.write(img); }
                        type = "image/jpeg";
                    }
                    final File ff = f; final String tt = type;
                    runOnUiThread(() -> shareFile(ff, tt));
                } catch (Exception e) { msg("تعذّرت المشاركة"); }
            }).start();
        }
    }
}
