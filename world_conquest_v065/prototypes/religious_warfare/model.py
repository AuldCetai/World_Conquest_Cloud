"""Religious Warfare p001. Standalone simulation; no main-game imports or writes."""
from dataclasses import dataclass, field
import json
from pathlib import Path


@dataclass
class Centre:
    name: str
    province: str
    owner: str
    development: int
    share: float
    institutions: list = field(default_factory=lambda: [0, 0])


@dataclass
class Envoy:
    side: int
    centre: int
    conviction: float = 100
    action: str = "idle"
    remaining: int = 0
    target: int = 0


class Game:
    COSTS = {"preach": 8, "defend": 6, "debate": 10, "invest": 25, "move": 0, "withdraw": 0}
    DURATIONS = {"preach": 5, "defend": 5, "debate": 3, "invest": 8, "move": 3, "withdraw": 3}

    def __init__(self, config=None):
        self.config = config or json.loads(Path(__file__).with_name("scenario.json").read_text(encoding="utf-8"))
        self.centres = [Centre(**c) for c in self.config["centres"]]
        self.envoys = [Envoy(0, 0), Envoy(0, 0), Envoy(1, 2), Envoy(1, 2)]
        self.money = [80, 80]
        self.day = 0
        self.log = ["Two fictional religious movements compete peacefully. Sovereignty never changes."]
        self.winner = None

    def order(self, index, action, target=None):
        e = self.envoys[index]
        if self.winner is not None:
            raise ValueError("Scenario finished; reset to play again.")
        if action not in self.COSTS:
            raise ValueError("Unknown operation")
        if e.action != "idle" and action != "withdraw":
            raise ValueError("Envoy is busy; withdraw to cancel.")
        if action == "withdraw" and e.action == "withdraw":
            raise ValueError("Already withdrawing")
        destination = e.centre if target is None else target
        if not 0 <= destination < len(self.centres):
            raise ValueError("Choose a centre")
        if action == "move" and destination == e.centre:
            raise ValueError("Already stationed here")
        if action == "debate" and not any(r.side != e.side and r.centre == e.centre and r.action not in ("move", "withdraw") for r in self.envoys):
            raise ValueError("No rival envoy here")
        if action not in ("move", "withdraw") and e.conviction < 20:
            raise ValueError("Low conviction: withdraw to recover")
        if self.money[e.side] < self.COSTS[action]:
            raise ValueError("Insufficient funding")
        self.money[e.side] -= self.COSTS[action]
        e.target = (0 if e.side == 0 else 2) if action == "withdraw" else destination
        e.action, e.remaining = action, self.DURATIONS[action]
        self.log.append(f"Day {self.day}: {self.config['sides'][e.side]} envoy {index + 1}: {action} ({e.remaining} days).")

    def score(self, side):
        return sum(c.development * (c.share if side == 0 else 100-c.share)/100 for c in self.centres)

    def ai(self):
        for index, e in enumerate(self.envoys):
            if e.side != 1 or e.action != "idle":
                continue
            if e.conviction < 35:
                action, target = "withdraw", None
            else:
                target = max(range(3), key=lambda i: self.centres[i].development * (self.centres[i].share + 20) / (1 + sum(r.side == 1 and r.target == i and r.action != "withdraw" for r in self.envoys)))
                c = self.centres[e.centre]
                rival = any(r.side == 0 and r.centre == e.centre and r.action == "preach" for r in self.envoys)
                if target != e.centre:
                    action = "move"
                elif rival and e.conviction > 65:
                    action = "debate"
                elif c.share > 60 and rival:
                    action = "defend"
                elif c.institutions[1] < 2 and self.money[1] >= 40:
                    action = "invest"
                else:
                    action = "preach"
            try:
                self.order(index, action, target)
            except ValueError:
                pass  # Same affordability, duration and presence rules as the player.

    def tick(self):
        if self.winner is not None:
            return
        self.ai()
        self.day += 1
        if self.day % 10 == 0:
            self.money = [m + 18 for m in self.money]
        # Simultaneous influence: institutions resist; defenders counter preaching.
        for i, c in enumerate(self.centres):
            pressure = [0., 0.]
            for side in (0, 1):
                active = [e for e in self.envoys if e.side == side and e.centre == i]
                preachers = [e for e in active if e.action == "preach"]
                defence = sum(e.action == "defend" for e in self.envoys if e.side != side and e.centre == i)
                support = (c.share if side == 0 else 100-c.share)/100
                pressure[side] = sum((0.5 + support) * e.conviction/100 for e in preachers) / (1 + defence + 0.6*c.institutions[1-side])
            c.share = min(100., max(0., c.share + pressure[0] - pressure[1]))
        completed = []
        for index, e in enumerate(self.envoys):
            if e.action == "idle":
                e.conviction = min(100, e.conviction + 4)
                continue
            if e.action in ("preach", "defend"):
                e.conviction = max(0, e.conviction - 2)
            e.remaining -= 1
            if e.remaining == 0:
                completed.append((index, e.action))
        # Resolve completed operations from a snapshot; debates cannot cancel
        # a rival's already-completed operation in the same daily batch.
        losses = {}
        actions = [e.action for e in self.envoys]
        for index, action in completed:
            e = self.envoys[index]
            if action in ("move", "withdraw"):
                e.centre = e.target
                if action == "withdraw":
                    e.conviction = min(100, e.conviction + 35)
            elif action == "invest":
                self.centres[e.centre].institutions[e.side] += 1
            elif action == "debate":
                rivals = [(j, r) for j, r in enumerate(self.envoys) if r.side != e.side and r.centre == e.centre and actions[j] not in ("move", "withdraw")]
                if rivals:
                    j, rival = min(rivals, key=lambda pair: pair[1].conviction)
                    c = self.centres[e.centre]
                    own_power = e.conviction + 10*c.institutions[e.side] + (c.share if e.side == 0 else 100-c.share)*0.2
                    rival_power = rival.conviction + 10*c.institutions[rival.side] + (c.share if rival.side == 0 else 100-c.share)*0.2
                    loser = j if own_power > rival_power else index
                    losses[loser] = losses.get(loser, 0) + 30
            e.action = "idle"
            self.log.append(f"Day {self.day}: envoy {index+1} completed {action} at {self.centres[e.centre].name}.")
        for index, loss in losses.items():
            e = self.envoys[index]
            e.conviction = max(0, e.conviction-loss)
            e.action, e.remaining, e.target = "withdraw", 3, 0 if e.side == 0 else 2
            self.log.append(f"Day {self.day}: envoy {index+1} lost a debate and was expelled.")
        if self.day >= self.config["duration"]:
            a, b = self.score(0), self.score(1)
            self.winner = "Draw" if abs(a-b) < .01 else self.config["sides"][0 if a > b else 1]
            self.log.append(f"Final development-weighted influence: {a:.1f} / {b:.1f}. Result: {self.winner}.")
