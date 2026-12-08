"""Deduplicate successful state repairs inside one read-only UI transaction.

No retained state/revision cache:outside a transaction every repair still runs.
The GUI thread owns this scope;simulation and load/setup calls are unchanged.
"""
from functools import wraps
class PresentationRepairs:
    def __init__(self):self.depth=0;self.done=set()
    def once(self,callback):
        @wraps(callback)
        def call(*args,**kwargs):
            if not self.depth:return callback(*args,**kwargs)
            if callback in self.done:return None
            result=callback(*args,**kwargs)
            self.done.add(callback)
            return result
        return call
    def transaction(self,callback):
        @wraps(callback)
        def call(*args,**kwargs):
            self.depth+=1
            try:return callback(*args,**kwargs)
            finally:
                self.depth-=1
                if not self.depth:self.done.clear()
        return call
