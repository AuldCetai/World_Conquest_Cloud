from core.campaign_attrition import CampaignAttrition,replenish
from core.war_campaign import WarCampaign
from core.manpower import manpower_limits
from core.army_routes import order_route,advance_routes,cancel_route
"""Current main controller/renderer functions in a small headless map fixture."""
import ast
from pathlib import Path
from renderer_fixture import renderer_fixture
from core.army_identity import ArmyRegistry
from core.field_combat import field_round
from core.army_commands import ArmySelection,ArmySelectionLayer,command_availability,merge_armies,split_army
from core.movement import MovementState,dispatch_stack,dispatch_army,resolve_arrivals,entry_permission,COMPOSITION_ERROR
from test_province_refresh import FakeCanvas


def army_ui_fixture(canvas=None):
    env,temporary=renderer_fixture(canvas or FakeCanvas())
    messages=[]
    env.update(replenish=replenish,CampaignAttrition=CampaignAttrition,WarCampaign=WarCampaign,manpower_limits=manpower_limits,order_route=order_route,advance_routes=advance_routes,cancel_route=cancel_route,field_round=field_round,command_availability=command_availability,merge_armies=merge_armies,split_army=split_army,ArmyRegistry=ArmyRegistry,ARMY_REGISTRY=ArmyRegistry(),ArmySelection=ArmySelection,
        ArmySelectionLayer=ArmySelectionLayer,entry_permission=entry_permission,MovementState=MovementState,dispatch_stack=dispatch_stack,
        dispatch_army=dispatch_army,resolve_arrivals=resolve_arrivals,COMPOSITION_ERROR=COMPOSITION_ERROR,
        NEIGHBORS={'A':['B'],'B':['A']},army_composition={'A':dict(infantry=3,cavalry=0,artillery=0),
            'B':dict(infantry=2,cavalry=0,artillery=0)},player_manpower={},
        UNIT_MOVEMENT_DAYS={'infantry':10,'cavalry':5,'artillery':15},game_over=False,phase='attack',selected=None,inspected_territory='A',
        _MAP_DRAG_START=None,_RIGHT_CLICK_ORIGIN=None,refresh_management_flag=lambda:None,draw_map=lambda:None,log=messages.append,set_game_speed=lambda value:None)
    env.setdefault('army_is_visible',lambda key:True)
    env.setdefault('owned_by',lambda owner:[p for p in env['TERRITORIES'] if env['territory_owner'].get(p)==owner])
    names={'refresh_inline_army_details','movement_order_message','replenish_selected_army','select_all_province_armies','open_all_armies','refresh_manpower','open_army_details','cancel_selected_route','assign_selected_garrison','release_inspected_garrison','open_campaign_battles','national_manpower_limits','open_army_regiments','set_army_formation','open_army_formation','unit_hit_values','_resolve_field_arrival','ensure_military_state','_sync_army_registry','_movement_state','move_army_by_id',
           'move_army_stack','process_pending_movement_orders','select_army','clear_army_selection',
           'army_ids_at_canvas_event','merge_selected_armies','split_selected_army','open_split_army','on_map_click','order_selected_army_to','on_map_right_release','build_army_controls','open_army_picker'}
    source=(Path(__file__).resolve().parents[1]/'world_conquest_v065_game.py').read_text(encoding='utf-8')
    nodes=[node for node in ast.parse(source).body if isinstance(node,ast.FunctionDef) and node.name in names]
    exec(compile(ast.Module(body=nodes,type_ignores=[]),'<actual army controls>','exec'),env)
    env['update_ui']=lambda **options:env['_refresh_army_selection']()
    env['territory_at_canvas_event']=lambda event:getattr(event,'province',None)
    env['ensure_military_state']()
    return env,temporary,messages
