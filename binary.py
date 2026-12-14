# After split.py: store each book file as raw bytes (data/<id>.bin) instead of base64 text,
# so the app downloads/loads a quarter less and skips decoding.
import base64, os, sys
out = sys.argv[1] if len(sys.argv) > 1 else '_site'
p = os.path.join(out, 'index.html')
h = open(p, encoding='utf8').read()
old = 'const r=await fetch("data/"+id+".b64");if(!r.ok)throw new Error("تعذر تحميل الملف");return (await r.text()).trim()}'
new = 'const r=await fetch("data/"+id+".bin");if(!r.ok)throw new Error("تعذر تحميل الملف");return await r.arrayBuffer()}'
assert h.count(old) == 1, 'loader not found'
h = h.replace(old, new)
assert 'if(s instanceof ArrayBuffer)return s;' in h, 'patch.py must run first'
open(p, 'w', encoding='utf8').write(h)
d = os.path.join(out, 'data'); n = 0
for f in os.listdir(d):
    if f.endswith('.b64'):
        b = base64.b64decode(open(os.path.join(d, f)).read())
        open(os.path.join(d, f[:-4] + '.bin'), 'wb').write(b)
        os.remove(os.path.join(d, f)); n += 1
print(n, 'files stored as binary')
