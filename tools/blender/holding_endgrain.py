"""Split only the cut ends of the exported solid timbers for radial grain.

The building and church generators register each end triangle fan from the
same grid that produced it. Preserve a single welded Blender object for the
manifold tests. The exported seam retains bit-identical positions.
"""
import numpy as np

from holding_build_parts import ENDS, SKINS
from holding_craft_maps import SPEC

CHARTS = {}


def split(name, vertices, triangles):
    if name not in SKINS or name not in ENDS:
        return vertices, triangles
    kind, uv, pos = SKINS[name]
    if kind != 'timber' or not np.array_equal(pos,vertices[:,:3]):
        raise ValueError('unexpected cut timber layout '+name)
    # One copy of each perimeter, shared by all its cap triangles.
    rings, centers, counts = np.asarray(ENDS[name],dtype=np.int32).T
    total = counts.sum()
    n = len(vertices)
    starts = counts.cumsum()-counts
    ring = np.arange(total)+np.repeat(rings-starts,counts)
    copy = np.arange(total)+n
    lookup = np.full(n,-1,np.int32)
    lookup[centers] = centers
    lookup[ring] = copy
    center = np.zeros(n,bool)
    center[centers] = True
    faces = triangles.reshape(-1,3)
    cap = center[faces].any(axis=1)
    new = lookup[faces[cap]]
    if len(new)!=total or new.min()<0 or not np.all(center[faces[cap]].sum(axis=1)==1):
        raise ValueError('broken timber cap '+name)
    faces[cap] = new
    raw = np.concatenate((vertices, vertices[ring]))
    coords = np.concatenate((uv,uv[ring]))
    # Use the local cut plane even if the beam is crooked or splayed.
    v = pos[ring].astype(float)-np.repeat(pos[centers],counts,axis=0)
    after = np.arange(1,total+1)
    after[starts+counts-1] = starts
    cross = np.add.reduceat(np.cross(v,v[after]),starts,axis=0)
    sizes = np.linalg.norm(cross,axis=1)
    if sizes.min()<1.e-12:
        raise ValueError('collapsed timber end '+name)
    normals = cross/sizes[:,None]
    hint = np.eye(3)[np.argmin(abs(normals),axis=1)]
    tangent = np.cross(hint,normals)
    tangent /= np.linalg.norm(tangent,axis=1)[:,None]
    plane = np.stack([tangent,np.cross(normals,tangent)],axis=2)
    cuts = np.einsum('ij,ijk->ik',v,np.repeat(plane,counts,axis=0))
    # Off-centre growth rings, with both cuts sharing a stock offset.
    # Light variations in thickness are geometry. No illumination goes here.
    offset = .074*np.column_stack((np.sin(centers[::2]*.784),np.cos(centers[::2]*.267)))
    offset = np.repeat(offset,2,axis=0)
    extent = np.asarray(SPEC['endgrain'][2:4])
    coords[centers] = offset/extent
    coords[copy] = (cuts+np.repeat(offset,counts,axis=0))/extent
    normals *= np.where((normals*vertices[centers,4:7]).sum(axis=1)<0.,-1.,1.)[:,None]
    raw[centers,4:7] = normals
    raw[copy,4:7] = np.repeat(normals,counts,axis=0)
    CHARTS[name] = np.concatenate((centers,copy))
    SKINS[name] = (kind,coords,raw[:,:3].copy())
    return raw, triangles
