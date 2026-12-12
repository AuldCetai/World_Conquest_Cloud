#include "native_test_support.hpp"
int main()try {
 auto cfg=rules();cfg["command"]="start";wc::Simulation sim;check(sim.request(cfg).at("ok"),"campaign starts");
 auto base=sim.request({{"command","save"}}).at("state");const auto& rules=cfg.at("nation_rules");
 const std::string player="JASH",foreign="JHOS";
 const auto home=base["countries"][player]["capital"].get<std::string>(),target=base["countries"][foreign]["capital"].get<std::string>();
 auto fresh=[&](){auto w=base;w["countries"][player]["treasury"]=10000.;w["nation"]["projects"]=json::object();w["provinces"][home]["cores"].erase(player);w["provinces"][target]["cores"].erase(player);w["provinces"][target]["claims"].erase(player);return w;};
 auto before=base;const auto inspected=sim.request({{"command","inspect"},{"province",home}});
 check(inspected.at("ok")&&inspected.at("project_actions").contains("core")&&inspected.at("project_actions").contains("claim"),"inspection exposes both authoritative action states");
 check(inspected["project_actions"]["core"]==wc::nation_project_availability(base,rules,player,home,"core",1),"inspection and command share core eligibility");
 auto neutral=fresh();neutral["provinces"][target]["owner"]="Neutral";neutral["provinces"][target]["controller"]="Neutral";before=neutral;
 const auto denied=wc::nation_start_project(neutral,rules,player,target,"core",1);
 check(!denied.at("ok")&&denied.at("message").get<std::string>().find("Neutral")!=std::string::npos,"neutral core rejected with a specific reason");
 check(neutral==before,"neutral rejection neither spends treasury nor creates a project");
 check(!wc::nation_start_project(neutral,rules,"Neutral",target,"core",1).at("ok"),"Neutral actor cannot core its own land");
 check(!wc::nation_start_project(neutral,rules,"MISSING",target,"claim",1).at("ok"),"unknown actor cannot start claims");
 check(wc::nation_start_project(neutral,rules,player,target,"claim",1,"").at("ok"),"existing neutral-land claim rule remains supported");
 neutral["nation"]["projects"]["claim:"+player+":"+target]["progress"]=89;
 wc::nation_daily_ready(neutral,rules,2);
 check(neutral["provinces"][target]["claims"].contains(player)&&!neutral["provinces"][target]["cores"].contains(player),"neutral claim completes without granting a core");
 auto core=fresh();check(wc::nation_start_project(core,rules,player,home,"core",1).at("ok"),"owned non-core land accepts coring");
 auto saved=core;check(!wc::nation_start_project(core,rules,player,home,"core",1).at("ok")&&core==saved,"duplicate coring is rejected without another payment");
 const auto core_key="core:"+player+":"+home;core["nation"]["projects"][core_key]["progress"]=179;core["provinces"][home]["controller"]=foreign;
 wc::nation_daily_ready(core,rules,2);check(core["nation"]["projects"][core_key]["progress"]==179,"occupation pauses an existing core project");
 core["provinces"][home]["controller"]=player;wc::nation_daily_ready(core,rules,3);
 check(core["provinces"][home]["cores"].contains(player)&&core["provinces"][home]["cores"][player]["expires_day"].is_null(),"control recovery permits permanent core completion");
 auto lost=saved;lost["provinces"][home]["owner"]="Neutral";lost["provinces"][home]["controller"]="Neutral";lost["nation"]["projects"][core_key]["progress"]=179;
 wc::nation_daily_ready(lost,rules,2);check(lost["nation"]["projects"].empty()&&!lost["provinces"][home]["cores"].contains(player),"ownership loss cancels a nearly complete core before completion");
 auto legacy=fresh();legacy["provinces"][target]["owner"]="Neutral";legacy["provinces"][target]["controller"]="Neutral";
 legacy["nation"]["projects"]["core:Neutral:"+target]={{"kind","core"},{"owner","Neutral"},{"province",target},{"progress",179},{"required_days",180}};
 wc::nation_daily_ready(legacy,rules,2);check(legacy["nation"]["projects"].empty()&&!legacy["provinces"][target]["cores"].contains("Neutral"),"legacy Neutral-actor core is cancelled before it can finish");
 for(const std::string alias:{"","Neutral","neutral","NEU","---"}) {
  auto w=fresh();w["provinces"][target]["owner"]=alias;w["provinces"][target]["controller"]=alias;
  auto result=wc::nation_project_availability(w,rules,player,target,"core",1);
  check(!result.at("ok")&&result.at("message").get<std::string>().find("Neutral")!=std::string::npos,"legacy neutral province marker has the same core rejection reason");
  w["countries"][alias]={{"treasury",10000.}};check(!wc::nation_start_project(w,rules,alias,target,"core",1).at("ok"),"legacy neutral actor marker cannot start a core");
  const auto key="core:"+alias+":"+target;w["nation"]["projects"][key]={{"kind","core"},{"owner",alias},{"province",target}};
  wc::nation_cancel_invalid_projects(w);check(!w["nation"]["projects"].contains(key),"legacy neutral actor projects are cancelled");
 }
 auto advisor_world=[&](){auto w=fresh();w["countries"][player]["employed_advisors"].push_back("TEST_DIP");w["people"]["records"]["TEST_DIP"]={{"alive",true},{"country",player},{"skills",{{"diplomatic",4}}}};return w;};
 const auto claim_key="claim:"+player+":"+target;
 auto claim=advisor_world();check(wc::nation_start_project(claim,rules,player,target,"claim",1,"TEST_DIP").at("ok"),"advisor claim starts");
 check(claim["people"]["records"]["TEST_DIP"]["advisor_task"]==claim_key,"claim reserves selected advisor");
 claim["nation"]["projects"][claim_key]["progress"]=claim["nation"]["projects"][claim_key]["required_days"].get<int>()-1;wc::nation_daily_ready(claim,rules,2);
 check(!claim["people"]["records"]["TEST_DIP"].contains("advisor_task"),"claim completion releases advisor immediately");
 claim["provinces"][target]["claims"].erase(player);check(wc::nation_start_project(claim,rules,player,target,"claim",2,"TEST_DIP").at("ok"),"same advisor can start a new claim without another day tick");
 claim["provinces"][target]["owner"]=player;wc::nation_cancel_invalid_projects(claim);
 check(claim["nation"]["projects"].empty()&&!claim["people"]["records"]["TEST_DIP"].contains("advisor_task"),"claim conquest cancellation releases advisor immediately");
 for(bool becomes_subject:{false,true}) {
  auto w=advisor_world();check(wc::nation_start_project(w,rules,player,target,"claim",1,"TEST_DIP").at("ok"),"relationship-change fixture claim starts");
  w["nation"]["subjects"][becomes_subject?player:foreign]={{"overlord",becomes_subject?foreign:player},{"kind","vassal"}};
  check(!wc::nation_project_availability(w,rules,player,target,"claim",1).at("ok"),"both subject relationships prohibit new claims");
  wc::nation_cancel_invalid_projects(w);
  check(w["nation"]["projects"].empty()&&!w["people"]["records"]["TEST_DIP"].contains("advisor_task"),"both subject relationships cancel ongoing claims and release advisors");
 }
 auto stale=advisor_world();wc::nation_start_project(stale,rules,player,target,"claim",1,"TEST_DIP");stale["people"]["records"]["TEST_DIP"]["advisor_task"]="another-project";stale["provinces"][target]["owner"]=player;wc::nation_cancel_invalid_projects(stale);
 check(stale["people"]["records"]["TEST_DIP"]["advisor_task"]=="another-project","cleanup does not erase a different advisor assignment");
 auto missing=fresh();missing["nation"]["projects"]["core:MISSING:"+home]={{"kind","core"},{"owner","MISSING"},{"province",home}};wc::nation_cancel_invalid_projects(missing);check(missing["nation"]["projects"].empty(),"missing actor legacy project cancels");
 auto invalid=fresh();invalid["provinces"][home]["habitable"]=false;check(!wc::nation_start_project(invalid,rules,player,home,"core",1).at("ok"),"uninhabitable land cannot be cored");
 auto poor=fresh();poor["countries"][player]["treasury"]=0.;check(!wc::nation_project_availability(poor,rules,player,home,"core",1).at("ok"),"UI eligibility includes current treasury");
 cfg["country"]="Neutral";check(!sim.request(cfg).at("ok"),"Neutral player cannot start a campaign");
 std::cout<<"PASS "<<checks<<" focused core/claim native checks\n";return 0;
}catch(const std::exception& e){std::cerr<<"FAIL after "<<checks<<": "<<e.what()<<'\n';return 1;}
