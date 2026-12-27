/* Run one recorded approach through independent copies of the real policy.
   Decisions never alter a later host or guest observation. */
#ifdef NDEBUG
#error The arrival replay requires assertions
#endif
#include <assert.h>
#include <math.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include "replica.h"
#include "migration.h"
#include "arrivals.h"

enum Trial { BASE, NO_CONTACT, NO_MATCH, WRONG_ACTION, WRONG_GROUND,
             NEW_ID, STALE, NO_LANDING_CONTACT, TRIALS };

int main(void){
    (void)follow_sample;
    (void)migration;
    Migration states[TRIALS]={0};
    unsigned serial,hp,ground,previous=0;
    double published,now;
    float x,y,z,guest[3];
    int n;
    while((n=scanf("%u %u %lf %lf %f %f %f %f %f %f %u",
                    &serial,&hp,&published,&now,&x,&y,&z,
                    guest,guest+1,guest+2,&ground))!=EOF){
        assert(n==11 && serial>previous && ground<=1);
        previous=serial;
        printf("%u",serial);
        for(int test=BASE;test<TRIALS;test++){
            FieldSample p={.serial=serial,.health=hp,.id=7,.pos={x,y,z},.time=published};
            bool matched=test!=NO_MATCH;
            bool agree=test!=NO_CONTACT && !(ground && test==NO_LANDING_CONTACT);
            unsigned action=test==WRONG_ACTION ? 0x0202 : GU_TRAVEL;
            if(ground){
                if(test==WRONG_GROUND)p.pos[2]+=4000.f;
                if(test==NEW_ID)p.id++;
                if(test==STALE)p.time=now-.181;
            }
            int move=field_travel(&states[test],p,now,action,guest,matched,agree);
            assert(move>=TRAVEL_NONE && move<=TRAVEL_REWIND);
            printf(" %d",move);
        }
        putchar('\n');
    }
    assert(previous && !ferror(stdin));
    return 0;
}
