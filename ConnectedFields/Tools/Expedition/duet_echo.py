"""Instrument an assembled test HUD with a read-only guest-side echo probe."""


_PROBE = r'''
/* Test guest only. No actor, packet, live history or health write. */
static bool duet_guest;
static EchoHistory duet_copy;
static FieldSample duet_source;
static unsigned duet_trials,duet_passes;
static double duet_retry;

static void duet_probe(const EchoHistory *real,uint32_t epoch,FieldSample p,double now,
                       unsigned action,const float native[3],uint32_t hp,bool matched,
                       bool direct,bool owner,double marker_age){
    if(!duet_guest || !trace)return;
    if(duet_copy.epoch && duet_copy.epoch!=epoch){
        echo_clear(&duet_copy);
        duet_trials=duet_passes=0;duet_retry=0.;
    }
    if(duet_copy.started){
        if(real->epoch!=epoch || real->last.serial!=duet_copy.last.serial ||
           real->last.time!=duet_copy.last.time || real->started ||
           real->nearby.serial!=real->last.serial || !(separation(native,p.pos)<200.f)){
            host->log("[echo-shadow] cancel %u epoch %u now %.6f first %u\n",
                      p.serial,epoch,now,duet_copy.last.serial);
            echo_clear(&duet_copy);
            return;
        }
        if(p.serial==duet_copy.last.serial && p.time==duet_copy.last.time)return;
        EchoHistory negative=duet_copy;
        unsigned initial=duet_copy.last.serial;
        double begin=duet_copy.started;
        /* On a real replay the first rejected bridge check consumes the
           prior close match. Do not infer a second close match here. */
        bool withheld=echo_step(&negative,epoch,p,now,action,duet_source.pos,hp,
                                false,false,owner);
        bool result=echo_step(&duet_copy,epoch,p,now,action,duet_source.pos,hp,
                              false,direct,owner);
        host->log("[echo-shadow] finish %u epoch %u tx %.6f now %.6f initial %u begin %.6f source %u hp %u action %u direct %d owner %d marker_age %.6f native %.2f %.2f %.2f target %.2f %.2f %.2f approved %d withheld %d\n",
            p.serial,epoch,p.time,now,initial,begin,duet_source.serial,hp,action,direct,owner,marker_age,
            native[0],native[1],native[2],p.pos[0],p.pos[1],p.pos[2],result,withheld);
        if(result && !withheld)++duet_passes;
        duet_copy.started=0.;
        duet_retry=now+(result?1.:.15);
        return;
    }
    if(duet_passes>=3 || duet_trials>=24 || now<duet_retry || real->epoch!=epoch ||
       real->started || !real->close || !matched || !direct || !owner || hp!=p.health ||
       !real->last.serial || p.serial==real->last.serial || real->count<2 ||
       !(separation(native,p.pos)<60.f) || !(separation(real->last.pos,p.pos)<=12.f) ||
       (action!=22023 && action!=7687 && action!=23303))return;
    for(unsigned i=0;i<real->count;i++){
        FieldSample h=real->old[(real->cursor+ECHO_COUNT-1-i)%ECHO_COUNT];
        double age=p.time-h.time;
        if(age>6.)break;
        float span=separation(h.pos,p.pos);
        if(age<1.25 || h.id!=p.id || h.health!=hp || !(span>=1400.f && span<=2900.f))continue;
        duet_copy=*real;
        bool premature=echo_step(&duet_copy,epoch,p,now,action,h.pos,hp,matched,direct,owner);
        if(!duet_copy.started && !premature)continue;
        ++duet_trials;
        duet_source=h;
        host->log("[echo-shadow] start %u epoch %u tx %.6f now %.6f near %u anchor %u source %u source_tx %.6f hp %u action %u direct %d owner %d marker_age %.6f native %.2f %.2f %.2f target %.2f %.2f %.2f input %.2f %.2f %.2f premature %d\n",
            p.serial,epoch,p.time,now,real->nearby.serial,duet_copy.anchor.serial,h.serial,h.time,
            hp,action,direct,owner,marker_age,native[0],native[1],native[2],p.pos[0],p.pos[1],p.pos[2],
            h.pos[0],h.pos[1],h.pos[2],premature);
        return;
    }
}
'''


def instrument(combat: str) -> str:
    """Return test-only combat.h text after pair_hits.integrate has finished."""
    if 'duet_probe(' in combat or 'static bool echo_step(' not in combat:
        raise ValueError('Expected a fully assembled, uninstrumented echo build')

    def insert(point, addition, *, before=False):
        nonlocal combat
        if combat.count(point)!=1:
            raise ValueError('Missing or ambiguous echo probe location '+point)
        combat=combat.replace(point,addition+point if before else point+addition)

    insert('static EchoHistory echoes;', '\n'+_PROBE)
    insert('    if(!pair_mode||!name)return;', '\n    duet_guest=!strcmp(name,"test-guest");')
    insert('    if(trace)host->log("[replica] %s ready\\n",publisher?"publisher":"follower");',
           '\n    if(trace && duet_guest)host->log("[echo-shadow] ready\\n");')
    call='        echo=echo_step(&echoes,epoch,p,now,action,pos,before,close_match,corroborated,owner_agrees);'
    insert(call, r'''
        duet_probe(&echoes,epoch,p,now,action,pos,before,close_match,corroborated,owner_agrees,marker_age);
''', before=True)
    insert(call, r'''
        if(duet_guest && trace && (echo || echoes.started || (initial>=1400.f && echo_ground(p.pos))))
            host->log("[echo-live] %u epoch %u tx %.6f now %.6f hp %u owner_hp %u action %u matched %d direct %d owner %d marker_age %.6f near %u anchor %u native %.2f %.2f %.2f target %.2f %.2f %.2f armed %d approved %d\n",
                p.serial,epoch,p.time,now,before,p.health,action,close_match,corroborated,owner_agrees,
                marker_age,echoes.nearby.serial,echoes.anchor.serial,pos[0],pos[1],pos[2],
                p.pos[0],p.pos[1],p.pos[2],echoes.started!=0.,echo);
''')
    return combat
