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
