# After split.py: store each book file as raw bytes (data/<id>.bin) instead of base64 text,
# so the app downloads/loads a quarter less and skips decoding.
# Safe to run twice.
import base64, os, sys
out = sys.argv[1] if len(sys.argv) > 1 else '_site'
p = os.path.join(out, 'index.html')
h = open(p, encoding='utf8').read()
old = 'const r=await fetch("data/"+id+".b64");if(!r.ok)throw new Error("تعذر تحميل الملف");return (await r.text()).trim()}'
new = 'const r=await fetch("data/"+id+".bin");if(!r.ok)throw new Error("تعذر تحميل الملف");return await r.arrayBuffer()}'
assert 'if(s instanceof ArrayBuffer)return s;' in h, 'patch.py must run first'
if h.count(old) == 1:
    open(p, 'w', encoding='utf8').write(h.replace(old, new))
elif new not in h:
    sys.exit('loader not found - run split.py first')
d = os.path.join(out, 'data')
if not os.path.isdir(d):
    sys.exit('missing ' + d)
b64 = [f for f in os.listdir(d) if f.endswith('.b64')]
if b64:  # fresh split: drop any old .bin so no orphans are left
    for f in os.listdir(d):
        if f.endswith('.bin'):
            os.remove(os.path.join(d, f))
for f in b64:
    b = base64.b64decode(open(os.path.join(d, f)).read())
    open(os.path.join(d, f[:-4] + '.bin'), 'wb').write(b)
    os.remove(os.path.join(d, f))
if not any(f.endswith('.bin') for f in os.listdir(d)):
    sys.exit('no .b64 and no .bin files - run split.py')
print(len(b64), 'files stored as binary')
