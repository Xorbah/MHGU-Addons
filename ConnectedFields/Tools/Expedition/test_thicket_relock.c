/* Recorded Area 5 stale playback. Host publications and nearby guest
   draws stand in for unlogged synchronous positions. Fresh receipt and
   actor/status agreement are modeled. The corrected position feeds the
   next step. The game can still overwrite it on a later tick. */

#include <stdint.h>
#include <stdbool.h>
#include <stdio.h>
#include <math.h>
#include <string.h>
#include <stdlib.h>
#define CHECK(x) do { if(!(x)){fprintf(stderr,"line %d: %s\n",__LINE__,#x);exit(2);} }while(0)
#include "relock_bridge.h"
enum { GU_TRAVEL=0x6402 };
#include "thicket_relock.h"
enum { ACTOR=37, INFO=901, EPOCH=1948230522, ID=71 };
typedef struct {FieldSample p;double now;unsigned hp,party;float guest[3];} Row;
static const Row checks[]={
{{18477,719,ID,{31551.34,751.32,-13281.12},1948984.674312},1948984.6918120,746,1,{32818.52,789.11,-13847.90}},
{{18478,719,ID,{31337.06,754.18,-13122.80},1948984.702653},1948984.7289530,746,1,{32818.52,789.11,-13847.90}},
{{18480,719,ID,{31134.80,756.20,-13235.24},1948984.758609},1948984.7609090,746,0,{32818.52,789.11,-13847.90}},
{{18482,719,ID,{30949.30,762.38,-13354.77},1948985.120555},1948985.2710550,746,1,{32818.52,789.11,-13847.90}},
{{18485,719,ID,{30770.30,777.11,-13439.49},1948985.536603},1948985.6745030,746,1,{32818.51,789.11,-13847.90}},
{{18492,719,ID,{30672.16,780.46,-13474.72},1948986.729984},1948986.7794840,746,1,{32818.51,789.11,-13847.90}},
{{18495,719,ID,{30697.69,779.95,-13466.21},1948987.468294},1948987.4932940,746,1,{32818.50,789.12,-13847.91}},
{{18496,719,ID,{30652.57,782.46,-13521.26},1948987.493710},1948987.5190100,746,1,{32818.49,789.12,-13847.91}},
{{18497,719,ID,{30672.89,780.47,-13474.67},1948987.584880},1948987.6049800,746,1,{32818.49,789.12,-13847.91}},
{{18498,719,ID,{30652.74,781.02,-13492.15},1948987.625017},1948987.6330170,746,1,{32818.49,789.12,-13847.91}},
{{18501,719,ID,{30658.20,780.49,-13479.75},1948987.727596},1948987.7694960,746,1,{32818.49,789.12,-13847.91}},
{{18502,719,ID,{30652.98,780.75,-13486.63},1948987.802594},1948987.8076940,746,1,{32818.49,789.12,-13847.92}},
{{18503,719,ID,{30664.69,780.49,-13477.55},1948987.835699},1948987.8718990,746,1,{32818.49,789.12,-13847.92}},
{{18504,719,ID,{30653.02,780.64,-13484.46},1948987.927367},1948987.9633670,746,1,{32818.49,789.12,-13847.92}},
{{18506,719,ID,{30653.10,781.20,-13495.77},1948988.076527},1948988.0955270,746,1,{32816.38,789.38,-13847.37}},
{{18507,719,ID,{30656.31,780.50,-13480.41},1948988.146774},1948988.1624740,746,1,{32816.38,789.38,-13847.37}},
{{18509,719,ID,{30662.32,780.49,-13478.38},1948988.261144},1948988.2641440,746,1,{32816.38,789.38,-13847.37}},
{{18510,719,ID,{30653.13,780.95,-13490.66},1948988.284867},1948988.2978670,746,1,{32816.38,789.38,-13847.37}},
{{18511,719,ID,{30656.35,780.50,-13480.41},1948988.358010},1948988.3706100,746,1,{32816.38,789.38,-13847.37}},
{{18513,719,ID,{30658.44,780.49,-13479.70},1948988.426284},1948988.4336840,746,1,{32816.38,789.38,-13847.37}},
{{18516,719,ID,{30653.12,780.74,-13486.38},1948988.530054},1948988.5435540,746,1,{32816.38,789.38,-13847.37}},
{{18517,719,ID,{30657.44,780.50,-13480.04},1948988.563886},1948988.5755860,746,1,{32816.38,789.38,-13847.37}},
{{18518,719,ID,{30653.12,780.77,-13486.91},1948988.598187},1948988.6180870,746,1,{32816.38,789.38,-13847.37}},
{{18519,719,ID,{30657.28,780.49,-13480.10},1948988.658915},1948988.6833150,746,1,{32816.38,789.38,-13847.37}},
{{18520,719,ID,{30653.13,780.91,-13489.77},1948988.694324},1948988.7181240,746,1,{32816.38,789.38,-13847.37}},
{{18523,719,ID,{30659.19,780.49,-13479.45},1948988.803910},1948988.8178100,746,1,{32816.38,789.38,-13847.37}},
{{18524,719,ID,{30653.12,780.78,-13487.20},1948988.859429},1948988.8935290,746,1,{32816.38,789.38,-13847.37}},
{{18526,719,ID,{30653.13,780.87,-13489.03},1948988.925054},1948988.9322540,746,1,{32816.38,789.38,-13847.37}},
{{18527,719,ID,{30656.70,780.50,-13480.30},1948988.960669},1948988.9699690,746,1,{32816.38,789.38,-13847.37}},
{{18529,719,ID,{30662.43,780.49,-13478.34},1948989.058716},1948989.0709160,746,1,{32816.38,789.38,-13847.37}},
{{18530,719,ID,{30653.11,780.68,-13485.24},1948989.091668},1948989.1049680,746,1,{32816.38,789.38,-13847.37}},
};
static const float stale[]={32818.56f,789.20f,-13848.24f};
static const float first[]={32663.26f,784.00f,-13886.41f};
static const float next[]={32511.19f,791.18f,-13923.78f};
static const float restored[]={32450.60f,778.04f,-13938.66f};
static ThicketRelock armed(int mode){
    ThicketRelock w={0};
    FieldSample p={18469,719,ID,{32443.87f,776.65f,-13940.32f},1948982.574459};
    relock_record(&w,ACTOR,INFO,EPOCH,p,p.time+.0138,5890,stale,
                  mode==1?719:746,first,719,mode!=2);
    CHECK(!w.sealed);
    p.serial=18471;p.time=1948982.680577;
    relock_record(&w,ACTOR,INFO,EPOCH,p,p.time+.0011,6402,first,719,next,719,true);
    CHECK(!w.sealed);
    p.serial=18472;p.time=1948982.725407;
    relock_record(&w,ACTOR,INFO,EPOCH,p,p.time+.035,6402,next,719,
                  mode==3?next:restored,719,mode!=4);
    if(!mode)CHECK(w.sealed);
    if(mode!=5)relock_pause(&w,ACTOR,INFO,EPOCH,p,p.time+(mode==6?.31:.2287),6402,mode!=7);
    return w;
}
static void run(int mode){
    ThicketRelock w=armed(mode<8?mode:0);
    FollowState f={0};
    float pos[3]={0};unsigned grants=0;
    for(size_t i=0;i<sizeof checks/sizeof checks[0];i++){
        Row r=checks[i];FieldSample p=r.p;double t=r.now;
        if(!grants)memcpy(pos,r.guest,sizeof pos);
        uint32_t en=ACTOR,info=INFO,epoch=EPOCH,hp=r.hp,act=514;
        bool support=r.party;
        if(p.serial==18518){
            switch(mode){
            case 8:en++;break;
            case 9:info++;break;
            case 10:epoch++;break;
            case 11:p.id++;break;
            case 12:p.health--;break;
            case 13:hp--;break;
            case 14:act=GU_TRAVEL;break;
            case 15:support=false;break;
            case 16:pos[2]+=25;break;
            case 17:p.pos[1]=1100;break;
            case 18:t=p.time+.065;break;
            case 19:t=p.time-.001;break;
            case 20:p.serial--;break;
            case 21:continue;
            case 22:w.sealed-=1.;break;
            case 23:p.pos[0]+=95;break;
            case 24:relock_clear(&w);break;
            }
        }
        if(mode==25 && p.serial>=18516){
            double d=(p.serial-18516)*.025;
            p.time=1948988.530054+d;t=p.time+.010;
        }
        bool permitted=relock_step(&w,&f,en,info,epoch,p,t,act,pos,hp,support);
        float before=separation(pos,p.pos);
        if(mode && p.serial<=18520)CHECK(!permitted);
        if(mode && p.serial>=18520)break;
        bool accepted=follow_sample(&f,p,t,ID,pos,&hp,r.party,permitted);
        if(!permitted){
            CHECK(!accepted);
            continue;
        }
        if(!grants)CHECK(p.serial==18520 && w.run==5);
        CHECK(accepted && f.bridge>=5 && hp==746);
        float after=separation(pos,p.pos);
        CHECK(after<before && before-after<=160.01f);
        memcpy(w.output,pos,sizeof pos);
        printf("%u %.2f %.2f %u\n",p.serial,before,after,hp);
        grants++;
        CHECK(!relock_step(&w,&f,en,info,epoch,p,t+.001,act,pos,hp,true));
        if(after<FOLLOW_NEAR)break;
    }
    if(!mode)CHECK(grants>=5 && f.matched_at==0.);
}
int main(void){
    for(int m=1;m<=25;m++)run(m);
    run(0);
    return 0;
}
