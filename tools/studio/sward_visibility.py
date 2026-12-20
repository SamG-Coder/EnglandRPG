"""Independent camera-centre ray masks for short field vegetation.

Use the real packed ground triangles and opaque vegetation instances. Static
village props are occluders. This control omits TreeGen, rigid motion, alpha
testing, lens jitter and reconstruction. It is intended for open ground, away
from overhanging trees and moving gates. The sun angle is a facing test only.
"""
from contextlib import closing
from hashlib import file_digest, sha256
import json
from pathlib import Path
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from embree_cpu import CPU, Mesh

# Pasture and Grazing are the two libraries made with holding_grazing._blades.
# Include the other rooted field groups only in the wider vegetation control.
TURF = {'Pasture', 'Grazing'}
OTHER = {'Wayside', 'Banks', 'Eaves', 'Verge', 'Fields'}
VERSION = 4

# Maximum lateral travel per metre. Match src/accel/meadow.rs. Unlisted
# meshes stay rigid, including direct strips and unnumbered foregrounds.
COMPLIANCE = {
    .078: ('Wayside | Bent', 'Wayside | Bent tips', 'Wayside | Rough pasture'),
    .073: ('Banks | Spent grass',),
    .055: ('Fields | Dale slope', 'Fields | Fallow', 'Banks | Sedge',
           'Wayside | Wet sedge', 'Grazing | Sheltered'),
    .050: ('Pasture | Rising', 'Wayside | Scattered blades'),
    .043: ('Banks | Rush sprays', 'Pasture | Low sprays', 'Wayside | Ribwort'),
    .038: ('Pasture | Combed', 'Grazing | New growth', 'Grazing | Grazed fans',
           'Wayside | Burnet', 'Wayside | Daisy', 'Banks | Short bank'),
    .028: ('Eaves | Worn shoots', 'Eaves | Torn grass', 'Eaves | Wall foot',
           'Pasture | Close bite', 'Fields | Grazed croft', 'Wayside | Grazed',
           'Wayside | Short edge', 'Wayside | Cropped tufts', 'Wayside | Wall',
           'Wayside | Short runners', 'Grazing | Torn ends'),
    .018: ('Banks | Curled dock', 'Grazing | Flattened'),
    .012: ('Fields | Cut grain', 'Pasture | Stubble'),
    .008: ('Banks | Brooklime',),
}


def compliance(name):
    kind, _, number = name.rpartition(' ')
    if len(number) != 2 or not number.isdigit():
        return 0.
    return next((v for v, kinds in COMPLIANCE.items() if kind in kinds), 0.)


def breeze(poses, wind, gain):
    """Horizontal tip displacement per metre. Match the breeze compute pass."""
    if not gain or not wind or wind == 86400.:
        return np.zeros((len(poses), 2), 'f')
    a, b = poses[:, :2].T
    i, j = a.view('u4'), b.view('u4')
    key = (i*np.uint32(0x9e3779b9)) ^ ((j << 7) | (j >> 25))
    phase = (key >> 8).astype('f')*np.float32(2*np.pi/16777216.)
    x, y = .96*a-.28*b, .28*a+.96*b
    t = np.float32(wind)
    front = .57*np.sin(.43*x+.28*y-1.48*t)+.43*np.sin(.25*x-.46*y-.86*t+.5)
    w = np.clip((front+.72)/1.57, 0., 1.)
    load = w*w*(3.-2.*w)
    wave = np.sin(1.53*x+.66*y-5.04*t+.62*front)
    flurry = np.sin(3.57*x-2.36*y-9.76*t+.65*phase)
    bend = .10+.55*load+(.12+.08*load)*wave+.085*flurry
    twist = .12*np.sin(.88*y-.26*x+1.71*t)+.06*np.cos(4.16*t+phase)
    k = np.clip(min(wind, 86400.-wind)/.28, 0., 1.)
    weight = np.float32(gain*k*k*(3.-2.*k))
    return weight*np.column_stack((.96*bend+.28*twist, -.28*bend+.96*twist))


def unit(v):
    return v/np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1.e-12)


def projection(frame, width, height, limit):
    axes = np.array(frame['axes'], 'f')[:, :3]
    eye, forward, right, up = axes
    if (axes.shape != (4, 3) or not np.isfinite(axes).all()
            or not np.isclose(np.linalg.norm(forward), 1.)):
        raise ValueError('invalid camera axes')
    x = (2.*np.arange(width, dtype='f')+1.)/width-1.
    y = 1.-(2.*np.arange(height, dtype='f')+1.)/height
    rays = forward+right*x[None, :, None]+up*y[:, None, None]
    # Keep every triangle whose AABB intersects the camera frustum. A box
    # intersecting several infinite planes can give a harmless false positive.
    planes = [forward, -forward]
    for v in (right, up):
        planes.extend([forward*np.linalg.norm(v)+unit(v), forward*np.linalg.norm(v)-unit(v)])
    normals = unit(np.stack(planes))
    levels = normals@eye-.001
    levels[1] -= limit
    return eye, unit(rays.reshape(-1, 3)), (normals, levels)


def inside(bounds, frustum):
    low, high = bounds
    normals, levels = frustum
    support = high@np.maximum(normals, 0.).T+low@np.minimum(normals, 0.).T
    return np.all(support >= levels, axis=-1)


def drape(template, pose, wind_xy):
    # src/site.rs applies slope in world axes, after rotation and scale.
    x, y, z, yaw, scale, dx, dy = pose
    a, b = scale*np.cos(yaw), scale*np.sin(yaw)
    u, v = scale*wind_xy
    transform = np.array([[a, -b, u], [b, a, v],
                          [a*dx+b*dy, -b*dx+a*dy, scale+u*dx+v*dy]], 'f')
    return template@transform.T+np.array([x, y, z], 'f')


def digest(path):
    with path.open('rb') as stream:
        return file_digest(stream, 'sha256').hexdigest()


class Scene:
    def __init__(self, path):
        self.path = Path(path)
        mesh = self.path.with_suffix('.bin')
        self.identity = (digest(self.path), digest(mesh))
        data = json.loads(self.path.read_bytes())
        n, m = data['vertices'], data['triangles']
        if n <= 0 or m <= 0 or mesh.stat().st_size != 64*n+12*m:
            raise ValueError('invalid native mesh size')
        self.v = np.memmap(mesh, '<f4', 'r', shape=(n, 16))
        faces = np.memmap(mesh, '<u4', 'r', offset=64*n, shape=(m, 3))
        self.groups = []
        self.moving = 0
        self.ground = None
        start = 0
        patches = data['site']['patches']
        for part in data['parts']:
            name, count = part['name'], part['triangles']
            f = faces[start:start+count]
            start += count
            if count <= 0 or len(f) != count or f.max() >= n:
                raise ValueError('invalid native part '+name)
            if name.startswith('Ground | '):
                if self.ground is not None:
                    raise ValueError('multiple ground groups')
                self.ground = f
                continue
            group = name.split(' | ', 1)[0]
            category = 2 if group in TURF and name in patches else int(group in TURF | OTHER)
            if name.startswith(("Wayside | Chalk ", "Eaves | Sill straw ", "Fields | Grain in stook ")):
                category = 0
            lo, hi = int(f.min()), int(f.max())+1
            if name in patches:
                placements = np.asarray(patches[name], 'f')
                if (placements.ndim != 2 or placements.shape[1] != 7
                        or not np.isfinite(placements).all() or (placements[:, 4] <= 0).any()):
                    raise ValueError('invalid patch '+name)
                if compliance(name):
                    self.moving += len(placements)
                # A 3D sphere expanded for the shear conservatively contains
                # the instanced AABB even when the ground is steep.
                radius = np.linalg.norm(self.v[lo:hi, :3], axis=1).max()
                slope = np.linalg.norm(placements[:, 5:], axis=1, keepdims=True)
                r = (1.+compliance(name))*radius*placements[:, 4:5]*(1.+slope)
                bounds = placements[:, :3]-r, placements[:, :3]+r
            else:
                placements = None
                p = self.v[lo:hi, :3]
                bounds = p.min(axis=0), p.max(axis=0)
            self.groups.append((lo, hi, f, category, placements, bounds, name))
        if start != m or self.ground is None:
            raise ValueError('expected complete scene with one paired ground')

    def foreground(self, frustum, wind):
        vertices, faces, lengths, tags, source_shift = [], [], [], [], []
        offset = 0
        for lo, hi, f, group, poses, bounds, name in self.groups:
            keep = inside(bounds, frustum)
            if not np.any(keep):
                continue
            p = self.v[lo:hi, :3]
            t = f-lo
            selected = None if poses is None else poses[keep]
            pairs = [(None, None)] if selected is None else zip(selected, breeze(selected, wind, compliance(name)))
            for x, shift in pairs:
                vertices.append(p if x is None else drape(p, x, shift))
                faces.append(t+offset)
                lengths.append(len(t))
                tags.append(group)
                source_shift.append(lo-offset)
                offset += len(p)
        if not vertices:
            return None
        return np.vstack(vertices), np.vstack(faces), np.cumsum(lengths), np.array(tags), np.array(source_shift)

    def ground_faces(self, frustum):
        parts = []
        for i in range(0, len(self.ground), 128000):
            f = self.ground[i:i+128000]
            p = self.v[f, :3]
            keep = inside((p.min(axis=1), p.max(axis=1)), frustum)
            if keep.any():
                parts.append(f[keep])
        if not parts:
            raise ValueError('no ground in the control volume')
        return np.concatenate(parts)

    def trace(self, cpu, frame, width, height, limit):
        eye, rays, frustum = projection(frame, width, height, limit)
        ground = self.ground_faces(frustum)
        ix, tri = np.unique(ground, return_inverse=True)
        with closing(Mesh(cpu, self.v[ix, :3], tri.reshape(-1, 3))) as model:
            hit, distance, bary = model.trace(eye, rays)
        ok = (hit >= 0) & (distance < limit)
        if not ok.any():
            raise ValueError('no ground in view')
        cover = np.zeros(len(hit), 'f')
        # Paired terrain blend is a point attribute, not density inferred
        # from the displayed green channel. Interpolate using hit barycentrics.
        blend = self.v[ground[hit[ok]], 15]
        if not np.all((blend >= -2.001) & (blend <= -.999)):
            raise ValueError('expected native soil / turf attribute')
        cover[ok] = np.clip(-1.-np.sum(bary[ok]*blend, axis=1), 0., 1.)
        plants = np.zeros(len(hit), 'u1')
        against = np.zeros(len(hit), bool)
        material = np.zeros(len(hit), '<u4')
        seen = self.foreground(frustum, frame['step']['time']['wind'])
        if seen is not None:
            p, indices, end, tags, source_shift = seen
            with closing(Mesh(cpu, p, indices)) as model:
                face, front, _ = model.trace(eye, rays)
            closer = ok & (face >= 0) & (front < distance)
            plants[closer] = tags[np.searchsorted(end, face[closer], side='right')]
            ok &= ~closer | (plants > 0)
            leaf = plants > 0
            rolled = np.searchsorted(end, face[leaf], side='right')
            src = indices[face[leaf], 0].astype('i8')+source_shift[rolled]
            material[leaf] = self.v[src, 14].astype('u4')
            pos = p[indices[face[leaf]]]
            normal = np.cross(pos[:, 1]-pos[:, 0], pos[:, 2]-pos[:, 0])
            normal[np.sum(normal*rays[leaf], axis=1) > 0.] *= -1.
            sun = np.array(frame['light'][0][:3], 'f')-eye
            against[leaf] = normal@sun < 0.
        fields = dict(visible=ok, grass=plants, cover=cover, distance=distance, against=against,
                      address=material)
        return {name: value.reshape(height, width) for name, value in fields.items()}

    def masks(self, cpu, frame, width, height, limit, cache=None):
        if cache is None:
            return self.trace(cpu, frame, width, height, limit)
        key = [VERSION, cpu.sha256, self.identity, frame['axes'], frame['light'],
               frame['step']['time']['wind'], width, height, limit]
        stamp = sha256(json.dumps(key, sort_keys=True).encode()).hexdigest()
        cache.mkdir(exist_ok=True, parents=True)
        path = cache/(stamp+'.npz')
        if path.is_file():
            with np.load(path, allow_pickle=False) as f:
                return dict(f)
        values = self.trace(cpu, frame, width, height, limit)
        np.savez_compressed(path, **values)
        return values
