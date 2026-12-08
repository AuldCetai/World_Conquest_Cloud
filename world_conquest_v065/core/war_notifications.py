"""Session-only declaration queue; notify only new wars involving the player."""
class WarNotifications:
    def __init__(self):self.pending=[]
    def record(self,a,b,previous,status,player,names):
        if status!='war' or previous=='war' or player not in (a,b) or a==b:return False
        self.pending.append(f'{names[a]} declared war on {names[b]}.')
        return True
    def take(self):
        result='\n'.join(self.pending);self.pending.clear();return result
