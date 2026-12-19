"""Smarter — Dusk House. Blender 5.2 / Cycles; metres, fully procedural.
blender -b --factory-startup -P build_scene.py -- final [width] [samples] [METAL|CPU]
Use 'proof' instead of 'final' for a small lighting proof in the system temp directory.
"""
import bpy, sys, math, random, json, tempfile
from bpy_extras.object_utils import world_to_camera_view
from math import cos,sin,pi,sqrt,exp,radians
from mathutils import Vector, Euler
from pathlib import Path
argv=sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []
final=bool(argv and argv[0]=='final')
W=int(argv[1]) if len(argv)>1 else (1920 if final else 820)
spp=int(argv[2]) if len(argv)>2 else (36 if final else 5)
metal=len(argv)>3 and argv[3]=='METAL'
root=Path(__file__).resolve().parent
out=root/'renders' if final else Path(tempfile.gettempdir())/'smarter-dusk-proof'
out.mkdir(parents=True,exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
C=bpy.context
D=bpy.data
scene=C.scene
scene.name='Dusk House | SMARTER'
scene.render.engine='CYCLES'
scene.cycles.samples=spp
scene.cycles.use_denoising=True
scene.cycles.max_bounces=6
scene.cycles.diffuse_bounces=3
scene.cycles.glossy_bounces=3
scene.cycles.transmission_bounces=3
scene.cycles.sample_clamp_indirect=5
scene.cycles.use_adaptive_sampling=True
scene.cycles.adaptive_threshold=.035 if final else .12
scene.render.resolution_x=W
scene.render.resolution_y=W//2
scene.render.resolution_percentage=100
scene.render.film_transparent=False
scene.render.use_persistent_data=True
scene.cycles.seed=71
scene.view_settings.view_transform='AgX'
scene.view_settings.look='AgX - Medium High Contrast'
scene.view_settings.exposure=3.96  # Same exposure for every light state.
scene.render.image_settings.file_format='WEBP' if final else 'PNG'
scene.render.image_settings.quality=94
scene.render.image_settings.color_mode='RGB'
if metal:
    prefs=C.preferences.addons['cycles'].preferences
    prefs.compute_device_type='METAL'
    prefs.refresh_devices()
    for d in prefs.devices: d.use=d.type=='METAL'
    scene.cycles.device='GPU'
world=scene.world=D.worlds.new('Evening skylight')
world.node_tree.nodes['Background'].inputs[0].default_value=(.26,.41,.73,1)
world.node_tree.nodes['Background'].inputs[1].default_value=.21/32
random.seed(117)
U=random.uniform
def section(name):
    global col
    col=D.collections.new(name)
    scene.collection.children.link(col)
def put(name,data,pos=(0,0,0),rot=(0,0,0)):
    ob=D.objects.new(name,data);col.objects.link(ob)
    ob.location=pos;ob.rotation_euler=rot
    return ob
def mesh(name,V,F,m,pos=(0,0,0),rot=(0,0,0),smooth=False,bevel=0):
    g=D.meshes.new(name);g.from_pydata(V,[],F); g.update()
    if m:g.materials.append(m)
    o=put(name,g,pos,rot)
    if smooth:g.polygons.foreach_set('use_smooth',[True]*len(F))
    if bevel:
        mod=o.modifiers.new('Edge radius','BEVEL');mod.width=bevel;mod.segments=4 if bevel<.025 else 8
        mod.harden_normals=True
    return o
def box(name,p,d,m,b=0,r=(0,0,0)):
    x,y,z=[i*.5 for i in d]
    return mesh(name,[(a*x,c*y,e*z) for e in (-1,1) for a,c in [(-1,-1),(1,-1),(1,1),(-1,1)]],
        [(3,2,1,0),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)],m,p,r,bevel=b)
def lathe(name,p,profile,m,r=(0,0,0),n=80):
    V=[];F=[]
    for radius,z in profile:
        for i in range(n):
            a=i*2*pi/n
            V.append((radius*cos(a),radius*sin(a),z))
    for j in range(len(profile)-1):
        for i in range(n):
            a=j*n+i;b=j*n+(i+1)%n;F.append((a,b,b+n,a+n))
    return mesh(name,V,F,m,p,r,True)
def cyl(name,p,rad,h,m,b=.001,r=(0,0,0),n=64):
    b=min(rad*.32,b,h*.42);z=h*.5
    return lathe(name,p,[(0,-z),(rad-b,-z),(rad-b*.28,-z+b*.28),(rad,-z+b),(rad,z-b),(rad-b*.28,z-b*.28),(rad-b,z),(0,z)],m,r,n)
def line(name,pts,m,width,cyclic=False):
    cu=D.curves.new(name,'CURVE');cu.dimensions='3D';cu.materials.append(m);cu.bevel_depth=width;cu.bevel_resolution=2
    sp=cu.splines.new('POLY');sp.points.add(len(pts)-1)
    for a,v in zip(sp.points,pts):
        a.co=(*v[:3],1)
        if len(v)>3:a.radius=v[3]
    sp.use_cyclic_u=cyclic
    return put(name,cu)
def rgb(c):
    if type(c)!=str:return c
    return tuple(((int(c[i:i+2],16)/255+.055)/1.055)**2.4 for i in (0,2,4))
def mat(name,color,rough=.6,metal=0,noise=None,bump=None,sheen=0,emit=0):
    m=D.materials.new(name);m.diffuse_color=(*rgb(color),1)
    n=m.node_tree.nodes;L=m.node_tree.links.new;bs=n['Principled BSDF']
    bs.inputs['Base Color'].default_value=m.diffuse_color
    bs.inputs['Metallic'].default_value=metal;bs.inputs['Roughness'].default_value=rough
    bs.inputs['Sheen Weight'].default_value=sheen
    if emit:
        bs.inputs['Emission Color'].default_value=m.diffuse_color;bs.inputs['Emission Strength'].default_value=emit
    def nd(kind,x,y):
        v=n.new('ShaderNode'+kind);v.location=(x,y);return v
    if noise or bump: coord=nd('TexCoord',-1060,0).outputs['Object']
    if noise:
        color2,scale,dist=noise
        mp=nd('VectorMath',-860,130);mp.operation='MULTIPLY';mp.inputs[1].default_value=scale;L(coord,mp.inputs[0])
        tex=nd('TexNoise',-650,150)
        L(mp.outputs[0],tex.inputs[0]);tex.inputs['Scale'].default_value=1
        tex.inputs['Detail'].default_value=6;tex.inputs['Roughness'].default_value=.65;tex.inputs['Distortion'].default_value=dist
        cr=nd('ValToRGB',-380,100)
        for stop,value,colr in zip(cr.color_ramp.elements,[.27,.72],[color,color2]):
            stop.position=value;stop.color=(*rgb(colr),1)
        L(tex.outputs[0],cr.inputs[0]);L(cr.outputs[0],bs.inputs['Base Color'])
    if bump:
        f,d,s=bump;tx=nd('TexNoise',-620,-290);L(coord,tx.inputs[0]);tx.inputs['Scale'].default_value=f;tx.inputs['Detail'].default_value=3
        bm=nd('Bump',-350,-290)
        bm.inputs['Strength'].default_value=s;bm.inputs['Distance'].default_value=d;L(tx.outputs[0],bm.inputs['Height']);L(bm.outputs[0],bs.inputs['Normal'])
    return m
def aim(o,target):o.rotation_euler=(Vector(target)-o.location).to_track_quat('-Z','Y').to_euler()
def area(name,p,t,d,watts,color,shape='RECTANGLE'):
    l=D.lights.new(name,'AREA');l.shape=shape;l.size=d[0]
    if shape=='RECTANGLE':l.size_y=d[1]
    l.energy=watts/32;l.color=rgb(color);o=put(name,l,p);aim(o,t);return o
section('00 | Architectural camera')
cam=put('Dusk | 32mm',D.cameras.new('Architectural'),(0,-7.6,1.46))
cam.data.lens=32;cam.data.sensor_width=36
aim(cam,(0,0,1.46));scene.camera=cam
plaster=mat('Shell • lime plaster','ac9e8b',.81,noise=('cabcab',(1.8,1.8,1.8),.19),bump=(175,.002,.35))
chalk=mat('Ceiling • chalk','d9d1c3',.86,bump=(120,.002,.25))
clay=mat('Honed travertine','8a7963',.48,noise=('e7d5be',(3,3,24),1.2),bump=(115,.003,.42))
tuff=mat('Bush-hammered stone','8d877b',.87,noise=('c5b8a7',(2,1,7),.5),bump=(95,.008,.36))
walnut=mat('Smoked walnut','231d1b',.42,noise=('78553c',(39,28,2.4),1.9),bump=(120,.002,.23))
oak=mat('American walnut','35261e',.36,noise=('986f51',(2.2,32,48),2),bump=(135,.002,.22))
black=mat('Wrought iron','1c1a19',.42,.55)
bronze=mat('Patinated brass','a37547',.36,.77)
shadow=mat('Shadow line','161412',.79)
ceramic=mat('Tenmoku glaze','342e2b',.22,.14,noise=('161718',(22,22,22),.15),bump=(240,.0019,.36))
cream=mat('Porcelain','e4dccb',.27)
ivory=mat('Paper','e7dac3',.73,bump=(180,.001,.15))
sand=mat('Sandstone','c4a37d',.69,noise=('907057',(8,8,12),.6),bump=(120,.005,.38))
terracotta=mat('Burnt sienna','ae492a',.69,bump=(125,.003,.35))
led=mat('2700 K | concealed','ffbc75',.6,emit=4/32)
def fabric(name,col1,col2):
    return mat(name,col1,.83,noise=(col2,(90,90,90),.16),bump=(318,.007,.47),sheen=.19)
linen=fabric('Oatmeal bouclé','b39d84','ede3d5')
taupe=fabric('Cocoa linen','564338','8b7258')
ecru=fabric('Almond linen','bb9b75','e7d5b8')
rust=fabric('Russet velvet','702f1a','ae502b')
forest=fabric('Dark olive','34332a','656449')
rug=fabric('Hand knotted wool','88725b','c5b9a7')
leather=mat('Tobacco leather','663422',.46,noise=('9b5736',(9,9,9),.38),bump=(230,.0019,.31))
section('01 | Shell and joinery')
box('Floor bed',(0,-1.2,-.07),(11,7.6,.1),shadow)
planks=[mat('Oak flooring %02d'%i,a,.46,noise=(b,(28,1.55,8),2.2),bump=(155,.001,.18)) for i,(a,b) in enumerate([('523c2c','926e4f'),('614737','9b7b57'),('4f3b30','8a694c'),('62432f','a6825d')])]
for i in range(48):
    x=(i-23.5)*.22;y=-6-U(0,2)
    while y<1.91:
        yl=min(1.91-y,U(1.65,2.75))
        box('Parquet',(x,y+yl/2,-.012),(.2192,yl-.001,.024),random.choice(planks),.0008)
        y+=yl
box('Soffit',(0,-1.8,3.34),(10.5,7.38,.18),chalk)
box('Left return',(-4.64,-1,1.65),(.22,6,3.3),walnut)
box('Right return',(4.64,-1,1.65),(.22,6,3.3),plaster)
box('Gallery plaster',(-2.91,2.07,1.65),(3.5,.26,3.3),plaster,.008)
box('Floating reveal',(-2.83,1.92,.047),(3.48,.045,.094),walnut,.003)
box('Panel backing',(-.02,2.04,1.64),(2.4,.20,3.28),shadow)
for i in range(4):
    box('Continuous walnut leaf',(-.94+i*.472,1.898,1.62),(.469,.109,3.236),walnut,.003)
for i in range(9):
    box('Fluted return',(.748+i*.052,1.888,1.62),(.037,.111,3.232),oak if i==0 else walnut,.005)
for i in range(7):
    box('Fluted reveal',(-4.49+i*.057,1.897,1.62),(.042,.108,3.234),walnut,.003)
box('Trim',(-1.188,1.846,1.625),(.012,.063,3.247),bronze,.001)
box('Graze',(-1.213,1.908,1.625),(.015,.016,3.19),led)
box('Garden lintel',(2.86,2.034,3.11),(3.44,.56,.36),walnut,.007)
box('Black reveal',(1.208,1.975,1.5),(.074,.26,3.0),black,.002)
box('Track',(2.91,1.909,.008),(3.42,.12,.016),black,.002)
box('Door track',(2.91,1.89,2.891),(3.44,.155,.08),black,.002)
box('Door jamb',(4.16,1.92,1.45),(.038,.095,2.92),black,.003)
box('Concealed cove',(-1.7,1.614,3.22),(5.63,.32,.095),plaster,.009)
box('Linear reflector',(-1.7,1.771,3.198),(5.58,.019,.018),led,.002)
for x in [-4.455,4.455]:
    box('Perimeter shadow reveal',(x,-1.45,3.245),(.082,6.7,.015),shadow)
box('Console shadow',(-2.66,1.739,.415),(2.88,.389,.34),shadow,.005)
box('Console | top',(-2.66,1.706,.608),(2.9,.46,.055),clay,.009)
for i in range(4):
    box('Flush drawer',(-3.74+i*.72,1.522,.412),(.716,.052,.327),oak,.005)
box('Under-cabinet strip',(-2.66,1.628,.243),(2.76,.02,.008),led)

section('02 | Strata • sculptural relief')
ax=-2.647;az=1.738;aw=1.63;ah=1.75
box('Walnut frame',(ax,1.89,az),(aw,.091,ah),oak,.006)
box('Shadow box',(ax,1.844,az),(aw-.033,.015,ah-.033),shadow,.003)
box('Cotton rag',(ax,1.824,az),(aw-.075,.033,ah-.075),ivory,.002)
# Geometric sun and cut limestone waves cast real shadows under grazing light.
cyl('Vermilion sun',(ax+.165,1.79,az+.249),.274,.026,terracotta,.004,(pi/2,0,0),128)
for i in range(27):
    r=.185+.0127*i
    pts=[(ax-.21-r,1.794,az-.782),(ax-.21-r,1.794,az+.077)]
    for j in range(71):
        t=pi-j*pi/70
        pts.append((ax-.21+r*cos(t),1.794,az+.077+r*sin(t)))
    pts.append((ax-.21+r,1.794,az-.782))
    line('Embossed arch',pts,ivory,.0056)
def horizon(level,fn,m):
    V=[];F=[]
    for i in range(101):
        x=-.773+1.546*i/100
        z=fn(x)
        for y,h in [(0,-.831),(0,z),(.018,z),(.018,-.831)]:V.append((x,level+y,h))
        if i:
            for j in range(4):
                k=(j+1)%4
                F.append((4*i-4+j,4*i+j,4*i+k,4*i-4+k))
    F.extend([(3,2,1,0),(400,401,402,403)])
    mesh('Topography',V,F,m,(ax,0,az),bevel=.001)
horizon(1.757,lambda x:-.108+.27*sin(x*3.5-1.15),sand)
horizon(1.735,lambda x:-.464+.325*cos(x*3+1.96),ceramic)
horizon(1.71,lambda x:-.648+.23*sin(4*x),clay)
def vessel(name,x,y,z,h,r,m,profile):
    return lathe(name,(x,y,z),[(a*r,b*h) for a,b in profile],m)
bulb=[(0,0),(.43,0),(.47,.04),(.76,.11),(.955,.26),(1,.43),(.94,.55),(.81,.64),(.43,.78),(.31,.85),(.31,.98),(.33,1),(.22,1),(.22,.8),(0,.72)]
bowl=[(0,0),(.38,0),(.4,.15),(.66,.27),(.91,.68),(1,.99),(.963,1),(.876,.72),(.64,.35),(.3,.22),(0,.21)]
vessel('Sake bottle',-3.74,1.606,.636,.381,.118,ceramic,bulb)
vessel('Bud vase',-3.526,1.637,.636,.196,.096,sand,bulb)
vessel('Stone bowl',-1.764,1.672,.636,.094,.214,ceramic,bowl)
def books(x,y,z,w):
    for j,(m,ang) in enumerate([(shadow,.123),(ecru,.193),(terracotta,.056)]):
        wid=w*(1-j*.064);th=.038-j*.005
        for delta,ma,thick in [(th*.5,ivory,th-.006),(.0015,m,.003),(th-.0015,m,.003)]:
            box('Monograph',(x,y,z+delta),(wid,wid*.69,thick),ma,.001,(0,0,ang))
        z+=th
    return z
books(-3.245,1.55,.636,.296)
section('03 | The linen lounge')
box('Rug • bound perimeter',(-.01,-.49,.015),(5.34,3.44,.028),rug,.013)
for k in range(6):
    for x in [-1,1]:
        box('Woven selvedge',(.002+x*(2.53-k*.012),-.49,.029),(.004,3.43,.001),taupe)
for y in [-2.13,1.15]:
    for k in range(4):
        box('Woven selvedge',(-.01,y+k*.009,.029),(5.321,.003,.001),taupe)
def cushion(name,p,d,m,e=.28,r=(0,0,0),wr=.005,welt=False):
    # Superellipsoids with small eased creases radiating from the seam.
    def power(v):return math.copysign(abs(v)**e,v)
    def pt(a,b,t=1):
        x=power(cos(b))*power(cos(a));y=power(cos(b))*power(sin(a));z=power(sin(b))
        u=x*1.7+y*.83+z*.21
        w=(sin(u*16+sin(y*6)+z*4)+.48*sin(x*27+y*45+z*.65))*wr
        w*=min(1,(abs(x*y)+abs(y*z)+abs(z*x))**3)
        return x*(d[0]/2*t+w),y*(d[1]/2*t+w),z*(d[2]/2*t+w)
    V=[];F=[];A=96;B=52
    for j in range(B+1):
        for i in range(A):
            a=2*pi*i/A;b=pi*(j/B-.5)
            V.append(pt(a,b))
            if j:
                k=(j-1)*A+i;q=(j-1)*A+(i+1)%A;F.append((k,q,q+A,k+A))
    ob=mesh(name,V,F,m,p,r,True)
    if welt:
        seam=line('Self-piping',[pt(i*pi/96,0,1.002) for i in range(192)],m,.0028,True)
        seam.location=p;seam.rotation_euler=r
    return ob
sx=-.28
box('Shadow plinth',(sx,.577,.121),(3.12,.86,.16),walnut,.026)
for i in range(3):
    x=sx+(i-1)*1.085
    cushion('Modular seat base',(x,.518,.204),(1.088,1.046,.224),linen,.145,wr=.001)
    cushion('Feather seat',(x,.444,.374),(1.092,.94,.228),linen,.32,wr=.003,welt=True)
    cushion('Upholstered back',(x,.992,.605),(1.088,.291,.806),linen,.255,(-.125,0,0),.004)
    cushion('Back cushion',(x,.822,.747),(1.079,.32,.56),linen,.41,(-.218,.017*(1-i),0),.012)
for sign in [-1,1]:
    x=sx+1.718*sign
    cushion('Track arm',(x,.543,.432),(.307,1.039,.643),linen,.32,wr=.003)
for i,(x,y,m,s,twist,lean) in enumerate([(-1.615,.46,taupe,.53,-.22,-.31),(-1.227,.372,rust,.425,.15,-.26),(.825,.565,ecru,.546,-.13,.27),(1.088,.408,forest,.475,.24,.25)]):
    cushion('Loose cushion',(x,y,.48+s*.46),(s,.242,s),m,.53,(-.285,lean,twist),.011)
cushion('Lumbar',(.605,.362,.58),(.63,.235,.269),taupe,.49,(-.23,.13,.063),.009)
# Draped linen, defined by its folded cross section and the seat contours.
V=[];F=[]
path=[(.69,.55),(.45,.516),(.2,.522),(.052,.496),(-.02,.444),(-.072,.31),(-.102,.157),(-.168,.075),(-.28,.047),(-.37,.048)]
for j in range((len(path)-1)*10+1):
    k=min(j//10,len(path)-2);v=j/10-k
    def cr(d):
        a,b,c,e=[path[max(0,min(len(path)-1,k+i))][d] for i in [-1,0,1,2]]
        return b+.5*v*(c-a+v*(2*a-5*b+4*c-e+v*(-a+3*b-3*c+e)))
    for i in range(65):
        u=i/64; t=j/90
        w=.016*sin(25*u+3*t+1.1*sin(9*u+6*t))+.009*cos(59*u+5*t)+.006*sin(14*u-5*t)
        y,z=cr(0),cr(1)
        V.append((-1.6+u*.57+.128*t+.022*sin(u*6+t*11),y-w*sin(pi*t)-.045*cos(8*u)*t**6,z+w*(.75+.22*cos(t*5))+.01*sin(7*u)*t**5))
        if j and i:
            a=j*65+i; F.append((a-66,a-1,a,a-65))
throw=mesh('Loose woven throw',V,F,ecru,smooth=True)
throw.modifiers.new('Hem','SOLIDIFY').thickness=.004
for i in range(1,65):
    a=Vector(V[-i]);b=a+Vector((U(-.014,.014),U(-.085,-.038),.033-a.z))
    line('Fringe',[a,b],ecru,.0022)
# Bent oak sling chair
def chair(pos,angle):
    R=Euler((0,0,angle)).to_matrix()
    def world(v):return Vector(pos)+R@Vector(v)
    for s in (-1,1):
        for p,q in [((s*.415,.43,.06),(s*.415,-.286,.613)),((s*.415,-.36,.06),(s*.415,.301,.526)),((s*.415,-.302,.606),(s*.415,.314,.568))]:
            a,b=world(p),world(q);v=b-a
            box('Walnut strut',(a+b)/2,(.055,.056,v.length+.037),oak,.018,v.to_track_quat('Z','Y').to_euler())
        cyl('Pivot',world((s*.45,.002,.391)),.02,.012,bronze,.002,(0,pi/2,angle))
    box('Chair base',world((0,.02,.291)),(.787,.765,.069),walnut,.019,(-.13,0,angle))
    cushion('Saddle leather',world((0,-.042,.376)),(.85,.794,.171),leather,.35,(-.14,0,angle),.005,True)
    cushion('Sling',world((0,.329,.62)),(.865,.18,.695),leather,.349,(-.31,0,angle),.006,True)
chair((-2.22,-.919,.0),1.047)
section('04 | Stone and ceramics')
tx,ty=-.04,-.961
cyl('Coffee table | bronze foot',(tx,ty,.064),.441,.063,bronze,.006)
cyl('Coffee table | drum',(tx,ty,.18),.478,.22,walnut,.008,n=112)
for i in range(100):
    a=2*pi*i/100
    cyl('Reeded base',(tx+.479*cos(a),ty+.479*sin(a),.18),.013,.202,walnut,.002,n=10)
cyl('Bullnose travertine top',(tx,ty,.308),.757,.103,clay,.034,n=144)
books(tx+.266,ty-.029,.36,.366)
vase_x,vase_y=tx-.245,ty+.095
vessel('Wabi vessel',vase_x,vase_y,.36,.31,.118,ceramic,bulb)
vessel('Tea bowl',tx-.454,ty-.153,.36,.073,.089,cream,bowl)
cyl('Tea', (tx-.454,ty-.153,.422),.076,.001,oak,.0002)
vessel('Dish',tx+.289,ty-.045,.459,.04,.11,bronze,bowl)

section('05 | Lakeside terrace')
box('Courtyard gravel',(3.4,3.56,-.091),(5.4,3.32,.11),tuff,.005)
for i in range(5):
    box('Pavers',(1.67+i*.728,2.216,-.028),(.713,.59,.07),tuff,.006)
# Keep the same maple and cut stems across revisions of the distant landscape.
for _ in range(603): random.random()
for k in range(2):
    V=[];F=[]
    for z in range(31):
        h=z/30
        for i in range(201):
            u=i/200
            x=4.415-(1-.16*h)*(.505+.067*k)*u
            y=1.52+.067*sin(10*pi*u+sin(16*u)*.28+.37*h)+.009*cos(15*u+h*5)-.138*k
            V.append((x,y,.026+.023*cos(20*u)*(1-h)**20+3.216*h))
            if i*z:
                a=z*201+i;F.append((a-201,a-202,a-1,a))
    mesh('Drapes',V,F,linen,smooth=True)
bark=mat('Acer bark','72543c',.84,noise=('ac9570',(25,25,4),1.25),bump=(75,.006,.44))
leaves=[mat('Leaves '+str(i),c,.69) for i,c in enumerate(['697036','92924c','384827','546631','949455'])]
for m in leaves:
    n=m.node_tree.nodes;L=m.node_tree.links.new
    trans=n.new('ShaderNodeBsdfTranslucent');trans.location=(25,-410);trans.inputs[0].default_value=m.diffuse_color
    mix=n.new('ShaderNodeMixShader');mix.location=(330,70);mix.inputs[0].default_value=.38;L(trans.outputs[0],mix.inputs[2]);L(n['Principled BSDF'].outputs[0],mix.inputs[1]);L(mix.outputs[0],n['Material Output'].inputs[0])
def V(x,y,z):return Vector((x,y,z))
def foliage(name,stems,leafsize):
    verts=[];faces=[];mats=[]
    for center,tangent,count in stems:
        for i in range(count):
            a=U(0,6.28)
            v=V(cos(a),sin(a),U(-.8,.6))
            p=center+tangent*U(-1,0)
            size=U(.61,1.18)*leafsize
            d=(tangent.normalized()*.44+v).normalized()*size
            t=d.cross(V(U(-.8,.8),U(-.8,.8),1)).normalized()*size*.19
            mid=p+d*.46;end=p+d-V(0,0,.23*size);l=len(verts)
            verts.extend([p,mid+t,mid+V(0,0,.071*size),mid-t,end])
            faces.extend([(l,l+1,l+2),(l,l+2,l+3),(l+1,l+4,l+2),(l+2,l+4,l+3)])
            mats.extend([random.randrange(len(leaves))]*4)
    o=mesh(name,verts,faces,None)
    for m in leaves:o.data.materials.append(m)
    o.data.polygons.foreach_set('material_index',mats)
branches=[];sprays=[]
def twig(start,end,rad,n=4):
    points=[];d=end-start
    for j in range(n+1):
        t=j/n
        w=sin(t*pi)*d.length
        p=start+d*t+V(U(-.07,.07)*w,U(-.061,.061)*w,U(-.064,.065)*w)
        points.append((*p,rad*(1-.55*t)))
    branches.append(points)
def add_bough(o,a,length,radius,forks,lift):
    d=V(length*cos(a),length*sin(a),lift)
    end=o+d
    twig(o,end,radius)
    if forks:
        for j in range(3):
            add_bough(o+d*U(.62,1.0),a+(j-1)*U(.58,1.54)+U(-.39,.39),U(.44,.85)*length,radius*.56,forks-1,lift*U(.26,.69)+U(-.034,.027))
    else:
        for j in range(5):
            ang=U(-3,3);l=U(.097,.227)
            u=V(l*cos(ang),l*sin(ang),U(-.035,.153));start=o+d*U(.2,1.)
            twig(start,start+u,.00195,2)
            sprays.append((start+u,u,random.randint(13,19)))
def bundle(name,branches,m):
    cu=D.curves.new(name,'CURVE');cu.dimensions='3D';cu.materials.append(m);cu.bevel_depth=1;cu.bevel_resolution=1;cu.use_fill_caps=True
    for pts in branches:
        sp=cu.splines.new('POLY');sp.points.add(len(pts)-1)
        for a,v in zip(sp.points,pts):a.co=(*v[:3],1);a.radius=v[3]
    return put(name,cu)
trunks=[[(0,0,0),(-.08,.02,.53),(.034,.08,1.09),(.021,.1,1.47),(.36,.09,1.96),(.5,.16,2.46)],
        [(-.03,0,.04),(-.163,0,.67),(-.44,-.02,1.02),(-.56,.07,1.43),(-.827,.08,1.79)],
        [(-.06,0,.46),(.168,-.085,.78),(.52,-.2,1.05),(.78,-.22,1.48)],
        [(0,0,.0),(-.01,-.16,.56),(-.14,-.296,1.19),(-.061,-.37,1.73),(-.25,-.23,2.23)]]
for k,coords in enumerate(trunks):
    points=[V(3.47,3.75,-.039)+Vector(x) for x in coords];r0=[.053,.032,.028,.025][k]
    branches.append([(*p,r0*(1-.89*(j/(len(points)-1)))) for j,p in enumerate(points)])
    for j,p in enumerate(points):
        if j==0 or p.z<.7:continue
        count=5 if j==len(points)-1 else 2
        for a in range(count):
            ang=U(0,pi*2)
            add_bough(p,ang,U(.215,.423),.011,2,U(.11,.33) if p.z<2.15 else U(.082,.258))
bundle('Japanese maple • tracery',branches,bark)
foliage('Summer canopy',sprays,.088)
branches=[];sprays=[]
for j in range(4):
    p=V(vase_x,vase_y,.612)
    u=V([-.242,-.048,.192,.134][j],U(-.087,.09),[.251,.433,.291,.176][j])
    twig(p,p+u,.004,7)
    for i in range(5):
        a=(i*2+j)*1.42;d=V(.103*cos(a),.107*sin(a),U(.052,.163));s=p+u*(.38+.139*i);twig(s,s+d,.0024,3)
        sprays.append((s+d,d,6))
bundle('Cut stems',branches,bark);foliage('Vase • olive stems',sprays,.064)
# Rocks and grass
random.seed(41)
for i in range(31):
    rr=U(.074,.326);x=U(1.49,5.51);y=U(2.76,4.43)
    if abs(x-3.6)<.46 or (x<3.3 and y<3.4):continue
    if 2.8<x<3.3:x-=.71  # Keep the sightline between the lamp and the maple clear.
    cushion('Basalt',(x,y,0),(rr*2,rr*1.58,rr*1.46),random.choice([tuff,ceramic,shadow]),.72,(U(-.34,.42),U(-.4,.3),U(0,6)),.012)
Vg=[];Fg=[]
for j in range(93):
    x=U(1.47,5.41);y=U(2.67,5.35);sz=U(.09,.42)
    if abs(x-3.6)<.52 or (x<3.3 and y<3.4):continue
    for k in range(70):
        a=U(0,6.28);w=V(-sin(a),cos(a),0)*.007;t=V(cos(a),sin(a),0)
        length=U(.66,1.13)*sz;base=V(x+U(-.05,.05),y+U(-.04,.04),-.037)
        b=base+V(0,0,length*.68)+t*length*.22;top=base+t*length*U(.4,1.2)+V(0,0,length*U(.43,1.16))
        h=len(Vg);Vg.extend([base-w,base+w,b-w,b+w,top]);Fg.extend([(h,h+1,h+3,h+2),(h+2,h+3,h+4)])
mesh('Sedge',Vg,Fg,leaves[0])

section('05b | Blue hour • lake and foothills')
random.seed(728)
# The terrace falls away below the maple. World-space gradients illuminate
# the horizon and its reflection. No courtyard wall behind the tree.
def sky_gradient():
    m=D.materials.new('Apricot afterglow')
    n=m.node_tree.nodes;link=m.node_tree.links.new
    n.remove(n['Principled BSDF'])
    def node(kind,x,y):
        a=n.new('ShaderNode'+kind);a.location=(x,y);return a
    tex=node('TexCoord',-1240,140)
    split=node('SeparateXYZ',-1040,140)
    link(tex.outputs['Object'],split.inputs[0])
    mapping=node('VectorMath',-1020,-100);mapping.operation='MULTIPLY'
    mapping.inputs[1].default_value=(.035,.04,.30)
    link(tex.outputs['Object'],mapping.inputs[0])
    cloud=node('TexNoise',-813,-100)
    cloud.inputs['Scale'].default_value=1
    cloud.inputs['Detail'].default_value=5
    cloud.inputs['Roughness'].default_value=.62
    link(mapping.outputs[0],cloud.inputs[0])
    streak=node('Math',-599,-49);streak.operation='MULTIPLY_ADD'
    link(cloud.outputs[0],streak.inputs[0]);streak.inputs[1].default_value=19
    link(split.outputs['Z'],streak.inputs[2])
    elev=node('MapRange',-378,141)
    elev.inputs['From Min'].default_value=9.5
    elev.inputs['From Max'].default_value=97.5
    link(streak.outputs[0],elev.inputs[0])
    ramp=node('ValToRGB',-150,140)
    cr=ramp.color_ramp;cr.interpolation='EASE'
    cr.elements[0].color=(*rgb('ffc694'),1)
    cr.elements[1].color=(*rgb('375780'),1)
    for h,c in [(.17,'ffbd93'),(.34,'d9a7a1'),(.61,'8292b5')]:
        cr.elements.new(h).color=(*rgb(c),1)
    link(elev.outputs[0],ramp.inputs[0])
    glow=node('Emission',160,100);glow.inputs[1].default_value=1.19/32
    link(ramp.outputs[0],glow.inputs[0])
    link(glow.outputs[0],n['Material Output'].inputs['Surface'])
    return m
# Cylindrical sweep beyond the last mountain range, centred on the viewpoint.
sky_v=[];sky_f=[]
for i in range(121):
    a=-.85+i*2.4/120
    for z in (-64,340):sky_v.append((440*sin(a),440*cos(a),z))
    if i:sky_f.append((i*2-2,i*2,i*2+1,i*2-1))
sky=mesh('Western sky',sky_v,sky_f,sky_gradient(),cam.location)
sky.visible_shadow=False
sky.visible_diffuse=False
water_z=-1.35
water=mat('Lake • wind ripples','284364',.109,.53,emit=.37/32)
n=water.node_tree.nodes;link=water.node_tree.links.new
bs=n['Principled BSDF']
bs.inputs['IOR'].default_value=1.333
coord=n.new('ShaderNodeTexCoord');coord.location=(-941,19)
mp=n.new('ShaderNodeVectorMath');mp.operation='MULTIPLY';mp.location=(-725,32)
mp.inputs[1].default_value=(.72,2.18,.48)
link(coord.outputs['Object'],mp.inputs[0])
wave=n.new('ShaderNodeTexNoise');wave.location=(-501,19)
wave.inputs['Scale'].default_value=1;wave.inputs['Detail'].default_value=3.5
wave.inputs['Distortion'].default_value=.125
link(mp.outputs[0],wave.inputs[0])
nm=n.new('ShaderNodeBump');nm.location=(-251,49)
nm.inputs['Distance'].default_value=.052;nm.inputs['Strength'].default_value=.67
link(wave.outputs[0],nm.inputs['Height']);link(nm.outputs[0],bs.inputs['Normal'])
mesh('Still water', [(-40,5,water_z),(138,5,water_z),(138,260,water_z),(-40,260,water_z)],
     [(0,1,2,3)],water)
def terrain(name,cols,rows,surface,material):
    verts=[];faces=[]
    for j in range(rows+1):
        for i in range(cols+1):
            verts.append(surface(i/cols,j/rows))
            if i*j:
                k=len(verts)-1;faces.append((k-cols-2,k-cols-1,k,k-1))
    return mesh(name,verts,faces,material,smooth=True)
ground=mat('Moss and lichen','303921',.81,noise=('6f773b',(6,5,3),.37),bump=(28,.056,.8))
def shore(u,v):
    x=-1+10*u
    return x,4.25+v*6,-.103-2.37*v**1.9+.1*sin(5*x+v*7)+U(-.065,.065)
terrain('Rocky bank',76,32,shore,ground)
# Successive ridges are folded meshes. The distance tint represents haze
# between the terrace and each hillside.
from mathutils.noise import fractal
for tier,(depth,height,tint) in enumerate([(318,23,'957f93'),(218,15,'626786'),(148,6.4,'354861')]):
    haze=mat('Aerial perspective %d'%tier,tint,.96,emit=.99/32)
    def ridge(u,v):
        x=(u-.21)*depth*.91
        y=depth*(.74+v*.46)
        w=x/(depth+7.6)
        contour=height*(.84+.23*sin(34*w+tier*2.13)+.13*cos(71*w+tier)+.13*sin(11*w+1.3*tier))
        noise=fractal(Vector((w*11,v*2.6,tier*5.81)),.9,2.13,6)
        z=water_z-2.8+sin(v*pi)**1.3*(contour+height*.35*noise)
        return x,y,z
    terrain('Foothills %d'%tier,331,47,ridge,haze)

# Near shore, evergreen headlands of varying depths and small houses between them.
pine_mats=[mat('Pines • '+c,c,.88,emit=.41/32) for c in ['1c2c39','203540','223a41','2d444a']]
banks=mat('Granite shore','203445',.83,emit=.31/32)
pine_v=[];pine_f=[];pine_i=[]
def fir(x,y,z,h):
    # Ragged whorls, narrow at the crown, with alternating branch lengths.
    radius=h*U(.14,.28);idx=random.randrange(4)
    lean=U(-.14,.12)
    for stage in range(8):
        dz=h*(.11+.108*stage)
        width=radius*(1-.115*stage)
        base=len(pine_v)
        pine_v.append((x+(dz+.12*h)*lean,y,z+min(h,dz+h*(.215-stage*.012))))
        for j in range(11):
            ang=2*pi*j/11+stage*1.565;r=U(.26,1.39)*width
            pine_v.append((x+dz*lean+cos(ang)*r,y+sin(ang)*r,z+dz+U(-.066,.091)*h))
            pine_f.append((base,base+j+1,base+(j+1)%11+1));pine_i.append(idx)
for cx,cy,dx,dy,lift,num in [(42,124,62,17,2.8,560),(-1,85,23,14,1.62,215),(42,65,19,12,1.26,154)]:
    def bank(u,v):
        x=2*u-1;y=2*v-1
        return (cx+x*dx,cy+dy*y,water_z+lift*(1-x*x-y*y)*1.1+U(-.23,.23))
    terrain('Pine headland',96,29,bank,banks)
    for _ in range(num):
        a=U(-pi,pi);r=U(.23,.981)
        x=cx+dx*cos(a)*r;y=cy+dy*sin(a)*r
        z=water_z+lift*(1-r*r)-.24
        if cy==85 and x>13 and y<81:continue
        fir(x,y,z,U(1.22,3.81)*(.52+.75*(1-r))*(1.1 if cy>100 else .84))
pines=mesh('Shoreline • spruce forest',pine_v,pine_f,None)
for m in pine_mats:pines.data.materials.append(m)
pines.data.polygons.foreach_set('material_index',pine_i)
cabin=mat('Timber on the far bank','2d3541',emit=.49/32)
lights_far=[mat('Distant window '+str(i),c,emit=e) for i,(c,e) in enumerate(
    [('ffbf80',.064),('ffb668',.102),('ffc990',.035)])]
for x,y,z,w in [(12.5,75.9,-.57,1.97),(16.91,78.7,-.38,2.37),(39.6,108.98,-.68,3.4)]:
    box('Lakeside villa',(x,y,z+.59),(w,1.59,1.26),cabin)
    box('Overhang',(x,y,z+1.26),(w+.39,1.95,.14),pine_mats[0])
    for i in range(6):
        if i in (2,3,4) or (i==1 and x>16):continue
        box('Lantern window',(x+w*(i-2.5)*.15,y-.803,z+.62),(.16,.025,U(.14,.24)),random.choice(lights_far))

section('06 | Ambient light')
area('Indirect daylight',(-1.43,-3.88,2.81),(-.2,.588,1.06),(4.6,2.75),102,'fff3e5')
area('Reflected glow',(-4.31,-.59,2.2),(-.87,.147,.31),(1.7,1.8),43,'ffcb9b')
area('Cove • ceiling',(-1.65,1.763,3.172),(-1.65,1.966,2.916),(5.57,.029),22,'ffbe85')
area('Cove • side',(-1.217,1.88,1.619),(-1.67,1.968,1.619),(.02,3.19),6,'ffc784')
area('Floating light',(-2.66,1.62,.232),(-2.66,1.49,0),(2.74,.099),13,'ffc88a')
area('Pool of light',(.336,1.27,3.169),(.23,1.931,1.92),(1.86,.072),19,'ffcf9e')
area('Sky • courtyard',(3.41,3.43,5.26),(3.41,3,0),(5.4,4.4),225,'a9caff')
area('Garden ambient',(3.53,2.312,1.79),(.82,-.53,.3),(2.92,2.71),87,'b2d4ff')
area('Curtain graze',(4.35,1.136,3.179),(4.16,1.57,.72),(.39,.23),5,'ffd6a0')
area('Bounce • cotton',(-1.057,.179,3.12),(-.434,.594,.42),(2.2,.68),26,'ffe0bc')
# Geometry and the Cycles light share a local -Z axis and a common pivot.
# Moving an aim target in the .blend also moves the head, reflector and lens.
# No measured photometry: these are illustrative cones, not illuminance predictions.
lights=[]
def air_at_aperture(name,head,reach,extent,density):
    # Fine dust in the light field. Cycles integrates the actual spot through
    # the volume, so the direction and occlusion follow the rotating optic.
    m=D.materials.new(name+' | air')
    n=m.node_tree.nodes;link=m.node_tree.links.new
    n.remove(n['Principled BSDF'])
    scatter=n.new('ShaderNodeVolumeScatter')
    scatter.inputs['Color'].default_value=(.92,.93,.94,1)
    scatter.inputs['Anisotropy'].default_value=.07
    coord=n.new('ShaderNodeTexCoord');coord.location=(-790,0)
    distance=n.new('ShaderNodeVectorMath');distance.location=(-580,0)
    distance.operation='DISTANCE'
    distance.inputs[1].default_value=(0,0,extent*.5)
    fade=n.new('ShaderNodeMapRange');fade.location=(-340,0)
    fade.interpolation_type='SMOOTHERSTEP'
    fade.inputs['From Max'].default_value=extent*.54
    fade.inputs['To Min'].default_value=density
    fade.inputs['To Max'].default_value=0
    link(coord.outputs['Object'],distance.inputs[0])
    link(distance.outputs['Value'],fade.inputs[0])
    # Limit this single-scattering approximation to the path into the camera.
    rays=n.new('ShaderNodeLightPath');rays.location=(-350,-420)
    direct=n.new('ShaderNodeMath');direct.operation='MULTIPLY'
    link(fade.outputs[0],direct.inputs[0]);link(rays.outputs['Is Camera Ray'],direct.inputs[1])
    link(direct.outputs[0],scatter.inputs['Density'])
    link(scatter.outputs[0],n['Material Output'].inputs['Volume'])
    vol=box(name+' | air',(0,0,-reach-.001-extent*.5),
            (extent*1.08,extent*1.08,extent),m)
    vol.parent=head
    vol.display_type='WIRE'

def rig(name,pivot,target,reach,rad,beam,flux,feather):
    pivot=Vector(pivot)
    target=Vector(target)
    mark=put(name+' | aim',None,target)
    mark.empty_display_type='SPHERE'
    mark.empty_display_size=.035
    head=put(name+' | pivot',None,pivot)
    head.empty_display_size=.04
    track=head.constraints.new('DAMPED_TRACK')
    track.track_axis='TRACK_NEGATIVE_Z'
    track.target=mark
    def part(obj):
        obj.parent=head
        return obj
    # Model the recessed optic and shield. Direct light starts inside the
    # housing with a finite emitting radius and clears the aperture.
    setback=rad*.42
    emitter=reach-setback
    source_radius=rad*.22
    lens_depth=emitter-source_radius-.001
    lens=mat(name+' | optics','27231e',.24,.08)
    bs=lens.node_tree.nodes['Principled BSDF']
    bs.inputs['Emission Color'].default_value=(*rgb('ffd1a0'),1)
    part(cyl(name+' | lens',(0,0,-lens_depth),rad*.93,.001,lens,.0002))
    # Light caught by the chamfer of the frosted cover, seen at grazing angles.
    edge=rad*1.30
    part(lathe(name+' | diffusion bevel',(0,0,0),[
        (rad,-reach),(rad*1.08,-reach-.0016),(edge-.0007,-reach-.0016),
        (edge,-reach-.001),(edge,-reach+.0011),(rad,-reach)],lens))
    part(lathe(name+' | reflector',(0,0,0),
        [(rad,-reach),(rad*1.02,-reach+.001),(rad*.91,-lens_depth+.001),
         (rad*1.06,-lens_depth+.001),(rad*1.06,-reach),(rad,-reach)],black))
    # Beam width is measured at 50% of peak intensity. Cycles' spot_size
    # defines the outer cutoff instead. Its feather is smoothstep in cos(theta).
    # Normalize the integral of this profile over solid angle, not by cone diameter.
    half_width=1-cos(radians(beam*.5))
    light=D.lights.new(name,'SPOT')
    light.spot_size=2*math.acos(1-half_width/(1-feather*.5))
    light.spot_blend=feather
    light.color=rgb('ffd1a0')
    light.shadow_soft_size=source_radius
    level=2*flux/half_width
    lamp=part(put(name,light,(0,0,-emitter)))
    lamp['Optical axis']='Local -Z. Move the aim empty to redirect the entire head.'
    lamp['Nominal beam (degrees)']=beam
    lamp['Illustrative cone flux (render units)']=flux
    head['Aperture depth']=reach
    lights.append((lamp,level,bs.inputs['Emission Strength'],head,mark))
    return part

def ceiling_trim(name,center,diam,cutout):
    a=diam/2;b=cutout/2
    lathe(name+' | trim',center,[(b,0),(b,-.005),(a-.001,-.005),(a,-.004),(a,0),(b,0)],cream)
    cyl(name+' | dark recess',Vector(center)-Vector((0,0,.001)),b,.0018,shadow,.0001)

section('07 | BD2003-35  ·  Artwork')
# 0.70 m forward of the relief. Fixed trim, adjustable inner head.
art_mount=Vector((ax,1.09,3.25))
ceiling_trim('BD2003-35',art_mount,.050,.045)
art_head=rig('BD2003-35',art_mount-Vector((0,0,.004)),
             (ax,1.79,1.665),.0155,.0116,36,.75,1)
art_head(lathe('BD2003-35 | swivel',(0,0,0),[
    (.0122,-.0155),(.015,-.0154),(.017,-.0139),(.0197,-.009),
    (.0205,-.004),(.020,.002),(.018,.006),(.012,.012),(0,.014)],cream))

section('08 | BD1007-65  ·  Table')
# The projected axis goes through the middle of the stone top.
table_mount=Vector((tx,ty,3.25))
ceiling_trim('BD1007-65',table_mount,.074,.065)
table_head=rig('BD1007-65',table_mount-Vector((0,0,.003)),
               (tx,ty,.3595),.062,.0184,24,.61,.68)
table_head(lathe('BD1007-65 | snoot',(0,0,0),[
    (.0195,-.0619),(.024,-.062),(.0255,-.0616),(.026,-.0605),
    (.026,-.024),(.025,-.023),(.022,-.022),(.022,0),(0,0)],cream))
for i in range(24):
    a=2*pi*i/24
    table_head(box('Heat sink fin',(.023*cos(a),.023*sin(a),-.012),
                   (.005,.0016,.020),cream,.0003,(0,0,a)))
section('09 | OD5001-54  ·  Garden')
# Tilt about the horizontal yoke above the front row of pavers.
g=Vector((2.515,2.12,.062))
tree_aim=Vector((3.49,3.84,1.43))
yaw=math.atan2(-(tree_aim.x-g.x),tree_aim.y-g.y)
shoe=Vector((g.x,g.y,.007))
box('OD5001-54 | mounting shoe',shoe+Vector((0,0,.002)),(.069,.047,.004),black,.0006,(0,0,yaw))
for sign in (-1,1):
    side=Vector((cos(yaw),sin(yaw),0))*sign
    box('Yoke arm',shoe+side*.030+Vector((0,0,.031)),(.004,.017,.057),black,.0008,(0,0,yaw))
    cyl('Pivot pin',g+side*.030,.005,.009,black,.0006,(0,pi/2,yaw))
garden_head=rig('OD5001-54',g,tree_aim,.043,.020,36,1.20,1)
garden_head(lathe('OD5001-54 | housing',(0,0,0),[
    (.021,-.043),(.026,-.043),(.027,-.042),(.027,.025),(.026,.027),(0,.027)],black))
garden_head(cyl('OD5001-54 | rear cap',(0,0,.027),.022,.0018,shadow,.0004))

def set_scene(levels):
    for val,(lamp,level,optics,_,_) in zip(levels,lights):
        lamp.data.energy=val*level
        optics.default_value=val*(7.4 if lamp.name=='BD2003-35' else 3.9)

# Fixed exposure and surroundings. Only the selected circuit changes.
views={'dusk':(0,0,0),'art':(1,0,0),'table':(0,1,0),'garden':(0,0,1)}

def project(point):
    uv=world_to_camera_view(scene,scene.camera,point)
    return [round(uv.x,7),round(1-uv.y,7)]

def check_rig():
    C.view_layer.update()
    graph=C.evaluated_depsgraph_get()
    down=Vector((0,0,-1))
    geometry={}
    receivers={'art':'Embossed arch','table':'Bullnose travertine top','garden':'Summer canopy'}
    for key,(lamp,level,optics,head,mark) in zip(receivers,lights):
        name=lamp.name
        lens=scene.objects[name+' | lens']
        source=lamp.matrix_world.translation
        front=lens.matrix_world.translation
        axis=(lamp.matrix_world.to_quaternion()@down).normalized()
        normal=(lens.matrix_world.to_quaternion()@down).normalized()
        error=axis.cross(normal).length
        miss=(mark.location-source).cross(axis).length
        coax=(front-source).cross(axis).length
        assert normal.dot(axis)>.999999 and error<.00001 and miss<.00001 and coax<.00001, name
        hit,p,_,_,surface,_=scene.ray_cast(graph,source,axis,distance=8)
        print('CHECK',name,'axis',axis,'tilt from down',round(math.degrees(axis.angle(down)),2),
              'lateral error (mm)',round(coax*1000,5),'hit',surface.name if hit else 'none',p,flush=True)
        assert hit and surface.name.startswith(receivers[key]),name
        # Test the outside of the cone against the housing in every quadrant.
        theta=lamp.data.spot_size*.499
        orientation=lamp.matrix_world.to_quaternion()
        for step in range(24):
            psi=step*pi/12
            edge=orientation@Vector((sin(theta)*cos(psi),sin(theta)*sin(psi),-cos(theta)))
            blocked,*_=scene.ray_cast(graph,source,edge,distance=.1)
            assert not blocked, name+' rim obstructs beam'
        angle=math.degrees(axis.angle(down))
        geometry[key]=dict(model=name,source=project(front),hit=project(p),
                           angle=round(angle-90 if key=='garden' else angle,1),
                           beam=lamp['Nominal beam (degrees)'])
    return geometry

geometry=check_rig()
section('10 | Scattering')
for lamp,_,_,head,mark in lights:
    outdoor=mark.location.z>head.location.z
    air_at_aperture(lamp.name,head,head['Aperture depth'],1.92 if outdoor else 1.65,
                    .017 if outdoor else (.021 if lamp.name=='BD2003-35' else .011))
# Very bright parts of a lens diffuse a little through the camera optics.
compositor=D.node_groups.new('Camera • highlight diffusion','CompositorNodeTree')
scene.compositing_node_group=compositor
compositor.interface.new_socket(name='Image',in_out='OUTPUT',socket_type='NodeSocketColor')
raw=compositor.nodes.new('CompositorNodeRLayers');raw.location=(-400,0)
glare=compositor.nodes.new('CompositorNodeGlare')
glare.inputs['Type'].default_value='Fog Glow'
glare.inputs['Quality'].default_value='High'
glare.inputs['Threshold'].default_value=.39
glare.inputs['Smoothness'].default_value=.09
glare.inputs['Strength'].default_value=.52
glare.inputs['Size'].default_value=.20
output=compositor.nodes.new('NodeGroupOutput');output.location=(260,0)
compositor.links.new(raw.outputs['Image'],glare.inputs['Image'])
compositor.links.new(glare.outputs['Image'],output.inputs['Image'])
frames={name:i for i,name in enumerate(views,1)}
def render(name):
    print("RENDER",name,views[name],flush=True)
    if final: scene.frame_set(frames[name])
    else: set_scene(views[name])
    scene.render.filepath=str(out/(name+('.webp' if final else '.png')))
    bpy.ops.render.render(write_still=True)
if final:
    # The source .blend contains all four lighting states on the timeline.
    scene.frame_start=1
    scene.frame_end=len(frames)
    for name,frame in frames.items():
        scene.timeline_markers.new(name.title(),frame=frame)
        set_scene(views[name])
        for lamp,level,optics,head,mark in lights:
            lamp.data.keyframe_insert(data_path='energy',frame=frame)
            optics.keyframe_insert(data_path='default_value',frame=frame)
    scene.frame_set(frames['art'])
    (root/'light-geometry.js').write_text(
        '// Projected by build_scene.py from the camera and the first ray hits.\n'
        'window.LIGHT_GEOMETRY = '+json.dumps(geometry,indent=2)+';\n')
    for screen in D.screens:
        for a in screen.areas:
            if a.type=='VIEW_3D':
                a.spaces.active.region_3d.view_perspective='CAMERA'
                a.spaces.active.overlay.show_overlays=False
                a.spaces.active.clip_start=.01
    C.preferences.filepaths.save_version=0
    scene.render.filepath='//renders/preview.webp'
    bpy.ops.wm.save_as_mainfile(filepath=str(root/'Dusk-House.blend'),compress=True)
print('OUTPUT',out,flush=True)
for name in argv[4:] or (list(views) if final else ['art']):
    render(name)

