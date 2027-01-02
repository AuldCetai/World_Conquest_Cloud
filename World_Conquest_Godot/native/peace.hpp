#pragma once
// Native v235 peace_deals.py / peace_nations.py / ai_peace.py.
// Every preview is read-only. Commit prepares a complete JSON copy, then publishes
// it only after validation, ownership, finances and military repatriation succeed.
#include "military.hpp"
#include "country_systems.hpp"
#include "mobilization.hpp"
#include "japan_ronin_court.hpp"
#include "economy.hpp"
#include "social_status.hpp"
#include "intelligence.hpp"
#include <functional>
#include <optional>
#include <limits>
#include <sstream>
#include <iomanip>

namespace wc {
namespace peace_detail {
using namespace military_detail;
inline double money(double v){return std::nearbyint(v*100.)/100.;}
inline bool integer(const json& v,long long& out) {
    if(!v.is_number_integer()&&!v.is_number_unsigned())return false;
    if(v.is_number_unsigned()&&v.get<std::uint64_t>()>static_cast<std::uint64_t>(std::numeric_limits<long long>::max()))return false;
    out=v.get<long long>();return true;
}
inline bool nonnegative(const json& j,const std::string& field,long long& value){auto it=j.find(field);return it!=j.end()&&integer(*it,value)&&value>=0;}
inline double war_score(const json& w,const std::string& a,const std::string& b){const auto& wi=object(object(object(w,"military"),"wars"),pair(a,b));return wi.value("active",false)?real(wi,"score")*(str(wi,"a")==a?1.:-1.):0.;}
inline const json& prices(const json& w){const auto& configured=object(object(w,"peace"),"goods_prices");if(!configured.empty())return configured;static const json defaults={{"food",4},{"iron",8},{"wood",5},{"spices",7},{"wool",5},{"salt",6},{"tools",14},{"cloth",12},{"gold",30},{"silver",20},{"gems",35},{"silk",16},{"clay",4},{"incense",12},{"copper",9},{"cotton",6},{"dyes",10},{"paper",13},{"porcelain",20},{"fine_cloth",38},{"glass",15},{"jewelry",85},{"weapons",27},{"livestock",12},{"fruit",6},{"wine",20}};return defaults;}
inline int building_count(const json& p){int count=0;if(p.contains("buildings")&&p["buildings"].is_array())return static_cast<int>(p["buildings"].size());for(const auto& b:object(p,"buildings").items())if(b.value().is_number()&&b.value().get<double>()>0.)++count;return count;}
inline double development(const json& p){double v=0.;for(const auto& d:object(p,"development").items())if(d.value().is_number())v+=d.value().get<double>();return v;}
inline const json& core_rules(const json& w){const auto& config=object(war_rules(w),"core_peace");if(!config.empty())return config;static const json defaults={{"liberation_cost",80},{"return_cost",50},{"all_bundle",true},{"conflicts","skip"}};return defaults;}
inline json failed(const std::string& message){return {{"ok",false},{"accepted",false},{"message",message},{"explanation",message}};}
inline bool known(const json& w,const std::string& tag){return !neutral(tag)&&object(w,"countries").contains(tag);}
inline std::set<std::string> strings(const json& array_value,bool& valid){std::set<std::string> out;valid=array_value.is_array();if(!valid)return out;for(const auto& v:array_value){if(!v.is_string()||!out.insert(v.get<std::string>()).second){valid=false;break;}}return out;}
inline json core_candidates(const json& w,const std::string& payer){
    std::set<std::string> alive;for(const auto& p:object(w,"provinces").items())alive.insert(str(p.value(),"owner"));json dormant=json::object(),returns=json::object();
    for(const auto& p:object(w,"provinces").items())if(str(p.value(),"owner")==payer&&!p.value().value("water",false)&&!p.value().value("impassable",false)&&str(p.value(),"terrain")!="Ocean"&&str(p.value(),"terrain")!="Sea Zone")for(const auto& t:object(p.value(),"cores").items())if(t.key()!=payer&&known(w,t.key())&&title(w,p.value(),"cores",t.key())){
        auto& candidates=alive.count(t.key())?returns:dormant;if(!candidates.contains(t.key()))candidates[t.key()]=json::array();candidates[t.key()].push_back(p.key());
    }
    return {{"dormant",dormant},{"returns",returns}};
}
inline json resolve_nations(const json& w,const json& terms,const std::string& payer,std::set<std::string>& selected){
    const json liberate=terms.value("liberate",json::array()),returns=terms.value("return_cores",json::array());bool valid=false;const auto release_tags=strings(liberate,valid);if(!valid)return failed("Core-peace nations must be unique country-tag lists.");const auto return_tags=strings(returns,valid);if(!valid)return failed("Core-peace nations must be unique country-tag lists.");
    json plan={{"ok",true},{"assignments",json::object()},{"liberated",json::array()},{"returned",returns},{"blocked",json::array()},{"cost",0}};if(release_tags.empty()&&return_tags.empty())return plan;
    const auto choices=core_candidates(w,payer);const auto& dormant=choices["dormant"];const auto& existing=choices["returns"];
    for(const auto& tag:release_tags)if(!dormant.contains(tag))return failed("Invalid or duplicate dormant core-peace nation.");for(const auto& tag:return_tags)if(!existing.contains(tag))return failed("Invalid or duplicate living core-peace nation.");
    const auto& config=core_rules(w);const bool bundle=config.value("all_bundle",false);if(bundle&&!release_tags.empty()&&release_tags.size()!=dormant.size())return failed("Liberation requires all eligible dormant nations.");
    std::map<std::string,std::string> seeds;std::function<bool(const std::string&,std::set<std::string>&)> match;
    match=[&](const std::string& tag,std::set<std::string>& seen){for(const auto& pv:dormant[tag]){const auto p=pv.get<std::string>();if(!seen.insert(p).second)continue;auto old=seeds.find(p);if(old==seeds.end()||match(old->second,seen)){seeds[p]=tag;return true;}}return false;};
    for(const auto& tag:release_tags){std::set<std::string> seen;if(!match(tag,seen))plan["blocked"].push_back(tag);}if(!plan["blocked"].empty()&&str(config,"conflicts","skip")=="reject")return failed("Selected dormant nations have conflicting core provinces.");
    std::set<std::string> released,extra;std::map<std::string,int> counts;for(const auto& seed:seeds){plan["assignments"][seed.first]=seed.second;released.insert(seed.second);++counts[seed.second];}
    for(const auto& tag:released)for(const auto& pv:dormant[tag])if(!seeds.count(pv.get<std::string>()))extra.insert(pv.get<std::string>());
    for(const auto& p:extra){std::string best;for(const auto& tag:released){bool contains=false;for(const auto& pv:dormant[tag])if(pv==p){contains=true;break;}if(contains&&(best.empty()||counts[tag]<counts[best]||(counts[tag]==counts[best]&&tag<best)))best=tag;}plan["assignments"][p]=best;++counts[best];}
    for(const auto& tag:return_tags)for(const auto& pv:existing[tag]){const auto p=pv.get<std::string>();if(plan["assignments"].contains(p))return failed("Liberation and core return overlap on "+p);plan["assignments"][p]=tag;}
    for(const auto& item:plan["assignments"].items())if(selected.count(item.key()))return failed("A province cannot be ceded and liberated or returned twice.");
    for(const auto& item:plan["assignments"].items())selected.insert(item.key());for(const auto& tag:released)plan["liberated"].push_back(tag);
    plan["cost"]=(release_tags.empty()?0:number(config,"liberation_cost",80)*(bundle?1:static_cast<int>(released.size())))+number(config,"return_cost",50)*static_cast<int>(return_tags.size());return plan;
}
inline std::set<std::string> ended_pairs(const json& w,const std::string& a,const std::string& b){
    const auto& m=object(w,"military");const auto& current=object(object(m,"wars"),pair(a,b));const auto identifier=str(current,"declaration_id");const auto& decl=object(object(m,"declarations"),identifier);const auto leader=str(decl,"attacker"),defender=str(decl,"defender"),target=str(decl,"target");std::set<std::string> ended;
    if(!decl.empty()&&((a==leader&&(b==defender||b==target))||(b==leader&&(a==defender||a==target)))) {for(const auto& wi:object(m,"wars").items())if(str(wi.value(),"declaration_id")==identifier&&war(w,str(wi.value(),"a"),str(wi.value(),"b")))ended.insert(wi.key());}
    else {const auto first=participants(w,a),second=participants(w,b);for(const auto& x:first)for(const auto& y:second)if(war(w,x,y))ended.insert(pair(x,y));}
    if(ended.empty())ended.insert(pair(a,b));return ended;
}
inline std::string nearest_home(const json& w,const std::string& source,const std::string& tag){
    const auto& ps=object(w,"provinces");auto si=ps.find(source);if(si==ps.end())return "";std::map<std::string,int> distance{{source,0}};std::deque<std::string> todo{source};
    while(!todo.empty()){const auto p=todo.front();todo.pop_front();std::set<std::string> neighbors;for(const auto& qv:travel_neighbors(ps.at(p)))if(qv.is_string())neighbors.insert(qv.get<std::string>());for(const auto& q:neighbors){auto qi=ps.find(q);if(qi==ps.end()||distance.count(q)||qi->value("water",false)||qi->value("impassable",false)||str(*qi,"terrain")=="Ocean"||str(*qi,"terrain")=="Sea Zone")continue;distance[q]=distance[p]+1;todo.push_back(q);}}
    std::string best;int best_steps=std::numeric_limits<int>::max();double best_geometry=std::numeric_limits<double>::infinity();
    for(const auto& p:ps.items())if(str(p.value(),"owner")==tag&&controller(p.value())==tag&&!p.value().value("impassable",false)&&!p.value().value("water",false)&&str(p.value(),"terrain")!="Ocean"&&str(p.value(),"terrain")!="Sea Zone"){
        const auto found=distance.find(p.key());const int steps=found==distance.end()?std::numeric_limits<int>::max():found->second;const double geometry=std::hypot(real(p.value(),"x")-real(*si,"x"),real(p.value(),"y")-real(*si,"y"));
        if(best.empty()||steps<best_steps||(steps==best_steps&&(geometry<best_geometry||(geometry==best_geometry&&p.key()<best)))){best=p.key();best_steps=steps;best_geometry=geometry;}
    }return best;
}
inline std::vector<std::string> physical_at(const json& w,const std::string& p){std::vector<std::string> out;for(const auto& a:object(object(w,"military"),"armies").items())if(live(a.value())&&men(a.value())>0&&physical(a.value())==p)out.push_back(a.key());return out;}
inline void prepare_military(json& staged,const json& original,const std::set<std::string>& ended,const std::set<std::string>& parties){
    auto& m=staged["military"];for(const auto& key:ended){m["relations"][key]["status"]="neutral";m["relations"][key]["truce_until"]=day(staged)+730;if(m["wars"].contains(key))m["wars"][key]["active"]=false;}
    for(auto it=m["sieges"].begin();it!=m["sieges"].end();){const auto& prior=object(object(original,"provinces"),it.key());const auto& current=object(object(staged,"provinces"),it.key());if(ended.count(pair(str(it.value(),"owner"),controller(prior)))||(str(prior,"owner")!=str(current,"owner")&&!war(staged,str(it.value(),"owner"),controller(current))))it=m["sieges"].erase(it);else++it;}
    // Detach real garrison regiments when sovereignty/control changes. No healing,
    // new personnel or implicit army merge is permitted during peace.
    std::vector<std::string> detach;for(const auto& g:object(m,"garrisons").items())if(controller(object(object(original,"provinces"),g.key()))!=controller(object(object(staged,"provinces"),g.key()))&&parties.count(str(g.value(),"owner"))&&!array(g.value(),"regiments").empty()&&!m["sieges"].contains(g.key()))detach.push_back(g.key());
    for(const auto& p:detach){auto& g=m["garrisons"][p];json survivors=json::array();for(const auto& r:array(g,"regiments"))if(number(r,"men")>0)survivors.push_back(r);if(survivors.empty())throw std::invalid_argument("Garrison is empty.");const auto tag=str(g,"owner"),key=create(staged,tag,p,"infantry",0);auto& army=m["armies"][key];army["regiments"]=survivors;army["name"]="Fort detachment";army["status"]=controller(staged["provinces"][p])==tag?"stationed":"visiting";update(army);g["regiments"]=json::array();}
    for(auto& entry:m["armies"].items()){
        auto& a=entry.value();if(!live(a))continue;const auto tag=str(a,"owner");if(a.contains("movement")&&parties.count(tag)){a["movement"]["route"]=json::array();a["movement"]["route_cancelled"]=true;}
        const auto status=str(a,"status"),p=physical(a);if((status=="engaged"||status=="sieging")&&parties.count(tag)){
            bool fighting=false;for(const auto& other:physical_at(staged,p))if(war(staged,tag,str(m["armies"][other],"owner")))fighting=true;
            if(!fighting&&!war(staged,tag,controller(object(object(staged,"provinces"),p))))land_army(staged,a,p);
        }else if(status=="stationed"||status=="visiting")a["status"]=controller(object(object(staged,"provinces"),p))==tag?"stationed":"visiting";
    }
    for(auto& battle:m["battles"].items())if(str(battle.value(),"status")=="active"&&!opposed(staged,physical_at(staged,battle.key())))battle.value()["status"]="resolved";
    // As in the source, repatriation also repairs inaccessible unrelated armies,
    // while active third-party combat and valid access keep their positions.
    for(auto& entry:m["armies"].items()){
        auto& a=entry.value();if(!live(a)||men(a)<=0)continue;const auto p=physical(a),tag=str(a,"owner");const auto& battle=object(m["battles"],p);if(str(battle,"status")=="active"&&opposed(staged,physical_at(staged,p)))continue;
        if(!allowed(staged,p,tag)){const auto home=nearest_home(staged,p,tag);if(!home.empty())land_army(staged,a,home);}
        else if(a.contains("movement")&&parties.count(tag)&&!allowed(staged,str(a["movement"],"target"),tag))land_army(staged,a,p);
    }
}
// Copy both charts before any exchange or territorial settlement. Map knowledge
// is permanent; live sight and hidden armies are never transferred.
inline void exchange_maps(json& staged,const json& offer,const std::string& a,const std::string& b){
    const auto& sides=offer.at("concessions");
    if(!sides[a].value("demand_maps",false)&&!sides[b].value("demand_maps",false))return;
    const auto active=str(object(staged,"intelligence"),"active_observer",str(staged,"player_tag"));
    intelligence_update(staged,a);intelligence_update(staged,b);
    const json charts={{a,staged["intelligence"]["observers"][a]},{b,staged["intelligence"]["observers"][b]}};
    for(const auto& payer:{a,b})if(sides[payer].value("demand_maps",false)){
        const auto recipient=payer==a?b:a;const auto& source=charts.at(payer);
        auto& target=staged["intelligence"]["observers"][recipient];
        auto known=intelligence_detail::strings(array(target,"known"));bool changed=false;
        for(const auto& v:array(source,"known")){
            const auto id=v.get<std::string>();if(!staged["provinces"].contains(id)||!known.insert(id).second)continue;
            changed=true;
            for(const auto field:{"seen_owners","seen_controllers"})if(object(source,field).contains(id))target[field][id]=source[field][id];
        }
        if(changed){target["known"]=intelligence_detail::values(known);target["revision"]=static_cast<int>(real(target,"revision"))+1;}
    }
    staged["intelligence"]["active_observer"]=active;
}
inline bool useful_maps(const json& w,const std::string& payer,const std::string& recipient){
    const auto& observers=object(object(w,"intelligence"),"observers");
    const auto& source=object(observers,payer);const auto& target=object(observers,recipient);
    if(!source.value("initialized",false)||!target.value("initialized",false))
        return str(object(object(w,"provinces"),capital(w,payer)),"region")!=str(object(object(w,"provinces"),capital(w,recipient)),"region");
    const auto known=intelligence_detail::strings(array(target,"known"));
    for(const auto& id:array(source,"known"))if(!known.count(id.get<std::string>()))return true;
    return false;
}
} // namespace peace_detail

inline void peace_initialize(json& w){
    if(w.contains("peace")){const auto& p=w["peace"];if(!p.is_object())throw std::invalid_argument("Invalid peace state.");if(p.contains("obligations")&&!p["obligations"].is_array())throw std::invalid_argument("Invalid peace obligations.");if(p.contains("ai")){if(!p["ai"].is_object())throw std::invalid_argument("Invalid AI peace state.");for(const auto& field:{"defeated_since","surrenders"})if(p["ai"].contains(field)&&!p["ai"][field].is_object())throw std::invalid_argument("Invalid AI surrender records.");}}
    military_initialize(w);if(!w.contains("peace"))w["peace"]=json::object();auto& p=w["peace"];if(!p.contains("obligations"))p["obligations"]=json::array();if(!p.contains("ai"))p["ai"]=json::object();for(const auto& field:{"defeated_since","surrenders"})if(!p["ai"].contains(field))p["ai"][field]=json::object();if(!p["ai"].contains("last_day"))p["ai"]["last_day"]=-1;p["schema_version"]=1;
    // The surrender ledger is authoritative after save/load; country flags are
    // its cheap military-AI view, never an independent source of truth.
    for(auto& c:w["countries"].items()){const auto it=p["ai"]["surrenders"].find(c.key());c.value()["unconditional_surrender"]=it!=p["ai"]["surrenders"].end();if(it!=p["ai"]["surrenders"].end())c.value()["surrender_to"]=military_detail::str(*it,"victor");else c.value().erase("surrender_to");}
}

// Read-only limits for the paused bilateral builder; no economy state is paid here.
inline json peace_financial_limits(const json& w,const json& rules,const std::string& a,const std::string& b,const json& nation_rules=json::object()) {
    const auto snapshot=economy_snapshot(w,rules);json result=json::object();
    for(const auto& tag:{a,b}) {
        const auto totals=economy_totals(w,rules,tag,economy_detail::object(snapshot.at("owners"),tag));
        double available=totals.value("net",0.);
        const auto& nation=economy_detail::object(w,"nation");
        const auto& subject=economy_detail::object(economy_detail::object(nation,"subjects"),tag);
        if(!subject.empty() && !military_detail::disloyal_subject(w,tag))available-=std::max(0.,std::trunc(totals.value("gross",0.)*commissions::levy(w,tag,subject,nation_rules)));
        for(const auto& leader:economy_detail::object(nation,"leaders"))if(leader.value("owner",std::string{})==tag&&!leader.value("retired",false))available-=nation_rules.value("general_monthly_upkeep",2.);
        for(const auto& obligation:military_detail::array(military_detail::object(w,"peace"),"obligations"))
            if(obligation.value("payer",std::string{})==tag&&obligation.value("remaining",0)>0)available-=obligation.value("amount",0.);
        const auto balance=std::max(0.,std::floor(military_detail::real(military_detail::object(military_detail::object(w,"countries"),tag),"treasury")));
        result[tag]={{"max_gold",balance},{"max_reparations",std::min(balance,std::max(0.,std::floor(available)))},{"monthly_available",std::max(0.,std::floor(available))},{"payment_months",24}};
    }return result;
}

inline json peace_empty_offer(const std::string& a,const std::string& b){json concessions=json::object();for(const auto& p:{a,b})concessions[p]={{"gold",0},{"goods",json::object()},{"provinces",json::array()},{"reparations",0},{"months",0},{"liberate",json::array()},{"return_cores",json::array()},{"tributary",false},{"vassalization",false},{"demand_maps",false},{"take_mandate",false},{"release_subjects",json::array()}};return {{"parties",json::array({a,b})},{"truce_days",730},{"concessions",concessions}};}
inline json peace_subject_candidates(const json& w,const std::string& payer){
    using namespace peace_detail;json out=json::object();
    std::set<std::string> candidates;
    for(const auto& [tag,s]:subjects(w).items())if(str(s,"overlord")==payer)candidates.insert(tag);
    if(candidates.empty())return out;
    std::map<std::string,double> development_by_owner;
    for(const auto& p:object(w,"provinces")){
        const auto& tag=province_owner(p);
        if(candidates.count(tag) && land(p))development_by_owner[tag]+=development(p);
    }
    for(const auto& [tag,s]:subjects(w).items())if(str(s,"overlord")==payer&&development_by_owner.count(tag))
        out[tag]={{"cost",money(std::clamp(development_by_owner[tag]*2.,10.,90.))},{"development",money(development_by_owner[tag])}};
    return out;
}
inline json peace_core_candidates(const json& w,const std::string& payer){return peace_detail::core_candidates(w,payer);}
inline bool peace_unconditional(const json& w,const std::string& winner,const std::string& loser){return military_detail::str(military_detail::object(military_detail::object(military_detail::object(w,"peace"),"ai"),"surrenders").value(loser,json::object()),"victor")==winner;}

inline json peace_preview(const json& w,const json& offer,bool unconditional=false,bool force_accept=false,bool list_returns=true){
    using namespace peace_detail;try {
        if(!offer.is_object()||!offer.contains("parties")||!offer["parties"].is_array()||offer["parties"].size()!=2||!offer["parties"][0].is_string()||!offer["parties"][1].is_string())return failed("Choose two negotiating countries.");const auto a=offer["parties"][0].get<std::string>(),b=offer["parties"][1].get<std::string>();if(a==b||!known(w,a)||!known(w,b)||!war(w,a,b))return failed("Negotiating countries must be at war.");
        long long duration=0;if(!nonnegative(offer,"truce_days",duration)||duration!=730)return failed("Every peace treaty requires a 730-day truce.");const auto& sides=object(offer,"concessions");if(sides.size()!=2||!sides.contains(a)||!sides.contains(b))return failed("Invalid concession sides.");
        json values=json::object(),costs=json::object(),plans=json::object();std::set<std::string> selected;const auto& countries=object(w,"countries");const auto& provinces=object(w,"provinces");const auto& catalog=prices(w);
        for(const auto& payer:{a,b}){
            const auto recipient=payer==a?b:a;const auto& terms=sides[payer];if(!terms.is_object())return failed("Invalid concessions.");long long gold=0,reparations=0,months=0;if(!nonnegative(terms,"gold",gold)||!nonnegative(terms,"reparations",reparations)||!nonnegative(terms,"months",months))return failed("Amounts must be nonnegative whole numbers.");if(months>60||((reparations!=0)!=(months!=0)))return failed("Reparations require 1 to 60 monthly payments.");
            const auto& country=countries[payer];if(!country.contains("treasury")||!country["treasury"].is_number()||!country.contains("resources")||!country["resources"].is_object())return failed("Missing national accounts.");const double balance=real(country,"treasury");if(!std::isfinite(balance)||static_cast<long double>(gold)+reparations>std::max(0.,balance))return failed("Payer cannot afford gold plus the first reparations payment.");
            if(!terms.contains("goods")||!terms["goods"].is_object()||!terms.contains("provinces")||!terms["provinces"].is_array())return failed("Invalid goods or province concessions.");double value=gold/10.+reparations*static_cast<double>(months)/10.;costs[payer]={{"gold",gold/10.},{"reparations",reparations*static_cast<double>(months)/10.},{"goods",json::object()},{"provinces",json::object()}};
            for(const auto& item:terms["goods"].items()){long long n=0;if(!catalog.contains(item.key())||!integer(item.value(),n)||n<0||n>10000||real(country["resources"],item.key())<n)return failed("Invalid or unavailable goods.");const double cost=real(catalog,item.key(),1.)*n/10.;costs[payer]["goods"][item.key()]=cost;value+=cost;}
            bool unique=false;const auto ceded=strings(terms["provinces"],unique);if(!unique)return failed("Duplicate or invalid province concession.");for(const auto& id:ceded){auto pi=provinces.find(id);if(pi==provinces.end()||selected.count(id)||str(*pi,"owner")!=payer||(controller(*pi)!=recipient&&!(unconditional&&payer==b&&controller(*pi)==payer)))return failed("Only provinces owned by the payer and occupied by the recipient may transfer.");const double cost=10.+2.*development(*pi)+1.5*std::max(0.,real(*pi,"base_income"))+3.*building_count(*pi)+20.*(capital(w,payer)==id);selected.insert(id);value+=cost;costs[payer]["provinces"][id]=cost;}
            auto nations=resolve_nations(w,terms,payer,selected);if(!nations.value("ok",false))return nations;plans[payer]=nations;costs[payer]["nations"]=nations["cost"];value+=real(nations,"cost");
            if(terms.contains("take_mandate")&&!terms["take_mandate"].is_boolean())return failed("Invalid Mandate term.");
            if(terms.value("take_mandate",false)){
                if(!mandate_effects::challenge(w,recipient,payer))return failed("Only a Mandate participant may demand the title from the current Emperor.");
                const auto seat=capital(w,payer);if(seat.empty()||controller(object(object(w,"provinces"),seat))!=recipient)return failed("The demander must hold the current Emperor's capital.");
                const auto& wi=object(object(object(w,"military"),"wars"),pair(payer,recipient));
                if(str(wi,"casus_belli")!="take_mandate"||!wi.value("active",false))return failed("Requires an active Take the Mandate of Heaven war.");
                const auto ruler=str(object(object(object(w,"countries"),recipient),"household_people"),"ruler");
                if(!object(object(w,"people"),"records").contains(ruler)||!people::alive(object(object(w,"people"),"records").at(ruler)))return failed("The demander needs a living ruler.");
                if(terms.value("tributary",false)||sides[recipient].value("tributary",false)||terms.value("vassalization",false)||sides[recipient].value("vassalization",false))return failed("Mandate transfer cannot make either party a tributary in the same treaty.");
                costs[payer]["take_mandate"]=90.;value+=90.;
            }
            if(terms.contains("demand_maps")&&!terms["demand_maps"].is_boolean())return failed("Invalid Demand Maps term.");
            if(terms.value("demand_maps",false)){costs[payer]["demand_maps"]=10.;value+=10.;}
            if(terms.contains("vassalization")&&!terms["vassalization"].is_boolean())return failed("Invalid vassalization term.");
            if(terms.value("vassalization",false)){
                if(subjects(w).contains(payer)||subjects(w).contains(recipient)||terms.value("tributary",false)||sides[recipient].value("tributary",false)||sides[recipient].value("vassalization",false))return failed("Vassalization requires independent parties and one subject arrangement.");
                costs[payer]["vassalization"]=90.;value+=90.;
            }
            if(terms.contains("tributary")&&!terms["tributary"].is_boolean())return failed("Invalid tributary term.");
            if(terms.value("tributary",false)){
                if(subjects(w).contains(payer)||subjects(w).contains(recipient)||sides[recipient].value("tributary",false)||sides[recipient].value("vassalization",false))return failed("Tributary treaties require independent parties and a single overlord.");
                costs[payer]["tributary"]=90.;value+=90.;
            }
            bool unique_subjects=false;const auto released=strings(terms.value("release_subjects",json::array()),unique_subjects);
            if(!unique_subjects)return failed("Duplicate or invalid subject release.");
            const auto candidates=released.empty()?json::object():peace_subject_candidates(w,payer);costs[payer]["release_subjects"]=json::object();
            for(const auto& subject:released){if(subject==recipient||!candidates.contains(subject))return failed("Only a current direct subject of the payer may be released.");const double cost=real(candidates[subject],"cost");costs[payer]["release_subjects"][subject]=cost;value+=cost;}
            values[payer]=money(value);
        }
        const auto& negotiating_war=object(object(object(w,"military"),"wars"),pair(a,b));
        const int war_days=std::max(0,day(w)-number(negotiating_war,"start_day",day(w)));
        const double duration_desire=std::min(30.,war_days/30.*.5);
        const double demand=real(values,b)-real(values,a),score=war_score(w,a,b),budget=score+10.+duration_desire+real(countries[b],"war_exhaustion")*.4-real(countries[a],"war_exhaustion")*.15;json returns=json::array();if(list_returns)for(const auto& p:provinces.items())if((str(p.value(),"owner")==a||str(p.value(),"owner")==b)&&(controller(p.value())==a||controller(p.value())==b)&&controller(p.value())!=str(p.value(),"owner")&&!selected.count(p.key()))returns.push_back(p.key());
        std::ostringstream explanation;if(force_accept)explanation<<"Testing override: AI accepts valid player terms. ";if(unconditional)explanation<<"Unconditional surrender: all valid demands are accepted. ";explanation<<std::fixed<<std::setprecision(1)<<"Net demand "<<demand<<"; AI budget "<<budget<<" (war score "<<std::showpos<<score<<std::noshowpos<<", exhaustion, peace tolerance and "<<duration_desire<<" from "<<war_days<<" days of war).";
        return {{"ok",true},{"accepted",unconditional||force_accept||demand<=budget},{"values",values},{"costs",costs},{"nation_plans",plans},{"net_demand",money(demand)},{"acceptance_budget",money(budget)},{"war_days",war_days},{"duration_desire",money(duration_desire)},{"explanation",explanation.str()},{"returns",returns},{"unconditional",unconditional},{"force_accept",force_accept}};
    }catch(const std::exception& e){return failed(std::string("Invalid peace offer: ")+e.what());}
}

inline json peace_commit(json& w,const json& offer,int month_index,bool unconditional=false,bool force_accept=false){
    using namespace peace_detail;const auto preview=peace_preview(w,offer,unconditional,force_accept);if(!preview.value("ok",false))return preview;if(!preview.value("accepted",false))return failed(str(preview,"explanation"));if(month_index<0)return failed("Invalid peace payment month.");
    try {json staged=w;peace_initialize(staged);const auto a=offer["parties"][0].get<std::string>(),b=offer["parties"][1].get<std::string>();const auto ended=ended_pairs(w,a,b);std::set<std::string> parties{a,b};for(const auto& key:ended){const auto& wi=object(object(object(w,"military"),"wars"),key);parties.insert(str(wi,"a"));parties.insert(str(wi,"b"));}
        exchange_maps(staged,offer,a,b);
        for(const auto& payer:{a,b}){const auto recipient=payer==a?b:a;const auto& terms=offer["concessions"][payer];auto& from=staged["countries"][payer];auto& to=staged["countries"][recipient];const auto gold=terms["gold"].get<long long>();from["treasury"]=real(from,"treasury")-gold;to["treasury"]=real(to,"treasury")+gold;
            for(const auto& item:terms["goods"].items()){const auto amount=item.value().get<long long>();from["resources"][item.key()]=real(from["resources"],item.key())-amount;to["resources"][item.key()]=real(to["resources"],item.key())+amount;}
            for(const auto& pv:terms["provinces"]){auto& p=staged["provinces"][pv.get<std::string>()];const auto& conflict=object(object(object(w,"military"),"wars"),pair(payer,recipient));
                const bool core=title(w,p,"cores",recipient),claim=title(w,p,"claims",recipient);
                const double factor=str(conflict,"casus_belli")=="reconquest"&&core?.5:(!claim&&!core?2.:1.);
                systems::reputation(staged,recipient,.5,development(p)*factor);p["owner"]=recipient;refresh_social_status(p);}
            const auto& nations=preview["nation_plans"][payer];for(const auto& assignment:nations["assignments"].items()){auto& p=staged["provinces"][assignment.key()];p["owner"]=assignment.value();refresh_social_status(p);const auto prior=controller(w["provinces"][assignment.key()]);if(prior==a||prior==b)p["controller"]=assignment.value();}
            const auto amount=terms["reparations"].get<long long>();if(amount)staged["peace"]["obligations"].push_back({{"payer",payer},{"recipient",recipient},{"amount",amount},{"remaining",terms["months"]},{"paid",0},{"arrears",0},{"next_month",month_index+1}});
        }
        for(const auto& item:w["provinces"].items()){const auto prior=str(item.value(),"owner"),host=controller(item.value());if((prior==a||prior==b)&&(host==a||host==b))staged["provinces"][item.key()]["controller"]=str(staged["provinces"][item.key()],"owner");}
        for(auto& p:staged["provinces"].items())if(ended.count(pair(str(p.value(),"owner"),controller(p.value()))))p.value()["controller"]=str(p.value(),"owner");
        mobilization::daily(staged,ended);
        const double result_score=war_score(w,a,b);
        if(str(staged,"id")=="japan_1400"){
            const int today=day(staged);
            for(const auto& nation:parties)if(staged["countries"].contains(nation))
                staged["countries"][nation]["jp_last_peace"]=today;
            if(std::abs(result_score)>=10)
                staged["countries"][result_score>0?a:b]["jp_last_war_won"]=today;
            for(const auto& payer:{a,b})for(const auto& id:offer["concessions"][payer]["provinces"]){
                auto& p=staged["provinces"][id.get_ref<const std::string&>()];
                p["jp_last_cession"]=today;
                p["jp_cession_recipient"]=str(p,"owner");
            }
        }
        if(std::abs(result_score)>=10){systems::reputation(staged,result_score>0?a:b,5,0);systems::reputation(staged,result_score>0?b:a,-5,0);}
        if(staged.contains("world_systems"))systems::refresh_religion(staged);
        if(jp_service::enabled(staged)){
            const double net=real(preview,"net_demand");
            if(std::abs(net)>.001||std::abs(result_score)>=10){const auto victor=std::abs(net)>.001?(net>0?a:b):(result_score>0?a:b);jp_service::defeat(staged,w,victor,victor==a?b:a);}
            // Secondary parties can be annexed by core returns/liberations too.
            for(const auto& loser:parties)if(jp_service::owns(w,loser)&&!jp_service::owns(staged,loser)){
                std::map<std::string,int> gains;for(const auto& [id,p]:w["provinces"].items())if(str(p,"owner")==loser)++gains[str(staged["provinces"][id],"owner")];
                std::string victor;int greatest=0;for(const auto& [tag,n]:gains)if(tag!=loser&&tag!="Neutral"&&n>greatest){victor=tag;greatest=n;}if(!victor.empty())jp_service::defeat(staged,w,victor,loser);
            }
        }
        military_reconcile_capitals(staged);
        military_cleanup_inactive_countries(staged, &parties);
        prepare_military(staged,w,ended,parties);
        for(const auto& payer:{a,b})for(const auto& tagv:preview["nation_plans"][payer]["liberated"]){const auto tag=tagv.get<std::string>();if(staged.contains("nation")&&staged["nation"].contains("subjects"))staged["nation"]["subjects"].erase(tag);staged["military"]["subjects"].erase(tag);staged["countries"][tag].erase("overlord");staged["countries"][tag].erase("subject_kind");staged["countries"][tag]["eliminated"]=false;staged["military"]["relations"][pair(payer,tag)]["truce_until"]=day(staged)+730;event(staged,"Liberated "+tag+" from "+payer+".");}
        for(const auto& payer:{a,b}){
            const auto recipient=payer==a?b:a;const auto& terms=offer["concessions"][payer];
            for(const auto& v:terms.value("release_subjects",json::array())){const auto tag=v.get<std::string>();
                if(capital(staged,tag).empty())return failed("A released subject must retain territory.");
                staged["nation"]["subjects"].erase(tag);staged["military"]["subjects"].erase(tag);
                staged["countries"][tag].erase("overlord");staged["countries"][tag].erase("subject_kind");
                staged["military"]["relations"][pair(payer,tag)]["truce_until"]=day(staged)+730;
            }
            if(terms.value("tributary",false)||terms.value("vassalization",false)){
                if(capital(staged,payer).empty()||capital(staged,recipient).empty())return failed("A tributary treaty cannot annex either party.");
                auto established=nation_establish_subject_ready(staged,recipient,payer,terms.value("vassalization",false)?"vassal":"tributary",day(staged));
                if(!established.value("ok",false))return established;
                staged["military"]["subjects"][payer]=staged["nation"]["subjects"][payer];
            }
        }
        for(const auto& payer:{a,b})if(offer["concessions"][payer].value("take_mandate",false)){
            const auto recipient=payer==a?b:a;
            if(capital(staged,recipient).empty())return failed("The new Emperor must retain a realm.");
            for(const auto ledger:{"nation","military"}){
                auto& contracts=staged[ledger]["subjects"];contracts.erase(recipient);
                for(auto& contract:contracts)if(str(contract,"overlord")==payer&&str(contract,"kind")=="tributary")contract["overlord"]=recipient;
            }
            staged["countries"][recipient].erase("overlord");staged["countries"][recipient].erase("subject_kind");
            for(auto& c:staged["countries"].items())if(str(object(object(staged["nation"],"subjects"),c.key()),"overlord")==recipient)c.value()["overlord"]=recipient;
            // The seal changes hands, but taxes already collected and local
            // orders remain attached to the districts for the rest of the year.
            auto previous=std::move(staged["mandate_state"]);
            staged["mandate_state"]={{"holder",recipient},{"value",75.},{"reforms",0},{"last_month",month_index},{"tributary_provinces",json::object()}};
            auto& mandate=staged["mandate_state"];
            if(previous.contains("call_until"))mandate["call_until"]=previous["call_until"];
            for(const auto field:{"commissions","call_contributors"}){
                for(const auto& [district,entry]:object(previous,field).items()){
                    const auto& contract=object(object(staged["nation"],"subjects"),district);
                    if(str(contract,"overlord")==recipient && str(contract,"kind")=="tributary" &&
                       entry.value("term",-1)==contract.value("since_day",0))
                        mandate[field][district]=entry;
                }
            }
            country_law_effects(staged,payer);country_law_effects(staged,recipient);
            event(staged,recipient+" received the Mandate of Heaven; imperial reforms reset, Mandate 75.");
        }
        state_finance::refresh_authority(staged);
        // A peace can move both provinces and armies. Build one fresh census
        // after all transfers instead of scanning the map twice per realm.
        const ProvinceOwners realms(staged.at("provinces"));
        const auto upkeep=military_detail::upkeep_by_owner(staged);
        for(auto& [tag,c]:staged["countries"].items()){
            const auto& owned=realms.owned(tag);
            const auto cost=upkeep.find(tag);
            c["monthly_army_upkeep"]=cost==upkeep.end()?0.:std::ceil(cost->second-1e-9);
            const auto cap=limits(staged,tag,&owned);
            c["manpower_capacity"]=cap.first;
            c["manpower_daily"]=cap.second;
            c["army_capacity"]=force_capacity(staged,tag,&owned);
        }
        event(staged,"Peace between "+a+" and "+b+": "+str(preview,"explanation"));w=std::move(staged);auto out=result(true,"Peace settlement committed.");out["preview"]=preview;out["ended_wars"]=ended;return out;
    }catch(const std::exception& e){return failed(std::string("Peace settlement was not applied: ")+e.what());}
}

inline json peace_validate_obligations(const json& w){
    using namespace peace_detail;const auto& p=object(w,"peace");auto oi=p.find("obligations");if(oi==p.end())return result(true,"No reparations.");if(!oi->is_array())return failed("Invalid peace obligations.");for(const auto& o:*oi){if(!o.is_object())return failed("Invalid peace installment.");const auto payer=str(o,"payer"),recipient=str(o,"recipient");if(payer==recipient||!known(w,payer)||!known(w,recipient))return failed("Invalid peace parties.");for(const std::string key:{"amount","remaining","paid","arrears","next_month"}){long long v=0;if(!nonnegative(o,key,v))return failed("Invalid peace installment.");}if(o["remaining"].get<long long>()>60)return failed("Invalid peace installment duration.");}return result(true,"Peace obligations are valid.");
}

inline json peace_validate_state(const json& w){
    using namespace peace_detail;if(!w.contains("peace"))return result(true,"No saved peace state.");const auto& p=w["peace"];if(!p.is_object())return failed("Invalid saved peace state.");const auto obligations=peace_validate_obligations(w);if(!obligations.value("ok",false))return obligations;if(!p.contains("ai"))return result(true,"Peace state is valid.");const auto& ai=p["ai"];if(!ai.is_object())return failed("Invalid AI peace clock.");long long last=-1;if(ai.contains("last_day")&&(!integer(ai["last_day"],last)||last< -1))return failed("Invalid AI peace clock.");
    for(const std::string field:{"defeated_since","surrenders"})if(ai.contains(field)){if(!ai[field].is_object())return failed("Invalid AI surrender records.");for(const auto& item:ai[field].items()){const auto victor=str(item.value(),"victor");const std::string time_key=field=="defeated_since"?"since":"day";long long time=0;if(!known(w,item.key())||!item.value().is_object()||!known(w,victor)||victor==item.key()||!nonnegative(item.value(),time_key,time)||time>last)return failed("Invalid AI surrender record.");}}
    return result(true,"Peace state is valid.");
}

inline json peace_pay_reparations(json& w,int month_index){
    using namespace peace_detail;auto check=peace_validate_obligations(w);if(!check.value("ok",false))return check;if(month_index<0)return failed("Invalid peace payment month.");bool due=false;for(const auto& o:array(object(w,"peace"),"obligations"))if(o["remaining"].get<long long>()>0&&month_index>=o["next_month"].get<long long>())due=true;if(!due){auto out=result(true,"No peace installments are due.");out["payments"]=json::array();return out;}try {json staged=w;peace_initialize(staged);json payments=json::array();for(auto& o:staged["peace"]["obligations"]){while(o["remaining"].get<long long>()>0&&month_index>=o["next_month"].get<long long>()){
        const auto payer=str(o,"payer"),recipient=str(o,"recipient");auto& from=staged["countries"][payer];auto& to=staged["countries"][recipient];const double balance=real(from,"treasury");if(!std::isfinite(balance)||!std::isfinite(real(to,"treasury")))return failed("Invalid national balance for reparations.");const auto amount=o["amount"].get<long long>();const auto paid=static_cast<long long>(std::min(static_cast<long double>(amount),std::floor(static_cast<long double>(std::max(0.,balance)))));from["treasury"]=money(balance-paid);to["treasury"]=money(real(to,"treasury")+paid);o["paid"]=o["paid"].get<long long>()+paid;o["arrears"]=o["arrears"].get<long long>()+amount-paid;o["remaining"]=o["remaining"].get<long long>()-1;const auto due=o["next_month"].get<long long>();o["next_month"]=due+1;payments.push_back({{"payer",payer},{"recipient",recipient},{"amount",paid},{"month",due}});event(staged,payer+" paid "+std::to_string(paid)+" gold to "+recipient+" in peace reparations.");
    }}if(!payments.empty())w=std::move(staged);auto out=result(true,"Peace installments processed.");out["payments"]=payments;return out;}catch(const std::exception& e){return failed(std::string("Peace installments were not applied: ")+e.what());}
}

inline json peace_build_ai_offer(const json& w,const std::string& winner,const std::string& loser,bool unconditional=false){
    using namespace peace_detail;json offer=peace_empty_offer(winner,loser);
    if(mandate_effects::challenge(w,winner,loser)){auto mandate=offer;mandate["concessions"][loser]["take_mandate"]=true;if(peace_preview(w,mandate,unconditional,false,false).value("accepted",false))return mandate;}
    if(jp_service::enabled(w))for(const auto& company:object(object(w,"ronin_court"),"companies")){
        const auto origin=str(company,"origin");if(str(company,"employer")!=winner||str(company,"contract")!="promise"||company.value("restored",false))continue;
        const auto candidates=core_candidates(w,loser);
        const bool possible=object(candidates,"dormant").contains(origin);
        if(!possible)continue;
        auto release=offer;release["concessions"][loser]["liberate"].push_back(origin);
        if(peace_preview(w,release,unconditional,false,false).value("accepted",false))return release;
    }
    // AI uses the same validated terms as the player, never edits contracts directly.
    if(!subjects(w).contains(winner)&&!subjects(w).contains(loser)&&war_score(w,winner,loser)>=90.){
        auto tributary=offer;tributary["concessions"][loser]["tributary"]=true;
        if(peace_preview(w,tributary,unconditional,false,false).value("accepted",false))return tributary;
    }
    const auto subject_candidates=peace_subject_candidates(w,loser);
    for(const auto& [subject,spec]:subject_candidates.items()){
        if(nation_liberty_desire(w,subject).value("value",0.)<50.)continue;
        auto release=offer;release["concessions"][loser]["release_subjects"].push_back(subject);
        if(peace_preview(w,release,unconditional,false,false).value("accepted",false))return release;
    }
    std::vector<std::pair<double,std::string>> choices;const auto& ps=object(w,"provinces");
    for(const auto& item:ps.items())if(str(item.value(),"owner")==loser&&(controller(item.value())==winner||(unconditional&&controller(item.value())==loser))){const auto& p=item.value();const double dev=development(p),income=real(p,"base_income")+dev;bool adjacent=false;for(const auto& nv:array(p,"neighbors"))if(nv.is_string()&&str(object(ps,nv.get<std::string>()),"owner")==winner)adjacent=true;const auto good=str(p,"resource","food");const double desire=income*3.+dev*4.+building_count(p)*3.+8.*adjacent+20.*(capital(w,loser)==item.key())+real(prices(w),good,1.)*std::max(0.,8.-real(object(object(object(w,"countries"),winner),"resources"),good))/8.;choices.push_back({desire,item.key()});}
    std::sort(choices.begin(),choices.end(),[](const auto& a,const auto& b){return a.first!=b.first?a.first>b.first:a.second<b.second;});auto& terms=offer["concessions"][loser];
    // Internal bids only need acceptance. The final commit still builds and
    // validates the full list of occupied provinces to return.
    auto accepted=[&](){return peace_preview(w,offer,unconditional,false,false).value("accepted",false);};
    for(const auto& choice:choices){terms["provinces"].push_back(choice.second);if(!accepted())terms["provinces"].erase(terms["provinces"].end()-1);}
    const double balance=std::max(0.,real(object(object(w,"countries"),loser),"treasury"));long long gold=static_cast<long long>(std::min(std::floor(balance/4.),std::max(0.,std::trunc(war_score(w,winner,loser))*2.)));terms["gold"]=gold;while(gold&&!accepted()){gold=std::max(0LL,gold-5);terms["gold"]=gold;}if(useful_maps(w,loser,winner)){terms["demand_maps"]=true;if(!accepted())terms["demand_maps"]=false;}return accepted()?offer:json();
}

inline json peace_ai_step(json& w,const std::string& human,int month_index,
                          const std::set<std::string>* active_realms=nullptr){
    using namespace peace_detail;const auto valid=peace_validate_state(w);if(!valid.value("ok",false))return valid;if(month_index<0)return failed("Invalid peace payment month.");peace_initialize(w);auto payments=peace_pay_reparations(w,month_index);if(!payments.value("ok",false))return payments;auto& ai=w["peace"]["ai"];const int today=day(w);auto out=result(true,"AI peace processed.");out["payments"]=payments["payments"];out["new_surrenders"]=json::array();out["settlements"]=json::array();if(number(ai,"last_day",-1)==today)return out;ai["last_day"]=today;
    const auto& military = object(w,"military");
    const auto& relations = object(military,"relations");
    std::vector<std::string> wars;
    for (const auto& entry : object(military,"wars").items())
        if (entry.value().value("active",false)) wars.push_back(entry.key());
    if (wars.empty() && ai["surrenders"].empty() && ai["defeated_since"].empty()
        && object(object(w,"nation"),"rebellions").empty()
        && std::none_of(relations.begin(),relations.end(),[](const auto& relation){return str(relation,"status")=="war";}))
        return out;
    { // Observation is read-only with respect to ownership; settlements below
      // must run after this scope releases its capital and personnel indexes.
    // Most Japanese clans have troops. Defer capital lookup to the few
    // surrender candidates, avoiding the full military supply index.
    const bool japan=str(w,"id")=="japan_1400";
    std::optional<CapitalScope> capital_scope;
    if(!japan)capital_scope.emplace(w);
    auto personnel = men_by_owner(w);
    std::vector<std::string> owners;for(const auto& country:w["countries"].items())if(country.key()!=human&&!neutral(country.key())&&!is_military_subject(str(object(subjects(w),country.key()),"kind")))owners.push_back(country.key());
    for(const auto& owner:owners){
        if(ai["surrenders"].contains(owner)){const auto victor=str(ai["surrenders"][owner],"victor");if(!war(w,owner,victor)){ai["surrenders"].erase(owner);ai["defeated_since"].erase(owner);w["countries"][owner]["unconditional_surrender"]=false;w["countries"][owner].erase("surrender_to");}else continue;}
        // A dormant tag cannot have a captured capital. Avoid looking for
        // one across all provinces on each day of every war.
        if(personnel[owner]>0 || (active_realms && !active_realms->count(owner))){
            ai["defeated_since"].erase(owner);
            continue;
        }
        const auto cap=capital(w,owner);
        const auto captor=cap.empty()?"":controller(object(object(w,"provinces"),cap));
        // Rebel control counts as hostile for movement, but Neutral cannot
        // negotiate peace or appear as the victor of a surrender.
        if(cap.empty()||captor.empty()||(japan&&!known(w,captor))||captor==owner||!war(w,owner,captor)){ai["defeated_since"].erase(owner);continue;}auto& record=ai["defeated_since"][owner];if(!record.is_object()||str(record,"victor")!=captor)record={{"victor",captor},{"since",today}};
        if(today-number(record,"since")>=3){ai["surrenders"][owner]={{"victor",captor},{"day",today}};w["countries"][owner]["unconditional_surrender"]=true;w["countries"][owner]["surrender_to"]=captor;json notice={{"victor",captor},{"loser",owner},{"day",today},{"requires_player_terms",captor==human}};out["new_surrenders"].push_back(notice);event(w,owner+" unconditionally surrendered to "+captor+" after 3 days without armies while its capital was occupied.");}
    }}
    for(const auto& key:wars){if(!w["military"]["wars"].contains(key)||!w["military"]["wars"][key].value("active",false))continue;const auto wi=w["military"]["wars"][key];auto a=str(wi,"a"),b=str(wi,"b");if(a==human||b==human||is_military_subject(str(object(subjects(w),a),"kind"))||is_military_subject(str(object(subjects(w),b),"kind")))continue;const bool forced=peace_unconditional(w,a,b)||peace_unconditional(w,b,a);const int first=number(object(object(w,"countries"),a),"index",military_ai_pay_day(a)),second=number(object(object(w,"countries"),b),"index",military_ai_pay_day(b));if(!forced&&(today-number(wi,"start_day")<30||(today+first+second)%7))continue;double score=war_score(w,a,b);if(peace_unconditional(w,b,a)||(!forced&&score<0.)){std::swap(a,b);score=-score;}if(!forced&&std::abs(score)<15.&&std::max(real(object(object(w,"countries"),a),"war_exhaustion"),real(object(object(w,"countries"),b),"war_exhaustion"))<25.)continue;
        const auto offer=peace_build_ai_offer(w,a,b,forced);if(offer.is_null())continue;const auto settled=peace_commit(w,offer,month_index,forced);if(settled.value("ok",false))out["settlements"].push_back({{"winner",a},{"loser",b},{"offer",offer},{"unconditional",forced}});
    }return out;
}
} // namespace wc
