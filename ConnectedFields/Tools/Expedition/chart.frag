// Field diagram in the upper right. The red arrow points in the hunter's heading.
const vec2 nodes[12]=vec2[12](MAP_NODES);
vec2 location(vec2 xz){ vec2 p=(xz-vec2(35500.,3500.))*vec2(.00303,.00286); return mix(p,nodes[0],smoothstep(5300.,8200.,xz.y)*(1.-smoothstep(0.,1500.,xz.x))); }
const ivec2 links[18]=ivec2[18](MAP_LINKS);
const vec4 roads[SEGMENT_COUNT]=vec4[SEGMENT_COUNT](MAP_SEGMENTS);
const int roadLink[SEGMENT_COUNT]=int[SEGMENT_COUNT](MAP_OWNERS);
void mapPanel(){
    vec2 p=pos*vec2(147.,108.)/72.;
    vec3 brass=vec3(.81,.66,.36),dark=vec3(.033,.060,.055),light=vec3(.98,.94,.78);
    vec2 edge=abs(p)-vec2(143.,103.);
    float sd=max(max(edge.x,edge.y),edge.x+edge.y+10.);
    if(sd>0.)discard;
    vec3 c=mix(dark,vec3(.090,.135,.125),smoothstep(0.,120.,length(p)));
    if(sd>-3.5)c=sd< -1.&&sd>-2.7?brass:dark;
    float r=10000.,activeLine=10000.;
    for(int i=0;i<SEGMENT_COUNT;i++){
        ivec2 k=links[roadLink[i]];
        float d=seg(p,roads[i].xy,roads[i].zw);
        r=min(r,d);
        bool drop=k.x==10&&k.y==3;
        if(k.x==hud.icon||(!drop&&k.y==hud.icon)) activeLine=min(activeLine,d);
    }
    c=mix(c,activeLine<2.?brass:vec3(.40,.48,.38),1.-smoothstep(1.05,1.95,r));
    for(int i=0;i<12;i++){
        vec2 v=p-nodes[i];float d=length(v);
        if(d>13.)continue;
        bool current=i==hud.icon;
        vec3 fill=current?vec3(.905,.726,.382):i==0?vec3(.155,.36,.34):vec3(.165,.24,.185);
        c=mix(c,current?light:brass,1.-smoothstep(10.2,11.2,d));
        c=mix(c,fill,1.-smoothstep(8.6,9.7,d));
        if(i==0){
            if(abs(v.x)<6.&&abs(v.y-1.)<4.&&abs(v.x)<(v.y+5.)*.72)c=current?dark:light;
        }else{
            float glyphD=figure((v-vec2(i>=10?3.8:0.,0.))*1.88,i%10);
            if(i>=10)glyphD=min(glyphD,figure((v+vec2(4.3,0.))*1.88,1));
            c=mix(c,current?dark:light,1.-smoothstep(.95,2.35,glyphD));
        }
    }
    // Show only one traversable direction at the cliff.
    vec2 arrow=p-vec2(21.,70.);
    if(abs(arrow.y)<3.7&&abs(arrow.x-abs(arrow.y))<1.25)c=light;
    if(hud.mark>=0){
        vec2 m=p-location(hud.gauge.zw);
        float d=abs(m.x)+abs(m.y);
        if(d<6.)c=d<3.6?vec3(1.,.44,.16):dark;
    }
    vec2 v=p-location(hud.gauge.xy);
    vec2 a=vec2(sin(hud.pad.x),cos(hud.pad.x));
    float tail=dot(v,a),side=abs(dot(v,vec2(a.y,-a.x)));
    float d=max((tail-7.5)*.5+side,-tail-3.5-side*.35);
    if(d<1.7)c=d<.1?vec3(1.,.2,.105):dark;
    if(p.y>79.&&p.y<95.){
        int title[8]=int[8](10,27,14,10,37,hud.icon>=10?1:37,hud.icon%10,37);
        const int camp[8]=int[8](37,37,12,10,22,25,37,37);
        int k=int(floor((p.x+40.)/10.));
        if(k>=0&&k<8&&letter(hud.icon==0?camp[k]:title[k],vec2(mod(p.x+40.,10.),p.y-81.)))c=light;
    }
    color=vec4(c,1.);
}
