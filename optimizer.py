"""Find in-range meals using two partial sums and range indexes."""
from contextvars import ContextVar
from bisect import bisect_right
from functools import lru_cache
from heapq import nsmallest
from time import monotonic


def check_time(deadline):
    if monotonic() >= deadline:
        raise ValueError('Подбор занял слишком много времени. Повторите запрос или сократите состав.')


def partial(pools, cap, deadline):
    rows = [(0,0,0,0,0,())]
    for pool in pools:
        next_rows = []
        for j,(p,k,b,f,c,ids) in enumerate(rows):
            if j%128 == 0:
                check_time(deadline)
            for x,y,z,u,v,i in pool:
                if x+p <= cap:
                    next_rows.append((x+p,y+k,z+b,u+f,v+c,ids+(i,)))
                    if len(next_rows)>40000:
                        raise ValueError('Слишком много сочетаний. Уточните категории или бюджет.')
        rows=next_rows
    return rows


def index_column(rows, i):
    masks={}
    for j,row in enumerate(rows):
        masks[row[i]]=masks.get(row[i],0) | (1<<j)
    keys=sorted(masks)
    prefix=[0]
    for key in keys:
        prefix.append(prefix[-1] | masks[key])
    return keys,prefix


_deadline=ContextVar('deadline')


def search(pools, budget, target, deadline):
    check_time(deadline)
    token=_deadline.set(deadline)
    try:
        result=ranked(pools,budget,tuple(target))
        check_time(deadline)
        return result
    finally:
        _deadline.reset(token)


@lru_cache(maxsize=128)
def ranked(pools,budget,target):
    deadline=_deadline.get()
    halves=[[],[]]
    sizes=[1,1]
    for pool in sorted(pools,key=len,reverse=True):
        side=int(sizes[0]>sizes[1])
        halves[side].append(pool)
        sizes[side]*=len(pool)
    left,right=sorted(halves,key=lambda h:sum(min(r[0] for r in p) for p in h))
    def minimum(h):
        return sum(min(r[0] for r in p) for p in h)
    a=partial(left,budget-minimum(right),deadline)
    b=partial(right,budget-minimum(left),deadline)
    if not a or not b:
        return ()
    if len(b)>len(a):
        a,b=b,a
    idx=[index_column(b,i) for i in range(5)]
    check_time(deadline)
    intervals=[(x-x//10,x+x//10) for x in target]
    weights=[w/max(1,t) for w,t in zip((5,2,1,1),target)]
    def score(row):
        return sum(abs(row[i+1]-target[i])*weights[i] for i in range(4))
    best=[]
    for j,x in enumerate(a):
        if j%128==0:
            check_time(deadline)
        keys,prefix=idx[0]
        mask=prefix[bisect_right(keys,budget-x[0])]
        for i,(lo,hi) in enumerate(intervals,1):
            if not mask:
                break
            keys,prefix=idx[i]
            mask &= prefix[bisect_right(keys,hi-x[i])] ^ prefix[bisect_right(keys,lo-x[i]-1)]
        while mask:
            bit=mask & -mask
            y=b[bit.bit_length()-1]
            mask ^= bit
            row=tuple(x[i]+y[i] for i in range(5))
            best.append((score(row),row[0],x[5]+y[5]))
            if len(best)>=2048:
                check_time(deadline)
                best=nsmallest(20,best)
    if not best:
        # Manual alternatives only. Each sampled half is paired within budget.
        b.sort()
        prices=[r[0] for r in b]
        for j,x in enumerate(a):
            if j%128==0:
                check_time(deadline)
            end=bisect_right(prices,budget-x[0])
            for i in range(0,end,max(1,end//8)):
                y=b[i]
                row=tuple(x[k]+y[k] for k in range(5))
                best.append((score(row),row[0],x[5]+y[5]))
            if len(best)>2048:
                best=nsmallest(20,best)
    return tuple(ids for _,_,ids in nsmallest(20,best))
