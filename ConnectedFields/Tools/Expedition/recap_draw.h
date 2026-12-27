static void draw_recap(VkCommandBuffer cmd,float w,float h,float scale,float margin){
    if(!clock_rate||!pair_mode||!show_damage)return;
    double now=seconds();
    if(!update_recap(now))return;
    float time=(float)(now-recap.start);
    float fade=fminf(1.f,fminf(time*7.f,(5.f-time)*3.f));
    Params p={.rect={(w-margin-165*scale)/w,411*scale/h,158*scale/w,39*scale/h},
              .meter={recap.values[0],recap.values[1],recap.values[2],recap.values[3]},
              .icon=(int)recap.total,.eye=(int)recap.count,.pad={fade,5}};
    fnCmdPushConstants(cmd,layout,VK_SHADER_STAGE_VERTEX_BIT|VK_SHADER_STAGE_FRAGMENT_BIT,0,sizeof p,&p);
    fnCmdDraw(cmd,6,1,0,0);
}
