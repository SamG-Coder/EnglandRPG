"""One removable bake shelter for the two Wharram Percy oven siting hypotheses."""
from holding_oven_parts import Shop
from holding_oven_shelter import shelter
from holding_oven_body import oven
from holding_oven_work import work
from holding_oven_apron import sweepings


def make(ground,trial=None):
    """Return world-space obstacles for the previously prepared ground trial."""
    placed=getattr(ground,"oven_trial",None)
    if not placed or (trial is not None and trial!=placed):
        raise ValueError("Prepare this site first with holding_oven_ground.apply(ground, trial)")
    s=Shop(ground,placed)
    x,y,z=s.origin
    if abs(ground.height(x,y)-z)>.002:
        raise ValueError("Common oven datum no longer agrees with the supplied pad")
    shelter(s)
    oven(s)
    work(s)
    sweepings(s)
    return s.finish()
