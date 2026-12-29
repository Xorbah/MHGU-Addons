"""Position-only ascent checks for two measured level-613 departures.
The header and integration are a pair. No IO, deployment, or process access.
"""
from hashlib import sha256

BASE='9c19785acd59a788e61155ccc06577a9c37f6585f2f5f0cd739b321c706dcb10'
COMBAT='b7b96d7665e9350cbe8a4c145745851d4e11de0029c19f2f0d42884eb3eafd32'


def _verify(code, expected):
    code=code.replace('\r\n','\n')
    if sha256(code.encode()).hexdigest()!=expected:
        raise ValueError('expected the pinned original Hazel source')
    return code


def _replace(s,old,new):
    if s.count(old)!=1:
        raise ValueError('unexpected Cedar insertion point')
    return s.replace(old,new)


GATE=r'''/* Two observed takeoffs, both starting on the same deck. The gate
   alone never authorizes a move. No landing or HP exception here. */
static unsigned cedar_origin(const float v[3]){
    if(!(fabsf(v[1]-613.01f)<=3.f))return 0;
    if(v[2]>=-695.f && v[2]<=-618.f &&
       fabsf(v[0]-27223.69f+.07435f*(v[2]+625.87f))<=5.f)return 1;
    if(v[0]>=26955.f && v[0]<=27032.f &&
       fabsf(v[2]-374.17f+.06972f*(v[0]-26963.26f))<=5.f)return 2;
    return 0;
}
'''

POLICY=r'''/* Require the local observation to occupy one of the two most recent
   segments of the real flight, including the initial vertical launch.
   Re-check both endpoints against the coherent owner history. */
static bool cedar_segment(const float q[3],const float a[3],const float b[3]){
    float dot=0.f,norm=0.f,closest[3];
    for(unsigned j=0;j<3;j++){
        float d=b[j]-a[j];dot+=(q[j]-a[j])*d;norm+=d*d;
    }
    if(!(norm>0.f))return false;
    float t=fmaxf(0.f,fminf(1.f,dot/norm));
    for(unsigned j=0;j<3;j++)closest[j]=a[j]+(b[j]-a[j])*t;
    return separation(q,closest)<=44.f;
}
static bool cedar_edge(unsigned lane,FieldSample base,FieldSample p,unsigned index){
    if(p.health!=base.health || p.id!=base.id || p.serial!=base.serial+index+1u ||
       index>=10u || !(p.time>base.time && p.time-base.time<=.400))return false;
    /* Deliberately limited to the measured first ten ticks. These
       envelopes reject data. They are never committed as positions. */
    float dx=lane==1?-.66f:-268.085f,dz=lane==1?8.878f:18.690f;
    float dy=386.46f+index*(360.f-3.6f*index);
    return fabsf(p.pos[1]-base.pos[1]-dy)<8.f &&
        fabsf(p.pos[0]-base.pos[0]-dx*index)<(index?7.f:1.f) &&
        fabsf(p.pos[2]-base.pos[2]-dz*index)<(index?5.f:1.f);
}
static int cedar_step(LarchFlight *s,LarchCheck c,const FlightHistory *path,
                      FieldSample p,const float pos[3],uint32_t hp){
    if(!path || !c.epoch || !c.actor || !c.info || !p.serial || p.id>=10000 ||
       !hp || hp>99999 || p.health!=hp || c.action!=GU_TRAVEL || !c.status ||
       !c.matched || !c.seen || !c.marker.seq || c.marker.area!=1 ||
       c.marker.id!=p.id || c.marker.health!=hp ||
       !(p.time>0. && c.now>=p.time && c.now-p.time<=.060 &&
         c.receipt_age>=0. && c.receipt_age<.50 &&
         c.marker_age>=0. && c.marker_age<.165) ||
       path->epoch!=c.epoch || !path->actor || !path->info ||
       !larch_equal(path->path[p.serial%FLIGHT_SAMPLES],p) ||
       !flight_seen(path,c.epoch,p,c.now,c.now-c.marker_age,c.marker.pos))
        return larch_clear(s);
    unsigned lane=cedar_origin(p.pos);
    FieldSample a=s->last.serial?s->last:s->gate;
    if(s->cedar){
        if(s->epoch!=c.epoch || s->actor!=c.actor || s->info!=c.info ||
           s->owner!=path->actor || s->owner_info!=path->info ||
           c.marker.seq<s->marker || s->interrupted ||
           !larch_fresh(a,p) || p.time-a.time<.012 || p.time-a.time>.075 ||
           !(c.now>s->confirmed && c.now-s->confirmed<=.100) ||
           !larch_equal(a,path->path[a.serial%FLIGHT_SAMPLES]))return larch_clear(s);
    }
    if(lane){
        if(s->last.serial || (s->cedar && lane!=s->cedar) ||
           !(separation(pos,p.pos)<=48.f && separation(c.marker.pos,p.pos)<105.f))
            return larch_clear(s);
        if(s->cedar){
            float forward=lane==1?p.pos[2]-a.pos[2]:a.pos[0]-p.pos[0];
            if(!(forward>.3f && forward<27.f))return larch_clear(s);
        }else{
            *s=(LarchFlight){.cedar=lane,.epoch=c.epoch,.actor=c.actor,.info=c.info,
                             .owner=path->actor,.owner_info=path->info,.first=p.time};
        }
        s->gate=p;s->confirmed=c.now;s->marker=c.marker.seq;++s->matches;
        return LARCH_IDLE;
    }
    if(!s->cedar || s->matches<4 || s->gate.time-s->first<.072 ||
       !(fabsf(s->gate.pos[s->cedar==1?2:0]-(s->cedar==1?-625.87f:26963.26f))<9.f))
        return larch_clear(s);
    unsigned index=p.serial-s->gate.serial-1u;
    if(!cedar_edge(s->cedar,s->gate,p,index) ||
       !(p.pos[1]>a.pos[1] && separation(pos,p.pos)<=900.f))return larch_clear(s);
    bool close=cedar_segment(pos,a.pos,p.pos);
    if(!close && index){
        FieldSample prior=path->path[(a.serial-1u)%FLIGHT_SAMPLES];
        bool valid=index==1?larch_equal(prior,s->gate):
             cedar_edge(s->cedar,s->gate,prior,index-2u);
        close=valid && larch_fresh(prior,a) && cedar_segment(pos,prior.pos,a.pos);
    }
    if(!close || separation(pos,p.pos)<=20.f)return larch_clear(s);
    s->last=p;s->confirmed=c.now;s->marker=c.marker.seq;
    return LARCH_AIR;
}

'''


def render(source_text):
    code=_verify(source_text,BASE)
    code=_replace(code,'    bool restored,closed,interrupted;',
                  '    bool restored,closed,interrupted;\n    unsigned cedar;')
    code=_replace(code,'static bool larch_gate(const float v[3]){return larch_source(v)!=NULL;}',
                  GATE+'static bool larch_gate(const float v[3]){return larch_source(v)!=NULL || cedar_origin(v)!=0;}')
    code=_replace(code,'    if(!linked || s->last.serial','    if(s->cedar || !linked || s->last.serial')
    code=_replace(code,'static int larch_step(',POLICY+'static int larch_step(')
    code=_replace(code,'    *ceiling=hp;\n', '''    *ceiling=hp;
    if(s->cedar || (!s->epoch && cedar_origin(p.pos)))
        return cedar_step(s,c,path,p,pos,hp);
''')
    return code


HANDOFF=r'''/* Never create a new follower qualification. Let the unmodified
   ordinary follower consume the exact observation on a scratch state.
   A declined, bridged or HP-changing step cannot receive a full pose. */
static bool cedar_handoff(FollowState *out,const FollowState *current,
                          FieldSample p,double now,uint32_t id,const float pos[3],
                          uint32_t before,bool corroborated){
    if(current->good<3 || current->paused || current->recovering || current->bridge ||
       !larch_fresh(current->previous,p) || current->previous.id!=id ||
       !before || before!=p.health || !(now>=current->matched_at &&
       now-current->matched_at<=.18))return false;
    FollowState trial=*current;
    uint32_t hp=before;
    float native[3]={pos[0],pos[1],pos[2]};
    if(!follow_sample(&trial,p,now,id,native,&hp,corroborated,false) ||
       hp!=before || trial.good<3 || trial.paused || trial.recovering || trial.bridge ||
       trial.matched_at!=now || !larch_equal(trial.previous,p))return false;
    *out=trial;
    return true;
}
'''


def integrate(combat_text):
    code=_verify(combat_text,COMBAT)
    hook='static void local_follow(uint32_t actors[10]){'
    code=_replace(code,hook,HANDOFF+hook)
    code=_replace(code,'    int larch_move=LARCH_IDLE;', '''    int larch_move=LARCH_IDLE;
    bool cedar_commit=false;
    FollowState cedar_accepted={0};''')
    anchor='        larch_move=larch_step(&larch,proof,&trail,p,pos,before,&larch_hp);'
    code=_replace(code,anchor,anchor+'''
        if(larch.cedar && larch_move==LARCH_AIR){
            cedar_commit=owner_agrees && larch_hp==before &&
                cedar_handoff(&cedar_accepted,&follower,p,now,id,pos,before,corroborated);
            if(!cedar_commit)larch_move=larch_clear(&larch);
        }''')
    anchor='''        follower=(FollowState){.previous=p,.paused=true};
        commit_pose(en,info,epoch,p,action);
        if(larch_move>=LARCH_AIR){'''
    code=_replace(code,anchor,'''        follower=cedar_commit?cedar_accepted:(FollowState){.previous=p,.paused=true};
        commit_pose(en,info,epoch,p,action);
        if(cedar_commit && trace)
            host->log("[cedar] ascent %u route %u index %u gap %.2f marker %u hp %u age %.6f\\\\n",
                p.serial,larch.cedar,p.serial-larch.gate.serial-1u,initial,departure_marker.seq,before,now-p.time);
        if(larch_move>=LARCH_AIR){'''.replace('\\\\n','\\n'))
    return code
