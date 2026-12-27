#version 450
layout(push_constant) uniform Data { vec4 rect; vec4 gauge; int icon; int mark; vec2 pad; } hud;
layout(location=0) in vec2 pos;
layout(location=0) out vec4 color;
float seg(vec2 q,vec2 a,vec2 b){
    vec2 p=q-a,v=b-a;return length(p-v*clamp(dot(p,v)/dot(v,v),0.,1.));
}
float box(vec2 q,vec2 center,vec2 size){vec2 d=abs(q-center)-size;return max(d.x,d.y);}
float glyph(vec2 p,int id){
    if(id==32){
        vec2 t=vec2(abs(p.x),p.y);
        float head=length(vec2(p.x*.83,p.y-4.))-16.;
        float ear=max(abs(t.x-14.-.18*t.y)+.42*(-t.y)-11.,max(-23.-t.y,t.y));
        float face=min(head,ear);
        face=max(face,3.-length(vec2(t.x-8.,(t.y-2.)*.72)));
        face=max(face,2.-length(vec2(t.x*.7,t.y-9.)));
        return min(face,min(seg(t,vec2(14,6),vec2(24,4)),seg(t,vec2(13,10),vec2(23,14)))-1.5);
    }
    // Distinct compact silhouettes in a 40 x 40 drawing area.
    vec2 q=mat2(.707,.707,-.707,.707)*p;
    float d=seg(q,vec2(-19,0),vec2(17,0))-1.8;
    if(id==26||id==9){
        vec2 t=vec2(p.x,abs(p.y));
        float stave=seg(t,vec2(0,0),vec2(7,9))-2.5;
        stave=min(stave,seg(t,vec2(7,9),vec2(4,17))-2.);
        if(id==26){
            stave=min(stave,seg(t,vec2(7,9),vec2(11,14))-2.5);
            stave=min(stave,seg(t,vec2(5,17),vec2(1,18))-1.8);
        }
        float string=seg(t,vec2(4,17),vec2(-14,0))-.7;
        float arrow=min(seg(t,vec2(-18,0),vec2(18,0))-1.5,seg(t,vec2(12,5),vec2(19,0))-1.5);
        return min(min(stave,string),arrow);
    }
    if(id==4||id==5){
        return min(min(box(q,vec2(1,0),vec2(17,id==4?4:2.3)),box(q,vec2(-9,4),vec2(3,7))),box(q,vec2(4,-5),vec2(6,1.7)));
    }
    if(id==2||id==11){
        if(id==11)return min(d,abs(length(q-vec2(9,0))-7.)-2.6);
        return min(d,box(q,vec2(9,0),vec2(7,11)));
    }
    if(id==3||id==8||id==12||id==24){
        d=min(d,abs(q.y)+.53*abs(q.x-12.)-5.);
        if(id==8||id==24)d=min(d,box(q,vec2(5,-4),vec2(10,2)));
        if(id==12)d=min(d,abs(length(p-vec2(-9,-8))-4.)-1.6);
        if(id==3||id==8)d=min(d,box(p,vec2(9,9),vec2(6,6)));
        return d;
    }
    if(id==10||id==25){
        vec2 t=vec2(abs(p.x),p.y);
        vec2 v=mat2(.86,.5,-.5,.86)*(t-vec2(8,0));
        if(id==25)return min(box(v,vec2(0,0),vec2(3,15)),box(v,vec2(-4,5),vec2(5,1.8)));
        return min(box(v,vec2(0,-4),vec2(3,11)),min(box(v,vec2(0,10),vec2(1.6,6)),box(v,vec2(0,6),vec2(6,1.5))));
    }
    if(id==7||id==13)return min(d,max(abs(q.y)-12.,abs(q.x-9.)-.4*abs(q.y)-3.));
    if(id==1)d=min(d,abs(length(p-vec2(8,7))-7.)-2.);
    d=min(d,box(q,vec2(-8,0),vec2(1.6,7.5)));
    return min(d,box(q,vec2(4,0),vec2(10.5,id==0?5.2:2.6)));
}
// Outlined numerals with slanted stems, scaled in the same units as the HUD.
float oval(vec2 p,vec2 radii){return (length(p/radii)-1.)*min(radii.x,radii.y);}
float figure(vec2 p,int d){
    p.x+=.085*p.y;
    float top=oval(p+vec2(0,5),vec2(5,5));
    float bottom=oval(p-vec2(0,5),vec2(5,5));
    float right=seg(p,vec2(5,-5),vec2(5,5));
    if(d==0)return abs(length(vec2(p.x,max(abs(p.y)-4.5,0.)))-5.25);
    if(d==1)return min(min(seg(p,vec2(-4,-6.5),vec2(1,-10)),seg(p,vec2(1,-10),vec2(1,10))),seg(p,vec2(-4,10),vec2(5,10)));
    if(d==2)return min(min(max(abs(top),p.y+5.),seg(p,vec2(5,-5),vec2(4,-2))),min(seg(p,vec2(4,-2),vec2(-5,10)),seg(p,vec2(-5,10),vec2(5,10))));
    if(d==3){
        vec2 u=vec2(p.x,abs(p.y));
        float arc=abs(length(u-vec2(0,5))-5.);
        return min(u.x<0.?min(length(u),length(u-vec2(0,10))):arc,
                   min(seg(u,vec2(0,10),vec2(-4.8,8.1)),seg(u,vec2(0),vec2(-1.7,0))));
    }
    if(d==4)return min(seg(p,vec2(3,-10),vec2(3,10)),min(seg(p,vec2(3,-10),vec2(-6,4)),seg(p,vec2(-6,4),vec2(6,4))));
    if(d==5){
        float arc=p.x<0.?min(seg(p,vec2(0,10),vec2(-4.5,8.2)),seg(p,vec2(0,-1),vec2(-5,-1))):
                         abs(length(p-vec2(0,4.5))-5.5);
        return min(arc,min(seg(p,vec2(5,-10),vec2(-4,-10)),seg(p,vec2(-4,-10),vec2(-5,-1))));
    }
    if(d==6)return min(abs(bottom),min(seg(p,vec2(-5,-5),vec2(-5,5)),max(abs(top),p.y+6.)));
    if(d==7)return min(seg(p,vec2(-5,-10),vec2(5,-10)),seg(p,vec2(5,-10),vec2(-3,10)));
    if(d==8)return min(abs(top),abs(bottom));
    return min(abs(top),min(right,max(abs(bottom),6.-p.y)));
}
void number(){
    vec2 p=pos*vec2(hud.gauge.x,18.)/72.;
    float dist=99.;
    int value=hud.icon;
    for(int i=0;i<hud.mark;i++){
        float x=(float(hud.mark-1)*.5-float(i))*18.;
        dist=min(dist,figure(p-vec2(x,0),value%10));
        value/=10;
    }
    float aa=clamp(.7/hud.gauge.w,.3,1.3);
    float edge=1.-smoothstep(4.1-aa,4.1+aa,dist);
    vec3 face=mix(vec3(1.,1.,.94),vec3(1.,.74,.26),smoothstep(-4.,12.,p.y));
    if(hud.pad.x==1.)face=mix(vec3(.95,1.,1.),vec3(.24,.83,1.),smoothstep(-8.,9.,p.y));
    if(hud.pad.x==2.)face=mix(vec3(1.,.92,.53),vec3(1.,.33,.08),smoothstep(-8.,9.,p.y));
    color=vec4(mix(vec3(.075,.042,.026),face,1.-smoothstep(2.05-aa,2.05+aa,dist)),edge*hud.gauge.y);
}

// A small pixel alphabet keeps the status panel independent of game fonts.
const uint letters[38]=uint[38](0x699996u,0x262227u,0xE1168Fu,0xE1611Eu,0x99F111u,0xF8E11Eu,0x68E996u,0xF12244u,0x696996u,0x699716u,0x699F99u,0xE9E99Eu,0x798897u,0xE9999Eu,0xF8E88Fu,0xF8E888u,0x788B97u,0x99F999u,0xE4444Eu,0x711196u,0x9ACCA9u,0x88888Fu,0x9FF999u,0x9DDBB9u,0x699996u,0xE99E88u,0x6999B7u,0xE99EA9u,0x78861Eu,0xF66666u,0x999996u,0x999966u,0x999FF9u,0x996699u,0x996666u,0xF1248Fu,0x912489u,0x000000u);
const int labels[63]=int[63](
    25,24,18,28,24,23,37,
    25,10,27,10,37,37,37,
    28,21,14,14,25,37,37,
    28,29,30,23,37,37,37,
    11,21,10,28,29,37,37,
    14,33,17,10,30,28,29,
    19,30,22,25,37,37,37,
    22,24,30,23,29,37,37,
    29,27,10,23,26,37,37);
bool letter(int id,vec2 p){
    ivec2 q=ivec2(floor(p/2.));
    if(q.x<0||q.x>3||q.y<0||q.y>5)return false;
    return ((letters[id]>>uint(23-q.y*4-q.x))&1u)!=0u;
}
void effect(){
    vec2 p=(pos/72.+1.)*vec2(128.,12.);
    vec3 tones[9]=vec3[9](vec3(.85,.48,1.),vec3(1.,.84,.18),vec3(.45,.78,1.),
        vec3(1.,.61,.19),vec3(1.,.32,.16),vec3(.47,.95,.72),vec3(.85,.94,.43),
        vec3(.39,.89,.98),vec3(1.,.55,.72));
    vec3 hue=tones[hud.icon],ink=vec3(.054,.048,.041),cream=vec3(1.,.955,.8);
    float edge=min(min(p.x,256.-p.x),min(p.y,24.-p.y));
    float bevel=min(p.x,256.-p.x)+min(p.y,24.-p.y);
    if(edge<1.||bevel<6.){color=vec4(0);return;}
    vec3 c=edge<2.||bevel<7.?vec3(.38,.31,.185):ink;
    float value=hud.gauge.x,old=hud.gauge.y,pulse=hud.gauge.z;
    vec2 d=abs(p-vec2(12.,12.));
    if(d.x+d.y<7.)c=hue;
    if(d.x+d.y<4.&&hud.mark==0)c=ink;
    if(hud.mark==1&&d.x+d.y<3.)c=cream;
    if(p.x>=23.&&p.x<93.&&letter(labels[hud.icon*7+int((p.x-23.)/10.)],vec2(mod(p.x-23.,10.),p.y-6.)))c=mix(cream,hue,.28);
    float x=(p.x-99.)/106.;
    if(x>=0.&&x<=1.&&abs(p.y-12.)<6.){
        c=vec3(.25,.225,.18);
        if(x<value)c=hue*(1.12-.32*smoothstep(7.,18.,p.y));
        if(x>=min(value,old)&&x<max(value,old))c=mix(c,value>old?cream:vec3(1.,.36,.2),pulse*.86);
        if(abs(fract(x*4.+.5)-.5)<.023)c*=.50;
        if(abs(x-value)<.009&&value>0.)c=cream;
        if(hud.mark==1&&abs(p.y-12.)>4.)c=hue;
    }
    int n=int(floor(value*100.+.0001));
    if(p.x>=210.&&p.x<250.){
        int k=int((p.x-210.)/10.);
        int g=k==3?36:k==2?n%10:k==1&&n>=10?(n/10)%10:k==0&&n==100?1:37;
        if(hud.mark==1&&value==0.)g=k==1?24:k==2?23:37;
        if(letter(g,vec2(mod(p.x-210.,10.),p.y-6.)))c=hud.mark==1?hue:cream;
    }
    color=vec4(c,.96);
}
void main(){
    if(hud.pad.y>1.5){effect();return;}
    if(hud.pad.y>0.){number();return;}
    float r=length(pos),aa=clamp(.7/hud.gauge.w,.25,1.6);
    float f=fract(atan(pos.x,-pos.y)/6.2831853+1.);
    vec3 ink=vec3(.043,.042,.041),brass=vec3(.80,.63,.29);
    vec3 c=ink;
    float a=1.-smoothstep(62.-aa,62.+aa,r);
    if(r>56.)c=mix(ink,vec3(.38,.35,.28),smoothstep(56.,59.,r)*(1.-smoothstep(59.,61.,r)));
    if(r<37.)c=vec3(.046,.045,.043)+.03*(1.-r/37.);
    vec3 hp=mix(vec3(.22,.65,.085),vec3(.63,.96,.25),smoothstep(47.,55.,r));
    vec3 sp=mix(vec3(.90,.55,.03),vec3(1.,.92,.20),smoothstep(39.,45.,r));
    vec3 empty=vec3(.205,.184,.15);
    float rim=hud.gauge.y<0. ? 1.-smoothstep(6.1-aa,6.1+aa,abs(r-49.))
                            : 1.-smoothstep(3.8-aa,3.8+aa,abs(r-51.5));
    c=mix(c,f<hud.gauge.x?hp:(f<hud.gauge.z?vec3(.83,.12,.08):empty),rim);
    if(hud.gauge.y>=0.)c=mix(c,f<hud.gauge.y?sp:empty,1.-smoothstep(2.9-aa,2.9+aa,abs(r-42.6)));
    if(r>38. && r<56. && abs(pos.x)<1.1 && pos.y<0.)c=ink;
    if(r>52. && r<56. && min(abs(pos.x),abs(pos.y))<.85)c=ink;
    if(abs(r-37.)<.55)c=.52*brass;
    vec2 t=vec2(min(abs(pos.x),abs(pos.y)),max(abs(pos.x),abs(pos.y)));
    float diamond=t.x*.88+abs(t.y-60.);
    if(hud.pad.x>0.){
        vec3 colors[4]=vec3[4](vec3(1.,.29,.22),vec3(.2,.91,.96),vec3(1.,.87,.17),vec3(.79,.56,1.));
        brass=colors[clamp(int(hud.pad.x)-1,0,3)];
    }
    if(diamond<8.5){a=1.;c=diamond<6.5?brass:ink;if(diamond<4.0)c=ink;if(diamond<1.8)c=brass;}
    if(r<35.){
        vec2 p=pos+vec2(0,hud.mark==1?10.:1.);
        float g=glyph(p,hud.icon);
        c=mix(c,mix(vec3(1.,.99,.91),vec3(.67,.67,.65),smoothstep(-10.,14.,p.y)),1.-smoothstep(-aa,aa,g));
        if(hud.mark==1){
            vec2 e=pos-vec2(0,19);
            float eye=abs(length(e)-6.)-1.8;
            eye=min(eye,length(e)-2.4);
            vec2 u=vec2(abs(e.x),e.y);
            eye=min(eye,seg(u,vec2(0,9),vec2(8,7))-1.3);
            eye=min(eye,seg(u,vec2(8,7),vec2(13,2))-1.5);
            eye=min(eye,seg(u,vec2(13,2),vec2(13,-5))-1.45);
            c=mix(c,vec3(1.,.10,.055),1.-smoothstep(-aa,aa,eye));
        }
    }
    color=vec4(c,a);
}
