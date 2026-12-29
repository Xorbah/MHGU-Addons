/* Quest 10106. Heartbeat timestamps and owner XYZ come from glide.
   Upper shelf and last matched low positions are guest draws. The three
   stale XYZ are reconstructed by reversing the ordinary follower's printed
   reduction along the recorded draw residual. They are not direct peeks.
   Prior amount, packet delivery ages, actor handles, local and host status,
   action and current step qualification are scenario inputs. Packet 10317
   is the last observed before #34024. Its successor is visible afterwards.
   Receipt 569 amount 1 was delivered before all three corrections. The
   paired cumulative total is inferred from the initial native 1460 HP.
   Replaying a conditional grant does not show that an unlogged predicate held. */
typedef struct {FieldSample p;uint32_t marker;float packet[3],native[3];double age;} Row;
static const Row recorded[]={
    {{33976,488,0,{18407.5900f,-164.6300f,8791.1500f},1994874.676520},10302,{18408.2700f,-164.6300f,8793.7900f},{18408.6700f,-164.6300f,8794.9600f},0.015000},
    {{33977,488,0,{18403.2000f,-164.6300f,8773.9600f},1994874.710857},10302,{18408.2700f,-164.6300f,8793.7900f},{18403.7400f,-164.6300f,8776.0600f},0.015000},
    {{33978,488,0,{18399.4200f,-164.6300f,8759.1700f},1994874.743535},10303,{18399.4200f,-164.6300f,8759.1700f},{18399.8500f,-164.6300f,8760.8600f},0.010900},
    {{34010,487,0,{18001.1200f,-155.2800f,8213.8600f},1994875.848066},10313,{18087.8000f,-164.6300f,8329.9700f},{18007.0400f,-156.0500f,8220.1500f},0.015000},
    {{34011,487,0,{17957.7300f,-149.8500f,8158.0300f},1994875.899030},10314,{17957.7300f,-149.8500f,8158.0300f},{18409.1975f,-164.6312f,8797.3921f},0.027300},
    {{34023,487,0,{17722.1400f,-120.3600f,7854.3900f},1994876.312137},10317,{17739.7700f,-122.5700f,7877.0900f},{17723.9900f,-120.5900f,7856.7700f},0.020800},
    {{34024,487,0,{17714.7000f,-119.4300f,7844.8100f},1994876.357021},10317,{17739.7700f,-122.5700f,7877.0900f},{18403.1647f,-164.6267f,8773.9113f},0.002700},
    {{34035,487,0,{17692.4900f,-116.6500f,7816.2300f},1994876.778055},10322,{17692.4900f,-116.6500f,7816.2300f},{17693.4000f,-116.7600f,7817.3100f},0.023200},
    {{34036,487,0,{17692.4900f,-116.6500f,7816.2300f},1994876.811091},10322,{17692.4900f,-116.6500f,7816.2300f},{18399.4535f,-164.6402f,8759.2201f},0.022400},
};
