#include "native_test_support.hpp"
using namespace wc::military_detail;

json small_world() {
    json world={{"day",10},{"player_tag","A"},{"economy_mode","trade_type_1"},{"countries",json::object()},
        {"provinces",json::object()},{"log",json::array()}};
    for (const auto tag : {"A","B","C"}) world["countries"][tag]={{"treasury",10000},{"name",tag}};
    for (int i=0;i<5;++i) {
        const auto id="p"+std::to_string(i);
        const std::string owner=i<2?"A":i<4?"B":"C";
        json neighbors=json::array();
        if(i>0)neighbors.push_back("p"+std::to_string(i-1));
        if(i<4)neighbors.push_back("p"+std::to_string(i+1));
        world["provinces"][id]={{"owner",owner},{"controller",owner},{"habitable",true},{"terrain","Plains"},
            {"vegetation","Grassland"},{"resource","food"},{"buildings",{{"Farm",100}}},{"neighbors",neighbors}};
    }
    wc::military_initialize(world);
    world["military"]["armies"]=json::object();
    world["military"]["relations"][pair("A","B")]["status"]="war";
    world["intelligence"]={{"schema",1},{"observers",{{"A",{{"initialized",true},
        {"known",json::array({"p0","p1","p2","p3","p4"})},{"visible",json::array({"p0","p1","p2"})}}}}}};
    return world;
}
json observed(const json& world,const std::string& id) {
    const auto view=wc::intelligence_view(world,"A");
    for(const auto& army:view["armies"])if(army["id"]==id)return army;
    return json();
}
void set_day(json& world,int day) { world["day"]=day;world["military"]["current_day"]=day; }
int main() try {
    auto world=small_world();
    const auto id=create(world,"A","p0","infantry",3);
    check(wc::military_order_move(world,"A",id,"p2").at("ok"),"normal move action creates a two-leg route");
    auto army=observed(world,id);auto travel=army["travel"];
    check(travel["route"]==json::array({"p0","p1","p2"})&&travel["destination"]=="p2","normalized full known route includes source and current target");
    check(travel["progress"]==0.&&travel["leg_days_remaining"]==8&&travel["days_remaining"]==16,"initial ETA uses actual infantry terrain timing");
    check(travel["arrival_day"]==18&&travel["eta_day"]==26&&travel["eta_estimated"].get<bool>(),"absolute arrival and estimated route completion days");
    set_day(world,13);army=observed(world,id);travel=army["travel"];
    check(std::abs(travel["progress"].get<double>()-.375)<1e-9&&travel["leg_days_remaining"]==5&&travel["days_remaining"]==13,"mid-leg progress and remaining time use stored clock");
    check(army["province"]=="p0","visual progress does not change physical province");
    auto immutable=world;wc::intelligence_view(world,"A");check(world==immutable,"travel presentation is read-only");
    world["provinces"]["p1"]["terrain"]="Mountains";
    world["military"]["armies"][id]["leader_skills"]["maneuver"]=6;
    travel=observed(world,id)["travel"];
    check(travel["arrival_day"]==18&&travel["leg_days_remaining"]==5,"current ETA cannot drift when terrain or leader effects change after dispatch");
    const int following=travel_days(world,world["military"]["armies"][id],"p1","p2");
    check(travel["days_remaining"]==5+following,"future leg estimate uses shared military formula");

    auto queued=small_world();const auto distant=create(queued,"A","p0","infantry",3);
    check(wc::military_order_move(queued,"A",distant,"p2").at("ok"),"known full-route contact fixture starts");
    travel=observed(queued,distant)["travel"];
    check(travel["expected_battle_target"]==""&&travel["battle_forecast"]=="none_visible","empty enemy-owned destination does not predict a battle");
    const auto waiting=create(queued,"B","p2","infantry",3);
    travel=observed(queued,distant)["travel"];
    check(travel["target"]=="p1"&&travel["expected_battle_target"]=="p2","visible opponent at final destination gets sword beyond current leg");
    check(travel["expected_battle_days_remaining"]==16&&travel["expected_battle_arrival_day"]==26,"final-destination contact has its own correct multi-leg ETA");
    create(queued,"B","p1","infantry",3);
    travel=observed(queued,distant)["travel"];
    check(travel["expected_battle_target"]=="p1"&&travel["expected_battle_days_remaining"]==8,"first visible encounter on route takes precedence over final encounter");
    check(travel["days_remaining"].is_null()&&travel["expected_battle_arrival_day"]==18,"early encounter preserves exact contact ETA and leaves later combat time unknown");
    auto fogged=small_world();const auto hidden_goal=create(fogged,"A","p0","infantry",3);
    check(wc::military_order_move(fogged,"A",hidden_goal,"p2").at("ok"),"fogged full-route fixture starts");
    fogged["intelligence"]["observers"]["A"]["visible"]=json::array({"p0","p1"});
    const auto safe_view=observed(fogged,hidden_goal)["travel"];create(fogged,"B","p2","infantry",3);
    check(observed(fogged,hidden_goal)["travel"]==safe_view&&safe_view["battle_forecast"]=="unknown","enemy hidden at known later waypoint cannot change any forecast field");

    auto direct=small_world();const auto own=create(direct,"A","p0","infantry",3);
    dispatch(direct,direct["military"]["armies"][own],"p0","p1");
    const auto enemy=create(direct,"B","p1","infantry",3);
    travel=observed(direct,own)["travel"];
    check(travel["expected_battle_target"]=="p1"&&travel["battle_forecast"]=="expected","visible enemy at target predicts contact");
    auto extra=direct;extra["military"]["armies"][own]["movement"]["route"]=json::array({"p2"});
    travel=observed(extra,own)["travel"];
    check(travel["days_remaining"].is_null()&&travel["eta_day"].is_null()&&travel["leg_days_remaining"]==8,"forecast does not invent time spent fighting before queued legs");
    dispatch(direct,direct["military"]["armies"][enemy],"p1","p0");
    travel=observed(direct,own)["travel"];
    check(travel["expected_battle_target"]==""&&travel["battle_forecast"]=="none_visible","equal-day opposite marches swap provinces without contact");
    direct["military"]["armies"][enemy]["movement"]["arrival_day"]=19;
    check(observed(direct,own)["travel"]["expected_battle_target"]=="p1","enemy departing after arrival is still physically present");
    direct["military"]["armies"].erase(enemy);
    const auto approaching=create(direct,"B","p2","infantry",3);
    dispatch(direct,direct["military"]["armies"][approaching],"p2","p1");
    check(observed(direct,own)["travel"]["expected_battle_target"]=="p1","visible simultaneous incoming opponent predicts contact");
    direct["military"]["armies"][approaching]["movement"]["arrival_day"]=22;
    travel=observed(direct,own)["travel"];
    check(travel["expected_battle_target"]=="p1"&&travel["expected_battle_arrival_day"]==22&&travel["expected_battle_days_remaining"]==12,"later incoming opponent predicts contact only when both armies have arrived");
    direct["military"]["armies"][approaching]["movement"]["arrival_day"]=18;
    direct["intelligence"]["observers"]["A"]["visible"]=json::array({"p0","p1"});
    check(observed(direct,own)["travel"]["expected_battle_target"]=="","hidden incoming army cannot create a sword marker");
    const auto no_secret=observed(direct,own)["travel"];
    direct["military"]["armies"].erase(approaching);
    check(observed(direct,own)["travel"]==no_secret,"hidden army presence changes no travel or contact field");
    direct["intelligence"]["observers"]["A"]["visible"]=json::array({"p0"});
    check(observed(direct,own)["travel"]["battle_forecast"]=="unknown","unseen target has no negative enemy-information claim");

    auto concealed=small_world();const auto seen_enemy=create(concealed,"B","p2","artillery",3);
    dispatch(concealed,concealed["military"]["armies"][seen_enemy],"p2","p3",json::array({"p4"}));
    army=observed(concealed,seen_enemy);
    check(!army.contains("travel")&&army["movement"]["hide_route"].get<bool>(),"enemy moving into fog exposes neither real ETA nor progress");
    concealed["intelligence"]["observers"]["A"]["visible"].push_back("p3");
    army=observed(concealed,seen_enemy);
    check(army["travel"]["route"]==json::array({"p2","p3"})&&army["travel"]["destination"]=="p3","visible enemy leg does not reveal its queued destination");
    check(!army.contains("regiments")&&!army.contains("leader_skills"),"enemy travel does not disclose hidden strength or leader skills");

    auto transit=small_world();transit["intelligence"]["observers"]["A"]["visible"].push_back("p4");
    transit["provinces"]["p4"]["owner"]="B";transit["provinces"]["p4"]["controller"]="B";transit["provinces"]["p4"]["terrain"]="Mountains";
    transit["provinces"]["p4"]["neighbors"]=json::array({"p1"});transit["provinces"]["p1"]["neighbors"].push_back("p4");
    const auto passing=create(transit,"A","p0","infantry",3),slow=create(transit,"B","p4","artillery",3);
    check(wc::military_order_move(transit,"A",passing,"p2").at("ok")&&wc::military_order_move(transit,"B",slow,"p1").at("ok"),"known passing-route fixture uses legal normal movement orders");
    travel=observed(transit,slow)["travel"];
    check(travel["arrival_day"]==28&&travel["expected_battle_target"]=="","known opponent leaves intermediate province on day26 before arrival on day28");
    transit["military"]["armies"][slow]["movement"]["arrival_day"]=25;
    travel=observed(transit,slow)["travel"];
    check(travel["expected_battle_target"]=="p1"&&travel["expected_battle_arrival_day"]==25,"contact is predicted while the passing army is still physically on its next leg source");
    transit["military"]["armies"][slow]["movement"]["arrival_day"]=26;
    check(observed(transit,slow)["travel"]["expected_battle_target"]=="","departure-day equality means no overlap after all daily arrivals");
    transit["military"]["armies"][slow]["movement"]["arrival_day"]=28;
    for(int day=11;day<=28;++day){transit["day"]=day;wc::military_tick(transit,day);}
    check(transit["military"]["battles"].empty(),"actual engine confirms the known passing formation is gone before later arrival");

    auto retreat=small_world();const auto advancing=create(retreat,"A","p0","infantry",3),falling_back=create(retreat,"B","p1","infantry",3);
    dispatch(retreat,retreat["military"]["armies"][advancing],"p0","p1");
    dispatch(retreat,retreat["military"]["armies"][falling_back],"p1","p2",json::array(),true);
    retreat["military"]["armies"][falling_back]["movement"]["arrival_day"]=20;
    check(observed(retreat,advancing)["travel"]["expected_battle_target"]=="p1","manual returning formation still fights at source before retreat arrival");
    retreat["military"]["armies"][falling_back]["routed_from"]="p0";
    check(observed(retreat,advancing)["travel"]["expected_battle_target"]=="","routed formation is excluded from contact at retreat source");
    dispatch(retreat,retreat["military"]["armies"][falling_back],"p2","p1",json::array(),true);
    travel=observed(retreat,advancing)["travel"];
    check(travel["expected_battle_target"]=="p1"&&travel["expected_battle_arrival_day"]==18,"routed formation can contact opponents only after rally at retreat destination");

    auto paused=small_world();const auto held=create(paused,"A","p0","infantry",3);
    dispatch(paused,paused["military"]["armies"][held],"p0","p1",json::array({"p2"}));
    for(const auto status:{"engaged","sieging","blocked"}) {
        paused["military"]["armies"][held]["status"]=status;
        travel=observed(paused,held)["travel"];
        check(travel["paused"].get<bool>()&&travel["days_remaining"].is_null()&&travel["leg_days_remaining"].is_null(),"paused movement never displays a fabricated ETA");
    }
    paused["military"]["armies"][held]["status"]="returning";
    check(observed(paused,held)["travel"]["returning"].get<bool>(),"return leg is explicitly marked");
    paused["military"]["armies"][held]["status"]="moving";
    set_day(paused,11);
    check(wc::military_stop_move(paused,"A",held).at("ok"),"normal stop action succeeds");
    check(!observed(paused,held).contains("travel"),"cancelled movement leaves no stale presentation");
    auto stale=concealed;stale["military"]["armies"][seen_enemy]["movement"]["arrival_day"]=10;
    check(!observed(stale,seen_enemy).contains("travel"),"invalid movement timestamps are not interpreted as valid progress");

    auto clock=small_world();const auto march=create(clock,"A","p0","infantry",3);
    check(wc::military_order_move(clock,"A",march,"p2").at("ok"),"timing fixture starts through normal movement action");
    const int promised=observed(clock,march)["travel"]["eta_day"];
    for(int day=11;day<=promised;++day){clock["day"]=day;wc::military_tick(clock,day);}
    check(physical(clock["military"]["armies"][march])=="p2","forecast route ETA matches actual daily arrival in the engine");
    auto swap=small_world();swap["provinces"]["p1"]["owner"]="B";swap["provinces"]["p1"]["controller"]="B";
    const auto outbound=create(swap,"A","p0","infantry",3),inbound=create(swap,"B","p1","infantry",3);
    dispatch(swap,swap["military"]["armies"][outbound],"p0","p1");dispatch(swap,swap["military"]["armies"][inbound],"p1","p0");
    check(observed(swap,outbound)["travel"]["expected_battle_target"]=="","engine swap fixture has no forecast collision");
    for(int day=11;day<=18;++day){swap["day"]=day;wc::military_tick(swap,day);}
    check(physical(swap["military"]["armies"][outbound])=="p1"&&physical(swap["military"]["armies"][inbound])=="p0"&&swap["military"]["battles"].empty(),"actual engine confirms simultaneous opposite marches do not fight");
    std::cout<<"PASS "<<checks<<" focused army travel and visibility checks\n";return 0;
} catch(const std::exception& e){std::cerr<<"FAIL after "<<checks<<": "<<e.what()<<'\n';return 1;}
