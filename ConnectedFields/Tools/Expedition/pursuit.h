/* Daylight expedition. Guide only the owning game's running action.
   Pursuit can turn and align laterally. Combat actions remain native. */
typedef struct { float x,y,z; } Foot;
enum { TRACE_SIZE=256 };
typedef struct { Foot marks[TRACE_SIZE]; unsigned used,head; uint32_t player; } Footpath;
static Footpath steps[4];
static float distance2(Foot a,Foot b){
    float x=a.x-b.x,y=a.y-b.y,z=a.z-b.z;
    return x*x+y*y+z*z;
}
static Foot previous_step(const Footpath *s,unsigned back){
    return s->marks[(s->head-1-back)&(TRACE_SIZE-1)];
}
static void mark_step(Footpath *s,uint32_t player,Foot p){
    if(s->player!=player){s->player=player;s->used=0;}
    if(!player)return;
    if(s->used){
        float d=distance2(p,previous_step(s,0));
        if(d<125.f*125.f)return;
        if(d>650.f*650.f)s->used=0;
    }
    s->marks[s->head++&(TRACE_SIZE-1)]=p;
    if(s->used<TRACE_SIZE)s->used++;
}
/* Ignore camp, the wrong cliff height and unrelated native clearings.
   Pull a breadcrumb towards the middle, leaving room for a larger body. */
static int on_trail(Foot p,Foot *center){
    float best=1e30f;
    int edge=-1;
    for(unsigned i=0;i<sizeof paths/sizeof *paths;i++){
        if(paths[i].from==0)continue;
        float x=p.x-paths[i].x,z=p.z-paths[i].z;
        float t=(x*paths[i].dx+z*paths[i].dz)*paths[i].invLength2;
        t=t<0.f?0.f:t>1.f?1.f:t;
        Foot projected={paths[i].x+t*paths[i].dx,paths[i].y+t*paths[i].dy,paths[i].z+t*paths[i].dz};
        float d=distance2(p,projected);
        if(d<best && d<paths[i].radius2*1.35f && fabsf(p.y-projected.y)<480.f){
            best=d;*center=projected;edge=(int)i;
        }
    }
    return edge;
}
static bool pursuit_goal(const Footpath *s,Foot actor,Foot *aim){
    if(s->used<6)return false;
    Foot middle={0};
    int lane=on_trail(actor,&middle);
    if(lane<0)return false;
    /* Use the most recent continuous pass. A return walk reverses the order
       naturally. Never search across a cart, transfer or a missing player. */
    float nearest=960.f*960.f;
    unsigned entry=0;
    for(unsigned j=0;j<s->used;j++){
        float d=distance2(previous_step(s,j),actor);
        if(d<nearest){nearest=d;entry=j;}
    }
    if(entry<4)return false;
    Foot p=previous_step(s,entry-4),c={0};
    int to=on_trail(p,&c);
    if(to>=0){
        if(paths[lane].from!=paths[to].from || paths[lane].to!=paths[to].to)return false;
        if(paths[lane].from==10 && paths[lane].to==3 && to<lane)return false;
        p.x=.82f*c.x+.18f*p.x;
        p.z=.82f*c.z+.18f*p.z;
    }
    if(fabsf(p.y-actor.y)>540.f || distance2(p,actor)>1390.f*1390.f)return false;
    *aim=p;
    return true;
}
static void record_hunters(void){
    uint32_t sp=word(0x1a85b58);
    for(int i=0;i<4;i++){
        uint32_t pl=sp?word(sp+0x1c+i*4):0;
        Foot p={0};
        if(!pl || (word(pl+0x1054)&255)!=1 || !(word(pl+0x13d4)>>16) ||
           !guest(pl+0x40,&p,sizeof p) || !isfinite(p.x+p.y+p.z) || region(p.x,p.y,p.z)==0)pl=0;
        mark_step(steps+i,pl,p);
    }
}
/* Guide the body toward the entry before it gets behind a rail. Only
   lateral displacement is permitted. The game controls forward speed,
   jumping, gravity, collision, attacking, flinching and target changes. */
/* A body already on the outside of a two-sided wall gets pushed back out
   by native collision every frame. A short sideways step can never cross
   that wall. Re-enter only on a measured forward pass of the same trail.
   The root's distance along the trail, height, action and speed stay intact. */
static float rail_correction(int i,Foot p,float side,float width,
                             const Footpath *s,unsigned match){
    float offset=fabsf(side);
    if(offset<width+48.f || offset>width+305.f || match+3>=s->used)return 0.f;
    if(paths[i].from==0 || (paths[i].from==10 && paths[i].to==3))return 0.f;
    float inv=sqrtf(paths[i].invLength2);
    float ux=paths[i].dx*inv,uz=paths[i].dz*inv;
    float along=(p.x-paths[i].x)*ux+(p.z-paths[i].z)*uz;
    if(along< -50.f || along>1.f/inv+50.f)return 0.f;
    float y=paths[i].y+along*inv*paths[i].dy;
    if(fabsf(y-p.y)>295.f)return 0.f;
    Foot front=previous_step(s,match-4),back=previous_step(s,match+3),c;
    int past=on_trail(back,&c),ahead=on_trail(front,&c);
    if(past<0 || ahead<0 || paths[past].from!=paths[i].from ||
       paths[past].to!=paths[i].to || paths[ahead].from!=paths[i].from ||
       paths[ahead].to!=paths[i].to)return 0.f;
    float a=(front.x-p.x)*ux+(front.z-p.z)*uz;
    float b=(back.x-p.x)*ux+(back.z-p.z)*uz;
    if(a*b>=0.f || fabsf(a-b)<430.f)return 0.f;
    return copysignf(offset-(width-236.f),side);
}
static void align_runner(uint32_t en,uint32_t info,Foot *actor,const Footpath *s){
    if(s->used<6)return;
    float best=1200.f*1200.f;
    unsigned match=0;
    for(unsigned j=0;j<s->used;j++){
        float d=distance2(previous_step(s,j),*actor);
        if(d<best){match=j;best=d;}
    }
    if(match<5)return;
    Foot c,lead=previous_step(s,match-5);
    int i=on_trail(lead,&c);
    if(i<0 || fabsf(actor->y-c.y)>480.f)return;
    Foot b;
    int lane=on_trail(*actor,&b);
    if(lane>=0){
        if(paths[lane].from!=paths[i].from || paths[lane].to!=paths[i].to)return;
        if(paths[lane].from==10 && paths[lane].to==3 && i<lane)return;
        i=lane;
    }
    float inv=sqrtf(paths[i].invLength2);
    float nx=-paths[i].dz*inv,nz=paths[i].dx*inv;
    float side=(actor->x-paths[i].x)*nx+(actor->z-paths[i].z)*nz;
    float width=sqrtf(paths[i].radius2)-160.f;
    float extra=fabsf(side)-.42f*width;
    if(extra<=0 || fabsf(side)>width+630.f)return;
    float shift=copysignf(fminf(24.f,extra*.28f),side);
    float recovery=rail_correction(i,*actor,side,width,s,match);
    if(recovery!=0.f){
        shift=recovery;
        if(trace)host->log("[rejoin] %llu trail %d-%d offset %.0f shift %.0f\n",
            (unsigned long long)*frame,paths[i].from,paths[i].to,side,shift);
    }
    actor->x-=nx*shift;actor->z-=nz*shift;
    uint32_t base[2]={info,en};
    for(int j=0;j<2;j++){
        memcpy((void*)(0x10000000000ull+base[j]+0x40),&actor->x,4);
        memcpy((void*)(0x10000000000ull+base[j]+0x48),&actor->z,4);
    }
    static unsigned hits;
    if(trace && hits++%12==0)host->log("[shoulder] %llu trail %d-%d side %.0f shift %.1f\n",
        (unsigned long long)*frame,paths[i].from,paths[i].to,side,shift);
}
static void guide_turn(uint32_t en,uint32_t info){
    if((word(en+0x7420)&255)!=1 || (word(en+0x1054)&255)!=1 ||
       (word(info+0x1b6)&65535)>=10000 || (int32_t)word(info+0x370)<=0)return;
    unsigned action=word(en+0x73e0)&65535;
    if(action!=0x0202 && action!=0x0802)return;
    Foot actor,aim;
    if(!guest(info+0x40,&actor,sizeof actor))return;
    int slot=-1;
    float closest=32000.f*32000.f;
    for(unsigned i=0;i<4;i++)if(steps[i].used){
        float d=distance2(actor,previous_step(steps+i,0));
        if(d<closest){closest=d;slot=(int)i;}
    }
    if(slot<0 || closest<950.f*950.f)return;
    align_runner(en,info,&actor,steps+slot);
    if(closest<1450.f*1450.f || !pursuit_goal(steps+slot,actor,&aim))return;
    /* GU uses a 16-bit turn in a 32-bit status word. Change only the heading,
       by at most four degrees per update. The game rebuilds the pose. */
    uint32_t yaw=word(info+0x54);
    int target=(int)lrintf(atan2f(aim.x-actor.x,aim.z-actor.z)*10430.37835f);
    int delta=(int16_t)(target-(int)yaw);
    if(delta>-270 && delta<270)return;
    int change=delta>728?728:delta< -728?-728:delta;
    uint32_t out=(uint16_t)(yaw+change);
    memcpy((void*)(0x10000000000ull+info+0x54),&out,sizeof out);
    static unsigned count;
    if(trace && (count++%10)==0)host->log("[guide] %llu run %u hunter %d at %.0f %.0f %.0f toward %.0f %.0f turn %d\n",
        (unsigned long long)*frame,action,slot,actor.x,actor.y,actor.z,aim.x,aim.z,change);
}
