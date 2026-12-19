"""Optional Windows CPU intersection backend for check_occlusion.

This narrow ctypes binding targets BlenderCLR's Embree 4.4.1 RTCRayHit8 ABI.
Importing it does not load a DLL. CPU() needs an explicit trusted directory.
"""

import ctypes as ct
from hashlib import file_digest
import os
from pathlib import Path

import numpy as np


def aligned_words(n):
    a = np.zeros(n + 8, dtype="f4")
    start = (-a.ctypes.data % 32) // 4
    return a[start:start+n]


class CPU:
    def __init__(self, directory):
        folder = Path(directory)
        if not folder.is_absolute():
            raise ValueError("--embree requires an absolute directory")
        folder = folder.resolve(strict=True)
        dll = (folder / "embree4.dll").resolve(strict=True)
        if not folder.is_dir() or not dll.is_file() or dll.parent != folder:
            raise ValueError("expected embree4.dll inside the supplied directory")
        if os.name != "nt" or ct.sizeof(ct.c_void_p) != 8:
            raise RuntimeError("the Embree binding requires 64-bit Windows")
        # Match the installed rtcore_config.h. Version alone cannot establish
        # RTC_MAX_INSTANCE_LEVEL_COUNT and RTC_GEOMETRY_INSTANCE_ARRAY.
        with dll.open("rb") as f:
            self.sha256 = file_digest(f, "sha256").hexdigest()
        if self.sha256 != "d0b84e426f897876711b0a8df0096f766ad9ab2bde31f6f93b3c4059a6d4ad4b":
            raise ValueError("unverified RTCRayHit8 layout, expected BlenderCLR's Embree 4.4.1")
        # Restrict dependencies to the supplied DLL directory and System32.
        self.lib = ct.CDLL(str(dll), winmode=0x100 | 0x800)
        ptr, u, size = ct.c_void_p, ct.c_uint32, ct.c_size_t

        def bind(name, result, *args):
            f = getattr(self.lib, "rtc"+name)
            f.argtypes, f.restype = list(args), result
            setattr(self, name, f)

        bind("NewDevice", ptr, ct.c_char_p)
        bind("ReleaseDevice", None, ptr)
        bind("GetDeviceError", ct.c_int, ptr)
        bind("GetDeviceProperty", ct.c_ssize_t, ptr, ct.c_int)
        bind("NewScene", ptr, ptr)
        bind("SetSceneFlags", None, ptr, u)
        bind("CommitScene", None, ptr)
        bind("ReleaseScene", None, ptr)
        bind("NewGeometry", ptr, ptr, u)
        bind("SetSharedGeometryBuffer", None, ptr, u, u, u, ptr, size, size, size)
        bind("CommitGeometry", None, ptr)
        bind("AttachGeometry", u, ptr, ptr)
        bind("ReleaseGeometry", None, ptr)
        bind("Intersect8", None, ptr, ptr, ptr, ptr)
        self.dev = self.NewDevice(b"threads=4")
        if not self.dev:
            raise RuntimeError("cannot create Embree CPU device")
        try:
            self.version = self.GetDeviceProperty(self.dev, 0)
            if self.version != 40401 or self.GetDeviceProperty(self.dev, 65):
                raise RuntimeError("requires double-sided Embree 4.4.1")
            self.valid = aligned_words(8).view("i4")
            self.valid.fill(-1)
            self.calls = 0
            self.check()
            self.calibrate()
            self.calls = 0
        except BaseException:
            self.close()
            raise

    def calibrate(self):
        """Known hit, miss, backface and partial packet against a single triangle."""
        mesh = Mesh(self, [[0, 0, 2], [1, 0, 2], [0, 1, 2]], [[0, 1, 2]])
        try:
            rays = np.array([[.1, .1, 1.], [.5, .5, 1.], [.2, .1, 1.]] * 9)
            face, distance, bary = mesh.trace([0, 0, 0], rays)
            if not ((face == np.tile([0, -1, 0], 9)).all()
                    and np.allclose(distance[face == 0], 2.)
                    and np.allclose(bary[0], [.6, .2, .2])
                    and np.allclose(bary[-1], [.4, .4, .2])):
                raise RuntimeError("Embree ray packet self-test failed")
        finally:
            mesh.close()

    def check(self):
        error = self.GetDeviceError(self.dev)
        if error:
            raise RuntimeError(f"Embree error {error}")

    def close(self):
        if self.dev:
            self.ReleaseDevice(self.dev)
            self.dev = None


class Mesh:
    """One opaque triangle mesh. Call close before releasing the CPU."""

    def __init__(self, cpu, xyz, triangles):
        xyz, triangles = np.asarray(xyz, dtype="f4"), np.asarray(triangles)
        if (not cpu.dev or xyz.ndim != 2 or xyz.shape[1] != 3 or not len(xyz)
                or not np.isfinite(xyz).all() or triangles.ndim != 2
                or triangles.shape[1] != 3 or not 0 < len(triangles) < 2**31
                or triangles.dtype.kind not in "iu" or triangles.min() < 0
                or triangles.max() >= min(len(xyz), 2**32)):
            raise ValueError("invalid CPU mesh or device")
        self.cpu = cpu
        # Keep owned buffers alive through the last query. Pad float3 to 16 bytes.
        self.xyz = np.zeros((len(xyz), 4), dtype="f4")
        self.xyz[:, :3] = xyz
        self.tri = np.array(triangles, dtype="u4", order="C", copy=True)
        self.xyz.flags.writeable = self.tri.flags.writeable = False
        self.scene = cpu.NewScene(cpu.dev)
        if not self.scene:
            raise RuntimeError("cannot create Embree scene")
        try:
            cpu.SetSceneFlags(self.scene, 4)  # RTC_SCENE_FLAG_ROBUST
            g = cpu.NewGeometry(cpu.dev, 0)   # RTC_GEOMETRY_TYPE_TRIANGLE
            if not g:
                raise RuntimeError("cannot create Embree mesh")
            try:
                cpu.SetSharedGeometryBuffer(g, 1, 0, 0x9003, self.xyz.ctypes.data, 0, 16, len(xyz))
                cpu.SetSharedGeometryBuffer(g, 0, 0, 0x5003, self.tri.ctypes.data, 0, 12, len(self.tri))
                cpu.CommitGeometry(g)
                self.gid = cpu.AttachGeometry(self.scene, g)
                cpu.check()
            finally:
                cpu.ReleaseGeometry(g)
            cpu.CommitScene(self.scene)
            cpu.check()
        except BaseException:
            self.close()
            raise

    def close(self):
        if self.scene:
            self.cpu.ReleaseScene(self.scene)
            self.scene = None

    def trace(self, eye, direction, near=.000025):
        """Return first intersections, including all alpha texels, or face -1."""
        eye, direction, near = [np.asarray(x, dtype="f4") for x in (eye, direction, near)]
        if (not self.scene or not self.cpu.dev or eye.shape != (3,) or direction.ndim != 2
                or direction.shape[1] != 3 or not len(direction)
                or near.shape not in ((), (len(direction),))
                or not all(np.isfinite(x).all() for x in (eye, direction, near))
                or (direction == 0.).all(axis=1).any() or near.min() < 0. or near.max() >= 10000.):
            raise ValueError("invalid CPU ray batch or closed mesh")
        n = len(direction)
        count = (n + 7) // 8
        # RTCRay8 has 12 arrays. RTCHit8 has nine, including the instance ID
        # and instance primitive ID. Every packet must start on a 32-byte boundary.
        r = aligned_words(count*21*8).reshape(count, 21, 8)
        r[:, :3, :] = eye[None, :, None]
        tail = 8*count-n
        r[:, 3, :] = near if near.ndim == 0 else np.pad(near, (0, tail), mode="edge").reshape(count, 8)
        d = np.pad(direction, ((0, tail), (0, 0)), mode="edge")
        r[:, 4:7, :] = d.reshape(count, 8, 3).transpose(0, 2, 1)
        r[:, 8] = 10000.
        words = r.view("i4")
        words[:, 9] = -1
        words[:, 17:21] = -1
        valid = self.cpu.valid.ctypes.data
        base, step = r.ctypes.data, r.strides[0]
        trace = self.cpu.Intersect8
        for addr in range(base, base+count*step, step):
            trace(valid, self.scene, addr, None)
        self.cpu.check()
        self.cpu.calls += n
        hit = words[:, 18].ravel()[:n] == self.gid
        index = np.where(hit, words[:, 17].ravel()[:n], -1)
        u, v = r[:, 15].ravel()[:n], r[:, 16].ravel()[:n]
        distance = r[:, 8].ravel()[:n]
        bary = np.stack([1.-u-v, u, v], axis=1)
        if ((index[hit] < 0).any() or (index[hit] >= len(self.tri)).any()
                or not np.isfinite(distance).all() or not np.isfinite(bary).all()):
            raise RuntimeError("bad intersection record")
        return index, distance, bary
