/* Exercise the actual follower on measured positions with a controlled
   interruption. The target stays still after updates resume. */
#ifdef NDEBUG
#error The movement replay needs active assertions
#endif
#include <assert.h>
#include <math.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include "replica.h"

int main(void){
    float pos[3],owner[3];
    unsigned hp;
    double stall;
    int tests=0;
    while(scanf("%lf %u %f %f %f %f %f %f",&stall,&hp,
                &pos[0],&pos[1],&pos[2],&owner[0],&owner[1],&owner[2])==8){
        assert(stall>.45 && stall<4.);
        uint32_t health=hp;
        FollowState state={0};
        FieldSample p={.id=7,.health=hp};
        for(unsigned j=0;j<3;j++)p.pos[j]=pos[j];
        for(int i=1;i<=3;i++){
            p.serial=i;p.time=1.+i/30.;
            bool ok=follow_sample(&state,p,p.time+.005,7,pos,&health,true);
            assert(ok==(i==3));
        }
        float initial=separation(pos,owner),gap=initial,largest=0;
        assert(initial>1400.f && initial<3600.f);
        assert(!follow_sample(&state,p,p.time+stall,7,pos,&health,false));
        assert(separation(pos,owner)==initial && health==hp);
        for(unsigned j=0;j<3;j++)p.pos[j]=owner[j];
        p.time+=stall;
        unsigned first=0,near=0,settled=0;
        for(unsigned frame=1;frame<=60;frame++){
            p.serial++;p.time+=1./30.;
            float before=gap;
            bool accepted=follow_sample(&state,p,p.time+.005,7,pos,&health,true);
            gap=separation(pos,owner);
            if(before-gap>largest)largest=before-gap;
            assert(health==hp && gap<=before+.01f && largest<=160.01f);
            if(accepted && !first)first=frame;
            if(gap<1400.f && !near)near=frame;
            if(gap<=12.01f && !settled)settled=frame;
        }
        assert(first>=5 && first<near && near<settled && settled<30);
        printf("%.3f %.3f %.3f %u %u %u\n",initial,gap,largest,first,near,settled);
        tests++;
    }
    assert(feof(stdin) && tests);
}
