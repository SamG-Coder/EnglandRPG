"""A September grain cart at the south holding, parked away from the open gate."""
from holding_cart_cargo import load
from holding_cart_frame import Park, SHAFT_END, axle, wheel
from holding_cart_body import deck, rails, draft
from holding_yard_forms import rectangle


def make(ground):
    site = Park(ground)
    axle(site)
    wheel(site, -1)
    wheel(site, 1)
    deck(site)
    rails(site)
    draft(site)
    load(site)
    # Avoid a hull spanning the two shafts and the whole swept manoeuvre.
    boxes = []
    for x0, x1, width in ((-1.48, -.684, .666), (-.684, .68, .938), (.68, 1.18, .682)):
        points = site.world([[x0, -width, -.24], [x1, width, .97]])
        boxes.append(rectangle(points, .027))
    boxes.append(rectangle(site.world([[-.149, -1.04, 0.], [.149, 1.04, 0.]]), .031))
    for sign in (-1, 1):
        boxes.append(rectangle(site.world([[1.15, .488*sign, .123],
                                           [SHAFT_END, .488*sign, 0.]]), .088))
    boxes.append(rectangle(site.world([[2.119, -.648, -.857], [2.456, .648, .12]]), .037))
    return boxes
