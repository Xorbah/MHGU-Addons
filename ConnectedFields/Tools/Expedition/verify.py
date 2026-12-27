"""Compare every exported trail triangle with the displayed stage mesh and collision grid."""
from field import *
from trails import strips
from finishing import trail_colour
from clearance import check_trails
from connections import check_clearance
import hashlib
def verify_resources(world,data):
    from habitat import IPS, ESL, gathering, camp, fauna, departure, large_start
    from stream import INDEX,sample
    bykey={(n,t):b for n,t,b in world}
    for n,t,b in mapfiles():
        if t==IPS and n.endswith('m01d'):
            assert bykey[n,t]==gathering(b,write_report=False)
        if t==0x65375d5 and 'm01a00d' in n:assert bykey[n,t]==departure(sis.parse(b))
        if t==0x65375d5 and 'm01a01d' in n:
            assert bykey[n,t]==camp(sis.parse(b))
    for q in QUESTS:
        path=f'loc/arc/quest/q{q:07}.arc'
        qfiles={(n,t):b for n,t,b in entries(OUT/path)}
        assert any(t==ESL and f'z_m01{LIGHT}_' in n for n,t in qfiles)
        spawn='b_m01em066_00' if q==303 else 'b_m01em085_00'
        assert any(n.endswith(spawn) for n,t in qfiles)==(q!=201)
        for n,t,b in entries(GAME/path):
            if t==ESL and f'z_m01{LIGHT}_' in n:
                payload,animals=fauna(b)
                assert qfiles[n,t]==payload
                assert json.loads((LAB/f'fauna-{q}.json').read_text())==animals
                for area,offset in enumerate(struct.unpack_from('<14I',payload,8),1):
                    old=struct.unpack_from('<I',b,8+(area-1)*4)[0]
                    if area==1:
                        assert offset==64 and struct.unpack_from('<H',payload,offset+8)[0]==7
                    elif old:
                        size=10+36*struct.unpack_from('<H',b,old+8)[0]
                        assert payload[offset:offset+size]==b[old:old+size]
                    else:assert offset==0
            elif n.endswith(spawn):
                assert qfiles[n,t]==large_start(b,q)
                room,yaw,x,y,z=struct.unpack_from('<I4f',qfiles[n,t],12)
                assert room==1
                if NIGHT:
                    area=3 if q==303 else 5
                    local=np.array([x,y,z])-origins[area]
                    floor=height(area,*local[[0,2,1]])
                    assert floor is not None and abs(floor-local[1])<500,(q,local,floor)
                else:assert (yaw,x,y,z)==(-90.,4000.,-289.,2710.)
            else:assert qfiles[n,t]==b
    record=json.loads((LAB/'stream.json').read_text())
    keys=set()
    for n,t,b in data:
        if t==TEX and b[12]==1 and b[8]&63>1:
            m=b[8]&63;begin=20+4*m
            end=begin+struct.unpack_from('<I',b,begin-4)[0]
            keys.add(sample(b[begin:end]))
    binary=LAB/'engine_modules/CircularHUD/frontier.bin'
    assert binary.stat().st_size==record['sidecar_bytes']
    with binary.open('rb') as file:
        assert hashlib.file_digest(file,'sha256').hexdigest()==record['sha256']
        file.seek(0)
        magic,n=struct.unpack('<4sI',file.read(8))
        assert magic==b'JF02' and n==record['entries']<=640
        end=8+INDEX.size*n;last=-1
        intervals=[]
        for i in range(n):
            k,off,size,w,h,m,fmt,mask,bw,bh=INDEX.unpack(file.read(INDEX.size))
            assert k in keys and k>last and mask and off>=end and size<=24<<20
            assert bw<=w and bh<=h and m<=14
            assert size==sum(((max(1,w>>j)+3)//4)*((max(1,h>>j)+3)//4)*(8 if fmt in (19,25) else 16) for j in range(m))
            intervals.append((off,off+size))
            last=k
        for a,z in sorted(intervals):
            assert a==end
            end=z
        assert end==record['sidecar_bytes']
    return record

def inspect():
    rooms=list(ROOMS);edges=links(rooms)
    net=network()
    built=json.loads((LAB/'routes.json').read_text())
    net.require(CAMP,DROPS,[r['areas'] for r in built['paths']])
    assert built['origins']==origins.tolist()
    for route in built['paths']:
        v,width=path(*route['areas'])
        assert route['points']==v.tolist() and route['halfWidth']==width
    deck,rails,geo=strips(rooms)
    art=OUT/STAGE.relative_to(GAME)/'a01.arc'
    data=entries(art)
    names=[n.split('\\')[-1] for n,t,b in data if t==MOD]
    assert all(model_name(i) in names for i in rooms)
    sch=sdl.parse(next(b for n,t,b in data if t==sdl.T_SDL and n.endswith('-a00')))
    props={k:tr for idx,k,cl,tr in sdl.objects(sch)}
    for i in rooms:
        if i==1:continue
        obj=props[f'Field{i:02}']
        assert np.allclose(sdl.values(sch,obj['mPos'])[0][:3],origins[i])
        assert sdl.values(sch,obj['mpModel'])[0].endswith(model_name(i))
    model=mod.parse(next(b for n,t,b in data if t==MOD and n.endswith(model_name(1))))
    # Verify the native material name, stride and both UV sets. The MOD
    # indices and the order of the corresponding MRL entries can differ.
    materials={13:'XfBAN_W_1__m00_7',22:'XfB_W_0__m00_24',24:'XfB_N_W_0__m00_14',56:'XfB_N_W_0__m00_5',
               60:'XfB_N_W_0__m00_6',62:'XfB_N_W_0__m00_7'}
    used={}
    assert len(model['mesh_list'])>=len(geo)+max(materials)+1
    colours_checked=0
    for mesh,g in zip(model['mesh_list'][-len(geo):],geo):
        template=g[4].get('template',56 if g[4].get('bank') else 22)
        name=model['material_names'][mesh['material']]
        assert name==materials[template],(template,name)
        used[name]=used.get(name,0)+1
        assert (mesh['fmt'],mesh['stride'])==((0x49b4f02d,28) if template==22 else (0x926fd032,32))
        for offset in range(20,mesh['stride']-4,4):
            uv=np.ndarray((mesh['numVertices'],2),'<f2',buffer=model['vb'],
                          offset=mesh['streamOff']+offset,strides=(mesh['stride'],2))
            assert np.isfinite(uv).all() and np.array_equal(uv,g[2].astype('<f2'))
        vert=np.ndarray((mesh['numVertices'],3),'<f4',buffer=model['vb'],offset=mesh['streamOff'],strides=(mesh['stride'],4))
        assert np.array_equal(g[0].astype('f'),vert)
        colours=np.ndarray((mesh['numVertices'],4),'u1',buffer=model['vb'],
                           offset=mesh['streamOff']+mesh['stride']-4,strides=(mesh['stride'],1))
        assert np.all(colours[:,3]==g[4].get('opacity',255))
        if g[4].get('soil'):
            assert mesh['alpha']==3 and np.ptp(colours[:,3])>=230
            assert len(np.unique(colours[:,3]))>100
        assert np.array_equal(colours[:,:3],trail_colour(g[0],g[1],g[4],rooms))
        colours_checked+=len(colours)
        idx=np.frombuffer(model['ib'],'<u2',count=mesh['numIndices']+1,offset=mesh['indexStart']*2).reshape(-1,4)
        assert np.all(idx[:,3]==65535) and np.array_equal(idx[:,:3],g[3])
    assert set(used)==set(materials.values())
    from check_views import check_views
    camera=check_views(data,geo)
    assert all(item['intrusions']==0 for item in camera),camera
    world=entries(OUT/'loc/arc/stage/map_com/m01.arc')
    def pick(t,tail):return next(b for n,k,b in world if 'm01a01d' in n and k==t and n.endswith(tail))
    assert not sis.parse(pick(0x65375d5,'-info'))['sec'][1]
    counts={}
    for key,expect in [('g00',deck),('w00',rails)]:
        b=pick(sbc.T_SBC,key);assert b==pick(sbc.T_SBC,key+'-shell')
        s=sbc.parse(b)
        ids=np.frombuffer(s['tris'],'<u2').reshape(-1,16)[:,6:9]
        v=np.frombuffer(s['verts'],'<f4').reshape(-1,4)[:,:3]
        assert np.array_equal(v[ids[-len(expect):]],expect.astype('f'))
        assert np.isfinite(v).all() and ids.max()<len(v)
        counts[key]=len(ids)
        if key=='g00':
            trail_deck=v[ids[-len(expect):]]
            original_floor=v[ids[:-len(expect)]]
        if key=='w00':walls=v[ids]
    clearance=check_trails(trail_deck,walls,edges,original_floor)
    REVIEW.mkdir(parents=True,exist_ok=True)
    (REVIEW/'Trail clearance.json').write_text(json.dumps(clearance,indent=2))
    check_clearance(clearance,net,DROPS)
    for row in clearance:
        edge=tuple(row['areas'])
        if edge in DROP_LIPS:
            lip=np.array(row['wall_intersections'][0])
            assert np.linalg.norm(lip[[0,2]]-DROP_LIPS[edge])<150,row
    record=verify_resources(world,data)
    report={'stage':STAGE.name,'quests':list(QUESTS),'stream':record,'scope':'Archive checks only. Walking every connection and quest completion require live tests.',
        'rooms':len(rooms),'links':len(edges),'two_way':len(edges)-len(net.one_way),'one_way':list(net.one_way[0]) if len(net.one_way)==1 else list(net.one_way),
        'original_directions':len(net.directions),'directed_drops':net.one_way,
        'wall_hit_sections':sum(len(row['wall_intersections']) for row in clearance),
        'supported_ends':2*len(clearance),
        'raised_floor_hits':sum(row['raised_floor_hits'] for row in clearance),
        'map_sha256':hashlib.file_digest((OUT/'loc/arc/stage/map_com/m01.arc').open('rb'),'sha256').hexdigest(),
        'terrain_triangles':counts['g00'],'wall_triangles':counts['w00'],'matched_trail_triangles':len(deck),
        'verified_meshes_by_material':used,'verified_vertex_colours':colours_checked,
        'camera_corridor_intrusions':sum(row['intrusions'] for row in camera),
        'art_bytes':art.stat().st_size,'sha256':hashlib.file_digest(art.open('rb'),'sha256').hexdigest()}
    print(json.dumps(report,indent=2))
    (REVIEW/'Archive checks.json').write_text(json.dumps(report,indent=2))
if __name__=='__main__':inspect()
