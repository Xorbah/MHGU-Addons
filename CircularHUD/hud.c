/* Party HUD for the pinned Windows Minegarde runtime. */
#define WIN32_LEAN_AND_MEAN
#define VK_NO_PROTOTYPES
#include <windows.h>
#include <vulkan/vulkan.h>
#include <stdio.h>
#include <math.h>
#include <string.h>
#include "MinHook.h"
#include "engine_module_api.h"
#include "nameplate.h"

MHGU_ENGINE_MODULE_EXPORT const uint32_t mhgu_engine_module_api=MHGU_ENGINE_MODULE_API;
static const MhguHost *host;
static int trace,vertical;
static volatile uint64_t *frame;
static volatile bool *dual;
static float *aspect,*anchor;
static const char *(*context)(void);
static int (*weapon)(void);
static void (*native_piece)(const float *);
static void (*native_final)(const float *);
static void (*native_present)(VkCommandBuffer,void*,float,float,float,float);
static VkRenderPass (*window_pass)(void);
static VkCommandBuffer (*draw_cmd)(void);
static uint32_t *render_host;
static VkShaderModule (*compile)(const char*,int,const char*);
static struct {VkInstance instance; VkPhysicalDevice gpu; VkDevice device; VkQueue queue; uint32_t qfam; void *vma;} *vk;
#define FUNCTIONS(F) F(CreatePipelineLayout) F(CreateGraphicsPipelines) F(DestroyShaderModule) F(CmdDraw) F(CmdBindPipeline) F(CmdPushConstants) F(DestroyPipeline) F(DestroyPipelineLayout) F(CmdSetScissor)
#define DECL(n) static PFN_vk##n fn##n;
FUNCTIONS(DECL)
#include "textures.h"
static VkPipelineLayout layout;
static VkPipeline pipe;
static VkRenderPass pass;
static char vs[8192],fs[24576];
static bool failed;
typedef struct {float rect[4],meter[4]; int icon,eye; float pad[2];} Params;
static Params pc;
static bool setup(void){
    VkRenderPass rp=window_pass();
    if(pipe && rp==pass)return true;
    if(!rp||failed)return false;
    VkDevice dev=vk->device;
    failed=true;
    VkPushConstantRange range={VK_SHADER_STAGE_VERTEX_BIT|VK_SHADER_STAGE_FRAGMENT_BIT,0,sizeof(pc)};
    VkPipelineLayoutCreateInfo li={.sType=VK_STRUCTURE_TYPE_PIPELINE_LAYOUT_CREATE_INFO,.pushConstantRangeCount=1,.pPushConstantRanges=&range};
    if(!layout && fnCreatePipelineLayout(dev,&li,NULL,&layout)!=VK_SUCCESS)return false;
    VkShaderModule a=compile(vs,0,"circular.vert"),b=compile(fs,1,"circular.frag");
    if(!a||!b){host->log("[circle] shader unavailable, keeping native HUD\n");return false;}
    VkPipelineShaderStageCreateInfo stages[2]={
        {.sType=VK_STRUCTURE_TYPE_PIPELINE_SHADER_STAGE_CREATE_INFO,.stage=VK_SHADER_STAGE_VERTEX_BIT,.module=a,.pName="main"},
        {.sType=VK_STRUCTURE_TYPE_PIPELINE_SHADER_STAGE_CREATE_INFO,.stage=VK_SHADER_STAGE_FRAGMENT_BIT,.module=b,.pName="main"}};
    VkPipelineVertexInputStateCreateInfo vi={.sType=VK_STRUCTURE_TYPE_PIPELINE_VERTEX_INPUT_STATE_CREATE_INFO};
    VkPipelineInputAssemblyStateCreateInfo ia={.sType=VK_STRUCTURE_TYPE_PIPELINE_INPUT_ASSEMBLY_STATE_CREATE_INFO,.topology=VK_PRIMITIVE_TOPOLOGY_TRIANGLE_LIST};
    VkPipelineViewportStateCreateInfo vp={.sType=VK_STRUCTURE_TYPE_PIPELINE_VIEWPORT_STATE_CREATE_INFO,.viewportCount=1,.scissorCount=1};
    VkPipelineRasterizationStateCreateInfo rs={.sType=VK_STRUCTURE_TYPE_PIPELINE_RASTERIZATION_STATE_CREATE_INFO,.lineWidth=1};
    VkPipelineMultisampleStateCreateInfo ms={.sType=VK_STRUCTURE_TYPE_PIPELINE_MULTISAMPLE_STATE_CREATE_INFO,.rasterizationSamples=VK_SAMPLE_COUNT_1_BIT};
    VkPipelineColorBlendAttachmentState blend={.blendEnable=1,.srcColorBlendFactor=VK_BLEND_FACTOR_SRC_ALPHA,.dstColorBlendFactor=VK_BLEND_FACTOR_ONE_MINUS_SRC_ALPHA,.srcAlphaBlendFactor=VK_BLEND_FACTOR_ONE,.dstAlphaBlendFactor=VK_BLEND_FACTOR_ONE_MINUS_SRC_ALPHA,.colorWriteMask=15};
    VkPipelineColorBlendStateCreateInfo cb={.sType=VK_STRUCTURE_TYPE_PIPELINE_COLOR_BLEND_STATE_CREATE_INFO,.attachmentCount=1,.pAttachments=&blend};
    VkDynamicState dyn[]={VK_DYNAMIC_STATE_VIEWPORT,VK_DYNAMIC_STATE_SCISSOR};
    VkPipelineDynamicStateCreateInfo dy={.sType=VK_STRUCTURE_TYPE_PIPELINE_DYNAMIC_STATE_CREATE_INFO,.dynamicStateCount=2,.pDynamicStates=dyn};
    VkGraphicsPipelineCreateInfo pi={.sType=VK_STRUCTURE_TYPE_GRAPHICS_PIPELINE_CREATE_INFO,.stageCount=2,.pStages=stages,.pVertexInputState=&vi,.pInputAssemblyState=&ia,.pViewportState=&vp,.pRasterizationState=&rs,.pMultisampleState=&ms,.pColorBlendState=&cb,.pDynamicState=&dy,.layout=layout,.renderPass=rp};
    VkPipeline next=0;
    VkResult result=fnCreateGraphicsPipelines(dev,0,1,&pi,NULL,&next);
    fnDestroyShaderModule(dev,a,NULL);fnDestroyShaderModule(dev,b,NULL);
    host->log("[circle] HUD pipeline %d\n",result);
    if(result!=VK_SUCCESS)return false;
    if(pipe)fnDestroyPipeline(dev,pipe,NULL);
    pipe=next;pass=rp;failed=false;
    return true;
}

/* The render thread can overlap a map transition. Never retain actor pointers. */
static bool guest(uint32_t addr,void *dst,size_t len){
    SIZE_T got;
    return addr>=0x200000 && addr<0xf0000000 && ReadProcessMemory(GetCurrentProcess(),(void*)(0x10000000000ull+addr),dst,len,&got)&&got==len;
}
static uint32_t word(uint32_t addr){uint32_t v=0;guest(addr,&v,4);return v;}
#include "combat.h"
static int slot, other_count;
static int display_row[3];
static Params other[3];
static int player_slot[3];
static bool row_seen[3];
static int weapon_icon(unsigned type){
    /* Packed equipment kinds include a gap at 12. */
    if(type>=7 && type<=11)return (int)type-7;
    if(type>=13 && type<=21)return (int)type-8;
    if(type==12)return 24;
    return type>=24 && type<=26?(int)type:-1;
}
static bool read_hunter(uint32_t p,int index,bool local,Params *out){
    if(p<0x08000000 || p>0xefffc000 || (p&3))return false;
    uint32_t info=word(p+0x13c4);
    if(info<0x08000000||info>=0xf0000000)return false;
    unsigned type=word(info+28)&31;
    int icon=weapon_icon(type);
    if(local && type<24)icon=weapon();
    if(icon<0 || (local && icon==14))return false;
    struct { uint16_t hp,max,red,reserved[2]; } hp;
    float st[2]={0};
    if(!guest(p+0x13d6,&hp,sizeof hp)||!hp.max||hp.max>10000)return false;
    /* Peer stamina stays at its initial value when that hunter sprints. */
    bool stamina=local && guest(p+0x13e0,st,sizeof st)&&st[1]>0&&st[1]<100000&&isfinite(st[0]);
    if(local&&!stamina)return false;
    *out=(Params){.meter={fminf(1,(float)hp.hp/hp.max),
        stamina?fminf(1,fmaxf(0,st[0]/st[1])):-1.f,
        local && hp.red<=hp.max?(float)hp.red/hp.max:0,1},
        .icon=icon,.pad={local?0.f:(float)(index+1),0}};
    return true;
}
enum { PALICO=32 };
static bool add_cat(uint32_t cats, int index, int native_row){
    if(!cats || native_row<0 || native_row>=3 || other_count>=3)return false;
    uint32_t cat=word(cats+0x1c+4*index);
    if(cat<0x08000000 || cat>=0xefffc000 || (cat&3) || word(cat+0x13c8))return false;
    uint16_t hp[2];
    if(!guest(cat+0x13d6,hp,sizeof hp)||!hp[1]||hp[1]>10000||hp[0]>hp[1])return false;
    int i=other_count++;
    display_row[native_row]=i;
    player_slot[i]=index;
    other[i]=(Params){.meter={(float)hp[0]/hp[1],-1,0,1},.icon=PALICO,.pad={i+2,0}};
    return true;
}
static bool sample(void){
    uint32_t gc=word(0x1a8ca48),sp=word(0x1a85b58);
    other_count=0;
    for(int i=0;i<3;i++)display_row[i]=-1;
    memset(row_seen,0,sizeof row_seen);
    if(!gc||!sp)return false;
    slot=(int)word(gc+0x30);
    if(slot<0||slot>3)return false;
    uint32_t players[4];
    if(!guest(sp+0x1c,players,sizeof players)||!read_hunter(players[slot],slot,true,&pc))return false;
    for(int i=0;i<4;i++)if(i!=slot && players[i] && players[i]!=players[slot]){
        if(!read_hunter(players[i],i,false,&other[other_count])){
            /* Do not assign a health value to the wrong name during a join. */
            other_count=0;return true;
        }
        player_slot[other_count++]=i;
    }
    /* In a pair the local Palico's plate comes first, then the partner
       and their Palico. The companion manager uses the owner's slot. */
    uint32_t cats=word(0x1a85468);
    int hunters=other_count;
    for(int i=0;i<hunters;i++)display_row[i]=i;
    if(other_count==1){
        int local_cat=add_cat(cats,slot,0);
        display_row[local_cat]=0;
        add_cat(cats,player_slot[0],local_cat+1);
    }else if(!hunters){
        for(int i=0;i<4 && other_count<2;i++)add_cat(cats,i,other_count);
    }
    return true;
}
static float x,y,z,dx,dy;
static int suppress;
static bool nearf(float a,float b){return fabsf(a-b)<.6f;}
static void party_piece(bool rings){
    int row=(int)floorf((y-150.f)/48.f);
    dy=32;
    if(row<0 || row>=3 || !other_count)return;
    float v=y-48*row;
    int native=row;
    row=display_row[native];
    if(row<0){dy+=32*other_count;return;}
    if(x<220 && v>=154 && v<=195)row_seen[row]=true;
    /* Keep the game's name and status effects beside their own circle. */
    NameplateEdit edit=hunter_nameplate(x,v,false,rings && row_seen[row] && other[row].icon!=PALICO);
    dx=68+edit.shift;dy=47+80*row-48*native;
    if(edit.hide)suppress=1;
    if(nearf(x,100)&&nearf(v,190))suppress=1;
    if(nearf(x,19)&&nearf(v,160)){other[row].eye=1;suppress=1;}
}
static uint64_t seen;
static bool active,clock_seen,bars,open_bar;
static int moved,attempted;
static const float *pending;
static void move_piece(float *m,float sx,float sy){
    if(!pending)return;
    pending=NULL;
    if(suppress)m[0]=m[1]=m[4]=m[5]=0;
    else {m[12]+=dx*sx;m[13]+=dy*sy;}
    moved++;
}
/* At 16:9 the renderer directly uploads the draw's transient matrix.
   Restore that single matrix as soon as its upload is complete. Never
   write back over a command buffer already recycled by the game. */
static float *upload,original[16],modified[16];
static void restore(void){
    if(upload && !memcmp(upload,modified,64))memcpy(upload,original,64);
    upload=NULL;
}
static void on_final(const float *m){
    native_final(m);
    if(pending)move_piece((float*)m,fminf(1,16.f/9/ *aspect),fminf(1,*aspect*9/16));
}
static void on_piece(const float *m){
    restore();
    native_piece(m);
    pending=NULL;
    if(*frame!=seen){seen=*frame;active=clock_seen=bars=open_bar=false;moved=attempted=0;pc.eye=0;}
    x=m[12];y=m[13];z=m[14];
    if(!nearf(z,103)||*dual||!pipe||failed)return;
    if(nearf(x,10)&&nearf(y,15)){
        clock_seen=true;
        active=!strcmp(context(),"FIELD")&&sample();
    }
    if(!active)return;
    dx=dy=0;suppress=0;
    if(y<95 && x<101 && clock_seen){dx=137;dy=-3;}
    else if(x>=100 && x<=1090 && y>=10 && y<=35.1f && !(nearf(x,116)&&nearf(y,32))){
        if(nearf(x,102)&&nearf(y,20))bars=true;
        if(!bars)return;
        suppress=1;
    }else if(x>=100 && x<760 && y>31 && y<105){dx=39;dy=60;}
    else if(x<760 && y>=105 && y<315){
        if(nearf(x,21)&&nearf(y,116)){suppress=1;pc.eye=1;}
        else if(y<150){
            NameplateEdit edit=hunter_nameplate(x,y,true,bars);
            dy=32;dx=-4+edit.shift;
            if(edit.hide)suppress=1;
        }else party_piece(bars);
    }else if(vertical && x>=935 && x<=1290 && y>300 && y<715){
        /* The port already opens the clip rectangle for non-16:9 item layouts. */
        if(fabsf(*aspect-16.f/9)<=.01f){
            VkRect2D full={{0,0},{render_host[0],render_host[1]}};
            fnCmdSetScissor(draw_cmd(),0,1,&full);
        }
        if(y>674)return; /* Selected item caption. */
        if(y<582){dx=-124;dy=-10;} /* separate gunner ammo and coatings */
        else if(nearf(x,1053)&&nearf(y,617)&&!open_bar){dx=93;dy=-109;}
        else if(nearf(y,617)){
            if(fabsf(x-1117)>45)open_bar=true;
            dx=open_bar?1210-x:93;dy=508-y+(open_bar?(x-1117)*1.14f:0);
        }else if(nearf(y,647)&&fabsf(x-1117)>=70){dx=1240-x;dy=538-y+(x-1117)*1.14f;}
        else if(nearf(y,658)){dx=1154-x;dy=(x>1117?575:441)-y;}
        else if(nearf(y,667)){dx=93;dy=-5;}
        else {dx=93;dy=-109;}
    }else return;
    attempted++;
    pending=m;
    if(fabsf(*aspect-16.f/9)<=.01f){
        upload=(float*)m;
        memcpy(original,m,64);
        move_piece(upload,1,1);
        memcpy(modified,m,64);
    }
}
static void present(VkCommandBuffer cmd,void *tex,float vx,float vy,float w,float h){
    restore();
    native_present(cmd,tex,vx,vy,w,h);
    hd_frame();
    pending=NULL;
    if(!setup()||seen!=*frame||!clock_seen||!active)return;
    if(trace&&(*frame%90==0||(attempted!=moved&&*frame%30==0)))
        host->log("[circle] frame %llu slot %d class %d hp %.3f stamina %.3f red %.3f eye %d bars %d moved %d/%d\n",(unsigned long long)*frame,slot,pc.icon,pc.meter[0],pc.meter[1],pc.meter[2],pc.eye,bars,moved,attempted);
    if(!bars||!moved)return;
    float scale=fminf(w/1280.f,h/720.f);
    float margin=fmaxf(0,(w-h* *anchor)*.5f);
    pc.rect[0]=(margin+72*scale)/w;pc.rect[1]=74*scale/h;
    pc.rect[2]=72*scale/w;pc.rect[3]=72*scale/h;
    pc.meter[3]=scale;
    fnCmdBindPipeline(cmd,VK_PIPELINE_BIND_POINT_GRAPHICS,pipe);
    draw_numbers(cmd,w,h,scale);
    draw_effects(cmd,w,h,scale,margin,other_count);
    fnCmdPushConstants(cmd,layout,VK_SHADER_STAGE_VERTEX_BIT|VK_SHADER_STAGE_FRAGMENT_BIT,0,sizeof(pc),&pc);
    fnCmdDraw(cmd,6,1,0,0);
    for(int i=0;i<other_count;i++){
        Params *r=other+i;
        if(trace && *frame%90==0)host->log("[party] frame %llu row %d slot %d shown %d icon %d hp %.3f st %.3f eye %d\n",
          (unsigned long long)*frame,i,player_slot[i],row_seen[i],r->icon,r->meter[0],r->meter[1],r->eye);
        if(!row_seen[i])continue;
        r->rect[0]=(margin+48*scale)/w;r->rect[1]=(222+80*i)*scale/h;
        r->rect[2]=40*scale/w;r->rect[3]=40*scale/h;
        r->meter[3]=scale*40/72;
        fnCmdPushConstants(cmd,layout,VK_SHADER_STAGE_VERTEX_BIT|VK_SHADER_STAGE_FRAGMENT_BIT,0,sizeof(*r),r);
        fnCmdDraw(cmd,6,1,0,0);
    }
}
static bool load(const char *name,char *buf,size_t cap){
    char path[1536];snprintf(path,sizeof path,"%s\\%s",host->module_dir,name);
    FILE *f=fopen(path,"rb");if(!f)return false;
    size_t n=fread(buf,1,cap,f);fclose(f);return n>0&&n<cap;
}
static void shutdown_hud(void){
    hd_destroy();
    if(pipe)fnDestroyPipeline(vk->device,pipe,NULL);
    if(layout)fnDestroyPipelineLayout(vk->device,layout,NULL);
}
MHGU_ENGINE_MODULE_EXPORT bool mhgu_engine_module_entry(const MhguHost *h,MhguEngineModule *out){
    host=h;
    if(strcmp(h->port_version,"0.22.2")){h->log("[circle] unsupported host %s\n",h->port_version);return false;}
    HMODULE exe=GetModuleHandleA(NULL),lib=GetModuleHandleA("vulkan-1.dll");
    if(!lib||!load("circular.vert",vs,sizeof vs)||!load("circular.frag",fs,sizeof fs))return false;
    trace=getenv("MHGU_HUD_TRACE")!=NULL;
    vertical=!getenv("MHGU_HORIZONTAL_ITEMS");
#define SYM(dst,name) if(!(dst=(void*)GetProcAddress(exe,name))){h->log("[circle] missing %s\n",name);return false;}
    SYM(vk,"g_vk");SYM(frame,"g_present_count");SYM(dual,"g_bottom_hud_on");SYM(context,"input_view_context");
    SYM(weapon,"input_view_weapon");SYM(compile,"vk_compile_glsl");SYM(window_pass,"vk_window_pass");
    SYM(aspect,"g_render_aspect");SYM(anchor,"g_ui_anchor_aspect");
    SYM(draw_cmd,"vk_cmd");SYM(render_host,"g_render_host");
    SYM(register_callback,"hle_register");SYM(install_outer,"fnhook_set_outer");
    SYM(call_next,"fnhook_call_next");
#define LOAD(n) if(!(fn##n=(PFN_vk##n)GetProcAddress(lib,"vk"#n)))return false;
    FUNCTIONS(LOAD)
    HD_FUNCS(LOAD)
    if(!load("textures.comp",hd_shader,sizeof hd_shader))return false;
    SYM(new_image,"vmaCreateImage");SYM(free_image,"vmaDestroyImage");
    SYM(delay_image,"vk_defer_image");SYM(delay_view,"vk_defer_view");
    SYM(init_image,"vk_image_init_layout");SYM(upload_cmd,"vk_upload_cmd");
    SYM(barrier,"vk_full_barrier");SYM(alloc_set,"vk_alloc_set");SYM(default_sampler,"vk_default_sampler");
    /* The Windows build exposes the Forge callback but keeps these C wrappers
       private. Match the pinned executable's COFF addresses and entry bytes.
       No addresses from another port version are used. */
    unsigned char *base=(unsigned char*)exe;
    if((void*)GetProcAddress(exe,"forge_imgui_run")!=base+0xadc70 ||
       (void*)GetProcAddress(exe,"vk_image_view")!=base+0x1a89a0 ||
       memcmp(base+0x1f58d0,"\x41\xb8\x58\x1b\x00\x00",6) ||
       memcmp(base+0x265920,"\xe9\xeb\x98\x08\x00",5) ||
       memcmp(base+0x2659c0,"\xe9\xeb\x81\x08\x00",5) ||
       memcmp(base+0x265610,"\xe9\x6b\x4c\x03\x00",5) ||
       memcmp(base+0x1f4590,"\x56\x48\x83\xec\x60",5)){
        host->log("[textures] incompatible overlay build\n");return false;
    }
    notice=(void*)(base+0x1f58d0);section=(void*)(base+0x265920);
    radio=(void*)(base+0x2659c0);same_line=(void*)(base+0x265610);
    hd_read();
    if(MH_Initialize()!=MH_OK)return false;
#define BIND(name,func,orig) if(MH_CreateHook((void*)GetProcAddress(exe,name),(void*)func,(void**)&orig)!=MH_OK)goto error;
    BIND("vk_image_view",texture_view,native_view)
    if(MH_CreateHook(base+0x1f4590,(void*)texture_event,(void**)&event_next)!=MH_OK)goto error;
    BIND("forge_imgui_run",texture_menu,forge_run)
    BIND("menulearn_piece",on_piece,native_piece)
    BIND("menulearn_piece_final",on_final,native_final)
    BIND("vk_present_draw",present,native_present)
    show_damage=!getenv("MHGU_HIDE_DAMAGE");
    show_status=!getenv("MHGU_HIDE_STATUS");
    if(show_damage||show_status){
        BIND("hle_register",wrap_register,native_register)
        BIND("hitsync_init",init_numbers,native_hits_init)
        if(show_status&&!getenv("MHGU_HUD_LOCAL_ONLY")){
            SYM(connected,"ldn_net_up");SYM(crossplay,"ldn_crossplay");SYM(transmit,"ldn_send_aux");
            BIND("hitsync_aux_received",on_aux,receive)
            link_enabled=true;
        }
    }
    if(MH_EnableHook(MH_ALL_HOOKS)!=MH_OK)goto error;
    out->name="Circular HUD";out->shutdown=shutdown_hud;return true;
error:
    MH_Uninitialize();h->log("[circle] renderer callbacks unavailable\n");return false;
}
