"""Add external trace identities to the paired 0.22.2 HUD source.

No packet fields, timers, damage values, targets or renderer decisions change.
Apply last, after other combat.h edits. No file I/O is performed by integrate().
"""

_TRACE = r"""
/* Trace metadata lives beside the number ring, never in a packet or Number.
   All kind strings passed to queue_number are string literals. */
typedef struct {
    uint64_t key;
    const char *kind;
    unsigned flags;
    bool remote;
} AlderLabel;
enum { ALDER_SUBMIT=1, ALDER_EXPIRE=2, ALDER_OUTSIDE=4, ALDER_PROJECTION=8, ALDER_CAMERA=16 };
static AlderLabel alder_slots[MAX_HITS];

static inline uint64_t alder_key(uint32_t epoch,uint32_t seq){
    return epoch && seq ? ((uint64_t)epoch<<32)|seq : 0;
}
static void alder_trace(AlderLabel a,const Number *n,const char *event,float age){
    if(!a.key)return;
    host->log("[alder-label] %s role %s epoch %u seq %u target %08x kind %s amount %d tone %d age %.6f submitted %u offscreen %u projection %u no_camera %u\n",
        event,a.remote?"guest":"owner",(unsigned)(a.key>>32),(unsigned)a.key,(unsigned)n->target,
        a.kind,n->amount,n->tone,age,!!(a.flags&ALDER_SUBMIT)?1u:0u,!!(a.flags&ALDER_OUTSIDE)?1u:0u,
        !!(a.flags&ALDER_PROJECTION)?1u:0u,!!(a.flags&ALDER_CAMERA)?1u:0u);
}
/* Claim one observation only while the same queue slot is still present.
   Never log while holding combat_lock. A replaced slot or game exit has no
   inferred expiry. A submit means a recorded draw command, not presentation. */
static void alder_observe(unsigned slot,AlderLabel seen,const Number *n,unsigned flag,float age){
    if(!seen.key || (seen.flags&(flag|ALDER_EXPIRE)))return;
    bool changed=false;
    AcquireSRWLockExclusive(&combat_lock);
    AlderLabel *live=&alder_slots[slot];
    if(live->key==seen.key && live->remote==seen.remote && !(live->flags&(flag|ALDER_EXPIRE)) &&
       numbers[slot].target==n->target && numbers[slot].start==n->start){
        live->flags|=flag;
        seen=*live;
        changed=true;
    }
    ReleaseSRWLockExclusive(&combat_lock);
    if(changed && (flag==ALDER_SUBMIT || flag==ALDER_EXPIRE))
        alder_trace(seen,n,flag==ALDER_SUBMIT?"submit":"expire",age);
}
"""


def _one(text: str, old: str, new: str) -> str:
    if text.count(old) != 1:
        raise ValueError(f"Expected one 0.22.2 anchor: {old[:72]!r}")
    return text.replace(old, new, 1)


def _render(text: str) -> str:
    sig = 'static void draw_numbers(VkCommandBuffer cmd,float w,float h,float scale){'
    if text.count(sig) != 1:
        raise ValueError("Unexpected draw_numbers signature")
    start = text.index(sig)
    end = text.index('\n}', start) + 2
    head, text, tail = text[:start], text[start:end], text[end:]
    # Same immutable draw snapshot when trace is off. The optional sidecar is
    # read under the same lock so ring replacement cannot relabel an old draw.
    text = _one(text, '    Number list[MAX_HITS];',
                '    Number list[MAX_HITS];\n    AlderLabel seen[MAX_HITS];\n    const bool inspect=trace;')
    text = _one(text, '    memcpy(list,numbers,sizeof list);',
                '    memcpy(list,numbers,sizeof list);\n    if(inspect)memcpy(seen,alder_slots,sizeof seen);')
    text = _one(text, '        if(!n->amount||t<0||t>.93f||!on_screen(&cam,n->pos,&x,&y))continue;',
                '''        if(!n->amount||t<0)continue;
        if(inspect)x=y=.5f;
        if(t>.93f||!on_screen(&cam,n->pos,&x,&y)){
            if(inspect){
                unsigned why=t>.93f?ALDER_EXPIRE:!cam.camera?ALDER_CAMERA:
                    (x<0.f||x>1.f||y<0.f||y>1.f)?ALDER_OUTSIDE:ALDER_PROJECTION;
                alder_observe((unsigned)i,seen[i],n,why,t);
            }
            continue;
        }''')
    text = _one(text, '        fnCmdDraw(cmd,6,1,0,0);',
                '        fnCmdDraw(cmd,6,1,0,0);\n        if(inspect)alder_observe((unsigned)i,seen[i],n,ALDER_SUBMIT,t);')
    return head + text + tail


def integrate(combat: str) -> str:
    """Return modified source or fail on absent, duplicate or unsupported anchors."""
    if '[alder-label]' in combat or 'alder_slots' in combat:
        raise ValueError('Label trace already integrated')
    if combat.count('queue_number(') != 5 or combat.count('send_number(') != 3:
        raise ValueError('Unexpected damage call graph')
    proto = 'static void queue_number(Number n,const char *kind)'
    revised = 'static void queue_number(Number n,const char *kind,uint64_t key,bool remote)'
    combat = _one(combat, proto+';', _TRACE + '\n' + revised+';')
    combat = _one(combat, proto+'{', revised+'{')
    combat = _one(combat,
        '''static void send_number(Number n,uint16_t id,const char *kind,const float center[3]){
    if(!thicket_publication_allowed())return;''',
        '''static uint64_t send_number(Number n,uint16_t id,const char *kind,const float center[3]){
    if(!thicket_publication_allowed())return 0;''')
    sent = r'    if(trace)host->log("[field-%s] sent %u amount %u\n",v.tone==3?"loss":"hit",v.seq,v.amount);'
    combat = _one(combat, sent, sent+'\n    return trace?alder_key(epoch,sequence):0;')
    combat = _one(combat,
        '''    send_number(n,(uint16_t)id,"unassigned",center);
    if(show_damage)queue_number(n,"unassigned");''',
        '''    uint64_t key=send_number(n,(uint16_t)id,"unassigned",center);
    if(show_damage)queue_number(n,"unassigned",key,false);''')
    combat = _one(combat,
        '''    if(confirmed){record_number(n,status,id);send_number(n,(uint16_t)id,kind,center);}
    if(show_damage)queue_number(n,kind);''',
        '''    uint64_t key=0;
    if(confirmed){record_number(n,status,id);key=send_number(n,(uint16_t)id,kind,center);}
    if(show_damage)queue_number(n,kind,key,false);''')
    combat = _one(combat, '            queue_number(n,v->tone==3?"unassigned":"confirmed");',
        '''            const char *label_kind=v->tone==3?"unassigned":"confirmed";
            uint64_t key=trace?alder_key(v->epoch,v->seq):0;
            queue_number(n,label_kind,key,true);''')
    received = r'            if(trace)host->log("[field-%s] received %u amount %u\n",v->tone==3?"loss":"hit",v->seq,v->amount);'
    combat = _one(combat, received, received+'''
            if(trace && key)alder_trace((AlderLabel){key,label_kind,0,true},&n,"queued",-1.f);''')
    combat = _one(combat, '    numbers[next_hit++%MAX_HITS]=n;',
        '''    unsigned slot=next_hit++%MAX_HITS;
    numbers[slot]=n;
    if(trace)alder_slots[slot]=(AlderLabel){key,kind,0,remote};''')
    line = '          kind,amount,en,n.pos[0],n.pos[1],n.pos[2],sx,sy,cam.camera,tone);'
    combat = _one(combat, line, line+'''
        if(key && !remote)alder_trace((AlderLabel){key,kind,0,false},&n,"queued",-1.f);''')
    return _render(combat)
