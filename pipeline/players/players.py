"""The two players who stand on the spawn points: poses the game's default CT and T, puts a rifle in their hands, packs one texture each, and lists where they stand.
Usage: PY players.py            (PY as in ../maquette/README.md; needs the installed game and F:/cs2-data/vrf)
Then:  node players.mjs         -> models/players.js
Spawn points: the ones Valve's 5v5 uses, meaning enabled and in the first group (priority 0). README.md says why these and not a list from FACEIT."""
import json,os,re,struct,subprocess,glob,collections
from concurrent.futures import ThreadPoolExecutor
import numpy as np
from PIL import Image
GAME=os.environ.get('CS2_GAME','C:/Program Files (x86)/Steam/steamapps/common/Counter-Strike Global Offensive/game/csgo'); VRF='F:/cs2-data/vrf/bin/Source2Viewer-CLI.exe'
W=os.environ.get('PLAYERS_WORK','F:/cs2-data/players'); RAW=W+'/raw'; UNIT=1/.0254; N=1024; REACH=64 # half the width of the shade on the ground, in game units
MAPS='ancient anubis cache dust2 inferno mirage nuke overpass train vertigo'.split()
POSE='animation/anims/world/rifle/_default_rifle/idle_rifle'
WHO={'ct':('agents/models/ctm_sas/ctm_sas','weapons/models/m4a4/weapon_rif_m4a4'),'t':('agents/models/tm_phoenix/tm_phoenix','weapons/models/ak47/weapon_rif_ak47')}
# where each material goes in the texture: x, y, width, height
ROOM={'body':(0,0,512,512),'legs':(512,0,512,512),'head':(0,512,512,512),'gun':(512,512,512,256),'glove':(512,768,256,256),'arm':(768,768,128,256),'lens':(896,768,128,256)}
def room(m): return next(v for k,v in (('lens','lens'),('gasmask','head'),('balaclava','head'),('legs','legs'),('glove','glove'),('arm','arm'),('body','body'),('','gun')) if k in m)

def export():
    def one(a): subprocess.run([VRF,'-i',GAME+'/pak01_dir.vpk','-f',a+('.vnmclip_c' if a==POSE else '.vmdl_c'),'-o',RAW,'--gltf_export_format','glb']+([] if a==POSE else ['--gltf_export_materials','--gltf_animation_list','none']),capture_output=True)
    todo=[a for a in [POSE,*WHO['ct'],*WHO['t']] if not os.path.exists(f'{RAW}/{a}.glb')]
    with ThreadPoolExecutor(3) as ex: list(ex.map(one,todo))
class Glb:
    T={5120:'i1',5121:'u1',5122:'<i2',5123:'<u2',5125:'<u4',5126:'<f4'}; C={'SCALAR':1,'VEC2':2,'VEC3':3,'VEC4':4,'MAT4':16}
    def __init__(s,f):
        s.dir=os.path.dirname(f); b=open(f,'rb').read(); n=struct.unpack('<I',b[12:16])[0]; s.j=json.loads(b[20:20+n]); s.b=b[28+n:]; s.nodes=s.j['nodes']; s.up={c:i for i,x in enumerate(s.nodes) for c in x.get('children',[])}; s.name={x.get('name'):i for i,x in enumerate(s.nodes)}
    def get(s,i):
        a=s.j['accessors'][i]; v=s.j['bufferViews'][a['bufferView']]; t=np.dtype(s.T[a['componentType']]); c=s.C[a['type']]; o=v.get('byteOffset',0)+a.get('byteOffset',0); st=v.get('byteStride') or t.itemsize*c
        r=np.lib.stride_tricks.as_strided(np.frombuffer(s.b,t,offset=o,count=(st*(a['count']-1)+t.itemsize*c)//t.itemsize),(a['count'],c),(st,t.itemsize)).copy()
        return r/np.iinfo(t).max if a.get('normalized') else r
    def local(s,i,over=None):
        x={**s.nodes[i],**(over or {})}; M=np.eye(4)
        if 'matrix' in x: return np.array(x['matrix'],float).reshape(4,4).T
        q=np.array(x.get('rotation',[0,0,0,1]),float); a,b,c,d=q/np.linalg.norm(q)
        M[:3,:3]=np.array([[1-2*(b*b+c*c),2*(a*b-c*d),2*(a*c+b*d)],[2*(a*b+c*d),1-2*(a*a+c*c),2*(b*c-a*d)],[2*(a*c-b*d),2*(b*c+a*d),1-2*(a*a+b*b)]])*np.array(x.get('scale',[1,1,1])); M[:3,3]=x.get('translation',[0,0,0]); return M
    def worlds(s,over={}):
        W={}
        def w(i):
            if i not in W: W[i]=(w(s.up[i]) if i in s.up else np.eye(4))@s.local(i,over.get(i))
            return W[i]
        for i in range(len(s.nodes)): w(i)
        return W
    def image(s,p):
        m=s.j['materials'][p['material']]; pic=lambda t:Image.open(s.dir+'/'+s.j['images'][s.j['textures'][t['index']]['source']]['uri']).convert('RGB'); b=m.get('pbrMetallicRoughness',{}); c=pic(b['baseColorTexture'])
        return m['name'],c,pic(m['occlusionTexture']) if 'occlusionTexture' in m else None
def clip():     # the first frame of the clip: bone name -> place in the world
    g=Glb(f'{RAW}/{POSE}.glb'); a=g.j['animations'][0]; over=collections.defaultdict(dict)
    for c in a['channels']: over[c['target']['node']][c['target']['path']]=g.get(a['samplers'][c['sampler']]['output'])[0]
    w=g.worlds(over); return {x.get('name'):w[i] for i,x in enumerate(g.nodes)}
def turn(R,ax): # the part of a rotation that turns around an axis, as an angle
    x=np.cross(ax,[1,0,0] if abs(ax[0])<.8 else [0,1,0]); x/=np.linalg.norm(x); y=R@x; y=y-ax*(y@ax); return np.arctan2(np.cross(x,y)@ax,x@y)
def about(ax,a): K=np.array([[0,-ax[2],ax[1]],[ax[2],0,-ax[0]],[-ax[1],ax[0],0]]); M=np.eye(4); M[:3,:3]=np.eye(3)+np.sin(a)*K+(1-np.cos(a))*K@K; return M
def pose(g,C):
    rest=g.worlds(); P={}
    def w(i):
        if i in P: return P[i]
        n=g.nodes[i].get('name')
        if n in C and i in g.up: P[i]=C[n]
        else: P[i]=(w(g.up[i]) if i in g.up else np.eye(4))@g.local(i)
        return P[i]
    for i in range(len(g.nodes)): w(i)
    # helper bones along a limb take their share of how far its end is twisted, or the sleeve wrings like a cloth
    for s in 'LR':
        for b,e in (('arm_lower','hand'),('arm_upper','arm_lower'),('leg_upper','leg_lower')):
            B,E=g.name[f'{b}_{s}'],g.name[f'{e}_{s}']; r=(np.linalg.inv(P[B])@P[E])[:3,:3]@np.linalg.inv((np.linalg.inv(rest[B])@rest[E])[:3,:3]); ax=(np.linalg.inv(rest[B])@rest[E])[:3,3]; L=np.linalg.norm(ax); ax=ax/L; a=turn(r,ax)
            for t in ('_TWIST','_TWIST1'):
                i=g.name.get(f'{b}_{s}{t}')
                if i is None: continue
                l=g.local(i); k=np.clip(l[:3,3]@ax/L,0,1) if b!='arm_upper' and b!='leg_upper' else 0; P[i]=P[B]@about(ax,a*k)@l
    return rest,P
def shade(who,P,N,I):  # how much of the sky each corner of the body sees, and how much the body leaves over for the ground around it
    from embreex import rtcore_scene as rtc; from scipy.ndimage import gaussian_filter; from embreex.mesh_construction import TriangleMesh
    S=rtc.EmbreeScene(); TriangleMesh(S,np.ascontiguousarray(P[I.reshape(-1,3)].reshape(-1,3).astype(np.float32)),np.arange(len(I),dtype=np.int32).reshape(-1,3)); foot=P[:,2].min(); rng=np.random.default_rng(1)
    def seen(p,n,rays,far,floor): # far: what is further away than this does not count, and nearer counts more
        o=np.zeros(len(p))
        for _ in range(rays//32):
            v=rng.normal(size=(len(p),32,3)); v/=np.linalg.norm(v,axis=2,keepdims=True); v=v+n[:,None]*1.0001; v/=np.linalg.norm(v,axis=2,keepdims=True); d=v.reshape(-1,3).astype(np.float32); q=np.repeat(p+n*.35,32,0).astype(np.float32)
            r=S.run(q,d,output=True); t=np.where(r['primID']>=0,r['tfar'],1e9); k=np.clip(1-t/far,0,1) if far else (t<1e8)*1.
            if floor: g=np.where(d[:,2]<-1e-4,(q[:,2]-foot)/np.maximum(-d[:,2],1e-4),1e9); k=np.where(g<t,.6*np.clip(1-np.maximum(g,0)/far,0,1),k)
            o+=k.reshape(-1,32).sum(1)
        return 1-o/(rays//32*32)
    a=seen(P,N,256,48,True); G=64; x=(np.arange(G)+.5)/G*2*REACH-REACH; X,Y=np.meshgrid(x,-x); g=seen(np.c_[X.ravel(),Y.ravel(),np.full(G*G,foot)],np.tile([0,0,1.],(G*G,1)),2048,None,False).reshape(G,G)
    e=np.clip((REACH-np.maximum(abs(X),abs(Y)))/(REACH*.35),0,1); g=1-(1-g)*e*e*(3-2*e); g=gaussian_filter(g,.7,mode='nearest'); Image.fromarray(np.round(g*255).astype('u1')).save(f'{W}/{who}-ground.png'); print('  shade: body',np.percentile(a,[5,25,50,75,95]).round(2),'ground darkest',g.min().round(2)); return a
def bake(who):
    C=clip(); model,gun=WHO[who]; tex=Image.new('RGB',(N,N),(40,40,40)); V,I,base=[],[],0
    def add(pos,nor,uv,idx,name,img,ao):
        nonlocal base
        idx=idx.reshape(-1,3)
        if uv.min()<-.01 or uv.max()>1.01: # a texture that repeats: every triangle gets its own corners, moved into the one copy there is
            pos,nor,uv=(a[idx.ravel()] for a in (pos,nor,uv)); q=uv.reshape(-1,3,2); uv=(q-np.floor(q.mean(1,keepdims=True))).reshape(-1,2); out=((uv<-.02)|(uv>1.02)).any(1).mean(); idx=np.arange(len(pos)); print('  ',name,'repeats, corners past the edge',round(out,4))
        x,y,w,h=ROOM[room(name)]; c=np.asarray(img.resize((w,h),Image.LANCZOS),float)
        if ao is not None: c=c*(.35+.65*np.asarray(ao.resize((w,h),Image.LANCZOS),float)/255)
        tex.paste(Image.fromarray(np.clip(c,0,255).astype('u1')),(x,y)); uv=(np.clip(uv,0,1)*[w-2,h-2]+[x+1,y+1])/N
        f=lambda a:a[:,[2,0,1]]       # forward, left, up
        V.append(np.c_[f(pos)*UNIT,f(nor)/np.linalg.norm(nor,axis=1,keepdims=True),uv]); I.append(idx.reshape(-1)+base); base+=len(pos)
    g=Glb(f'{RAW}/{model}.glb'); rest,P=pose(g,C); sk=g.j['skins'][0]; IB=g.get(sk['inverseBindMatrices']).reshape(-1,4,4).transpose(0,2,1); J=np.array([P[j] for j in sk['joints']])@IB
    for m in g.j['meshes']:
        if 'thirdperson' not in m['name']: continue
        for p in m['primitives']:
            A=p['attributes']; x=g.get(A['POSITION']).astype(float); n=g.get(A['NORMAL']).astype(float); j=g.get(A['JOINTS_0']).astype(int); w=g.get(A['WEIGHTS_0']).astype(float); w/=w.sum(1,keepdims=True); M=(J[j]*w[...,None,None]).sum(1)
            add(np.einsum('nij,nj->ni',M[:,:3,:3],x)+M[:,:3,3],np.einsum('nij,nj->ni',M[:,:3,:3],n),g.get(A['TEXCOORD_0']).astype(float),g.get(p['indices']),*g.image(p))
    body=sum(map(len,I))//3; k=Glb(f'{RAW}/{gun}.glb'); M=C['wpn']@np.linalg.inv(k.worlds()[k.name['weapon']])
    for m in k.j['meshes']:
        if 'legacy' not in m['name']: continue
        for p in m['primitives']:
            A=p['attributes']; name,img,ao=k.image(p)
            if 'sticker' in name: continue
            add(k.get(A['POSITION'])@M[:3,:3].T+M[:3,3],k.get(A['NORMAL'])@M[:3,:3].T,k.get(A['TEXCOORD_0']).astype(float),k.get(p['indices']),name,img,ao)
    V=np.concatenate(V); I=np.concatenate(I).astype('<u4'); V=np.c_[V,shade(who,V[:,:3],V[:,3:6],I)].astype('<f4'); V.tofile(f'{W}/{who}.v'); I.tofile(f'{W}/{who}.i'); tex.save(f'{W}/{who}.png')
    print(who,'triangles',len(I)//3,'of them gun',len(I)//3-body,'size',V[:,:3].min(0).round(1),V[:,:3].max(0).round(1)); return dict(nv=len(V),ni=len(I),body=body*3)
def spawns(m):  # [x, y, z, yaw] of every spawn a 5v5 can use
    t=subprocess.run([VRF,'-i',f'{GAME}/maps/de_{m}.vpk','--vpk_filepath',f'maps/de_{m}/entities/default_ents.vents_c','-b','DATA'],capture_output=True,text=True,errors='replace').stdout; o={'ct':[],'t':[]}
    for b in re.split(r'm_connections',t):
        c=re.search(r'classname = "info_player_(counterterrorist|terrorist)"',b)
        if not c: continue
        v=lambda k:[float(x) for x in re.search(rf'\b{k} = \[ ([^\]]+)\]',b)[1].split(',')]; pr=re.search(r'\bpriority = (-?\d+)',b); en=re.search(r'\benabled = (\w+)',b)
        if (en[1] if en else 'true')=='true': o['ct' if c[1][0]=='c' else 't'].append((int(pr[1]) if pr else 0,[round(x,1) for x in v('origin')]+[round(v('angles')[1]%360,1)]))
    return m,{s:[p for q,p in v if q==min(a for a,_ in v)] for s,v in o.items()}
def ground(S):  # the height players really stood at on each spawn, and proof that they use these and no others
    import polars as pl
    F=glob.glob('F:/cs2-data/data/frames/*.parquet'); T=pl.concat([pl.scan_parquet(f).filter((pl.col('f')==0)&(pl.col('hp')>0)).select('key','rn','steamid','ct','X','Y','Z').collect() for f in F]).unique(['key','rn','steamid']).with_columns(m=pl.col('key').str.extract(r'de_(\w+)$'))
    for m,o in S.items():
        for s,L in o.items():
            Q=T.filter((pl.col('m')==m)&(pl.col('ct')==(s=='ct'))).select('X','Y','Z').to_numpy(); P=np.array(L)[:,:2]; D=np.hypot(*(Q[:,None,:2]-P[None]).transpose(2,0,1)); i=D.argmin(1); ok=D.min(1)<2; n=np.bincount(i[ok],minlength=len(L)); print(f'{m:9}{s:3} spawns {len(L):2}  players seen {len(Q):6}  on one of them {ok.mean():.4f}  fewest on one {n.min()}')
            for k,p in enumerate(L): p[2]=round(float(np.median(Q[ok&(i==k),2])),1) if n[k] else p[2]
if __name__=='__main__':
    os.makedirs(RAW,exist_ok=True); export(); out={w:bake(w) for w in WHO}
    with ThreadPoolExecutor(4) as ex: S=dict(ex.map(spawns,MAPS))
    ground(S); json.dump(dict(mesh=out,spawns=S),open(W+'/players.json','w')); print('spawn points',sum(len(v) for o in S.values() for v in o.values()))
