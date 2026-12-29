/* cc -std=c11 -Wall -Wextra -Werror test_verdant_boom.c -lm -o test_boom */
#define VERDANT_TEST
#include "verdant_boom.h"
#include <assert.h>
#include <stdio.h>

static float readback(const float center[3], float ux,float uz,float length,float pitch) {
    float c=length*cosf(pitch)/hypotf(ux,uz);
    float eye[]={center[0]+ux*c,center[1]+length*sinf(pitch),center[2]+uz*c};
    return length-verdant_pull(eye,center);
}

int main(void){
    const float rows[][6]={
        {37262.8f,719.2f,-11756.7f,-445,-206,355},
        {51053.5f,50.6f,5695.f,-163,462,183},
        {51087.5f,38.6f,5589.5f,-163,462,183},
        {51175.5f,-3558.8f,-6255.7f,-481,-93,310},
        {51103.9f,-3558.8f,-5514.8f,-481,-93,310},
        {30912.1f,-225.1f,21148.f,368,323,185},
        {-600.f,-149.f,4770.f,-.242f,.970f,490}
    };
    for (unsigned i=0;i<sizeof rows/sizeof rows[0];i++){
        const float *p=rows[i];
        float x=p[3],z=p[4],cap=p[5];
        assert(fabsf(readback(p,x,z,490.f,-.008f)-cap)<.002f);
        assert(fabsf(readback(p,x,z,700.f,-.06f)-cap)<.002f);
        assert(readback(p,x,z,490.f,.1722f)==490.f);
        assert(readback(p,-x,-z,490.f,0.f)==490.f);
        assert(readback(p,x,z,cap-6.f,0.f)==cap-6.f);
        float away[]={p[0],p[1]+700.f,p[2]};
        assert(readback(away,x,z,490.f,0.f)==490.f);
        float previous=cap;
        for (int n=0;n<=200;n++){
            float r=readback(p,x,z,490.f,.001f*n);
            /* Packed 51k world coordinates round the eye to ~0.004. */
            assert(r>=previous-.006f && r-previous<4.4f && r<=490.f);
            previous=r;
        }
    }
    float bad[]={NAN,0,1}, zero[]={0,0,0};
    assert(verdant_pull(bad,rows[0])==0.f);
    assert(verdant_pull(zero,zero)==0.f);
    puts("Verified cap, pitch, heading, floor separation, easing and invalid vectors.");
    return 0;
}