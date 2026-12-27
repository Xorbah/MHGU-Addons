"""Carved components for monster Greatbows, in the folding rig's bind space."""
import math
import numpy as np

PARTS = {
    167: '24162d f9de88 e6b842 713f21 fff1ae c7802d 541f5e a463ad',
    168: '21282b e4d59e 597458 263d36 eda645 907452 432c27 d96f39',
    166: '142733 f4dfac 3c9580 174a48 f5b949 986736 532331 9edee4',
    100: '242b24 e3d3a1 65753e 36462a faf2c6 9e7f46 673424 a580bf',
    101: '141a30 eae4c0 293563 152039 ffcc42 48536a 37202b a2dc3e',
    102: '171f35 cfeced 32578d 212e55 f6f9f9 657187 642b35 84c8ec',
    103: '35232b f4d4b5 c64438 7f2630 fff5db 846045 382732 7fcddd',
    164: '50301c f5e6bb d58c39 85432a ffde77 b57d3d 217c79 84c45d',
    165: '16172a ccb798 39334b 272133 f5c563 b38446 96384a 5bc0ad',
    56: '2c1922 c5dba5 a56432 462138 eed589 977147 874128 f6b131',
    57: '1c142e 89d0be 9e5936 342040 fff0b7 b79253 713a2f f1b02e',
    58: '211826 a6be94 b85e2e 45263a ffd792 d39b58 763224 dca44f',
    59: '1c1938 9fddff 40636e 283454 fff7b1 b79450 423266 ffc324',
    47: '301c20 e5c89a b73727 631d21 f7b35d 483941 763426 ed7c39',
    48: '39282c e6c998 c08a35 805022 fff0a7 554543 603325 ffcc4e',
    49: '281f22 d5b891 894533 533031 f0bb75 494547 854938 bf6d4b',
    50: '572933 f7ce83 d76b5b 933a4c ffe19a 694344 975035 ffaa73',
    51: '21182d f0d6af 634380 392349 f4d784 474356 692f4e cf52ad',
    52: '151e34 e8d9aa 2858a1 142947 8de3f3 434952 71302a eb4838',
    53: '292621 f2e4ae b58c31 473625 ffee98 504843 75422e c8e54e',
    54: '28355a e4ecff 85aecb 485281 fffff1 6b769a 47678b 62faff',
    55: '122734 f0d19b 236680 243d58 ffe495 465562 66382f ff8e36',
    11: '38271e e2c18a 9e6940 593925 ffe6b3 64594a 8a4423 c18c50',
    24: '121933 fce8b2 254889 238eac ffc854 493b58 996239 82e6e2',
    25: '191928 aeb5c4 35374e 515a78 e1e6e8 4d4554 792737 ed3844',
    33: '291921 edc895 264568 78252f ffd46b 48445a 803828 ff5424',
    36: '143443 f9eac8 176570 bb732d ffdd75 364a56 835032 66fff3',
    43: '502949 fff0cb f3c1c0 803056 ffe8a0 b88b55 78274c e75988',
    44: '151323 9688ae 332c4a 542872 d492ff 564664 602154 9f3bde',
    45: '272637 f7f3e9 91a5be 791f32 ff4234 414957 94333e cadbea',
    46: '1c1720 e7ce9d 413943 71292b ffbc43 5b5154 803b28 e15422',
}


def surface(family,tile,u,v,light,rgb):
    """Broken scale margins, horn striae, silk veins and heat-tempered edges."""
    if tile in (0,2,3):
        row=v*8
        x=((u*12+.5*np.floor(row))%1)-.5
        lip=(row%1)+1.55*x*x
        light=light*(.68+.37*(row%1))+.19*np.exp(-((lip-.88)/.08)**2)
        light-=.28*(lip>1)
    if tile==1:
        light*=.63+.47*v+.11*np.sin(49*v+2*np.cos(13*u))
    if tile==5:
        light*=.68+.44*np.abs(np.cos(8*np.pi*u))**5
    color=light[:,:,None]*rgb
    if family in (100,101,102,103) and tile in (2,3):
        rim=(v*7+.38*np.sin(5*u+1.8*np.sin(13*v)))%1
        color*= (.76+.28*rim+.16*np.exp(-((rim-.87)/.045)**2))[:,:,None]
    if family in (166,167) and tile==7:
        # Thin longitudinal veins and oblique cells in the wing membranes.
        cell=(v*6+.3*np.cos(8*u)+2*u)%1
        rib=(u*5+.4*np.sin(4*v))%1
        color*= (.80+.21*v+.15*np.cos(12*v)-.40*(cell<.055)-.22*(rib<.07))[:,:,None]
    if family in (166,167) and tile in (2,3):
        ridge=(6*v+.34*np.cos(6*u))%1
        color*= (.76+.34*ridge+.24*np.exp(-((ridge-.91)/.05)**2))[:,:,None]
    if family==100 and tile==1:
        color*=(.88+.12*np.cos(45*u+4*np.cos(v*9))+.14*v)[:,:,None]
    if family==101 and tile==7:
        bubbles=np.sin(21*u+7*v)*np.sin(26*v-6*u)+.4*np.cos(43*u+15*v)
        color*= (.89+.14*bubbles)[:,:,None]
        color[bubbles>.77]=[255,205,59]
    if family in (102,103) and tile==1:
        band=(16*v+.4*np.sin(u*9))%1
        color*= (.82+.23*band+.13*np.cos(u*27))[:,:,None]
    if family in (164,165) and tile in (0,1,2,3):
        grain=np.sin(55*u+3*np.cos(7*v)+2*np.cos(11*u+8*v))
        color=rgb*(.95+.1*grain+.07*np.cos(133*u+3*v))[:,:,None]
        if tile==3:
            color*=np.where((16*u+10*v)%1<.13,.47,1.)[:,:,None]
    if family in (164,165) and tile==6:
        color*=np.where(((10*v+u)%1<.15)&((u*10)%1<.55),1.65,.88)[:,:,None]
    if family==43 and tile==2:
        veins=np.cos(94*u+5*np.sin(v*4+u*5))
        color=(.86+.12*veins[:,:,None])*((1-v[:,:,None])*[255,230,178]+v[:,:,None]*[245,85,144])
        color+=np.exp(-((v-.78-.06*np.cos(20*u))/.04)**2)[:,:,None]*42
    if family in (33,44,46) and tile==7:
        hot=np.array([255,206,72] if family!=44 else [238,156,255])
        color+=(hot-rgb)*(.5+.5*np.sin(32*u+6*np.cos(5*v)))[:,:,None]**3
    if family==11 and tile in (1,7):
        # Dark mineral seams and pale growth rings follow each horn.
        f=(v*11+.12*np.cos(u*19)+.05*np.cos(u*47))%1
        color*=np.where(f<.13,.53,np.where(f<.21,1.17,.97))[:,:,None]
    if family==24 and tile in (2,3,7):
        shaft=np.abs((u*2)%1-.5)
        barbs=.87+.12*np.cos(150*v-20*shaft)
        bars=.67+.33*np.cos(18*v-3*shaft)**2
        color*=((barbs*bars)+.38*(shaft<.025))[:,:,None]
    if family==25 and tile in (0,2,3):
        color*=(.85+.16*np.cos(137*u+4*np.sin(8*v+25*u))+.11*v)[:,:,None]
    if family in (47,50) and tile==7:
        # Veins in the thin wing and ear webs.
        vein=np.cos(20*math.pi*u+1.4*np.sin(v*6))
        color*=((.72+.24*v)+.2*vein**7)[:,:,None]
    if family in (52,53) and tile==2:
        markings=np.sin(29*v+4*np.sin(13*u))>.42
        color[markings]*=.42
    if family in (51,54) and tile==1:
        color*=(.88+.16*np.cos(87*u+6*np.cos(5*v+10*u)))[:,:,None]
    if family==55 and tile==7:
        color+=np.maximum(0,np.sin(45*v+2*np.sin(26*u)))[:,:,None]**6*[0,75,91]
    if 47<=family<=55:
        # Weather the overlapped scale roots, leave a pale narrow cutting
        # margin on horn and enamel, and pick out the hide stitching.
        if tile in (2,3):
            color*=(.77+.28*v+.1*np.cos(24*u+3*np.sin(11*v)))[:,:,None]
        if tile==1:
            ridges=15*v+.25*np.sin(17*u+v*3)
            color*=(.92+.09*np.cos(2*np.pi*ridges)+.08*v)[:,:,None]
        if tile==6:
            stitch=(np.abs((v*8+2*u)%1-.5)<.073)&((u*14)%1<.58)
            color[stitch]=.52*color[stitch]+[87,71,49]
        if family==48 and tile==4:
            color*=(.71+.28*v+.09*np.sin(38*u+v*5))[:,:,None]
        if family==49 and tile==2:
            crack=np.abs(np.sin(14*v+1.4*np.sin(12*u)+.17*np.sin(59*u)))
            color[crack<.13]*=.47
        if family==54 and tile==1:
            color*=(.74+.23*v+.06*np.cos(83*u+3*np.sin(6*v)))[:,:,None]
    if 56<=family<=59:
        if tile==1:
            # Thin wing cells pick up cool highlights between the raised veins.
            cell=np.abs(np.sin(18*u+2*np.sin(15*v))*np.sin(22*v+3*np.sin(18*u)))
            color=rgb*(.78+.21*v+.13*np.cos(28*u+3*v))[:,:,None]
            color+=np.sin(13*u+6*v)[:,:,None]*[32,8,-21]
            color[cell<.045]*=.67
        if tile in (2,3):
            color=rgb*(.68+.38*v+.14*np.cos(24*u+1.4*np.sin(6*v)))[:,:,None]
            color+=np.exp(-((v-.81-.03*np.sin(19*u))/.032)**2)[:,:,None]*[67,55,28]
        if family==59 and tile==7:
            color+=(.5+.5*np.sin(15*v+4*np.cos(9*u)))[:,:,None]*[26,74,81]
    return color


def forged_upper(family, station, loft):
    """Shape the open upper limb in forward / height coordinates.
    The hinge, continuous core and string seat belong to the shared rig.
    """
    def form(rows, mat, edge=None, x=0, sides=9):
        # Section: forward, height above hinge, profile radius, half-width.
        for offset in ((-x,x) if x else (0,)):
            loft([(offset,14.8-y,13-z,w,h) for z,y,h,w in rows],
                 mat,1,sides,edge)

    def horn(points, mat=1, tip=0, x=0):
        (z,y,r),(mz,my),(ez,ey)=points
        sections=[]
        for u in np.linspace(0,1,9):
            a,b,c=(1-u)**2,2*u*(1-u),u*u
            h=.14+r*(1-u)**.76
            sections.append((a*z+b*mz+c*ez,a*y+b*my+c*ey,h,h*.82))
        form(sections,lambda j,k:tip if j>=6 else mat,x=x,sides=8)

    def stud(z,y,r,x,mat):
        for s in (-1,1):
            loft([(s*(x+d),14.8-y,13-z,w*r,h*r)
                  for d,w,h in ((-1,.86,.81),(0,1,1),(.65,.87,.91))],mat,1,10)

    def band(t,w,h):
        rings=[]
        for a,r in ((-.024,.93),(-.014,1),(.014,1),(.024,.93)):
            x,y,z=station(t+a)
            rings.append((x,y,z,w*r,h*r))
        loft(rings,lambda j,k: 6 if j==1 else 5,1,12)

    def wrap(z,y,depth,width,tilt):
        # Opposing rawhide turns over the ends of the laminations.
        for i in (-1,1):
            form([(z-depth,y+i*tilt,1.15,.8),(z,y,1.25,1.1),
                  (z+depth,y-i*tilt,1.15,.8)],6,0,width,6)

    def sail(root, rim, scallop, mat, rib):
        # Each bay is drawn between the actual ends of two adjacent ribs.
        # The web narrows at its root and sags inwards between the fingers.
        hub=np.array(root,float)
        for left,right in zip(rim,rim[1:]):
            a,b=np.array(left),np.array(right)
            rows=[]
            spans=[]
            for u in np.linspace(0,1,9):
                mid=a+(b-a)*u
                inner=hub+(mid-hub)*.065
                outer=mid+(hub-mid)*scallop*math.sin(math.pi*u)
                z,y=(inner+outer)/2
                dz,dy=outer-inner
                spans.append((0,dy,dz))
                rows.append((0,14.8-y,13-z,1.1+.75*math.sin(math.pi*u),
                             np.linalg.norm(outer-inner)*.5))
            loft(rows,mat,1,8,spans=spans)
        for z,y in rim:
            mid=(hub+(z,y))*.5
            form([(*root,2,2),(*mid,1.3,1.4),(z,y,.7,.8)],rib,1,1.9,7)

    if family==47:
        # Rathalos wing. The radius and ulna carry the string load, with
        # a folded flight membrane laced behind the carapace knuckle.
        form([(7,0,6,6),(15,12,7,8),(23,26,6,7),(23,38,4,5),
              (18,52,3,4),(10,66,2,2)],3,2)
        sail((17,13),[(39,16),(51,33),(41,48),(23,61)],.18,7,3)
        form([(8,1,4,5),(18,13,5,6),(32,20,4,4),
              (43,29,3,3),(51,33,.6,1)],2,0,4)
        for i in range(5):
            z,y=11+2.7*i,5+7.5*i
            form([(z,y,3,3),(z+4,y+4,6,3),(z+5,y+9,4,2),
                  (z+1,y+15,.18,.3)],2,3,7,7)
        horn(((18,13,4.2),(4,25),(10,40)),1,0,7)
        horn(((23,24,3.1),(12,35),(14,46)),0,1,6)
        wrap(15,9,6,9,3)
        band(.72,5,5.7)
    elif family==48:
        # Seregios. Long, independently pinned bladescales overlap like
        # shingles. Their dark roots sit in a channel cut in the wing bone.
        form([(7,0,5,6),(17,12,8,8),(22,24,9,8),(21,39,7,6),
              (15,56,5,5),(10,68,2,3)],1,3)
        form([(10,4,3,2),(18,21,5,2),(18,37,4,2),(14,52,1,1)],3,0,7)
        for i in range(6):
            y=5+7*i
            z=12+7*math.sin(i*.52)
            span=(15,24,30,26,16,8)[i]
            lift=(17,23,29,30,26,24)[i]
            form([(z,y,3,4),(z+span*.28,y+5,6,4),
                  (z+span*.65,y+lift*.58,5,2.4),
                  (z+span*.79,y+lift*.74,2,2),(z+span,y+lift,.14,.12)],2,4,5,6)
            form([(z,y+1,2,2),(z+span*.32,y+6,3.1,2.1),
                  (z+span*.77,y+lift*.77,.17,.14)],3,7,8,6)
            stud(z+1,y+2,1.8,9,0)
            stud(z+1,y+2,1,9.8,4)
        horn(((16,13,5),(0,28),(11,46)),3,1,6)
        horn(((17,28,3.4),(6,44),(14,56)),2,4,6)
        band(.76,4.5,4.8)
    elif family==49:
        # Lao-Shan Lung. A single growth-ringed hardhorn inside three
        # massive, separately bolted cortex plates. Megaclaws brace the back.
        form([(7,0,7,8),(19,12,12,11),(26,27,13,12),
              (25,39,11,10),(16,59,6,6),(7,72,.6,1)],1,3,0,12)
        for i,(z,y,h) in enumerate(((12,3,21),(20,14,23),(21,26,18))):
            form([(z,y,6,10),(z+5,y+4,10,13),(z+h*.8,y+9,10,10),
                  (z+h,y+16,6,8),(z+h-3,y+20,3,5)],2,3,0,10)
            form([(z-2,y,3,3),(z+5,y+5,6,3),
                  (z+h*.7,y+9,4,2),(z+h,y+15,1,1)],3,7,11)
            horn(((z+9,y+10,4),(z+h-1,y+16),(z+h-6,y+25)),3,1)
            for k in (0,7):
                stud(z+4+k,y+4+k*.6,2.2,13,5)
                stud(z+4+k,y+4+k*.6,1.1,13.8,1)
            horn(((15,9+i*11,5),(2,14+i*11),(6,24+i*11)),1,3,8)
        for t in (.65,.71):band(t,6.5-(t-.65)*22,7-(t-.65)*24)
    elif family==50:
        # Kut-Ku. A pleated ear stretched between two cut strips of beak
        # keratin. A leather cradle protects the flame sac at the hinge.
        form([(7,1,5,6),(13,11,7,7),(18,25,6,6),
              (20,37,6,6),(15,54,4,4),(10,64,1,1)],1,3)
        sail((17,14),[(40,21),(48,30),(49,41),(44,50),(36,56),
                      (27,57),(18,54)],.064,7,2)
        form([(17,12,2,4),(30,15,3,4),(42,22,2.5,3),
              (48,31,1.6,2),(49,41,.7,1)],1,3,3)
        form([(11,5,4,4),(15,11,7,6),(18,19,6,5),
              (19,24,2,2)],7,3,6)
        for y in (7,13,19):
            form([(9,y-1,2,2),(14,y+2,2,1.8),
                  (21,y+3,1,1)],3,2,10)
        form([(12,18,3,3),(12,30,4,3),(15,42,3,2),
              (17,53,.1,.2)],2,3,5)
        wrap(13,10,5,11,3)
        band(.74,4.7,5)
    elif family==51:
        # Garuga. A wing spar and a split strip of sharpened keratin sit
        # inside a long row of swept, venom-tipped tail quills.
        form([(7,1,5,7),(16,12,8,8),(22,29,7,8),(21,43,5,6),
              (13,61,2,3)],2,3)
        for i in range(6):
            z=10+11*math.sin(.51*i)
            y=4+6.5*i
            reach=(24,32,33,26,17,9)[i]
            lift=(13,23,32,37,35,31)[i]
            form([(z,y,3,4),(z+6,y+7,5,4),(z+reach*.64,y+lift*.52,4,3),
                  (z+reach*.87,y+lift*.78,2,2),(z+reach,y+lift,.1,.2)],
                 lambda j,k:7 if j==3 else 3,2,4,7)
            form([(z,y,2,2),(z+5,y+6,3.3,2),
                  (z+reach*.75,y+lift*.69,.12,.1)],2,0,8,6)
        form([(10,4,3,2),(17,16,5,3),(24,29,4,2),(23,44,2,1.4),
              (16,57,.14,.2)],1,0,9)
        for i in range(4):
            horn(((15+i,9+i*6,2.8),(9,17+i*6),(6+i,27+i*6)),3,1,6)
        wrap(14,12,6,11,3)
        band(.69,5,5.5)
    elif family==52:
        # Velocidrome. A lean, striped shin with three talons hooked over
        # a hide-wrapped tendon. Leave daylight between the long sickles.
        form([(7,1,6,5),(16,11,7,7),(20,26,6,7),(20,38,5,5),
              (16,51,4,4),(10,65,1,2)],2,0)
        for i in range(6):
            z=11+8*math.sin(i*.55)
            y=6+i*8
            form([(z-4,y,1.8,2),(z,y+3,2.8,2.2),
                  (z+6,y+6,.2,.2)],0,2,6,6)
        for i,(z,y,h,lift) in enumerate(((12,6,24,26),(18,18,25,31),(20,31,17,28))):
            form([(z,y,3,4),(z+6,y+3,5,4),(z+12,y+6,4,4)],
                 2,0,5)
            form([(z+8,y+4,4,3),(z+h*.76,y+8,4.1,3),
                  (z+h,y+lift*.6,3,2),(z+h-1,y+lift*.84,1.7,1.3),
                  (z+h-6,y+lift,.12,.12)],1,0,5)
            form([(z+3,y+1,1,1),(z+8,y+4,2,1.6),
                  (z+12,y+8,1,1)],7,6,8)
        wrap(14,11,5,8,3)
        for t in (.64,.695):band(t,5.1,5.3)
    elif family==53:
        # Gendrome. Fangs are long curved splints around a suspension
        # cradle. The green sac lies behind diagonal thongs, within the bow.
        form([(7,1,5,6),(15,14,7,7),(18,34,5,5),(16,48,4,4),
              (11,63,1,2)],2,0)
        form([(14,8,3,4),(25,15,6,7),(30,24,7,7),(29,33,6,5),
              (24,41,2,3)],7,3)
        form([(11,5,4,5),(25,9,6,5),(36,18,5,4),(40,29,4,3),
              (37,43,2.5,2),(29,56,.12,.14)],1,3,5)
        form([(19,26,4,4),(26,36,4.3,4),(28,49,3,3),
              (24,58,1.6,1.3),(15,66,.1,.1)],1,3,5)
        for i in range(3):
            y=15+i*6.5
            form([(16,y-4,1.4,1),(26,y+2,1.2,1),
                  (37,y+5,.9,.9)],0,6,8)
            form([(17,y+3,1.1,1),(26,y,1.2,1),
                  (35,y-4,1.1,1)],3,2,8)
        for y in (6,10):wrap(16,y,7,8,2.5)
        band(.70,5,5)
    elif family==54:
        # Kirin. The azure horn is the leading rail. Four swept bundles of
        # mane are trapped between it and the hide-backed spring.
        form([(10+10*math.sin(math.pi*t)+19*t,3+67*t,
               7*(1-t)+.13,6*(1-t)+.12) for t in np.linspace(0,1,31)],
             lambda j,k:(3,2,7,2,1,3,2,7,2,1)[(k+j//2)%10],None,0,10)
        for i in range(4):
            z,y=13+i*3,5+i*5
            h=31+i*4
            form([(z,y,2,3),(z+8,y+7,5.3,3),(z+16,y+15,4.7,2.7),
                  (z+20,y+24,3,2),(z+19,y+h-5,1.5,1.3),
                  (z+23,y+h,.14,.17)],1,2,5,9)
            form([(z+6,y+5,1,1),(z+15,y+15,1.5,1.2),
                  (z+19,y+24,1,1),(z+21,y+h-2,.14,.17)],1,4,7,6)
        form([(8,2,6,6),(14,11,6,6),(21,23,3,3),(24,35,.2,.2)],3,7,5)
        for i in range(3):
            form([(7+i*2,5+i*3,1.4,1.2),(15+i*2,7+i*3,1.7,1.2),
                  (22+i*2,7+i*3,.7,1)],5,4,9)
        band(.68,4.8,5)
    elif family==55:
        # Lagiacrus dorsal ridge. Exposed shockers plug into dark sockets
        # on a segmented backbone, with a curved horn along the inner edge.
        form([(7,1,6,7),(18,12,9,9),(25,30,9,8),(22,42,6,7),
              (12,60,3,4)],3,0)
        for i in range(6):
            y=i*7.8+3
            z=11+12*math.sin(.54*i)
            h=(14,20,24,20,16,10)[i]
            form([(z,y,5,6),(z+6,y+3,6,6),(z+10,y+8,4,4)],2,3,4)
            form([(z+5,y+4,3,4),(z+10,y+7,4.6,4),
                  (z+h,y+14,3,2),(z+h+3,y+20,.2,.2)],7,4,0,7)
            form([(z-5,y+1,3,3),(z+1,y+3,4,2),(z+10,y+9,.2,.3)],2,3,8)
            form([(z-2,y,1,1),(z+2,y+2,1.3,1),(z+5,y+6,.3,.3)],7,4,10)
        horn(((14,9,5.3),(4,29),(18,52)),1,3,6)
        wrap(13,8,6,9,3)
        band(.70,5,5.5)


def limb(family,upper,station,socket,loft,final=False):
    joint=int(upper)
    sign=-1 if upper else 1
    size=1 if upper else .79
    # Sections are distance down the limb, outward offset, half width and depth.
    # The last coordinate, if supplied, is the lateral offset of a paired plate.
    def piece(rows,tile,sides=8,edge=None,side=0):
        rings=[]
        for t,z,w,h,*dx in rows:
            x,y,base=station(t)
            rings.append((x+side*(dx[0] if dx else 0),y,base+sign*z,w,h))
        loft(rings,tile,joint,sides,edge)

    def pair(rows,tile,edge=None,sides=7):
        for side in (-1,1):
            piece(rows,tile,sides,edge,side)

    def spike(a,b,z0,z1,arc,r,tile,tip,dx=0):
        rows=[]
        for u in np.linspace(0,1,8):
            radius=.12+r*(1-u)**.74
            rows.append((a+(b-a)*u,z0+(z1-z0)*u+arc*math.sin(math.pi*u),
                         radius*.77,radius,dx*(.65+.35*u)))
        mat=lambda i,k: tip if i>=5 else tile
        if dx: pair(rows,mat)
        else: piece(rows,mat,9)

    def socket_band(t,w,h,mat):
        piece([(t+d,0,w*r,h*r) for d,r in ((0,.93),(.006,1),(.029,1),(.035,.93))],mat,12)

    # A continuous core carries the tensile load to the two string seats.
    material={167:0,168:3,166:0,100:3,101:0,102:3,103:1,164:1,165:2,11:7,24:2,25:0,33:2,36:2,43:1,44:0,45:5,46:0,47:3,48:3,49:3,50:1,51:3,52:2,53:2,54:2,55:2,56:3,57:3,58:3,59:3}[family]
    core=[]
    for t in sorted([*np.linspace(0,1,25),socket]):
        r=(1-t)**.74
        core.append((t,0,.11+5.6*r,.11+6.4*r))
    piece(core,lambda i,k: (1 if family!=45 else 7) if i>=22 else material,12)
    if final:
        # Forge on both sides of the spar, ending short of the string seats.
        # Smaller lower profiles keep the planted point clear.
        def blade(a,b,lift,r,tile,edge=4,dx=7,hook=0):
            pair([(a+(b-a)*u,2+lift*size*u+hook*math.sin(math.pi*u),
                   .16+w*2.1,.16+r*w*size,3.2+(dx-3.2)*math.sin(2.2*u))
                  for u,w in ((0,.55),(.18,.96),(.42,1),(.72,.63),(.93,.19),(1,0))],
                 tile,edge,6 if family==24 else 8)
        def comb(n,a,step,reach,lift,r,tile,edge,dx=7):
            for i in range(n):
                t=a+step*i
                blade(t,t+reach*(1-.08*i),lift*(1-.12*i),r*(1-.09*i),tile,edge,dx,2)
        if family==11:  # Deep-set second pair of ridged horn cores.
            spike(.035,.7,1,19*size,9,5.8,1,3,9)
            for a in (.025,.069,.113): socket_band(a,9,10,5 if a==.069 else 3)
        elif family==24:  # Split pinions over the old mantle.
            for j in range(4):
                blade(.08+j*.056,.59+j*.065,29-j*8,5.4-j*.6,2 if j%2 else 3,4,9,5)
        elif family==25:
            blade(.03,.79,16,6,0,1,9,6)
            comb(4,.19,.087,.24,21,2.8,3,7)
        elif family==33:  # Overlapping tailedge billets and glowing bevel.
            blade(.06,.71,24,8.3,3,7,8,1)
            comb(3,.06,.13,.22,20,4,2,4,10)
        elif family==36:
            spike(.05,.68,3,15,6,4.4,1,7,9)
            comb(5,.075,.085,.16,24,4.6,3,7,9)
        elif family==43:  # Splayed, thin silkfin rays.
            for j in range(5):
                blade(.03+.03*j,.36+.087*j,28-5*j,5.3-.38*j,2,1,8,4)
        elif family==44:
            for a,b,z in ((.04,.73,22),(.22,.56,29),(.29,.71,10)):
                spike(a,b,0,z*size,-6,4.9,0,4,9)
            blade(.06,.62,15,7,3,7,8,4)
        elif family==45:  # Parallel lancewing vanes around the exhaust slot.
            for j in range(3):blade(.04+j*.052,.88-j*.085,7+j*9,3.9,1 if j!=1 else 3,4,9,0)
        elif family==46:
            spike(.03,.74,1,23*size,-8,6.5,0,1,10)
            comb(4,.12,.10,.19,22,4.8,3,4,9)
        elif family==47:  # The second wing web is stretched between long claws.
            blade(.035,.67,20,9,2,7,9,4)
            for j in range(3):spike(.05+.09*j,.47+.145*j,1,29*size-j*10,1,3.6,3,1,10)
        elif family==48:
            comb(6,.035,.088,.235,22,4.2,2,4,10)
            comb(4,.13,.12,.25,11,3.3,3,7,11)
        elif family==49:
            for j in range(4):
                a=.03+j*.126
                pair([(a,0,3,4,4),(a+.045,7,4,9,7),(a+.112,11,4,10,8),
                      (a+.18,14,3,7,7),(a+.218,15,.6,1,6)],2,3,9)
            spike(.08,.63,1,25*size,6,5,1,3)
        elif family==50:
            for j in range(4):blade(.04+j*.048,.30+j*.097,24-4*j,6,7,2,9,3)
            spike(.18,.67,1,13*size,10,4.8,1,4,7)
        elif family==51:
            comb(5,.1,.093,.19,24,2.7,0,7,10)
            blade(.04,.74,12,5.9,2,1,8,4)
        elif family==52:
            blade(.04,.68,14,4.5,2,7,8,5)
            for j in range(3):spike(.15+j*.11,.39+j*.10,0,20*size-j*3,5,3,1,0,10)
        elif family==53:
            for j in range(3):spike(.08+j*.14,.39+j*.13,0,12*size,10,4.5-j*.6,1,7,9)
            blade(.05,.6,10,3.7,2,3,10,5)
        elif family==54:
            spike(.045,.86,1,13*size,2,4.8,1,7,8)
            for j in range(4):blade(.1+.07*j,.42+.095*j,25-j*6,3.4,1,7,10,2)
        elif family==55:
            comb(5,.035,.103,.182,23,5.4,2,7,9)
            blade(.05,.73,10,3.5,3,4,11,8)
    if 47<=family<=55 and not upper:
        # The compression side bears against the ground. A continuous tapered
        # spar ends at the stock soil point, with the parts keyed into its root.
        def splint(rows,mat,edge=None):
            pair([(t,z,w,h,x) for t,z,w,h,x in rows],mat,edge,8)

        if family==47:
            # Armored tail ending in a pale, recurved talon.
            piece([(0,1,6,7),(.18,6,7,11),(.43,4,5,7),(.69,0,2,3)],3,10,0)
            for i in range(5):
                a=.024+.101*i
                splint([(a,0,3,4,5),(a+.05,5,3,8-i*.6,7),
                        (a+.142,10-i,1,2,5)],2,3)
                spike(a+.02,a+.14,6,19-2*i,3,3.4,0,1)
            spike(.34,.73,6,1,10,5,1,0,5)
        elif family==48:
            # One swept airblade, a dark fuller and three hinged scales.
            splint([(.02,0,4,6,4),(.13,7,4,9,6),(.29,14,3,8,6),
                    (.5,10,2,5,5),(.71,0,.2,.2,2)],2,4)
            splint([(.06,0,2,3,6),(.23,10,2,4,9),(.48,9,.3,.5,7)],3,0)
            for i in range(3):
                a=.025+i*.106
                splint([(a,-2,2,4,5),(a+.08,-4,3,6,7),
                        (a+.26,-9+i*3,.2,.2,4)],2,7)
            spike(.08,.37,9,23,3,4,3,4)
        elif family==49:
            # The hardhorn forms a broad, tapered buttress under a steel shoe.
            piece([(0,0,8,9),(.13,5,10,14),(.34,6,9,11),
                   (.58,4,6,8),(.78,0,3,4),(.97,0,.5,.6)],1,12)
            for i in range(4):
                a=.035+i*.135
                r=12-i*1.5
                piece([(a,2,r-2,r),(a+.03,4,r,r+2),(a+.12,6,r-1,r)],2,10,3)
                splint([(a,0,2,4,r-2),(a+.04,4,2,7,r),
                        (a+.114,9,1,5,r-1)],0,5)
                spike(a+.01,a+.11,10,23-3*i,2,5-i*.6,3,7)
            for t in (.18,.46,.64): socket_band(t,14-12*t,20-17*t,5)
        elif family==50:
            # Two narrow, planed lengths of hard beak shell are laminated
            # into a single spring. Scales and bindings retain the flame sac.
            splint([(.01,0,3,5,4),(.12,5,4,7,5),(.25,11,4,7,5),
                    (.42,13,3,5,4),(.55,8,2,4,3),(.70,0,.2,.3,2)],1,3)
            splint([(.09,3,2,3,8),(.23,10,2,3,8),(.44,12,.1,.2,7)],2,6)
            piece([(.04,2,4,3),(.15,6,8,8),(.28,7,7,6),(.4,6,2,3)],7,10)
            for i in range(4):
                a=.01+i*.071
                splint([(a,-1,2,4,5),(a+.038,4,3,6,8),(a+.12,11,.2,.2,9)],2,3)
            for a in (.32,.365):
                splint([(a,-2,1,1,6),(a+.03,5,1.3,1,7),(a+.04,14,1,1,6)],6,0)
        elif family==51:
            # Bound, barbed tail and two rows of venom-blackened quills.
            splint([(.01,0,4,6,4),(.17,4,5,9,6),(.35,6,4,7,5),
                    (.55,5,3,4,4),(.77,0,.12,.2,2)],2,3)
            for i in range(5):
                a=.024+.095*i
                spike(a,a+.23,4,23-i*2,-2,4.4-i*.39,3,7,6)
                spike(a+.02,a+.135,-1,-9+1.2*i,-2,3,2,1,4)
            spike(.29,.71,3,7,5,3,0,7,7)
        elif family==52:
            # A striped shin and an articulated, backwards-curving dewclaw.
            splint([(.02,1,3,5,4),(.18,6,3,6,5),(.41,3,2,5,4),
                    (.68,0,.2,.2,2)],2,0)
            splint([(.08,1,3,4,5),(.17,13,3,5,6),(.31,17,2,3,5),
                    (.42,12,.1,.2,4)],1,0)
            for a in (.16,.25,.34,.43):
                splint([(a,-3,2,3,4),(a+.045,1,2,3,6),
                        (a+.12,7,.12,.12,4)],0,2)
            spike(.04,.23,-1,-6,-5,3,7,6,6)
        elif family==53:
            # Overlapping fang sections hold a striped hide backing.
            for i in range(2):
                a=.018+i*.235
                h=16-i*3
                splint([(a,0,3,6,5),(a+.06,h*.68,4,6,6),
                        (a+.184,h,2,4,5),(a+.338,3,.1,.1,3)],1,3)
                splint([(a,-2,3,4,5),(a+.057,1,3,6,7),
                        (a+.16,6,.1,.2,7)],2,0)
                spike(a+.028,a+.146,-2,-6,-4,3,3,1,5)
        elif family==54:
            # A single long spiral horn with slender, wind-swept locks.
            piece([(t,4*math.sin(t*4),7.4*(1-t),9*(1-t))
                   for t in np.linspace(.01,.82,30)],
                  lambda j,k: (7,3,3,2,2,2,1,1,1,2)[(k+j)%10],10)
            for i in range(3):
                a=.02+i*.104
                b=.57+i*.075
                splint([(a,0,2,3,4),(a+.14,11-3*i,3,6,6),
                        (a+.24,16-3*i,2,4,7),(b-.1,7-2*i,1,2,5),
                        (b,10-3*i,.12,.1,3)],1,2)
            spike(.02,.48,0,-4,-8,3,2,7,5)
        elif family==55:
            # Interleaved belly scutes with paired insulated conductors.
            for i in range(6):
                a=.016+i*.093
                h=14-i*1.4
                piece([(a,0,6,6),(a+.047,4,8,h),(a+.137,7,4,h*.48)],2,10,3)
                splint([(a,-2,3,3,5),(a+.06,2,3,6,8),
                        (a+.146,h,1,2,6)],1,3)
                spike(a+.04,a+.142,7,h+6,2,3.2,7,4)
            spike(.08,.55,-1,-5,-8,5,2,1,6)
        # A split shoe clamps the bottom of the outer brace to the lower spar.
        # Let the actual load-bearing toe remain the lowest point.
        yoke,claw={47:(3,1),48:(3,4),49:(5,1),50:(2,1),51:(0,7),52:(0,1),
                   53:(3,1),54:(3,7),55:(3,4)}[family]
        start={47:.46,48:.43,49:.52,50:.425,51:.43,52:.37,53:.46,54:.46,55:.44}[family]
        # Individual scabbards narrow into the steel sleeve. The two rails
        # flank the tendon, then converge above the lower string seat.
        reach={47:9,48:12,49:11,50:14,51:9,52:5,53:10,54:9,55:12}[family]
        splint([(start,reach,2.3,3.6,5),(start+.071,reach*.82,2.1,3.3,6),
                (.64,4,1.6,2.8,4),(.74,.4,1.45,2.2,2.6),(.802,0,.6,1.2,2)],yoke,5)
        splint([(.515,reach*.8,1,1.2,6),(.62,5.5,1,1.45,5),
                (.709,2.7,.4,.55,4)],claw,None)
        # Through-bolts with dark washers and peened bone caps.
        for u,z,r in ((start+.045,reach*.85,2.1),(.642,4,1.55)):
            x,y,base=station(u)
            for side in (-1,1):
                for d,k,mat in ((0,1,0),(.8,.61,4)):
                    loft([(x+side*(a+d),y,base+z,r*k*w,r*k*w)
                          for a,w in ((4,1),(7.7,1),(8.4,.8))],mat,joint,8)
        if family in (47,50,52,53,55):
            # Claw spurs guard the foot on impact.
            spike(.675,.862,2,4,4,2.65,1,0,2.5)
        elif family in (48,51,54):
            spike(.634,.846,4,6,2.7,2.5,2,claw,3)
        for t in (.70,.724):
            socket_band(t,4.4,5.3,6)
        # Graduated heel sleeve protects the foot without moving the ground point.
        piece([(.75,0,3,3.6),(.81,0,3.3,3.5),(.86,0,2.8,3),
               (.94,0,1.2,1.6),(.997,0,.12,.14)],5,8,material)
        socket_band(.835,3.1,3.4,6)
    elif 56<=family<=59:
        # Hornetaur laminate and rolled Konchu shields wrap the outer spar.
        heavy=family==58
        charged=family==59
        basic=family==56
        length=.59 if basic else (.76 if heavy else .67)
        piece([(0,0,6,6),(.08,4,7,8),(.26,5,6,7),
               (length*.8,3,4,4),(length,0,1,1)],0,10,5)
        count=3 if basic else (6 if heavy else 4)
        for i in range(count):
            a=.022+i*(length-.16)/count
            f=i/count
            r=(9 if heavy else 7.5)*(1-.38*f)
            depth=r*(1.32 if heavy else 1.08)
            piece([(a,2,r*.72,depth*.68),(a+.035,4,r,depth),
                   (a+.086,5,r+.5,depth+.8),(a+.128,6,r*.8,depth*.77),
                   (a+.14,6,r*.78,depth*.73)],lambda j,k: (5 if j==3 else 2 if k%6 else 3),12)
            pair([(a+.026,1,1.3,2,r*.75),(a+.072,5,1.5,3.1,r+.3),
                  (a+.125,9,.8,1.8,r*.84),(a+.156,10,.15,.2,r*.6)],3,4)
            if charged:
                pair([(a+.01,1,1,1,r*.74),(a+.052,3,1.4,2,r+.6),
                      (a+.074,5,1.3,1.7,r+.8),(a+.102,7,.3,.5,r+.45)],7)
        # Veined Vespoid wings run from the ferrule toward the tip.
        # Both rims and the branching veins follow the same sampled surface.
        def wing(z0,y0,z1,y1,breadth,x):
            def point(t):
                z=z0+(z1-z0)*t+3*math.sin(math.pi*t)
                y=y0+(y1-y0)*t
                h=.13+breadth*math.sin(math.pi*t)**.78*(.58+.68*t)
                return x,29.6-y if upper else y,13-z if upper else z,h
            rows=[]; ts=np.linspace(0,1,16)
            for t in ts:
                _,y,z,h=point(t)
                rows.append((x,y,z,.56,h))
            loft(rows,1,joint,8,spans=[(0,0,1)]*len(rows))
            def vein(a,b,v0,v1,r,mat):
                rings=[]
                for u in np.linspace(0,1,6):
                    t=a+(b-a)*u
                    _,y,z,h=point(t)
                    rings.append((x-.54,y,z+sign*h*(v0+(v1-v0)*u),r,r))
                loft(rings,mat,joint,5)
                loft([(x+1.08,y,z,w,h) for x,y,z,w,h in rings],mat,joint,5)
            for v in (-1,1):vein(0,1,v,v,.73,5 if v<0 else 3)
            vein(0,.987,0,.36,.55,3)
            for i in range(3):
                a=.18+.19*i
                vein(a,a+.22,a*.36,-1,.34,3)
                vein(a+.08,a+.23,(a+.08)*.36,1,.27,5)
        if upper:
            wing(12,18,28 if basic else 32,70 if basic else 80,7.5 if basic else 9,-3)
            if not basic:
                wing(15,19,43 if not heavy else 40,62 if not charged else 69,7,-5)
            if heavy:
                # Stacked plates back the wing roots on the power branch.
                for j in range(3):
                    a=.06+j*.101
                    pair([(a,4,3,5,5),(a+.057,11,3,7,7),(a+.128,17,2,6,8),
                          (a+.235,19,.12,.2,6)],2,5)
            if charged:
                wing(14,18,48,46,5.6,-6)
                pair([(.026,4,2,3,6),(.14,11,3,5,8),(.27,13,2.5,3,9),
                      (.46,11,.12,.1,7)],7,4)
            spike(.12,.60,-2,-4,-6,3.2,3,4,5)
        else:
            if not basic:
                wing(13,-16,34 if heavy else 39,-62 if charged else -56,6,-4)
            pair([(.13,5,2,3,7),(.29,10,3,4,7),(.44,10,2,3,6),
                  (.68,2,1.5,1.6,3),(.78,0,.15,.15,2)],3,7 if charged else 5)
            piece([(.72,0,3.8,4),(.77,0,4,4),(.86,0,3,3),(.997,0,.12,.12)],5,8,3)
            socket_band(.71,4.6,4.9,6)
        socket_band(.57,4.5,5,6)
    elif 47<=family<=55:
        forged_upper(family,station,loft)
    elif family==11:
        # A single annulated horn per limb with a broad, scalloped frill
        # riveted over its root. Leave the distal ivory exposed.
        horn=[]
        for t in np.linspace(.025,.89,46):
            flare=1+.14*math.cos(57*t+.6*math.sin(9*t))
            r=9.3*(1-t)**.82*flare
            horn.append((t,1.5*math.sin(math.pi*t),r*.85,r))
        piece(horn,lambda j,k: 3 if j<5 else (7 if j<20 else 1),14)
        for i in range(4):
            a=.035+.095*i
            h=(18-2*i)*size
            piece([(a,1,6,5),(a+.046,h*.62,6,8),(a+.118,h,4,6),
                   (a+.168,h+2,.4,.3)],2,9,7)
            spike(a+.078,a+.192,h*.76,h+8,2.6,3.9-i*.41,1,4)
            pair([(a,1,2,4,6),(a+.05,3,3.1,6,8-i*.6),
                  (a+.14,h*.74,.25,.25,5)],2,3,9)
        for a in (.12,.26,.4):
            spike(a,a+.125,-3,-10,-3,3.2,1,4,6)
        for a in (.49,.53):
            socket_band(a,5.8,6.7,6 if a<.5 else 5)
    elif family==24:
        # The arched talon is the leading edge. A fan of barred flight
        # feathers is stitched to it, each quill visible down the vane.
        spike(.02,.81,-1,0,-7,5,1,4)
        for i in range(5):
            a=.035+i*.09
            b=.37+i*.112
            h=(27-i*5.4)*size
            rows=[]
            for u in np.linspace(0,1,13):
                r=math.sin(math.pi*u)**.64
                rows.append((a+(b-a)*u,h*u+5*r,1.1*r+.18,6.3*r+.2,2+i*.66))
            def vane(j,k):
                if j==9: return 4
                if j==10: return 0
                return 7 if j==11 else (3 if i%2 else 2)
            pair(rows,vane,sides=10)
            pair([(t,z,.48,.51,x+1.08) for t,z,w,d,x in rows],1,sides=5)
        for i in range(4):
            a=.025+i*.079
            pair([(a,-1,2,3,5),(a+.085,1,3,6,7),
                  (a+.16,6,1.5,4,8),(a+.19,7,.1,.1,7)],2,3)
        # Malfestio's concentric eyespot is inlaid in the primary coverts.
        x,y,z=station(.21)
        for side in (-1,1):
            for d,r,c in ((6,8,0),(7,6.7,4),(8,5.2,3),(9,3.8,0),(10,1.8,7)):
                loft([(x+side*d,y,z+sign*6,r,r*.9),
                      (x+side*(d+1.1),y,z+sign*6,r*.91,r*.82)],c,joint,14)
        spike(.06,.32,-1,-9,-6,3,4,1,6)
    elif family==25:
        # Slender cutwing sabres flank a hollow channel. Exposed red
        # membrane between the dark wing bones follows their swept edge.
        for a,b,h in ((.02,.84,23),(.09,.65,15)):
            h*=size
            pair([(a,0,3,5,4),(a+.11,5,3.6,7,6),
                  (a+.24,h*.74,2.8,7.4,7),(b-.21,h,2.2,5,7),
                  (b-.09,h*.69,1.2,2.7,5),(b,h*.37,.12,.14,3)],2,1,6)
            pair([(a+.04,1,1.5,2,6),(a+.16,8,1.5,2.4,9),
                  (a+.25,h*.7,1,1.7,10),(b-.2,h-.8,.65,1,9),
                  (b-.08,h*.67,.1,.1,6)],6,7,6)
        for i in range(6):
            a=.04+i*.083
            spike(a,a+.18,-1,-11+i*.8,-2.8,3.6-i*.25,0,1,4)
            pair([(a,0,2,3,4),(a+.055,2,3,4,6),
                  (a+.138,6,.1,.2,8)],2,3)
        spike(.09,.41,-1,-7,-5,2.5,6,7,8)
    elif family==33:
        # A split tail blade. The bevel is exposed under a row of blue pyroshells.
        piece([(0,0,6,6),(.15,2,7,10),(.42,4,5,13),(.63,4,4,9),
               (.76,3,2,6),(.9,0,.2,.2)],3,10)
        pair([(.04,0,2,4,5),(.24,-4,2.5,7,6),(.48,-6,2,7,5),
              (.65,-6,1.4,5,3),(.86,0,.1,.2,0)],7,4)
        for i,(a,h) in enumerate(((.025,13),(.15,21),(.29,25),(.43,20),(.56,13))):
            h*=size
            piece([(a,1,6,5),(a+.06,h*.42,7,7),(a+.105,h*.77,5,6),
                   (a+.18,h,1,.4)],lambda j,k: 3 if j==0 else 2,7,5)
            pair([(a+.015,0,1.5,3,5),(a+.075,h*.27,1.7,3.7,7),
                  (a+.14,h*.71,.1,.1,4)],2,7)
        spike(.06,.31,-1,-12,-3,4,3,1,6)
    elif family==36:
        # Charged dorsal scales emerge from a cream mane. Forked gold horns
        # clamp the shocker organ against the turquoise shell.
        piece([(.01,0,6,7),(.16,4,8,10),(.35,4,6,9),(.62,0,3,5)],2,10)
        for i in range(6):
            a=.03+.078*i
            spike(a,a+.16+(i%2)*.045,2,(16+6*(i%2))*size,3,5-i*.34,1,1,7)
            spike(a,a+.13,-1,-(9+3*(i%2)),1,3.7-i*.25,1,1,5)
        for a,h in ((.06,27),(.25,22),(.44,15)):
            h*=size
            pair([(a,0,3,5,5),(a+.065,5,4,7,8),(a+.13,h*.72,3,5,8),
                  (a+.23,h,.2,.15,6)],3,4)
            pair([(a+.02,0,2,4,7),(a+.095,4,2.4,5,10),
                  (a+.15,10,.15,.2,9)],2,7)
        spike(.1,.56,1,14,12,6,3,4)
        spike(.42,.81,0,1,7,3,2,7)
    elif family==43:
        # Broad pleated silkfins. Each ray extends past the scalloped web.
        for i,(a,b,h) in enumerate(((.035,.32,28),(.13,.48,25),(.26,.63,20),(.41,.76,12))):
            h*=size
            piece([(a,0,1.6,3),(a+.08,h*.27,2,7),((a+b)*.5,h*.54,2,h*.48),
                   (b-.065,h*.78,1.2,h*.29),(b,h,.16,.2)],2,10,7)
            spike(a,b+.015,0,h+1,4,1.45,1,4,2.5)
            spike(a+.04,b-.05,0,h*.68,-2,1.1,3,4,2.4)
        for i in range(5):
            a=.035+.084*i
            spike(a,a+.215,-1,-(8+4*math.sin(i*.8)),-4,4.3-i*.42,3,7,4)
        for i in range(4):
            a=.02+i*.11
            pair([(a,0,2,3,4),(a+.055,2,2.6,5,5),
                  (a+.14,6,.1,.15,4)],1,5)
        spike(.41,.8,0,0,7,2.3,1,4)
    elif family==44:
        # Wing fingers with dark membrane stretched between their knuckles.
        # Long violet sensory feelers turn back toward the string.
        for a,b,h in ((.045,.34,26),(.12,.55,21),(.25,.71,12)):
            h*=size
            piece([(a,0,3,5),(a+.11,6,3,9),(b-.14,h*.52,2,h*.51),
                   (b-.045,h*.6,1,h*.31),(b,h*.87,.2,.2)],3,8,0)
            spike(a,b,0,h,7,4,0,1,4)
            spike(a+.02,b-.02,0,h*.85,5,1.6,7,4,6)
        for a in (.04,.18,.32,.46):
            pair([(a,-1,3,4,4),(a+.07,0,4,6,6),(a+.19,6,.15,.2,8)],2,1)
        pair([(.04,0,3,5,4),(.16,-8,3,5,7),(.28,-14,2,3,8),
              (.45,-17,1.7,2,10),(.61,-10,.25,.25,11)],7,4)
        spike(.28,.69,1,4,9,4,2,1)
    elif family==45:
        # Three hollow lancewing exhausts. Dark throats, silver vanes and a
        # recessed crimson channel run all the way to the pointed wing tips.
        for a,b,z in ((.055,.47,26),(.12,.655,15),(.23,.82,5)):
            z*=size
            piece([(a,0,5,4),(a+.065,z*.48,5,6),(b-.13,z*.83,4,5),
                   (b-.06,z,3,4),(b,z+2,.12,.12)],5,6)
            for off in (-1,1):
                pair([(a,0,2,3,4),(a+.095,z*.46+off*4,2.6,3.1,5),
                      (b-.105,z*.9+off*4,2,2.4,4),(b+.045,z+off*2,.15,.1,2)],2,1,6)
            pair([(a+.025,0,1,1,4),(a+.105,z*.49,1.2,2,6),
                  (b-.11,z*.93,1.1,1.5,5),(b,z+1,.1,.1,2)],3,4,6)
        spike(.05,.58,-1,-8,-9,5,2,1)
        for a in (.025,.125,.225):
            pair([(a,-1,2,3,5),(a+.05,-5,3,4,6),(a+.15,-11,.15,.2,5)],5,7)
    elif family==168:
        # Queen cortex saddles the old Bastionwing spar. The two pincer
        # halves close toward separate seats on a segmented tail brace.
        piece([(0,0,6,6),(.11,4,7,7),(.28,6,6,7),(.54,3,4,6),
               (.79,1,2,3),(.9,0,.5,.5)],0,10,5)
        for i in range(6):
            t=.015+i*.106
            r=9.5-i*.87
            lift=(10+10*math.sin(.7+i*.55))*size
            piece([(t,3,r*.73,r*.85),(t+.035,6,r,r*1.13),
                   (t+.085,7,r+.5,r*1.24),(t+.137,8,r*.85,r*.88)],3,10,5)
            pair([(t,1,2.2,r*.6,4),(t+.047,6,3.8,r,7),
                  (t+.107,lift*.74,3.2,r*.93,8),
                  (t+.143,lift,2.1,r*.68,7),(t+.175,lift+2,.35,.4,6)],2,3,8)
            pair([(t+.018,4,.7,1,7),(t+.075,8,1.1,1.4,11),
                  (t+.127,lift*.84,.8,.9,10),(t+.15,lift,.25,.25,8)],5,4,5)
        # Hooked Moonlash with a buff cutting edge and amber hinge.
        piece([(.07,8,4,5),(.15,16,5,7),(.23,24,5,6),
               (.36,31,4.5,6),(.48,34,4,5),(.55,33,3.6,4),
               (.61,29,3,4),(.65,21,2,3),(.62,16,.2,.25)],2,10,1)
        piece([(.17,20,1.5,2),(.29,30,2,4),(.45,37,2,3),
               (.52,37,1.5,2),(.61,33,.2,.2)],3,8,5)
        pair([(.02,0,3.6,5,5),(.08,9,4,8,9),(.15,17,4,8,10),
              (.26,21,3,6,11),(.34,22,1.9,4,10),(.43,17,.2,.25,7)],3,1,8)
        for i in range(3):
            spike(.09+.12*i,.199+.12*i,1,-11+i,-3,4-i*.5,3,1,4)
        for side in (-1,1):
            x,y,z=station(.14)
            loft([(x+side*dx,y,z+sign*14,w,w) for dx,w in
                  ((9,6),(14,6.4),(15,5),(15.6,4.5),(16.2,3.6),(16.4,.3))],
                 lambda i,k: 5 if i<2 else 7,joint,10)
        socket_band(.745,3.7,4,5)
    elif family in (166,167):
        # Seltas elytra overlap the blade of the horn. The lower shell is
        # shorter so the load goes through the ground spike on the core.
        for j in range(3):
            t=.007+.103*j
            r=(1-.14*j)*size
            pair([(t,0,4,6*r,3),(t+.041,5*r,4.7,10*r,5),
                  (t+.101,9*r,4.4,10*r,6),(t+.156,11*r,3.4,7*r,6),
                  (t+.214,14*r,.3,.4,4)],2 if j!=1 else 3,0,9)
            pair([(t+.045,13*r,.8,.8,6),(t+.092,17*r,1.4,1.5,7),
                  (t+.151,17*r,.9,.8,6),(t+.212,14*r,.2,.18,4)],4,5)
        piece([(.18,1,6,5),(.29,6,7,7),(.43,10,6,9),(.59,10,5,7),
               (.72,7,3.1,4),(.81,3,2.2,2.8),(.92,0,.7,1)],3,9,2)
        piece([(.32,3,4,5),(.47,7,4,6),(.64,10,3,6),
               (.78,8,2.4,4),(.89,4,1.2,2),(.965,1,.12,.12)],2,8,4)
        spike(.52,.81,11,19,2,4,3,1)
        spike(.25,.44,-2,-8,-2,4,3,1,3)
        # Bnahabra wing blades seat in offset brass clips. Separate chitin
        # spars run up both edges. Cross veins tie the cut panes together.
        for j in range(1 if family==167 else 2):
            root=.09+j*.126
            span=.55-j*.10 if upper else .47-j*.10
            ext=(32-j*10)*size
            dx=8.4+j*1.8
            def wing(u):
                return (root+span*u,9+ext*math.sin(u*1.34),.65+7.6*size*math.sin(math.pi*u)**.78,dx-3*u)
            panes=[]
            for u in np.linspace(0,1,13):
                t,z,h,x=wing(u)
                panes.append((t,z,1.05,h,x))
            pair(panes,7,3,8)
            for edge in (-1,1):
                pair([(t,z+edge*h,1.04,1.14,x) for t,z,w,h,x in panes],0 if edge==1 else 3,2)
            for u in (.18,.37,.56,.75):
                ribs=[]
                for v in (0,.35,.75,1):
                    t,z,h,x=wing(u+.12*v)
                    ribs.append((t,z+(v*2-1)*h,.38,.48,x+1.03))
                pair(ribs,3,None,5)
            pair([(root,6,2,3,dx-2),(root+.046,11,2.5,4,dx),
                  (root+.083,15,1.9,2,dx)],5,4,7)
        if family==167:
            reach=1 if upper else .74
            def blade(rows,tile,edge,sides):
                pair([(t,z*reach,w,h*reach,x) for t,z,w,h,x in rows],tile,edge,sides)
            # Mantis foreblades flank the retained Bnahabra vane. A web of
            # taut gold silk links the serrated edge to the central limb.
            blade([(.054,5,3,5,6),(.135,18,3.8,9,9),(.255,30,3.7,8,10),
                  (.385,38,3.2,7,11),(.5,42,2.9,6,11),(.615,41,2.4,4,9),
                  (.72,34,1.7,3,8),(.805,20,.1,.16,6)],2,4,8)
            blade([(.12,14,1,2,10),(.21,22,2,3,13),(.36,34,1.8,3,14),
                  (.51,39,1.5,2,14),(.635,37,.2,.3,12)],0,5,6)
            for j in range(4):
                t=.31+.087*j
                lift=reach*(28+7*math.sin(j*.8))
                spike(t,t-.08,lift,lift-11,-2,2.8,2,4,10)
            for t,z,b in ((.51,38,.75),(.61,38,.47),(.73,31,.62)):
                pair([(t,z*reach,.64,.64,9),(b,9,.6,.6,5)],4,None,5)
            for i in range(3):
                t=.063+i*.087
                pair([(t,0,1,1,6),(t+.028,8,1,1.2,11),
                      (t+.093,17,.8,1.3,12),(t+.117,20,.4,.45,10)],4,5,6)
        for t in (.033,.36,.745):
            socket_band(t,6.7*(1-t)**.7,7.6*(1-t)**.7,5)
    elif family==100:
        # Tail scales close over an ivory wing spar. Spike roots sit under the
        # trailing edge of each scute. Dark violet tips mark the venom ducts.
        pair([(.015,0,3,5,4),(.14,6,3.2,9,7),(.3,12,2.3,9,8),
              (.48,14,1.8,7,7),(.68,8,1,4,5),(.79,1,.35,.45,2)],1,5)
        for i in range(6):
            t=.045+i*.097
            h=(19-i*1.95)*size
            pair([(t,1,2.7,4,4),(t+.043,h*.47,3.8,7,6),(t+.097,h*.68,3.3,6,8),
                  (t+.145,h*.89,1.6,4,6),(t+.18,h,.18,.25,4)],2,3,9)
            spike(t+.037,t+.174,h*.47,h+9*size,2,4.7-.47*i,1,7,5)
            if i<4: spike(t+.03,t+.112,-1,-8+i,-2,2.5,3,1,5)
        spike(.21,.75,5,12,10,4.3,2,1)
    elif family==101:
        # A hollow pounder has two heavy cheeks and a recessed slime bed.
        piece([(.015,0,6,6),(.13,7,9,11),(.24,11,11,15),(.36,12,10,14),
               (.43,14,8,11),(.49,14,6,7),(.5,14,5,5)],3,10,2)
        pair([(.04,1,3,5,5),(.15,6,4.5,9,8),(.26,10,5,13,10),
              (.35,12,4,12,11),(.47,14,3,8,8),(.51,14,1,6,6)],2,0,9)
        for i in range(5):
            t=.123+i*.062
            lift=(16,22,26,25,23)[i]*size
            pair([(t,lift-8,2.1,3,8),(t+.033,lift-2,4,5.2,9),
                  (t+.076,lift,3.8,5,9),(t+.115,lift-1,1.3,2,7)],7,7,9)
        for j in range(3):
            spike(.045+j*.132,.16+j*.173,-1,-14+j*2,-1,5.4-j*.7,2,0,5)
        piece([(.35,2,6,5),(.5,6,6,8),(.56,6,5,7),(.64,3,4,5),(.72,1,2,2)],2,9,5)
        socket_band(.57,6.1,7.1,7)
    elif family==102:
        # Hollow sickle with a pair of inward-facing polished cutting edges.
        pair([(.017,1,4,6,4),(.12,8,3.6,8,8),(.27,17,3.5,8,9),
              (.44,24,2.5,6,8),(.62,25,2,4.6,6),(.76,20,1.3,3,4),
              (.845,10,.2,.22,2)],2,1,8)
        for offset,mat in ((0,1),(2.3,7)):
            pair([(.09,4+offset,1.3,2,9),(.24,10+offset,1.5,3,10),
                  (.42,18+offset,1.4,3,9),(.61,21+offset,1,2,7),
                  (.76,18+offset,.5,1.3,5),(.844,10,.2,.2,2)],mat,4,6)
        spike(.16,.65,1,12,5,6,3,1)
        for j in range(5):
            t=.1+j*.093
            pair([(t,0,3,4,4),(t+.046,2,3.5,5,6),(t+.12,4,1.9,2,6),
                  (t+.144,6,.17,.3,7)],2,7)
    elif family==103:
        # Hinged shield claw, cream lip, dark central pearl and radial ribs.
        piece([(.02,1,6,6),(.12,7,10,12),(.24,10,12,16),(.4,12,10,15),
               (.55,10,6,10),(.65,5,3,5),(.67,2,.1,.2)],2,12,3)
        for i in range(5):
            t=.055+.094*i
            h=(14,23,27,26,20)[i]
            pair([(t,0,2.2,3,5),(t+.046,h*.47,2.5,5,10),
                  (t+.087,h*.78,2,5,9),(t+.121,h,1,2,6)],3 if i==0 else 2,1,9)
        piece([(.056,6,5,4),(.17,20,6,4),(.31,26,6,4),(.44,26,5,4),
               (.57,21,4,4),(.69,11,.3,.3)],1,10,4)
        spike(.06,.45,-3,-10,-6,5,2,1,6)
        for j in range(4):spike(.25+j*.09,.31+j*.09,5,-4,-3,2.8,1,4,8)
        x,y,z=station(.27)
        for side in (-1,1):
            loft([(x+side*off,y,z+sign*10,r,r) for off,r in
                  ((9,6),(12,6.5),(13,5.5),(14.5,4.7),(16,2),(16.3,.2))],
                 lambda i,k:5 if i<2 else 0,joint,12)
    elif family in (164,165):
        # Split hardwood staves bound over scavenged barrel hoops.
        dark=family==165
        pair([(.01,1,2,3,5),(.11,6,3,4,7),(.26,13,3,4,8),
              (.45,16 if dark else 10,2.7,3.7,7),(.59,10,2.4,3,6),
              (.72,4,1.5,2.3,4),(socket,0,.7,.9,1)],2,5,9)
        def bob(t,z,r,mat,dx=0):
            x,y,w=station(t)
            loft([(x+dx,y+dy*r,w+sign*z,r*k,r*k) for dy,k in
                  ((-1,.12),(-.81,.56),(-.42,.91),(0,1),(.42,.91),(.81,.56),(1,.12))],
                 mat,joint,10)
        if not dark:
            # Acorn counterweights under a braided cap with little leaf springs.
            for i in range(3):
                t=.14+i*.192
                r=(9.1-i*1.7)*size
                z=11-i
                bob(t,z,r,2)
                piece([(t-.092,z-2,1,1),(t-.052,z,r*.94,r*.94),
                       (t-.023,z,r*1.13,r*1.13),(t+.011,z,r*1.06,r*1.06)],3,12,5)
                for side in (-1,1):
                    piece([(t-.05,z,1,2,2),(t+.025,z+7,1.8,4,6),
                           (t+.079,z+10,2.2,4,9),(t+.14,z+11,.23,.3,9)],7,8,1,side)
            for t in (.045,.26,.465):socket_band(t,7*(1-t)+1,8*(1-t)+1,6)
        else:
            # Reclaimed barrel lids, red leather straps and a brass grapnel.
            for side in (-1,1):
                x,y,z=station(.225)
                for dx,r,mat in ((5,13,5),(7,11.7,3),(8,8,2),(9,5.2,5),(10,3.5,7)):
                    loft([(x+side*(dx+d),y,z+sign*9,r*k,r*k)
                          for d,k in ((0,.91),(.4,1),(1.35,.94))],mat,joint,14)
            pair([(.155,10,3,4,7),(.25,20,3,5,8),(.39,27,2.3,4,7),
                  (.5,27,2,4,6),(.57,22,2,3,5),(.555,15,.12,.25,4)],5,4,8)
            for i in range(3):
                t=.39+i*.086
                pair([(t,0,2,4,4),(t+.06,5,2.4,5,6),(t+.165,12,1,2,8),
                      (t+.204,15,.12,.14,7)],2,6)
            for t in (.04,.095,.305,.61):socket_band(t,8*(1-t)+1,8*(1-t)+1,6)
    else:
        # Overlapping neck scutes, ivory crown horns and a bank of fang roots.
        piece([(.02,0,7,7),(.15,5,8,12),(.38,3,6,9),(.68,0,3,4)],3,12)
        for i in range(7):
            a=.03+.082*i
            r=8-i*.7
            piece([(a,0,r,r),(a+.045,3,r+1,r+4),(a+.12,6,r*.7,r*.7)],2,9,0)
            spike(a+.035,a+.165,5,(24-2*i)*size,4,r*.52,2,1)
            pair([(a,1,3,4,r*.7),(a+.065,1,3,6,r+.5),
                  (a+.145,7,.2,.2,r)],2,3)
        spike(.035,.48,1,21*size,13,6,1,0,9)
        spike(.08,.33,-3,-12,-4,5,1,0,8)
        for i in range(5):
            a=.15+i*.072
            spike(a,a+.12,-3,-12+i,-2,2.4,1,1,4)
    # Wrapped tangs, shaped steel ferrules and actual through-pins.
    socket_band(.006,8.4,9,5)
    socket_band(.044,8.2,8.5,6)
    socket_band(socket-.017,2.8,3.4,5)
    for t in (.026,.105):
        x,y,z=station(t)
        loft([(x+d,y,z,r,r) for d,r in ((-10,.9),(-9,1.8),(-8,1.8),
              (-7,1),(7,1),(8,1.8),(9,1.8),(10,.9))],5,joint,8)


def riser(family,loft):
    # A hide-wrapped spine, with opposing cheek plates kept clear of the
    # animated arrow rest. Black Ruin carries the Evil Eye in a horn bezel.
    loft([(0,-15,6,7,7),(0,-8,6,4,4),(0,8,6,4,4),(0,16,6,7,7)],0,sides=10)
    for y in range(-9,10,3):
        loft([(0,y,6,4.6,4.6),(0,y+2,6,4.6,4.6)],6,sides=10)
    if 47<=family<=55:
        # Two cheeks bridge the wrapped grip and tangs. Each has its own
        # construction, with room behind the spine for the drawing hand.
        for s in (-1,1):
            def guard(rows,material,edge=None,sides=8):
                loft([(s*x,y,z,w,h) for x,y,z,w,h in rows],material,
                     sides=sides,edge=edge)
            def pin(y,z,r,mat=5):
                loft([(s*x,y,z,r*k,r*k) for x,k in
                      ((6,.7),(9,1),(10.2,.8),(10.6,.46))],mat,sides=8)
            if family==47:
                guard([(4,-15,7,3,5),(6,-7,11,3,5),(6,5,13,3,6),
                       (4,14,7,3,6)],3,0)
                for y in (-12,-5,2,9):
                    guard([(6,y,8,2,3),(8,y+3,13,2.5,5),
                           (8,y+6,21,.15,.1)],2,3)
                guard([(8,9,11,2,3),(9,5,17,2,2),(8,-4,21,.1,.1)],1)
            elif family==48:
                for y,z in ((-15,8),(-8,11),(-1,10)):
                    guard([(5,y,7,2,3),(7,y+5,z+2,3,5),
                           (7,y+10,z+5,2,3),(5,y+16,z+4,.15,.2)],2,4,6)
                    pin(y+5,z,1.3,3)
            elif family==49:
                guard([(5,-16,7,4,6),(6,-9,12,4,6),(6,9,12,4,6),
                       (5,16,7,4,6)],3,5,6)
                for y in (-10,-3,4):
                    guard([(8,y,11,2,6),(9,y+1,12,2,7),
                           (9,y+6,12,2,7)],2,0,6)
                    pin(y+3,14,1.7,1)
            elif family==50:
                guard([(4,-15,7,3,5),(6,-6,11,3,6),(6,6,13,3,7),
                       (4,15,7,3,4)],3,2)
                for y in (-9,-4,1,6):
                    guard([(6,y,8,2,3),(8,y+2,13,2,4),
                           (8,y+4,19-abs(y)*.4,1,1.3)],7,2)
                pin(0,10,2.4,1)
            elif family==51:
                guard([(4,-16,7,3,5),(5,-5,13,3,6),(6,7,14,4,7),
                       (5,16,7,3,5)],3,2)
                guard([(7,11,9,3,5),(8,5,17,3,5),(8,0,21,2,4),
                       (7,-8,20,.1,.1)],1,0)
                for y in (-13,-8,-3):
                    guard([(6,y,6,3,3),(9,y+2,11,2,4),(9,y+5,16,.12,.2)],2,3)
            elif family==52:
                guard([(4,-15,7,3,4),(5,-6,10,2,4),
                       (6,9,13,3,5),(4,15,7,3,4)],2,0)
                for y in (-11,-5,1):
                    guard([(6,y,6,2,2),(8,y+3,11,2,3),
                           (8,y+7,16,.2,.2)],0,1)
                guard([(6,4,10,2,2),(7,10,16,2,3),(6,19,19,.1,.1)],7,6)
            elif family==53:
                guard([(4,-15,7,3,4),(6,-3,12,3,6),
                       (5,6,12,3,5),(4,15,7,3,4)],3,2)
                guard([(6,-7,12,2,2),(7,-1,15,3,5),(7,6,13,2,2)],7,3)
                for d in (-1,1):
                    guard([(5,d*14,8,3,4),(8,d*8,14,2,4),
                           (9,d*3,18,1.5,2),(8,-d*2,19,.1,.1)],1,3)
            elif family==54:
                guard([(4,-15,7,2,4),(6,-5,10,2,4),
                       (6,8,14,2,5),(4,16,7,2,4)],3,7)
                for i in range(3):
                    guard([(6,-15+i*5,7,1,2),(8,-5+i*5,12+i,2,3),
                           (8,4+i*5,17+i*2,.1,.1)],1,2)
            else:
                guard([(4,-15,7,3,5),(6,-5,12,3,6),
                       (6,5,12,3,6),(4,15,7,3,5)],3,0)
                for y in (-12,-6,0,6):
                    guard([(6,y,8,2,3),(8,y+3,13,3,5),
                           (7,y+7,18,1,2)],2,3)
                    guard([(8,y+1,12,1,1),(10,y+3,14,1.5,2),
                           (9,y+5,16,.2,.4)],7,4)
        return
    if 56<=family<=59 or family==168:
        for side in (-1,1):
            loft([(side*x,y,z,w,h) for x,y,z,w,h in
                 ((4,-15,7,3,4),(6,-8,11,2.4,4),(6,3,12,2,3.5),(4,15,7,3,5))],
                 3,sides=8,edge=5)
            for y in (-10,-3,4):
                loft([(side*7,y,9,1,2),(side*8,y+4,13,2,4),
                      (side*7,y+9,15,.35,.3)],7 if family in (59,168) else 2,sides=8,edge=5)
        return
    if family in (166,167):
        # Altaroth jaw halves clasp a small sealed amber reservoir. Their
        # cutting edges turn away from the hunter's hand and the nock.
        for side in (-1,1):
            for d in (-1,1):
                loft([(side*x,d*y,z,w,h) for x,y,z,w,h in
                      ((4,15,6,4,5),(7,12,11,4,6),(8,9,16,3,5),
                       (8,6,20,2.8,3.4),(7,2.5,18,1.4,2),(7,1,16,.2,.2))],
                     1,sides=8,edge=5)
                loft([(side*x,d*12,9,r,r) for x,r in
                      ((8,3),(10,3),(11,2.4),(11.5,1.4))],3,sides=10,edge=4)
            loft([(side*6,y,12,w,h) for y,w,h in
                  ((-9,1,2),(-5,3.4,4.5),(0,3.8,5.1),(5,3.4,4.5),(9,1,2))],
                 4,sides=10,edge=5)
        return
    if family in (100,101,102,103,164,165):
        for side in (-1,1):
            mat={100:3,101:2,102:2,103:2,164:1,165:0}[family]
            loft([(side*x,y,z,w,h) for x,y,z,w,h in
                  ((4,-16,7,3,5),(6,-10,10,3,6),(6,-4,13,2,4),
                   (6,4,13,2,4),(6,10,10,3,6),(4,16,7,3,5))],mat,sides=9,edge=5)
            for y in (-10,10):
                loft([(side*x,y,10,r,r) for x,r in ((7,2),(9.5,2.5),(10,1.6))],5,sides=8)
            if family in (164,165):
                # A stamped brass paw medallion on the grip, never a face.
                for y,z,r in ((0,11,3),(-3.6,14,1.15),(0,15.4,1.2),(3.6,14,1.15)):
                    loft([(side*x,y,z,r*h,r*h) for x,h in ((7,1),(9,1),(9.7,.78))],4,sides=9)
        return
    shell,gem={11:(2,1),24:(2,4),25:(0,7),33:(2,7),36:(3,7),43:(1,7),44:(0,7),45:(2,4),46:(2,4)}[family]
    for s in (-1,1):
        loft([(s*4,-14,7,3,6),(s*6,-6,10,3.5,6),(s*6,3,11,3.5,7),
              (s*4,15,7,3,5)],shell,sides=8,edge=5)
        for x,r,c in ((8,5,5),(9,3.8,gem)):
            loft([(s*x,0,11,r,r),(s*(x+1.6),0,11,r*.78,r*.78)],c,sides=10)
        if family==46:
            loft([(s*10.7,-3,11,.2,.1),(s*10.9,0,11,.6,1),
                  (s*10.7,3,11,.2,.1)],0,sides=6)
