# Turns the single offline Kenisty.html into a website:
# index.html (the app) + data/<id>.b64 (each book, index, text view and font),
# so the phone downloads only the book it opens.
import re, os, sys, json

src = sys.argv[1] if len(sys.argv) > 1 else 'Kenisty/Kenisty.html'
out = sys.argv[2] if len(sys.argv) > 2 else '_site'
os.makedirs(out + '/data', exist_ok=True)
s = open(src, encoding='utf8').read()

ids = []
def cut(m):
    i = m.group(1)
    if i == 'pdfjs-worker':
        return m.group(0)
    open('%s/data/%s.b64' % (out, i), 'w').write(m.group(2).strip())
    ids.append(i)
    return ''
s = re.sub(r'<script id="([^"]+)" type="application/octet-stream">(.*?)</script>\n?', cut, s, flags=re.S)
if not ids:
    sys.exit('no data scripts matched - check the <script id="..." type="application/octet-stream"> markup')
left = [m for m in re.findall(r'<script\b[^>]*application/octet-stream[^>]*>', s) if 'pdfjs-worker' not in m]
if left:
    sys.exit('data scripts left inline (not cut): %d, first: %s' % (len(left), left[0][:80]))

def rep(old, new):
    global s
    if old not in s:
        sys.exit('pattern not found: ' + old[:70])
    s = s.replace(old, new, 1)

loader = ('const DATA_IDS=new Set(%s);\n'
          'async function blob(id){if(!DATA_IDS.has(id))return null;const r=await fetch("data/"+id+".b64");'
          'if(!r.ok)throw new Error("تعذر تحميل الملف");return (await r.text()).trim()}\n') % json.dumps(ids)
rep("const META=JSON.parse($('#meta').textContent);", "const META=JSON.parse($('#meta').textContent);\n" + loader)
rep("const el=document.getElementById(f.files[w]);if(!el)continue;", "const t=await blob(f.files[w]);if(t==null)continue;")
rep("new FontFace(fam,b64buf(el.textContent.trim())", "new FontFace(fam,b64buf(t)")
rep("const el=document.getElementById(id);if(!el)return null;const buf=b64buf(el.textContent.trim());",
    "const t=await blob(id);if(t==null)return null;const buf=b64buf(t);")
rep("new Uint8Array(b64buf($('#pdf-'+R.id).textContent.trim()))", "new Uint8Array(b64buf(await blob('pdf-'+R.id)))")
rep("const hasTv=id=>!!document.getElementById('tv-'+id);", "const hasTv=id=>DATA_IDS.has('tv-'+id);")

open(out + '/index.html', 'w', encoding='utf8').write(s)
for f in os.listdir('Kenisty') if os.path.isdir('Kenisty') else []:
    if f.endswith(('.png', '.ico')):
        open(out + '/' + f, 'wb').write(open('Kenisty/' + f, 'rb').read())
open(out + '/.nojekyll', 'w').write('')
print('index.html', os.path.getsize(out + '/index.html') // 1024, 'KB;', len(ids), 'data files')
