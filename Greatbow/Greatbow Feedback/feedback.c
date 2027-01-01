// SPDX-License-Identifier: GPL-3.0-or-later
/* Vulkan setup adapted from Circular HUD. The HUD only reads local state. */
#define WIN32_LEAN_AND_MEAN
#define VK_NO_PROTOTYPES
#include <windows.h>
#include <vulkan/vulkan.h>
#include <stdio.h>
#include <math.h>
#include <string.h>
#include "MinHook.h"
#include "engine_module_api.h"

MHGU_ENGINE_MODULE_EXPORT const uint32_t mhgu_engine_module_api=MHGU_ENGINE_MODULE_API;
static const MhguHost *host;
static int trace;
static const char *(*context)(void);
static void (*native_present)(VkCommandBuffer,void*,float,float,float,float);
static VkRenderPass (*window_pass)(void);
static VkShaderModule (*compile)(const char*,int,const char*);
static struct {VkInstance instance; VkPhysicalDevice gpu; VkDevice device; VkQueue queue; uint32_t qfam; void *vma;} *vk;
#define FUNCTIONS(F) F(CreatePipelineLayout) F(CreateGraphicsPipelines) F(DestroyShaderModule) F(CmdDraw) F(CmdBindPipeline) F(CmdPushConstants) F(DestroyPipeline) F(DestroyPipelineLayout) F(CmdSetScissor)
#define DECL(n) static PFN_vk##n fn##n;
FUNCTIONS(DECL)
#include <mmsystem.h>
#include <bcrypt.h>
static VkPipelineLayout layout;
static VkPipeline pipe;
static VkRenderPass pass;
static char vs[8192],fs[24576];
static bool failed;
typedef struct {float rect[4],meter[4]; uint32_t letters[16]; float timing[4];} Params;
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
    VkShaderModule a=compile(vs,0,"feedback.vert"),b=compile(fs,1,"feedback.frag");
    if(!a||!b){host->log("[greatbow-hud] shader unavailable, keeping native HUD\n");return false;}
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
    host->log("[greatbow-hud] HUD pipeline %d\n",result);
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
#include "multiplayer.h"

// 0.20.5, GU 1.4.0. Both supported builds share the hunter layout.
// Validate the file before using the link map. Unknown builds keep the stock HUD.
static bool verified(void){
    const char *mods=getenv("MHGU_MODS_DIR");
    char path[2048],hex[65];
    if(!mods || snprintf(path,sizeof path,"%s/MHGU Definitive Edition/exefs/subsdk3",mods)>=(int)sizeof path)return false;
    FILE *file=fopen(path,"rb");
    if(!file)return false;
#ifdef GB_GUILD_TRIALS
    static unsigned char data[136028+1];
#else
    static unsigned char data[135988+1];
#endif
    size_t n=fread(data,1,sizeof data,file);
    bool complete=feof(file) && !ferror(file);
    fclose(file);
    if(!complete || !n || n==sizeof data)return false;
    BCRYPT_ALG_HANDLE alg;
    unsigned char hash[32];
    if(BCryptOpenAlgorithmProvider(&alg,BCRYPT_SHA256_ALGORITHM,NULL,0))return false;
    NTSTATUS result=BCryptHash(alg,NULL,0,data,(ULONG)n,hash,sizeof hash);
    BCryptCloseAlgorithmProvider(alg,0);
    if(result)return false;
    for(int i=0;i<32;i++)snprintf(hex+i*2,3,"%02x",hash[i]);
    native_map=map_for(n,hex);
    return native_map!=NULL;
}

// A short bronze strike with a brighter fifth. Build the static buffer once,
// before any frame callbacks. The asynchronous player retains the buffer.
enum { RATE=24000, SAMPLES=10080 };
static struct {
    char riff[4]; uint32_t length; char wave[8]; uint32_t size;
    uint16_t pcm,channels; uint32_t rate,bytes; uint16_t align,bits;
    char data[4]; uint32_t count; int16_t samples[SAMPLES];
} chime={"RIFF",36+2*SAMPLES,"WAVEfmt ",16,1,1,RATE,2*RATE,2,16,"data",2*SAMPLES,{0}};
static bool audible;
static void prepare_audio(void){
    char buf[64];
    double vol=host->setting("Volume",buf,sizeof buf)?atof(buf)*.01:1.;
    if(getenv("MHGU_AUDIO_GAIN"))vol*=atof(getenv("MHGU_AUDIO_GAIN"));
    vol=fmin(1,fmax(0,vol));
    audible=vol>0;
    for(int i=0;i<SAMPLES;i++){
        double t=(double)i/RATE,u=fmax(t-.042,0),tau=6.28318530718;
        double tone=(1-exp(-950*t))*(.33*sin(tau*880*t)*exp(-12*t)+.20*sin(tau*2381*t)*exp(-42*t))
                   +.29*(1-exp(-500*u))*sin(tau*1320*u)*exp(-10*u);
        chime.samples[i]=(int16_t)(32767*vol*tone*fmin(1,(SAMPLES-i)/480.));
    }
}

// Six five-bit rows, high row first. The shader keeps text aligned to the meter.
#define GLYPH(a,b,c,d,e,f) ((a<<25)|(b<<20)|(c<<15)|(d<<10)|(e<<5)|f)
static const uint32_t font[26]={
    GLYPH(14,17,17,31,17,17),GLYPH(30,17,30,17,17,30),GLYPH(15,16,16,16,16,15),
    GLYPH(30,17,17,17,17,30),GLYPH(31,16,30,16,16,31),GLYPH(31,16,30,16,16,16),
    GLYPH(15,16,16,19,17,15),GLYPH(17,17,31,17,17,17),GLYPH(14,4,4,4,4,14),
    GLYPH(7,2,2,2,18,12),GLYPH(17,18,28,20,18,17),GLYPH(16,16,16,16,16,31),
    GLYPH(17,27,21,17,17,17),GLYPH(17,25,21,21,19,17),GLYPH(14,17,17,17,17,14),
    GLYPH(30,17,17,30,16,16),GLYPH(14,17,17,21,18,13),GLYPH(30,17,17,30,18,17),
    GLYPH(15,16,14,1,1,30),GLYPH(31,4,4,4,4,4),GLYPH(17,17,17,17,17,14),
    GLYPH(17,17,17,17,10,4),GLYPH(17,17,17,21,21,10),GLYPH(17,10,4,4,10,17),
    GLYPH(17,17,10,4,4,4),GLYPH(31,2,4,8,16,31)
};
static void label(int offset,const char *text){
    for(int i=0;i<8 && text[i];i++)pc.letters[offset+i]=font[text[i]-'A'];
}

typedef struct {
    uint32_t actor,phase,tick,held,recovery;
    char to_queue[32]; uint32_t queued;
    char to_landing[32]; uint32_t landing; char to_guard[116]; uint32_t brace,step,yaw; float remaining;
} Draw;
_Static_assert(offsetof(Draw,landing)==88 && offsetof(Draw,brace)==208 && sizeof(Draw)==224,"guest layout");
enum { PLANT=1, DRAW, READY, RECOVER };
enum { AVAILABLE, ARMED, FOLLOW, USED, PRESSURE, TIRED };
static uint32_t previous_actor,previous_guard,previous_phase;
static ULONGLONG flash_end;
#ifdef GB_GUILD_TRIALS
/* Undo the 120-marker motion sampling in ff_greatbow_tick. Each block
   visits 0,2,...,18,19 or 0,3,...,18, then starts the next block. */
static void charge_timing(const Draw *s,unsigned id,float stamina){
    bool fast=id==9 || id==34 || id==51;
    unsigned duration=s->landing?64:fast?66:90;
    unsigned marker=s->tick;
    unsigned elapsed=s->phase==PLANT?marker:duration;
    if(s->phase==DRAW){
        elapsed=24+(s->landing?marker/3:fast?7*(marker/20)+(marker%20)/3:
                    11*(marker/20)+(marker%20+1)/2);
        if(word(s->actor+0x13d6)&0xffff){
            pc.timing[1]=!s->queued && elapsed>=45 && stamina>0;
            pc.timing[2]=elapsed+30>=duration;
        }
    }
    pc.meter[0]=(float)elapsed/duration;
    if(s->phase<=DRAW && !s->queued)pc.timing[0]=45.f/duration;
}
#endif

static bool sample(void){
    uint32_t gc=word(0x1a8ca48),mgr=word(0x1a85b58);
    if(!gc||!mgr)return false;
    uint32_t slot=word(gc+48);
    if(slot>3)return false;
    uint32_t actor=word(mgr+28+4*slot);
    if(!actor)return false;
    Draw state;
    if(!guest(GB_STATES+GB_STRIDE*slot,&state,sizeof state)||
       state.actor!=actor||!state.phase||state.phase>RECOVER||state.brace>USED)return false;
    uint32_t info=word(actor+0x13c4),gear=word(info+28);
    if((gear&31)!=26 || !(gear>>16) || (gear>>16)>55)return false;
    ULONGLONG now=GetTickCount64();
    if(actor!=previous_actor || (state.phase==PLANT && previous_phase!=PLANT)){
        previous_guard=0;flash_end=0;
    }
    if(state.brace==FOLLOW && previous_guard!=FOLLOW && state.remaining>0){
        flash_end=now+580;
        int played=audible && PlaySoundA((LPCSTR)&chime,NULL,SND_MEMORY|SND_ASYNC|SND_NODEFAULT);
        if(trace)host->log("[greatbow-hud] perfect strike audio=%d enabled=%d\n",played,audible);
    }
    previous_actor=actor; previous_guard=state.brace;previous_phase=state.phase;
    float flash=flash_end>now?(flash_end-now)/580.f:0.f;
    if(state.phase==RECOVER && flash<=0)return false;
    unsigned guard=state.brace;
    if(guard==ARMED && state.remaining<=0)guard=state.phase<READY?PRESSURE:USED;
    if(guard==FOLLOW && state.remaining<=0)guard=USED;
    float stamina=0;
    if(guest(actor+0x13e0,&stamina,4) && !guard && stamina<120)guard=TIRED;
    unsigned mode=state.phase==PLANT?0:state.phase==DRAW?1:state.phase==RECOVER?5:
                  state.tick>=60?4:state.tick>=24?3:2;
    const char *charge[]={"PLANT","DRAW","FULL","OVERDRAW","STRAIN","FIRED"};
    const char *shield[]={"BRACE","ARMED","PERFECT","USED","WIND","TIRED"};
    memset(&pc,0,sizeof pc);

    label(8,flash>0?"PERFECT":shield[guard]);
    pc.meter[0]=mode==0?state.tick/144.f:mode==1?(24+state.tick)/144.f:1.f;
#ifdef GB_GUILD_TRIALS
    if(native_map==&polish95_image)charge_timing(&state,gear>>16,stamina);
#endif
    const char *caption=mode==1 && state.queued?"QUEUED":pc.timing[1]?"EARLY":charge[mode];
    label(0,caption);
    pc.meter[1]=(float)mode;
    pc.meter[2]=(float)guard;
    pc.meter[3]=flash;
    static int last=-1;
    int code=10*mode+guard+100*(int)pc.timing[1]+200*(int)pc.timing[2];
    if(trace && code!=last){
        host->log("[greatbow-hud] %s %s phase=%u tick=%u left=%.1f queued=%u\n",
                  caption,shield[guard],state.phase,state.tick,state.remaining,state.queued);
        last=code;
    }
    return true;
}

static void present(VkCommandBuffer cmd,void *tex,float vx,float vy,float w,float h){
    native_present(cmd,tex,vx,vy,w,h);
    const char *view=context();
    if(!view||strcmp(view,"FIELD")||!sample()){
        previous_actor=0;
        return;
    }
    if(w<1||h<1||!setup())return;
    float s=fminf(w/1280.f,h/720.f);
    pc.rect[0]=.5f;pc.rect[1]=104*s/h;
    pc.rect[2]=180*s/w;pc.rect[3]=38*s/h;
    fnCmdBindPipeline(cmd,VK_PIPELINE_BIND_POINT_GRAPHICS,pipe);
    fnCmdPushConstants(cmd,layout,VK_SHADER_STAGE_VERTEX_BIT|VK_SHADER_STAGE_FRAGMENT_BIT,0,sizeof(pc),&pc);
    fnCmdDraw(cmd,6,1,0,0);
}
static bool load(const char *name,char *buf,size_t cap){
    char path[1536];snprintf(path,sizeof path,"%s\\%s",host->module_dir,name);
    FILE *file=fopen(path,"rb");if(!file)return false;
    size_t n=fread(buf,1,cap,file);fclose(file);return n>0&&n<cap;
}
static void shutdown_hud(void){
    if(pipe)fnDestroyPipeline(vk->device,pipe,NULL);
    if(layout)fnDestroyPipelineLayout(vk->device,layout,NULL);
}
MHGU_ENGINE_MODULE_EXPORT bool mhgu_engine_module_entry(const MhguHost *h,MhguEngineModule *out){
    host=h;
    if(strcmp(h->port_version,"0.20.5")||!verified()){
        h->log("[greatbow-hud] unrecognized Greatbow build, skipping\n");return false;
    }
    HMODULE exe=GetModuleHandleA(NULL),lib=GetModuleHandleA("vulkan-1.dll");
    if(!lib||!load("feedback.vert",vs,sizeof vs)||!load("feedback.frag",fs,sizeof fs))return false;
    trace=getenv("MHGU_GREATBOW_TRACE")!=NULL;
#define SYM(dst,name) if(!(dst=(void*)GetProcAddress(exe,name)))return false;
    SYM(vk,"g_vk");SYM(context,"input_view_context");
    SYM(compile,"vk_compile_glsl");SYM(window_pass,"vk_window_pass");
#define LOAD(n) if(!(fn##n=(PFN_vk##n)GetProcAddress(lib,"vk"#n)))return false;
    FUNCTIONS(LOAD)
    prepare_audio();
    void *target=(void*)GetProcAddress(exe,"vk_present_draw");
    if(!target||MH_Initialize()!=MH_OK)return false;
    if(MH_CreateHook(target,(void *)present,(void **)&native_present)!=MH_OK||
       (!getenv("MHGU_GREATBOW_LOCAL_ONLY") && !prepare_link(exe))||
       MH_EnableHook(MH_ALL_HOOKS)!=MH_OK){MH_Uninitialize();return false;}
    out->name="Greatbow Feedback";out->shutdown=shutdown_hud;
    return true;
}
