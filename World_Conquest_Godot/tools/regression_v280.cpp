#include "native_test_support.hpp"
#include <chrono>
int main()try{
 auto in=rules();in["command"]="start";in["map"]=read("data/scenarios/japan_1400/campaign_frontier.json");in["event_rules"]=read("data/events/events.json");
 wc::Simulation sim;check(sim.request(in).value("ok",false),"Expanded campaign starts");auto w=sim.request({{"command","save"}})["state"];
 const std::string tag="JASH";const auto nr=in["nation_rules"];auto& c=w["countries"][tag];c["treasury"]=500.;c["prestige"]=80.;
 const auto ruler=c["household_people"]["ruler"].get<std::string>();w["people"]["records"][ruler]["legitimacy"]=70.;
 auto original=w;
 auto view=wc::estate_quests::view(w,nr,in["event_rules"],tag);
 check(w==original,"Quest view is read only, including RNG and finances");check(!view["secret_objective"].empty(),"Existing secret objective is exposed");
 check(!view["offers"].empty(),"Eligible estates provide requests");check(view==wc::estate_quests::view(w,nr,in["event_rules"],tag),"Reopening never rerolls offers");
 json privilege,development,conquest;
 for(const auto& q:view["offers"]){if(q["type"]=="privilege"&&privilege.is_null())privilege=q;if(q["type"]=="development"&&development.is_null())development=q;if(q["type"]=="conquest"&&conquest.is_null())conquest=q;}
 check(!privilege.is_null()&&!development.is_null()&&!conquest.is_null(),"Privilege, development and known-border conquest requests available");
 auto failed=wc::estate_quests::accept(w,nr,tag,"forged");check(!failed["ok"]&&w==original,"Forged/stale choice does not charge or mutate");
 const auto key=privilege["estate"].get<std::string>();const auto colon=key.find(':');const auto group=key.substr(0,colon),name=key.substr(colon+1);c[group][name]["loyalty"]=40.;
 const double cost=wc::state_finance::price(w,tag,25),prestige=wc::state_finance::power(w,tag,5);
 check(wc::estate_quests::accept(w,nr,tag,privilege["id"]).value("ok",false),"Diet accepts a current request");
 check(c["treasury"]==500.-cost&&c["prestige"]==80.-prestige&&c[group][name]["loyalty"]==40.,"Diet charges once and grants no free loyalty");
 auto after=w;check(!wc::estate_quests::accept(w,nr,tag,privilege["id"])["ok"]&&w==after,"Duplicate acceptance blocked");
 wc::estate_quests::validate(w);check(true,"Active quest passes strict validation");
 check(wc::nation_toggle_privilege_ready(w,nr,tag,name,privilege["target"])["ok"],"Shared privilege action fulfils request");
 const double pre=wc::systems::num(c,"treasury"),loyalty=wc::systems::num(c[group][name],"loyalty");wc::estate_quests::advance(w);
 check(wc::estate_quests::active(w,tag).empty()&&c[group][name]["loyalty"]==loyalty+15.,"Completion grants exactly +15 quest loyalty");
 check(c["treasury"]==pre+privilege["reward"]["gold"].get<double>(),"Completion pays authored gold");
 after=w;wc::estate_quests::advance(w);check(w==after,"Rewards cannot repeat");
 check(w["estate_quests"]["history"][tag][0]["status"]=="completed","Completed request retained in quest history");
 check(!wc::estate_quests::block(w,tag).empty(),"Diet cooldown survives completion");
 wc::estate_quests::validate(w);check(true,"Completed quest passes validation");
 // Timed requests preserve their baseline and deadline through save serialization.
 w=original;check(wc::estate_quests::accept(w,nr,tag,development["id"])["ok"],"Development request accepted");
 auto roundtrip=json::parse(w.dump());wc::estate_quests::validate(roundtrip);check(roundtrip["estate_quests"]==w["estate_quests"],"Active quest serialization roundtrip exact");
 const auto target=development["target"].get<std::string>();const auto due=w["estate_quests"]["active"][tag]["deadline_day"].get<int>();
 w["day"]=due;w["provinces"][target]["development"]["Infrastructure"]=wc::systems::num(w["provinces"][target]["development"],"Infrastructure")+1;
 wc::estate_quests::advance(w);check(w["estate_quests"]["history"][tag][0]["status"]=="completed","Meeting target on the deadline succeeds");
 w=original;wc::estate_quests::accept(w,nr,tag,development["id"]);w["day"]=due+1;
 const auto dkey=development["estate"].get<std::string>();auto& estate=w["countries"][tag][dkey.substr(0,dkey.find(':'))][dkey.substr(dkey.find(':')+1)];estate["loyalty"]=40.;
 wc::estate_quests::advance(w);check(estate["loyalty"]==25.&&w["people"]["records"][ruler]["legitimacy"]==60.,"Expiry loses 15 loyalty and 10 ruler legitimacy");
 after=w;wc::estate_quests::advance(w);check(w==after,"Failure penalty cannot repeat");
 w=original;wc::estate_quests::accept(w,nr,tag,conquest["id"]);const auto enemy=conquest["target"].get<std::string>();w["provinces"][enemy]["controller"]=tag;
 check(wc::estate_quests::progress(w,tag,wc::estate_quests::active(w,tag))==0,"Occupation alone does not fulfil conquest");
 w["provinces"][enemy]["owner"]=tag;wc::estate_quests::advance(w);check(w["estate_quests"]["history"][tag][0]["status"]=="completed","Legal ownership fulfils conquest");
 w=original;const auto faith=original["countries"][tag].value("primary_religion",std::string("Shinto"));
 // Use real demographic shares; a task converts +20 percentage points.
 w["provinces"][target]["demographics"]["religions"]={{faith,30.},{"Test minority",70.}};
 json conversion;for(const auto& q:wc::estate_quests::offers(w,nr,tag))if(q["type"]=="conversion")conversion=q;
 check(!conversion.is_null(),"Minority-faith owned province provides conversion request");wc::estate_quests::accept(w,nr,tag,conversion["id"]);
 const auto conv=conversion["target"].get<std::string>();w["provinces"][conv]["demographics"]["religions"]={{faith,50.},{"Test minority",50.}};wc::estate_quests::advance(w);
 check(w["estate_quests"]["history"][tag][0]["status"]=="completed","Conversion uses actual population shares");
 auto invalid=w;invalid["estate_quests"]["history"][tag][0]["reward"]["gold"]=-10;bool rejected=false;try{wc::estate_quests::validate(invalid);}catch(...){rejected=true;}check(rejected,"Malformed reward rejected during load validation");
 // Native command integration, old saves, AI and authoritative Finance quotes.
 auto quote=sim.request({{"command","finance"},{"compact",true}})["finance"];
 check(quote["budget_lines"].size()==5,"All five budget lines returned");
 const auto& base=original["countries"][tag];const double count=quote["budget_provinces"];
 const double cultural=wc::state_finance::money(wc::state_finance::price(original,tag,wc::systems::num(base["budget"],"cultural",25)*count/250.));
 check(std::abs(quote["budget_lines"]["cultural"]["amount"].get<double>()-cultural)<.001,"Cultural amount matches ledger formula");
 check(quote["budget_lines"]["development"]["amount"]==0.,"Development correctly shows no direct gold expense");
 auto offer=sim.request({{"command","estate_quests"}})["offers"][0];check(sim.request({{"command","estate_action"},{"action","diet"},{"quest",offer["id"]}})["ok"],"Production command accepts quest");
 auto save=sim.request({{"command","save"}});auto load=in;load["command"]="load";load["save_json"]=save.dump();check(sim.request(load).value("ok",false),"Production save/load retains active quest");
 auto restored=sim.request({{"command","estate_quests"}});check(restored["active"]["id"]==offer["id"],"Reload preserves chosen quest and cooldown");
 save["state"].erase("estate_quests");load["save_json"]=save.dump();check(sim.request(load).value("ok",false),"Pre-quest saves remain accepted without schema migration");
 w=original;auto& ai=w["countries"]["JJOS"];ai["treasury"]=500.;ai["prestige"]=80.;wc::ProvinceIds ids;for(const auto& [id,p]:w["provinces"].items())if(p.value("owner","")=="JJOS"&&p.value("habitable",false))ids.push_back(id);
 wc::estate_quests::ai(w,nr,"JJOS",&ids);check(!wc::estate_quests::active(w,"JJOS").empty(),"AI accepts a feasible quest through shared checks");wc::estate_quests::advance(w);
 check(!wc::systems::obj(w["estate_quests"],"history").value("JJOS",json::array()).empty(),"AI fulfils privilege request through shared action");
 auto started=std::chrono::steady_clock::now();for(int i=0;i<1000;++i)wc::estate_quests::advance(w);auto micros=std::chrono::duration_cast<std::chrono::microseconds>(std::chrono::steady_clock::now()-started).count();
 std::cout<<"v280 native: "<<checks<<" checks passed; 1000 empty-active quest ticks "<<micros<<" us (isolated fixture, not whole-turn speed).\n";
}catch(const std::exception& e){std::cerr<<"FAIL "<<e.what()<<"\n";return 1;}
