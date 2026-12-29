"""Add a disjoint Area 4 departure to the pinned Larch flight policy."""
from hashlib import sha256

BASE = 'c329caf4fae61e14dc4b85515b5accfb6a014f9f6081180da9b8074fd00394b6'

def render(source_text: str) -> str:
    """Return larch_flight.h text for the new paired build. No I/O."""
    code = source_text.replace('\r\n','\n')
    if sha256(code.encode('utf8')).hexdigest() != BASE:
        raise ValueError('Expected the original Larch paired flight header')
    def before(anchor, text):
        nonlocal code
        if code.count(anchor)!=1:
            raise ValueError('Unexpected Larch policy layout')
        code=code.replace(anchor,text+anchor)
    code=code.replace('The two corridors are disjoint.', 'The launch corridors are disjoint.')
    before('static const LarchRoute larch_from_two=', '''/* Second measured approach from Area 4. It shares the original
   landing deck but uses a separate launch and a different arc. */
static const LarchRoute hazel_four={
    28335.f,945.f,2407.36f, -694.f,-326.f,2237.58f,38250.f, -730.f,2238.f
};
''')
    before('    if(fabsf(v[2]-2221.f)', '''    if(v[0]>28300.f && v[0]<28535.f && fabsf(v[1]-613.f)<20.f &&
       fabsf(v[2]-2407.36f-.00585f*(v[0]-28335.f))<16.f)return &hazel_four;
''')
    before('    return hypotf(v[0]-r->deck_x', '''    /* Strict subset of the original Area 4 arrival gate. */
    if(r==&hazel_four)return hypotf(v[0]-r->deck_x,v[2]-r->deck_z)<100.f &&
        fabsf(v[2]-r->deck_z)<25.f && fabsf(v[1]-r->end_y)<30.f;
''')
    before('    return t>=-.003f', '''    if(r==&hazel_four &&
       !(fabsf(v[2]-(r->z+(r->end_z-r->z)*t))<16.f &&
         fabsf(v[1]-(r->y+(r->end_y-r->y)*t+r->curve*t*(1.f-t)))<180.f))return false;
''')
    before('    return larch_fresh(a,b) && larch_arc(r,b.pos) && dx>70.f', '''    if(r==&hazel_four &&
       !(fabsf(a.pos[2]-b.pos[2]-dx*.00585f)<2.f))return false;
''')
    before('    /* A changed action can only end', '''    /* No stale-HP recovery on this lane. Its measured flight had
       constant health and proves position only. */
    if(r==&hazel_four && hp!=p.health)return larch_clear(s);

''')
    return code
