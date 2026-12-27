/* Same-machine only. The existing network channel stays display-only.
   The host publishes a local observation. The guest reads it in the
   game thread, never in the receive callback or on the rendering thread. */
typedef struct {volatile LONG version; uint32_t epoch,action; FieldSample sample,previous; FlightHistory trail; uint32_t owner_agrees;} FieldPage;
static HANDLE page_handle;
static FieldPage *local_page;
static bool publisher;
static FollowState follower;
static HopWindow hops;
#include "echo.h"
static EchoHistory echoes;
static Migration trip;
static LedgeHold ledge;
static Rollback history;
static uint32_t bound_actor,bound_info,bound_epoch;

static void local_close(void){
    if(local_page)UnmapViewOfFile(local_page);
    if(page_handle)CloseHandle(page_handle);
    local_page=NULL;page_handle=NULL;
}
static void local_init(void){
    const char *name=getenv("MHGU_FIELD_LOCAL");
    if(!pair_mode||!name)return;
    publisher=!strcmp(name,"host")||!strcmp(name,"test-host");
    if(!publisher && strcmp(name,"guest") && strcmp(name,"test-guest"))return;
    const char *key=!strncmp(name,"test-",5)?"Local\\MHGU.Field.0222.Test.10106.v6":"Local\\MHGU.Field.0222.10106.v6";
    page_handle=CreateFileMappingA(INVALID_HANDLE_VALUE,NULL,PAGE_READWRITE,0,sizeof(FieldPage),key);
    if(!page_handle)return;
    local_page=MapViewOfFile(page_handle,publisher?FILE_MAP_WRITE:FILE_MAP_READ,0,0,sizeof(FieldPage));
    if(!local_page){local_close();return;}
    if(publisher)InterlockedExchange(&local_page->version,0);
    if(trace)host->log("[replica] %s ready\n",publisher?"publisher":"follower");
}
#include "quest_guard.h"
static SRWLOCK pose_lock=SRWLOCK_INIT;
static ChartPose chart_pose;

static void commit_pose(uint32_t en,uint32_t info,uint32_t epoch,FieldSample p,unsigned action){
    AcquireSRWLockExclusive(&pose_lock);
    chart_pose=(ChartPose){p,epoch,en,info,action};
    ReleaseSRWLockExclusive(&pose_lock);
}
static bool night_marker(uint32_t en,uint32_t info,float *marker){
    float native[3]={marker[0],marker[1],marker[2]};
    FieldTrack packet=track_marker(en,info,marker);
    if(!local_page || !clock_rate || !field_link() || !local_quest())return false;
    if(publisher && !trace)return true;
    double now=seconds();
    AcquireSRWLockShared(&pose_lock);
    ChartPose c=chart_pose;
    ReleaseSRWLockShared(&pose_lock);
    uint32_t hp=word(info+0x370);
    bool use=false;
    if(!publisher && packet.health && hp==packet.health && !(word(en+0x7420)&255)){
        AcquireSRWLockShared(&receipt_lock);
        uint32_t epoch=latest_receipt.id==packet.id && now>=receipt_at &&
                       now-receipt_at<=.9 ? latest_receipt.epoch:0;
        ReleaseSRWLockShared(&receipt_lock);
        if(pose_current(c,en,info,epoch,packet.id,hp,now,native)){
            memcpy(marker,c.sample.pos,sizeof c.sample.pos);
            use=true;
        }
    }
    if(trace){
        static uint64_t shown;
        if(shown!=*frame){
            shown=*frame;
            host->log("[glide] %llu %.6f %u %u %.6f %u %u %u %.2f %.2f %.2f %.2f %.2f %.2f %.2f %.2f %.2f\n",
               (unsigned long long)shown,now,c.epoch,c.sample.serial,c.sample.time,
               hp,packet.seq,use,native[0],native[1],native[2],packet.pos[0],packet.pos[1],
               packet.pos[2],marker[0],marker[1],marker[2]);
        }
    }
    return true;
}
static void local_publish(uint32_t en,uint32_t info){
    static uint32_t sequence;
    if(!local_page||!publisher||!clock_rate||!field_link()||!local_quest()||word(en+0x1428)!=info||
        (word(en+0x1054)&255)!=1||!(word(en+0x7420)&255))return;
    FieldSample p={.serial=++sequence,.id=word(info+0x1b6)&65535,
                   .health=word(info+0x370),.time=seconds()};
    if(p.id>=10000||!guest(en+0x40,p.pos,sizeof p.pos))return;
    AcquireSRWLockShared(&receipt_lock);
    uint32_t epoch=(owner_actor==en && owner_info==info && sending.id==p.id)?sending.epoch:0;
    ReleaseSRWLockShared(&receipt_lock);
    if(!epoch)return;
    InterlockedIncrement(&local_page->version);
    local_page->previous=local_page->epoch==epoch && local_page->action!=GU_TRAVEL ?
                         local_page->sample:(FieldSample){0};
    local_page->epoch=epoch;
    local_page->action=word(en+0x73e0)&65535;
    local_page->sample=p;
    float status_pos[3];
    /* The Area 1 history needs corroboration on the ground too. */
    local_page->owner_agrees=(local_page->action==GU_TRAVEL || echo_ground(p.pos)) &&
        guest(info+0x40,status_pos,sizeof status_pos) && separation(status_pos,p.pos)<32.f;
    flight_note(&local_page->trail,epoch,en,info,p,local_page->action);
    InterlockedIncrement(&local_page->version);
    if(trace){
        commit_pose(en,info,epoch,p,local_page->action);
        static FieldSample previous;
        if(previous.serial && fabsf(p.pos[1]-previous.pos[1])>=90.f)
            host->log("[hop-source] %u action %u from %.2f to %.2f pos %.2f %.2f hp %u\n",
                 p.serial,local_page->action,previous.pos[1],p.pos[1],p.pos[0],p.pos[2],p.health);
        previous=p;
    }
}
/* Use the final pose for both publications. During flight the early
   damage callback still has the preceding frame's transform. Publishing
   them at different phases also makes the guest outrun its own marker. */
static void local_after_collision(uint32_t actors[10]){
    if(!local_page||!publisher)return;
    uint32_t en=0,info=0;
    for(int k=0;k<10;k++){
        uint32_t a=actors[k],b=a?word(a+0x1428):0;
        if(!b||(word(b+0x1b6)&65535)>=10000)continue;
        if(en)return;
        en=a;info=b;
    }
    if(en){
        local_publish(en,info);
        share_track(en,info);
    }
}
static void local_follow(uint32_t actors[10]){
    if(!local_page||publisher)return;
    uint32_t en=0,info=0,context=word(0x1a8ca48);
    if(!clock_rate||!context||word(context+0x30)!=1||!field_link()||!local_quest())goto reset;
    for(int k=0;k<10;k++){
        uint32_t a=actors[k],b=a?word(a+0x1428):0;
        if(!b||(word(b+0x1b6)&65535)>=10000)continue;
        if(en)goto reset;
        en=a;info=b;
    }
    if(!en||(word(en+0x1054)&255)!=1||(word(en+0x7420)&255))goto reset;
    if(bound_actor!=en||bound_info!=info){
        bound_actor=en;bound_info=info;ledge=(LedgeHold){0};hops=(HopWindow){0};follower=(FollowState){0};echo_clear(&echoes);forget_trip(&trip);rollback_clear(&history);
    }
    static uint32_t tried;
    bool retried=false;
read_page:
    ;
    LONG version=local_page->version;
    if(!version)goto reset;
    if(version&1)return;
    MemoryBarrier();
    uint32_t epoch=local_page->epoch;
    unsigned action=local_page->action;
    bool owner_agrees=local_page->owner_agrees!=0;
    FieldSample p=local_page->sample,middle=local_page->previous;
    FlightHistory trail={0};
    if(action==GU_TRAVEL)trail=local_page->trail;
    MemoryBarrier();
    if(version!=local_page->version)return;
    double now=seconds();
    if(!retried && retry_flight(&trip,p,action,epoch,bound_epoch,now,tried)){
        tried=p.serial;
        retried=true;
        double end=now+.0015;
        LONG published;
        do{
            YieldProcessor();
            published=local_page->version;
        }while((published==version || (published&1)) && seconds()<end);
        now=seconds();
        if(trace)host->log("[flight-retry] %u wait %.6f changed %d\n",p.serial,
            now-(end-.0015),published!=version && !(published&1));
        if(published!=version)goto read_page;
    }
    uint32_t id=word(info+0x1b6)&65535;
    if(!epoch||p.id!=id||!p.health)goto reset;
    if(epoch!=bound_epoch){ledge=(LedgeHold){0};hops=(HopWindow){0};follower=(FollowState){0};echo_clear(&echoes);forget_trip(&trip);rollback_clear(&history);bound_epoch=epoch;}
    AcquireSRWLockShared(&receipt_lock);
    bool same_hunt=latest_receipt.epoch==epoch && latest_receipt.id==id;
    double receipt_age=now-receipt_at;
    ReleaseSRWLockShared(&receipt_lock);
    if(!same_hunt || receipt_age<0.)goto reset;
    /* Require a fresh marker from the actual party as well. Its values
       are never copied into game state. */
    AcquireSRWLockShared(&track_lock);
    bool identified=latest_track.tag==FIELD_TRACK_TAG && latest_track.id==id && latest_track.health;
    double marker_age=now-latest_at;
    bool live=identified && marker_age>=0 && marker_age<.45;
    bool corroborated=live && now-latest_at<.25 && latest_track.health==p.health &&
        separation(latest_track.pos,p.pos)<320.f;
    bool hop_match=live && marker_age<=.16 && latest_track.health==p.health &&
        (corroborated || (follower.previous.serial && follower.previous.id==id &&
         separation(latest_track.pos,follower.previous.pos)<320.f) ||
         (hops.edge && hops.id==id && latest_at<=hops.edge && now>=hops.edge &&
          now-hops.edge<.14 && separation(latest_track.pos,hops.origin)<200.f));
    bool on_path=action==GU_TRAVEL && live && latest_track.health==p.health &&
        (trip.armed || trip.airborne) && flight_seen(&trail,epoch,p,now,latest_at,latest_track.pos);
    bool flight_match=corroborated || on_path || (action==GU_TRAVEL && live && marker_age<.15 &&
        latest_track.health==p.health && trip.last.serial && now-trip.last.time<.1 &&
        separation(latest_track.pos,trip.last.pos)<320.f);
    ReleaseSRWLockShared(&track_lock);
    if(!identified || marker_age<0.)goto reset;
    if(!live || receipt_age>.9 || now-p.time>.18){
        echo_clear(&echoes);
        ledge=(LedgeHold){0};
        if(trace && follower.good)host->log("[replica] pause %u local %.4f marker %.4f receipt %.4f\n",
            p.serial,now-p.time,marker_age,receipt_age);
        hops=(HopWindow){0};
        pause_follow(&follower,now);
        if(!trip.landed || now-trip.last.time>=1.)forget_trip(&trip);
        rollback_clear(&history);
        return;
    }
    float pos[3],status[3];
    if(!guest(en+0x40,pos,sizeof pos)||!guest(info+0x40,status,sizeof status)||
       !(separation(pos,status)<32.f))return;
    uint32_t hp=word(info+0x370),before=hp;
    if(!hp||hp>99999||p.health>99999)goto reset;
    float initial=separation(pos,p.pos);
    static uint32_t held,runout_repeat;
    bool repeat=flight_repeat(&trip,p,action,now,before,on_path,held);
    bool was_held=ledge.epoch!=0;
    int deck=ledge_step(&ledge,&trip,epoch,p,now,action,pos,before,corroborated,owner_agrees);
    if(deck==LEDGE_REJECT){echo_clear(&echoes);forget_trip(&trip);rollback_clear(&history);}
    if(deck==LEDGE_WAIT){
        echo_clear(&echoes);
        hops=(HopWindow){0};rollback_clear(&history);
        if(trace)host->log("[ledge] hold %u changes %u stable %u y %.1f\n",
                           p.serial,ledge.changes,ledge.stable,p.pos[1]);
        return;
    }
    bool resumed=was_held && deck==LEDGE_IDLE;
    if(resumed)forget_trip(&trip);
    Migration approach=trip;
    int move=deck==LEDGE_RECOVER ? TRAVEL_REWIND : field_travel(&trip,p,now,action,pos,resumed || (follower.good>=3 &&
        now-follower.matched_at<.25),flight_match);
    bool contact=move==TRAVEL_NONE && first_contact(&approach,&trip,&trail,epoch,p,
        now,action,pos,before,on_path,owner_agrees);
    bool align=move==TRAVEL_NONE && approach.settling &&
        settle_step(&approach,&trip,&trail,epoch,p,now,action,pos,before,on_path,owner_agrees);
    int runout=move==TRAVEL_NONE && !contact && !align ?
        landing_runout(&approach,&trip,&trail,epoch,p,now,action,pos,before,
                       corroborated,on_path,owner_agrees,runout_repeat) : 0;
    if(trace && (runout || (approach.landed && !approach.departed &&
        action==GU_TRAVEL && now-approach.landed<=1.25)))
        host->log("[runout-check] %u prev %u age %.5f direct %d path %d owner %d native %.2f %.2f %.2f target %.2f %.2f %.2f kind %d\n",
            p.serial,approach.last.serial,now-p.time,corroborated,on_path,owner_agrees,
            pos[0],pos[1],pos[2],p.pos[0],p.pos[1],p.pos[2],runout);
    if(trace && approach.settling && trip.settling && approach.last.serial!=p.serial)
        host->log("[settle-check] %u prev %u stable %u age %.5f path %d owner %d native %.2f %.2f %.2f target %.2f %.2f %.2f align %d\n",
            p.serial,approach.last.serial,trip.stable,now-p.time,on_path,owner_agrees,
            pos[0],pos[1],pos[2],p.pos[0],p.pos[1],p.pos[2],align);
    if(trace && trip.settling && !approach.settling)
        host->log("[touch-check] %u age %.5f owner %d path %d high %u previous %u native %.2f %.2f %.2f target %.2f %.2f %.2f contact %d\n",
            p.serial,now-p.time,owner_agrees,on_path,approach.high,approach.last.serial,
            pos[0],pos[1],pos[2],p.pos[0],p.pos[1],p.pos[2],contact);
    if(repeat && move==TRAVEL_NONE && trip.airborne && !trip.settling){
        /* At most one extra guest tick on the same confirmed airborne
           sample, only if native playback replaced the position. */
        if(initial<=FOLLOW_REST)return;
        held=p.serial;
        move=TRAVEL_AIR;
    }else repeat=false;
    if(trace && action==GU_TRAVEL && (trip.armed || trip.airborne || move!=TRAVEL_NONE))
        host->log("[glide-flight] %u age %.4f seen %d match %d repeat %d move %d\n",
                  p.serial,now-p.time,on_path,flight_match,repeat,move);
    bool restore=false;
    if(move!=TRAVEL_NONE || trip.airborne || trip.landed || action==GU_TRAVEL)
        rollback_clear(&history);
    else
        restore=rollback(&history,p,now,pos,before,follower.good>=3 &&
            now-follower.matched_at<.25,corroborated);
    if(move==TRAVEL_LAND)runout_repeat=0;
    bool echo=false;
    if(move!=TRAVEL_NONE || restore || contact || align || runout || action==GU_TRAVEL ||
       trip.armed || trip.airborne || trip.landed || trip.settling || resumed)
        echo_clear(&echoes);
    else {
        bool close_match=follower.good>=3 && !follower.paused && !follower.recovering &&
            !follower.bridge && now>=follower.matched_at && now-follower.matched_at<=.12;
        echo=echo_step(&echoes,epoch,p,now,action,pos,before,close_match,corroborated,owner_agrees);
        if(trace && echoes.started)host->log("[echo-start] %u gap %.2f hp %u age %.5f\n",p.serial,initial,before,now-p.time);
        if(echo)rollback_clear(&history);
    }
    if(move!=TRAVEL_NONE || restore || contact || align || runout || echo){
        if(word(en+0x1428)!=info||(word(en+0x7420)&255)||word(info+0x370)!=before)goto reset;
        /* Only the current host position. Historical coordinates and HP
           establish identity and are never used as replacement values. */
        memcpy((void*)(0x10000000000ull+info+0x40),p.pos,sizeof p.pos);
        memcpy((void*)(0x10000000000ull+en+0x40),p.pos,sizeof p.pos);
        hops=(HopWindow){0};
        follower=(FollowState){.previous=p,.paused=true};
        commit_pose(en,info,epoch,p,action);
        if(deck==LEDGE_RECOVER){
            /* Reacquire from the position actually committed, then require
               the ordinary departure, ascent and corridor checks anew. */
            float check[3];
            forget_trip(&trip);
            if(guest(en+0x40,check,sizeof check) && separation(check,p.pos)<.01f)
                field_travel(&trip,p,now,action,check,true,corroborated);
            if(trace)host->log("[ledge] recovered %u armed %u\n",p.serial,trip.armed);
        }
        if(runout && p.serial==approach.last.serial)runout_repeat=p.serial;
        if(trace && runout)host->log("[runout-ground] %u hp %u elapsed %.5f at %.2f %.2f %.2f kind %d\n",
            p.serial,before,seconds()-p.time,p.pos[0],p.pos[1],p.pos[2],runout);
        else if(trace && align)host->log("[settle-ground] %u hp %u gap %.2f elapsed %.5f at %.2f %.2f %.2f\n",
            p.serial,before,initial,seconds()-p.time,p.pos[0],p.pos[1],p.pos[2]);
        else if(trace && contact)host->log("[touch-ground] %u hp %u elapsed %.5f at %.2f %.2f %.2f\n",
            p.serial,before,seconds()-p.time,p.pos[0],p.pos[1],p.pos[2]);
        else if(trace && repeat)host->log("[glide-hold] %u age %.4f gap %.1f\n",p.serial,now-p.time,initial);
        else if(trace && echo)host->log("[ground-echo] %u gap %.2f hp %u age %.5f at %.2f %.2f %.2f\n",
            p.serial,initial,before,now-p.time,p.pos[0],p.pos[1],p.pos[2]);
        else if(trace && restore)host->log("[rollback] %u gap %.1f old hp %u owner %u\n",
            p.serial,initial,before,p.health);
        else if(trace)host->log("[migration] %s %u action %u gap %.1f at %.1f %.1f %.1f hp %u owner %u\n",
            move==TRAVEL_AIR?"air":move==TRAVEL_LAND?"landing":"rewind",
            p.serial,action,initial,p.pos[0],p.pos[1],p.pos[2],before,p.health);
        return;
    }
    bool resuming=follower.recovering,distinct=follower.previous.serial!=p.serial;
    FieldSample prev=follower.previous;
    bool ready=follower.good>=3 && !follower.paused && !follower.recovering &&
        !follower.bridge && now>=follower.matched_at && now-follower.matched_at<=.09 &&
        !trip.airborne && !trip.armed;
    float native[3]={pos[0],pos[1],pos[2]};
    bool holding=!trip.armed && !trip.airborne && !trip.landed &&
        ground_hold(&follower,p,now,action,pos,before,corroborated);
    if(holding && trace)host->log("[glide-ground] %u age %.4f gap %.1f prior %.4f hp %u owner %u action %u match %d\n",
        p.serial,now-p.time,initial,now-follower.matched_at,before,p.health,action,corroborated);
    bool accepted=!holding && follow_sample(&follower,p,now,id,pos,&hp,corroborated);
    if(trace && distinct && (p.serial%3==0 || initial>350.f)){
        host->log("[replica-check] %u age %.4f before %.1f after %.1f agree %d valid %d bridge %u hp %u owner %u\n",
            p.serial,now-p.time,initial,separation(pos,p.pos),corroborated,accepted,follower.bridge,before,p.health);
    }
    if(!accepted){
        if(distinct || follower.paused || !follower.good)hops=(HopWindow){0};
        return;
    }
    float regular=pos[1];
    FieldSample origin=hop_origin(prev,middle,p);
    int hop=hop_height(&hops,origin,p,now,native,before,ready && !follower.bridge,
                       hop_match,action,&pos[1]);
    bool lift=!follower.bridge && takeoff_step(&approach,&trip,&trail,epoch,p,now,
        action,native,before,on_path,owner_agrees);
    if(lift)pos[1]=p.pos[1];
    if(trace && action==GU_TRAVEL && !trip.airborne && trip.armed &&
       p.pos[1]-approach.last.pos[1]>=250.f)
        host->log("[flight-lift] %u prev %u armed %u path %d owner %d use %d y %.2f regular %.2f final %.2f target %.2f\n",
            p.serial,approach.last.serial,approach.armed,on_path,owner_agrees,lift,
            native[1],regular,pos[1],p.pos[1]);
    if(word(en+0x1428)!=info||(word(en+0x7420)&255)||word(info+0x370)!=before)return;
    if(hp!=before)memcpy((void*)(0x10000000000ull+info+0x370),&hp,sizeof hp);
    if(initial>FOLLOW_REST){
        memcpy((void*)(0x10000000000ull+info+0x40),pos,sizeof pos);
        memcpy((void*)(0x10000000000ull+en+0x40),pos,sizeof pos);
    }
    if(!follower.bridge)commit_pose(en,info,epoch,p,action);
    if(trace && (hop || fabsf(native[1]-p.pos[1])>=90.f || fabsf(prev.pos[1]-p.pos[1])>=90.f))
        host->log("[glide-edge] %u prev %u dt %.4f origin %u dt %.4f path %.2f ready %d bridge %u\n",
            p.serial,prev.serial,p.time-prev.time,origin.serial,p.time-origin.time,
            hypotf(p.pos[0]-origin.pos[0],p.pos[2]-origin.pos[2]),ready,follower.bridge);
    if(trace && (hop || fabsf(native[1]-p.pos[1])>=90.f || fabsf(prev.pos[1]-p.pos[1])>=90.f))
        host->log("[hop-check] %u action %u kind %d age %.4f step %.2f y %.2f regular %.2f final %.2f owner %.2f xz %.2f match %d hp %u owner %u\n",
            p.serial,action,hop,now-p.time,p.pos[1]-origin.pos[1],native[1],regular,pos[1],p.pos[1],
            hypotf(native[0]-p.pos[0],native[2]-p.pos[2]),hop_match,before,p.health);
    if(trace && follower.bridge)host->log("[replica] bridge %u gap %.1f to %.1f hp %u\n",
        p.serial,initial,separation(pos,p.pos),hp);
    if(trace && resuming && !follower.bridge)host->log("[replica] reacquired %u hp %u owner %u\n",p.serial,before,p.health);
    if(trace && (p.serial%15==0||hp!=before)){
        host->log("[replica] %u age %.4f gap %.1f to %.1f hp %u to %u owner %u\n",
            p.serial,now-p.time,initial,separation(pos,p.pos),before,hp,p.health);
    }
    return;
reset:
    ledge=(LedgeHold){0};
    hops=(HopWindow){0};
    echo_clear(&echoes);forget_trip(&trip);rollback_clear(&history);
    if(trace && follower.matched_at)host->log("[replica] released identity\n");
    follower=(FollowState){0};
}
