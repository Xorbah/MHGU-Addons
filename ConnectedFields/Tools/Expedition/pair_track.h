/* One large target in the paired night quest. Track the owner on the map
   even when GU defers a guest's actor update. Never edit a remote actor. */
enum { FIELD_TRACK_TAG=0x054448cf };
typedef struct {
    uint32_t tag,seq,health;
    uint16_t id;
    uint8_t area,reserved;
    float pos[3];
} FieldTrack;
static SRWLOCK track_lock=SRWLOCK_INIT;
static FieldTrack latest_track;
static double latest_at;

static bool valid_track(const FieldTrack *p){
    if(p->tag!=FIELD_TRACK_TAG||!p->seq||p->id>=10000||p->area!=1||p->reserved||p->health>99999)return false;
    for(int i=0;i<3;i++)if(!(fabsf(p->pos[i])<150000.f))return false;
    return true;
}
static void receive_track(const void *data,uint32_t len){
    if(!pair_mode||!clock_rate||len!=sizeof(FieldTrack))return;
    FieldTrack p;
    memcpy(&p,data,sizeof p);
    if(!valid_track(&p))return;
    double now=seconds();
    AcquireSRWLockExclusive(&track_lock);
    if(now-latest_at>1. || latest_track.id!=p.id || (int32_t)(p.seq-latest_track.seq)>0){
        latest_track=p;latest_at=now;
    }
    ReleaseSRWLockExclusive(&track_lock);
}
static void share_track(uint32_t en,uint32_t info){
    static double last;
    static uint32_t sequence,hp;
    if(!clock_rate||!field_link()||word(en+0x1428)!=info||(word(en+0x1054)&255)!=1||
       !(word(en+0x7420)&255))return;
    double now=seconds();
    uint32_t health=word(info+0x370);
    if(now-last<.10 && health==hp)return;
    FieldTrack p={.tag=FIELD_TRACK_TAG,.seq=++sequence,.id=(uint16_t)word(info+0x1b6),.health=health,.area=1};
    if(!guest(en+0x40,p.pos,sizeof p.pos)||!valid_track(&p))return;
    last=now;hp=health;
    transmit(&p,sizeof p);
    if(trace)host->log("[field-track] sent %u hp %u pos %.0f %.0f %.0f\n",p.seq,hp,p.pos[0],p.pos[1],p.pos[2]);
}
static FieldTrack track_marker(uint32_t en,uint32_t info,float *marker){
    if(!clock_rate||!field_link()||(word(en+0x7420)&255))return (FieldTrack){0};
    AcquireSRWLockShared(&track_lock);
    FieldTrack p=latest_track;
    double at=latest_at;
    ReleaseSRWLockShared(&track_lock);
    double age=seconds()-at;
    if(age<0 || age>.60 || p.tag!=FIELD_TRACK_TAG || p.id!=(word(info+0x1b6)&65535))return (FieldTrack){0};
    if(trace){
        static uint32_t shown;
        if(shown!=p.seq){
            shown=p.seq;
            host->log("[field-track] used %u hp %u pos %.0f %.0f %.0f native %u %.0f %.0f %.0f\n",
               p.seq,p.health,p.pos[0],p.pos[1],p.pos[2],word(info+0x370),marker[0],marker[1],marker[2]);
        }
    }
    if(!p.health)marker[0]=-500000.f;
    else memcpy(marker,p.pos,sizeof p.pos);
    return p;
}
