"""Child-process IO. Worker threads never touch GL, pyglet or Tk objects."""
import json,sys,threading
from collections import deque
from .stream import Decoder

class LiveInput:
    def __init__(self,geometry):
        self.decoder=Decoder(geometry);self.lock=threading.Lock();self.latest=None;self.commands=deque(maxlen=32)
        self.closed=False;self.error=None
        threading.Thread(target=self._read,daemon=True,name='renderer-scene-reader').start()
    def _read(self):
        try:
            for line in sys.stdin:
                message=json.loads(line)
                if message.get('type')=='scene':
                    scene=self.decoder.apply(message)
                    with self.lock:self.latest=scene
                else:
                    with self.lock:self.commands.append(message)
        except Exception as exc:self.error=str(exc)
        finally:self.closed=True
    def take(self):
        with self.lock:
            scene=self.latest;self.latest=None
            commands=list(self.commands);self.commands.clear()
        return scene,commands

def emit(message):
    sys.stdout.write(json.dumps(message,separators=(',',':'))+'\n');sys.stdout.flush()
