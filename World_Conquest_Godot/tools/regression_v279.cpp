#include "native_test_support.hpp"
int main()try{
 auto in=rules();in["command"]="start";in["map"]=read("data/scenarios/japan_1400/campaign_frontier.json");in["country"]="JASH";
 wc::Simulation sim;auto out=sim.request(in);check(out.value("ok",false),"Expanded start");auto w=sim.request({{"command","save"}})["state"];
 check(w["starting_chart_groups"].contains("JASH"),"Court member gets shared starting charts");check(w["starting_chart_groups"].contains("JMNG"),"Mandate emperor gets shared chart");
 check(wc::diplomatic_knows(w,"JASH","JMNG")&&wc::diplomatic_knows(w,"JMNG","JASH"),"Institutions know one another");
 check(wc::diplomatic_knows(w,"JASH","JJOS")&&wc::diplomatic_knows(w,"JMNG","JJOS"),"Korea revealed to both institutions");
 auto visible=wc::intelligence_detail::strings(w["intelligence"]["observers"]["JASH"]["visible"]);auto known=wc::intelligence_detail::strings(w["intelligence"]["observers"]["JASH"]["known"]);
 check(known.size()>visible.size(),"Shared discovery does not share live FOW");
 auto saved=w;wc::intelligence_update(saved);check(saved["starting_shared_charts"]==w["starting_shared_charts"],"Daily update never expands starting institution chart");
 auto test=w;test["terra_incognita"]=true;test.erase("starting_chart_groups");test.erase("starting_shared_charts");test["intelligence"]["observers"]["JASH"]={{"initialized",true},{"known",json::array()}};
 // Choose a foreign realm with no common border to this observer.
 std::string target="JJOS";check(!wc::diplomatic_knows(test,"JASH",target),"Undiscovered realm blocked");
 check(!wc::military_treaty(test,"JASH",target,"alliance").value("ok",false),"Treaty mutation enforces discovery");
 check(!wc::military_war_preview(test,"JASH",target).value("valid",false),"War preview enforces discovery");
 check(!wc::actors::block(test,"JASH","build_spy_network",target).empty(),"Agent diplomacy enforces discovery");
 check(!wc::nation_subject_eligibility(test,"JASH",target,"vassal",1).value("ok",false),"Subject offers enforce discovery");
 std::string province;for(const auto& [id,p]:test["provinces"].items())if(p.value("owner","")==target&&id!=test["countries"][target]["capital"].get<std::string>()){province=id;break;}
 check(!province.empty(),"Noncapital contact fixture");test["intelligence"]["observers"]["JASH"]["known"]=json::array({province});
 check(wc::diplomatic_knows(test,"JASH",target),"One noncapital discovered province suffices");
 check(wc::military_detail::clan_treaty_preview(test,"JASH",target,"alliance").value("reason","")!=wc::unknown_diplomatic_target,"Treaty no longer blocked by unknown capital");
 check(wc::actors::block(test,"JASH","build_spy_network",target)!=wc::unknown_diplomatic_target,"Spy network does not require capital discovery");
 auto met=w;met["intelligence"]["observers"].erase("XURI");wc::diplomatic_encounter(met,"XURI","JASH");
 wc::validate_intelligence_state(met);check(true,"New diplomatic contact passes strict save validation");
 const auto& contact=met["intelligence"]["observers"]["XURI"];check(contact["initialized"]==false,"Contact preserves deferred initial Region discovery");
 check(contact["visible"].empty(),"Contact does not reveal armies");check(wc::diplomatic_knows(met,"XURI","JASH"),"War participants know the contacted realm");
 const auto first_contact=contact;wc::diplomatic_encounter(met,"XURI","JASH");check(first_contact==met["intelligence"]["observers"]["XURI"],"Repeated contact does not duplicate knowledge or revisions");
 std::cout<<"v279 native: "<<checks<<" checks passed\n";
}catch(const std::exception& e){std::cerr<<"FAIL "<<e.what()<<"\n";return 1;}
