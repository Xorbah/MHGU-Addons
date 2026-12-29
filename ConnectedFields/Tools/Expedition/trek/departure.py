"""Re-fit two native 5/6 shoulder cells without relaxing any acceptance limit."""
import re
import numpy as np



def refit(g,source,raster,wall_mask):
    start = source.index("static const TravelCell approach_5_52[] = {")
    end = source.index("};", start)
    block = source[start:end]
    records = list(re.finditer(r"\{([0-9,-]+)\}",block))
    table = [list(map(int,m.group(1).split(","))) for m in records]
    assert len(table)==108*99
    def cell(i):
        x,z=28500+(i%108)*100,-19800+(i//108)*100
        return np.array([x,max(g.heights(x,z)),z])
    corrections = {}
    # Work in the actual stored quantization. Enumerate nearby gradients and
    # minimize worst normalized vertical error over both nested probe squares.
    for i,j in ((2289,2398),(2181,2290)):
        assert table[i]==[0] and table[j][3]>0
        p=cell(i)
        x,y,z=p
        delta=np.arange(-100,101,25)
        h=raster(g,x+delta,z+delta)
        gx=round((h[4,6]-h[4,2])*2.5)
        gz=round((h[6,4]-h[2,4])*2.5)
        xx,zz=np.meshgrid(np.arange(gx-18,gx+19),np.arange(gz-18,gz+19))
        xx=xx.ravel()
        zz=zz.ravel()
        fit=round(y*4)*.25+(xx[:,None,None]*delta[None,None,:]+zz[:,None,None]*delta[None,:,None])/250.
        err=np.abs(h-fit)
        inner=err[:,2:7,2:7].max((1,2))
        outer=err.max((1,2))
        score=np.maximum(inner/9.,outer/25.)
        k=int(np.argmin(score))
        assert np.isfinite(h).all() and score[k]<=1. and np.hypot(xx[k],zz[k])<.45*250
        assert all(abs(np.diff(h,axis=d)).max()<=20. for d in (0,1))
        assert wall_mask(g,p[None,:])[0]
        q=cell(j)
        assert abs(y-q[1])<=.42*np.linalg.norm((p-q)[[0,2]])
        assert abs(i-j)==109 and table[i+1][0] and table[i+108][0]
        assert not g.gaps(p,q) and not g.blocked(p,q,90.)
        table[i]=[round(y*4),int(xx[k]),int(zz[k]),j+1,table[j][4]]
        corrections[i]=dict(center=p.tolist(),next=q.tolist(),inner=float(inner[k]),outer=float(outer[k]),
                            row=table[i])
    for i in sorted(corrections,reverse=True):
        m=records[i]
        block=block[:m.start()]+"{"+",".join(map(str,table[i]))+"}"+block[m.end():]
    return source[:start]+block+source[end:],corrections
