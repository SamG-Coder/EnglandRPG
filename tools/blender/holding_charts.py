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


def project(vertices,triangles,coords,*,max_ratio=None):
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
    if max_ratio is not None:
        # The joined strap and tiny cap fans can have the expected area
        # while stretching in opposite directions along the two axes.
        # The trace divided by the area product equals r + 1/r for the
        # ratio r of the two principal stretches. Avoid division at a pole.
        du = b[:,1:2]*ab-a[:,1:2]*ac
        dv = a[:,0:1]*ac-b[:,0:1]*ab
        trace = np.sum(du*du+dv*dv, axis=1)
        edge |= trace > (max_ratio+1./max_ratio)*area*projected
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


def fired(vertices, triangles, uv, coverage):
    """Split only the address at the glaze boundary. Keep interpolated paint."""
    from holding_craft_maps import CLAY, GLAZE
    if (coverage.domain != 'POINT' or coverage.data_type != 'FLOAT'
            or len(coverage.data) != len(vertices) or len(uv) != len(vertices)):
        raise ValueError('expected fired ware in point order')
    amount = np.empty(len(vertices), np.float32)
    coverage.data.foreach_get('value', amount)
    if not np.all((amount >= 0.) & (amount <= 1.)):
        raise ValueError('invalid glaze coverage')
    # The firing colour, specular weight and roughness still interpolate
    # through the transition. A texture record is constant over a triangle.
    tri = triangles.reshape(-1, 3)
    coated = amount[tri].mean(axis=1) >= .5
    keys, indices = np.unique((tri*2+coated[:,None]).ravel(), return_inverse=True)
    source, glass = divmod(keys, 2)
    chart = uv[source]
    chart[:,2] = np.where(glass, GLAZE, CLAY)
    return vertices[source], indices.astype('i4'), chart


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
        if kind not in ('ashlar','limewash','flagstone','lime_mortar','chalk','slate','iron','plaster','straw','stubble'):
            return vertices,triangles
        if not np.array_equal(vertices[:,:3],xyz):
            raise ValueError('unregistered structural surface '+name)
        if surfaces is not SKINS:
            from holding_church_parts import PERIODS
            period=PERIODS[kind]
        elif kind=='stubble':
            import holding_craft_maps as craft
            period=craft.SPEC[kind][2:4]
        else:
            period=house.SPEC[kind][2:4]
        change=project(vertices,triangles,uv*period,
                       max_ratio=6.5 if kind in ('straw','stubble') else None)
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
    coverage=ob.data.attributes.get('glaze_coverage')
    if coverage is not None:
        vertices,triangles,uv=fired(vertices,triangles,uv,coverage)
        CORNERS[name]=uv
    blank=ob.data.attributes.get('holding_blank')
    if blank is not None:
        from holding_wood import section
        stock=np.empty_like(uv)
        blank.data.foreach_get('vector',stock.ravel())
        vertices,triangles,uv=section(vertices,triangles,uv,stock)
        CORNERS[name]=uv
    size=ob.matrix_world.to_scale()[0]
    change=project(vertices,triangles,uv[:,:2].astype(float)*size,
                   max_ratio=6.5 if coverage is not None else None)
    if change is None:
        return vertices,triangles
    source,idx,chart=change
    CORNERS[name]=np.column_stack((chart/size,uv[source,2])).astype('f')
    return vertices[source],idx
