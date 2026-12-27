/* The connected map is also used by other hunts. Check the active
   quest independently on both seats before sharing or applying state. */
static bool local_quest(void){
    uint32_t quest=word(0x1a8ad90);
    if(!quest)return false;
    uint32_t data=word(quest+0xa4);
    return data && word(data+8)==10106;
}
