#include "native_test_support.hpp"
int main() try {
    auto input=rules();input["command"]="start";wc::Simulation simulation;simulation.request(input);
    auto world=simulation.request({{"command","save"}}).at("state");
    const std::string a="JASH",b="JUES",c="JTAK",d="JAIN";
    auto fixture=world;fixture["military"]["relations"]=json::object();fixture["military"]["wars"]=json::object();fixture["military"]["declarations"]=json::object();
    fixture["nation"]["subjects"]=json::object();fixture["military"]["subjects"]=json::object();
    for(const auto& tag:{a,b,c,d}){fixture["countries"][tag].erase("overlord");fixture["countries"][tag].erase("subject_kind");}
    fixture["nation"]["subjects"][c]={{"kind","vassal"},{"overlord",a}};
    auto set_war=[&](json& w,const std::string& x,const std::string& y,const std::string& id){auto key=wc::military_detail::pair(x,y);w["military"]["relations"][key]["status"]="war";w["military"]["wars"][key]={{"a",std::min(x,y)},{"b",std::max(x,y)},{"active",true},{"declaration_id",id},{"casualties",{{x,0},{y,0}}}};};
    set_war(fixture,a,b,"");set_war(fixture,c,b,"");set_war(fixture,a,d,"unrelated");
    auto ended=wc::peace_detail::ended_pairs(fixture,a,b);
    check(ended.size()==2&&ended.count(wc::military_detail::pair(c,b)),"no-declaration settlement closes participant wars");
    auto direct=fixture;check(wc::military_make_peace(direct,a,b).at("ok"),"native white peace succeeds");
    check(!wc::military_detail::war(direct,c,b)&&wc::military_detail::war(direct,a,d),"white peace preserves unrelated wars");
    fixture["military"]["declarations"]["primary"]={{"attacker",a},{"defender",b},{"target",b},{"attackers",{a}},{"defenders",{b}}};
    set_war(fixture,a,b,"primary");set_war(fixture,c,b,"separate");
    ended=wc::peace_detail::ended_pairs(fixture,a,b);
    check(ended.size()==1&&ended.count(wc::military_detail::pair(a,b)),"declaration settlement never consumes a separate subject war");
    direct=fixture;wc::military_make_peace(direct,a,b);
    check(wc::military_detail::war(direct,c,b),"native peace declaration branch preserves separate subject war");

    auto war_world=world;war_world["military"]["relations"]=json::object();war_world["military"]["wars"]=json::object();war_world["nation"]["subjects"]=json::object();war_world["military"]["subjects"]=json::object();
    for(auto& country:war_world["countries"]){country.erase("overlord");country.erase("subject_kind");}
    war_world["events"]["pending"]=json::array();
    war_world["military"]["relations"][wc::military_detail::pair(a,c)]["status"]="alliance";
    const auto before=war_world;
    auto plan=wc::military_war_preview(war_world,a,b,"no_cb",json(),json::array());
    check(plan.at("valid")&&war_world==before,"war preview is read only");
    check(plan["calls"].contains(c)&&plan["calls"][c]=="","callable ally is previewed");
    auto called=wc::military_war_preview(war_world,a,b,"no_cb",json(),json::array({c}));
    check(called.at("valid")&&called["attackers"].size()>plan["attackers"].size(),"selected allies alter declaration sides");
    auto declaration=wc::military_declare_war(war_world,b,a,"no_cb",json(),json::array());
    check(declaration.at("ok")&&!war_world["events"]["pending"].empty(),"incoming war queues a player modal");
    const auto pending=war_world["events"]["pending"].size();wc::military_declare_war(war_world,b,a,"no_cb");
    check(war_world["events"]["pending"].size()==pending,"duplicate declaration does not duplicate modal");
    auto banners=wc::war_banners(war_world,a);check(banners.size()==1&&banners[0]["enemy"]==b,"one enemy banner per declaration");
    auto id=banners[0]["id"].get<std::string>();auto report=wc::war_report(war_world,a,id);
    check(report.at("ok")&&report["participants"][a]["men"].is_number()&&report["participants"][b]["men"].is_null(),"war summary knows player data and hides enemy personnel");
    check(!wc::war_report(war_world,d,id).at("ok"),"outsiders cannot inspect unrelated wars");
    set_war(war_world,c,a,id);set_war(war_world,d,a,id);
    const auto apportioned=wc::military_detail::record_casualties(war_world,a,{{b,1},{c,1},{d,1}},10,3);
    check(apportioned[id][a]==10,"fractional damage shares conserve actual casualties");
    report=wc::war_report(war_world,a,id);check(report["participants"][a]["casualties"]==10,"war report sums pair casualty records once");
    war_world["military"]["wars"][wc::military_detail::pair(a,b)].erase("casualties");
    check(wc::war_report(war_world,a,id)["participants"][b]["casualties"].is_null(),"old missing casualty history stays unknown");

    const auto cap=world["countries"][a]["capital"].get<std::string>();
    auto tactical=world;tactical["military"]["armies"]=json::object();tactical["military"]["battles"]=json::object();tactical["military"]["sieges"]=json::object();
    tactical["provinces"][cap]["buildings"]["Fort"]=1;
    const auto hidden=world["countries"][b]["capital"].get<std::string>();tactical["provinces"][hidden]["buildings"]["Fort"]=1;
    tactical["intelligence"]["observers"][a]["visible"]=json::array({cap});
    tactical["military"]["battles"][cap]={{"status","active"}};tactical["military"]["battles"][hidden]={{"status","active"}};
    tactical["military"]["sieges"][cap]={{"status","active"},{"progress",50}};
    json observed={{"armies",json::array({{{"province",cap},{"owner",b}},{{"province",hidden},{"target",cap},{"owner",a}}})}};
    set_war(tactical,a,b,"tactical");auto markers=wc::tactical_markers(tactical,a,observed);std::set<std::string> roles;
    for(const auto& marker:markers){check(marker["province"]==cap,"tactical markers never expose hidden locations");roles.insert(marker["kind"]);}
    check(roles==std::set<std::string>{"fort","battle","siege","contact"},"all tactical marker roles are produced");
    auto combat=war_world;combat["military"]["armies"]=json::object();combat["military"]["battles"]=json::object();
    const auto own=wc::military_detail::create(combat,a,cap,"infantry",3),enemy=wc::military_detail::create(combat,b,cap,"infantry",3);
    wc::military_detail::fight(combat,cap,{own,enemy});
    const auto& contact=combat.at("military").at("battles").at(cap);
    check(contact.at("history").size()==1 && contact.at("phase")=="Fire" && contact.at("phase_day")==1 &&
          contact.at("defender_side")==0 && contact.at("defender_reduction")==.05,"Japan starts with a single defended Fire round");
    check(combat["log"].back().get<std::string>().find("Fire 1/3")!=std::string::npos,"daily battle report appears in game log");
    check(!wc::war_report(combat,a,id)["battles"].empty(),"war summary includes attributed battle rounds");
    auto private_state=world;private_state["provinces"][cap]["cores"].erase(a);private_state["provinces"][cap]["cores"].erase(b);private_state["provinces"][cap]["claims"].erase(b);
    private_state["countries"][b]["treasury"]=1000.;
    private_state["provinces"][cap]["claims"][d]={{"since_day",1},{"expires_day",1}};
    wc::nation_start_project(private_state,input["nation_rules"],a,cap,"core",1);wc::nation_start_project(private_state,input["nation_rules"],b,cap,"claim",1);
    auto load=input;load["command"]="load";load["save"]={{"format","world-conquest-godot-1"},{"state",private_state}};
    check(simulation.request(load).at("ok"),"project inspector fixture loads");
    auto inspection=simulation.request({{"command","inspect"},{"province",cap}});
    check(inspection["projects"].size()==1&&inspection["projects"][0]["owner"]==a,"inspector shows only the player's project progress");
    check(!inspection["province"]["claims"].contains(d),"expired claim flags are omitted from current province details");
    private_state["nation"]["leaders"]["foreign"]={{"owner",b},{"skills",{{"fire",6}}}};
    check(!wc::nation_summary(private_state,input["nation_rules"],a)["leaders"].contains("foreign"),"society never exposes foreign generals");
    const auto morale_army=wc::military_detail::create(private_state,a,cap,"infantry",2);
    for(auto& regiment:private_state["military"]["armies"][morale_army]["regiments"])regiment["morale"]=.25;
    const auto observed_morale=wc::intelligence_view(private_state,a);bool matched=false;
    for(const auto& army:observed_morale["armies"])if(army["id"]==morale_army)matched=army.value("morale",0.)==.25;
    check(matched,"friendly marker receives actual weighted regiment morale");
    auto generals=world;generals["countries"][a]["treasury"]=1000.;
    const auto first=wc::military_detail::create(generals,a,cap,"infantry"),second=wc::military_detail::create(generals,a,cap,"infantry");
    const auto hired=wc::nation_hire_general(generals,input["nation_rules"],a,1,json::array({1,1,1,1}));const auto leader=hired.at("general").get<std::string>();
    wc::nation_assign_general(generals,input["nation_rules"],a,first,leader);wc::nation_assign_general(generals,input["nation_rules"],a,second,leader);
    check(!generals["military"]["armies"][first].contains("general_id")&&generals["military"]["armies"][second]["general_id"]==leader,"moving a general clears the old army's roster label");
    generals["nation"]["leaders"][leader]["until_day"]=2;wc::nation_daily_ready(generals,input["nation_rules"],2);
    check(!generals["military"]["armies"][second].contains("general_id"),"retirement clears stale general roster labels");
    std::cout<<"PASS "<<checks<<" focused native v237 checks\n";return 0;
}catch(const std::exception& e){std::cerr<<"FAIL "<<e.what()<<" after "<<checks<<" checks\n";return 1;}
