"""Traffic and deposition on the unpaved lanes. Distances in metres.

A cross-section is shared by the mesh and the soil finish. Low, trampled
roots in a worn strip do not make it a planting site for tall vegetation.
"""
from typing import NamedTuple

import numpy as np

from holding_ground import _bell, _smooth, _streak, axle

# Shared with the final wear at the oven entrance.
CHURCH_ROAD = 157


class Section(NamedTuple):
    height: np.ndarray
    wear: np.ndarray
    pressure: np.ndarray
    damp: np.ndarray
    chalk: np.ndarray
    roots: np.ndarray


def section(old, line, s, d, grade, clump, scuff, grit, *, seed, traffic, banks=None):
    """Cut a crowned, draining lane along the existing surveyed grade.

    Positive d is towards the gutter. The same point on a route must give
    the same wear for every mesh resolution and every order of evaluation.
    """
    track, gap = axle(d, s, clump, seed)
    side = np.where(track < 0., -1., 1.)
    streak = _streak(track*8., s*.89, seed+3)
    scrape = _streak(track*14.+.24*streak, s*3.2, seed+4)
    # The two sides have separate runs of hard chalk and softer, displaced
    # earth. Keep the larger deposits coherent across the width of one bed.
    slope = np.interp(s, line.station, np.abs(np.gradient(line.z, line.station)))
    fall = _smooth(.03, .17, slope)
    stratum = _streak(.72*track+.16*scuff, .38*s+.11*clump, seed+5)
    drift = _streak(.074*s+side*3.7, .26*s, seed+6)
    wash = _smooth(-.49, .70, .82*drift+.42*stratum+.21*clump+.16*scuff+.09*grit)
    fill = wash*(.83-.09*fall)+.12*(1.-traffic)
    # Reduce both the cut and its rim where the bank slumps. Keep the
    # earlier, wider depression even when most of the new track is filled.
    gap += .017*scrape+.022*streak
    rut = _bell(gap, .145+.023*clump+.019*scrape)
    tread = _bell(gap, .249+.036*streak)
    lip = _bell(abs(gap)-.208, .088+.014*scuff)
    cut = rut*(1.-.87*fill)
    shoulder = lip*(1.-.91*fill)*(.88+.25*streak)
    centre = _bell(track-.078*clump, .248+.023*scuff)
    verge = _bell(abs(d)-2.26-.12*scuff, .58)
    rill = _bell(d-1.85-.091*clump, .26)
    # Smaller chips and successive traffic leave fragments of short turf
    # on the crown. Preserve a wide, bare contact line under each wheel.
    rest = _streak(.042*s, .146*s, seed+7)
    recovery = _smooth(.16, .87, .72*rest+.47*clump+.34*scuff+.23*grit+.62*(1.-traffic))
    crown = _smooth(.57, .23, abs(track)+.082*scuff+.05*grit)
    roots = .94*crown*recovery*_smooth(.20, .34, abs(gap))
    foot = centre*traffic*(1.-.74*roots)
    section = (grade-.045*d-.013*np.minimum(d*d, 5.)+.067*verge-.075*rill
               -(.045+.006*clump+.004*scrape+.003*fall)*cut
               -(.015-.007*fill)*tread+.010*shoulder-.014*foot
               +.009*scuff+.004*grit+.003*scrape+.005*roots)
    weight = _smooth(5.1, 1.92, abs(d))
    height = old+(section-old)*weight
    if banks is not None:
        height = banks(height, s, d, grade, verge, rill, clump, scuff, grit)

    # The vegetation line responds to the verge on its own side. Repeated
    # traffic widens the lane, but the full bench need not be bare soil.
    width = 1.10+.16*traffic+.135*stratum+.12*clump+.085*drift
    edge = abs(.6*track+.4*d)+.114*scuff+.092*grit
    worn = _smooth(width+.43, width-.16, edge)
    worn = np.maximum.reduce((worn, _smooth(.39, .20, abs(gap)), .43*rill,
                              _smooth(1.44, 1.13, abs(d))))
    pressure = np.clip((.34*cut+.10*tread*(1.-fill)+.085*foot+.19*rill)*worn, 0., 1.)
    damp = (.22*cut+.10*tread+.12*rill)*(.72+.19*clump+.17*scrape)*(1.-fill)
    chalk = (.22+.154*stratum+.074*streak+.078*scrape+.056*grit+.19*shoulder
             +(.47*fill-.09)*tread-.086*foot)*worn
    return Section(height, worn, pressure, damp, chalk, roots)
