"""Deterministic, scene-independent area samples for subpixel visibility.

The integrated slope error for an arbitrary projected line is a one-dimensional
CDF discrepancy. Averaging over line directions turns the absolute projected
separation into a constant times Euclidean distance. Drop terms independent of
the pattern and minimize the resulting energy on permutations of n strata.
"""
from math import asinh, hypot
import itertools, random


def integral(x,y):
    return (2*x*y*hypot(x,y)+x**3*asinh(y/x)+y**3*asinh(x/y))/6.


def pattern(n,restarts=48):
    def mean(x,y):
        return sum(integral(a,b) for a in [x,1.-x] for b in [y,1.-y])
    table=[[n*mean((x+.5)/n,(y+.5)/n) for y in range(n)] for x in range(n)]
    d=[[hypot(x,y)/n for y in range(n)] for x in range(n)]
    pairs=list(itertools.combinations(range(n),2))
    def score(p):
        return sum(table[i][y] for i,y in enumerate(p))-sum(d[j-i][abs(p[j]-p[i])] for i,j in pairs)
    rng=random.Random(21871+n)
    best=float("inf")
    answer=None
    for j in range(restarts):
        p=list(range(n))
        rng.shuffle(p)
        s=score(p)
        improved=True
        while improved:
            improved=False
            rng.shuffle(pairs)
            for a,b in pairs:
                p[a],p[b]=p[b],p[a]
                value=score(p)
                if value<s-1.e-10:
                    s=value
                    improved=True
                else: p[a],p[b]=p[b],p[a]
        if s<best-1.e-10: best,answer=s,p[:]
    # Order the four near-corner samples first to estimate whether a
    # footprint spans different layers. Keep the centre samples next.
    remaining=set(range(n))
    order=[]
    for x,y in [(0,0),(n-1,n-1),(n-1,0),(0,n-1)]:
        winner=min(remaining,key=lambda i:((i-x)**2+(answer[i]-y)**2,i))
        order.append(winner)
        remaining.remove(winner)
    order+=sorted(remaining,key=lambda i:(hypot(2*i+1-n,2*answer[i]+1-n),i))
    return [(x,answer[x]) for x in order]


if __name__=="__main__":
    for n in (4,8,12,16):
        print(n,pattern(n))