"""What use has done to a thing: holes, patches, rust and nicks. They are laid over its
picture in the game, the more of them the more it is worn. Each is drawn twice, once
where it covers the picture and lets one see the skin, and once as it looks."""
import numpy as np

from goods import cloth
from signs import circle


def ragged(r, seed, tall=1.):
    rng = np.random.default_rng(seed)
    return [(r*(1+.22*rng.normal())*np.cos(k), r*tall*(1+.22*rng.normal())*np.sin(k)) for k in np.linspace(0, 2*np.pi, 12)[:-1]]


def hole(seed, tall):
    def go(d):
        q = [(x, y+.5) for x, y in ragged(.26, seed, tall)]
        d.hollow(q)
        d.line(*q, q[0], wide=1.15, press=(1., 1.))
        rng = np.random.default_rng(seed+9)
        for x, y in q[::2]:                             # threads that hang into it
            a = np.array([x, y-.5])
            d.line((x, y), tuple(a*(.45+.2*rng.random())+(.03*rng.normal(), .5-.04)), wide=.7)
            d.line((x, y), tuple(a*1.35+(0, .5)), wide=.6, dark=.8)
    return go


def patch(colour, turn):
    def go(d):
        c, s = np.cos(np.radians(turn)), np.sin(np.radians(turn))
        f = lambda x, y: (x*c-y*s, .5+x*s+y*c)
        q = [f(-.30, -.27), f(.29, -.30), f(.31, .28), f(-.28, .30)]
        cloth(d, colour, q, False)
        d.corners(*q, q[0], wide=.9)
        for a, b in zip(q, q[1:]+q[:1]):
            a, b = np.array(a), np.array(b)
            n = np.array([-(b-a)[1], (b-a)[0]])*.16
            for t in np.linspace(.12, .88, 5):
                m = a+(b-a)*t
                d.line(tuple(m-n), tuple(m+n), wide=.8)
    return go


def rust(seed):
    def go(d):
        rng = np.random.default_rng(seed)
        for _ in range(7):
            x, y, r = .17*rng.normal(), .5+.17*rng.normal(), .04+.08*rng.random()
            d.tint('umber', circle(x, y, r, n=9), 1.7)
            d.tint('pink', circle(x, y, r*.8, n=9), .9)
            if rng.random() < .4:
                d.dot(x, y, .8 if not d.fine else 1.3, dark=.5)
    return go


def nick(m):
    """A piece out of the edge of a blade that runs from below on the left to the right."""
    def go(d):
        n = np.array([-.678, .735])*m
        w = np.array([.735, .678])
        at = lambda u, v: tuple(np.array([0, .5])+w*u+n*v)
        cut = [at(-.13, .03), at(-.04, -.13), at(.04, -.11), at(.12, .03)]
        d.hollow_only([*cut, at(.12, .16), at(-.13, .16)])
        d.corners(*cut, wide=1.15)
    return go


MARKS = {'hole-a': hole(1, .8), 'hole-b': hole(2, 1.1), 'patch-a': patch('russet', 9), 'patch-b': patch('dun', -12), 'rust-a': rust(3), 'rust-b': rust(4), 'nick-up': nick(1), 'nick-down': nick(-1)}
