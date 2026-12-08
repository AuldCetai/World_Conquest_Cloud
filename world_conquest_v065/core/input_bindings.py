"""Shared configurable pointer/key actions, independent of Tk and GL."""
import re
DEFAULTS=dict(inspect='left',move='right',diplomacy='shift+right',stop='s',reset='r',clear='escape',snapshot='f9')
POINTERS=('left','right','shift+left','shift+right','ctrl+left','ctrl+right')
def validate(values):
    if set(values)!=set(DEFAULTS):raise ValueError('Every action needs a binding.')
    result={k:str(v).strip().lower() for k,v in values.items()}
    if any(result[k] not in POINTERS for k in ('inspect','move','diplomacy')):raise ValueError('Choose a listed mouse binding.')
    if any(not re.fullmatch(r'[a-z0-9]|escape|f(?:[1-9]|1[0-2])',result[k]) for k in ('stop','reset','clear','snapshot')):raise ValueError('Keys: a letter, digit, Escape or F1-F12.')
    if len(set(result.values()))!=len(result):raise ValueError('Bindings must be unique.')
    return result
def pointer_action(button,shift=False,ctrl=False,bindings=None):
    values=bindings or DEFAULTS;token=('shift+' if shift else 'ctrl+' if ctrl else '')+button
    for action in ('diplomacy','move','inspect'):
        if values[action]==token:return action
    # Ctrl remains an additive selection modifier when it has no explicit action.
    if ctrl and not shift and values['inspect']==button:return 'inspect'
    return None
def key_action(key,bindings=None):
    values=bindings or DEFAULTS
    return next((a for a in ('stop','reset','clear','snapshot') if values[a]==key.lower()),None)
