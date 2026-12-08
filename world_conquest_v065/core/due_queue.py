"""Bounded, rebuildable deadline index; authoritative jobs remain ordinary records."""
import heapq

class DueQueue:
    def __init__(self):
        self.signature=None;self.heap=[];self.due=set();self.day=None;self.rebuilds=0
    def ready(self,entries,day,field='arrival_turn'):
        signature=tuple((id(entry),int(entry.get(field,10**12))) for entry in entries)
        if signature!=self.signature or self.day is not None and day<self.day:
            self.signature=signature;self.heap=[(deadline,i) for i,(_,deadline) in enumerate(signature)]
            heapq.heapify(self.heap);self.due=set();self.rebuilds+=1
        self.day=day
        while self.heap and self.heap[0][0]<=day:self.due.add(heapq.heappop(self.heap)[1])
        # Original order controls simultaneous arrivals. Due blocked jobs retry;
        # retiming/removal/replacement rebuilds the bounded heap on the next call.
        return [entry for i,entry in enumerate(entries) if i in self.due]
