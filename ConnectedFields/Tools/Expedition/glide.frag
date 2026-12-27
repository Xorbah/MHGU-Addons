    // Keep the orange target visible when the hunter arrow covers it.
    // The stroke stays centered on the true map point, beneath the arrow.
    if(hud.pad.y>4.1 && hud.mark>=0){
        vec2 center=location(hud.gauge.zw);
        float closeBy=1.-smoothstep(8.,14.,length(location(hud.gauge.xy)-center));
        float r=abs(length(p-center)-8.8);
        c=mix(c,dark,closeBy*(1.-smoothstep(1.9,2.65,r)));
        c=mix(c,vec3(1.,.57,.17),closeBy*(1.-smoothstep(.85,1.45,r)));
    }
