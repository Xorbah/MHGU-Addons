// SPDX-License-Identifier: GPL-3.0-or-later
// MHGURecomp 0.20.5, Windows x64. The runtime retries an unsuccessful
// game datagram once via its existing F_PACKET link (runtime/net/ldn.c).
// Decline the datagram BEFORE transmission. Never copy or reinject a hit.
#pragma once
#include <winsock2.h>

enum { TRANSIT_WARMUP=2000, TRANSIT_GAP=850, TRANSIT_FRESH=850, TRANSIT_LEASE=1500 };
typedef struct {
    uint32_t src,dst;
    uint16_t src_port,dst_port;
    uint8_t proto,kind;
    uint16_t pad;
} TransitPacket;
_Static_assert(sizeof(TransitPacket)==16,"0.20.5 VPacket");
static uint32_t (*local_ip)(void);
static void (*deliver_next)(const TransitPacket*,const void*,uint32_t);
static int (WSAAPI *datagram_next)(SOCKET,const char*,int,int,const struct sockaddr*,int);
static uintptr_t transit_base;
// A station has one physical upstream, even for forwarded packets. At the
// host keep separate receive clocks for the LAN's eight possible node IDs.
static volatile LONG64 transit_rx[8],transit_lease;
static volatile LONG transit_count;
static struct {
    uint32_t session,actors[4];
    uint64_t since,aux[4];
    bool reliable;
} transit;

static void transit_note(uint32_t own,uint32_t src,uint64_t now){
    unsigned id=src&255;
    if(!own || own==src || (src>>8)!=(own>>8) || !id || id>8)return;
    unsigned path=(own&255)==1?id-1:0;
    InterlockedExchange64(&transit_rx[path],(LONG64)now);
}
static void transit_deliver(const TransitPacket *p,const void *data,uint32_t len){
    if(p && !p->proto && len)transit_note(local_ip(),p->src,GetTickCount64());
    deliver_next(p,data,len);
}
// Only the four game-data send sites in the hash-checked executable. Ignore
// discovery, hello, direct-link probes and every other caller in the process.
static bool game_datagram(uintptr_t site,const char *buf,int len){
    if(site!=0x11d9b2 && site!=0x11dca2 && site!=0x11ddbb && site!=0x11dfd3)return false;
    return len>=28 && buf && !memcmp(buf,"MHGD",4) && !buf[8];
}
static int WSAAPI transit_datagram(SOCKET s,const char *buf,int len,int flags,
                                   const struct sockaddr *to,int tolen){
    uintptr_t site=(uintptr_t)__builtin_return_address(0)-transit_base;
    if(game_datagram(site,buf,len) &&
       (uint64_t)InterlockedCompareExchange64(&transit_lease,0,0)>GetTickCount64()){
        InterlockedIncrement(&transit_count);
        return SOCKET_ERROR;
    }
    return datagram_next(s,buf,len,flags,to,tolen);
}
static void transit_clear(void){
    InterlockedExchange64(&transit_lease,0);
    if(trace && transit.reliable)
        host->log("[gb-route] end redirected=%ld at=%llu\n",
                  (long)InterlockedCompareExchange(&transit_count,0,0),GetTickCount64());
    memset(&transit,0,sizeof transit);
}
// Called only on the game thread. A valid living-HP exchange proves that
// the reliable path works. Don't interpret a general disconnect as congestion.
static void transit_tick(uint64_t now){
    if(!transit_base)return;
    uint32_t actors[4]={0};
    unsigned peers=0;
    for(unsigned i=0;i<4;i++)if(i!=game.me && actor_at(i)){
        actors[i]=actor_at(i);peers++;
    }
    if(!peers || (game.me && !actors[0]) || !game.session || !game.quest){transit_clear();return;}
    if(transit.session!=game.session || memcmp(transit.actors,actors,sizeof actors)){
        transit_clear();
        transit.session=game.session;transit.since=now;
        memcpy(transit.actors,actors,sizeof actors);
        InterlockedExchange(&transit_count,0);
        return;
    }
    if(!transit.reliable){
        // Network node IDs and hunter slots need not agree. A host changes
        // its fan-out together only if every current guest's link is live.
        uint64_t oldest=now;
        for(unsigned i=0;i<4;i++)if(actors[i] && (!game.me || i==0)){
            uint64_t t=transit.aux[i];
            if(!t || t>now || now-t>=TRANSIT_FRESH)return;
            if(t<oldest)oldest=t;
        }
        for(unsigned k=game.me?0:1;k<(game.me?1:8);k++){
            uint64_t rx=(uint64_t)InterlockedCompareExchange64(&transit_rx[k],0,0);
            if(rx<transit.since+TRANSIT_WARMUP || rx>=oldest || now-rx<TRANSIT_GAP)continue;
            transit.reliable=true;
            if(trace)host->log("[gb-route] reliable gap=%llu aux_age=%llu at=%llu party=%u path=%u\n",
                               now-rx,now-oldest,now,peers+1,k);
            break;
        }
    }
    if(transit.reliable)InterlockedExchange64(&transit_lease,(LONG64)(now+TRANSIT_LEASE));
}
static bool prepare_transit(HMODULE exe){
    if(getenv("MHGU_GREATBOW_NATIVE_ROUTE"))return true;
    HMODULE ws=GetModuleHandleA("ws2_32.dll");
    void *deliver=(void*)GetProcAddress(exe,"vsock_deliver");
    local_ip=(void*)GetProcAddress(exe,"ldn_own_ip");
    void *send=ws?(void*)GetProcAddress(ws,"sendto"):NULL;
    if(!local_ip || !deliver || !send)return false;
    transit_base=(uintptr_t)exe;
    return MH_CreateHook(deliver,(void*)transit_deliver,(void**)&deliver_next)==MH_OK &&
           MH_CreateHook(send,(void*)transit_datagram,(void**)&datagram_next)==MH_OK;
}
