// Standalone. Uses an in-memory campaign and isolated copies only.
#include "native_test_support.hpp"
namespace s=wc::settlers;
namespace r=wc::japan_roads;
namespace f=wc::frontier_settlement;
namespace a=wc::actors;
const std::string tag="XCHK",id="JPN-006634",home="JPN-006075",next_id="JPN-006344";
int failed=0;
void verify(bool ok,const char* name){
 ++checks;if(!ok){++failed;std::cout<<"FAIL "<<name<<"\n";}
}
std::string task(const json& w,const std::string& who=tag){
 for(const auto& [key,t]:s::obj(s::obj(w,"actors"),"tasks").items())if(s::text(t,"owner")==who&&s::text(t,"type")=="colonize")return key;
 return "";
}
void test_ai(json& w,const json& in){
 w["player_tag"]="JAIN";auto& ai=w["countries"][tag];ai["treasury"]=100.;
 auto& orders=w["actors"]["tasks"];const auto saved=orders;
 const auto known=s::quote(w,tag,id);
 verify(known.value("available",false),"AI realm has a legal affordable neighbor");
 const wc::ProvinceOwners holdings(w.at("provinces"));const wc::ContactScope scope(w,holdings.entries());
 w["day"]=14;
 a::ai(w,in.at("content_rules"),tag);
 std::cout<<"XCHK first review "<<task(w)<<" eligible "<<known.dump()<<"\n";
 verify(!task(w).empty(),"Frontier AI can consider nearby land without waiting for the global ID sweep");
 if(!task(w).empty()){
   const auto& order=orders[task(w)];
   verify(order.contains("paid")&&s::num(ai,"treasury")==wc::state_finance::money(100.-s::num(order,"paid")),"AI pays the same exact charge");
 }
 orders=saved;a::refresh(w,tag);ai["treasury"]=100.;w["player_tag"]=tag;w["day"]=1;
}
void legacy(json w,const json& config){
 auto& country=w["countries"][tag];
 country["treasury"]=500.;country["expansion_speed"]=.1;
 auto& p=w["provinces"][id];
 const auto base=f::terms(p,false);
 auto answer=a::start(w,tag,"frontier_expedition",id,true);
 if(!answer.value("ok",false))throw std::runtime_error("Cannot reconstruct old assignment");
 const int turns=int(std::ceil(s::num(base,"months")/.1));
 auto& job=w["frontier_expeditions"][id];job=base;
 job.update({{"owner",tag},{"source",home},{"via","land"},{"last_month",1},{"commission_speed",.1},{"months",turns},{"progress",turns-1}});
 verify(f::valid(w,config),"Old slow compact remains valid after its initial base duration");
 verify(!s::quote(w,tag,id).value("available",false),"Existing compact excludes a parallel colony");
 verify(f::advance(w,2)&&p["owner"]==tag&&!p["cores"].contains(tag),"Existing compacts can finish without a core");
 verify(s::text(p,"resource")!="unknown"&&s::obj(w,"province_resource_overrides").at(id)==p.at("resource"),"Compact completion discovers the resource once");
 verify(!w.contains("frontier_expeditions")&&!f::advance(w,3),"Compact completion idempotent");
}
void movement(json w,const json& economy){
 auto& ps=w["provinces"];auto& p=ps[id];auto& h=ps[home];auto& c=w["countries"][tag];auto& tasks=w["actors"]["tasks"];
 const auto copy=p;
 c["treasury"]=3000.;c["expansion_speed"]=1.;
 auto allowed=[&](){return s::quote(w,tag,id).value("available",false);};
 auto dispatch=[&](){return a::start(w,tag,"colonize",id).value("ok",false);};
 auto tick=[&](){w["day"]=int(s::num(w,"day"))+1;return a::daily(w,economy);};
 const auto chart=w["intelligence"]["observers"][tag];
 w["intelligence"]["observers"][tag]["known"]=json::array({home});
 verify(!allowed()&&!dispatch(),"Unexplored land blocked");
 w["intelligence"]["observers"][tag]=chart;
 w["id"]="world_1400";verify(!allowed()&&!dispatch()&&!r::purchase(w,tag,home,1).value("ok",false),"Other campaign refused");w["id"]="japan_1400";
 for(const auto key:{"impassable","water","habitable"}){
    p[key]=std::string(key)!="habitable";verify(!allowed()&&!dispatch(),key);p=copy;
 }
 p["owner"]="JAIN";verify(!allowed()&&!dispatch(),"Foreign property blocked");p=copy;
 p["controller"]="JAIN";verify(!allowed()&&!dispatch(),"Occupied wilderness blocked");p=copy;
 h["rural"]=470;verify(!allowed()&&!dispatch(),"Donor cannot cover the commitment");
 h["rural"]=472;verify(allowed(),"A donor exactly covering the commitment is accepted");
 const auto rng=w["military"]["rng_state"];
 const auto first=s::quote(w,tag,id);
 verify(dispatch(),"Launch at exact margin");
 auto order=task(w);
 verify(!dispatch()&&!order.empty(),"Duplicate assignment blocked");
 verify(a::cancel(w,tag,order).value("ok",false)&&!a::cancel(w,tag,order).value("ok",false),"Duplicate recall is harmless");
 verify(!p.contains("colonization")&&h["rural"]==472&&dispatch(),"Same-day recall leaves population alone");
 verify(std::abs(s::num(c,"treasury")-3000.+2*s::num(first,"cost"))<1.e-7,"Redispatch pays a new launch fee");
 const int total=int(s::num(p,"rural")+s::num(h,"rural"));
 for(int i=0;i<10;++i)tick();
 const auto sent=s::progress(p,tag);const int goal=s::required(p);
 verify(sent>0&&sent<goal&&!r::settled(p),"In-progress settlers unlock no roads");
 verify(!a::daily(w,economy)&&s::progress(p,tag)==sent,"Same day cannot credit twice");
 order=task(w);
 verify(a::cancel(w,tag,order).value("ok",false)&&dispatch()&&s::progress(p,tag)==sent,"Recall and redispatch preserve arrivals");
 verify(w["military"]["rng_state"]==rng,"No discovery roll on recall");
 p["rural"]=int(s::num(p,"rural"))+75;verify(s::required(p)==goal,"Population growth cannot move a committed target");
 const auto available=h["rural"];
 h["rural"]=100;tick();verify(s::progress(p,tag)==sent&&!s::quote(w,tag,id)["reason"].get<std::string>().empty(),"Donor shortage pauses movement");
 h["rural"]=available;h["controller"]="JAIN";tick();verify(s::progress(p,tag)==sent,"Origin occupied");
 h["controller"]=tag;p["controller"]="JAIN";tick();verify(s::progress(p,tag)==sent,"Destination occupied");
 p["controller"]="Neutral";tick();verify(s::progress(p,tag)>sent,"Supply restored");
 p["travel_neighbors"]={home};h["travel_neighbors"]={id};p.erase("ferry_neighbors");h.erase("ferry_neighbors");
 verify(!r::connected(w,h)&&!r::purchase(w,tag,home,1).value("ok",false),"No road through an unfinished colony");
 for(int n=0;n<800&&p["owner"]=="Neutral";++n)tick();
 verify(p["owner"]==tag&&s::num(p,"rural")+s::num(h,"rural")==total+75&&s::num(h,"rural")>=100,"Exact migrated total after shocks");
 verify(r::connected(w,h)&&r::connected(w,p)&&r::purchase(w,tag,id,1).value("ok",false),"Road available once settled");
 w["military"]["current_day"]=w.at("day");
 c["last_economy_report"]["net"]=25.;r::plan(w,tag,{home});verify(r::level(h)==1,"AI may connect the new colony");
 p["rural"]=0;p["urban"]=0;
 verify(!r::connected(w,h)&&r::level(p)==0&&!r::purchase(w,tag,id,2).value("ok",false),"Depopulation suspends roads");
}
void coastal_ai(json w){
 auto& ps=w["provinces"];auto& p=ps[id];auto& h=ps[home];auto& c=w["countries"][tag];
 w["player_tag"]="JAIN";w["day"]=14;
 c["treasury"]=200.;h["coastal"]=true;p["coastal"]=true;h["buildings"]["Harbor"]=1;
 h["neighbors"]={"SEA"};p["neighbors"]={"SEA"};p["x"]=s::num(h,"x")+50;p["y"]=h["y"];
 ps["SEA"]={{"water",true},{"habitable",false},{"neighbors",{home,id}}};ps.erase(next_id);
 w["intelligence"]["observers"][tag]["known"]={home,"SEA"};
 verify(!a::ai_settlement(w,tag),"Unknown overseas target skipped");
 w["intelligence"]["observers"][tag]["known"].push_back(id);
 c["treasury"]=75.;verify(!a::ai_settlement(w,tag),"AI protects cash reserve");
 c["treasury"]=200.;c["last_economy_report"]["net"]=-70.;verify(!a::ai_settlement(w,tag),"AI accounts for losses");
 c["last_economy_report"]["net"]=5.;h["rural"]=500;verify(!a::ai_settlement(w,tag),"AI protects a scarce donor");
 h["rural"]=3000;h["buildings"]["Harbor"]=0;verify(!a::ai_settlement(w,tag),"Harbor required");
 h["buildings"]["Harbor"]=1;verify(a::ai_settlement(w,tag)&&w["actors"]["tasks"][task(w)]["sea"]==true,"AI commissions known sea expedition");
 verify(!a::ai_settlement(w,tag),"No simultaneous AI ventures");
 h["buildings"]["Harbor"]=0;w["day"]=15;a::daily(w);
 verify(task(w).empty()&&s::progress(p,tag)==0,"Disrupted AI sea expedition releases Adventurer");
}
void reservations(json w,const json& economy){
 auto& ps=w["provinces"];auto& h=ps[home];auto& p=ps[id];auto& c=w["countries"][tag];
 c["agent_capacity"]["adventurer"]=2;c["treasury"]=1000.;a::refresh(w,tag);
 h["rural"]=800;
 verify(a::start(w,tag,"colonize",id).value("ok",false),"First expedition reserves its declared donor");
 verify(!s::quote(w,tag,next_id).value("available",false),"Do not commit the same workers twice");
 const std::string backup="JPN-006076";
 ps[backup]=h;ps[backup]["rural"]=1000;ps[backup]["id"]=backup;ps[backup]["controller"]="JAIN";
 verify(!s::quote(w,tag,next_id).value("available",false),"An occupied backup cannot donate");
 ps[backup]["controller"]=tag;
 auto next=s::quote(w,tag,next_id);
 verify(next.value("available",false)&&next["source"]==home&&next["donor"]==backup,"Fallback donor leaves the original land route intact");
 verify(a::start(w,tag,"colonize",next_id).value("ok",false),"Two distinct donors can dispatch concurrently");
 h["rural"]=0;h["urban"]=0;
 for(int i=1;i<=8;i++){w["day"]=i+1;a::daily(w,economy);}
 verify(!p.contains("colonization")&&!ps[next_id].contains("colonization"),"Empty supply province stalls both expeditions");
 h["rural"]=800;
 for(int i=1;i<=8;i++){w["day"]=9+i;a::daily(w,economy);}
 verify(s::progress(p,tag)>0&&s::progress(ps[next_id],tag)>0,"Both restored routes resume");
 p["owner"]="JAIN";p["controller"]="JAIN";const auto count=s::progress(p,tag);
 w["day"]=18;a::daily(w,economy);
 verify(s::progress(p,tag)==count&&s::num(c["agent_summary"]["adventurer"],"available")==1,"Foreign takeover releases only its own Adventurer");
}
int main()try{
 auto in=rules();in["command"]="start";in["country"]=tag;in["army_supplies"]=read("data/content/army_supplies.json");in["national_ideas"]=read("data/content/national_ideas_experimental.json");in["map"]=read("data/scenarios/japan_1400/campaign_frontier.json");in["japan_technologies_json"]=read("data/content/japan_technologies.json").dump();
 in["coastal_ports"]=read("data/scenarios/japan_1400/coastal_ports.json")["coastal_provinces"];
 wc::Simulation sim;auto startup=sim.request(in);if(!startup.value("ok",false))throw std::runtime_error(startup.dump().substr(0,400));
 auto w=sim.request({{"command","save"}}).at("state");
 auto prior=sim.request({{"command","settlement_quote"},{"province",id}});
 auto invoke=sim.request({{"command","settlement_start"},{"province",id}});
 std::cout<<"East Belaya "<<prior.value("quote",json{}).dump()<<" launch "<<invoke.dump().substr(0,100)<<"\n";
 verify(!prior.value("quote",json::object()).value("available",false),"Retired compact has no new quote");
 verify(!invoke.value("ok",false),"Retired compact cannot bypass the donor requirement");
 verify(!sim.request({{"command","agent_task"},{"type","frontier_expedition"},{"target",id}}).value("ok",false),"Hidden task cannot be commissioned directly");
 test_ai(w,in);
 auto& ps=w["provinces"];json small=json::object();
 for(const auto& key:{id,next_id,home})small[key]=ps.at(key);
 ps=std::move(small);
 auto& countries=w["countries"];json selected=json::object();
 for(const auto& key:{"XCHK","JAIN","Neutral"})if(countries.contains(key))selected[key]=countries.at(key);
 countries=std::move(selected);
 w["actors"]["tasks"]=json::object();a::refresh(w,tag);
 auto economy=in.at("economy_rules");wc::economy_japan_buildings(economy);
 legacy(w,economy);
 movement(w,economy);
 coastal_ai(w);
 reservations(w,economy);
 std::cout<<checks<<" frontier stress checks, "<<failed<<" failures\n";
 return failed?1:0;
}catch(const std::exception& e){std::cerr<<"after "<<checks<<" checks "<<e.what()<<"\n";return 1;}
