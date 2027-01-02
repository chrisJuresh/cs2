"""The callout under the mouse: which name belongs to every bit of floor on a map.
Usage (from F:/cs2-data): python code/callouts.py <site folder> [--sheets <folder>] [map ...]  ->  <site folder>/callouts.js
Every position in the match tables carries the name the game has for that area. Those names are coarse, so the finer ones of the site (data.js: where lineups are thrown from and land, positions, dots) are laid over them:
each bit of floor takes the name that is used most close by, measured along floor players really walk on, so a name does not leak through a wall. Floor far from every finer name gets the game's own, in plain words.
Without map names all are made. --sheets draws them on the radar, to check by eye. Names to correct are in ZONES and RENAME below."""
import sys, json, re, os, collections
import numpy as np, polars as pl
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import dijkstra
from scipy.spatial import cKDTree
CELL=32; CELLS='data/callouts_cells.parquet'
# The game's own name for an area, where its words, split up, are not what players say
ZONES=dict(all=dict(BombsiteA='A site',BombsiteB='B site',Middle='Mid',TopofMid='Top mid',LongA='A long',BackofA='Back of A',BackofB='Back of B',SnipersNest='Heaven'),
    inferno=dict(LowerMid='Second mid',Banana='Top banana',Deck='Second mid deck'),
    ancient=dict(Alley='B alley',MainHall='A main'),
    anubis=dict(CTSideUpper='CT spawn',PalaceInterior='Palace',Alley='CT alley',Street='T street'),
    mirage=dict(PalaceInterior='Palace',Truck='Van',Ladder='Ladder room',Apartments='B apartments',SnipersNest='Window',Scaffolding='Palace balcony'),
    nuke=dict(Observation='B window'),
    overpass=dict(Restroom='Toilets',Canal='T canal',Lobby='Bank',Stairs='Back of A',SideAlley='Alley'),
    train=dict(TSideUpper='T upper',LongDog='Popdog',ElectricalBox='E-box'),
    vertigo=dict(TCorridorUp='T mid',LadderTop='Ladder',LadderBottom='Ladder',Side='Sidewalk'),
    cache=dict(Useless='Useless room',CTLane='CT lane',LongA='A long'))
# Names of the site that describe one spot, as the callout for the ground around it. What is not here goes through short()
RENAME=dict(
    mirage={'Market window':'Market','Palace alley ledge':'Palace alley','Outside market door':'B site','Outside market window':'B site','Palace pillars':'Palace','Mid ledge':'Mid','Top mid corner':'Top mid','Side alley corner':'Side alley','CT alley':'CT spawn','CT':'CT spawn','Over palace':'Palace'},
    dust2={'Long doors, pit side':'Outside long doors','Past long doors':'Outside long doors','Outside tunnel':'Outside tunnels','Tunnel side of T spawn':'T spawn','Under A boxes':'Under A','First long doors':'Long doors','Second long doors':'Long doors','Start of catwalk':'Catwalk','Bottom tunnel stairs':'Tunnel stairs','Upper tunnels entrance':'Upper tunnels','Back lower tunnels':'Lower tunnels','Car outside long':'Outside long','B site box':'B site','Right side mid':'Top mid','Beside short stairs':'Short stairs','Box by short stairs':'Short stairs','Outside B window':'Outside B doors','Boxes by B tunnels':'B tunnel exit','B back site':'Back of B site','Default':'A default','Side':'Pit'},
    inferno={'Underpass entrance':'Bottom mid','CT side':'CT spawn','Second mid bridge':'Bridge','Second mid T side':'Second mid','Lower banana right':'Lower banana','Top banana corner':'Top banana','Front of arch':'Arch','Front of pit':'Pit','Front of A site':'A site','Close left B boxes':'B boxes','Apps hallway':'Apartments','Apps stairs':'Apartments','Apps':'Apartments','Top mid nook':'Top mid','B back corner':'B far boxes','CT to B road':'CT to B'},
    ancient={'A site CT':'A site','B side of cave':'Cave','Mid far corner':'Mid','Mid steps':'Mid','Temple door':'Temple','Temple hallway':'Temple','Red room ledge':'Red room','Back of red room':'Red room','Back of B long':'B long','Back alley':'B alley','Alley':'B alley','CT lane':'CT to A','Donut A exit':'Donut','Donut A side':'Donut','Donut mid exit':'Donut','House CT side':'House','T side slope':'Slope'},
    anubis={'Upper':'T upper','Top mid by A connector':'Top mid','B default plant':'B site','Top B connector':'B connector','Bottom B connector':'B connector','B connector stairs':'B connector','B connector corner':'B connector','Palace mid stairs':'Palace','A site steps':'A site','Below mid doors':'Canal','Canal by B connector':'Canal','Ruins above B main':'Ruins','Bridge exit':'Mid','Back of mid':'Top mid','Bottom A main':'A main','Top T stairs':'T stairs','A main corner':'A main','A main cubby':'A main','Top mid ledge':'Top mid','Top mid boxes':'Mid boxes','B site end':'B site','Camera':'Mid','Drop':'T upper','Walkway':'A connector','B site corner':'B site'},
    cache={'Beside shroud':'Shroud','B site east wall':'B site','Mid below vents':'Mid','Mid outside garage':'Mid','Checkers door':'Checkers','Sunroom door':'Sunroom','Forklift corner':'Forklift','Heaven stairs':'Heaven','Far end of A long':'A long','Truck side of A site':'Truck lane','Back B corner':'Back B site','Useless':'Useless room','A main doorway':'A main','A main alcove':'A main','Garage door':'Garage','A site corner':'A site','Outside A main':'Outside A','Tree room door':'Tree room','High B site':'B site','Back corner':'Quad','Boost front':'Boost'},
    nuke={'Wall behind silo':'T outside','Catwalk stairs':'Catwalk','Catwalk by heaven':'Catwalk','B catwalk':'B site','Past T red':'T red','Between silo and mini':'Mini','Outside mini':'Mini','T side yard':'Mid yard','Ramp by admin':'Ramp','Ramp by control':'Ramp','Ramp turn':'Ramp','Ramp boxes':'Ramp','Big box':'Ramp','Trophy door':'Trophy','CT yard corner':'CT yard','CT side':'CT yard','A corner by main':'A site','A site by main':'A site','A site by squeaky':'A site','A corner by squeaky':'A site','By main':'Main door','A barrels':'A site','Above A site':'Rafters','Mini corner':'Mini','Squeaky room':'Squeaky','Squeaky room doorway':'Squeaky','Squeaky door':'Squeaky','Lobby by hut':'Lobby','B site by decon':'B site','Under B window':'B site','Decon tunnel':'Decon','Decon door':'Decon','Stairs to B window':'B window','Tunnel stairs':'Tunnels','Lockers':'Locker room','Control doorway':'Control','Lobby roof edge':'Lobby roof','T roof':'Lobby roof','Hut exit':'Hut','Secret stairs':'Secret','Top of A barrels':'A site','Bottom of ramp':'Lower ramp'},
    overpass={'T end of long':'Long','A long':'Long','A long exit':'Long','Close left':'A site','A short stairs':'A short','Party stairs':'Party','Fountain stairs':'Fountain','Upper connector':'Connector','Connector stairs':'Connector','Water ledge':'Water','Toilets doorway':'Toilets','Tunnel exit':'Upper tunnels','Outside upper tunnels':'Upper tunnels','Middle of A site':'A site','Inside monster':'Monster','Monster mouth':'Monster','Connector exit':'Connector','Signpost':'A short'},
    train={'End of brown halls':'Brown halls','End of B halls walkway':'B halls','B halls walkway':'B halls','Top B halls':'B halls','Top lower B':'Lower B','T upper stairs':'T upper','Back T main':'T main','T main corner':'T main','T main ledge':'T main','Pushed up in T main':'T main','Outside T main':'T spawn','Far end of red train':'Red train','Between E-box and popdog':'E-box','Front red':'Red train','Back of yellow train':'Yellow train','On the A bomb train':'A bomb train','On the B bomb train':'B bomb train','Popdog stairs':'Popdog','Top popdog':'Popdog','Outside popdog':'Popdog','Tunnels door':'Tunnels','Back of tunnels':'Tunnels','Pigeons corner by ivy':'Pigeons','Upper B ledge':'Upper B','Below A heaven':'A site','A flatbed':'A flatbed','Connector corner':'Connector'},
    vertigo={'B site from stairs':'B site','T side of mid':'T mid','Upper T spawn':'T spawn','B platform side':'B platform','Lower half of A ramp':'A ramp','Middle of A ramp':'A ramp','A ramp ledge':'A ramp','Top A ramp':'A ramp','Bottom A ramp':'A ramp','Bottom ramp':'A ramp','A side':'Sidewalk','A fence corner':'A fence','A CT side':'A site','On the A default box':'A default','Top B stairs':'B stairs','Bottom B stairs':'B stairs','B stairs landing':'B stairs','Tunnel entrance':'Tunnels','B tunnel exit':'B tunnels','Lower B entrance':'Lower B','By the A boost box':'A boost box','B back corner':'B back rail','Elevator exit':'Elevators'})
# spots no lineup or position names, where the game's own area reaches too far: name, x, y, z
MORE=dict(dust2=[('Outside long doors',1060,180,14),('Outside long doors',1060,360,11),('Outside long doors',980,300,9)],
    overpass=[('Long',-3600,-300,553),('Long',-3350,-250,526),('Long',-3300,0,530),('Long',-3150,200,519)])
# the other name many players use for the same place, shown fainter beside the first. Only names that at least two callout guides give, and that are no other place on the map
ALSO=dict(
    mirage={'Window':"Sniper's nest",'Window room':"Sniper's nest",'Catwalk':'Cat','Market':'Kitchen','B apartments':'Apps','House':'T apartments','Van':'Car','Connector':'Con','Top connector':'Top con','Ticket booth':'Ticket'},
    dust2={'Catwalk':'Cat'},
    inferno={'Second mid':'Alt mid','Apartments':'Apps','Underpass':'Mexico','Coffins':'Spools','Truck':'Cart','B quad':'New box','Ruins':'Church'},
    nuke={'Outside':'Yard','Mini':'Main','Lobby roof':'T roof','Decon':'Single door'},
    ancient={'Lower mid':'Elbow','Red room':'Red'},
    anubis={'B connector':'E-box','Palace':'Temple','B main':'B long','T upper':'Carpet','T stairs':'Water stairs','Mid doors':'Double doors'},
    cache={'Shroud':'Boost boxes','Connector':'Z','Electrical box':'E-box'},
    overpass={'Toilets':'Bathrooms','Party':'Balloons','Connector':'Con'},
    train={'Connector':'Z','Popdog':'Underpass','E-box':'Electrical box'})
def short(n):
    """ 'Back of the van, watching mid' is a place to stand; the callout for that ground is the van """
    n=n.split(',')[0].strip(); m=re.sub(r'^(On top of the|On the|On|By the|Behind|Top of the|Bottom of the|Top of|Bottom of|Deep) ','',n); m=m[:1].upper()+m[1:]
    k=re.sub(r' (exit|entrance)$','',m); return m if k in('A','B','Mid','B CT') else k
def cells():
    if not os.path.exists(CELLS):
        p=pl.scan_parquet('data/all/positions.parquet').filter(pl.col('alive')&pl.col('place').is_not_null()&~pl.col('place').is_in(['','None']))
        p.with_columns(x=(pl.col('X')/CELL).floor().cast(pl.Int32),y=(pl.col('Y')/CELL).floor().cast(pl.Int32),z=(pl.col('Z')/24).round().cast(pl.Int32)).group_by('map_name','x','y','z','place').agg(n=pl.len(),h=pl.col('Z').mean()).collect().write_parquet(CELLS)
    return pl.read_parquet(CELLS)
def plain(s,names):
    """OutsideB -> Outside B, in the spelling the site has for it when it has one"""
    k=s.lower(); same=[n for n in names if re.sub('[^a-z]','',n.lower())==k]
    if same: return same[0]
    w=re.findall(r'CT(?![a-z])|[ABT](?=[A-Z]|$)|[A-Z][a-z]*',s); return ' '.join(v if i==0 or v in('A','B','T','CT') else v.lower() for i,v in enumerate(w))
def floors(g):
    """floor pieces: a column of the grid is cut where there is more than 72 units of nothing"""
    col=collections.defaultdict(list); out=[]
    for x,y,p,n,h in g.select('x','y','place','n','h').iter_rows(): col[x,y].append((h,n,p))
    for (x,y),v in col.items():
        v.sort(); run=[v[0]]
        for a in v[1:]+[(1e9,0,'')]:
            if a[0]-run[-1][0]>72:
                n=sum(q[1] for q in run)
                if n>=3:
                    c=collections.Counter()
                    for q in run: c[q[2]]+=q[1]
                    out.append((x,y,sum(q[0]*q[1] for q in run)/n,c.most_common(1)[0][0],n))
                run=[]
            run.append(a)
    return out
def named(M):
    for l in M['lineups']: yield M['origins'][l['origin']],l['stand'],1.; yield M['targets'][l['target']],l['land'],.7
    for s in M['sides'].values():
        for q in s['pos']+s.get('extra',[])+(s.get('holds') or []): yield q['name'],(q['x'],q['y'],q['z']),1.5
def spawns(site):
    t=open(f'{site}/models/players.js',encoding='utf-8').read(); return json.JSONDecoder().raw_decode(t[t.index('{',t.index('"at"')):])[0]
def one(a):
    m,M,g,sheets,home=a; m=m[3:]; zone={**ZONES['all'],**ZONES.get(m,{})}; ren=RENAME.get(m,{}); word=lambda n:ren.get(n) or ren.get(n.split(',')[0].strip()) or ren.get(short(n)) or short(n)
    M_=[*named(M),*((n,p[:3],1.5) for s,n in(('ct','CT spawn'),('t','T spawn')) for p in home[s])] # nobody is still at a spawn when the positions were taken
    F=floors(g); T=cKDTree([[(f[0]+.5)*CELL,(f[1]+.5)*CELL,f[2]] for f in F]); at=collections.defaultdict(list)
    for n,(x,y,z),w in M_: # where few matches were played, ground pros throw from can be missing
        d,i=T.query([x,y,z])
        if w>=1 and d>60: F.append((int(x//CELL),int(y//CELL),float(z),F[i][3],3))
    for i,f in enumerate(F): at[f[0],f[1]].append(i)
    P=np.array([[(f[0]+.5)*CELL,(f[1]+.5)*CELL,f[2]] for f in F]); I,J,W=[],[],[]
    for i,f in enumerate(F):
        for dx in(-1,0,1):
            for dy in(-1,0,1):
                for j in at.get((f[0]+dx,f[1]+dy),()) if dx or dy else ():
                    dz=abs(F[j][2]-f[2])
                    if dz<110: I.append(i); J.append(j); W.append(float(np.hypot(CELL*np.hypot(dx,dy),dz*2)))
    G=csr_matrix((W,(I,J)),shape=(len(F),)*2); T=cKDTree(P); seeds=collections.Counter()
    for n,(x,y,z),w in [*M_,*((n,at,6.) for n,*at in MORE.get(m,()))]:
        n=word(n)
        d,i=T.query([x,y,z])
        if d<130: seeds[int(i),n]+=w
    src=sorted({i for i,_ in seeds}); row={i:k for k,i in enumerate(src)}; D=dijkstra(G,indices=src,limit=420)
    names=sorted({n for _,n in seeds}); S=np.zeros((len(names),len(F))); Z=np.array([f[3] for f in F])
    for (i,n),w in seeds.items(): S[names.index(n)]+=np.where(np.isfinite(D[row[i]]),w**.5*np.exp(-np.minimum(D[row[i]],500)**2/(2*95**2)),0)*np.where(Z==Z[i],1,.35)
    best=S.argmax(0); top=S.max(0); lab=[names[b] if t>.012 else zone.get(z) or word(plain(z,names)) for b,t,z in zip(best,top,Z)]
    near=[G.indices[G.indptr[i]:G.indptr[i+1]] for i in range(len(F))]
    for _ in range(4): # rough edges and single cells take the name around them
        new=[]
        for i,l in enumerate(lab): c=collections.Counter(lab[j] for j in near[i]); c[l]+=1.5; new.append(c.most_common(1)[0][0])
        lab=new
    for small in(4,10): # and so do crumbs
        seen=set()
        for i in range(len(F)):
            if i in seen: continue
            blob=[i]; seen.add(i); edge=collections.Counter()
            for a in blob:
                for b in near[a]:
                    if lab[b]!=lab[i]: edge[lab[b]]+=1
                    elif b not in seen: seen.add(b); blob.append(b)
            if len(blob)<small: # one that touches nothing, such as the top of a wall, takes the nearest other name
                if not edge: d,o=T.query(P[i],60); near_=[lab[j] for e,j in zip(d,o) if lab[j]!=lab[i] and e<160]; edge.update(near_[:1])
                for a in blob if edge else (): lab[a]=edge.most_common(1)[0][0]
    col=collections.defaultdict(list)
    for f,l in zip(F,lab):
        if l: col[f[0],f[1]].append((f[2],l))
    # walls, boxes, ledges and quiet corners nobody stood on belong to the floor beside them. The page asks only where the map has ground
    K=list(col); T2=cKDTree(K); xs=[k[0] for k in K]; ys=[k[1] for k in K]; x0,x1,y0,y1=min(xs)-10,max(xs)+10,min(ys)-10,max(ys)+10
    grid=[[()]*(x1-x0+1) for _ in range(y1-y0+1)]
    for y in range(y0,y1+1):
        for x in range(x0,x1+1):
            d,i=T2.query([x,y]); v=col[x,y] if (x,y) in col else col[K[i]] if d<=10 else ()
            if len({l for _,l in v})==1: v=[(0,v[0][1])]
            grid[y-y0][x-x0]=tuple(sorted((round(h/CELL) if len(v)>1 else None,l) for h,l in v)) if v else ()
    used=sorted({l for r in grid for c in r for _,l in c}); kinds=[()]; runs=[]
    for r in grid:
        for c in r:
            if c not in kinds: kinds.append(c)
            k=kinds.index(c)
            if runs and runs[-1][0]==k: runs[-1][1]+=1
            else: runs.append([k,1])
    # where to write a name on the map: the spot deepest inside its area, large areas first. A second one only for another large area far from the first
    seen=set(); blobs=[]
    for i in range(len(F)):
        if i in seen: continue
        b=[i]; seen.add(i)
        for a in b:
            for j in near[a]:
                if lab[j]==lab[i] and j not in seen: seen.add(j); b.append(j)
        own=set(b); deep={a:0 for a in b if sum(j in own for j in near[a])<8}; q=list(deep)
        for a in q:
            for j in near[a]:
                if j in own and j not in deep: deep[j]=deep[a]+1; q.append(j)
        mid=P[b].mean(0); blobs.append((len(b),lab[i],P[max(b,key=lambda a:(deep.get(a,0),-float(((P[a]-mid)**2).sum())))]))
    spots=[]
    for n,l,p in sorted(blobs,key=lambda b:-b[0]):
        same=[s for s in spots if used[s[0]]==l]
        if l and (not same or n>=60 and all(np.hypot(p[0]-s[1],p[1]-s[2])>700 for s in same)): spots.append([used.index(l),*(round(float(v)) for v in p)])
    out=dict(x=x0,y=y0,w=x1-x0+1,names=used,also={n:a for n,a in ALSO.get(m,{}).items() if n in used},spots=spots,kinds=[[v for h,l in k for v in((used.index(l),) if h is None else (used.index(l),h))] for k in kinds],runs=[v for r in runs for v in r])
    if sheets: sheet(m,M,F,lab,sheets)
    return m,out,collections.Counter(lab)
def sheet(m,M,F,lab,to):
    from PIL import Image,ImageDraw,ImageFont
    import colorsys
    o=M['ov']; k=1.9; low=o.get('low'); font=ImageFont.truetype('arialbd.ttf',19); ns=sorted(set(lab)); hue={n:tuple(int(v*255) for v in colorsys.hsv_to_rgb(i*.618%1,.75,.95)) for i,n in enumerate(ns)}
    for part in(['upper','lower'] if low is not None else ['']):
        pick=[i for i,f in enumerate(F) if not part or (f[2]<low)==(part=='lower')]
        if not pick: continue
        im=Image.new('RGB',(int(1024*k),)*2,(25,25,28)); d=ImageDraw.Draw(im); px=lambda x,y:((x-o['x'])/o['s']*k,(o['y']-y)/o['s']*k); by=collections.defaultdict(list)
        for i in sorted(pick,key=lambda i:F[i][2]):
            x,y=px(F[i][0]*CELL,F[i][1]*CELL); s=CELL/o['s']*k; d.rectangle([x,y-s,x+s,y],fill=hue[lab[i]]); by[lab[i]].append((x,y))
        for n,v in by.items():
            v=np.array(v); c=v[((v-np.median(v,0))**2).sum(1).argmin()]; d.text(tuple(c),n,font=font,fill='white',anchor='mm',stroke_width=3,stroke_fill='black')
        b=im.point(lambda v:255 if v>40 else 0).getbbox(); im.crop((max(0,b[0]-60),b[1]-20,b[2]+60,b[3]+20)).save(f'{to}/{m}{part and "-"+part}.png')
def main():
    a=sys.argv[1:]; sheets=None
    if '--sheets' in a: i=a.index('--sheets'); sheets=a[i+1]; del a[i:i+2]; os.makedirs(sheets,exist_ok=True)
    site=a[0]; t=open(f'{site}/data.js',encoding='utf-8').read(); D=json.JSONDecoder().raw_decode(t[t.index('{'):])[0]['maps']; C=cells(); H=spawns(site); want=a[1:] or [m[3:] for m in D]; f=f'{site}/callouts.js'; done={}
    if a[1:] and os.path.exists(f): t=open(f,encoding='utf-8').read(); done=json.loads(t[t.index('{'):t.rindex('}')+1])
    for m in want: # about 3 seconds each: starting more processes takes longer than the work
        s,o,c=one(('de_'+m,D['de_'+m],C.filter(pl.col('map_name')=='de_'+m),sheets,H[m])); done[s]=o; print(s,len(o['names']),'names,',len(json.dumps(o))//1000,'KB:',', '.join(f'{n} {k}' for n,k in c.most_common()),flush=True)
    open(f,'w',encoding='utf-8',newline='\n').write('// made by pipeline/callouts.py: the name of every bit of floor, in squares of 32 units. kinds: what a square holds, [name] or [name, height, name, height...] where floors lie above each other; runs: kind, how many squares, row by row from x, y; spots: where to write a name on the map, [name, x, y, z], large areas first; also: the other name many players use\nwindow.CALLOUTS={\n'+',\n'.join(f'"{m}":'+json.dumps(done[m],ensure_ascii=False,separators=(',',':')) for m in [k[3:] for k in D] if m in done)+'\n}\n')
if __name__=='__main__': sys.stdout.reconfigure(encoding='utf-8'); main()
