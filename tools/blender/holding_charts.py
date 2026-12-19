"""Native-only seams for steep stone returns, cut blocks and curved fittings.

Blender keeps continuous objects for support and manifold tests. When a
physical chart looks nearly along the face, move that face to the broad
plane of the same material. Keep every position, normal and triangle.
"""
import numpy as np
import bpy
import holding_endgrain
from holding_build_parts import SKINS

CORNERS = {}


def project(vertices,triangles,coords):
    """Input coordinates are in metres. A split keeps the shared outline."""
    tri = triangles.reshape(-1,3)
    xyz = vertices[:,:3].astype(float)
    ab = xyz[tri[:,1]]-xyz[tri[:,0]]
    ac = xyz[tri[:,2]]-xyz[tri[:,0]]
    normal = np.cross(ab,ac)
    area = np.linalg.norm(normal,axis=1)
    a = coords[tri[:,1]]-coords[tri[:,0]]
    b = coords[tri[:,2]]-coords[tri[:,0]]
    projected = np.abs(a[:,0]*b[:,1]-a[:,1]*b[:,0])
    # Use the authored directions wherever they describe the material.
    edge = (projected < .155*area) | (projected>area*6.5)
    if not edge.any():
        return None
    axis = np.zeros(len(tri),dtype='i4')
    axis[edge] = 1+np.argmax(abs(normal[edge]),axis=1)
    # A face uses exactly one plane. Reuse its corners on adjacent parts
    # of the same cut. Select the vertical axis for vertical surfaces.
    packed = tri*4+axis[:,None]
    keys,indices = np.unique(packed.ravel(),return_inverse=True)
    source,plane = divmod(keys,4)
    uv = coords[source].copy()
    centre = np.floor(xyz.mean(axis=0))
    for i,(x,y) in enumerate(((1,2),(0,2),(0,1)),1):
        take = plane==i
        uv[take] = (xyz[source[take]]-centre)[:,[x,y]]
    return source,indices.astype('i4'),uv


def seam(name,vertices,triangles):
    if name=='H01 bread work | Hollowed trough and end grips':
        import holding_baking_vessel
        return holding_baking_vessel.split(vertices,triangles)
    if name in SKINS and SKINS[name][0]=='timber':
        return holding_endgrain.split(name,vertices,triangles)
    import holding_build_maps as house
    surfaces = SKINS
    if name.startswith("St Martin's") and name not in surfaces:
        import holding_church_parts
        surfaces = holding_church_parts.LAYOUTS
    if name in surfaces:
        kind,uv,xyz = surfaces[name]
        if kind not in ('ashlar','chalk','slate','iron','plaster','straw'):
            return vertices,triangles
        if not np.array_equal(vertices[:,:3],xyz):
            raise ValueError('unregistered structural surface '+name)
        if kind=='ashlar':
            from holding_church_parts import PERIODS
            period=PERIODS[kind]
        else:
            period=house.SPEC[kind][2:4]
        change=project(vertices,triangles,uv*period)
        if change is None:
            return vertices,triangles
        source,idx,chart=change
        surfaces[name]=(kind,(chart/period).astype('f'),xyz[source])
        return vertices[source],idx

    ob=bpy.context.scene.objects[name]
    # Leave the solidified table linen to its explicit selvage. Elsewhere
    # intrinsic arc length remains authoritative, except on steep returns.
    if ob.modifiers:
        return vertices,triangles
    attr=ob.data.attributes.get('holding_surface')
    if attr is None:
        return vertices,triangles
    uv=np.empty((len(attr.data),3),'f')
    attr.data.foreach_get('vector',uv.ravel())
    blank=ob.data.attributes.get('holding_blank')
    if blank is not None:
        from holding_wood import section
        stock=np.empty_like(uv)
        blank.data.foreach_get('vector',stock.ravel())
        vertices,triangles,uv=section(vertices,triangles,uv,stock)
        CORNERS[name]=uv
    size=ob.matrix_world.to_scale()[0]
    change=project(vertices,triangles,uv[:,:2].astype(float)*size)
    if change is None:
        return vertices,triangles
    source,idx,chart=change
    CORNERS[name]=np.column_stack((chart/size,uv[source,2])).astype('f')
    return vertices[source],idx
