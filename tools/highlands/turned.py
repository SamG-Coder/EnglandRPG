"""The colour of dead bracken. The dead form of the plant has one of its own,
bright as straw in the sun, and that is right for no month: in September bracken
is red-brown and in January nearly the colour of the earth."""
import json

import numpy as np

# what the leaves give back on the average, before the engine makes them brighter
SHADES = {'bracken-dry': (.072, .043, .020), 'bracken-dead': (.054, .037, .024)}


def corners(b):
    """The tints of the corners of the leaves, to be changed in place, and what
    the map has where each of them lies."""
    end = 8+int.from_bytes(b[4:8], 'little')
    head = json.loads(b[8:end])
    at, paint = end, None
    for m in head['materials']:
        for k, t in enumerate(m['maps']):
            n = t['width']*t['height']
            if m['name'] == 'leaf' and k == 0:
                paint = np.frombuffer(b, 'u1', 4*n, at).reshape(t['height'], t['width'], 4)[..., :3]/255.
            at += 4*n
    for part in head['levels'][0]['parts']:
        n = part['n']
        if part['name'] == 'leaf':
            uv = np.frombuffer(b, '<f4', 2*n, at+36*n).reshape(-1, 2) % 1.
            i, j = (np.minimum((uv[:, k]*paint.shape[1-k]).astype(int), paint.shape[1-k]-1) for k in (0, 1))
            return np.frombuffer(b, '<f4', 3*n, at+24*n).reshape(-1, 3), ((paint[j, i]+.055)/1.055)**2.4
        at += 48*n+4*part['i']
    raise ValueError('a plant without leaves')


def shaded(name, old, new):
    """Copy a plant and give its leaves the shade above. What is light and what is
    dark on it stays so."""
    b = bytearray(old.read_bytes())
    tint, paint = corners(b)
    tint *= (np.array(SHADES[name])/(tint*paint).mean(0)).astype('f4')
    new.write_bytes(b)


__all__ = ['SHADES', 'corners', 'shaded']
