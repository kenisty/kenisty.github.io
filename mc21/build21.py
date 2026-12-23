import sys,os,glob,json,hashlib,base64,zlib,collections,shutil,time
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from lib21 import *
import ttl
import numpy as np,cv2,pypdfium2 as P
from multiprocessing import Pool
SRC=os.environ.get('BOOKS','books');OUT=sys.argv[1] if len(sys.argv)>1 else 'out'
FRAMED=('01*/02_','03*/03_','03*/05_','03*/08_','03*/17_','04*/02_','04*/04_')
CH=12
def num3(s): 
    def r(m):
        v=round(float(m[0]),3)
        if v==0:return '0'
        t=('%.3f'%v).rstrip('0').rstrip('.');return t.replace('-0.','-.') if t.startswith('-0.') else t[1:] if t.startswith('0.') else t
    return re.sub(r'(?<![\w#])-?\d*\.\d+(?:e-?\d+)?',r,s)
def num4(s): return re.sub(r'-?\d*\.\d+',lambda m:('%.4f'%float(m[0])).rstrip('0').rstrip('.') or '0',s)
def cross():
    c,y,r,q=.36,.33,.33,.19;o=''
    for a,b in((0,1),(1,0),(0,-1),(-1,0)):
        x1,y1=c+a*r-b*q,y+b*r+a*q;x2,y2=c+a*r+b*q,y+b*r-a*q
        o+='M%.3f %.3fL%.3f %.3fQ%.3f %.3f %.3f %.3fZ'%(c,y,x1,y1,c+a*r*.82,y+b*r*.82,x2,y2)
    return o
CROSS=cross()
# ornaments whose font was missing in Word: pictures to take out, crosses to draw (x, y, size)
ORN={('b046',19):([(155.16,260.04),(192.72,260.04)],[(165.5,271,14),(184.3,271,14),(202.8,271,14)]),
     ('b053',38):([(159.5,103.5),(175.5,101.5),(194.5,103.5)],[(164,110.5,13),(182,110.5,13),(199.5,110.5,13)])}
def one(a):
    bid,p,framed=a;t0=time.time();od=f'{OUT}/data/{bid}';shutil.rmtree(od,ignore_errors=True);os.makedirs(od)
    d=f.open(p);rd=P.PdfDocument(p);n=len(d);G={};Gd=[];IM={};pages=[];rep=collections.Counter();fix={};tit={};AR=set()
    stat=collections.Counter()
    def glyph(k):
        if k not in G:G[k]=len(Gd);Gd.append(k)
        return G[k]
    SH={}
    def shape(d2):
        key=re.sub(r'-?\d*\.?\d+',lambda m:'%d'%round(float(m[0])/.06),d2)
        if key not in SH:SH[key]=glyph(d2)
        return SH[key]
    for i in range(n):
        g=d[i];s=raw(g);m={}
        s,ng=ttl.gradients(d,g,s);stat['gradient']+=len(ng)
        s,ti=ttl.titles(s,i>0,ng,ORN.get((bid,i),((),()))[0]);stat['title']+=len(ti)
        if ti or ng:tit[i]=ti+[[round(v,1) for v in z] for z in ng]
        ag=set(x[1] for x in re.findall(r'data-text="&#x(06[0-9a-f]{2}|fb[5-9a-f][0-9a-f]|f[cd][0-9a-f]{2}|fe[7-9a-f][0-9a-f]);" xlink:href="#font_(\d+)_',s))
        def fp(x): m[x[1]]=num4(x[2]);return ''
        s=re.sub(r'<path id="(font_[^"]+)" d="([^"]*)"/>\n?',fp,s)
        def im(x):
            k=hashlib.md5(x[2].encode()).hexdigest()
            if k not in IM:
                e={'jpeg':'jpg','jpg':'jpg','png':'png','webp':'webp'}.get(x[1],x[1]);IM[k]=f'{len(IM)}.{e}'
                open(f'{od}/{IM[k]}','wb').write(base64.b64decode(re.sub(r'\s','',x[2])))
            return f'="@@{IM[k]}@@"'
        s=re.sub(r'="data:image/([a-z]+);base64,([^"]+)"',im,s)
        def use(x):
            ch,fid,rest=x[1],x[2],x[3];pd=m.get(fid,'')
            c=re.sub(r'&#x([0-9a-f]+);',lambda q:chr(int(q[1],16)),ch or '')
            if fid.endswith('_0') and pd:
                bb=dbox(pd);M=nums(re.search(r'matrix\(([^)]*)\)',rest)[1]);fix.setdefault(i,[]).append([round(v,1) for v in apply(M,bb)])
                if c.strip(' \xa0')=='' or c not in '-\u2010\u2011\u2013':stat['box']+=1;stat['box:'+repr(c)]+=1;return ''
                stat['dash']+=1;w=(bb[2]-bb[0])*.86;x0=(bb[0]+bb[2])/2-w/2;pd='M%.4f .235H%.4fV.31H%.4fZ'%(x0,x0+w,x0)
            elif c=='\xc2' and '02_رفع' in p:
                stat['cross']+=1;M=nums(re.search(r'matrix\(([^)]*)\)',rest)[1]);fix.setdefault(i,[]).append([round(v,1) for v in apply(M,(-.05,-.05,.8,1.05))]);pd=CROSS
            if not pd:return ''
            k_=glyph(pd)
            if fid.split('_')[1] in ag:AR.add(k_)
            return '<use href="#g%d"%s/>'%(k_,rest)
        s=re.sub(r'<use(?: data-text="([^"]*)")? xlink:href="#(font_[^"]+)"([^>]*)/>',use,s)
        s=s.replace('xlink:href','href')
        for cx,cy,z in ORN.get((bid,i),((),()))[1]:
            e=z/.66;fix.setdefault(i,[]).append([round(cx-z,1),round(cy-z*1.6,1),round(cx+z,1),round(cy+z*1.6,1)]);stat['cross']+=1
            s=s.replace('</svg>','<use href="#g%d" transform="matrix(%.3f,0,0,-%.3f,%.3f,%.3f)" fill="#c00000"/>\n</svg>'%(glyph(CROSS),e,e,cx-.36*e,cy+.33*e))
        s=re.sub(r'(<path transform="[^"]*" d="M[-\d.]+ [-\d.]+H[-\d.]+V[-\d.]+H[-\d.]+Z") fill-rule="evenodd"/>',r'\1 stroke="#000" stroke-width=".15"/>',s)
        def shade(x):
            b=dbox(x[2]);return '<path shape-rendering="crispEdges"'+x[0][5:] if b and b[2]-b[0]>6 and b[3]-b[1]>6 else x[0]
        s=re.sub(r'<path( transform="[^"]*") d="(M[-\d.]+ [-\d.]+H[-\d.]+V[-\d.]+H[-\d.]+Z)" fill="#(?!ffffff)[^>]*>',shade,s)
        def outl(x):
            a=re.search(r' d="([^"]*)"',x[0]);
            if len(a[1])<300 or 'dash' in x[0] or 'clip-rule' in x[0]:return x[0]
            t=re.search(r'transform="matrix\(1,0,0,-1,0,([\d.]+)\)"',x[0])
            if not t:return x[0]
            o=[];H=float(t[1])
            G2=[]
            for sp in re.findall(r'M[^M]*',a[1]):
                px=py=0;pts=[];xs=[];ys=[]
                for c,q in re.findall(r'([MLHVCZ])([^MLHVCZ]*)',sp):
                    v=nums(q)
                    if c=='H':v=[z for h in v for z in(h,py)];c='L'
                    elif c=='V':v=[z for h in v for z in(px,h)];c='L'
                    if v:px,py=v[-2],v[-1]
                    xs+=v[0::2];ys+=v[1::2];pts.append((c,v))
                bb=[min(xs),min(ys),max(xs),max(ys)];hit=[q for q in G2 if not(q[0][0]>bb[2] or q[0][2]<bb[0] or q[0][1]>bb[3] or q[0][3]<bb[1])]
                P2=[]
                for q in hit:P2+=q[1];bb=[min(bb[0],q[0][0]),min(bb[1],q[0][1]),max(bb[2],q[0][2]),max(bb[3],q[0][3])];G2.remove(q)
                G2.append((bb,P2+pts))
            if len(G2)<2 or max(len(q[1]) for q in G2)>400:return x[0]
            for bb,pts in G2:
                ox,oy=bb[0],bb[1]
                d2=''.join(c+' '.join(('%.2f'%(z-(oy if j%2 else ox))).rstrip('0').rstrip('.') for j,z in enumerate(v)) for c,v in pts)
                o.append('<use href="#g%d" transform="matrix(1,0,0,-1,%.2f,%.2f)"/>'%(shape(d2),ox,H-oy))
            at=re.sub(r' (d|transform)="[^"]*"','',x[0][5:]).rstrip('/>').strip()
            return '<g %s>'%at+'\n'+'\n'.join(o)+'\n</g>'
        s=re.sub(r'<clipPath.*?</clipPath>|<path [^>]*/>',lambda x:x[0] if x[0].startswith('<clip') else outl(x),s,flags=re.S)
        s=num3(s);s=s[s.index('>')+1:s.rindex('</svg>')]
        # identical clip shapes once per page; every id is unique in the book
        cl={};mp={}
        def cp(x):
            b=x[2].strip()
            if b in cl:mp[x[1]]=cl[b];return ''
            cl[b]=mp[x[1]]='c%d_%d'%(i,len(cl));return '<clipPath id="%s">%s</clipPath>'%(cl[b],b)
        nested='clip-path="url(' in ''.join(re.findall(r'<clipPath.*?</clipPath>',s,re.S))
        if not nested:
            s=re.sub(r'<clipPath id="([^"]+)">(.*?)</clipPath>',cp,s,flags=re.S)
            s=re.sub(r'url\(#([^)]+)\)',lambda x:'url(#%s)'%mp.get(x[1],x[1]),s)
        s=re.sub(r'(\bid="|url\(#|href="#)(?!g\d+"|c\d+_\d+[")])([^")]+)',lambda x:x[1]+'q%d_'%i+x[2],s)
        L=[l for l in s.split('\n') if l.strip()];pages.append(L)
        if framed:rep.update({l for l in L if l.startswith('<path') and ' id=' not in l and 'clip-rule' not in l})
    # outer frame: repeated pieces forming a closed ring at the page edge
    under=[];frames=[];fidx=[-1]*n;inner=[None]*n;cache={};RBs={}
    if framed:
        RL={l:(elbox(l),c) for l,c in rep.items() if c>=3};RL={l:v for l,v in RL.items() if v[0]};hi=max(6,n*.05)
        for i,L in enumerate(pages):
            if i==0:continue
            W,H=d[i].rect.width,d[i].rect.height;r=None
            for th in(hi,3):
              RB={l:v[0] for l,v in RL.items() if v[1]>=th} if th not in RBs else RBs[th];RBs[th]=RB
              R=[l for l in L if l in RB];key=(th,round(W),round(H),hash(tuple(R)))
              if key not in cache:
                  S=4;a=np.zeros((int(H*S)+8,int(W*S)+8),np.uint8);res=None
                  for l in R:
                      b=RB[l]
                      if b[2]-b[0]>W*.9 and b[3]-b[1]>H*.9:continue
                      x0,y0,x1,y1=[int(round(v*S)) for v in b];a[max(0,y0-3):y1+4,max(0,x0-3):x1+4]=1
                  k,lab,st,_=cv2.connectedComponentsWithStats(a);ring=[q for q in range(1,k) if st[q][2]>W*S*.78 and st[q][3]>H*S*.72]
                  if ring:
                      z=np.isin(lab,ring).astype(np.uint8);cy,cx=int(H*S/2),int(W*S/2)
                      col=lambda v:v
                      xs=np.where(z[cy-40:cy+40].any(0))[0];ys=np.where(z[:,cx-40:cx+40].any(1))[0]
                      li,ri=xs[xs<cx].max()/S,xs[xs>cx].min()/S;ti,bi=ys[ys<cy].max()/S,ys[ys>cy].min()/S
                      if li<W*.2 and ri>W*.8 and ti<H*.2 and bi>H*.75:res=(li,ti,ri,bi,ys.max()/S)
                  cache[key]=res
              r=cache[key]
              if r:break
            if not r:continue
            F=[];K=[]
            for l in L:
                b=RB.get(l);(F if b and (b[2]<=r[0]+.8 or b[0]>=r[2]-.8 or b[3]<=r[1]+.8 or b[1]>=r[3]-.8) else K).append(l)
            t='\n'.join(F)
            if t not in frames:
                frames.append(t);txi=[j for j,l in enumerate(L) if l.startswith('<use')];fi=L.index(F[0]);under.append(1 if txi and fi<txi[len(txi)//2] else 0)
            fidx[i]=frames.index(t);inner[i]=r;pages[i]=K
    # text area of every page -> one crop for the whole book
    E=[]
    for i in range(n):
        im=np.asarray(rd[i].render(scale=1.5,grayscale=True).to_pil())<205;W,H=d[i].rect.width,d[i].rect.height
        if inner[i]:
            x0,y0,x1,y1,yo=[int(v*1.5) for v in inner[i]];z=np.zeros_like(im);z[y0+3:y1-2,x0+3:x1-2]=im[y0+3:y1-2,x0+3:x1-2]
            z[yo+4:]=im[yo+4:]
            for sp in d[i].get_texttrace():
                for ch in sp['chars']:
                    b=ch[3]
                    if ch[0]>32 and ch[0]!=160 and b[2]-b[0]>1:z[int(max(0,ch[2][1]*1.5-6)):int(ch[2][1]*1.5)+1,int(max(0,b[0]*1.5)):int(b[2]*1.5)+1]=1
            im=z
        ys,xs=np.where(im);E.append((xs.min()/1.5,ys.min()/1.5,(xs.max()+1)/1.5,(ys.max()+1)/1.5) if len(xs)>25 else None)
    sz=collections.Counter((round(g.rect.width),round(g.rect.height)) for g in d).most_common(1)[0][0]
    A=np.array([e for i,e in enumerate(E) if e and i and (round(d[i].rect.width),round(d[i].rect.height))==sz and (fidx[i]>=0 or not framed)])
    if len(A)<3:A=np.array([e for e in E if e])
    q=lambda c,v:float(np.percentile(A[:,c],v));m=6
    c=[q(0,1),q(1,1),q(2,99),q(3,99)];c=[max(0,c[0]-m),max(0,c[1]-m),min(sz[0],c[2]+m),min(sz[1],c[3]+m)]
    views=[];full=0
    for i in range(n):
        W,H=d[i].rect.width,d[i].rect.height;e=E[i]
        ok=i>0 and (round(W),round(H))==sz and (not framed or fidx[i]>=0)
        if ok and e and (e[0]<c[0]+1 or e[1]<c[1]+1 or e[2]>c[2]-1 or e[3]>c[3]-1):
            v=[max(0,min(c[0],e[0]-m)),max(0,min(c[1],e[1]-m)),min(W,max(c[2],e[2]+m)),min(H,max(c[3],e[3]+m))];full+=1
        else:v=c if ok else [0,0,W,H]
        views.append([round(v[0],1),round(v[1],1),round(v[2]-v[0],1),round(v[3]-v[1],1)])
    LK=[]
    for g in d:
        o=[]
        for l in g.get_links():
            b=[round(v,1) for v in l['from']]
            if l['kind'] in(1,4) and l.get('page',-1)>=0:o.append(b+[l['page']])
            elif l['kind']==2 and l.get('uri'):o.append(b+[l['uri']])
        LK.append(o)
    toc=[[min(max(x[0],1),3),re.sub(r'\s+',' ',x[1]).strip(),x[2]-1] for x in d.get_toc() if x[1].strip() and x[2]>=1]
    f2=lambda v:('%.2f'%float(v)).rstrip('0').rstrip('.') or '0'
    UR=re.compile(r'<use href="#g(\d+)" transform="matrix\(([-\d.]+),0,0,(-[-\d.]+|[-\d.]+),([-\d.]+),([-\d.]+)\)"([^>]*)/>$')
    def pack(L):
        o=[];cur=None
        for l in L:
            m=UR.match(l)
            if m and float(m[2])==-float(m[3]):
                k=(m[2],f2(m[5]),m[6].strip())
                if cur and cur[0]==k:cur[1].append(m[1]+','+f2(m[4]))
                else:cur=(k,[m[1]+','+f2(m[4])]);o.append(cur)
            else:o.append(l);cur=None
        return ['~%s|%s|%s|%s'%(*x[0],' '.join(x[1])) if isinstance(x,tuple) else x for x in o]
    pages=[pack(L) for L in pages]
    dz=lambda o,fn:open(fn,'wb').write(zlib.compress(json.dumps(o,ensure_ascii=False,separators=(',',':')).encode(),9))
    size=0
    big={x for x in IM.values() if os.path.getsize(f'{od}/{x}')>60000}
    small={x:'data:image/%s;base64,'%{'jpg':'jpeg'}.get(x.split('.')[-1],x.split('.')[-1])+base64.b64encode(open(f'{od}/{x}','rb').read()).decode() for x in IM.values() if x not in big}
    allf='\n'.join(frames)
    from PIL import Image;import io
    for x in list(small):
        if x.endswith('png'):
            q=open(f'{od}/{x}','rb').read();im_=Image.open(io.BytesIO(q));b_=io.BytesIO()
            if im_.mode in('L','RGB','RGBA','P','LA','1'):
                m2=im_.convert('RGBA' if im_.mode in('RGBA','LA') or 'transparency' in im_.info else 'RGB');m2.save(b_,'WEBP',lossless=True,quality=70,method=4,exact=True)
                if np.array_equal(np.asarray(Image.open(io.BytesIO(b_.getvalue())).convert(m2.mode)),np.asarray(m2)) and len(b_.getvalue())<len(q):small[x]='data:image/webp;base64,'+base64.b64encode(b_.getvalue()).decode()
    uc=collections.Counter(u for k in range(0,n,CH) for u in set(re.findall(r'@@([\d.a-z]+)@@','\n'.join('\n'.join(x) for x in pages[k:k+CH]))));uc.update({u:9 for u in re.findall(r'@@([\d.a-z]+)@@',allf)})
    shared={u:small[u] for u,c_ in uc.items() if c_>2 and u in small}
    for k in range(0,n,CH):
        tx=['\n'.join(x) for x in pages[k:k+CH]];us={u for t in tx for u in re.findall(r'@@([\d.a-z]+)@@',t)}|(set(re.findall(r'@@([\d.a-z]+)@@',allf)) if allf else set())
        size+=dz({'p':tx,'im':{u:small[u] for u in sorted(us) if u in small and u not in shared}},f'{od}/p{k//CH}.z')
    for x in small:os.remove(f'{od}/{x}')
    size+=dz({'n':n,'glyphs':Gd,'frames':frames,'under':under,'full':[[round(g.rect.width,1),round(g.rect.height,1)] for g in d],'view':views,'fr':fidx,'links':LK,'ch':CH,'im':shared,'ar':sorted(AR)},od+'/head.z')
    ims=sum(os.path.getsize(f'{od}/{x}') for x in big)
    r=dict(id=bid,src=p,title=re.sub(r'^\s*\d+\s*[_\-. ]*','',os.path.basename(p)[:-4]).strip(),catdir=p.split('/')[-2],pages=n,toc=toc,vec=size,img=ims,nimg=len(big),glyphs=len(Gd),frames=len(frames),unframed=[i+1 for i in range(n) if framed and fidx[i]<0],crop=[round(x,1) for x in c],size=sz,wider=full,fix={str(k):v for k,v in fix.items()},tit={str(k):v for k,v in tit.items()},stat=dict(stat),sec=round(time.time()-t0))
    json.dump(r,open(f'{OUT}/{bid}.json','w'),ensure_ascii=False);return r
if __name__=='__main__':
    os.makedirs(OUT+'/data',exist_ok=True)
    B=sorted(glob.glob(SRC+'/*/*/*.pdf'));fs={x for g in FRAMED for x in glob.glob(f'{SRC}/*/{g}*.pdf')}
    J=[('b%03d'%k,p,p in fs) for k,p in enumerate(B)]
    if len(sys.argv)>2:J=[j for j in J if j[0] in sys.argv[2].split(',')]
    J.sort(key=lambda j:-os.path.getsize(j[1]))
    with Pool(os.cpu_count()) as q:
        for r in q.imap_unordered(one,J,chunksize=1):
            print(r['id'],r['title'][:30],r['pages'],'vec%.1f img%.1f(%d) gl%d fr%d'%(r['vec']/1e6,r['img']/1e6,r['nimg'],r['glyphs'],r['frames']),'unframed',r['unframed'][:8],len(r['unframed']),'crop',r['crop'],r['size'],'wider',r['wider'],r['stat'],r['sec'],'s',flush=True)
