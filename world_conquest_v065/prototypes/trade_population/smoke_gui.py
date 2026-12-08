"""Opt-in native Tk interactions; not manual gameplay or GL performance proof."""
import json
from pathlib import Path
import tkinter as tk
if __package__:
    from .app import App
else:
    from app import App


def main():
    root=tk.Tk();errors=[];root.report_callback_exception=lambda *e:errors.append(str(e))
    try:
        app=App(root);root.update()
        assert len(app.provinces.get_children())==3
        app.provinces.selection_set('P-SWE');root.update()
        app.buildings.selection_set('workshop');root.update()
        app.build_button.invoke();root.update()
        assert app.game.data['provinces']['P-SWE']['buildings']['workshop']==11
        app.urban.set(3000);app.rural.set(21000);app.population();root.update()
        assert app.game.data['provinces']['P-SWE']['urban']==3000
        app.month_button.invoke();app.advance(12);root.update()
        assert app.game.data['month']==13
        app.demand.set(.001);app.change_demand();root.update()
        app.source.current(0);app.refresh_routes();root.update()
        app.routes.selection_set('baltic_straits');app.select_route()
        app.route_vars['share'].set(40);app.change_route();root.update()
        assert app.game.data['routes']['baltic_straits']['share']==40
        app.auto.set(True);app.change_auto();root.update()
        assert not app.game.data['regions']['baltic']['player_controlled']
        app.reset();root.update()
        assert app.game.data['month']==0 and 'Monthly output 5.000' in app.details.get()
        assert not errors,errors
        result=dict(passed=True,native_tk=True,manual_gameplay=False,graphical_performance_test=False,
                    checks=['startup','building_button','population_fields','13_months','demand','route_editor','AI_toggle','reset'],callback_errors=errors)
        path=Path(__file__).with_name('VALIDATION_GUI_P001.json');path.write_text(json.dumps(result,indent=2)+'\n')
        print(json.dumps(result,indent=2))
    finally:root.destroy()


if __name__=='__main__':main()
