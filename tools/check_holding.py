"""Inspect the surfaces actually exported to the native West Row scene.

Accept a scene JSON and optionally --report FILE. Blender and TreeGen are
not needed. This check treats packed mesh groups, distinct materials, tree
recipes, placements and physical objects as different quantities.
"""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import struct

import numpy as np

from check_scene import limits


def check(ok, reason):
    if not ok:
        raise ValueError(reason)


def dimensions(p, t):
    # Work on actual packed float32 coordinates, accumulating in float64.
    a = p[:, 1].astype('d') - p[:, 0]
    b = p[:, 2].astype('d') - p[:, 0]
    u = t[:, 1].astype('d') - t[:, 0]
    v = t[:, 2].astype('d') - t[:, 0]
    world = np.linalg.norm(np.cross(a, b), axis=1)
    tex = np.abs(u[:, 0]*v[:, 1]-u[:, 1]*v[:, 0])
    check(np.isfinite(world).all() and np.isfinite(tex).all(), 'non-finite geometry')
    # material.glsl skips tangent perturbation below this UV determinant.
    return world, tex


def inspect_shoots(record, maps, points, uv, faces):
    """Measure the packed supports and check each blade finishes inside its panel."""
    shoots = record['shoots']
    profile = shoots['profile']
    name = record['id']
    count = shoots['regular']
    end = 9*count
    check(len(points) == end+131*shoots['sculpted'], 'shoot count '+name)
    panels = np.floor(uv*2).astype('i1')
    tiles = panels[:, 0]+2*panels[:, 1]
    check(not np.ptp(tiles[faces], axis=1).any(), 'leaf across atlas seam '+name)
    cards = tiles[:end:9]
    check(not np.any(cards > 2) and (cards == 2).sum() == shoots['singles'],
          'single leaf panel '+name)
    sculpted = tiles[end:].reshape(-1, 131)
    check((sculpted[:, :119] == 2).all() and (sculpted[:, 119:] == 3).all(),
          'sculpted leaf and petiole '+name)
    coverage = []
    for i in (0, 1):
        alpha = maps[0, :256, 256*i:256*i+256, 3]
        occupied = alpha >= 128
        check(occupied[1, 122:134].any() and not alpha[-3:].any()
              and not alpha[:, :3].any() and not alpha[:, -3:].any()
              and not alpha[:3, :122].any() and not alpha[:3, 135:].any(),
              'broken stem or clipped contour '+name)
        coverage.append(int(occupied.sum()))
    check(coverage == shoots['coverage'], 'changed leaf coverage '+name)
    # TreeGen compacts the refined specimens in index order. Other
    # specimens retain row order. Identify the apex from the first face.
    tip = 6 if faces[0, 2] == 2 else 7
    lengths = np.linalg.norm(points[tip:end:9]-points[1:end:9], axis=1)
    lengths[cards != 2] *= profile['fraction']
    detail = np.linalg.norm(points[end+115::131]-points[end+6::131], axis=1)
    lengths = np.r_[lengths, detail]
    ratio = lengths/profile['length']
    check(.77 < ratio.min() and ratio.max() < 1.23, 'blade length '+name)
    return dict(shoots=int((cards != 2).sum()), single_blades=int((cards == 2).sum()+len(detail)),
                blade_mm=np.round(1000*np.percentile(lengths, [10, 50, 90]), 1).tolist())


def inspect_tree(directory, record):
    name = record['id']
    check(name.replace('-', '').isalnum(), 'unexpected species key')
    blob = (directory/(name+'.treegen')).read_bytes()
    check(sha256(blob).hexdigest()==record['sha256'], 'tree digest '+name)
    check(blob[:4]==b'TGE1', 'tree header '+name)
    cursor = 8+struct.unpack_from('<I', blob, 4)[0]
    meta = json.loads(blob[8:cursor])
    check(meta['profile']=='full' and len(meta['levels'])==1, 'full level expected '+name)
    check(record['recipe']['detail']=='closeup', 'tree quality '+name)
    check(len(meta['materials'])==len(meta['levels'][0]['parts'])==2, 'tree parts '+name)
    details = {}
    for label, material in zip(('bark','leaf'),meta['materials'],strict=True):
        maps = material['maps']
        w, h = (maps[0][key] for key in ('width','height'))
        check(material['name']==label and len(maps)==3 and w==h==record['recipe']['resolution']
              and all((x['width'],x['height'])==(w,h) for x in maps), 'tree maps '+name)
        details[label] = dict(texels=[w,h])
        if label == "leaf" and "shoots" in record:
            check(w == 512, "expected 512 px shoot atlas")
            leaf_maps = np.frombuffer(blob, 'u1', 12*w*h, cursor).reshape(3, h, w, 4)
        cursor += 12*w*h
    vertices = triangles = 0
    for part in meta['levels'][0]['parts']:
        n, m, label = part['n'], part['i'], part['name']
        p = np.frombuffer(blob,'<f4',3*n,cursor).reshape(-1,3)
        uv = np.frombuffer(blob,'<f4',2*n,cursor+36*n).reshape(-1,2)
        faces = np.frombuffer(blob,'<u4',m,cursor+48*n).reshape(-1,3)
        cursor += 48*n+4*m
        check(n>=3 and faces.max()<n, 'tree indices '+name)
        if label == 'leaf' and 'shoots' in record:
            details[label].update(inspect_shoots(record, leaf_maps, p, uv, faces))
        world, tex = dimensions(p[faces],uv[faces])
        details[label].update(triangles=len(faces),collapsed=int((tex<=1.e-12).sum()),
                              degenerate=int((world<=1.e-14).sum()))
        vertices += n
        triangles += len(faces)
    check(cursor==len(blob), 'unexpected tree size '+name)
    return dict(vertices=vertices, triangles=triangles, parts=details)


def inspect_landscape(path, data):
    region = data.get('landscape')
    if region is None:
        return None
    n = region['side']
    origin, span = (np.asarray(region[k], float) for k in ('origin', 'extent'))
    check(origin.shape == span.shape == (2,) and np.isfinite(origin+span).all()
          and np.all(span > 0.), 'invalid landscape bounds')
    source = path.with_suffix('.land')
    check(isinstance(n, int) and 16 <= n <= 4096 and n & (n-1) == 0 and
          source.stat().st_size == n*n*4, 'invalid landscape resolution')
    image = np.memmap(source, 'u1', 'r', shape=(n, n, 4))
    rim = np.vstack((image[0], image[-1], image[:, 0], image[:, -1]))
    check(np.all(rim == [96, 96, 96, 0]), 'non-neutral landscape seam')
    check(image[:, :, :3].min() > 0 and image[:, :, 3].max() > 0, 'empty landscape material')
    return dict(side=n, metres_per_pixel=(span/n).tolist(),
                worn_m2=float(np.mean(image[:, :, 3])*span.prod()/255.))


def inspect(path):
    data = json.loads(path.read_bytes())
    surface = json.loads(path.with_suffix('.surfaces.json').read_bytes())
    groups, materials = surface['parts'], surface['maps']
    names, scale = {}, {}
    with path.with_suffix('.maps').open('rb') as f:
        for name, tile in materials.items():
            addr = tile['address']
            check(addr not in names and int(np.float32(addr))==addr, 'map address '+name)
            f.seek(4*addr)
            wh = struct.unpack('<II',f.read(8))
            check(list(wh)==tile['texels'], 'map dimensions '+name)
            payload = f.read(12*wh[0]*wh[1])
            check(len(payload)==12*wh[0]*wh[1] and sha256(payload).hexdigest()==tile['sha256'],
                  'map content '+name)
            names[addr] = name
            scale[addr] = np.prod(tile['metres'])
    n,m = data['vertices'],data['triangles']
    mesh = path.with_suffix('.bin')
    check(mesh.stat().st_size==n*64+m*12, 'export file length')
    vert = np.memmap(mesh,'<f4','r',shape=(n,16))
    ids = np.memmap(mesh,'<u4','r',shape=(m,3),offset=n*64)
    cursor = 0
    parts, bad = {}, []
    for entry in data['parts']:
        count, name = entry['triangles'],entry['name']
        block = ids[cursor:cursor+count]
        cursor += count
        check(len(block)==count and count>0 and block.max()<n, 'mesh range '+name)
        if vert[block[0,0],11]==1.:
            check(count==2 and (vert[block,11]==1.).all() and
                  entry.get('role','emitter')=='emitter','source panel')
            continue
        check(name not in parts and count==groups[name]['triangles'], 'group '+name)
        area = lost = stretched = 0.
        unc, deg, tint = 0, 0, Counter()
        for i in range(0,count,120000):
            tri = block[i:i+120000]
            xyz, uv = vert[tri,:3],vert[tri,12:14]
            world, tex = dimensions(xyz,uv)
            uvbad = tex<=1.e-12
            unc += int(uvbad.sum())
            deg += int((world<=1.e-14).sum())
            area += world.sum()*.5
            lost += world[uvbad].sum()*.5
            tags = vert[tri,14]
            check(np.all(tags==tags[:,:1]), 'surface seam crosses triangle in '+name)
            for a in np.unique(tags[:,0]):
                active = tags[:,0]==a
                check(a in names, 'unregistered tile on '+name)
                tint[names[a]] += int(active.sum())
                # This warns about projected-scale excursions. Curved stock
                # and cut surfaces need individual visual inspection.
                physical = tex[active]*scale[a]
                size = world[active]
                stretched += size[(physical>size*10)|(size>physical*10)].sum()*.5
        check(dict(tint)==groups[name]['materials'], 'material counts disagree '+name)
        if unc or deg:
            bad.append(name)
        parts[name] = dict(triangles=count,area_m2=float(area),collapsed=unc,degenerate=deg,
                           unmapped_m2=float(lost),tenfold_area_difference_m2=float(stretched))
    check(cursor==m and set(parts)==set(groups), 'incomplete inventory')
    patches=data['site'].get('patches',{})
    template=instances=placed=0
    for name,poses in patches.items():
        check(name in parts and len(poses)>0, 'missing plant template '+name)
        p=np.asarray(poses, dtype=np.float32)
        check(p.shape==(len(poses),7) and np.isfinite(p).all() and
              np.all(np.abs(p[:,:3])<10000.) and np.all((p[:,4]>=.1)&(p[:,4]<=4.)) and
              np.all(np.hypot(p[:,5],p[:,6])<=2.), 'invalid field transform '+name)
        instances+=len(poses)
        template+=parts[name]['triangles']
        placed+=parts[name]['triangles']*len(poses)
        parts[name]['placements']=len(poses)
    trees = {}
    plants = Counter(p['species'] for p in data['site']['plants'])
    if plants:
        directory = path.parent/'trees'
        info = json.loads((directory/'species.json').read_bytes())
        for record in info['plants']:
            name = record['id']
            if name in plants:
                trees[name] = inspect_tree(directory,record)
                trees[name]['placed'] = plants[name]
                for label, piece in trees[name]['parts'].items():
                    if piece['collapsed'] or piece['degenerate']:
                        bad.append(name+' '+label)
        check(set(plants)==set(trees),'missing planted species')
    tree_geometry=sum(t['triangles'] for t in trees.values())
    tree_triangles=sum(t['placed']*t['triangles'] for t in trees.values())
    # Mirror Site::place. A recipe contributes its geometry once, then
    # one bark and one leaf transform per tree, including the first.
    total = len(data['parts']) + 2*sum(plants.values()) + instances
    unique_vertices = n + sum(t['vertices'] for t in trees.values())
    most = limits()
    check(unique_vertices <= most['VERTEX_BUDGET'], 'site exceeds native vertex budget')
    check(m + tree_geometry <= most['TRIANGLE_BUDGET'], 'site exceeds native triangle budget')
    check(total <= most['INSTANCE_LIMIT'], 'site exceeds native instance budget')
    return dict(scene=path.name,groups=len(parts),mapped_tiles=len(names),native_triangles=m,
                templates=len(patches),field_instances=instances,placed_field_triangles=placed,
                instance_count=total,unique_triangles=m+tree_geometry,unique_vertices=unique_vertices,
                placed_triangles=m-template+placed+tree_triangles,
                trees=sum(plants.values()),tree_recipes=len(trees),tree_tiles=2*len(trees),
                placed_tree_triangles=tree_triangles,
                landscape=inspect_landscape(path, data),
                failures=bad,parts=parts,tree_assets=trees)


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('path',type=Path)
    parser.add_argument('--report',type=Path)
    args = parser.parse_args()
    report = inspect(args.path)
    if args.report:
        args.report.write_text(json.dumps(report,indent=2,allow_nan=False)+'\n',encoding='utf8')
    brief = {k:v for k,v in report.items() if k not in ('parts','tree_assets')}
    print(json.dumps(brief,indent=2))
    if report['failures']:
        for group in report['failures'][:30]:
            if group in report['parts']:
                result = report['parts'][group]
            else:
                tree, part = group.split()
                result = report['tree_assets'][tree]['parts'][part]
            print(group,result)
        raise SystemExit(1)
