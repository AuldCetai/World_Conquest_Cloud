"""Turn sequencing extracted from Tkinter callbacks.

Callbacks and state access are injected by the UI layer so this module has no Tk dependency.
"""

def run_start_turn(ops):
    for _ in iter_start_turn(ops):pass


def iter_start_turn(ops):
    if ops["game_over"]():
        return
    ops["reset_turn_state"]()
    profiled(ops,"process_pending_movement_orders")
    yield ('movement',None)
    ops["log"](f"\n--- Simulation day {ops['turn_number']()} ({ops['current_year']()}) ---")
    profiled(ops,"process_global_event")
    ops["process_player_event"](ops["player"]())
    yield ('events',None)
    manpower_gain = ops["refresh_manpower"](ops["player"]())
    if ops["is_month_start"]():
        profiled(ops,"process_society_and_development",ops["player"]())
        profiled(ops,"collect_player_income",ops["player"]())
        ops["log"](f"Monthly economy processed. Manpower recovery: +{manpower_gain} (now {ops['player_manpower'](ops['player']())}).")
        ops["log"]("No free reinforcements: recruit units using the Recruitment panel.")
    yield ('economy',ops['player']())
    profiled(ops,"process_recruitment_queue",ops["player"]())
    profiled(ops,"update_ui")
    yield ('complete',None)


def profiled(ops,name,*args):
    """Timing is observational and never changes callback order or arguments."""
    from time import perf_counter
    started=perf_counter()
    try:return ops[name](*args)
    finally:
        stats=ops.get('profile')
        if stats is not None:
            label=name+(':'+str(args[0]) if args else '')
            record=stats.setdefault(label,{'calls':0,'ms':0.})
            record['calls']+=1;record['ms']+=(perf_counter()-started)*1000
