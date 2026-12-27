"""The Dutch clock in each version of Mesa's continuous states.

``value`` uses the one that Mesa has now, https://github.com/mesa/mesa/pull/5045.
``state`` uses the one before it, and ``pr5018`` another proposal, .../pull/5018.
``Clock`` is the one that fits the installed Mesa, so the same model and tests run on
each of them.
"""

import importlib.util
import inspect

from .base import START_PRICE, Sale

if importlib.util.find_spec("mesa.experimental.continuous_values"):
    API = "value"
    from .value import Clock
else:
    from mesa.experimental.states import ContinuousState

    if "rate" in inspect.signature(ContinuousState).parameters:
        API = "state"
        from .state import Clock
    else:
        API = "pr5018"
        from .pr5018 import Clock

__all__ = ["API", "START_PRICE", "Clock", "Sale"]
