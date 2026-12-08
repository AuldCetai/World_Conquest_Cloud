"""Pausable fixed-day clock, deterministic day stages and bounded player commands.

No Tk/GL dependencies. One day commits at a time; delayed work slows simulation
instead of building an unbounded catch-up backlog. Pause preserves fractional time.
"""
from dataclasses import dataclass
from copy import deepcopy
from time import monotonic
from math import isfinite

class SimulationClock:
    def __init__(self,now=monotonic):
        self.now=now;self.duration=None;self.base=0.;self.anchor=now();self.busy=False
    @property
    def fraction(self):
        if self.busy:return 1.
        if self.duration is None:return self.base
        if self.duration==0:return 1.
        return min(1.,self.base+max(0.,self.now()-self.anchor)/self.duration)
    def set_speed(self,seconds):
        if seconds is not None and (not isfinite(seconds) or seconds<0):raise ValueError("Invalid clock speed")
        fraction=self.fraction;self.duration=seconds;self.base=fraction;self.anchor=self.now()
    def begin(self,manual=False):
        if self.busy or (not manual and (self.duration is None or self.fraction<1.)):return False
        self.busy=True;return True
    def complete(self):
        self.busy=False;self.base=0.;self.anchor=self.now()
    def reset(self,fraction=0.):
        if not isfinite(float(fraction)) or not 0<=float(fraction)<=1:raise ValueError("Invalid saved simulation fraction")
        self.duration=None;self.busy=False;self.base=float(fraction);self.anchor=self.now()
@dataclass(frozen=True)
class Command:
    name:str
    args:tuple
    kwargs:dict
    context:dict

class CommandQueue:
    def __init__(self,limit=256):self.pending=[];self.limit=limit;self.epoch=0;self.draining=False
    def submit(self,name,args=(),kwargs=None,context=None):
        if len(self.pending)>=self.limit:return False
        self.pending.append(Command(name,deepcopy(tuple(args)),deepcopy(kwargs or {}),deepcopy(context or {})));return True
    def drain(self,execute):
        # Tk modal dialogs may pump timers; keep the whole commit non-reentrant.
        if self.draining:return
        pending,self.pending=self.pending,[];epoch=self.epoch;self.draining=True
        try:
            for index,command in enumerate(pending):
                if self.epoch!=epoch:break
                try:execute(command)
                except Exception:
                    self.pending=pending[index+1:]+self.pending
                    raise
        finally:self.draining=False
    def clear(self):self.pending.clear();self.epoch+=1

def iter_simulation_day(ops):
    """One shared date; all planning precedes physical movement/battle resolution.

    National callbacks run in stable rotating order to avoid a fixed first-nation
    advantage. This is deterministic order resolution, not parallel state mutation.
    Existing per-owner monthly staggering remains the maintenance callback's job.
    """
    from core.turns import profiled
    if ops['game_over']():return
    if ops['day']()>=ops['last_day']():ops['finish_campaign']();return
    yield from _stage_steps(ops,'advance_date');day=ops['day']()
    owners=sorted(ops['nations']());offset=day%max(1,len(owners));owners=owners[offset:]+owners[:offset]
    for owner in owners:
        if ops['alive'](owner):yield from _stage_steps(ops,'maintenance',owner)
        yield ('maintenance',owner)
    for owner in owners:
        if owner!=ops['player']() and ops['alive'](owner):profiled(ops,'plan',owner)
        yield ('planning',owner)
    profiled(ops,'movement_and_combat');yield ('movement_and_combat',day)
    profiled(ops,'events');yield ('events',day)
    profiled(ops,'check_victory');profiled(ops,'present');yield ('complete',day)


def _stage_steps(ops,name,*args):
    callback=ops.get(name+'_steps')
    if callback is None:
        from core.turns import profiled
        profiled(ops,name,*args);return
    from time import perf_counter
    steps=iter(callback(*args))
    while True:
        started=perf_counter()
        try:stage=next(steps)
        except StopIteration:return
        finally:
            stats=ops.get('profile')
            if stats is not None:
                label=name+(':'+str(args[0]) if args else '')
                record=stats.setdefault(label,dict(calls=0,ms=0.))
                record['calls']+=1;record['ms']+=(perf_counter()-started)*1000
        yield stage
