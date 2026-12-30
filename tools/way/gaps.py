"""Dead hedges in the gaps beside the road.

Thickets, hedges and steep banks keep him near the road, but here and there grass goes on
between two bushes where he cannot. Cut thorns closed such gaps. This looks along the
border of all that he can reach, as tools/edges.py does in the finished scene."""
import numpy as np

import bounds
import edges
import fence
import way

LEAST = 1.8                      # metres of open border that are worth a hedge
SHORE = 16.                      # metres from the middle of the river, where the water is reason enough
RIM = 5.                         # so near the end of the room; what stops him farther in is a bank or a stem
ENDS = 15., way.LENGTH-22.       # before and after these he is in the next place


class Built(bounds.Built):
    """The road before it is written."""

    def __init__(self, city, lower, pitch, z, boxes, wet, plants):
        self.lower, self.pitch, self.z, self.city = np.asarray(lower, float), pitch, np.asarray(z, float), city
        self.eye = np.array(way.ROAD.at(62.)[0], float)
        self.boxes, self.wet = [np.asarray(boxes, float)], [np.asarray(wet, float).reshape(-1, 4)]
        self.plants, self.scenes = plants, []

    def seen(self):
        out, high = bounds.Built.seen(self)
        bushes, _ = edges.Place.seen(self)
        return out | bushes, high


def close(city, *built):
    """Set a dead hedge into every gap. Gives back how many pieces there are."""
    place = Built(city, *built)
    on, bare, _ = edges.stretches(place, LEAST)
    count = 0
    for at, d, long in bounds.pieces(place, bare, on, 1.92):
        inside, kind, _, s = city.room.at(*at[:, None])
        if abs(city.land.river.near(*at[:, None])[0][0]) < SHORE or inside[0] > RIM or not ENDS[0] < s[0] < ENDS[1]:
            continue
        fall = city.land.slope(*at[:, None], .8)
        along = float(np.clip(fall[0][0]*d[0]+fall[1][0]*d[1], -.8, .8))
        name = f'Dead hedge {count % 4+1}'
        city.prototype(name, lambda: fence.dead_hedge(city.own(name))).append(
            [*at, float(city.land.height(*at[:, None])[0]), float(np.arctan2(d[1], d[0])), long/1.92, along*d[0], along*d[1]])
        count += 1
    print('pieces of dead hedge in gaps', count)
    return count
