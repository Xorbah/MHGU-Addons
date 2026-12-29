/* Offline yaw-limited native jog replay. Uses real packed floor triangles.
 * No game functions or game writes. Link the host math library as needed.
 * The caller supplies local collision arrays via a temporary directory. */
#ifdef NDEBUG
#undef NDEBUG
#endif
#include <stdio.h>
#include <assert.h>
#include <stdlib.h>
#include <string.h>
#include "trek_route.h"
#include "trek_inputs.h"

#define COUNT(x) (sizeof(x)/sizeof((x)[0]))
#define TAU 6.2831853071795864769f
static float TURN;
static int upper_rim;
static bool east_shelf;
static float shelf5;
typedef struct {float a[3],b[3],c[3];} Tri;
typedef struct {int index,next;} Cell;
typedef struct {Tri faces[30000];int top[512][512];Cell ids[500000];int n;} Collision;
static Collision ground,wall;
static int bin(float a){int b=(int)floorf(a/500.f)+200;assert(b>=0&&b<512);return b;}
static void load(Collision *m,const char *name){
    FILE *fp=fopen(name,"rb");assert(fp);int n=(int)fread(m->faces,sizeof(Tri),30000,fp);
    assert(feof(fp)&&n>2000);fclose(fp);
    for(int i=0;i<n;i++){
        Tri t=m->faces[i];
        int x0=bin(fminf(t.a[0],fminf(t.b[0],t.c[0]))-.01f);
        int x1=bin(fmaxf(t.a[0],fmaxf(t.b[0],t.c[0]))+.01f);
        int z0=bin(fminf(t.a[2],fminf(t.b[2],t.c[2]))-.01f);
        int z1=bin(fmaxf(t.a[2],fmaxf(t.b[2],t.c[2]))+.01f);
        for(int x=x0;x<=x1;x++)for(int z=z0;z<=z1;z++){
            ++m->n;assert(m->n<(int)COUNT(m->ids));
            m->ids[m->n]=(Cell){i,m->top[x][z]};m->top[x][z]=m->n;
        }
    }
}
static bool floor_at(float *p,float previous){
    float best=1e9f,chosen=0,upper=-1e9f,lower=1e9f,highest=-1e9f;
    for(int k=ground.top[bin(p[0])][bin(p[2])];k;k=ground.ids[k].next){
        Tri *t=&ground.faces[ground.ids[k].index];
        float ux=t->b[0]-t->a[0],uz=t->b[2]-t->a[2],vx=t->c[0]-t->a[0],vz=t->c[2]-t->a[2];
        float dx=p[0]-t->a[0],dz=p[2]-t->a[2],det=ux*vz-uz*vx;
        float a=(dx*vz-dz*vx)/det,b=(dz*ux-dx*uz)/det;
        if(a<-.000001f||b<-.000001f||a+b>1.000001f)continue;
        float y=t->a[1]+a*(t->b[1]-t->a[1])+b*(t->c[1]-t->a[1]);
        if(fabsf(y-previous)<best){best=fabsf(y-previous);chosen=y;}
        if(y-previous<=24.f && y>upper)upper=y;
        lower=fminf(lower,y);
        highest=fmaxf(highest,y);
    }
    east_shelf=p[0]>4050 && p[0]<4650 && p[2]>3000 && p[2]<3600 && highest-lower>40.f;
    if(p[0]>=32200 && p[0]<=32650 && p[2]>=-12800 && p[2]<=-12100)
        shelf5=fmaxf(shelf5,highest-lower);
    if(best>36.f)return false;
    if(upper_rim && upper>chosen)chosen=upper;
    p[1]=chosen;return true;
}
static float dot3(const float *a,const float *b){return a[0]*b[0]+a[1]*b[1]+a[2]*b[2];}
static void cross3(float *r,const float *a,const float *b){
    for(int i=0;i<3;i++)r[i]=a[(i+1)%3]*b[(i+2)%3]-a[(i+2)%3]*b[(i+1)%3];
}
static bool wall_hit(const float *a,const float *b){
    for(int e=0;e<2;e++){
        const float *p=e?a:b;
        for(int k=wall.top[bin(p[0])][bin(p[2])];k;k=wall.ids[k].next){
            Tri *t=&wall.faces[wall.ids[k].index];float u[3],v[3],d[3],h[3],w[3],q[3];
            for(int j=0;j<3;j++){u[j]=t->b[j]-t->a[j];v[j]=t->c[j]-t->a[j];d[j]=b[j]-a[j];}
            cross3(h,d,v);float div=dot3(u,h);if(fabsf(div)<1e-7f)continue;
            for(int y=25;y<=225;y+=100){
                for(int j=0;j<3;j++)w[j]=a[j]-t->a[j];
                w[1]+=y;float l=dot3(w,h)/div;if(l<0||l>1)continue;
                cross3(q,w,u);float r=dot3(d,q)/div;if(r<0||l+r>1)continue;
                float s=dot3(v,q)/div;if(s>=0&&s<=1)return true;
            }
        }
    }
    return false;
}
static float heading(const float *p,const float *q){
    return atan2f(q[0]-p[0],q[2]-p[2])*65536.f/TAU;
}
static float angle(float target,float yaw){return remainderf(target-yaw,65536.f);}
typedef struct {int code,tick;float peak,p[3],s;int linked,extra;float dy,original;} Outcome;
static Outcome simulate(unsigned from,unsigned to,const float start[3],float yaw,float speed,int mode,int tape){
    float p[3];memcpy(p,start,sizeof p);
    TrekRoute r={0};Outcome result={0};
    shelf5=0;
    const float (*samples)[3]=from==5?series_22345:series_22150;
    int n=(int)(from==5?COUNT(series_22345):COUNT(series_22150));
    if(tape==3)for(int i=1;i<n;i++)
        result.original=fmaxf(result.original,fabsf(samples[i][1]-samples[i-1][1]));
    if(!trek_plan(&r,from,to,p)){result.code=1;goto done;}
    if(!isfinite(yaw)||mode>=5)yaw=heading(p,r.aim);
    mode%=5;
    for(int k=0;k<4500;k++){
        result.tick=k;
        float delta=angle(heading(p,r.aim),yaw);
        float step=(tape==1&&k<(int)COUNT(measured_steps))?measured_steps[k]:speed;
        if(tape==2&&k<(int)COUNT(sage_steps))step=sage_steps[k];
        if(tape==3){
            if(k+1<n)step=trek_dist(samples[k],samples[k+1]);
            else if(++result.extra<=6)step=34.5f;
            else{result.code=8;goto done;}
        }
        yaw+=fmaxf(-TURN,fminf(TURN,delta));
        /* Optional slow-turn controls only. The baseline uses the full
         * requested displacement even when the target is behind us. */
        if(mode==1)step*=fminf(1.f,fmaxf(0.f,cosf(delta*TAU/65536.f)));

        float y0=p[1];
        int count=(int)ceilf(step/(tape>=3?8.f:((from==1&&!r.joined)?4.f:12.f)));
        for(int j=0;j<count;j++){
            float q[3]={p[0]+sinf(yaw*TAU/65536.f)*step/count,p[1],
                        p[2]+cosf(yaw*TAU/65536.f)*step/count};
            if(!floor_at(q,p[1])){result.code=2;goto done;}
            if(from==1&&!r.joined&&east_shelf){result.code=7;goto done;}
            if(wall_hit(p,q)){result.code=3;goto done;}
            memcpy(p,q,sizeof p);
        }
        result.dy=fmaxf(result.dy,fabsf(p[1]-y0));
        if(!trek_advance(&r,p)){result.code=r.joined?5:4;goto done;}
        if(r.joined)result.peak=fmaxf(result.peak,r.offset);
        if(tape>=3&&from==5&&r.joined&&r.station>=1420.f)goto done;
        if(r.arrived)goto done;
    }
    result.code=6;
done:
    result.s=r.station;result.linked=r.joined;memcpy(result.p,p,sizeof p);
    return result;
}
static void row(unsigned from,unsigned to,int start,const float p[3],float yaw,float speed,int mode,int tape){
    Outcome o=simulate(from,to,p,yaw,speed,mode,tape);
    printf("%u,%u,%d,%.0f,%d,%d,%d,%d,%d,%.3f,%.3f,%.3f,%.3f,%.3f,%.3f,%.3f,%.3f,%d\n",
           from,to,start,speed,mode,tape,o.code,o.tick,o.linked,o.s,o.peak,o.p[0],o.p[1],o.p[2],
           o.dy,shelf5,o.original,o.extra);
}
int main(int argc,char **argv){
    if(argc!=3)return 2;
    TURN=strtof(argv[1],NULL);upper_rim=atoi(argv[2]);
    assert(TURN>0.f && TURN<5000.f);
    TrekRoute initial={0};
    assert(trek_plan(&initial,5,1,departure+2));
    assert(!initial.joined && initial.via==2 && initial.aim[0]==30700.f &&
           initial.aim[2]==-17700.f && initial.finish==TREK_ONE);
    load(&ground,"test_ground.bin");load(&wall,"test_walls.bin");
    unsigned areas[]={5,4,2,1};float speeds[]={20,35,52,65};
    int frames[]={0,1,2,3,4,5,6,7,8,9,10,11,12};
    float native[][4]={{32607.27f,793.70f,-12230.05f,53934},{30594.06f,823.21f,-14362.34f,53934},
                       {11058.79f,80.22f,1594.58f,53934},{11469.42f,15.70f,1169.47f,53934}};
    printf("from,to,frame,speed,mode,tape,code,tick,joined,station,peak_offset,x,y,z,max_step_y,shelf_gap,original_step_y,extra_steps\n");
    /* Local bend tests end at Area 5 or beyond the bend at s >= 1420.
     * Report additional modeled strides needed after the measured prefix. */
    row(1,5,22150,series_22150[0],0.f,0.f,5,3);
    row(5,1,22345,series_22345[0],0.f,0.f,5,3);
    for(unsigned i=0;i<COUNT(speeds);i++){
        row(1,5,22150,series_22150[0],0.f,speeds[i],5,4);
        row(5,1,22345,series_22345[0],0.f,speeds[i],5,4);
    }
    for(unsigned k=0;k<COUNT(speeds);k++)for(int mode=0;mode<=6;mode++){
        if(mode!=0 && mode!=5 && mode!=6)continue;
        for(unsigned a=0;a<COUNT(areas);a++)for(unsigned b=0;b<COUNT(areas);b++)if(a!=b){
            float p[3];trek_sample(trek_station(areas[a]),p);
            if(mode==0)row(areas[a],areas[b],0,p,NAN,speeds[k],mode,0);
        }
        for(unsigned i=0;i<COUNT(frames);i++){
            const float *v=measured_poses[frames[i]];
            row(5,2,(int)v[0],v+2,v[1],speeds[k],mode,0);
            if(frames[i]==0)row(5,2,(int)v[0],v+2,v[1],speeds[k],mode,1);
        }
        /* Record this 5 to 1 regression separately from the original set.
         * The prefix is a stress test from another recorded walk. */
        for(int tape=0;tape<2;tape++)
            row(5,1,(int)departure[0],departure+2,departure[1],speeds[k],mode,tape);
        if(mode==5)for(unsigned i=0;i<COUNT(reverse_start);i++)
            for(int tape=0;tape<2;tape++)
                row(1,5,-100-(int)i,reverse_start[i],0.f,speeds[k],mode,tape);
        if(mode==5)for(unsigned i=0;i<COUNT(oak_start);i++)
            for(int tape=0;tape<2;tape++)
                row(1,5,(int)oak_start[i][0],oak_start[i]+1,0.f,speeds[k],mode,tape);
        if(mode==5)for(unsigned i=0;i<COUNT(sage_start);i++)
            for(int tape=0;tape<(i==0?3:2);tape++)
                row(1,5,(int)sage_start[i][0],sage_start[i]+1,0.f,speeds[k],mode,tape);
        for(unsigned i=0;i<COUNT(native);i++)
            row(i<2?5:2,i<2?2:1,-1-(int)i,native[i],native[i][3],speeds[k],mode,0);
    }
    return 0;
}
