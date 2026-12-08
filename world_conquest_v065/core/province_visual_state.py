"""Immutable province display-state contract for incremental rendering (v075).

State equality is intentional: any visual input changing marks its province dirty.
The values contain no Tk objects and may be compared and unit-tested without GUI.
"""
from dataclasses import dataclass
from typing import Optional, Tuple


@dataclass(frozen=True)
class ProvinceVisualState:
    present: bool
    owner: object
    controller: object
    fill_color: Optional[str]
    occupation_color: Optional[str]
    owner_ring_color: str
    marker_color: Optional[str]
    selected: bool
    inspected: bool
    capital_tags: Tuple[str, ...]
    army_count: Optional[int]
    army_owner_color: Optional[str]
    label: Optional[str]
    border_enabled: bool
    movement: Tuple[tuple, ...]
    mode: str
    army_ids: Tuple[str, ...] = ()
    army_metrics: Tuple[tuple, ...] = ()
    army_anchor: tuple = ()
