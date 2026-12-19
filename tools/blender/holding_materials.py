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
        # Solidify copies the top coordinates to the reverse. Carry the
        # weave around the four free edges over the real folded thickness.
        points = len(ob.data.vertices)
        if len(v)!=2*points or not np.array_equal(coords[:points],coords[points:]):
            raise ValueError('unexpected solidified table linen')
        uv = coords[points:,:2]
        thickness = np.linalg.norm(v[:points,:3]-v[points:,:3], axis=1)
        for axis in range(2):
            lo,hi = uv[:,axis].min(),uv[:,axis].max()
            for value,direction in ((lo,-1.),(hi,1.)):
                rim = uv[:,axis]==value
                uv[rim,axis] += thickness[rim]*direction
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
        v[ids,8:11] *= mat['tint']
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
    with maps.open('ab') as out:
        for name,span in ranges.items():
            if name!='Emitter' and np.any(v[span,14]<0.):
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
        if name=='Emitter':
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
