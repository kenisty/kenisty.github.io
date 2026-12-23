# titles: remove Word's shadow, restore gradient fills, mark Arabic letters
import re,io,base64,hashlib
import numpy as np
from PIL import Image
from lib21 import nums
CA={}
def dec(b):return Image.open(io.BytesIO(base64.b64decode(re.sub(r'\s','',b))))
def enc(im):
    o=io.BytesIO();im.save(o,'WEBP',lossless=True,quality=70,method=4,exact=False);return base64.b64encode(o.getvalue()).decode()
def clean(mb,cb,flat,hpt,wpt):
    """-> None (leave), '' (pure shadow: drop), or base64 webp RGBA without the shadow"""
    k=(hashlib.md5(mb.encode()).digest(),hashlib.md5(cb.encode()).digest(),flat)
    if k in CA:return CA[k]
    CA[k]=r=_clean(mb,cb,flat,hpt,wpt);return r
def _clean(mb,cb,flat,hpt,wpt):
    m=dec(mb).convert('L');c=dec(cb).convert('RGB')
    if m.size!=c.size:return None
    a=np.asarray(m).astype(np.float32)/255;q=np.asarray(c).astype(np.float32);L=q.max(2);on=a>.012;n=int(on.sum())
    if n<30:return None
    solid=a>.93;ns=int(solid.sum());dark=on&(L<26)
    if ns<n*.02:return '' if dark.sum()>.93*n else None                  # only a shadow
    if solid.mean()>(.5 if hpt<75 else .3) or hpt>130:return None        # a picture
    ys,xs=np.where(a>.5);k=solid[ys.min():ys.max()+1,xs.min():xs.max()+1]
    if .8<k.shape[1]/k.shape[0]<1.25 and k.shape[0]>12:                    # a cross or an ornament (same left and right) keeps its own drawing
        v=k[:,::-1];u=(k|v).sum()
        if u and (k&v).sum()/u>.8:flat=False
    cs=q[solid];Ls=cs.max(1);cL=float(np.percentile(Ls,60))
    halo=on&(a<.4);hs=halo.sum()/n;low=on&(a<.62)&(L<26)
    if hs>.27 or (cL>45 and low.sum()>.2*n):
        z=on&(a>.15)&(a<.45);black=(not z.any()) or float(np.median(L[z]))<30
        if cL>45 and black and low.sum()>.12*n:                                    # black shadow behind coloured letters
            t=min(max(float(np.percentile(a[low],97)),.15),.55);al=np.clip((a-t)/(1-t),0,1)
            al=np.maximum(al,np.where(a<.97,np.minimum(1,a*np.clip(L/cL,0,1)),a));al[(L<18)&(a<t+.08)]=0
        else:al=np.clip((a-.5)/.4,0,1) if not black else np.clip((a-.45)/.45,0,1)                                 # coloured glow, or black letters
        al=np.where(a>.93,1,al)
    else:al=a.copy()
    al[al<.03]=0;out=q.copy()
    if flat:
        e=cs[Ls>max(40,cL*.6)];one=True
        if len(e)>20:one=float((e/e.max(1,keepdims=True)).std(0).max())<.2
        if one:
            k=np.median(cs[Ls>=np.percentile(Ls,55)],0)
            if k[0]>90 and k[1]<.33*k[0] and k[2]<.33*k[0]:k=(192,0,0)      # standard red
            elif max(k)<60:k=(0,0,0)
            out[:]=k
    if al is not None and not flat and hs<=.27 and low.sum()<=.2*n:return None
    r=np.dstack([out.round().clip(0,255),(al*255).round()]).astype(np.uint8);r[r[...,3]==0]=0
    return enc(Image.fromarray(r,'RGBA'))
MK=re.compile(r'<mask id="([^"]+)">\s*(<g transform="matrix\(([^)]*)\)">)?\s*<image id="[^"]*" width="(\d+)" height="(\d+)" xlink:href="data:image/\w+;base64,([^"]+)"/>\s*(?:</g>)?\s*</mask>\n?')
def resolve(s):
    """mupdf reuses pictures with <use>; give every use its own picture again"""
    I={m[1]:m[0] for m in re.finditer(r'<image id="([^"]+)" [^>]*/>',s)}
    return re.sub(r'<use xlink:href="#(image_\d+)"[^>]*/>',lambda m:re.sub(r' id="[^"]+"','',I[m[1]]).replace('<image ','<image id="%s_u" '%m[1],1) if m[1] in I else m[0],s)
def titles(s,flat,red=(),orn=()):
    s=resolve(s);M={};info=[]
    for m in MK.finditer(s):M[m[1]]=(m[6],nums(m[3]) if m[3] else [1,0,0,1,0,0],int(m[4]),int(m[5]))
    gone=set()
    def g(m):
        k=M.get(m[1])
        if not k:return m[0]
        mb,mt,w,h=k
        if any(abs(mt[4]-o_[0])<3 and abs(mt[5]-o_[1])<3 for o_ in orn):gone.add(m[1]);return '<g></g>'
        if not(abs(abs(mt[0])-.36)*w<1.3 and abs(abs(mt[3])-.36)*h<1.3 and w*h>150):return m[0]   # Word draws text effects at 200 dots per inch
        r=clean(mb,m[6],flat,h*abs(mt[3]),w*abs(mt[0]))
        hit=lambda b:any(b[0]<z[2] and b[2]>z[0] and b[1]<z[3]+12 and b[3]>z[1] for z in red)
        bx=(mt[4]+20*mt[0],mt[5]+h*mt[3]*.3,mt[4]+(w-20)*mt[0],mt[5]+h*mt[3]*.7)
        if red and hit(bx) and (np.asarray(dec(mb).convert('L'))>200).mean()<.004:r=''
        if r is None:return m[0]
        gone.add(m[1]);t=nums(m[3]) if m[3] else [1,0,0,1,0,0];info.append([round(v,1) for v in(t[4],t[5],t[4]+w*t[0],t[5]+h*t[3])])
        if r=='':return '<g></g>' 
        return '<g>\n%s<image width="%s" height="%s" xlink:href="data:image/webp;base64,%s"/>\n%s</g>'%((m[2] or '')+('\n' if m[2] else ''),m[4],m[5],r,'</g>\n' if m[2] else '')
    s=re.sub(r'<g mask="url\(#([^)]+)\)">\s*(<g transform="matrix\(([^)]*)\)">)?\s*<image id="[^"]*" width="(\d+)" height="(\d+)" xlink:href="data:image/\w+;base64,([^"]+)"/>\s*(?:</g>\s*)?</g>',g,s)
    if gone:s=MK.sub(lambda m:'' if m[1] in gone and s.count('url(#%s)'%m[1])==0 else m[0],s)
    return s,info
def fn(d,x):
    T=d.xref_get_key(x,'FunctionType')[1]
    if T=='2':
        c0=nums(d.xref_get_key(x,'C0')[1]) or [0,0,0];c1=nums(d.xref_get_key(x,'C1')[1]) or [1,1,1];return [(0,c0),(1,c1)]
    if T=='3':
        fs=[int(v) for v in re.findall(r'(\d+) 0 R',d.xref_get_key(x,'Functions')[1])];b=[0]+nums(d.xref_get_key(x,'Bounds')[1])+[1];e=nums(d.xref_get_key(x,'Encode')[1]);o=[]
        for i,k in enumerate(fs):
            st=fn(d,k)
            if e[2*i]>e[2*i+1]:st=[(1-p,c) for p,c in reversed(st)]
            o+=[(b[i]+p*(b[i+1]-b[i]),c) for p,c in st]
        return o
    if T=='0':
        n=int(nums(d.xref_get_key(x,'Size')[1])[0]);v=d.xref_stream(x);k=max(1,n//64);R=nums(d.xref_get_key(x,'Range')[1]);bps=int(d.xref_get_key(x,'BitsPerSample')[1]);assert bps==8
        return [(i/(n-1),[v[i*3+j]/255 for j in range(3)]) for i in sorted(set(list(range(0,n,k))+[n-1]))]
    raise ValueError(T)
def gradients(d,g,s):
    c=g.read_contents().decode('latin1');N=re.findall(r'/Pattern cs\s*/(\S+) scn',c)
    if not N:return s,[]
    H=g.rect.height;Q=[]
    for x in N:
        q=d.xref_get_key(g.xref,'Resources/Pattern/'+x)
        xr=int(q[1].split()[0])
        if d.xref_get_key(xr,'PatternType')[1]!='2':continue
        C=nums(d.xref_get_key(xr,'Shading/Coords')[1]);m=d.xref_get_key(xr,'Matrix');M=nums(m[1]) if m[0]=='array' else [1,0,0,1,0,0]
        P=[(M[0]*C[i]+M[2]*C[i+1]+M[4],H-(M[1]*C[i]+M[3]*C[i+1]+M[5])) for i in(0,2)]
        Q.append((P,fn(d,int(d.xref_get_key(xr,'Shading/Function')[1].split()[0]))))
    R=re.compile(r'<image x="([^"]*)" y="([^"]*)" width="([^"]*)" height="([^"]*)" xlink:href="data:image/png[^"]*"/>')
    if len(R.findall(s))!=len(Q):raise ValueError('gradient count %d %d page %d'%(len(R.findall(s)),len(Q),g.number+1))
    B=[];K=[]
    def main(st):
        c=[x for _,x in st if min(x)<.8 and max(x)>.2] or [x for _,x in st];c=[sum(x[j] for x in c)/len(c) for j in range(3)]
        if max(c)-min(c)<.08 and max(c)<.6:c=[0,0,0]
        return '#%02x%02x%02x'%tuple(int(round(v*255)) for v in c)
    it=iter(Q)
    def r(m):
        k=main(next(it)[1]);K.append(k)
        x,y,w,h=[float(m[k]) for k in(1,2,3,4)];B.append((x,y,x+w,y+h))
        return '<rect x="%s" y="%s" width="%s" height="%s" fill="%s"/>'%(*m.groups(),k)
    s=R.sub(r,s)
    def ol(m):
        if 'fill="none"' not in m[0] or ' stroke="#' not in m[0]:return m[0]
        from lib21 import elbox
        b=elbox(m[0])
        if b:
            cx,cy=(b[0]+b[2])/2,(b[1]+b[3])/2
            for z,k in zip(B,K):
                if z[0]-4<cx<z[2]+4 and z[1]-4<cy<z[3]+4:return re.sub(r' stroke="#[0-9a-f]+"',' stroke="%s"'%k,m[0])
        return m[0]
    s=re.sub(r'<path [^>]*/>',ol,s)
    return s,B
