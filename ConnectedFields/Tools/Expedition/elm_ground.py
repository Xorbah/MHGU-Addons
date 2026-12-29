"""Transform the pinned Cedar combat source. Copy elm_ground.h alongside it.
The only new persistent evidence is private to this follower. The existing
owner_agrees word uses a separate bit. The shared layout and packets stay put.
"""
from hashlib import sha256

BASE='ee5e9c7483270a989f167bd4814cce832fb97e0e2f337024534dcdea294f3f9d'

SOURCE=r'''    /* Isolated corroboration bit, not an expansion of the other ground
       or flight checks. Older publishers leave the bit clear. */
    if(elm_deck(p.pos) && local_page->action!=GU_TRAVEL){
        uint16_t elm_action;
        if(guest(en+0x73e0,&elm_action,sizeof elm_action) &&
           elm_action==local_page->action && guest(info+0x40,status_pos,sizeof status_pos) &&
           separation(status_pos,p.pos)<=16.f)
            local_page->owner_agrees|=ELM_OWNER_STATUS;
    }
'''

READ=r'''/* Same-process guest only. The sampled page, party point, receipt,
   status block and actor must all still match at the ordinary commit. */
static ElmReading elm_read(uint32_t en,uint32_t info,uint32_t epoch,FieldSample p,
                           unsigned action,LONG version,uint32_t marker,
                           const float expected[3],uint32_t hp){
    uint32_t quest,read;
    uint16_t move;
    float root[3],status[3];
    if(!local_page || publisher || !field_link() || !local_quest() ||
       en!=bound_actor || info!=bound_info || epoch!=bound_epoch ||
       !guest(0x1a8ad90,&quest,sizeof quest) || !quest ||
       !version || (version&1) || version!=local_page->version ||
       !(local_page->owner_agrees&ELM_OWNER_STATUS) || local_page->epoch!=epoch ||
       local_page->action!=action || !larch_equal(local_page->sample,p) ||
       !birch_single(en,info) || !birch_native(en,info,p.id,&read) || read!=hp ||
       !guest(en+0x73e0,&move,sizeof move) || move==GU_TRAVEL ||
       !guest(en+0x40,root,sizeof root) || !guest(info+0x40,status,sizeof status) ||
       !(separation(expected,root)<.05f && separation(root,status)<=16.f))
        return (ElmReading){0};
    AcquireSRWLockShared(&receipt_lock);
    AcquireSRWLockShared(&track_lock);
    Receipt r=latest_receipt;
    FieldTrack t=latest_track;
    double at=latest_at,delivered=receipt_at;
    ReleaseSRWLockShared(&track_lock);
    ReleaseSRWLockShared(&receipt_lock);
    double now=seconds();
    MemoryBarrier();
    if(version!=local_page->version || !receipt_valid(&r) || r.id!=p.id ||
       r.epoch!=epoch || !valid_track(&t) || t.id!=p.id || t.seq!=marker ||
       t.health!=p.health || !elm_deck(p.pos))return (ElmReading){0};
    return (ElmReading){.point=p,.actor=en,.info=info,.quest=quest,.epoch=epoch,
        .marker=t.seq,.seq=r.seq,.total=r.total,.amount=r.amount[0],
        .action=action,.local_action=move,.now=now,.marker_age=now-at,
        .receipt_age=now-delivered,.party={t.pos[0],t.pos[1],t.pos[2]},
        .bound=true,.status=true,.matched=true};
}

'''

PLAN=r'''    /* Decide before ordinary HP reconciliation consumes the stale value.
       A planned repair cannot override an ordinary rejection or a bridge. */
    bool elm_candidate=ready && plain && distinct && !permission && !relock.actor &&
        !departure.pause && !larch.epoch && !follower.bridge && !follower.paused &&
        !follower.recovering && corroborated && elm_deck(p.pos) && p.health>1 &&
        (local_page->owner_agrees&ELM_OWNER_STATUS) && version==local_page->version;
    ElmReading elm_before={0};
    uint32_t elm_witness=0;
    if(elm_candidate && before>p.health && elm_strip(p.pos) && elm_shelf(native)){
        elm_before=elm_read(en,info,epoch,p,action,version,departure_marker.seq,native,before);
        elm_witness=elm_proof(&elm_history,&elm_before,middle,prev,native,before);
    }
'''

CHECK=r'''    bool elm_ordinary=elm_candidate && !hop && !lift && !follower.bridge &&
        !follower.paused && !follower.recovering && follower.good>=3 &&
        follower.matched_at==now && hp==p.health;
    bool elm_commit=false;
    if(elm_witness && elm_ordinary && hp<before && separation(pos,p.pos)>20.f){
        ElmReading verify=elm_read(en,info,epoch,p,action,version,departure_marker.seq,native,before);
        elm_commit=elm_identity(&elm_before,&verify) &&
            elm_before.local_action==verify.local_action && elm_before.marker==verify.marker &&
            elm_before.seq==verify.seq && elm_before.total==verify.total &&
            elm_before.amount==verify.amount && verify.now>=elm_before.now &&
            verify.now-elm_before.now<.010 &&
            elm_proof(&elm_history,&verify,middle,prev,native,before)==elm_witness;
    }
'''

COMMIT=r'''    if(elm_commit && word(info+0x370)==hp && version==local_page->version &&
       word(en+0x1428)==info && !(word(en+0x7420)&255)){
        /* Only replace the ordinary interpolated XYZ with this very sample.
           No new HP write, action change, actor write site or credit path. */
        for(unsigned j=0;j<3;j++)pos[j]=p.pos[j];
        elm_history.consumed=p.serial;
        elm_history.low=(ElmReading){0};
    }else elm_commit=false;
'''

VERIFY=r'''    if(elm_commit){
        if(trace){
            float a[3],b[3];
            bool applied=guest(en+0x40,a,sizeof a) && guest(info+0x40,b,sizeof b) &&
                separation(a,p.pos)<.05f && separation(b,p.pos)<.05f;
            host->log("[elm] sample %u epoch %u witness %u marker %u receipt %u old %.2f %.2f %.2f hp %u current %.2f %.2f %.2f hp %u age %.5f gap %.2f verified %d\n",
                p.serial,epoch,elm_witness,elm_before.marker,elm_before.seq,
                native[0],native[1],native[2],before,p.pos[0],p.pos[1],p.pos[2],hp,
                elm_before.now-p.time,initial,applied);
        }
    }else if(elm_ordinary && hp==before && initial<=120.f){
        const float *committed=initial>FOLLOW_REST?pos:native;
        ElmReading record=elm_read(en,info,epoch,p,action,version,departure_marker.seq,committed,hp);
        elm_record(&elm_history,record,committed);
    }
'''


def render(combat_source):
    code=combat_source.replace('\r\n','\n')
    if sha256(code.encode()).hexdigest()!=BASE:
        raise ValueError('Expected the pinned Cedar combat.h')
    def change(a,b):
        nonlocal code
        if code.count(a)!=1:raise ValueError('Unexpected Cedar source anchor')
        code=code.replace(a,b)
    def before(a,b):
        change(a,b+a)
    def after(a,b):
        change(a,a+b)
    reset='rollback_clear(&history);'
    if code.count(reset)!=10:raise ValueError('Unexpected reset layout')
    code=code.replace(reset,'elm_reset_history();')
    after('#include "cedar_flight.h"\n','''#include "elm_ground.h"
static ElmHistory elm_history;
static void elm_reset_history(void){rollback_clear(&history);elm_clear(&elm_history);}
''')
    after('static void local_close(void){','elm_clear(&elm_history);')
    before('    /* word() uses zero as a read-failure fallback.',SOURCE)
    before('static void local_follow(uint32_t actors[10]){',READ)
    before('    bool accepted=!holding && follow_sample(',PLAN)
    anchor='    if(hp!=before)memcpy((void*)(0x10000000000ull+info+0x370),&hp,sizeof hp);\n'
    before(anchor,CHECK)
    after(anchor,COMMIT)
    before('    if(permission || (!follower.bridge && plain && (relock.actor || before>hp)))',VERIFY)
    return code
