#include "native_test_support.hpp"
int main()try{
 auto input=rules();input["japan_history"]=read("data/events/japan_timeline.json");input["campaign_options"]={{"world_events","historical"},{"formables","plausible"}};input["command"]="start";
 wc::Simulation sim;auto reply=sim.request(input);check(reply.value("ok",false),"Historical campaign starts");auto w=sim.request({{"command","save"}})["state"];
 wc::japan_timeline::Catalog cat;cat.configure(input["japan_history"]);
 check(cat.view(w)["events"].size()==21,"21 ordered entries");check(w["japan_history"]["records"]["nanboku_aftermath"]["status"]=="occurred","Opening aftermath fires at start");
 const auto tag=std::string("JASH"),seat=w["countries"][tag]["capital"].get<std::string>();
 check(w["provinces"][seat]["history_production_multiplier"]==1.1,"Opening production bonus is real");
 auto once=w;cat.advance(w);check(w==once,"Same-day event pass is idempotent and consumes no RNG");
 auto random=w;random["campaign_options"]["world_events"]="random";random["japan_history"]["records"].erase("nanboku_aftermath");auto unchanged=random;cat.advance(random);check(random==unchanged,"Random mode never applies authored sequence");
 w["countries"][tag]["short_name"]="Test Realm";const auto ruler=w["countries"][tag]["household_people"]["ruler"].get<std::string>();w["people"]["records"][ruler]["name"]="Living Ruler";
 const auto context=wc::japan_timeline::labels(w,tag,wc::japan_timeline::actors(w),"");check(wc::japan_timeline::render("{nation} / {ruler}",context)=="Test Realm / Living Ruler","Live nation and character labels");
 auto outside=w;outside["provinces"][seat]["region"]="Philippines";check(!wc::japan_timeline::eligible(outside,tag),"Capital outside Japan is ineligible");
 auto opening=input["japan_history"];opening["events"]=json::array({input["japan_history"]["events"][0]});wc::japan_timeline::Catalog one;one.configure(opening);wc::japan_timeline::initialize(outside,true);outside["japan_history"]["records"].erase("nanboku_aftermath");outside["japan_history"].erase("checked");outside["countries"][tag].erase("history_modifiers");one.advance(outside);check(!outside["countries"][tag].contains("history_modifiers"),"Non-Japanese-capital country receives no event modifier");
 auto missed=w;missed.erase("japan_history");missed["date"]={{"year",1500},{"month",1},{"day",1}};wc::japan_timeline::initialize(missed,false);cat.advance(missed);check(missed["japan_history"]["records"]["onin_1467"]["status"]=="past_unplayed","Old saves do not backfill historical wars");
 w["date"]={{"year",1435},{"month",1},{"day",1}};w["day"]=12784;w["japan_history"].erase("checked");cat.advance(w);check(w["countries"][tag]["estates"]["nobility"]["embellishment"].get<double>()>=30,"Samurai embellishment rises20 points");check(w["provinces"][seat]["history_food_multiplier"].get<double>()<=.8,"Food-production malus applied");
 auto before=w;w["date"]={{"year",1439},{"month",1},{"day",1}};w["countries"][tag]["legitimacy"]=100;w["japan_history"].erase("checked");cat.advance(w);check(w["japan_history"]["records"]["kamakura_1439"]["status"]=="blocked","Conditional Kamakura waits for weak authority");
 w["date"]={{"year",1444},{"month",1},{"day",1}};w["japan_history"].erase("checked");cat.advance(w);check(w["japan_history"]["records"]["kamakura_1439"]["status"]=="expired","Conditional deadline is enforced");
 auto region=w;region["date"]={{"year",1485},{"month",1},{"day",1}};const auto site=wc::japan_timeline::locate(region,"yamashiro");check(!site.empty()&&site!=wc::jp_shogunate::kyoto,"Assembly uses neighboring district, not Kyoto itself");
 const auto old_count=region["provinces"].size(),people_count=region["people"]["records"].size();
 const auto newtag=wc::japan_timeline::new_realm(region,{{"tag","YMSR"},{"name","Yamashiro Republic"},{"government_type","republic"},{"governance","council_republic"},{"color","#6e9950"}},site);
 check(newtag=="YMSR"&&region["provinces"][site]["owner"]=="YMSR","Assembly creates independent republic on existing province");check(region["provinces"].size()==old_count,"No province IDs or geography added");check(region["countries"][newtag]["government_type"]=="republic","Government family correct");check(region["people"]["records"].size()>people_count,"New realm has a tracked live ruler");
 const auto& sham=region["countries"][newtag];check(sham["household_people"]["ruler"]!=region["countries"][tag]["household_people"]["ruler"],"Revolt does not clone another country's ruler");
 check(wc::japan_timeline::new_realm(region,{{"tag","YMSR"}},site).empty(),"Rebellion cannot spawn duplicate tag");
 auto load=input;load["command"]="load";load["save"]=sim.request({{"command","save"}});check(sim.request(load).value("ok",false),"Timeline receipts survive real save/load");
 check(sim.request({{"command","historical_timeline"}})["events"].size()==21,"Native Timeline endpoint exposes catalogue");

 auto all=sim.request({{"command","save"}})["state"];
 for(const auto& e:input["japan_history"]["events"]){const auto date=e["date"].get<std::string>();all["date"]={{"year",std::stoi(date.substr(0,4))},{"month",std::stoi(date.substr(5,2))},{"day",std::stoi(date.substr(8,2))}};all["day"]=int(all["day"])+365;cat.advance(all);check(all["japan_history"]["records"].contains(e["id"].get<std::string>()),"Every authored event has a persistent receipt");}
 check(all["countries"].contains("YMSR")&&all["countries"].contains("KAGI"),"Both rebel states actually created in chronological run");check(all["countries"]["KAGI"]["government_type"]=="theocracy","Kaga government family is theocracy");
 auto expired=all;expired["date"]={{"year",1603},{"month",3},{"day",25}};wc::japan_timeline::refresh(expired);check(!expired["provinces"][seat].contains("history_food_multiplier"),"Expired modifiers are removed, not reapplied");

 auto ending=input;ending["command"]="load";ending["save"]=sim.request({{"command","save"}});
 using namespace std::chrono;const auto first=sys_days{year{1400}/January/1},last=sys_days{year{1603}/March/23};ending["save"]["state"]["events"]["pending"]=json::array();ending["save"]["state"]["day"]=(last-first).count()+1;wc::hud_monthly::initialize(ending["save"]["state"],"load");
 auto near_end=sim.request(ending);if(!near_end.value("ok",false))std::cerr<<"Final-date fixture: "<<near_end.dump()<<"\n";check(near_end.value("ok",false),"Compatible save loads near final date");auto final=sim.request({{"command","advance"},{"days",1}});check(final["date"]["year"]==1603&&final["date"]["month"]==3&&final["date"]["day"]==24&&final["game_over"]==true,"Campaign ends exactly24March1603");

 auto dyn=input;dyn["command"]="load";dyn["save"]=sim.request({{"command","save"}});dyn["save"]["state"]=all;const auto event_day=sys_days{year{1603}/March/24};dyn["save"]["state"]["day"]=(event_day-first).count()+1;wc::hud_monthly::initialize(dyn["save"]["state"],"load");
 check(sim.request(dyn).value("ok",false),"Runtime rebellion tags survive save/load with unchanged province map");
 std::cout<<checks<<" v295 historical checks passed\n";return 0;
}catch(const std::exception& e){std::cerr<<"FAIL after "<<checks<<": "<<e.what()<<"\n";return 1;}
