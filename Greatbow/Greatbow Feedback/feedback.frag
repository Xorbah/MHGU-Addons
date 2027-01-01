#version 450
layout(push_constant) uniform Data { vec4 rect; vec4 gauge; uvec4 letters[4]; vec4 timing; } hud;
layout(location=0) in vec2 pos;
layout(location=0) out vec4 result;

bool label(vec2 p,int start){
    ivec2 cell=ivec2(floor(p*.5));
    if(cell.x<0 || cell.x>=48 || cell.y<0 || cell.y>=6 || cell.x%6==5)return false;
    int i=start+cell.x/6;
    return (hud.letters[i/4][i%4] & (1u << (29-5*cell.y-cell.x%6)))!=0u;
}
float diamond(vec2 p){return abs(p.x)+abs(p.y);}
void main(){
    vec2 p=pos;
    int mode=int(hud.gauge.y),guard=int(hud.gauge.z);
    float flash=hud.gauge.w;
    vec3 ivory=vec3(1,.935,.74),jade=vec3(.38,1,.86),iron=vec3(.62,.65,.66);
    vec3 hot=mode==2?vec3(1,.8,.24):mode==3?vec3(1,.46,.12):
             mode==4?vec3(1,.23,.18):mode==0?ivory:vec3(.48,.84,1);
    if(hud.timing.y>0.)hot=vec3(1.,.74,.38);
    vec3 edge=flash>0.?jade:guard==1?vec3(.48,.84,1):guard==2?jade:
              guard==4?vec3(.92,.75,.47):guard>=3?iron:ivory;
    float rim=max(abs(p.y)-26.,abs(p.x)+abs(p.y)*.62-166.);
    vec2 q=p-vec2(42,0);
    float wave=abs(diamond(q)-(16.+(1.-flash)*30.));
    if(rim>0.){
        if(flash>0. && wave<2.){result=vec4(jade,flash);return;}
        discard;
    }
    vec3 ink=mix(vec3(.026,.045,.055),vec3(.09,.145,.16),clamp(.5-p.y/50.,0.,1.));
    vec3 col=ink;
    if(rim>-2.)col=vec3(.04,.026,.014);
    else if(rim>-4.)col=mix(vec3(.73,.59,.35),jade,flash);
    if(abs(p.x-16.)<1. && abs(p.y)<16.)col=vec3(.5,.42,.28);
    if(diamond(vec2(abs(p.x)-154.,p.y))<5.)col=ivory;
    // A broadhead advances along the shaft. A second barb appears at full draw.
    float tip=-132.+126.*clamp(hud.gauge.x,0.,1.);
    if(p.x>=-136. && p.x<2. && abs(p.y-10.)<=4.)col=vec3(.25,.25,.22);
    if(p.x>=-136. && p.x<tip && abs(p.y-10.)<=2.)col=hot;
    if(abs(p.y-10.)<6. && abs(p.x-tip+abs(p.y-10.))<2.5)col=hot;
    if(mode>=2 && abs(p.y-10.)<6. && abs(p.x-tip+10.+abs(p.y-10.))<2.)col=hot;
    if(mode>=3 && mode<=4 && p.x>-136. && p.x<-26. && abs(p.y-10.)<3. &&
       mod(p.x+p.y,14.)<4.)col=ink;
    // Brass ticks bracket the early-release point. Two jade chevrons
    // identify passive armor separately from the paid Brace shield.
    float notch=-132.+126.*hud.timing.x;
    if(hud.timing.x>0. && abs(p.x-notch)<1.5 && abs(abs(p.y-10.)-6.)<2.)
        col=hud.timing.y>0.?ivory:vec3(.87,.65,.38);
    if(hud.timing.z>0. && abs(p.x+18.)<=8. &&
       abs(abs(p.y+8.-.55*abs(p.x+18.)+2.)-3.5)<1.6)col=jade;
    if(label(p-vec2(-136,-14),0))col=hot;
    if(mode==2 && diamond(p-vec2(-18,-8))<7.)col=ivory;
    if((mode==3 || mode==4) && abs(p.x+18.)<2. &&
       ((p.y>=-16. && p.y<-6.) || (p.y>=-4. && p.y<0.)))col=hot;
    // Shield outline, solid guard, or a visibly crossed spent shield.
    float shield=max(max(abs(q.x)-11.,abs(q.y)-13.),abs(q.x)+q.y-14.);
    if(shield<0. && (shield>=-3. || guard==1 || guard==2))col=edge;
    if(guard>=3 && guard!=4 && abs(abs(q.x)-abs(q.y))<2. && abs(q.x)<8.)col=edge;
    if(guard==4 && abs(q.y)<2. && abs(q.x)<7.)col=edge;
    if(flash>0.){
        col+=jade*flash*.58*exp(-length(q)*.032);
        if(wave<2. || min(abs(q.x),abs(q.y))+.10*length(q)<2.6)col=mix(col,ivory,flash);
    }
    if(label(p-vec2(62,-6),8))col=edge;
    result=vec4(col,rim<-4. && all(equal(col,ink))?.87:1.);
}
