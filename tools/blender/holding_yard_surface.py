"""Face-constant surface families and metre coordinates for native packing.

No Blender UV layer is installed. Native bench.export therefore emits each
mesh vertex once, in point order. The parent packer reads holding_surface.
"""
import numpy as np

from aperture_craft import Group, basis
from holding_wood import CARVED

TIMBER, BARK, END, WICKER, METAL, CORD, STRAW, EARTH, LEAF, STONE = range(1, 11)
BLADE, PEA, STUBBLE = 18, 20, 22


def chart(xyz, around, *, timber=False):
    """Linear distances along a section and along its fibre, measured in metres.

    Fold the perimeter at the far side on a closed section. This gives an
    unbroken chart at the closing face, retaining shared smooth normals there.
    """
    m, n = xyz.shape[:2]
    edge = np.linalg.norm(np.diff(xyz, axis=1), axis=2).mean(axis=0)
    u = np.r_[0., np.cumsum(edge)]
    if around:
        perimeter = u[-1]+np.linalg.norm(xyz[:, -1]-xyz[:, 0], axis=1).mean()
        back = n//2
        u[back+1:] = (perimeter-u[back+1:])*u[back]/(perimeter-u[back])
    dv = np.linalg.norm(np.diff(xyz, axis=0), axis=2).mean(axis=1)
    v = np.r_[0., np.cumsum(dv)]
    # Independent stock pieces expose different portions of a tiling map.
    phase = np.remainder(xyz[0].mean(0) @ np.array([[.21, .32], [.93, .18], [.04, .77]]), 2.)
    uv = np.empty((m, n, 2))
    uv[:, :, 0] = u+phase[0]
    uv[:, :, 1] = v[:, None]+phase[1]
    if timber and v[-1] > 1.54:
        # A hewn cut seldom runs exactly parallel to the bole. Allow a
        # slight runout on long lengths so consecutive knot eyes no longer
        # land in the same line. This shear preserves chart area and V.
        seed = np.sin(61.13*phase[0]+37.7*phase[1]+9.12*v[-1])
        slope = np.copysign(.011+.011*abs(seed), seed)
        uv[:, :, 0] += slope*(v[:, None]-.5*v[-1])
    return uv.reshape(-1, 2)


class YardGroup(Group):
    """Section builder with optional material overrides and separate cut faces."""

    def __init__(self, name, material=TIMBER):
        super().__init__(name)
        self.material = material
        self.charts = []
        self.cuts = []
        self.blanks = []

    def grid(self, xyz, rgb, gloss=0., rough=.69, *, around=False, caps=False,
             material=None, end_rows=(0, 0), uv=None, cap_material=None, blank=None):
        start, face = self.first, len(self.faces)
        xyz = np.asarray(xyz)
        m, n = xyz.shape[:2]
        family = self.material if material is None else material
        super().grid(xyz, rgb, gloss, rough, around=around, caps=caps)
        chart_data = np.full((self.first-start, 3), family, dtype=np.float32)
        chart_data[:m*n, :2] = (chart(xyz, around, timber=family == TIMBER)
                                 if uv is None else np.reshape(uv, (-1, 2)))
        if blank is not None:
            # A turned or hollowed article was cut from a single piece.
            # Carry that stock frame across the final pose and all caps.
            stock = np.asarray(blank, dtype=np.float32)
            if family != CARVED or stock.shape != xyz.shape:
                raise ValueError("Invalid orientation for turned stock "+self.name)
            points = stock.reshape(-1, 3)
            if caps:
                points = np.vstack((points, stock[[0, -1]].mean(axis=1)))
            self.blanks.append((np.arange(start, self.first), points))
        if caps:
            # End grain is perpendicular to the shaft and may have its own
            # annular support rows. Never interpolate material IDs across it.
            for end, count in enumerate(end_rows):
                boundary = m-1-count if end else count
                outline = xyz[boundary]
                centre = outline.mean(axis=0)
                rel = outline-centre
                normal = np.cross(rel, np.roll(rel, -1, axis=0)).sum(axis=0)
                if np.linalg.norm(normal) < 1.e-7:
                    normal = xyz[-1].mean(0)-xyz[0].mean(0)
                _, _, tangent, bitangent = basis(normal)
                matrix = np.stack([tangent, bitangent], axis=1)
                # Paired overrides distinguish cut stalks from the ear end.
                code = cap_material[end] if isinstance(cap_material, tuple) else cap_material
                if code == CARVED and family == CARVED and uv is not None:
                    # A turned bowl crosses the original stock. The planar
                    # fan at its foot carries the same grain as its wall.
                    indices = np.arange(n)+boundary*n
                    chart_data[m*n+end, :2] = chart_data[indices, :2].mean(0)
                    continue
                if code is not None or family in (TIMBER, BARK, WICKER, CARVED) or count:
                    end_code = END if code is None else code
                    indices = np.arange(n)+boundary*n
                    rows = slice((boundary+1)*n, m*n) if end else slice(0, boundary*n)
                    chart_data[rows, :2] = (xyz.reshape(-1, 3)[rows]-centre) @ matrix
                    chart_data[rows, 2] = end_code
                    chart_data[m*n+end] = (0., 0., end_code)
                    cap = np.column_stack((rel @ matrix, np.full(n, end_code)))
                    self.cuts.append((indices+start, cap, face, end, count, self.first))
                else:
                    # A compact cap remains in the same material. Continue
                    # past its end station for the central fan vertex.
                    row = 0 if not end else m-1
                    chart_data[m*n+end, :2] = chart_data[row*n:(row+1)*n, :2].mean(0)
                    chart_data[m*n+end, 1] += (-1, 1)[end]*np.linalg.norm(rel, axis=1).mean()
        self.charts.append(chart_data)
        return self

    def object(self):
        # Duplicate only a shared transition ring. Keep all vertices of
        # each individual component contiguous for the support audit.
        if self.cuts:
            xyz, col = np.concatenate(self.points), np.concatenate(self.colours)
            insert, vertices, channels = [], [], []
            first = self.first
            for src, cap, face, end, count, after in self.cuts:
                n = len(src)
                faces = self.faces[face]
                if count:
                    near = faces[-count*n:] if end else faces[:count*n]
                else:
                    near = self.faces[face+1+end]
                replace = (near >= src[0]) & (near <= src[-1])
                near[replace] += first-src[0]
                vertices.append(xyz[src])
                channels.append(col[src])
                self.charts.append(cap)
                insert.extend([after-1]*n)
                first += n
            order = np.argsort(np.r_[np.arange(self.first), insert], kind='stable')
            inverse = np.empty(first, dtype=np.int32)
            inverse[order] = np.arange(first)
            self.points = [np.concatenate([xyz, *vertices])[order]]
            self.colours = [np.concatenate([col, *channels])[order]]
            self.faces = [inverse[f] for f in self.faces]
            self.first = first
            self.charts = [np.concatenate(self.charts)[order]]
        info = np.concatenate(self.charts, dtype=np.float32)
        if not np.isfinite(info).all() or len(info) != self.first:
            raise ValueError("Bad yard surface data "+self.name)
        obj = super().object()
        if self.blanks:
            blank = np.zeros((len(info), 3), dtype=np.float32)
            for ids, stock in self.blanks:
                blank[inverse[ids] if self.cuts else ids] = stock
            attr = obj.data.attributes.new("holding_blank", "FLOAT_VECTOR", "POINT")
            attr.data.foreach_set('vector', blank.ravel())
        data = obj.data.attributes.new("holding_surface", "FLOAT_VECTOR", "POINT")
        data.data.foreach_set('vector', info.ravel())
        return obj
