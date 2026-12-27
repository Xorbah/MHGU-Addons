// Brief damage history after the guest returns. Keep it below the map.
bool recapDigits(vec2 q,int value,int maxDigits){
    for(int i=0;i<maxDigits;i++){
        if(letter(value%10,q+vec2(10.*float(i),0)))return true;
        value/=10;
        if(value==0)break;
    }
    return false;
}
void damageRecap(){
    vec2 p=(pos/72.+1.)*vec2(158.,39.);
    float edge=min(min(p.x,316.-p.x),min(p.y,78.-p.y));
    edge=min(edge,(min(p.x,316.-p.x)+min(p.y,78.-p.y)-9.)*.707);
    if(edge<0.){color=vec4(0);return;}
    vec3 gold=vec3(.95,.76,.38),ink=vec3(.055,.085,.075);
    vec3 tone=mix(ink,vec3(.12,.17,.14),1.-p.y/78.);
    if(edge<3.)tone=edge<1.?ink:gold;
    const int title[11]=int[11](13,10,22,10,16,14,37,27,14,12,10); // DAMAGE RECA
    vec2 u=(p-vec2(17,12))/1.26;
    int i=int(floor(u.x/10.));
    if(i>=0 && i<12){
        int ch=i==11?25:title[clamp(i,0,10)];
        if(letter(ch,vec2(u.x-10.*float(i),u.y)))tone=gold;
    }
    vec2 v=(p-vec2(222,12))/1.26;
    if(recapDigits(v,hud.mark,3))tone=vec3(1.,.97,.83);
    const int hits[4]=int[4](17,18,29,28);
    for(int j=0;j<4;j++)if((j<3||hud.mark!=1)&&letter(hits[j],v-vec2(18.+float(j)*10.,0)))tone=vec3(.85,.88,.79);
    if(abs(p.y-36.)<.8 && p.x>14. && p.x<302.)tone=gold*.54;
    bool details=hud.gauge.x>0.;
    if(details){
        for(int j=0;j<min(4,hud.mark);j++){
            int val=int(hud.gauge[j]);
            int digits=val>9999?5:val>999?4:val>99?3:val>9?2:1;
            float s=digits<=3?1.42:digits==4?1.16:.95;
            vec2 at=vec2(36.+48.*float(j),56.);
            if(recapDigits((p-at)/s+vec2(4.-5.*float(digits-1),6.),val,5))tone=vec3(.81,.92,1.);
            if(j>0 && abs(p.x-at.x+24.)+abs(p.y-56.)<2.7)tone=gold;
        }
    }else{
        const int total[5]=int[5](29,24,29,10,21);
        for(int j=0;j<5;j++)if(letter(total[j],(p-vec2(18.+14.*float(j),47.))/1.4))tone=vec3(.81,.92,1.);
    }
    if(abs(p.x-205.)<1. && p.y>43. && p.y<69.)tone=gold*.7;
    if(recapDigits((p-vec2(283,45))/1.8,hud.icon,5))tone=gold;
    color=vec4(tone,.96*hud.pad.x);
}
