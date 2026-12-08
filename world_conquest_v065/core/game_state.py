"""Typed compatibility state container for the legacy World Conquest runtime.

The UI still uses module-level names. This object deliberately holds references to
those existing mutable containers, avoiding copies and preserving current behavior
while later stages migrate individual systems to explicit state parameters.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, MutableMapping, MutableSet, Sequence


@dataclass(slots=True)
class GameState:
    territories: MutableMapping[str, Any]
    connections: Sequence[tuple[str, str]]
    neighbors: MutableMapping[str, Sequence[str]]
    territory_owner: MutableMapping[str, int]
    armies: MutableMapping[str, Any]
    diplomacy_relations: MutableMapping[str, str]
    diplomacy_opinions: MutableMapping[str, int]
    diplomacy_treaties: MutableMapping[str, Any]
    war_scores: MutableMapping[str, Any]
    war_goals: MutableMapping[str, Any]
    trade_routes: list[dict] = field(default_factory=list)
    trade_blockades: MutableSet[str] = field(default_factory=set)
    metadata: dict[str, Any] = field(default_factory=dict)
    army_registry: Any = None

    def validate_references(self) -> list[str]:
        """Return consistency issues without mutating game data."""
        issues: list[str] = []
        known = set(self.territories)
        for province in self.territory_owner:
            if province not in known:
                issues.append(f"Owner entry references unknown province: {province}")
        for province in self.armies:
            if province not in known:
                issues.append(f"Army entry references unknown province: {province}")
        for province, adjacent in self.neighbors.items():
            if province not in known:
                issues.append(f"Adjacency entry references unknown province: {province}")
            for neighbor in adjacent:
                if neighbor not in known:
                    issues.append(f"Neighbor '{neighbor}' of '{province}' is unknown")
        return issues


class LegacyStateAccess:
    """Narrow accessor facade used during gradual migration from globals."""
    __slots__ = ("_state",)

    def __init__(self, state: GameState):
        self._state = state

    @property
    def territories(self): return self._state.territories
    @property
    def connections(self): return self._state.connections
    @property
    def neighbors(self): return self._state.neighbors
    @property
    def territory_owner(self): return self._state.territory_owner
    @property
    def armies(self): return self._state.armies
    @property
    def diplomacy_relations(self): return self._state.diplomacy_relations
    @property
    def diplomacy_opinions(self): return self._state.diplomacy_opinions

    @property
    def army_registry(self): return self._state.army_registry
