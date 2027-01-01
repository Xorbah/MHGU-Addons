// SPDX-License-Identifier: GPL-3.0-or-later
// Included by multiplayer.h on the verified GU update thread only.
enum { ATTACH_PART=0x5077f0 };
typedef struct {
    uint32_t hunter,base_yaw,joints,part;
    Bow *state;
    float degrees,rotation[4],grip[3],legs[6][16];
    bool fixed,aiming;
} PlantedAim;
static PlantedAim aims[4];
static struct {uint32_t session,shot,yaw;uint64_t sent;} last_aim;
static uint32_t stance_yaw(const Bow *b){
    for(unsigned i=0;i<4;i++){
        const PlantedAim *p=aims+i;
        if(p->aiming && p->hunter && b==p->state && b->actor==p->hunter)return p->base_yaw;
    }
    return b->plant_yaw;
}
static float pivot_step(float angle,uint16_t direction,unsigned strength,float frames){
    // GU left stick polar coordinates: right=0, forward=16384, left=32768.
    if(strength<=24 || strength>127 || !(frames>0 && frames<=8))return angle;
    float axis=-cosf(direction*(6.28318530718f/65536.f))*strength;
    if(fabsf(axis)<=24.f)return angle;
    float amount=(fabsf(axis)-24.f)/103.f;
    float rate=.25f;
#ifdef GB_GUILD_TRIALS
    if(native_map==&pivot_image || native_map==&handling_image || native_map==&force_image)rate=.30f;
#endif
    return fmaxf(-35.f,fminf(35.f,angle+copysignf(amount*frames*rate,axis)));
}
static void pivot_aim(Bow *b,PlantedAim *p,float angle){
    // Absolute from the stake. Integrating the grip itself causes cumulative drift.
    float rad=angle*(3.14159265359f/180.f),s=sinf(rad),c=cosf(rad);
    float dx=p->grip[0]-b->contact[0],dz=p->grip[2]-b->contact[2];
    b->grip[0]=b->contact[0]+dx*c+dz*s;
    b->grip[2]=b->contact[2]+dz*c-dx*s;
    const float *q=p->rotation;
    s=sinf(rad*.5f);c=cosf(rad*.5f);
    b->rotation[0]=c*q[0]+s*q[2];b->rotation[1]=c*q[1]+s*q[3];
    b->rotation[2]=c*q[2]-s*q[0];b->rotation[3]=c*q[3]-s*q[1];
    b->plant_yaw=(uint16_t)(p->base_yaw+(int)lroundf(angle*(65536.f/360.f)));
    p->degrees=angle;
}
static void publish_aim(unsigned slot,Bow *b,uint64_t now){
    PlantedAim *p=aims+slot;
    if(!p->aiming || p->hunter!=b->actor || p->state!=b)return;
    bool final=b->phase==4 && b->launched && b->count!=game.shot;
    if(!final && b->phase!=2 && b->phase!=3)return;
    uint32_t shot=final ? b->count : b->count+1;
    if(last_aim.session==game.session && last_aim.shot==shot && !final &&
       now-last_aim.sent<(last_aim.yaw==b->plant_yaw ? 400u : 50u))return;
    PlantOrigin start={b->anchor[0],b->anchor[2],(uint16_t)p->base_yaw,area_of(b->actor),1};
    ShotMessage m={.magic=SHOT_MAGIC,.quest=game.quest,.session=game.session,.sequence=++game.seq,
        .shot=shot,.slot=slot,.family=word(word(b->actor+0x13c4)+28)>>16,.kind=LINK_AIM,
        .idle=final,.target=6372+(int16_t)(b->plant_yaw-p->base_yaw)};
    memcpy(&m.power,&start,sizeof start);
    if(!message_ok(&m))return;
    send_aux(&m,sizeof m);
    last_aim.session=game.session;last_aim.shot=shot;last_aim.yaw=b->plant_yaw;last_aim.sent=now;
}

// GU can begin a replicated draw while the root is still blending from
// the previous facing. Set the mesh heading before the grip is calculated,
// otherwise the first planted frame shows the old bow until aim arrives.
static void align_plant(Bow *b){
    float half=(uint16_t)b->plant_yaw*(3.14159265359f/65536.f);
    b->rotation[0]=b->rotation[2]=0;
    b->rotation[1]=sinf(half);b->rotation[3]=cosf(half);
}

static void pivot_update(uint32_t h,unsigned slot,bool local,uint64_t now){
    PlantedAim *p=aims+slot;
    Bow *b=bow(slot);
    if(!h || b->actor!=h || !b->phase || b->phase>4 ||
       (word(word(h+0x13c4)+28)&31)!=26){
        p->hunter=0;
        return;
    }
    if(b->phase==4){
        if(b->tick>5)p->hunter=0;
        return;
    }
    if(h!=p->hunter || p->state!=b || b->phase==1)
        *p=(PlantedAim){.hunter=h,.state=b,.base_yaw=b->plant_yaw,.part=word(h+0x23a0)};
    if(!local && b->phase==1)align_plant(b);
    if(b->phase==1 || !b->grip_set || !p->fixed)return;
    if(!p->aiming){
        p->aiming=true;
        memcpy(p->rotation,b->rotation,sizeof p->rotation);
        memcpy(p->grip,b->grip,sizeof p->grip);
    }
    float dt;
    if(!guest(h+28,&dt,4))return;
    if(local){
        float angle=pivot_step(p->degrees,(uint16_t)word(h+0x140c),word(h+0x1410)&65535,dt);
        if(angle!=p->degrees)pivot_aim(b,p,angle);
        return;
    }
    Source *s=sources+slot;
    PlantOrigin start={b->anchor[0],b->anchor[2],(uint16_t)p->base_yaw,area_of(h),1};
    if(!recent(s,now) || s->actor!=h || s->quest!=game.quest || s->aim.shot<=s->cursor ||
       s->aim.shot!=s->before_draw+1 || now<s->aim.received || now-s->aim.received>1500 ||
       !close_plant(start,s->aim.origin))return;
    float goal=s->aim.turn*(360.f/65536.f);
    // Interpolate network samples in simulation time, snapping the last fraction
    // on release. Never feed another hunter's local stick into this draw.
    float step=fminf(8.f,fmaxf(0.f,dt))*.36f;
    float angle=s->aim.final ? goal : p->degrees+fmaxf(-step,fminf(step,goal-p->degrees));
    // A replicated root quaternion can lag behind the planting heading. Use
    // the original mesh orientation for grip rotation, the stake yaw for fire.
    const float *q=p->rotation;
    float mesh=atan2f(2*(q[0]*q[2]+q[3]*q[1]),1-2*(q[0]*q[0]+q[1]*q[1]))*57.29577951f;
    float correction=remainderf(p->base_yaw*(360.f/65536.f)-mesh,360.f);
    pivot_aim(b,p,angle+correction);
    p->degrees=angle;
    b->plant_yaw=(uint16_t)(p->base_yaw+(int)lroundf(angle*(65536.f/360.f)));
}

// GU recalculates the donor skeleton before the hand attachment. Preserve
// both complete chains (14-16 and 17-19). Slot 13 is unused on this rig.
static void pivot_attachment(Cpu *c){
    uint32_t part=c->r[0];
    PlantedAim *p=NULL;
    for(unsigned i=0;i<4;i++)
        if(aims[i].hunter && aims[i].part==part){p=aims+i;break;}
    if(!p){next_handler(c,ATTACH_PART);return;}
    uint32_t h=p->hunter;
    Bow *b=p->state;
    uint8_t id[6];
    uint32_t j=0;
    if(h && part==p->part && b->actor==h && word(h+0x23a0)==part && b->phase>=2 &&
       (b->phase<4 || (b->phase==4 && b->tick<=5)) && word(part+48)==h){
        uint32_t map=word(h+0x498);
        j=word(h+0x494);
        if(!j || !map || !guest(map+14,id,sizeof id) || memchr(id,255,sizeof id)){
            p->hunter=0;
            j=0;
        }else if(!p->fixed || j!=p->joints){
            p->joints=j;
            p->fixed=false;
            for(int i=0;i<6;i++){
                if(!guest(j+160*id[i]+16,p->legs[i],64)){
                    p->hunter=0;
                    j=0;
                    goto done;
                }
            }
            p->fixed=true;
        }else{
            for(int i=0;i<6;i++)
                memcpy((void*)(uintptr_t)(0x10000000000ull+j+160*id[i]+16),p->legs[i],64);
        }
    }
done:
    next_handler(c,ATTACH_PART);
    // Only the opt-in lab trace reads the finished pose. External sampling
    // can see temporary matrices between the animation and the attachment.
    if(trace && j && b->grip_set && b->actor==h){
        float left[3],right[3],m[16],tip[3];
        uint32_t w=word(part+0x494);
        if(!w || !guest(w+16,m,sizeof m) || !guest(j+160*id[2]+64,left,12) ||
           !guest(j+160*id[5]+64,right,12))return;
        for(int k=0;k<3;k++)tip[k]=m[12+k]-108.38641f*m[4+k]+8*m[8+k];
        if(p-aims!=game.me && active()){
            host->log("[gb-observer] slot=%u phase=%u tick=%u count=%u base=%u yaw=%u bow=%.4f\n",
                      (unsigned)(p-aims),b->phase,b->tick,b->count,p->base_yaw,b->plant_yaw,
                      atan2f(m[4],m[6])*57.29577951f);
            return;
        }
        host->log("[gb-pose] %u %u %u %u %u %.5f %.5f %.5f %.5f %.5f %.5f %.6f %.6f %.6f %.6f %.6f %.6f\n",
                  b->phase,b->tick,b->count,b->launched,b->plant_yaw,
                  left[0],left[1],left[2],right[0],right[1],right[2],
                  tip[0],tip[1],tip[2],b->contact[0],b->contact[1],b->contact[2]);
    }
}
