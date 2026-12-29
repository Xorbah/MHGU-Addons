"""Observation-only probe of a ground HP rollback during reacquisition."""

def once(s,a,b):
    if s.count(a)!=1:
        raise ValueError(f'expected one match for {a!r}, found {s.count(a)}')
    return s.replace(a,b)

HELPER=r'''
static CoppiceCheck coppice_read(uint32_t en,uint32_t info,uint32_t epoch,
                     FieldSample p,FieldSample m,unsigned action,LONG version,
                     uint32_t marker,uint32_t before,uint32_t after,bool ground){
    CoppiceCheck c={.p=p,.prior=m,.actor=en,.info=info,.epoch=epoch,.before=before,.after=after,
        .good=follower.good,.bridge=follower.bridge,.paused=follower.paused,.recovering=follower.recovering};
    float other[3];
    if(!ground || !local_page || publisher || !field_link() || !local_quest() ||
       action==GU_TRAVEL || (word(en+0x73e0)&65535u)==GU_TRAVEL ||
       trip.armed || trip.airborne || trip.landed || trip.settling || ledge.epoch ||
       departure.pause || larch.epoch || bound_actor!=en || bound_info!=info || epoch!=bound_epoch ||
       word(en+0x1428)!=info || (word(en+0x7420)&255) || (word(en+0x1054)&255)!=1 ||
       (word(info+0x1b6)&65535u)!=p.id || word(info+0x370)!=after ||
       !guest(en+0x40,c.pos,sizeof c.pos) || !guest(info+0x40,other,sizeof other) ||
       !(separation(c.pos,other)<16.f))return c;
    AcquireSRWLockShared(&receipt_lock);
    Receipt r=latest_receipt;
    double rat=receipt_at;
    ReleaseSRWLockShared(&receipt_lock);
    AcquireSRWLockShared(&track_lock);
    FieldTrack t=latest_track;
    double at=latest_at;
    ReleaseSRWLockShared(&track_lock);
    c.now=seconds();c.marker_age=c.now-at;c.receipt_age=c.now-rat;
    c.seq=r.seq;c.total=r.total;c.amount=r.amount[0];c.marker=t.seq;
    MemoryBarrier();
    c.verified=receipt_valid(&r) && r.epoch==epoch && r.id==p.id &&
        valid_track(&t) && t.seq==marker && t.id==p.id && t.health==p.health &&
        separation(t.pos,p.pos)<=80.f && !(version&1) && version==local_page->version;
    return c;
}
'''

OBSERVE=r'''            if(trace)host->log("[coppice] would-restore %u high %u low %u marker %u receipt %u gap %.2f\n",
                    p.serial,before,p.health,proof.marker,proof.seq,initial);'''

def integrate(source):
    if 'CoppiceCheck' in source:
        raise ValueError('expected one collision probe')
    s=source
    a='static LarchFlight larch;'
    s=once(s,a,a+'\n'+'#include "coppice.h"'+'\nstatic Coppice coppice;')
    a='static void local_follow(uint32_t actors[10]){'
    s=once(s,a,HELPER+a)
    for a in ('static void local_close(void){','if(bound_actor!=en||bound_info!=info){',
              'if(epoch!=bound_epoch){','if(deck==LEDGE_WAIT){',
              'if(permission && (!accepted || !follower.bridge || hp!=before)){',
              'if(move!=TRAVEL_NONE || restore || contact || align || runout || echo){',
              '!(separation(pos,status)<32.f)){','reset:\n    ledge=(LedgeHold){0};',
              'else {hops=(HopWindow){0};follower=(FollowState){0};',
              'if(word(en+0x1428)!=info||(word(en+0x7420)&255)||word(info+0x370)!=before){relock_clear(&relock);'):
        s=once(s,a,a+'coppice_clear(&coppice);')
    head,body=s.split('static void local_follow(uint32_t actors[10]){')
    for anchor in ('if(version&1)return;', 'if(version!=local_page->version)return;'):
        body=once(body,anchor,anchor.replace('return;','{coppice_clear(&coppice);return;}'))
    s=head+'static void local_follow(uint32_t actors[10]){'+body
    a='    if(!live || receipt_age>.9 || now-p.time>.18){'
    s=once(s,a,r'''    if(coppice.high.p.serial && (action==GU_TRAVEL || !ground_agrees ||
       trip.armed || trip.airborne || trip.landed || trip.settling || ledge.epoch ||
       departure.pause || larch.epoch || (word(en+0x73e0)&65535u)==GU_TRAVEL ||
       (word(en+0x7420)&255) || (word(en+0x1054)&255)!=1 ||
       !p.health || !word(info+0x370)))coppice_clear(&coppice);
    if(coppice.cut.p.serial && (coppice.cut.p.health!=p.health ||
       now-coppice.cut.now>2.50 || action==GU_TRAVEL || !live || receipt_age>.50 ||
       departure_marker.health!=p.health))coppice_clear(&coppice);
'''+a+r'''
        if(coppice.cut.p.serial){
            CoppiceCheck paused=coppice_read(en,info,epoch,p,middle,action,version,
                    departure_marker.seq,p.health,p.health,ground_agrees);
            if(coppice_pause(&coppice,paused) && trace)
                host->log("[coppice] pause %u low %u marker %u receipt %u\n",p.serial,p.health,paused.marker,paused.seq);
        }''')
    a='    if(!accepted){\n        if(distinct || follower.paused || !follower.good)'
    s=once(s,a,r'''    if(!accepted){
        if(coppice.pause && distinct){
            CoppiceCheck proof=coppice_read(en,info,epoch,p,middle,action,version,
                    departure_marker.seq,before,before,strong && plain && !permission &&
                    separation(native,pos)<.05f);
            if(!(separation(proof.pos,native)<.05f))proof.verified=false;
            if(coppice_step(&coppice,proof)){
'''+OBSERVE+r'''
            }
        }
        if(distinct || follower.paused || !follower.good)''')
    a='    if(!follower.bridge)commit_pose(en,info,epoch,p,action);'
    s=once(s,a,r'''    if(coppice.pause)coppice_clear(&coppice);
    if(trace && distinct && plain && strong && !permission && !follower.bridge && !hop && !lift &&
       hp==p.health && initial<=100.f){
        CoppiceCheck mark=coppice_read(en,info,epoch,p,middle,action,version,departure_marker.seq,before,hp,true);
        coppice_record(&coppice,mark);
        if(trace && coppice.cut.p.serial==p.serial)
            host->log("[coppice] cut %u high %u low %u marker %u receipt %u\n",p.serial,before,hp,mark.marker,mark.seq);
    }
'''+a)
    return s
