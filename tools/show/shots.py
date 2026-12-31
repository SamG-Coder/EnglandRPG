"""Where the film of the display over York is taken from. Writes SHOTS.json for the recorder and CAMERAS.json for the mixer.

    python tools/show/shots.py SHOTS.json CAMERAS.json

A shot is a way through places: its second, where the lens is, where it looks, and its angle. The lens never sets off or
halts within a shot. `crowd` is how near the people are to it, from nought to one."""
import json
import math
import random
import sys

NOW = 122*86400-5.2*3600
NAMES = """isabel-ulleskelf john-catton lucy-bilton peter-sutton margery-wake john-kirkby katherine-forester hugh-hessle elena-warter
roger-newsham beatrice-bower laurence-whixley isabel-selby william-clerk katherine-pudsey simon-barker isabel-raskelf alan-cundall
alice-yafforth thomas-strensall katherine-brand roger-sandal isabel-holtby ralph-easby matilda-drax adam-tollerton""".split()


def quay():
    """Those who have come out to King's Staith, in twos and threes, and look up the river."""
    rng, spots = random.Random(5), []
    while len(spots) < len(NAMES):
        s, q = rng.uniform(0., 19.), .7+5.6*rng.random()**1.3
        at = (-301.6+.32*s+.95*q, -647.5-.95*s+.32*q)
        # Not on each other's feet, and not all by themselves.
        near = min((math.dist(at, o) for o in spots), default=1.)
        if .8 < near < 2.6:
            spots.append(at)
    way = lambda at: [round(at[0]-100.+rng.uniform(-45, 45), 1), round(at[1]+170.+rng.uniform(-45, 45), 1)]
    return [{'bring': ['york-'+name, [round(v, 2) for v in at], way(at)]} for name, at in zip(NAMES, spots)]


SHOTS = [
    ('01-crown', 0., 11.8, .45, [[0., -250., -905., 20., -342., -560., 128., 76], [11.8, -256., -884., 23., -342., -560., 100., 72]]),
    ('02-river', 11.8, 23.2, .6, [[0., -230., -889., -6.2, -330., -640., -6., 97], [11.4, -234.5, -878., -6.0, -330., -640., -5., 96]]),
    ('03-rising', 23.2, 39.3, .5, [[0., -236., -872., -5., -335., -620., 22., 84], [8., -245., -862., 6., -345., -600., 48., 82], [16.1, -262., -850., 26., -355., -580., 78., 80]]),
    ('04-castle', 39.3, 55.2, .5, [[0., -93., -772., 32., -420., -470., 112., 74], [15.9, -104., -760., 35., -416., -460., 118., 72]]),
    ('05-bridge', 55.2, 70.3, .6, [[0., -252., -826., -6.4, -340., -600., 26., 76], [15.1, -272., -786., -6.6, -345., -600., 36., 78]]),
    ('06-under', 70.3, 84.2, .7, [[0., -308., -706., -7.2, -352., -600., 24., 84], [13.9, -316., -690., -7.2, -356., -600., 30., 86]]),
    ('07-roofs', 84.2, 101.2, .4, [[0., -560., -790., 44., -440., -480., 104., 76], [17., -510., -800., 52., -440., -480., 116., 74]]),
    ('08-climb', 101.2, 119.6, .2, [[0., -300., -930., 26., -400., -500., 86., 74], [9., -320., -860., 90., -405., -500., 132., 72], [18.4, -345., -790., 178., -420., -470., 176., 74]]),
    ('09-minster', 119.6, 133.4, .35, [[0., -332., -332., 33., -250., 20., 124., 84], [13.8, -312., -318., 34., -250., 20., 130., 82]]),
    ('10-minster', 133.4, 148.6, .4, [[0., -400., -200., 27., -240., 20., 104., 88], [15.2, -388., -180., 28., -240., 20., 112., 88]]),
    ('11-high', 148.6, 160.2, .3, [[0., -520., -800., 60., -430., -430., 146., 78], [11.6, -500., -780., 66., -430., -430., 150., 76]]),
    ('12-thousand', 160.2, 171.2, .6, [[0., -230., -889., -6.2, -334., -640., 30., 98], [11., -234., -880., -6.1, -336., -640., 34., 97]]),
    ('13-gold', 171.2, 190.6, .45, [[0., -250., -900., 20., -372., -560., 118., 76], [19.4, -262., -868., 24., -372., -560., 124., 76]]),
    ('14-water', 190.6, 200.1, .7, [[0., -230., -889., -6.2, -330., -640., -4., 98], [9.5, -234., -879., -6., -332., -640., -3., 98]]),
    ('14-behind', 200.1, 209.2, 1., None),
    ('15-runs', 209.2, 222.6, .35, [[0., -520., -920., 74., -300., -500., 66., 82], [13.4, -452., -950., 70., -300., -500., 72., 82]]),
    ('16-runs-low', 222.6, 236.2, .6, [[0., -240., -858., -6.2, -335., -640., 0., 98], [13.6, -248., -842., -6.2, -338., -640., 2., 98]]),
    ('17-crowd', 236.2, 242.6, 1., None),
    ('18-finale', 242.6, 256.2, .5, [[0., -93., -772., 34., -405., -470., 106., 72], [13.6, -98., -764., 36., -405., -470., 116., 74]]),
    ('19-flight', 256.2, 268., .2, [[0., -330., -1010., 120., -360., -520., 132., 78], [11.8, -330., -880., 165., -375., -480., 150., 78]]),
    ('20-low', 268., 277.4, .7, [[0., -230., -889., -6.2, -330., -640., -4., 100], [9.4, -233., -882., -6.1, -330., -640., -4., 100]]),
    ('21-end', 277.4, 301., .6, [[0., -262., -960., 30., -320., -520., 140., 90], [12., -268., -985., 36., -320., -520., 132., 90], [23.6, -276., -1015., 44., -320., -520., 96., 88]]),
]
# Beside somebody on the quay: his number, from where, how high it looks, and its angle.
PEOPLE = {'14-behind': dict(man=63, **{'from': [1.5, 4.6, 2.1]}, at=3.0, fov=80), '17-crowd': dict(man=69, **{'from': [-1.2, 4.6, 2.2]}, at=2.75, fov=84)}


def book():
    shots = []
    for name, a, b, crowd, keys in SHOTS:
        it = {'name': name, 'from': a, 'to': b, 'crowd': crowd, 'people': quay()}
        if keys:
            it['drift'] = [[k[0]+a, *k[1:]] for k in keys]
        else:
            it['lens'] = PEOPLE[name]
        shots.append(it)
    return {'before': [{'state': {'now': NOW}}, {'wait': .1}], 'shots': shots}


def cameras():
    rows = []
    for name, a, b, crowd, keys in SHOTS:
        for i in range(int((b-a)*10)):
            t = i/10; keys_ = keys or [[0., -300., -655., -4., -416., -460., 100., 60]]*2
            k = min(len(keys_)-2, sum(t >= q[0] for q in keys_[1:-1])); p, q = keys_[k], keys_[k+1]; w = min(1., (t-p[0])/max(1e-3, q[0]-p[0]))
            at = [p[n]+(q[n]-p[n])*w for n in range(8)]; dx, dy = at[4]-at[1], at[5]-at[2]; far = math.hypot(dx, dy)
            rows.append(dict(t=round(a+t, 3), eye=[round(v, 2) for v in at[1:4]], right=[round(dy/far, 4), round(-dx/far, 4), 0.], cut=i == 0 and a > 0, crowd=crowd))
    return rows


if __name__ == '__main__':
    json.dump(book(), open(sys.argv[1], 'w')); json.dump(cameras(), open(sys.argv[2], 'w'))
    print(len(SHOTS), 'shots', SHOTS[-1][2], 's')
