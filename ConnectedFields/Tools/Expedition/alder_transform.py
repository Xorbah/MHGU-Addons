"""Observe guest HP across native hit synchronization only in traced sessions."""


def once(source, anchor, replacement):
    if source.count(anchor) != 1:
        raise ValueError("expected one occurrence of " + repr(anchor[:80]))
    return source.replace(anchor, replacement)

def transform(source):
    if "AlderEntry" in source or '"alder_hook.h"' in source:
        raise ValueError("expected an unmodified Larch source")
    policy='#include "alder_hp.h"'
    hook='#include "alder_hook.h"'
    start='static void observe_apply(GuestCpu *cpu){'
    source=once(source,start,policy+'\n'+hook+'\n'+start)
    call='    native_apply(cpu);'
    entry='trace ? alder_hp_enter(p.en,p.info) : (AlderEntry){0}'
    leave='if(trace)alder_hp_leave(alder_hp_start);'
    source=once(source,call,'    AlderEntry alder_hp_start='+entry+';\n'+call+'\n    '+leave)
    return source
