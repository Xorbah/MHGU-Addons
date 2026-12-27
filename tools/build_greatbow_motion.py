"""Build the Greatbow body motion in a vacant quest Bow slot for MHGU 1.4."""
from pathlib import Path
import argparse
import math
import numpy as np
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'vendor'))
import arcpack
import lmt
import lmtcodec
import msmot

SLOT = 254
PLANT_FRAMES = 48
DRAW_FRAMES = 240
FULL_DRAW = PLANT_FRAMES + DRAW_FRAMES
FRAMES = FULL_DRAW + 2

def ease(x):
    x = max(0, min(1, x))
    return x*x*(3-2*x)

def tilted(q, axis, degrees):
    # Compose in joint-local space. GU and the codec use xyzw.
    angle = math.radians(degrees)/2
    x,y,z,w = q
    a,b,c = [math.sin(angle)*v for v in axis]
    d = math.cos(angle)
    out = (w*a+x*d+y*c-z*b, w*b+y*d+z*a-x*c,
           w*c+z*d+x*b-y*a, w*d-x*a-y*b-z*c)
    norm = math.sqrt(sum(v*v for v in out))
    return tuple(v/norm for v in out)

def rotation(q):
    x,y,z,w=q
    return np.array([[1-2*(y*y+z*z),2*(x*y-z*w),2*(x*z+y*w)],
                     [2*(x*y+z*w),1-2*(x*x+z*z),2*(y*z-x*w)],
                     [2*(x*z-y*w),2*(y*z+x*w),1-2*(x*x+y*y)]])

def brace_leading_arm(channels):
    # The Bow is mounted on GU hand 8. Pose this chain in hunter space so
    # torso recoil and the rear-arm pull cannot drag the planted bow along.
    def chest(frame):
        return rotation(channels[0,0][frame]) @ rotation(channels[1,0][frame]) @ rotation(channels[2,0][frame])
    final=FRAMES-1
    chest_end=chest(final)
    shoulder_end=chest_end @ rotation(channels[5,0][final])
    wrist_end=rotation(channels[8,0][final])
    forearm_end=shoulder_end @ rotation(channels[6,0][final]) @ rotation(channels[7,0][final])
    # Roll the horizontal GU grip upright around the firing line.
    angle=math.radians(85)
    roll=np.array([[math.cos(angle),-math.sin(angle),0],
                   [math.sin(angle),math.cos(angle),0],[0,0,1]])
    wrist=msmot.quat(forearm_end.T @ roll @ forearm_end @ wrist_end)
    for f in range(FRAMES):
        t=ease(f/PLANT_FRAMES)
        shoulder=msmot.quat(chest(f).T @ shoulder_end)
        for bone,target in ((5,shoulder),(6,channels[6,0][final]),(7,channels[7,0][final]),(8,wrist)):
            channels[bone,0][f]=lmtcodec.sample([(0,channels[bone,0][f]),(1,target)],t)

def pull_rear_arm(channels):
    # Right shoulder space, measured from the GU hunter at full draw.
    upper = np.array([-22.896,-2.684,14.994])
    lower = np.array([16.390,6.310,19.172])
    forward = np.array([.599,.028,-.800])
    lengths = np.linalg.norm(upper), np.linalg.norm(lower)
    finish = upper + lower
    def unit(v):
        return v / np.linalg.norm(v)
    def aim(a,b):
        a,b=unit(a),unit(b)
        cross=np.cross(np.eye(3),np.cross(a,b))
        return np.eye(3)+cross+cross@cross/(1+a@b)
    shoulder=rotation(channels[10,0][-1])
    elbow=rotation(channels[11,0][-1])
    wrist=rotation(channels[12,0][-1])
    start=unit(forward)*sum(lengths)*.95
    def chest(f):
        return rotation(channels[0,0][f])@rotation(channels[1,0][f])@rotation(channels[2,0][f])
    collar_end=chest(-1)@rotation(channels[9,0][-1])
    for f in range(FRAMES):
        # The donor turns its collar as it nocks. Hold the draw plane in
        # chest space so that motion cannot turn a forward reach sideways.
        collar=msmot.quat(chest(f).T@collar_end)
        channels[9,0][f]=lmtcodec.sample([(0,channels[9,0][f]),(1,collar)],ease(f/PLANT_FRAMES))
        t=np.clip((f-PLANT_FRAMES)/DRAW_FRAMES,0.,1.)
        # Nearly uniform travel, easing into both ends of the pull.
        t=.65*t+.35*ease(t)
        target=(1-t)*start+t*finish
        direction=unit(target)
        distance=np.linalg.norm(target)
        pole=unit(upper-direction*(upper@direction))
        along=(lengths[0]**2-lengths[1]**2+distance**2)/(2*distance)
        hinge=direction*along+pole*math.sqrt(max(0,lengths[0]**2-along**2))
        a=aim(upper,hinge)@shoulder
        b=aim(lower,target-hinge)@shoulder@elbow
        for joint,rot in ((10,a),(11,a.T@b),(12,b.T@shoulder@elbow@wrist)):
            old=channels[joint,0][f]
            q=msmot.quat(rot)
            if np.dot(old,q)<0: q=tuple(-v for v in q)
            channels[joint,0][f]=lmtcodec.sample([(0,old),(1,q)],ease(f/PLANT_FRAMES))

def planted_motion(body):
    channels = {}
    # Body slot 105 supplies hand alignment for the retail Bow rig.
    # Plant in 48 GU frames, then draw for 240, holding the final pose.
    for slot, frames, _, t in lmtcodec.tracks(body):
        if slot != 105:
            continue
        keys = lmtcodec.decode(t['type'], t['buf'], t['ref'], t['bounds'])
        bone, usage = t['bone'], t['usage']
        samples = []
        for frame in range(FRAMES):
            plant = ease(frame/PLANT_FRAMES)
            draw = ease((frame-PLANT_FRAMES)/DRAW_FRAMES)
            # Settle into the stake, then rotate the chest against the pull.
            # Both curves end at the fitted full-draw pose. The arm solvers
            # below compensate in chest space, leaving the grip and nock fixed.
            settle = math.sin(math.pi*ease((frame-29)/36))**2
            tension = math.sin(math.pi*draw)**2
            v = lmtcodec.sample(keys, 12*plant+(frames-14)*draw)
            if usage == 4:
                v = (0,0,0)
            elif usage == 1 and bone == 0:
                v = (v[0], v[1]-7*plant, v[2])
            elif usage == 0:
                # Hips and knees settle first. The shoulder then opens
                # against the planted grip while the rear elbow travels back.
                poses = {0:((0,1,0),-9*plant), 1:((1,0,0),8*plant-6*draw+3*settle+2.25*tension),
                         2:((0,1,0),-11*draw-3.5*tension), 6:((0,0,1),9*draw),
                         7:((0,1,0),-12*draw), 14:((0,0,1),8*plant),
                         17:((0,0,1),-8*plant), 15:((1,0,0),9*plant),
                         18:((1,0,0),9*plant)}
                if bone in poses:
                    v = tilted(v,*poses[bone])
            samples.append(v)
        channels[bone,usage] = samples
    brace_leading_arm(channels)
    pull_rear_arm(channels)
    tracks=[]
    for (bone,usage),samples in channels.items():
        maker = msmot.rot_track if usage in (0,3) else msmot.vec_track
        tracks.append(maker(bone,usage,samples))
    assert len(tracks) >= 21
    events = msmot.rescale_events(msmot.gu_events(body, lmt.anims(body)[105]), FRAMES)
    # Preserve the in-hand attachment through both frames of the hold loop.
    events = [(remap, [(runs[0][0],FRAMES)]) for remap,runs in events]
    motion = dict(frames=FRAMES, loop=FULL_DRAW, end=(0,0,0), events=events, tracks=tracks)
    encoded = msmot.lmt_bytes({SLOT: motion})
    assert msmot.check(encoded)
    return lmt.splice(body, encoded, [(SLOT,SLOT)])

def build(src, dst):
    _, entries = arcpack.read(src.read_bytes())
    result = []
    for name,t,data in entries:
        if name == r'player\mot\w10\w10':
            assert not lmt.anims(data)[SLOT]
            data = planted_motion(data)
        result.append((name,t,data))
    assert result != entries
    dst.parent.mkdir(parents=True,exist_ok=True)
    dst.write_bytes(arcpack.build(result))
    assert arcpack.read(dst.read_bytes())[1] == result

if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('src',type=Path)
    parser.add_argument('dst',type=Path)
    args=parser.parse_args()
    build(args.src,args.dst)
