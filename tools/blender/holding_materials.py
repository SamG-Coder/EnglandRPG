"""Finish the native scene by applying registered, metre-scaled maps to craft groups.

The archived room exporter retains the physical base colour, gloss and
roughness. This pass is deliberately strict about unsigned / missing labels.
It does not project a default map onto an object with unknown construction.
"""
from hashlib import sha256
import json
from pathlib import Path
import struct

import bpy
import numpy as np

import holding_build_maps as house
import holding_craft_maps as craft
import holding_ground_detail as soil
import holding_charts


def append_tile(out, name, materials):
    source = craft if name in craft.SPEC else house
    w,h,dx,dy,_,retention = source.SPEC[name]
    payload, albedo, rough = source.tile(name)
    if name in craft.BLADE_TILES:
        retention *= craft.BLADE_SCATTER
    if out.tell()%4 or payload.shape != (3,h,w,4):
        raise ValueError('unexpected physical map layout '+name)
    out.write(bytes((-out.tell())%64))
    address = out.tell()//4
    if int(np.float32(address)) != address:
        raise ValueError('imprecise map address')
    out.write(struct.pack('<II', w, h))
    out.write(payload)
    materials[name] = dict(address=address, metres=(dx,dy), tint=tuple(retention/albedo),
                           roughness=1./rough)


def extend_hem(ob, vertices, uv, triangles=None):
    """Carry a rectangular metre chart around the four sides of a solidified cloth.

    The village linen has a point chart. The studio runner has a loop chart
    and can unwrap each side independently, leaving both broad faces intact.
    """
    n = len(ob.data.vertices)
    if triangles is None:
        xyz, chart = vertices[:, :3], uv
    else:
        mesh = ob.evaluated_get(bpy.context.evaluated_depsgraph_get()).data
        if len(mesh.vertices) != 2*n or len(mesh.loops) != len(uv):
            raise ValueError("unexpected solidified loops on "+ob.name)
        ids = np.empty(len(uv), np.int32)
        mesh.loops.foreach_get("vertex_index", ids)
        xyz = np.full((2*n, 3), np.nan, np.float32)
        chart = np.full((2*n, 2), np.nan, np.float32)
        xyz[ids], chart[ids] = vertices[:, :3], uv
        if not np.array_equal(chart[ids], uv):
            raise ValueError("expected a continuous cloth chart on "+ob.name)
        face = triangles.reshape(-1, 3)
        reverse = ids[face] >= n
        side = reverse.any(axis=1) & ~reverse.all(axis=1)
        rim_faces = face[side]
        remaining = np.ones(len(rim_faces), bool)
    if len(xyz) != 2*n or not np.array_equal(chart[:n], chart[n:]):
        raise ValueError("unpaired solidified cloth on "+ob.name)
    thickness = np.linalg.norm(xyz[:n]-xyz[n:], axis=1)
    if not np.isfinite(thickness).all() or thickness.min() <= 0.:
        raise ValueError("invalid cloth thickness on "+ob.name)
    for axis in range(2):
        column = chart[:n, axis]
        for value, direction in ((column.min(), -1.), (column.max(), 1.)):
            if triangles is None:
                rim = column == value
                uv[n:, axis][rim] += thickness[rim]*direction
            else:
                along = (chart[ids[rim_faces], axis] == value).all(axis=1)
                corners = np.unique(rim_faces[along])
                back = corners[ids[corners] >= n]
                uv[back, axis] += thickness[ids[back]-n]*direction
                remaining[along] = False
    if triangles is not None and (not len(rim_faces) or remaining.any()):
        raise ValueError("incomplete cloth perimeter on "+ob.name)


def assign(name, v, materials, out):
    import holding_pond
    if name==holding_pond.NAME:
        return holding_pond.assign(v,materials,out)
    ob = bpy.context.scene.objects[name]
    # Match bench.export's evaluated geometry, including the cloth selvage.
    mesh = ob.evaluated_get(bpy.context.evaluated_depsgraph_get()).data if ob.modifiers else ob.data
    chart = mesh.attributes.get('holding_surface')
    if chart is None or chart.domain != 'POINT' or chart.data_type != 'FLOAT_VECTOR':
        raise ValueError('missing authored surface on '+name)
    seam = holding_charts.CORNERS.get(name)
    if ((len(chart.data) if seam is None else len(seam)) != len(v)
            or np.any(v[:,14] != -1.) or np.any(v[:,11] != 0.)):
        raise ValueError(f'wrong point layout for {name}, expected {len(v)}, got {len(chart.data)}')
    if seam is None:
        coords = np.empty((len(v),3),np.float32)
        chart.data.foreach_get('vector',coords.ravel())
    else:
        coords = seam
    if name == 'Linen | folded over working edge':
        points = len(ob.data.vertices)
        if len(v)!=2*points or not np.array_equal(coords[:points,2],coords[points:,2]):
            raise ValueError('unexpected solidified table linen')
        extend_hem(ob, v, coords[:,:2])
    scale = np.asarray(ob.matrix_world.to_scale(),float)
    if not np.allclose(scale,scale[0]) or scale[0]<=0.:
        raise ValueError('non-uniform material scale for '+name)
    for code in np.unique(coords[:,2]):
        if code not in craft.FAMILY:
            raise ValueError('unknown material code '+str(code)+' on '+name)
        family = craft.FAMILY[code]
        if family not in materials:
            append_tile(out, family, materials)
        mat = materials[family]
        ids = coords[:,2] == code
        v[ids,12:14] = coords[ids,:2]*(scale[0]/np.asarray(mat['metres']))
        v[ids,14] = mat['address']
        v[ids,3] = np.minimum(1.,v[ids,3]*mat['roughness'])
        house.apply_colour(family, v, mat['tint'], ids)
    if not np.isfinite(v).all() or v[:,8:11].max()>2.:
        raise ValueError('invalid material values on '+name)


def pack(path, data, registered):
    stem = Path(path)
    mesh, maps = stem.with_suffix('.bin'), stem.with_suffix('.maps')
    n,m = data['vertices'],data['triangles']
    faces = np.memmap(mesh,'<u4','r',shape=(m,3),offset=n*64)
    ranges = house.spans(data,faces)
    v = np.memmap(mesh,'<f4','r+',shape=(n,16))
    if len(ranges)!=len(data['parts']) or not data.get('maps'):
        raise ValueError('invalid native material export')
    materials = dict(registered)
    materials['ground'] = dict(address=0,metres=[soil.PERIOD]*2)
    if data.pop('sward',False):
        materials['sward'] = dict(address=2+3*soil.SIZE**2,metres=[soil.PERIOD]*2)
    panels = {name for name, span in ranges.items() if v[span.start, 11] in (1., 2.)}
    with maps.open('ab') as out:
        for name,span in ranges.items():
            if name not in panels and np.any(v[span,14]<0.):
                assign(name,v[span],materials,out)
    v.flush()
    # Inventory the actual payload. Keep part counts and material counts
    # separate, as one article can contain many parts or multiple materials.
    labels = {info['address']:name for name,info in materials.items()}
    if len(labels)!=len(materials):
        raise ValueError('duplicate material address')
    parts = {}
    offset = 0
    for part in data['parts']:
        name,count = part['name'],part['triangles']
        ids = faces[offset:offset+count]
        offset += count
        if name in panels:
            continue
        tags = v[ids,14]
        if np.any(tags!=tags[:,:1]) or np.min(tags)<0:
            raise ValueError('unmapped or mixed face in '+name)
        keys,ns = np.unique(tags[:,0],return_counts=True)
        span = ranges[name]
        parts[name] = dict(triangles=count,vertices=span.stop-span.start,
                           materials={labels[int(i)]:int(c) for i,c in zip(keys,ns)})
    del faces,v
    inventory = {}
    with maps.open('rb') as records:
        for name,info in materials.items():
            index = info['address']
            records.seek(index*4)
            w,h = struct.unpack('<II',records.read(8))
            size = 12*w*h
            raw = records.read(size)
            if len(raw)!=size or not size:
                raise ValueError('incomplete map '+name)
            inventory[name] = dict(address=index,texels=[w,h],metres=info['metres'],
                                   sha256=sha256(raw).hexdigest())
    stem.with_suffix('.surfaces.json').write_text(json.dumps(
        dict(maps=inventory,parts=parts),indent=2,allow_nan=False)+'\n',encoding='utf8')
    print('SURFACES',len(parts),'mapped groups,',len(inventory),'tiles,',maps.stat().st_size,
          'bytes excluding TreeGen',flush=True)
