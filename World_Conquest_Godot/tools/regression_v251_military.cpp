#include "native_test_support.hpp"
using namespace wc::military_detail;

void war_pair(json& w,const std::string& a,const std::string& b){
 w["military"]["relations"][pair(a,b)]["status"]="war";
 w["military"]["wars"][pair(a,b)]={{"a",std::min(a,b)},{"b",std::max(a,b)},{"active",true}};
}
void capture(json& w,const std::string& p,const std::string& tag){
 w["military"]["armies"]=json::object();w["military"]["sieges"]=json::object();w["provinces"][p]["buildings"]["Fort"]=0;
 const auto army=create(w,tag,p,"infantry",3);
 for(int i=1;i<=3;++i){w["military"]["current_day"]=i;occupations(w,p,{army});}
}
json load(wc::Simulation& sim,const json& cfg,const json& state){
 auto in=cfg;in["command"]="load";in["save"]={{"format","world-conquest-godot-1"},{"state",state}};return sim.request(in);
}
int main()try{
 auto cfg=rules();cfg["command"]="start";wc::Simulation sim;check(sim.request(cfg).at("ok"),"campaign starts");const auto initial=sim.request({{"command","save"}})["state"];
 const auto home=capital(initial,"JASH"),enemy_home=capital(initial,"JHOS"),ally_home=capital(initial,"JTAK");
 auto fixture=initial;fixture["provinces"][home]["controller"]="JHOS";fixture["provinces"][home]["occupation_since"]=0;war_pair(fixture,"JASH","JHOS");war_pair(fixture,"JTAK","JHOS");
 fixture["military"]["relations"][pair("JASH","JTAK")]["status"]="alliance";
 auto allied=fixture;capture(allied,home,"JTAK");check(allied["provinces"][home]["owner"]=="JASH"&&allied["provinces"][home]["controller"]=="JASH","ally restores legal owner control");check(!allied["provinces"][home].contains("occupation_since"),"liberation clears occupation date");check(allied["military"]["sieges"].empty(),"liberation finishes siege");
 auto subject=fixture;subject["military"]["relations"][pair("JASH","JTAK")]["status"]="neutral";subject["nation"]["subjects"]["JTAK"]={{"overlord","JASH"},{"kind","vassal"}};capture(subject,home,"JTAK");check(subject["provinces"][home]["controller"]=="JASH","military subject restores overlord control");
 auto called=fixture;called["military"]["relations"][pair("JASH","JTAK")]["status"]="neutral";called["military"]["wars"][pair("JTAK","JHOS")]["declaration_id"]="coalition";called["military"]["declarations"]["coalition"]={{"attackers",json::array({"JASH","JTAK"})},{"defenders",json::array({"JHOS"})}};capture(called,home,"JTAK");check(called["provinces"][home]["controller"]=="JASH","called co-belligerent restores same war side");
 auto separate=fixture;separate["military"]["relations"][pair("JASH","JTAK")]["status"]="neutral";capture(separate,home,"JTAK");check(separate["provinces"][home]["controller"]=="JTAK","unrelated third party still occupies");
 auto hostile=fixture;war_pair(hostile,"JASH","JTAK");capture(hostile,home,"JTAK");check(hostile["provinces"][home]["controller"]=="JTAK","enemy does not liberate for legal owner");

 auto w=initial;w["countries"]["JHOS"]["treasury"]=10000.;w["provinces"][enemy_home]["unrest"]=30.;
 check(wc::actors::start(w,"JHOS","market_attraction",enemy_home).at("ok"),"merchant deployed through normal action");
 check(wc::actors::start(w,"JHOS","lower_unrest",enemy_home).at("ok"),"priest deployed through normal action");
 w["provinces"][home]["claims"]["JHOS"]={{"quality",1},{"expires_day",1000}};
 check(wc::actors::start(w,"JHOS","improve_claim",home).at("ok"),"adventurer deployed through normal action");
 const auto advisor=w["countries"]["JHOS"]["employed_advisors"][0].get<std::string>();w["provinces"][ally_home]["claims"].erase("JHOS");w["provinces"][ally_home]["cores"].erase("JHOS");
 check(wc::nation_start_project(w,cfg["nation_rules"],"JHOS",ally_home,"claim",1,advisor).at("ok"),"advisor deployed through normal action");
 check(wc::nation_hire_general(w,cfg["nation_rules"],"JHOS",1,json::array({1,1,1,1})).at("ok"),"general hired");const auto general=w["nation"]["leaders"].begin().key();
 std::string enemy_army;for(const auto& a:w["military"]["armies"].items())if(str(a.value(),"owner")=="JHOS"){enemy_army=a.key();break;}
 check(wc::nation_assign_general(w,cfg["nation_rules"],"JHOS",enemy_army,general).at("ok"),"general assigned");
 w["military"]["armies"][enemy_army]["regiments"][0]["men"]=0;update(w["military"]["armies"][enemy_army]);
 check(wc::military_queue_recruit(w,"JHOS",enemy_home,"infantry",1).at("ok"),"recruitment queued");
 const auto detached=create(w,"JHOS",enemy_home,"infantry",1);w["military"]["garrisons"][enemy_home]={{"owner","JHOS"},{"regiments",w["military"]["armies"][detached]["regiments"]}};w["military"]["armies"][detached]["regiments"]=json::array();update(w["military"]["armies"][detached]);
 check(wc::military_declare_war(w,"JASH","JHOS","no_cb",json(),json::array()).at("ok"),"annexation war declared");
 dispatch(w,w["military"]["armies"][enemy_army],enemy_home,home,json::array(),true);
 const auto historic=create(w,"JHOS",enemy_home,"infantry",0);w["military"]["armies"][historic]["disband_reason"]="battle_destroyed";const auto historical_army=w["military"]["armies"][historic];
 auto offer=wc::peace_empty_offer("JASH","JHOS");for(auto& p:w["provinces"].items())if(str(p.value(),"owner")=="JHOS"){p.value()["controller"]="JASH";offer["concessions"]["JHOS"]["provinces"].push_back(p.key());}
 auto occupied=w;wc::military_cleanup_inactive_countries(occupied);check(live(occupied["military"]["armies"][enemy_army])&&occupied["actors"]["tasks"].size()==3,"total occupation does not eliminate armies or agents");
 auto invalid=offer;invalid["concessions"]["JHOS"]["gold"]=1000000;auto before=w;check(!wc::peace_commit(w,invalid,0,false,true).at("ok")&&w==before,"rejected settlement leaves deployments unchanged");
 w["developer"]["accept_player_peace"]=true;check(load(sim,cfg,w).at("ok"),"occupied campaign loads with deployments");
 const auto committed=sim.request({{"command","peace_commit"},{"offer",offer}});if(!committed.at("ok"))std::cerr<<committed.dump()<<'\n';check(committed.at("ok"),"normal campaign peace commits annexation");auto after=sim.request({{"command","save"}})["state"];
 for(const auto& a:after["military"]["armies"])if(str(a,"owner")=="JHOS")check(!live(a)&&men(a)==0&&!a.contains("movement"),"annexed army disbanded, history retained");
 check(after["actors"]["tasks"].empty(),"merchant priest and adventurer deployments removed immediately");check(after["nation"]["projects"].empty()&&!after["people"]["records"][advisor].contains("advisor_task"),"advisor project and reservation cleared");
 check(after["nation"]["leaders"][general]["retired"]&&after["nation"]["assignments"].empty(),"generals retired and detached");check(after["military"]["garrisons"].empty()&&after["countries"]["JHOS"]["recruitment_queue"].empty(),"garrison and unfinished recruits removed");
 check(after["countries"]["JHOS"]["monthly_army_upkeep"]==0&&after["countries"]["JHOS"]["agent_summary"]["merchant"]["available"]==0,"eliminated country has no upkeep or available deployments");
 check(after["people"]["records"].contains(advisor)&&wc::people::alive(after["people"]["records"][advisor]),"historical court identities survive annexation");
 check(after["military"]["armies"][historic]==historical_army,"previous disband reason and historical army record retained");
 bool elimination_logged=false;for(const auto& message:after["log"])elimination_logged|=message.get<std::string>().find("has been eliminated!")!=std::string::npos;check(elimination_logged,"normal peace immediately logs country elimination");
 const auto view=wc::intelligence_view(after,"JASH");bool ghost=false;for(const auto& a:view["armies"])ghost|=str(a,"owner")=="JHOS";check(!ghost,"annexed units absent from map view immediately");
 auto repeated=after;wc::military_cleanup_inactive_countries(repeated);check(repeated==after,"elimination cleanup is idempotent");check(load(sim,cfg,after).at("ok"),"cleaned campaign saves and reloads");
 auto legacy=w;for(auto& p:legacy["provinces"])if(str(p,"owner")=="JHOS"){p["owner"]="JASH";p["controller"]="JASH";wc::refresh_social_status(p);}
 check(load(sim,cfg,legacy).at("ok"),"legacy landless deployments load with automatic repair");auto repaired=sim.request({{"command","save"}})["state"];check(repaired["actors"]["tasks"].empty()&&!live(repaired["military"]["armies"][enemy_army]),"legacy ghosts removed before they can act");
 auto unrelated=initial;std::string neutral_province;for(const auto& p:unrelated["provinces"].items())if(str(p.value(),"owner")=="Neutral"&&land(p.value())){neutral_province=p.key();break;}
 const auto rebel=create(unrelated,"Neutral",neutral_province.empty()?home:neutral_province,"infantry",3);const auto neutral_army=unrelated["military"]["armies"][rebel];wc::military_cleanup_inactive_countries(unrelated);check(unrelated["military"]["armies"][rebel]==neutral_army,"Neutral rebel armies are exempt");
 unrelated["countries"]["DORM"]={{"name","Dormant formable"},{"treasury",50}};const auto dormant=unrelated["countries"]["DORM"];wc::military_cleanup_inactive_countries(unrelated);check(unrelated["countries"]["DORM"]==dormant,"never-active formable country is untouched");
 auto restricted=initial;for(auto& p:restricted["provinces"].items())if(str(p.value(),"owner")=="JHOS"&&p.key()!=enemy_home)p.value()["owner"]="JASH";
 restricted["provinces"][enemy_home]["impassable"]=true;restricted["provinces"][enemy_home]["uninhabited"]=true;wc::military_cleanup_inactive_countries(restricted);bool surviving_army=false;for(const auto& a:restricted["military"]["armies"])surviving_army|=str(a,"owner")=="JHOS"&&live(a);check(surviving_army,"habitable legal ownership uses same survival criterion as victory");

 // A last-province secession exercises the normal daily loss detector, without
 // an extra daily world scan or a peace action doing the cleanup for it.
 auto secession=w;
 for(auto& p:secession["provinces"].items())if(str(p.value(),"owner")=="JHOS"&&p.key()!=enemy_home){p.value()["owner"]="JASH";p.value()["controller"]="JASH";wc::refresh_social_status(p.value());}
 secession["provinces"][enemy_home]["controller"]="Neutral";
 land_army(secession,secession["military"]["armies"][enemy_army],ally_home);
 const auto rebels=create(secession,"Neutral",enemy_home,"infantry",6);
 secession["nation"]["rebellions"][enemy_home]={{"owner","JHOS"},{"army_id",rebels},{"start_day",1},{"occupation_since",1}};
 auto secession_cfg=cfg;secession_cfg["nation_rules"]["rebellion_secession_days"]=1;
 check(load(sim,secession_cfg,secession).at("ok"),"last-province rebellion campaign loads");
 check(sim.request({{"command","advance"},{"days",1}}).at("ok"),"normal daily advance resolves secession");
 auto seceded=sim.request({{"command","save"}})["state"];
 check(seceded["provinces"][enemy_home]["owner"]=="Neutral","rebellion removes last legal province");
 check(!live(seceded["military"]["armies"][enemy_army])&&seceded["actors"]["tasks"].empty(),"daily elimination clears remote armies and deployed agents");

 for(const bool defeat:{false,true}){
  auto ending=initial;const std::string survivor=defeat?"JHOS":"JASH";const std::string loser=defeat?"JASH":"JHOS";const std::string last=defeat?home:enemy_home;
  for(auto& p:ending["provinces"].items())if(str(p.value(),"owner")!="Neutral"){
   p.value()["owner"]=p.key()==last?loser:survivor;p.value()["controller"]=survivor;wc::refresh_social_status(p.value());
  }
  war_pair(ending,"JASH","JHOS");ending["developer"]["accept_player_peace"]=true;
  check(load(sim,cfg,ending).at("ok"),"end-of-campaign peace fixture loads");
  auto last_offer=wc::peace_empty_offer("JASH","JHOS");last_offer["concessions"][loser]["provinces"].push_back(last);
  check(sim.request({{"command","peace_commit"},{"offer",last_offer}}).at("ok"),"last-province peace commits through normal action");
  const auto ended=sim.request({{"command","save"}})["state"];const std::string description=defeat?"You have been defeated!":"You conquered the entire world!";
  bool logged=false;for(const auto& message:ended["log"])logged|=message==description;
  check(ended["game_over"]==true&&logged,"peace immediately records normal victory or defeat");
  bool notice=false;for(const auto& event:ended["events"]["pending"])notice|=event.value("heading",std::string{})==(defeat?"Game Over":"Victory!");
  check(notice,"peace retains normal campaign-end notice");
 }
 std::cout<<"PASS "<<checks<<" focused allied liberation and elimination checks\n";return 0;
}catch(const std::exception& e){std::cerr<<"FAIL after "<<checks<<": "<<e.what()<<'\n';return 1;}
