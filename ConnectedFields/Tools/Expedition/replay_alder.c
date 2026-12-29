/* A stdin-only playback adapter for the measured Larch ground observer.
   The ordinary follower's logged acceptance and bridge state are inputs.
   Decisions run in the same header as the proposed HUD. No process access. */
#include <stdint.h>
#include <stdbool.h>
#include <stdio.h>
#include <math.h>
#include "replica.h"
#include "migration.h"
#include "thicket_history.h"
#include "thicket_relock.h"
#include "alder_ground.h"
static ThicketHistory h;
static AlderGuard s;
static FollowState f;

int main(void){
    char tag;
    unsigned rows=0,near=0,seals=0,armed=0,witness=0,decisions=0,expired=0;
    unsigned last_count=0;
    FieldSample p={0};AlderProof v={0};
    while(scanf(" %c",&tag)==1){
        if(tag=='P'){
            unsigned n,epoch,prior,count,live,status,confirmed,close;
            double age,ma,ra;
            if(scanf("%u%u%u%u%lf%u%lf%lf%u%u%u",&n,&epoch,&prior,&count,&age,&live,
                     &ma,&ra,&status,&confirmed,&close)!=11)return 2;
            AlderProof a=v;a.now=p.time+age;a.marker_age=ma;a.receipt_age=ra;a.status=status;
            bool valid=n==p.serial && prior==n && v.epoch==epoch && count==last_count &&
                 confirmed && close && f.matched_at==s.bind.now && f.good>=3;
            bool ok=alder_pause(&s,&h,a,p,live,valid);
            printf("pause %u %u %u %u\n",n,ok,s.count,valid);
            seals+=ok;thicket_clear(&h);last_count=0;pause_follow(&f,a.now);
            continue;
        }
        if(tag!='S')return 3;
        unsigned party,status,count,confirmed,close,bridge,blocked,hp,accepted,strong,
                 after_bridge,wrote,end_hp;
        double age;
        float g[3],end[3];
        if(scanf("%u%u%u%u%u%u%lf%lf%lf%lf%u%u%u%u%u%u%u%u"
                 "%f%f%f%u%f%f%f%u%u%u%u%u%f%f%f%u",
                 &p.serial,&v.epoch,&v.actor,&v.info,&p.id,&v.action,&p.time,&age,
                 &v.marker_age,&v.receipt_age,&v.marker,&party,&status,&count,&confirmed,
                 &close,&bridge,&blocked,&g[0],&g[1],&g[2],&hp,&p.pos[0],&p.pos[1],&p.pos[2],
                 &p.health,&accepted,&strong,&after_bridge,&wrote,&end[0],&end[1],&end[2],
                 &end_hp)!=34)return 4;
        ++rows;v.now=p.time+age;v.party=party;v.status=status;
        if(count<last_count || (h.epoch && h.epoch!=v.epoch))thicket_clear(&h);
        if(confirmed && count && (count>last_count || count==THICKET_COUNT)){
            h.trail[h.cursor]=p;h.cursor=(h.cursor+1)%THICKET_COUNT;
            if(h.count<THICKET_COUNT)++h.count;
        }
        last_count=count;h.epoch=v.epoch;h.last=p;h.action=v.action;h.checked=v.now;
        h.nearby=close?v.now:0.;h.confirmed=confirmed?v.now:0.;
        unsigned was=s.sealed!=0.,had=s.first.serial;
        if(blocked || !relock_patch(g) || !relock_patch(p.pos) || hp!=p.health ||
           v.action==GU_TRAVEL)alder_clear(&s);
        else if(s.sealed){
            /* At the instant of the observation this is the PRE-follow
               bridge value. No bridge flag alone can create a near lock. */
            if(bridge){f.good=0;f.paused=true;}
            f.bridge=bridge;
            bool ok=alder_step(&s,v,p,g,hp,&f);
            if(!had && s.first.serial){++witness;printf("witness %u %u\n",p.serial,s.first.serial);}
            if(ok){
                ++decisions;printf("decision %u %u %u %u\n",p.serial,s.tip.serial,s.first.serial,s.second.serial);
                alder_clear(&s);continue;
            }
        }
        if(accepted && !after_bridge){
            f.good=3;f.bridge=0;f.paused=false;f.recovering=false;f.matched_at=v.now;
            bool readback=strong && !wrote && end_hp==hp && separation(end,g)<.05f;
            if(!blocked && alder_record(&s,&h,v,p,g,end,hp,readback)){
                ++near;
                if(s.sealed && s.near_count>=4 && s.close-s.start>=.20 &&
                   s.last_marker>s.first_marker)++armed;
            }
        }else if(accepted){f.good=0;f.paused=true;f.bridge=after_bridge;}
        if(was && !s.sealed){++expired;printf("expired %u\n",p.serial);}
    }
    printf("summary %u %u %u %u %u %u %u\n",rows,near,seals,armed,witness,decisions,expired);
    return 0;
}
