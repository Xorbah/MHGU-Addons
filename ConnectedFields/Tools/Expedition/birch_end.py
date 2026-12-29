"""Transform an assembled paired Alder combat.h. No file or game access."""


def _once(source, old, new):
    if source.count(old) != 1:
        raise ValueError(f'Unexpected terminal observer anchor {old!r}')
    return source.replace(old, new)


_DECL = r'''
#include "birch_end.h"
static SRWLOCK birch_delivery_lock=SRWLOCK_INIT;
static BirchDelivered birch_delivered;
'''

_HIT = r'''
            /* Record only a delivered number for the unique matched actor.
               This never enqueues, withholds or re-colors a hit. */
            AcquireSRWLockExclusive(&birch_delivery_lock);
            birch_delivered=(BirchDelivered){en,info,v->id,v->epoch,v->seq,
                                            v->amount,v->tone,batch[i].at};
            ReleaseSRWLockExclusive(&birch_delivery_lock);'''

_OWNER = r'''    /* word() uses zero as a read-failure fallback. Only a separately
       successful native read can certify a zero for gauge rendering.
       This bit is local shared-page metadata, never an auxiliary packet. */
    if(!p.health){
        uint32_t native_hp;
        uint16_t native_id;
        uint8_t owns,area;
        if(word(en+0x1428)==info && guest(en+0x7420,&owns,sizeof owns) && owns &&
           guest(en+0x1054,&area,sizeof area) && area==1 &&
           guest(info+0x1b6,&native_id,sizeof native_id) && native_id==p.id &&
           guest(info+0x370,&native_hp,sizeof native_hp) && !native_hp &&
           word(en+0x1428)==info)local_page->owner_agrees|=0x10000u;
    }
'''

_RENDER = r'''
/* Render-thread state. Both chart() and draw_effects() run in present().
   A draw after the chart stops enumerating dead actors can still observe a
   real native zero. Failed guest reads never stand in for zero. */
typedef struct {
    uint32_t actor,info,seq;
    uint64_t frame;
    bool hidden;
} BirchEndChart;
static BirchEndChart birch_end_chart;
static BirchEnd birch_end;
static BirchReading birch_pass;
static LONG birch_version;
static void birch_forget(void){
    birch_end=(BirchEnd){0};birch_pass=(BirchReading){0};birch_end_chart=(BirchEndChart){0};
}
static bool birch_native(uint32_t en,uint32_t info,uint32_t id,uint32_t *hp){
    uint8_t owner,area;
    uint16_t target;
    return en && info && id<10000 && word(en+0x1428)==info &&
           guest(en+0x7420,&owner,sizeof owner) && !owner &&
           guest(en+0x1054,&area,sizeof area) && area==1 &&
           guest(info+0x1b6,&target,sizeof target) && target==id &&
           guest(info+0x370,hp,sizeof *hp) && word(en+0x1428)==info;
}
static bool birch_single(uint32_t en,uint32_t info){
    uint32_t manager=word(0x1a51fe0),actors[10];
    if(!manager || !guest(manager+0x1c,actors,sizeof actors))return false;
    unsigned count=0;
    for(unsigned i=0;i<10;i++){
        uint32_t a=actors[i],ref;
        uint16_t id;
        if(!a)continue;
        if(!guest(a+0x1428,&ref,sizeof ref))return false;
        if(!ref)continue;
        if(!guest(ref+0x1b6,&id,sizeof id))return false;
        if(id>=10000)continue;
        if(a!=en || ref!=info || ++count>1)return false;
    }
    return count==1;
}
static void birch_observe(void){
    birch_pass=(BirchReading){0};
    BirchEndChart c=birch_end_chart;
    birch_end_chart=(BirchEndChart){0};
    BirchReading a=birch_end.prior;
    if(!c.actor && !a.actor)return;
    if(!local_page || publisher || !clock_rate || !frame || !field_link() || !local_quest()){
        birch_forget();return;
    }
    LONG version=local_page->version;
    if(!version || (version&1))return;
    MemoryBarrier();
    uint32_t epoch=local_page->epoch;
    FieldSample p=local_page->sample;
    bool explicit_zero=(local_page->owner_agrees&0x10000u)!=0;
    MemoryBarrier();
    if(version!=local_page->version)return;
    uint32_t en=c.actor?c.actor:a.actor,info=c.actor?c.info:a.info,hp;
    if(!birch_native(en,info,p.id,&hp) || !birch_single(en,info)){
        if(trace && a.actor)host->log("[birch-end] unbound %llu epoch %u\n",
                                     (unsigned long long)*frame,epoch);
        birch_forget();return;
    }
    AcquireSRWLockShared(&track_lock);
    FieldTrack m=latest_track;
    double marked=latest_at;
    ReleaseSRWLockShared(&track_lock);
    AcquireSRWLockShared(&receipt_lock);
    Receipt r=latest_receipt;
    double rat=receipt_at;
    ReleaseSRWLockShared(&receipt_lock);
    AcquireSRWLockShared(&birch_delivery_lock);
    BirchDelivered delivery=birch_delivered;
    ReleaseSRWLockShared(&birch_delivery_lock);
    bool chart=c.frame==*frame && c.actor==en && c.info==info && c.seq==m.seq;
    /* The local owner page and the independently received marker must
       agree now. Keep the observed guest value separate from both. */
    BirchReading v={
        .actor=en,.info=info,.id=p.id,.epoch=epoch,.serial=p.serial,.marker=m.seq,
        .receipt=r.seq,.local_hp=hp,.owner_hp=p.health,.marker_hp=m.health,.newest=r.amount[0],
        .now=seconds(),.published=p.time,.marked=marked,.received=rat,
        .frame=*frame,.chart=chart,.hidden=chart && c.hidden,.unique=true,
        .matched=receipt_valid(&r) && epoch && r.epoch==epoch && r.id==p.id &&
                 valid_track(&m) && m.id==p.id && separation(m.pos,p.pos)<=32.f &&
                 version==local_page->version,
        .explicit_zero=explicit_zero,.hit=delivery
    };
    unsigned decision=birch_end_step(&birch_end,v);
    if(decision&BIRCH_GAUGE){birch_pass=v;birch_version=version;}
    if(trace && (decision || (!a.actor && birch_end.prior.actor)))
        host->log("[birch-end] %s frame %llu now %.6f epoch %u actor %u info %u id %u owner %u hp %u at %.6f marker %u hp %u at %.6f receipt %u at %.6f hit %u amount %u at %.6f native %u chart %d hidden %d matched %d explicit %d eligible %d\n",
            (decision&BIRCH_NATIVE)?"native-zero":(decision&BIRCH_LOST)?"lost":
            (decision&BIRCH_WAIT)?"pending":"watch",
            (unsigned long long)v.frame,v.now,v.epoch,en,info,v.id,v.serial,v.owner_hp,
            v.published,v.marker,v.marker_hp,v.marked,v.receipt,v.received,v.hit.seq,
            v.hit.amount,v.hit.at,v.local_hp,v.chart,v.hidden,v.matched,
            explicit_zero,!!(decision&BIRCH_GAUGE));
}
static bool birch_stale_gauge(uint32_t en,uint32_t info,uint32_t id){
    BirchReading v=birch_pass;
    if(!v.frame || v.frame!=*frame || en!=v.actor || info!=v.info || id!=v.id ||
       !local_page || publisher || !field_link() || !local_quest())return false;
    uint32_t hp;
    if(!birch_native(en,info,id,&hp) || hp!=1 || !birch_single(en,info))return false;
    AcquireSRWLockShared(&track_lock);
    bool same=latest_track.seq==v.marker && latest_track.id==id && latest_at==v.marked &&
              !latest_track.health && valid_track(&latest_track);
    ReleaseSRWLockShared(&track_lock);
    AcquireSRWLockShared(&receipt_lock);
    same=same && latest_receipt.epoch==v.epoch && latest_receipt.id==id &&
         latest_receipt.seq==v.receipt && receipt_at==v.received;
    ReleaseSRWLockShared(&receipt_lock);
    AcquireSRWLockShared(&birch_delivery_lock);
    same=same && birch_delivered.epoch==v.hit.epoch && birch_delivered.seq==v.hit.seq &&
         birch_delivered.at==v.hit.at;
    ReleaseSRWLockShared(&birch_delivery_lock);
    double draw=seconds();
    if(!(same && draw>=v.now && draw-v.now<=.016 && draw-v.published<=.100 &&
         draw-v.marked<=.160 && draw-v.received<=.350 && draw-v.hit.at<=.180))return false;
    MemoryBarrier();
    return local_page->version==birch_version;
}
'''
_CAPTURE = r'''    if(!publisher && frame && hp && hp<=BIRCH_WATCH_HP && packet.seq)
        birch_end_chart=(BirchEndChart){en,info,packet.seq,*frame,marker[0]<-100000.f};
'''
_GAUGE = r'''        if(!owner && birch_stale_gauge(en,info,sample.id)){
            if(trace)host->log("[birch-end] skipped-gauge frame %llu id %u effect %d hit %u marker %u\n",
                (unsigned long long)*frame,sample.id,i,birch_pass.hit.seq,birch_pass.marker);
            continue;
        }
        if(trace && !owner && birch_end.first_zero)
            host->log("[birch-end] submitted-gauge frame %llu id %u effect %d\n",
                      (unsigned long long)*frame,sample.id,i);
'''


def integrate(source: str) -> str:
    """Return assembled combat.h. Copy birch_end.h next to the generated file."""
    if 'birch_end.h' in source:
        raise ValueError('Birch terminal observer already installed')
    code=source
    for anchor,new in [
        ('static ReceiptCursor cursor;',_DECL),
        ('            mark_shown(&cursor,v->epoch,v->seq,v->amount);',_HIT),
        ('static ChartPose chart_pose;',_RENDER),
        ('static void draw_numbers(VkCommandBuffer cmd,float w,float h,float scale){',
         '\n    birch_observe();'),
    ]:
        code=_once(code,anchor,anchor+new)
    for anchor,new in [
        ('    flight_note(&local_page->trail,epoch,en,info,p,local_page->action);',_OWNER),
        ('    if(trace){\n        static uint64_t shown;\n        if(shown!=*frame){',_CAPTURE),
        ('        Params p={.rect={(margin+140*scale)/w,',_GAUGE),
    ]:
        code=_once(code,anchor,new+anchor)
    return code
