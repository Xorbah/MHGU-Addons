/* Loaded only by the isolated daylight expedition on the tested 0.22.2 build. */
static bool connected_hunt(void){
    uint32_t gc=word(0x1a8ca48);
    return gc && (word(gc+0x48)&0xffff)==0x0101;
}
static const float centres[][2]={FIELD_CENTRES};
/* Select a trail by its horizontal footprint and elevation before falling
   back to the nearest clearing. Long bends pass close to unrelated rooms. */
static const struct {
    float x,y,z,dx,dy,dz,invLength2,midpoint,radius2;
    int from,to;
} paths[]={FIELD_SEGMENTS};
static int region(float x,float y,float z){
    float score=1e30f;
    int trail=-1;
    for(unsigned k=0;k<sizeof paths/sizeof *paths;k++){
        float dx=x-paths[k].x,dz=z-paths[k].z;
        float t=(dx*paths[k].dx+dz*paths[k].dz)*paths[k].invLength2;
        if(t<0.f)t=0.f;
        if(t>1.f)t=1.f;
        dx-=t*paths[k].dx;
        dz-=t*paths[k].dz;
        float d=dx*dx+dz*dz;
        if(d>paths[k].radius2)continue;
        float dy=y-paths[k].y-t*paths[k].dy;
        if(dy>650.f||dy< -650.f)continue;
        d+=dy*dy;
        if(d<score){
            score=d;
            trail=t<paths[k].midpoint?paths[k].from:paths[k].to;
        }
    }
    if(trail>=0)return trail;
    if(z>6450 && x<900 && x>-6300)return 0;
    int r=1;
    float best=1e30f;
    for(int j=1;j<(int)(sizeof centres/sizeof *centres);j++){
        float dx=x-centres[j][0],dz=z-centres[j][1],d=dx*dx+dz*dz;
        if(d<best){best=d;r=j;}
    }
    return r;
}
static void chart(VkCommandBuffer cmd,float w,float h,float scale,float margin,int which){
    uint32_t sp=word(0x1a85b58);
    if(!sp||!connected_hunt())return;
    uint32_t pl=word(sp+0x1c+4*which);
    float p[3],q[4],m[3]={-500000,0,0};
    if(!pl||(word(pl+0x1054)&255)!=1||!guest(pl+0x40,p,sizeof p)||!guest(pl+0x50,q,sizeof q))return;
    uint32_t se=word(0x1a51fe0);
    for(int i=0;se && i<10;i++){
        uint32_t en=word(se+0x1c+i*4),info=en?word(en+0x1428):0;
        if(!info||(word(en+0x1054)&255)!=1||(word(info+0x1b6)&65535)>=10000||(int32_t)word(info+0x370)<=0)continue;
        if(guest(en+0x40,m,sizeof m))break;
    }
    int area=region(p[0],p[1],p[2]),target=m[0]<-100000?-1:region(m[0],m[1],m[2]);
    static int last=-1,monster=-1;
    if(last!=area||monster!=target||(trace&&*frame%120==0)){
        host->log("[field] %llu hunter %d %.0f %.0f %.0f monster %d %.0f %.0f %.0f\n",
          (unsigned long long)*frame,area,p[0],p[1],p[2],target,m[0],m[1],m[2]);
        last=area;monster=target;
    }
    float angle=atan2f(2*(q[0]*q[2]+q[3]*q[1]),1-2*(q[0]*q[0]+q[1]*q[1]));
    Params data={.rect={(w-margin-165*scale)/w,213*scale/h,164*scale/w,151*scale/h},
        .meter={p[0],p[2],m[0],m[2]},.icon=area,.eye=target,.pad={angle,4}};
    fnCmdPushConstants(cmd,layout,VK_SHADER_STAGE_VERTEX_BIT|VK_SHADER_STAGE_FRAGMENT_BIT,0,sizeof(data),&data);
    fnCmdDraw(cmd,6,1,0,0);
}
/* At the collision update, keep a large monster's root on the field side
   of the narrow camp entrance. Leave health, threat and actions to the game. */
static void camp_limit(uint32_t en,uint32_t info){
    if(!connected_hunt() || (word(en+0x1054)&255)!=1 || (word(info+0x1b6)&65535)>=10000)return;
    float p[3];
    if(!guest(info+0x40,p,sizeof p)||!(p[2]>5450 && p[0]<900 && p[0]>-5800 && p[2]<11500))return;
    static int logged;
    if(!logged){host->log("[field] large monster held below camp approach\n");logged=1;}
    float z=5450.f;
    // The pinned engine's status and actor transforms are synchronized each tick.
    memcpy((void*)(0x10000000000ull+info+0x48),&z,sizeof z);
    memcpy((void*)(0x10000000000ull+en+0x48),&z,sizeof z);
}

static unsigned field_nearby(void){
    if(!connected_hunt())return 0;
    uint32_t gc=word(0x1a8ca48),manager=word(0x1a85b58);
    unsigned n=word(gc+0x30);
    if(!manager||n>=4)return 0;
    uint32_t pl=word(manager+0x1c+n*4);
    float p[3];
    if(!pl||(word(pl+0x1054)&255)!=1||!guest(pl+0x40,p,sizeof p))return 0;
    unsigned mask=0;
    for(unsigned j=0;j<sizeof centres/sizeof *centres;j++){
        float dx=centres[j][0]-p[0],dz=centres[j][1]-p[2];
        if(dx*dx+dz*dz<12800.f*12800.f)mask|=1u<<j;
    }
    return mask|(1u<<region(p[0],p[1],p[2]));
}
