"""Synchronous paint transactions; authoritative simulation never gets deferred."""
from contextlib import contextmanager


class PaintCoalescer:
    def __init__(self):
        self.depth=0;self.flushing=False;self.pending={};self.selection_only=True
        self.stats=dict(requests=0,merged=0,paints=0)

    @contextmanager
    def batch(self):
        self.depth+=1
        failed=None
        try:yield
        except BaseException as error:
            failed=error
            raise
        finally:
            self.depth-=1
            if not self.depth and not self.flushing:
                if failed is None:self.flush()
                else:
                    try:self.flush()
                    except Exception as paint_error:failed.add_note(f'Presentation refresh also failed: {paint_error}')

    def request(self,key,callback,priority=1):
        self.stats['requests']+=1
        if not self.depth and not self.flushing:
            with self.batch():return callback()
        if key in self.pending:self.stats['merged']+=1
        self.pending[key]=(priority,callback)

    def ui(self,callback,selection_only=False):
        if not self.depth and not self.flushing:
            with self.batch():return callback(selection_only=selection_only)
        self.selection_only=self.selection_only and selection_only
        def paint():
            selection=self.selection_only;self.selection_only=True
            callback(selection_only=selection)
        self.request('ui',paint,0)

    def flush(self):
        self.flushing=True
        try:
            while self.pending:
                key=min(self.pending,key=lambda k:self.pending[k][0])
                _,callback=self.pending.pop(key)
                self.stats['paints']+=1;callback()
        except Exception:
            self.pending.clear();self.selection_only=True
            raise
        finally:self.flushing=False
