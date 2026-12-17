from . import htypes
from .services import (
    mosaic,
    web,
    )

# Calls a service at import time; boot services are given to imports up front, so import is complete.
origin_ref = mosaic.put(htypes.sample.point(x=0, y=0))


# The module-level import already records web, even though only load calls it.
def load(ref):
    return web.summon(ref)
