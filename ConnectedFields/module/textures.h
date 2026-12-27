/* Texture selector for the pinned 0.22.2 Vulkan backend.
 * The original views remain owned by the game. Only the render thread owns
 * our images and records commands. Menu and keyboard callbacks post requests. */
#define HD_FUNCS(F) F(CreateComputePipelines) F(CreateDescriptorSetLayout) F(DestroyDescriptorSetLayout) \
    F(CreateImageView) F(DestroyImageView) F(UpdateDescriptorSets) F(CmdBindDescriptorSets) F(CmdDispatch)
HD_FUNCS(DECL)
typedef struct {
    VkImage image; void *allocation;
    VkFormat format; VkImageViewType type;
    uint32_t w,h,depth,layers,levels,samples;
    float sx,sy;
    VkImageAspectFlags aspect;
    bool gpu_owned,uploaded,dynamic;
    uint64_t hash,sample;
} SourceImage; /* runtime/nvn/vulkan/vk.h, TexBackend prefix */
typedef struct {
    uint32_t flags,usage,required,preferred,types;
    void *pool,*data; float priority; VkDeviceSize minAlignment;
} HdAllocInfo;
_Static_assert(sizeof(HdAllocInfo)==56,"0.22.2 VMA allocation ABI");
_Static_assert(offsetof(SourceImage,hash)==64,"0.22.2 texture ABI");
typedef struct {
    VkImageView source,view; VkImage image; void *memory;
    uint64_t hash,used,bytes;
} HdEntry;
static VkImageView (*native_view)(SourceImage*,VkImageViewType,VkFormat,uint32_t,uint32_t,uint32_t,uint32_t,VkComponentMapping,VkImageAspectFlags);
static VkResult (*new_image)(void*,const VkImageCreateInfo*,const HdAllocInfo*,VkImage*,void**,void*);
static void (*free_image)(void*,VkImage,void*);
static void (*delay_image)(VkImage,void*);
static void (*delay_view)(VkImageView);
static void (*init_image)(VkCommandBuffer,VkImage,VkImageAspectFlags);
static VkCommandBuffer (*upload_cmd)(void);
static void (*barrier)(VkCommandBuffer);
static VkDescriptorSet (*alloc_set)(VkDescriptorSetLayout);
static VkSampler (*default_sampler)(bool);
static void (*notice)(const char*,const char*);
static void (*forge_run)(void*,int);
static void (*section)(const char*);
static bool (*radio)(const char*,bool);
static void (*same_line)(float,float);
typedef struct {
    uint32_t type,reserved; uint64_t stamp;
    uint32_t window,device,scan,key; uint16_t mods,raw; bool down,repeat;
} HudKey;
static bool (*event_next)(const HudKey*);
static VkPipeline hd_pipe;
static VkPipelineLayout hd_layout;
static VkDescriptorSetLayout hd_set;
static char hd_shader[8192],pref_path[2048];
static volatile LONG hd_request;
static bool hd_on,hd_warn;
static uint64_t hd_bytes,hd_pixels,hd_hits,hd_made,hd_skips;
#define HD_BUDGET (384ull<<20)
#define HD_SLOTS 2048
static HdEntry hd_cache[HD_SLOTS];

static void hd_save(bool enabled){
    char tmp[2112];
    snprintf(tmp,sizeof tmp,"%s.%lu.tmp",pref_path,(unsigned long)GetCurrentProcessId());
    FILE *file=fopen(tmp,"wb");
    if(file){
        bool ok=fputs(enabled?"HD\n":"Standard\n",file)>=0;
        if(fclose(file)==0 && ok && MoveFileExA(tmp,pref_path,MOVEFILE_REPLACE_EXISTING))return;
        DeleteFileA(tmp);
    }
    host->log("[textures] unable to save %s\n",pref_path);
    notice("Textures","Changed for this session only. Could not save the preference.");
}
static void hd_read(void){
    snprintf(pref_path,sizeof pref_path,"%s\\textures.txt",host->module_dir);
    char mode[32]={0};
    FILE *file=fopen(pref_path,"rb");
    if(file){if(fgets(mode,sizeof mode,file))mode[strcspn(mode,"\r\n")]=0;fclose(file);}
    hd_request=!strcmp(mode,"HD");
    host->log("[textures] startup %s, F6 switches textures\n",hd_request?"HD":"Standard");
}
static bool texture_event(const HudKey *e){
    /* SDL3 key down/up and F6. Leave modified shortcuts to the port. */
    if((e->type==0x300||e->type==0x301)&&e->scan==63&&!(e->mods&0x0fc3)){
        if(e->type==0x300&&!e->repeat)InterlockedXor(&hd_request,1);
        return true;
    }
    return event_next(e);
}
static void texture_menu(void *cpu,int which){
    if(which==1){ /* Forge > Plugin UI */
        bool on=InterlockedCompareExchange(&hd_request,0,0)!=0;
        section("Textures   [F6]");
        if(radio("Standard##hudtex",!on))InterlockedExchange(&hd_request,0);
        same_line(0,-1);
        if(radio("HD (2x)##hudtex",on))InterlockedExchange(&hd_request,1);
    }
    forge_run(cpu,which);
}
static void hd_release(HdEntry *e,bool shutdown){
    if(!e->view)return;
    if(shutdown){
        fnDestroyImageView(vk->device,e->view,NULL);
        free_image(vk->vma,e->image,e->memory);
    }else{
        delay_view(e->view);
        delay_image(e->image,e->memory);
    }
    hd_bytes-=e->bytes;
    *e=(HdEntry){0};
}
static void hd_clear(bool shutdown){
    for(int i=0;i<HD_SLOTS;i++)hd_release(hd_cache+i,shutdown);
}
static void hd_destroy(void){
    hd_clear(true);
    if(hd_pipe)fnDestroyPipeline(vk->device,hd_pipe,NULL);
    if(hd_layout)fnDestroyPipelineLayout(vk->device,hd_layout,NULL);
    if(hd_set)fnDestroyDescriptorSetLayout(vk->device,hd_set,NULL);
    hd_pipe=NULL;hd_layout=NULL;hd_set=NULL;
}
static bool hd_setup(void){
    if(hd_pipe)return true;
    VkDescriptorSetLayoutBinding bindings[]={
        {0,VK_DESCRIPTOR_TYPE_COMBINED_IMAGE_SAMPLER,1,VK_SHADER_STAGE_COMPUTE_BIT,NULL},
        {1,VK_DESCRIPTOR_TYPE_STORAGE_IMAGE,1,VK_SHADER_STAGE_COMPUTE_BIT,NULL}};
    VkDescriptorSetLayoutCreateInfo ds={.sType=VK_STRUCTURE_TYPE_DESCRIPTOR_SET_LAYOUT_CREATE_INFO,.bindingCount=2,.pBindings=bindings};
    if(fnCreateDescriptorSetLayout(vk->device,&ds,NULL,&hd_set)!=VK_SUCCESS)return false;
    VkPushConstantRange push={VK_SHADER_STAGE_COMPUTE_BIT,0,4};
    VkPipelineLayoutCreateInfo li={.sType=VK_STRUCTURE_TYPE_PIPELINE_LAYOUT_CREATE_INFO,
        .setLayoutCount=1,.pSetLayouts=&hd_set,.pushConstantRangeCount=1,.pPushConstantRanges=&push};
    if(fnCreatePipelineLayout(vk->device,&li,NULL,&hd_layout)!=VK_SUCCESS)return false;
    VkShaderModule module=compile(hd_shader,2,"textures.comp");
    if(!module)return false;
    VkComputePipelineCreateInfo ci={.sType=VK_STRUCTURE_TYPE_COMPUTE_PIPELINE_CREATE_INFO,.layout=hd_layout,
        .stage={.sType=VK_STRUCTURE_TYPE_PIPELINE_SHADER_STAGE_CREATE_INFO,.stage=VK_SHADER_STAGE_COMPUTE_BIT,.module=module,.pName="main"}};
    VkResult rc=fnCreateComputePipelines(vk->device,VK_NULL_HANDLE,1,&ci,NULL,&hd_pipe);
    fnDestroyShaderModule(vk->device,module,NULL);
    return rc==VK_SUCCESS;
}
static void hd_frame(void){
    bool next=InterlockedCompareExchange(&hd_request,0,0)!=0;
    if(hd_on && (next!=hd_on || (trace&&*frame%120==0)))
        host->log("[textures] %llu generated, %llu cached draws, %.1f MiB, %llu skipped\n",
             hd_made,hd_hits,(double)hd_bytes/1048576.,hd_skips);
    hd_pixels=0;
    if(next!=hd_on){
        if(next&&!hd_setup()){
            hd_destroy();InterlockedExchange(&hd_request,0);
            notice("Textures","HD shader unavailable. Using Standard.");
            host->log("[textures] compute setup failed\n");return;
        }
        hd_on=next;
        if(!next)hd_clear(false);
        hd_warn=false;hd_hits=hd_made=hd_skips=0;
        host->log("[textures] %s, cache %.1f MiB\n",next?"HD 2x":"Standard",(double)hd_bytes/1048576.);
        notice("Textures",next?"HD (2x upscale)":"Standard");
        hd_save(next);
    }
    if(hd_on&&*frame%60==0){
        for(int i=0;i<HD_SLOTS;i++)if(hd_cache[i].view&&*frame-hd_cache[i].used>180)hd_release(hd_cache+i,false);
    }
}
static VkImageView hd_make_view(VkImage image,uint32_t first,uint32_t count){
    VkImageView view=VK_NULL_HANDLE;
    VkImageViewCreateInfo ci={.sType=VK_STRUCTURE_TYPE_IMAGE_VIEW_CREATE_INFO,.image=image,.viewType=VK_IMAGE_VIEW_TYPE_2D,
        .format=VK_FORMAT_R8G8B8A8_UNORM,.subresourceRange={VK_IMAGE_ASPECT_COLOR_BIT,first,count,0,1}};
    return fnCreateImageView(vk->device,&ci,NULL,&view)==VK_SUCCESS?view:VK_NULL_HANDLE;
}
static bool hd_generate(HdEntry *e,SourceImage *b,VkImageView src,uint64_t bytes){
    uint32_t w=2*b->w,h=2*b->h,n=b->levels+1;
    VkImageCreateInfo ci={.sType=VK_STRUCTURE_TYPE_IMAGE_CREATE_INFO,.imageType=VK_IMAGE_TYPE_2D,
        .format=VK_FORMAT_R8G8B8A8_UNORM,.extent={w,h,1},.mipLevels=n,.arrayLayers=1,.samples=VK_SAMPLE_COUNT_1_BIT,
        .tiling=VK_IMAGE_TILING_OPTIMAL,.usage=VK_IMAGE_USAGE_SAMPLED_BIT|VK_IMAGE_USAGE_STORAGE_BIT};
    HdAllocInfo ai={.usage=8}; /* VMA_MEMORY_USAGE_AUTO_PREFER_DEVICE */
    HdEntry entry={.source=src,.hash=b->hash,.used=*frame,.bytes=bytes};
    if(new_image(vk->vma,&ci,&ai,&entry.image,&entry.memory,NULL)!=VK_SUCCESS)return false;
    VkImageView mip[16]={0};
    entry.view=hd_make_view(entry.image,0,n);
    if(!entry.view)goto fail;
    for(uint32_t i=0;i<n;i++)if(!(mip[i]=hd_make_view(entry.image,i,1)))goto fail;
    VkCommandBuffer cb=upload_cmd();
    barrier(cb); /* The source might just have been uploaded. */
    init_image(cb,entry.image,VK_IMAGE_ASPECT_COLOR_BIT);
    fnCmdBindPipeline(cb,VK_PIPELINE_BIND_POINT_COMPUTE,hd_pipe);
    for(uint32_t i=0;i<n;i++){
        VkDescriptorSet set=alloc_set(hd_set);
        VkDescriptorImageInfo images[]={{default_sampler(false),src,VK_IMAGE_LAYOUT_GENERAL},
                                        {VK_NULL_HANDLE,mip[i],VK_IMAGE_LAYOUT_GENERAL}};
        VkWriteDescriptorSet writes[2]={0};
        for(unsigned j=0;j<2;j++)writes[j]=(VkWriteDescriptorSet){.sType=VK_STRUCTURE_TYPE_WRITE_DESCRIPTOR_SET,
            .dstSet=set,.dstBinding=j,.descriptorCount=1,.descriptorType=j?VK_DESCRIPTOR_TYPE_STORAGE_IMAGE:VK_DESCRIPTOR_TYPE_COMBINED_IMAGE_SAMPLER,
            .pImageInfo=images+j};
        fnUpdateDescriptorSets(vk->device,2,writes,0,NULL);
        fnCmdBindDescriptorSets(cb,VK_PIPELINE_BIND_POINT_COMPUTE,hd_layout,0,1,&set,0,NULL);
        fnCmdPushConstants(cb,hd_layout,VK_SHADER_STAGE_COMPUTE_BIT,0,4,&i);
        fnCmdDispatch(cb,(w+7)/8,(h+7)/8,1);
        delay_view(mip[i]);
        w=w>1?w/2:1;h=h>1?h/2:1;
    }
    /* The port barriers the upload buffer before the pending draw submission. */
    *e=entry;hd_bytes+=bytes;hd_pixels+=(uint64_t)b->w*b->h;hd_made++;
    if(trace&&hd_made<=8)host->log("[textures] %ux%u -> %ux%u, %u levels, format %d\n",b->w,b->h,2*b->w,2*b->h,n,b->format);
    return true;
fail:
    for(uint32_t i=0;i<n;i++)if(mip[i])fnDestroyImageView(vk->device,mip[i],NULL);
    if(entry.view)fnDestroyImageView(vk->device,entry.view,NULL);
    free_image(vk->vma,entry.image,entry.memory);
    return false;
}
/* Streaming for the expedition's unmodified, native BC terrain textures.
 * The engine owns the low mip chain. The render thread owns the detail cache.
 * Read at most a few MiB on each frame, release only through the port's fence queue. */
typedef struct {
    uint64_t key,offset;
    uint32_t size,w,h,levels,fmt,regions,base_w,base_h;
} TerrainIndex;
_Static_assert(sizeof(TerrainIndex)==48,"detail index");
typedef struct {
    VkImageView view; VkImage image; void *allocation;
    uint64_t last;
    VkComponentMapping sw;
    VkFormat format;
} TerrainView;
typedef struct { VkBuffer buf; uint64_t off; void *ptr; } TerrainSpan;
static TerrainSpan (*terrain_span)(uint64_t,uint64_t);
static PFN_vkCmdCopyBufferToImage terrain_copy;
static FILE *terrain_file;
static TerrainIndex terrain_index[640];
static TerrainView terrain_view[640];
static uint32_t terrain_n,terrain_live,terrain_frame_bytes,terrain_mask;
static unsigned terrain_loads,terrain_evicts,terrain_hits;
static bool terrain_enabled;
#define FIELD_CACHE (100u<<20)
static void stream_open(void){
    char filename[2048];uint32_t header[2];
    snprintf(filename,sizeof filename,"%s\\frontier.bin",host->module_dir);
    terrain_file=fopen(filename,"rb");
    if(!terrain_file)return;
    if(fread(header,8,1,terrain_file)!=1 || memcmp(header,"JF02",4) || header[1]>640 ||
       fread(terrain_index,sizeof(TerrainIndex),header[1],terrain_file)!=header[1])goto invalid;
    if(_fseeki64(terrain_file,0,SEEK_END))goto invalid;
    int64_t bytes=_ftelli64(terrain_file);
    for(unsigned i=0;i<header[1];i++){
        TerrainIndex *t=terrain_index+i;
        if(bytes<0||t->offset>(uint64_t)bytes||t->size>(uint64_t)bytes-t->offset||t->size>(24u<<20)||
            !t->w||!t->h||t->w>4096||t->h>4096||!t->levels||t->levels>14||
            (i&&t->key<=terrain_index[i-1].key))goto invalid;
    }
    terrain_n=header[1];host->log("[terrain] opened %u field textures\n",terrain_n);return;
invalid:
    fclose(terrain_file);terrain_file=NULL;
    host->log("[terrain] invalid index, retaining base textures\n");
}
static void stream_drop(unsigned i,bool shutdown){
    TerrainView *v=terrain_view+i;
    if(!v->view)return;
    if(shutdown){
        fnDestroyImageView(vk->device,v->view,NULL);
        free_image(vk->vma,v->image,v->allocation);
    }else{delay_view(v->view);delay_image(v->image,v->allocation);}
    terrain_live-=terrain_index[i].size;
    *v=(TerrainView){0};terrain_evicts++;
}
static void stream_close(void){
    for(unsigned i=0;i<terrain_n;i++)stream_drop(i,true);
    if(terrain_file)fclose(terrain_file);
    terrain_file=NULL;terrain_n=0;
}

static unsigned stream_bpp(VkFormat fmt){
    if(fmt==VK_FORMAT_BC1_RGBA_UNORM_BLOCK||fmt==VK_FORMAT_BC1_RGBA_SRGB_BLOCK||
       fmt==VK_FORMAT_BC1_RGB_UNORM_BLOCK||fmt==VK_FORMAT_BC1_RGB_SRGB_BLOCK||
       fmt==VK_FORMAT_BC4_UNORM_BLOCK)return 8;
    if(fmt==VK_FORMAT_BC3_UNORM_BLOCK||fmt==VK_FORMAT_BC3_SRGB_BLOCK||fmt==VK_FORMAT_BC5_UNORM_BLOCK)return 16;
    return 0;
}
static VkImageView stream_view(SourceImage *b,VkFormat fmt,VkComponentMapping sw){
    if(!terrain_enabled||!terrain_n||!stream_bpp(fmt)||!b->uploaded||b->gpu_owned)return NULL;
    if(trace&&getenv("FIELD_TEXTURE_LOG")){
        static uint64_t observed[1000];static unsigned hits;
        unsigned x=0;for(;x<hits&&observed[x]!=b->hash;x++);
        if(x==hits&&hits<1000){observed[hits++]=b->hash;
            host->log("[surface] %ux%u %u fmt %d %016llx %016llx\n",b->w,b->h,b->levels,fmt,(unsigned long long)b->sample,(unsigned long long)b->hash);}
    }
    unsigned left=0,right=terrain_n;
    while(left<right){unsigned mid=(left+right)/2;
        if(terrain_index[mid].key<b->sample)left=mid+1;else right=mid;}
    if(left==terrain_n)return NULL;
    TerrainIndex *t=terrain_index+left;
    if(t->key!=b->sample||t->base_w!=b->w||t->base_h!=b->h||!(t->regions&terrain_mask))return NULL;
    if((t->fmt==19&&(fmt<131||fmt>134))||(t->fmt==23&&(fmt<137||fmt>138))||
        (t->fmt==25&&fmt!=VK_FORMAT_BC4_UNORM_BLOCK)||(t->fmt==31&&fmt!=VK_FORMAT_BC5_UNORM_BLOCK))return NULL;
    TerrainView *v=terrain_view+left;
    if(v->view){
        if(v->format!=fmt||memcmp(&sw,&v->sw,sizeof sw))return NULL;
        v->last=*frame;terrain_hits++;return v->view;
    }
    if(terrain_frame_bytes>=(3u<<20)||terrain_live+t->size>FIELD_CACHE)return NULL;
    uint32_t size=0;
    VkBufferImageCopy parts[14]={0};
    for(unsigned j=0;j<t->levels;j++){
        uint32_t w=t->w>>j,h=t->h>>j;if(!w)w=1;if(!h)h=1;
        parts[j]=(VkBufferImageCopy){.bufferOffset=size,.imageSubresource={VK_IMAGE_ASPECT_COLOR_BIT,j,0,1},.imageExtent={w,h,1}};
        size+=((w+3)/4)*((h+3)/4)*stream_bpp(fmt);
    }
    if(size!=t->size)return NULL;
    terrain_frame_bytes+=size;
    TerrainSpan span=terrain_span(size,16);
    if(!span.ptr||!span.buf||_fseeki64(terrain_file,t->offset,SEEK_SET)||fread(span.ptr,1,size,terrain_file)!=size)return NULL;
    for(unsigned j=0;j<t->levels;j++)parts[j].bufferOffset+=span.off;
    VkImageCreateInfo ci={.sType=VK_STRUCTURE_TYPE_IMAGE_CREATE_INFO,.imageType=VK_IMAGE_TYPE_2D,
        .format=fmt,.extent={t->w,t->h,1},.mipLevels=t->levels,.arrayLayers=1,.samples=VK_SAMPLE_COUNT_1_BIT,
        .tiling=VK_IMAGE_TILING_OPTIMAL,.usage=VK_IMAGE_USAGE_SAMPLED_BIT|VK_IMAGE_USAGE_TRANSFER_DST_BIT};
    HdAllocInfo ai={.usage=8};
    if(new_image(vk->vma,&ci,&ai,&v->image,&v->allocation,NULL)!=VK_SUCCESS)return NULL;
    VkImageViewCreateInfo vi={.sType=VK_STRUCTURE_TYPE_IMAGE_VIEW_CREATE_INFO,.image=v->image,
        .viewType=VK_IMAGE_VIEW_TYPE_2D,.format=fmt,.components=sw,.subresourceRange={VK_IMAGE_ASPECT_COLOR_BIT,0,t->levels,0,1}};
    if(fnCreateImageView(vk->device,&vi,NULL,&v->view)!=VK_SUCCESS){
        free_image(vk->vma,v->image,v->allocation);*v=(TerrainView){0};return NULL;
    }
    VkCommandBuffer cb=upload_cmd();
    init_image(cb,v->image,VK_IMAGE_ASPECT_COLOR_BIT);
    terrain_copy(cb,span.buf,v->image,VK_IMAGE_LAYOUT_GENERAL,t->levels,parts);
    v->last=*frame;v->format=fmt;v->sw=sw;
    terrain_live+=size;terrain_loads++;
    if(trace&&terrain_loads<=5)host->log("[terrain] loaded %ux%u -> %ux%u area mask %x\n",b->w,b->h,t->w,t->h,t->regions);
    return v->view;
}
static void stream_frame(unsigned mask){
    terrain_frame_bytes=0;terrain_enabled=mask!=0;terrain_mask=mask;
    if(!terrain_n||*frame%20)return;
    for(unsigned i=0;i<terrain_n;i++){
        TerrainView *v=terrain_view+i;
        if(v->view&&(!mask||*frame-v->last>120||(!(mask&terrain_index[i].regions)&&*frame-v->last>24)))stream_drop(i,false);
    }
    if(trace&&mask&&*frame%120==0)
        host->log("[terrain] %llu mask %x, loaded %u, reused %u, released %u, detail bytes %u\n",
            (unsigned long long)*frame,mask,terrain_loads,terrain_hits,terrain_evicts,terrain_live);
}

static VkImageView texture_view(SourceImage *b,VkImageViewType type,VkFormat fmt,uint32_t first,uint32_t levels,
        uint32_t layer,uint32_t layers,VkComponentMapping sw,VkImageAspectFlags aspect_mask){
    VkImageView src=native_view(b,type,fmt,first,levels,layer,layers,sw,aspect_mask);
    if(src&&type==VK_IMAGE_VIEW_TYPE_2D&&!first&&!layer&&layers==1&&levels==b->levels&&aspect_mask==VK_IMAGE_ASPECT_COLOR_BIT){
        VkImageView full=stream_view(b,fmt,sw);
        if(full)return full;
    }
    if(!hd_on||!src||type!=VK_IMAGE_VIEW_TYPE_2D||first||layer||layers!=1||levels<2||levels>12||
       aspect_mask!=VK_IMAGE_ASPECT_COLOR_BIT||b->gpu_owned||!b->uploaded||b->dynamic||b->samples!=1||
       b->layers!=1||b->depth!=1||b->levels!=levels||b->type!=type||b->format!=fmt||
       b->w<32||b->h<32||b->w>1024||b->h>1024)return src;
    if(!((fmt>=VK_FORMAT_BC1_RGB_UNORM_BLOCK&&fmt<=VK_FORMAT_BC3_SRGB_BLOCK)||
        fmt==VK_FORMAT_BC7_UNORM_BLOCK||fmt==VK_FORMAT_BC7_SRGB_BLOCK||
        fmt==VK_FORMAT_R8G8B8A8_UNORM||fmt==VK_FORMAT_R8G8B8A8_SRGB))return src;
    uint64_t key=(uint64_t)(uintptr_t)src*0x9E3779B97F4A7C15ull;
    HdEntry *empty=NULL;
    for(int i=0;i<16;i++){
        HdEntry *e=&hd_cache[((key>>32)+i)&(HD_SLOTS-1)];
        if(e->source==src&&e->hash==b->hash){e->used=*frame;hd_hits++;return e->view;}
        if(!e->view&&!empty)empty=e;
    }
    uint64_t pixels=(uint64_t)b->w*b->h,bytes=((pixels*22+65535)&~65535ull);
    if(!empty||hd_pixels+pixels>1048576||hd_bytes+bytes>HD_BUDGET){hd_skips++;return src;}
    if(!hd_generate(empty,b,src,bytes)){
        if(!hd_warn){host->log("[textures] allocation failed, retaining original views\n");hd_warn=true;}
        hd_pixels=1048576;return src;
    }
    return empty->view;
}
