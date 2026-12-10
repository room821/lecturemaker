import struct, base64, json, os, re
H='heart'
idx={}
for line in open('heart_index.txt',encoding='utf-8'):
    i,v,t,n=line.rstrip('\n').split('|'); idx[i]=n
extra={'FJ3413':'Ascending aorta','FJ3411':'Arch of aorta','FJ2966':'Pulmonary trunk','FJ3645':'Superior vena cava','FJ3441':'Inferior vena cava'}
idx.update(extra)
def classify(n):
    l=n.lower()
    if l.startswith('cavity of right atrium'): return 'room','우심방','',0
    if l.startswith('cavity of right ventricle'): return 'room','우심실','',0
    if l.startswith('cavity of left atrium'): return 'room','좌심방','',0
    if l.startswith('cavity of left ventricle'): return 'room','좌심실','',0
    if l.startswith('wall of right atrium'): return 'wall','우심방 벽','',0
    if l.startswith('wall of left atrium'): return 'wall','좌심방 벽','',0
    if 'tricuspid' in l:
        s={'anterior':'앞판막엽','posterior':'뒤판막엽','septal':'중격판막엽'}[l.split()[0]]; return 'valve','삼첨판',s,0
    if 'mitral' in l:
        s={'anterior':'앞판막엽','posterior':'뒤판막엽'}[l.split()[0]]; return 'valve','승모판',s,0
    if 'aortic valve' in l: return 'valve','대동맥판','반달판막',0
    if 'pulmonary valve' in l: return 'valve','폐동맥판','반달판막',0
    if 'papillary' in l:
        return 'papillary', ('좌심실 유두근' if 'left ventricle' in l else '우심실 유두근'),'',0
    if 'vein' in l or 'sinus' in l:
        m={'coronary sinus':'관상정맥동','great cardiac vein':'대심장정맥','small cardiac vein':'소심장정맥','right marginal vein':'우변연정맥'}
        return 'cvein', m[l], '', 0
    if 'artery' in l or 'branch' in l:
        if l.startswith('trunk of left coronary'): nm='좌관상동맥 주간'
        elif 'circumflex' in l: nm='회선지'
        elif 'anterior interventricular' in l or 'anterior descending' in l: nm='좌전하행지'
        elif 'posterior interventricular' in l: nm='후하행지'
        elif 'marginal' in l: nm='우변연지'
        elif 'conus' in l: nm='원뿔동맥'
        else: nm='우관상동맥'
        sub = '' if nm in ('좌관상동맥 주간','회선지','후하행지','우변연지','원뿔동맥') else ''
        if 'diagonal' in l: sub='대각지'
        elif 'conus branch' in l: sub='원뿔가지'
        elif 'right anterior branch' in l: sub='중격 쪽 가지'
        elif l.startswith('first anterior ventricular') or l.startswith('first posterior ventricular'): sub='심실가지'
        elif l.startswith('trunk of'): sub='본줄기'
        if nm=='좌관상동맥 주간': sub=''
        return 'cartery', nm, sub, 0
    m={'ascending aorta':'상행대동맥','arch of aorta':'대동맥활','pulmonary trunk':'폐동맥줄기','superior vena cava':'상대정맥','inferior vena cava':'하대정맥'}
    return 'vessel', m[l], '', 0
parts=[]
allv=[]
for fid,name in sorted(idx.items()):
    vs=[];fs=[]
    for line in open(f'{H}/{fid}.obj'):
        if line.startswith('v '): vs.append(tuple(map(float,line.split()[1:4])))
        elif line.startswith('f '): fs.append(tuple(int(p.split('/')[0])-1 for p in line.split()[1:4]))
    if fid=='FJ3441':  # 하대정맥은 심장 가까운 끝만, 끝은 평평하게
        fs=[f for f in fs if all(vs[k][2]>1166 for k in f)]
        from collections import Counter as _C
        ec=_C(tuple(sorted(e)) for a_,b_,c_ in fs for e in ((a_,b_),(b_,c_),(c_,a_)))
        bnd={k for e,c in ec.items() if c==1 for k in e}
        vs=[(x,y,1166.0) if (i in bnd and z<1180) else (x,y,z) for i,(x,y,z) in enumerate(vs)]
    used=sorted({k for f in fs for k in f}); remap={k:i for i,k in enumerate(used)}
    vs=[vs[k] for k in used]; fs=[tuple(remap[k] for k in f) for f in fs]
    g,nm,sub,_=classify(name)
    parts.append(dict(id=fid,en=name,group=g,name=nm,sub=sub,v=vs,f=fs)); allv+=vs
# --- 모양 다듬기(11-30 사용자 「퀄리티가 처음부터 좋아야」) ---
import math
def weld(vs, fs, eps=1e-4):
    key={}; nv=[]; m=[]
    for v in vs:
        k=tuple(round(c/eps) for c in v)
        if k not in key: key[k]=len(nv); nv.append(list(v))
        m.append(key[k])
    nf=[(m[a],m[b],m[c]) for a,b,c in fs if len({m[a],m[b],m[c]})==3]
    return nv, nf
def neighbors(n, fs):
    nb=[set() for _ in range(n)]
    for a,b,c in fs: nb[a]|={b,c}; nb[b]|={a,c}; nb[c]|={a,b}
    return nb
def boundary(fs):
    from collections import Counter as _C
    ec=_C(tuple(sorted(e)) for a_,b_,c_ in fs for e in ((a_,b_),(b_,c_),(c_,a_)))
    return {k for e,c in ec.items() if c==1 for k in e}
def taubin(vs, fs, it=10, lam=0.5, mu=-0.53):
    nb=neighbors(len(vs), fs); v=[list(x) for x in vs]
    for i in boundary(fs): nb[i]=set()
    for _ in range(it):
        for f in (lam, mu):
            nv=[]
            for i,x in enumerate(v):
                if not nb[i]: nv.append(x); continue
                c=[sum(v[j][k] for j in nb[i])/len(nb[i]) for k in range(3)]
                nv.append([x[k]+f*(c[k]-x[k]) for k in range(3)])
            v=nv
    return v
def vnormals(vs, fs):
    n=[[0,0,0] for _ in vs]
    for a,b,c in fs:
        u=[vs[b][k]-vs[a][k] for k in range(3)]; w=[vs[c][k]-vs[a][k] for k in range(3)]
        cr=[u[1]*w[2]-u[2]*w[1], u[2]*w[0]-u[0]*w[2], u[0]*w[1]-u[1]*w[0]]
        for i in (a,b,c):
            for k in range(3): n[i][k]+=cr[k]
    vol=sum(vs[a][0]*(vs[b][1]*vs[c][2]-vs[b][2]*vs[c][1]) - vs[a][1]*(vs[b][0]*vs[c][2]-vs[b][2]*vs[c][0]) + vs[a][2]*(vs[b][0]*vs[c][1]-vs[b][1]*vs[c][0]) for a,b,c in fs)
    sgn = 1 if vol>0 else -1
    out=[]
    for x in n:
        l=math.sqrt(sum(c*c for c in x)) or 1; out.append([sgn*c/l for c in x])
    return out
def subdivide(vs, fs):
    v=[list(x) for x in vs]; mid={}; nf=[]
    def m(a,b):
        k=(a,b) if a<b else (b,a)
        if k not in mid: mid[k]=len(v); v.append([(vs[a][i]+vs[b][i])/2 for i in range(3)])
        return mid[k]
    for a,b,c in fs:
        ab,bc,ca=m(a,b),m(b,c),m(c,a); nf+= [(a,ab,ca),(ab,b,bc),(ca,bc,c),(ab,bc,ca)]
    return v, nf
byid={p['id']:p for p in parts}
# 1) 방(내강)·심방 벽: 이음매 붙이고, 한 번 잘게 나눈 뒤 매끈하게
for fid in ['FJ2422','FJ2423','FJ2424','FJ2425','FJ2438','FJ2439']:
    p=byid[fid]; v,f=weld(p['v'],p['f'])
    if len(f)<6000: v,f=subdivide(v,f)
    v=taubin(v,f,it=12); p['v']=[tuple(x) for x in v]; p['f']=f
# 2) 심실 벽(심근): 내강 모양을 바깥으로 두께만큼 부풀려 만든 근사(좌 10mm, 우 4mm, 심첨 쪽 조금 얇게)
for fid,nm,th in [('FJ2422','좌심실',9.5),('FJ2423','우심실',4.0)]:
    c=byid[fid]; v=[list(x) for x in c['v']]; f=c['f']; nrm=vnormals(v,f)
    zmin=min(x[2] for x in v); zmax=max(x[2] for x in v)
    sh=[[x[k]+nrm[i][k]*th*(0.75+0.25*(x[2]-zmin)/(zmax-zmin)) for k in range(3)] for i,x in enumerate(v)]
    sh=taubin(sh,f,it=16)
    parts.append(dict(id=fid+'W',en=('Myocardium of left ventricle (approx.)' if nm=='좌심실' else 'Myocardium of right ventricle (approx.)'),group='room',name=nm,sub='심실 벽(심근)',v=[tuple(x) for x in sh],f=f))
    c['sub']='내강'
for fid,nm in [('FJ2424','우심방'),('FJ2425','좌심방')]: byid[fid]['sub']='내강'
# 3) 심방 벽은 그 방 이름으로(바깥을 누르면 「우심방」)
for fid,nm in [('FJ2439','우심방'),('FJ2438','좌심방')]:
    byid[fid]['group']='room'; byid[fid]['name']=nm; byid[fid]['sub']='심방 벽'
# 4) 대동맥 상행부와 활: 각 끝 가장자리를 상대 관 안으로 4mm 밀어 넣고 1.5mm 좁혀 이음매를 감춤, 한 조각으로
a1,a2=byid['FJ3413'],byid['FJ3411']
def tuck(p, dz, grow=1.0):
    v,f=weld(p['v'],p['f']); v=taubin(v,f,it=6)
    b=[i for i in boundary(f) if abs(v[i][2]-1281.9)<5]
    if b:
        cx=sum(v[i][0] for i in b)/len(b); cy=sum(v[i][1] for i in b)/len(b)
        for i in b:
            dx,dy=v[i][0]-cx,v[i][1]-cy; k=grow
            v[i]=[cx+dx*k, cy+dy*k, 1281.9+dz]
    return v,f
v1,f1=tuck(a1,3.0,0.97); v2,f2=tuck(a2,-3.0,1.05)
v=v1+v2; f=f1+[(x+len(v1),y+len(v1),z+len(v1)) for x,y,z in f2]
a1.update(v=[tuple(x) for x in v],f=f,name='대동맥',sub='상행대동맥·대동맥활',en='Ascending aorta and arch of aorta'); parts.remove(a2)
# 5) 큰 혈관도 매끈하게
for fid in ['FJ2966','FJ3645','FJ3441']:
    p=byid[fid]; v,f=weld(p['v'],p['f']); v=taubin(v,f,it=6); p['v']=[tuple(x) for x in v]; p['f']=f
allv=[x for p in parts for x in p['v']]
print('verts max per part', max(len(p['v']) for p in parts))
mn=[min(p[i] for p in allv) for i in range(3)]; mx=[max(p[i] for p in allv) for i in range(3)]
span=max(mx[i]-mn[i] for i in range(3))
blob=bytearray(); meta=[]
for p in parts:
    off=len(blob)
    for x,y,z in p['v']:
        blob+=struct.pack('<3H',*[round((c-mn[i])/span*65535) for i,c in enumerate((x,y,z))])
    if len(blob)%4: blob+=b'\0'*(4-len(blob)%4)
    ioff=len(blob)
    for f in p['f']: blob+=struct.pack('<3H',*f)
    if len(blob)%4: blob+=b'\0'*(4-len(blob)%4)
    meta.append(dict(id=p['id'],en=p['en'],g=p['group'],n=p['name'],s=p['sub'],vo=off,vc=len(p['v']),io=ioff,ic=len(p['f'])*3))
out=dict(min=mn,span=span,parts=meta)
open('heart.meta.json','w').write(json.dumps(out,ensure_ascii=False))
open('heart.b64','w').write(base64.b64encode(bytes(blob)).decode())
print(len(parts),'parts',len(blob),'bytes',sum(m['ic'] for m in meta)//3,'tris', mn, span)
from collections import Counter; print(Counter(m['g'] for m in meta))
