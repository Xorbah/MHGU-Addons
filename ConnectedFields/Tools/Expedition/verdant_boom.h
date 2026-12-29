/* Frontier follow camera. Only adjust the returned view's depth translation.
   The input lens, aim direction, FOV, hunter and collision state stay native. */
#ifndef VERDANT_BOOM_H
#define VERDANT_BOOM_H
#include <math.h>
static float verdant_smooth(float x) {
    if (x<=0.f) return 0.f;
    if (x>=1.f) return 1.f;
    return x*x*(3.f-2.f*x);
}
static float verdant_pull(const float eye[3],const float focus[3]) {
    /* Focus XYZ, backward bearing XZ, full/fade radii, maximum distance.
       Constrain the back-facing side of each obstruction. A camera already
       brought in by the game is never pushed back out. */
    static const float region[][8]={
        {37262,719,-11756,-.91f,-.42f,340,800,355},
        {51070,46,5640,-.333f,.943f,375,905,183},
        {51140,-3559,-5880,-.982f,-.19f,545,1150,310},
        {30720,-212,21455,.676f,.737f,625,1080,185},
        {-600,-149,4770,-.242f,.970f,300,725,490}
    };
    float x=eye[0]-focus[0], y=eye[1]-focus[1], z=eye[2]-focus[2];
    float h=hypotf(x,z), r=hypotf(h,y);
    if (!(h>=100.f && r>=175.f && r<=725.f && y<.17f*r)) return 0.f;
    float tilt=verdant_smooth((.162f-atan2f(y,h))/.108f);
    float pull=0.f;
    for (unsigned i=0;i<sizeof region/sizeof region[0];i++) {
        const float *q=region[i];
        float dy=fabsf(focus[1]-q[1]);
        if (r<=q[7] || dy>=420.f) continue;
        float d=hypotf(focus[0]-q[0],focus[2]-q[2]);
        if (d>=q[6]) continue;
        float dot=(x*q[3]+z*q[4])/h;
        float weight=verdant_smooth((q[6]-d)/(q[6]-q[5]))*
                     verdant_smooth((dot-.53f)/.36f)*verdant_smooth((420.f-dy)/205.f);
        pull=fmaxf(pull,weight*tilt*(r-q[7]));
    }
    return pull;
}
#ifndef VERDANT_TEST
static void verdant_view(uint32_t cam,uint32_t dest,float view[16]) {
    float v[15];
    if (!guest(cam+0x30,v,sizeof v) || v[1]!=16.f || v[3]!=50.f ||
        !(fabsf(v[2]-16.f/9.f)<.001f || fabsf(v[2]-*aspect)<.001f)) return;
    const float *eye=v+4,*up=v+8,*focus=v+12;
    float pull=verdant_pull(eye,focus);
    if (!(pull>.01f) || !connected_hunt()) return;

    /* Reject detached, cinematic and auxiliary cameras. Select the local
       hunter from the current slot even when processing a four-player hub. */
    uint32_t gc=word(0x1a8ca48),manager=word(0x1a85b58);
    if (!gc || !manager) return;
    uint32_t slot=word(gc+0x30);
    if (slot>=4) return;
    uint32_t pl=word(manager+0x1c+slot*4);
    float feet[3];
    if (!pl || !guest(pl+0x40,feet,sizeof feet) ||
        !(fabsf(focus[1]-feet[1]-170.f)<=90.f &&
          hypotf(focus[0]-feet[0],focus[2]-feet[2])<=190.f)) return;
    float back=0.f,vertical=0.f,length2=0.f;
    for (int i=0;i<3;i++) {
        float d=eye[i]-focus[i];
        length2+=d*d;
        back+=d*view[4*i+2];
        vertical+=up[i]*view[4*i+1];
    }
    float len=sqrtf(length2);
    if (!(fabsf(fabsf(back/len)-1.f)<.001f && fabsf(fabsf(vertical)-1.f)<.001f &&
          isfinite(view[14]) && fabsf(view[15]-1.f)<.001f)) return;
    /* The caller just read the complete native 4x4. Its corrected copy is
       also retained by combat projection for markers and damage numbers. */
    view[14]+=copysignf(pull,back);
    memcpy((void*)(0x10000000000ull+dest+56),&view[14],sizeof(float));
    if (trace && *frame%30==0)
        host->log("[verdant] frame %llu follow %.3f -> %.3f focus %.1f %.1f %.1f\n",
          (unsigned long long)*frame,len,len-pull,focus[0],focus[1],focus[2]);
}
#endif
#endif
