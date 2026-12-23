import pymupdf as f,re
f.TOOLS.mupdf_display_errors(False)
def raw(g): return g.get_svg_image(text_as_path=True)
def nums(s): return [float(t) for t in re.findall(r'-?\d*\.?\d+(?:e-?\d+)?',s)]
def dbox(d):
    x=y=0;xs=[];ys=[]
    for c,a in re.findall(r'([MLHVCSQTAZmlhvcsqtaz])([^MLHVCSQTAZmlhvcsqtaz]*)',d):
        v=nums(a)
        if c=='H':xs+=v
        elif c=='V':ys+=v
        elif c in 'MLC':xs+=v[0::2];ys+=v[1::2]
        elif c in 'Zz':pass
        else:return None
    return (min(xs),min(ys),max(xs),max(ys)) if xs and ys else None
def apply(m,b):
    a,b_,c,d,e,g=m;P=[(a*x+c*y+e,b_*x+d*y+g) for x in(b[0],b[2]) for y in(b[1],b[3])]
    return min(p[0] for p in P),min(p[1] for p in P),max(p[0] for p in P),max(p[1] for p in P)
def elbox(l):
    t=re.search(r'transform="matrix\(([^)]*)\)"',l);m=nums(t[1]) if t else [1,0,0,1,0,0]
    if l.startswith('<path'):
        d=re.search(r' d="([^"]*)"',l);b=dbox(d[1]) if d else None
        return apply(m,b) if b else None
    if l.startswith(('<image','<use')) and 'font_' not in l:
        w=re.search(r' width="([\d.]+)"',l);h=re.search(r' height="([\d.]+)"',l)
        return apply(m,(0,0,float(w[1]) if w else 1,float(h[1]) if h else 1))
    return None
