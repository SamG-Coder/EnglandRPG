"""Bracken after the first cold nights. The plant that the way north has is brown
on its map only, and each of its corners has the green of summer besides, which
makes olive of it."""
import json

import numpy as np

import strone

# what the leaves of it give back, in September and in January
RUST = np.array([.118, .066, .027]) if not strone.WINTER else np.array([.092, .056, .031])
# how much the engine brightens leaves of so little green
LIGHT = 1.6


def rusty(old, new):
    """Copy a plant and give its leaves the colour above, light and dark as before."""
    b = bytearray(old.read_bytes())
    end = 8+int.from_bytes(b[4:8], 'little')
    head = json.loads(b[8:end])
    at, paint = end, np.ones(3)
    for m in head['materials']:
        for k, t in enumerate(m['maps']):
            n = t['width']*t['height']
            if m['name'] == 'leaf' and k == 0:
                rgba = np.frombuffer(b, 'u1', 4*n, at).reshape(-1, 4)/255.
                paint = np.average(((rgba[:, :3]+.055)/1.055)**2.4, axis=0, weights=rgba[:, 3]+1e-3)
            at += 4*n
    for part in head['levels'][0]['parts']:
        n = part['n']
        if part['name'] == 'leaf':
            tint = np.frombuffer(b, '<f4', 3*n, at+24*n).reshape(-1, 3)
            light = tint@np.array([.3, .6, .1], 'f4')
            light = np.clip(light/light.mean(), .45, 1.7)
            tint[:] = light[:, None]*(RUST/(paint*LIGHT))
        at += 48*n+4*part['i']
    new.write_bytes(b)


__all__ = ['rusty']
