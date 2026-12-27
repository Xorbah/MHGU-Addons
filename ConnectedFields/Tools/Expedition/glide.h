/* The map and the simulation advance on different threads. Hand off only
   a complete, already approved local observation. No rendering code may
   update an actor, consume a gameplay sample or wait for another client. */
typedef struct {
    FieldSample sample;
    uint32_t epoch,en,info;
    unsigned action;
} ChartPose;

static bool pose_current(ChartPose c,uint32_t en,uint32_t info,uint32_t epoch,
                         uint32_t id,uint32_t hp,double now,const float native[3]){
    FieldSample s=c.sample;
    if(!s.serial||!epoch||c.epoch!=epoch||c.en!=en||c.info!=info||
       s.id!=id||id>=10000||!hp||hp>99999||s.health!=hp||
       !(now>=s.time && now-s.time<=.090))return false;
    for(int j=0;j<3;j++)if(!(fabsf(s.pos[j])<150000.f && fabsf(native[j])<150000.f))return false;
    return separation(s.pos,native)<350.f;
}

/* A missed render tick can conceal the frame immediately before landing.
   The owner sends that frame under the same version as the new one. Only
   bridge one or two missed publications on a continuous, level approach.
   hop_height still applies all normal edge, freshness and health checks. */
static FieldSample hop_origin(FieldSample last,FieldSample middle,FieldSample p){
    uint32_t n=p.serial-last.serial;
    if(!last.serial||!middle.serial||n<2||n>3||middle.serial+1!=p.serial||
       last.id!=p.id||middle.id!=p.id||middle.health!=p.health||last.health!=p.health||
       !(middle.time>last.time && middle.time-last.time<=.085 &&
         p.time>middle.time && p.time-last.time<=.125)||
       !(fabsf(last.pos[1]-middle.pos[1])<35.f && fabsf(p.pos[1]-middle.pos[1])>=110.f &&
         hypotf(last.pos[0]-middle.pos[0],last.pos[2]-middle.pos[2])<=220.f))return last;
    return middle;
}

/* Travel can advance over 500 units in one update. Match the slower
   party point to the exact local path, never to a wider search radius.
   All entries share the publishing actor and receipt epoch. */
enum { FLIGHT_SAMPLES=8 };
typedef struct {
    FieldSample path[FLIGHT_SAMPLES];
    uint32_t epoch,actor,info;
} FlightHistory;

static void flight_note(FlightHistory *h,uint32_t epoch,uint32_t actor,uint32_t info,
                        FieldSample p,unsigned action){
    if(action!=GU_TRAVEL){
        if(h->epoch)*h=(FlightHistory){0};
        return;
    }
    if(h->epoch!=epoch || h->actor!=actor || h->info!=info)
        *h=(FlightHistory){.epoch=epoch,.actor=actor,.info=info};
    h->path[p.serial%FLIGHT_SAMPLES]=p;
}
static bool flight_seen(const FlightHistory *h,uint32_t epoch,FieldSample p,
                        double now,double marker_time,const float point[3]){
    if(!epoch||epoch!=h->epoch||!p.serial||!p.health||
       !(now>=marker_time && now-marker_time<=.165 && now>=p.time && now-p.time<=.09))
        return false;
    for(int i=0;i<FLIGHT_SAMPLES;i++){
        FieldSample q=h->path[i];
        if(q.serial && (uint32_t)(p.serial-q.serial)<FLIGHT_SAMPLES &&
           q.id==p.id && q.health==p.health && q.time<=p.time &&
           q.time<=marker_time+.005 && now-q.time<=.215 &&
           separation(q.pos,point)<=1.f)return true;
    }
    return false;
}
static bool flight_repeat(const Migration *trip,FieldSample p,unsigned action,
                          double now,uint32_t hp,bool confirmed,uint32_t held){
    return trip->airborne && !trip->settling && action==GU_TRAVEL && confirmed &&
        p.serial && held!=p.serial && p.serial==trip->last.serial &&
        p.id==trip->last.id && p.health==hp && hp && hp==trip->last.health &&
        p.time==trip->last.time && now>=p.time && now-p.time<=.060 &&
        separation(p.pos,trip->last.pos)<.01f;
}
