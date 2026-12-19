"""Map frozen Blender loops onto the existing interleaved V01 vertex stream."""

import json

import bpy
import numpy as np

from grain_layout import SELECT, array, make_atlases, timber_sections

UV = "Fibre and section"
SHEETS = ("Walls", "Linen")


def image(atlas, plane, pack):
    label = ("Pigment", "Tangent", "Roughness")[plane]
    raw = atlas.data[plane]
    img = bpy.data.images.new(atlas.name+" | "+label, width=atlas.width, height=atlas.height,
                              alpha=True, float_buffer=False, is_data=plane != 0)
    img.alpha_mode = 'CHANNEL_PACKED'
    img.pixels.foreach_set((raw.astype(np.float32)/255.).ravel())
    img.update()
    if pack:
        img.pack()
        recovered = np.empty(raw.shape, np.float32)
        img.pixels.foreach_get(recovered.ravel())
        if not np.array_equal(np.rint(255*recovered).astype(np.uint8), raw):
            raise ValueError("Image channels changed during packing")
    return img


def shader(atlas, pack):
    """Same linear modulation, GGX weight, normal and scalar roughness as native."""
    mat = bpy.data.materials.new("Grain | "+atlas.name)
    if mat.node_tree is None:
        mat.use_nodes = True
    tree = mat.node_tree
    tree.nodes.clear()
    connect = tree.links.new

    def node(name, x, y):
        n = tree.nodes.new("ShaderNode"+name)
        n.location = (x, y)
        return n

    coord = node("UVMap", -1280, 100)
    coord.uv_map = UV
    textures = []
    for plane in range(3):
        n = node("TexImage", -1020, 550-plane*340)
        n.image = image(atlas, plane, pack)
        n.extension = 'REPEAT'
        n.interpolation = 'Linear'
        connect(coord.outputs["UV"], n.inputs["Vector"])
        textures.append(n.outputs["Color"])
    base = node("VertexColor", -610, 730)
    base.layer_name = "surface"
    multiply = node("VectorMath", -394, 505)
    multiply.operation = 'MULTIPLY'
    connect(base.outputs["Color"], multiply.inputs[0])
    connect(textures[0], multiply.inputs[1])
    clamp = node("VectorMath", -164, 509)
    clamp.operation = 'MINIMUM'
    clamp.inputs[1].default_value = (1, 1, 1)
    connect(multiply.outputs[0], clamp.inputs[0])
    normal = node("NormalMap", -431, 190)
    normal.space = 'TANGENT'
    normal.uv_map = UV
    connect(textures[1], normal.inputs["Color"])
    amount = node("Attribute", -559, -325)
    amount.attribute_name = "roughness"
    channels = node("SeparateColor", -562, -80)
    connect(textures[2], channels.inputs["Color"])
    rough = node("Math", -196, -124)
    rough.operation = 'MULTIPLY'
    connect(amount.outputs["Fac"], rough.inputs[0])
    connect(channels.outputs["Green"], rough.inputs[1])
    diffuse = node("BsdfDiffuse", 86, 422)
    diffuse.inputs["Roughness"].default_value = 0
    connect(clamp.outputs[0], diffuse.inputs['Color'])
    gloss = node("BsdfAnisotropic", 85, 74)
    gloss.distribution = 'GGX'
    gloss.inputs["Color"].default_value = (1, 1, 1, 1)
    connect(rough.outputs[0], gloss.inputs["Roughness"])
    for n in [diffuse, gloss]:
        connect(normal.outputs[0], n.inputs["Normal"])
    blend = node("MixShader", 382, 368)
    connect(base.outputs["Alpha"], blend.inputs[0])
    connect(diffuse.outputs[0], blend.inputs[1])
    connect(gloss.outputs[0], blend.inputs[2])
    connect(blend.outputs[0], node("OutputMaterial", 628, 369).inputs['Surface'])
    return mat


class Transfer:
    def __init__(self, scene, source, *, upright_chart=None):
        self.scene = scene
        self.header = json.loads(source.with_suffix('.json').read_text(encoding='utf8'))
        with source.with_suffix('.bin').open('rb') as stream:
            self.base = np.fromfile(stream, '<f4', self.header['vertices']*16).reshape(-1, 16)
            self.index = np.fromfile(stream, '<u4').reshape(-1, 3)
        if self.header['triangles'] != len(self.index) or self.header.get("maps", False):
            raise ValueError("Expected the original version 1 aperture")
        self.parts = {}
        self.pieces = {}
        start = 0
        for part in self.header['parts']:
            key = part['name'].split(" |")[0]
            end = start+part["triangles"]
            if key in SELECT or key in SHEETS:
                obj = scene.objects[part['name']]
                if key == "Linen":
                    # In this *copy* only, realize the folded two-sided cloth
                    # so each turn around the edge can carry its own UV slope.
                    deps = bpy.context.evaluated_depsgraph_get()
                    realized = bpy.data.meshes.new_from_object(obj.evaluated_get(deps),
                                                               preserve_all_data_layers=True,
                                                               depsgraph=deps)
                    obj.modifiers.clear()
                    obj.data = realized
                self.parts[key] = obj, slice(start, end)
                if key in SELECT:
                    for p in timber_sections(obj, key):
                        self.pieces[key, p.number] = p
            start = end
        if self.parts.keys() != SELECT.keys() | set(SHEETS):
            raise ValueError("A named timber group is missing")
        # The near post supplies one shared cut. A finer corner needs its
        # own unwrap, while the atlas is still sampled on the original cut.
        chart_pieces = self.pieces.copy()
        self.tint_medians = {}
        if upright_chart is not None:
            from grain_post import pin_chart
            key = ("Upright", 0)
            chart_pieces[key], self.tint_medians[key] = upright_chart
            self.pieces[key] = pin_chart(chart_pieces[key], self.pieces[key])
        self.atlases, self.layout = make_atlases(chart_pieces)
        self.slot = {a.name: i+1 for i, a in enumerate(self.atlases)}
        self.v = self.base.copy()
        self.t = self.index.copy()
        self.new = []
        self.next = len(self.v)

    def duplicate(self, indices, patch, uv):
        """Only rim vertices and the duplicated meridian need separate UVs."""
        copy = self.v[indices].copy()
        copy[:, 12:14] = uv
        copy[:, 14] = patch.atlas.offset
        self.new.append(copy)
        self.next += len(indices)
        return np.arange(self.next-len(indices), self.next)

    def finish(self, key, vertices, triangles, faces):
        patch = self.layout[key]
        vertices[:, 8:11] /= .61
        vertices[:, 3] = np.minimum(1., vertices[:, 3]/.815)
        vertices[:, 14] = patch.atlas.offset
        faces[:] = self.slot[patch.atlas.name]
        if key == "Linen":
            # Preserve the warp of the pre-fold pattern on both outer faces.
            # Turn the back margin inward by the 1.65 mm physical thickness.
            width, length = np.meshgrid(np.linspace(0, 1, 44), np.linspace(0, 1, 94))
            u, v = width.ravel(), length.ravel()
            n = len(u)
            vertices[:n, 12:14] = patch.uv(u, v)
            u2 = u-(2*u-1)**61*(.00165/.316)
            v2 = v-(2*v-1)**121*(.00165/.709)
            vertices[n:, 12:14] = patch.uv(u2, v2)
            return
        change = np.zeros(len(vertices), dtype=np.int32)
        np.add.at(change, triangles.min(1), 1)
        np.add.at(change, triangles.max(1), -1)
        bounds = np.r_[0, np.flatnonzero(change.cumsum() == 0)+1]
        if len(bounds) != 8:
            raise ValueError("Expected four aperture panels, two sides and a return")
        for j, (a, b) in enumerate(zip(bounds, bounds[1:])):
            x, y, z = vertices[a:b, :3].T
            if j < 4:
                u, v = (x+2.2)/4.4, (z+.08)/2.4
            elif j < 6:
                u, v = (y+4.45)/4.6, (z+.11)/4.42
                u = 1-u if j == 4 else u
            else:
                u, v = (2.2-x)/4.4, (z+.12)/4.45
            vertices[a:b, 12:14] = patch.uv(u, v)

    def attach(self, p, offset, faces, starts, destination):
        chart, caps, margin, reverse = self.layout[p.kind, p.number]
        n = len(p.around)-1
        m = len(p.along)
        first = p.first+offset
        main = self.v[first:first+m*n]
        all_wood = self.v[first:first+m*n+2]
        # Retain low-frequency colour and all specular mixture weights. Reserve
        # headroom for lighter bands and local polishing in the map.
        tint = all_wood[:, 8:11]
        retention = .58 if p.kind == 'Shutter' else .70
        median = self.tint_medians.get((p.kind, p.number))
        if median is None:
            median = np.median(tint, 0)
        tint[:] = np.minimum(2., (retention*tint+(1-retention)*median)/.61)
        all_wood[:, 3] = np.minimum(.997, all_wood[:, 3]/.763)
        distance = (p.length-p.along if reverse else p.along)+margin
        s = distance/chart.length
        wrapping = chart.uv(p.around[None, :]/p.around[-1], s[:, None])
        main[:, 12:14] = wrapping[:, :-1].reshape(-1, 2)
        main[:, 14] = chart.atlas.offset
        # Last face per row crosses from the final section vertex to zero.
        stops = p.face+(m-1)*n
        faces[p.face:stops] = self.slot[chart.atlas.name]
        seam = self.duplicate(first+np.arange(m)*n, chart, wrapping[:, -1])
        loops = starts[p.face+n-1:stops:n]
        if not np.array_equal(destination[loops+1], first+np.arange(m-1)*n):
            raise ValueError("Unexpected wrap edge or face order")
        destination[loops+1] = seam[:-1]
        destination[loops+2] = seam[1:]
        outline = p.section[1][:-1]
        low, size = outline.min(0), np.ptp(outline, axis=0)
        for end in (0, 1):
            patch = caps[end]
            centre = first+m*n+end
            self.v[centre, 12:14] = patch.uv(.5, .5)
            self.v[centre, 14] = patch.atlas.offset
            rim = first+end*(m-1)*n
            uv = patch.uv(*((outline-low)/size).T)
            copies = self.duplicate(rim+np.arange(n), patch, uv)
            a = stops+n*end
            faces[a:a+n] = self.slot[patch.atlas.name]
            for j in (0, 1):
                corner = starts[a:a+n]+j
                destination[corner] = copies[destination[corner]-rim]

    def apply(self, pack):
        materials = [shader(atlas, pack) for atlas in self.atlases]
        remaps = []
        for key, (obj, tri) in self.parts.items():
            me = obj.data
            me.calc_loop_triangles()
            original = self.index[tri]
            offset = int(original.min())
            points = array(me.loops, 'vertex_index')+offset
            loops = array(me.loop_triangles, 'loops', 3)
            if not np.array_equal(points[loops], original):
                raise ValueError(f"Triangulation differs from control in {key}")
            positions = array(me.vertices, 'co', 3, np.float32)
            matrix = np.array(obj.matrix_world, dtype=np.float32)
            vertices = self.v[offset:offset+len(positions)]
            world = positions@matrix[:3, :3].T+matrix[:3, 3]
            if not np.allclose(vertices[:, :3], world, atol=2.e-7, rtol=0.):
                raise ValueError(f"Positions differ from control in {key}")
            if len(me.materials) != 1 or me.uv_layers:
                raise ValueError("Expected an original vertex-colour mesh")
            starts = array(me.polygons, 'loop_start')
            faces = np.zeros(len(starts), np.int32)
            if key in SHEETS:
                self.finish(key, vertices, original-offset, faces)
            else:
                for j in SELECT[key]:
                    self.attach(self.pieces[key, j], offset, faces, starts, points)
            self.t[tri] = points[loops]
            for mat in materials:
                me.materials.append(mat)
            me.polygons.foreach_set('material_index', faces)
            colour = vertices[:, 8:12].copy()
            # The binary's tint.w tags emission. Restore the separate gloss
            # mixture weight in the Blender colour attribute.
            colour[:, 3] = vertices[:, 7]
            me.color_attributes['surface'].data.foreach_set("color", colour.ravel())
            me.attributes['roughness'].data.foreach_set("value", vertices[:, 3].copy())
            remaps.append((me, points))
        self.v = np.concatenate([self.v, *self.new])
        self.new.clear()
        for me, points in remaps:
            layer = me.uv_layers.new(name=UV, do_init=False)
            layer.uv.foreach_set('vector', self.v[points, 12:14].ravel())
            me.update()
        self.header.update(vertices=len(self.v), maps=True)
        self.verify()
        bpy.context.view_layer.update()

    def verify(self):
        # Verify corner records in batches to keep peak RAM below a full
        # expanded mesh comparison. The first N positions retain their order.
        compare = [0, 1, 2, 4, 5, 6, 7, 11]
        if not np.array_equal(self.base[:, compare], self.v[:len(self.base), compare]):
            raise ValueError("An original point or normal changed")
        if not np.isfinite(self.v).all() or len(self.v) != self.next:
            raise ValueError("Invalid mapped vertex stream")
        ids = {a.offset for a in self.atlases}
        if set(np.unique(self.v[:, 14])) != ids | {-1} or self.v[:, 15].any():
            raise ValueError("Missing map or invalid coverage channel")
        if np.any(self.v[self.v[:, 14] >= 0, 8:11] > 2) or np.any(self.v[:, 3] > 1):
            raise ValueError("Invalid material factors")
        mapped = 0
        for first in range(0, len(self.t), 8192):
            i = self.index[first:first+8192]
            j = self.t[first:first+8192]
            a, b = self.base[i], self.v[j]
            if not np.array_equal(a[..., compare], b[..., compare]):
                raise ValueError("World-space triangle, normal, emitter or specular data changed")
            if np.any(b[:, 1:, 14] != b[:, :1, 14]):
                raise ValueError("Mixed map IDs on one triangle")
            textured = b[:, 0, 14] >= 0
            if not np.array_equal(a[~textured], b[~textured]):
                raise ValueError("Unmapped surface changed")
            uv = b[textured, :, 12:14].astype(float)
            du, dv = (uv[:, 1]-uv[:, 0]).T
            eu, ev = (uv[:, 2]-uv[:, 0]).T
            if np.any(np.abs(du*ev-dv*eu) <= 1.e-12):
                raise ValueError("Singular tangent in mapped triangles")
            mapped += int(textured.sum())
        print("VERIFIED", len(self.t), "triangles", mapped, "mapped", len(self.v)-len(self.base),
              "rim and seam copies")

    def save(self, path):
        with path.with_suffix(".bin").open('wb') as f:
            f.write(self.v.tobytes())
            f.write(self.t.tobytes())
        with path.with_suffix(".maps").open('wb') as f:
            for atlas in self.atlases:
                atlas.write(f)
        path.with_suffix(".json").write_text(json.dumps(self.header, indent=2)+'\n', encoding="utf8")
        bpy.context.preferences.filepaths.save_version = 0
        bpy.context.preferences.filepaths.file_preview_type = 'NONE'
        bpy.ops.wm.save_as_mainfile(filepath=str(path.with_suffix(".blend")), compress=True)
