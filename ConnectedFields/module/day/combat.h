/* Read-only observers for the 0.22.2 port's game callbacks.
   Preserve the normal handler chain, including the port's hit synchronization. */
enum { HIT=0x370968, VIEW=0x21c33c, PROJECTION=0x21c358, MAX_HITS=40 };
typedef struct { uint32_t r[16]; } GuestCpu;
typedef void (*GuestHandler)(GuestCpu *);
static uint32_t (*register_callback)(const char *,GuestHandler);
static bool (*install_outer)(uint32_t,uint32_t);
static void (*call_next)(GuestCpu *,uint32_t);
static void (*native_hits_init)(void);

typedef struct {float v[16],p[16];uint32_t camera;} Lens;
typedef struct {float pos[3];int amount;double start;uint32_t target;int lane,tone;} Number;
static SRWLOCK combat_lock=SRWLOCK_INIT;
static Lens lens, views[8];
static Number numbers[MAX_HITS];
static unsigned next_hit;
static double clock_rate;
static double seconds(void){
    LARGE_INTEGER t;
    QueryPerformanceCounter(&t);
    return t.QuadPart/clock_rate;
}
static void camera_matrix(GuestCpu *cpu,uint32_t fn){
    uint32_t dest=cpu->r[0],cam=cpu->r[1];
    call_next(cpu,fn);
    float ratio,m[16];
    if(!cam||!guest(cam+0x38,&ratio,4)||
       !(fabsf(ratio-16.f/9)<.01f||fabsf(ratio-*aspect)<.01f)||!guest(dest,m,64))return;
    AcquireSRWLockExclusive(&combat_lock);
    int i=0;
    while(i<7 && views[i].camera && views[i].camera!=cam)i++;
    if(fn==VIEW){
        views[i].camera=cam;
        memcpy(views[i].v,m,sizeof m);
    }else if(views[i].camera==cam){
        lens=views[i];
        memcpy(lens.p,m,sizeof m);
    }
    ReleaseSRWLockExclusive(&combat_lock);
}
static void observe_view(GuestCpu *cpu){camera_matrix(cpu,VIEW);}
static void observe_projection(GuestCpu *cpu){camera_matrix(cpu,PROJECTION);}
static bool on_screen(const Lens *cam,const float pos[3],float *x,float *y){
    if(!cam->camera)return false;
    float v[4],clip[4];
    for(int j=0;j<4;j++)v[j]=pos[0]*cam->v[j]+pos[1]*cam->v[j+4]+pos[2]*cam->v[j+8]+cam->v[j+12];
    for(int j=0;j<4;j++)clip[j]=v[0]*cam->p[j]+v[1]*cam->p[j+4]+v[2]*cam->p[j+8]+v[3]*cam->p[j+12];
    if(!(clip[3]>.01f))return false;
    *x=.5f+.5f*clip[0]/clip[3];
    *y=.5f-.5f*clip[1]/clip[3];
    return *x>=0 && *x<=1 && *y>=0 && *y<=1;
}
enum { APPLY=0x297ddc, AGGRO=0x29dd40, BLAST=0x2aac54 };
static bool show_damage,show_status;
static volatile LONG focused;
static uint32_t monster_info(uint32_t en){
    uint32_t em=word(0x1a51fe0),actors[10];
    if(!en||!em||!guest(em+0x1c,actors,sizeof actors))return 0;
    for(int i=0;i<10;i++)if(actors[i]==en)return word(en+0x1428);
    return 0;
}
static int hunter_of(uint32_t attack,bool *shot,bool *burst){
    uint32_t gc=word(0x1a8ca48),sp=word(0x1a85b58),players[4],owner;
    uint8_t a[0x74];
    if(!gc||!sp||!attack||!guest(attack,a,sizeof a)||a[0x6d]!=1)return -1;
    *shot=a[0x10]!=0;
    if(*shot && a[0x6e])return -1;
    memcpy(&owner,a+(*shot?0x70:0xc),4);
    if(!owner||!guest(sp+0x1c,players,sizeof players))return -1;
    uint32_t shell;
    memcpy(&shell,a+0xc,4);
    *burst=*shot && a[0x3a]==2 && word(shell)==0x1960820;
    unsigned me=word(gc+0x30);
    for(unsigned i=0;me<4&&i<4;i++)if(players[i]==owner)return i==me?0:1;
    return -1;
}
static void focus(uint32_t en,uint32_t info,bool own){
    if(show_status && (word(info+0x1b6)&65535)<10000){
        if(own)InterlockedExchange(&focused,(LONG)en);
        else InterlockedCompareExchange(&focused,(LONG)en,0);
    }
}
static int delta(uint32_t status,int16_t before[8]){
    int16_t after[8];
    if(!guest(status+0x488,after,sizeof after))return 0;
    int d=0;
    for(int i=0;i<8;i++)d+=(int)after[i]-before[i];
    memcpy(before,after,sizeof after);
    return d;
}
static void emit_hit(uint32_t en,uint32_t status,int amount,int tone,const char *kind){
    if(!show_damage||amount<=0||amount>99999)return;
    Number n={.tone=tone,.amount=amount,.target=en,.start=seconds()};
    float center[3];
    if(!guest(en+0x40,center,12)||!guest(status+0x4f0,n.pos,12))return;
    float distance=0;
    for(int j=0;j<3;j++){float d=n.pos[j]-center[j];distance+=d*d;}
    if(!(distance<4000.f*4000.f)||(!n.pos[0]&&!n.pos[1]&&!n.pos[2])){
        memcpy(n.pos,center,12);n.pos[1]+=110;
    }
    AcquireSRWLockExclusive(&combat_lock);
    unsigned used=0;
    for(int i=0;i<MAX_HITS;i++)if(numbers[i].target==en && n.start-numbers[i].start<.65)
        used|=1u<<numbers[i].lane;
    while(n.lane<11 && (used&(1u<<n.lane)))n.lane++;
    numbers[next_hit++%MAX_HITS]=n;
    Lens cam=lens;
    ReleaseSRWLockExclusive(&combat_lock);
    if(trace){
        float sx=-1,sy=-1;
        on_screen(&cam,n.pos,&sx,&sy);
        host->log("[damage] %s %d target %08x world %.0f %.0f %.0f screen %.3f %.3f camera %08x tone %d\n",
          kind,amount,en,n.pos[0],n.pos[1],n.pos[2],sx,sy,cam.camera,tone);
    }
}

static void observe_hit(GuestCpu *cpu){
    uint32_t en=cpu->r[2],info=monster_info(en);
    bool shot=false,burst=false;
    int who=info?hunter_of(cpu->r[1],&shot,&burst):-1;
    int16_t before[8];
    if(who<0||!guest(info+0x488,before,sizeof before)){call_next(cpu,HIT);return;}
    call_next(cpu,HIT);
    if(word(en+0x1428)!=info)return;
    int amount=delta(info,before);
    /* On the owner, hitsync has already restored an ignored peer copy here. */
    if(amount>0||who==0)focus(en,info,who==0);
    emit_hit(en,info,amount,who?1:burst?2:0,who?"peer":burst?"explosion":shot?"projectile":"melee");
}
/* hitsync applies a remote report before entering the monster update. Its
   call to the normal aggro routine follows the addition of the part damage.
   Observe only this interval. A zero delta never produces a second number. */
typedef struct {uint32_t en,info;int16_t parts[8];} Pending;
static __thread Pending *pending_report;
static GuestHandler native_apply;
static void share_effects(uint32_t en,uint32_t info);
static void observe_apply(GuestCpu *cpu){
    Pending p={.en=cpu->r[0]};
    Pending *prev=pending_report;
    p.info=word(p.en+0x1428);
    pending_report=p.info&&(word(p.en+0x7420)&255)&&
        (word(p.info+0x1b6)&65535)<10000&&guest(p.info+0x488,p.parts,sizeof p.parts)?&p:NULL;
    native_apply(cpu);
    if(pending_report&&show_status)share_effects(p.en,p.info);
    pending_report=prev;
}
static void observe_aggro(GuestCpu *cpu){
    Pending *p=pending_report;
    if(p&&cpu->r[0]==p->en&&!cpu->r[1]&&cpu->r[2]<4&&word(p->en+0x1428)==p->info){
        int amount=delta(p->info,p->parts);
        if(amount>0){
            focus(p->en,p->info,false);
            emit_hit(p->en,p->info,amount,1,"report");
        }
    }
    call_next(cpu,AGGRO);
}
/* Blast is released inside the monster update, outside the weapon callback. */
static void observe_blast(GuestCpu *cpu){
    uint32_t en=cpu->r[0],info=monster_info(en);
    int16_t before[8];
    bool valid=info&&guest(info+0x488,before,sizeof before);
    call_next(cpu,BLAST);
    if(valid&&word(en+0x1428)==info){
        emit_hit(en,info,delta(info,before),2,"blast");
        if(pending_report&&pending_report->en==en)memcpy(pending_report->parts,before,sizeof before);
    }
}
/* partsync owns the outer APPLY layer. Wrap only the named hit handler
   underneath it so normal part-break synchronization continues to run. */
static uint32_t (*native_register)(const char*,GuestHandler);

static GuestHandler native_collision;
static void protect_camp(GuestCpu *cpu){
    if(connected_hunt()){
        record_hunters();
        uint32_t se=word(0x1a51fe0),actors[10];
        if(se && guest(se+0x1c,actors,sizeof actors))
            for(unsigned i=0;i<10;i++){
                uint32_t en=actors[i],info=en?word(en+0x1428):0;
                if(info){camp_limit(en,info);guide_turn(en,info);}
            }
    }else memset(steps,0,sizeof steps);
    native_collision(cpu);
}
static uint32_t wrap_register(const char *name,GuestHandler handler){
    if(!strcmp(name,"partsync:collision")){
        native_collision=handler;
        handler=protect_camp;
        host->log("[field] camp boundary attached\n");
    }
    if(!strcmp(name,"hitsync:apply")){
        native_apply=handler;handler=observe_apply;
    }
    return native_register(name,handler);
}
static void init_numbers(void){
    native_hits_init();
    LARGE_INTEGER hz;QueryPerformanceFrequency(&hz);clock_rate=(double)hz.QuadPart;
    bool ok=install_outer(VIEW,register_callback("circle:view",observe_view)) &&
        install_outer(PROJECTION,register_callback("circle:projection",observe_projection)) &&
        install_outer(HIT,register_callback("circle:hit",observe_hit));
    bool reports=native_apply &&
        install_outer(AGGRO,register_callback("circle:aggro",observe_aggro));
    bool blast=install_outer(BLAST,register_callback("circle:blast",observe_blast));
    host->log("[circle] contacts %d reports %d blast %d damage %d meters %d\n",ok,reports,blast,show_damage,show_status);
}
static void draw_numbers(VkCommandBuffer cmd,float w,float h,float scale){
    if(!clock_rate||!show_damage)return;
    Number list[MAX_HITS];
    AcquireSRWLockShared(&combat_lock);
    Lens cam=lens;
    memcpy(list,numbers,sizeof list);
    ReleaseSRWLockShared(&combat_lock);
    double now=seconds();
    for(int i=0;i<MAX_HITS;i++){
        Number *n=&list[i];
        float t=(float)(now-n->start),x,y;
        if(!n->amount||t<0||t>.93f||!on_screen(&cam,n->pos,&x,&y))continue;
        int digits=1;for(int q=n->amount;q>=10;q/=10)digits++;
        float spread=(float[]){0,-1,1}[n->lane%3];
        float size=scale*(1.f+.24f*fmaxf(0,1-t*6));
        float radius=digits*9.f+4;
        x+=spread*scale*(48+12*t)/w;
        y-=(18+55*sqrtf(t)+37*(n->lane/3))*scale/h;
        if(y<.027f)y=.027f;
        Params p={.rect={x,y,radius*size/w,18*size/h},
            .meter={radius,fminf(1.f,(.93f-t)*4.8f),0,size},.icon=n->amount,.eye=digits,.pad={n->tone,1}};
        fnCmdPushConstants(cmd,layout,VK_SHADER_STAGE_VERTEX_BIT|VK_SHADER_STAGE_FRAGMENT_BIT,0,sizeof p,&p);
        fnCmdDraw(cmd,6,1,0,0);
    }
}

/* These pairs are the native running totals and current resistances, not
   per-shot values or a database of first-proc thresholds. */
typedef struct {const char *name; uint16_t value,limit; uint8_t mask;} Effect;
static const Effect effects[]={
    {"Poison",0x5c94,0x5ca0,2},{"Para",0x5cae,0x5cac,4},
    {"Sleep",0x5c98,0x5c96,1},{"Stun",0x5d76,0x5d78,16},
    {"Blast",0x5daa,0x5da8,0},{"Exhaust",0x5d82,0x5d84,0},
    {"Jump",0x5d8e,0x5d90,0},{"Mount",0x5d9a,0x5d9c,0},
    {"Tranq",0x5d6e,0x5d6c,8}
};
enum { N_EFFECTS=sizeof effects/sizeof effects[0] };
typedef struct {int value,limit,on;float prev;double updated;} MeterHistory;
/* The client's local status counters aren't advanced by GU. Send only the
   nine totals and thresholds through the existing native auxiliary channel.
   The payload is display-only, bounded and never applied to game memory. */
typedef struct {
    uint32_t tag;uint16_t id;uint8_t area,flags;
    uint16_t values[N_EFFECTS],limits[N_EFFECTS];
} GaugePacket;
enum { GAUGE_TAG=0x014448cf };
typedef struct {GaugePacket data;double at;} Snapshot;
static Snapshot recent[10],sent[10];
static bool (*connected)(void),(*crossplay)(void);
static void (*transmit)(const void*,uint32_t),(*receive)(const void*,uint32_t);
static bool link_enabled;
static SRWLOCK state_lock=SRWLOCK_INIT;
static void on_aux(const void *buf,uint32_t len){
    receive(buf,len);
    if(!link_enabled||len!=sizeof(GaugePacket)||!clock_rate)return;
    GaugePacket p;memcpy(&p,buf,sizeof p);
    if(p.tag!=GAUGE_TAG||p.id>=10000||!p.area||p.area==255)return;
    for(int i=0;i<N_EFFECTS;i++)if(p.limits[i]>32000||p.values[i]>p.limits[i]*2)return;
    AcquireSRWLockExclusive(&state_lock);
    int k=0;
    for(int j=0;j<10;j++){
        if(recent[j].data.tag&&recent[j].data.id==p.id){k=j;break;}
        if(recent[j].at<recent[k].at)k=j;
    }
    recent[k]=(Snapshot){p,seconds()};
    ReleaseSRWLockExclusive(&state_lock);
}
static bool snapshot(uint32_t en,uint32_t info,GaugePacket *out){
    uint16_t data[0xc0];
    if(!guest(info+0x5c90,data,sizeof data)||word(en+0x1428)!=info)return false;
    GaugePacket p={.tag=GAUGE_TAG,.id=(uint16_t)word(info+0x1b6),
        .area=(uint8_t)word(en+0x1054),.flags=(uint8_t)data[(0x5e08-0x5c90)/2]};
    for(int i=0;i<N_EFFECTS;i++){
        int v=(int16_t)data[(effects[i].value-0x5c90)/2],m=data[(effects[i].limit-0x5c90)/2];
        if(m>0&&m<=32000){p.limits[i]=m;p.values[i]=(v>0&&v<=m*2)?v:0;}
    }
    *out=p;return true;
}
static void share_effects(uint32_t en,uint32_t info){
    if(!link_enabled||!connected()||crossplay())return;
    uint32_t id=word(info+0x1b6)&65535;
    if(id>=10000)return;
    Snapshot *last=&sent[id%10];double now=seconds();
    if(last->data.id==id&&now-last->at<.20)return;
    GaugePacket p;
    if(!snapshot(en,info,&p)||!p.area||p.area==255)return;
    if(now-last->at<1.0&&!memcmp(&p,&last->data,sizeof p))return;
    *last=(Snapshot){p,now};
    transmit(&p,sizeof p);
}
static bool remote_gauge(uint32_t id,uint8_t area,GaugePacket *out){
    if(!link_enabled||!connected()||crossplay())return false;
    double now=seconds();bool found=false;
    AcquireSRWLockShared(&state_lock);
    for(int j=0;j<10;j++)if(recent[j].data.tag&&recent[j].data.id==id&&
        recent[j].data.area==area&&now-recent[j].at<2.5){
        *out=recent[j].data;found=true;break;
    }
    ReleaseSRWLockShared(&state_lock);
    return found;
}
static void draw_effects(VkCommandBuffer cmd,float w,float h,float scale,float margin,int rows){
    static uint32_t previous;
    static MeterHistory history[N_EFFECTS];
    if(!show_status||!clock_rate)return;
    uint32_t en=(uint32_t)InterlockedCompareExchange(&focused,0,0);
    if(!en)return;
    uint32_t info=monster_info(en);
    GaugePacket sample;
    uint32_t gc=word(0x1a8ca48);
    uint8_t area=(uint8_t)word(en+0x1054);
    if(!info||(word(info+0x1b6)&65535)>=10000||(int32_t)word(info+0x370)<=0||
       !gc||!area||area==255||!snapshot(en,info,&sample)){
        InterlockedCompareExchange(&focused,0,(LONG)en);previous=0;return;
    }
    bool owner=!!(word(en+0x7420)&255);
    if(!owner&&!remote_gauge(sample.id,area,&sample))return;
    if(info!=previous){memset(history,0,sizeof history);previous=info;}
    double now=seconds();
    int row=0;
    for(int i=0;i<N_EFFECTS;i++){
        const Effect *e=&effects[i];MeterHistory *m=&history[i];
        int val=sample.values[i],cap=sample.limits[i];
        int on=(sample.flags&e->mask)!=0;
        if(!cap||cap>32000||val<0||val>cap*2)continue;
        float pct=fminf(1,val/(float)cap);
        if(val!=m->value||cap!=m->limit||on!=m->on){
            if(trace&&(val||m->value||on||m->on))host->log("[meter] %s %d/%d active %d target %08x owner %u\n",
                e->name,val,cap,on,en,word(en+0x7420)&255);
            m->prev=m->limit==cap?m->value/(float)cap:0;
            m->value=val;m->limit=cap;m->on=on;m->updated=now;
        }
        float flash=fmaxf(0,1-(float)(now-m->updated)/1.3f);
        if(!val&&!on&&!(m->prev>0&&flash>0))continue;
        Params p={.rect={(margin+140*scale)/w,(202+80*rows+25*row++)*scale/h,128*scale/w,12*scale/h},
            .meter={pct,m->prev,flash,scale},.icon=i,.eye=on,.pad={0,2}};
        fnCmdPushConstants(cmd,layout,VK_SHADER_STAGE_VERTEX_BIT|VK_SHADER_STAGE_FRAGMENT_BIT,0,sizeof p,&p);
        fnCmdDraw(cmd,6,1,0,0);
    }
}
