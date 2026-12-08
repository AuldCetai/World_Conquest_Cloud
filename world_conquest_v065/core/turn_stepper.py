"""GUI-thread cooperative execution. Pause finishes the current atomic day."""
from time import perf_counter

class TurnStepper:
    def __init__(self,steps,schedule,finished,failed,budget_ms=8.,clock=perf_counter,max_steps=1024):
        self.steps=iter(steps);self.schedule=schedule;self.finished=finished;self.failed=failed
        self.budget_ms=budget_ms;self.clock=clock;self.active=False;self.closed=False
        self.max_steps=max(1,int(max_steps))
        self.slices=0;self.max_slice_ms=0.;self.work_ms=0.;self.last_stage=None
    def start(self):
        if self.active or self.closed:return
        self.active=True;self._step()
    def _step(self):
        if self.closed:return
        started=self.clock();count=0;complete=False;error=None
        try:
            while count<self.max_steps:
                try:self.last_stage=next(self.steps)
                except StopIteration:complete=True;break
                count+=1
                if (self.clock()-started)*1000>=self.budget_ms:break
        except Exception as exc:error=exc
        elapsed=(self.clock()-started)*1000
        self.slices+=1;self.work_ms+=elapsed;self.max_slice_ms=max(self.max_slice_ms,elapsed)
        if error is not None:
            self.active=False;self.closed=True
            close=getattr(self.steps,'close',None)
            if close:close()
            self.failed(error)
        elif complete:
            self.active=False;self.closed=True;self.finished()
        else:self.schedule(1,self._step)
    def close(self):
        """Only shutdown discards a partial day; ordinary pause must let it finish."""
        if not self.closed:
            close=getattr(self.steps,'close',None)
            if close:close()
            self.closed=True;self.active=False
