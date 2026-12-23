#include "native_test_support.hpp"
namespace s=wc::systems;
int main()try{
 auto in=rules();in["command"]="start";in["map"]=read("data/scenarios/japan_1400/campaign_frontier.json");in["country"]="XURI";wc::Simulation sim;auto out=sim.request(in);if(!out.value("ok",false))throw std::runtime_error(out.dump());check(true,"Three Guards start");auto w=sim.request({{"command","save"}})["state"];
 check(w.value("terra_incognita",false),"TI enabled");const auto& chart=w["intelligence"]["observers"]["XURI"];check(chart["known"].size()<w["provinces"].size(),"Not a globally explored starting map");
 const auto cap=s::text(w["countries"]["XURI"],"capital"),home=s::text(w["provinces"][cap],"region");auto known=wc::intelligence_detail::strings(chart["known"]);bool all=true;for(const auto& [id,p]:w["provinces"].items())if(s::text(p,"region")==home&&!wc::intelligence_detail::ocean(p)&&!known.count(id))all=false;check(all,"Starting capital Region explored");
 const auto& c=w["countries"]["JASH"];check(c["reforms"]["1"]=="japanese_clans","Japanese clan reform preselected");check(wc::jp_service::court_member(w,"JASH"),"Japanese clan participates in court");check(!wc::jp_service::court_member(w,"JMNG"),"Chinese emperor not a Japanese court member");
 auto test=w;test["countries"]["JMNG"]["treasury"]=1000;test["countries"]["JMNG"]["prestige"]=100;test["countries"]["JMNG"]["reforms"].erase("1");
 check(wc::country_reform_block(test,"JMNG",1,"japanese_clans").find("primary culture")!=std::string::npos,"Clan reform culture gate");test["countries"]["JMNG"]["primary_culture"]="Japanese";check(wc::country_reform_block(test,"JMNG",1,"japanese_clans").find("capital")!=std::string::npos,"Clan reform capital gate");
 test["countries"]["JASH"]["reforms"]["1"]="free_charters";check(!wc::jp_service::court_member(test,"JASH"),"Removing reform ends court membership");
 auto old=test;old.erase("japanese_clans_model");wc::country_initialize(old,in["country_rules"]);check(old["countries"]["JASH"]["reforms"]["1"]=="free_charters","Existing deliberate reform retained during upgrade");
 for(const auto& id:{"form_ryukyu","form_philippines"}){
  auto formed=w;const auto& spec=in["country_rules"]["decisions"][id];std::string ruler="JCHZ",capital;
  for(auto& [pid,p]:formed["provinces"].items())if(s::text(p,"region")==s::text(spec,"formation_region")&&wc::military_detail::national_land(p)){p["owner"]=ruler;p["controller"]=ruler;if(capital.empty())capital=pid;}
  check(!capital.empty(),"Formable target Region exists");auto& fc=formed["countries"][ruler];fc["capital"]=capital;fc["treasury"]=1000.;fc["prestige"]=100.;fc["governed_territories"]=100;fc["corruption"]=0.;fc["inflation"]=0.;formed["nation"]["subjects"].erase(ruler);
  check(wc::actors::decision(formed,in["content_rules"],ruler,id).value("ok",false),"Regional formation commits");check(fc["short_name"]==spec["formed_name"]&&fc["formed_nation"]==spec["formed_tag"],"Formation identity updates without changing IDs");
  check(!wc::actors::decision_block(formed,ruler,id).empty(),"Formation cannot repeat");
  formed["countries"][ruler]["capital"]=cap;check(!wc::actors::decision_block(formed,ruler,id).empty(),"Wrong capital blocks formation");
 }
 std::cout<<"v278 native: "<<checks<<" checks passed\n";
}catch(const std::exception& e){std::cerr<<"FAIL "<<e.what()<<"\n";return 1;}
