#include "native_test_support.hpp"
int main() try {
    auto input=rules();input["command"]="start";input["difficulty"]="Hard";
    wc::Simulation sim;check(sim.request(input).value("difficulty","")=="Hard","selected difficulty reaches simulation");
    check(!sim.request({{"command","developer_option"},{"option","arbitrary"},{"enabled",true}}).at("ok"),"unknown testing options rejected");
    check(!sim.request({{"command","developer_option"},{"option","reveal_map"},{"enabled",1}}).at("ok"),"testing options require boolean");
    const auto normal=sim.request({{"command","snapshot"}});
    const auto memory=sim.request({{"command","save"}}).at("state").at("intelligence");
    sim.request({{"command","developer_option"},{"option","reveal_map"},{"enabled",true}});
    const auto revealed=sim.request({{"command","snapshot"}});
    bool all_visible=true;for(const auto& value:revealed.at("visibility"))all_visible=all_visible&&value==2;
    check(all_visible,"developer reveal covers all locations including oceans");
    check(sim.request({{"command","save"}}).at("state").at("intelligence")==memory,"reveal does not mutate real exploration or memory");
    sim.request({{"command","developer_option"},{"option","reveal_map"},{"enabled",false}});
    check(sim.request({{"command","snapshot"}}).at("visibility")==normal.at("visibility"),"disabling reveal restores fog and TI exactly");
    auto world=sim.request({{"command","save"}}).at("state");
    auto plan=wc::military_war_preview(world,"JASH","JHOS","no_cb");
    check(plan.at("valid"),"peace fixture has valid war");
    wc::military_declare_war(world,"JASH","JHOS","no_cb",plan.at("goal"),json::array());
    world["countries"]["JHOS"]["treasury"]=10000;
    auto offer=wc::peace_empty_offer("JASH","JHOS");offer["concessions"]["JHOS"]["gold"]=5000;
    auto load=rules();load["command"]="load";load["save"]={{"format","world-conquest-godot-1"},{"state",world}};
    check(sim.request(load).at("ok"),"fixture loads");
    check(!sim.request({{"command","peace_preview"},{"offer",offer}}).at("accepted"),"normal AI rejects excessive valid demand");
    sim.request({{"command","developer_option"},{"option","accept_player_peace"},{"enabled",true}});
    check(sim.request({{"command","peace_preview"},{"offer",offer}}).at("accepted"),"testing option forces valid AI peace acceptance");
    auto invalid=offer;invalid["concessions"]["JHOS"]["gold"]=50000;
    check(!sim.request({{"command","peace_commit"},{"offer",invalid}}).at("ok"),"testing option does not bypass affordability");
    auto saved=sim.request({{"command","save"}});load["save"]=saved;
    check(sim.request(load).at("developer").at("accept_player_peace"),"testing options survive save/load");
    const auto before_invalid=sim.request({{"command","save"}});
    auto invalid_save=load;invalid_save["save"]["state"]["developer"]["reveal_map"]="yes";
    check(!sim.request(invalid_save).at("ok"),"malformed saved developer settings rejected");
    check(sim.request({{"command","save"}})==before_invalid,"invalid settings load leaves campaign unchanged");
    wc::Simulation white;white.request(load);
    const auto white_result=white.request({{"command","white_peace"},{"country","JHOS"}});
    check(white_result.value("ok",false)&&white_result.at("preview").at("force_accept"),"white peace shares testing acceptance override");
    check(sim.request({{"command","peace_commit"},{"offer",offer}}).at("ok"),"valid forced peace commits");
    auto grouped=world;
    const auto cap=wc::military_detail::capital(grouped,"JASH");
    const auto first=wc::military_detail::create(grouped,"JASH",cap,"infantry");
    const auto second=wc::military_detail::create(grouped,"JASH",cap,"infantry");
    std::string destination;
    for(const auto& item:grouped["provinces"].items())if(item.key()!=cap&&item.value().value("owner",std::string{})=="JASH") {
        auto probe=grouped;if(wc::military_order_move(probe,"JASH",first,item.key()).value("ok",false)){destination=item.key();break;}
    }
    check(!destination.empty(),"group fixture has valid destination");
    load["save"]={{"format","world-conquest-godot-1"},{"state",grouped}};sim.request(load);
    check(sim.request({{"command","army_group"},{"action","move"},{"armies",{first,second}},{"province",destination}}).at("ok"),"selected armies receive one group movement order");
    auto moving=sim.request({{"command","save"}}).at("state");
    check(moving["military"]["armies"][first]["status"]=="moving"&&moving["military"]["armies"][second]["status"]=="moving","both selected armies move");
    check(sim.request({{"command","army_group"},{"action","stop"},{"armies",{first,second}}}).at("ok"),"early group movement can stop");
    const auto locked=std::max(first,second);
    moving["military"]["armies"][locked]["movement"]["departure_day"]=-1;
    moving["military"]["armies"][locked]["movement"]["arrival_day"]=2;
    load["save"]={{"format","world-conquest-godot-1"},{"state",moving}};sim.request(load);
    const auto before=sim.request({{"command","save"}}).at("state").at("military").at("armies");
    check(!sim.request({{"command","army_group"},{"action","stop"},{"armies",{first,second}}}).at("ok"),"locked member rejects group stop");
    check(sim.request({{"command","save"}}).at("state").at("military").at("armies")==before,"failed group order rolls back every member");
    check(!sim.request({{"command","army_group"},{"action","move"},{"armies",{first,first}},{"province",destination}}).at("ok"),"duplicate group members rejected");
    const auto declarations=sim.request({{"command","developer_neighbour_wars"}});
    check(declarations.at("ok")&&declarations.at("declared").get<int>()>0,"neighbour-war testing command starts wars");
    const auto again=sim.request({{"command","developer_neighbour_wars"}});
    check(again.at("declared")==0,"neighbour-war action does not duplicate active wars");
    check(sim.request(input).at("developer").empty(),"new campaigns clear testing options");
    auto bad=input;bad["difficulty"]="Unknown";check(!sim.request(bad).at("ok"),"invalid difficulty rejected");
    std::cout<<"PASS "<<checks<<" focused native v239 checks\n";return 0;
}catch(const std::exception& e){std::cerr<<"FAIL "<<e.what()<<" after "<<checks<<" checks\n";return 1;}
