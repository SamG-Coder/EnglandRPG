"""A level two-hand lift, withdrawal, turn and walk through the H01 gate."""
import numpy as np

from holding_baking import STATION, STANDOFF, HEIGHT, LIFT, CARRY_OFFSET
from holding_yard_check import check


def keyframes():
    """Foot position XY, facing yaw in radians, reach and base above ground."""
    x, y = STATION
    w, h = CARRY_OFFSET, HEIGHT+LIFT
    west = np.pi
    south = west*1.5
    return np.array([
        [x-STANDOFF, y, 0., STANDOFF, HEIGHT],
        [x-STANDOFF, y, 0., STANDOFF, h],
        [x-STANDOFF, y, 0., w, h],
        [-5.973, y, 0., w, h],
        [-5.973, y, west, w, h],
        [-7.35, y, west, w, h],
        [-7.35, y, south, w, h],
        [-7.35, 9.7, south, w, h],
        [-7.35, 9.7, 2.*np.pi, w, h],
        [1.35, 9.7, 2.*np.pi, w, h]])


def poses(ground):
    keys = keyframes()
    parts = []
    for p, q in zip(keys, keys[1:]):
        travel = np.linalg.norm(q[:2]-p[:2])+np.sum(abs(q[2:]-p[2:]))
        count = int(np.ceil(travel/.012))
        parts.append(np.linspace(p, q, count, endpoint=False))
    x, y, yaw, depth, lift = np.vstack(parts+[keys[-1]]).T
    body = np.stack((x, y), axis=1)
    fwd = np.stack((np.cos(yaw), np.sin(yaw)), axis=1)
    pivot = np.column_stack((body+depth[:, None]*fwd, ground.height(x, y)+lift))
    step = np.linalg.norm(np.diff(pivot, axis=0), axis=1)+.5*abs(np.diff(yaw))
    check(step.max() < .024, "Under-sampled sweep")
    return body, fwd, pivot
