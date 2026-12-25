"""How loose each garment sits on whoever wears it.

0 is as close as its cloth can lie, 1 hangs as freely as the first fittings
did. Hose of the time were cut on the bias so that they lay close to the leg,
and the braies under a short coat were small. A labourer had wider ones, but
nobody looks well in a seat that hangs (C: the numbers are chosen by eye)."""

#: The garment, and how loose it sits if nobody says anything else.
FITS = {"braies": 0.1, "hose": 0.1}


def fits(words=()):
    """All of them, some of them changed by words like hose=0.3."""
    out = dict(FITS)
    for word in words:
        name, _, share = word.partition("=")
        if name not in out:
            raise ValueError(f"Choose one of {', '.join(out)}")
        out[name] = float(share)
        if not 0.0 <= out[name] <= 1.0:
            raise ValueError("A share goes from 0 to 1")
    return out
