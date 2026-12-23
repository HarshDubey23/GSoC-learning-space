"""The Dutch clock in each version of Mesa's continuous states.

``main`` uses the version in Mesa. ``pr5018`` and ``pr5045`` use two proposals for a
simpler one: https://github.com/mesa/mesa/pull/5018 and .../pull/5045. ``Clock`` is the
one that fits the installed Mesa, so the same model and tests run on each of them.
"""

import inspect

from mesa.experimental.states import ContinuousState

from .base import START_PRICE, Sale

_takes = inspect.signature(ContinuousState).parameters
if "model" in _takes:
    API = "pr5045"
    from .pr5045 import Clock
elif "rate" in _takes:
    API = "main"
    from .main import Clock
else:
    API = "pr5018"
    from .pr5018 import Clock

__all__ = ["API", "START_PRICE", "Clock", "Sale"]
