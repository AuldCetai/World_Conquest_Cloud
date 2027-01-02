#pragma once
#include "value_requirements.hpp"
#include "japan_units.hpp"
#include "japan_irrigation.hpp"
#include "japan_land_use.hpp"
#include "japan_shogunate.hpp"
#include "world_systems.hpp"
#include "province_index.hpp"
#include "trade_merchants.hpp"
#include "trade_road_bonus.hpp"
#include "japan_maritime_trade.hpp"
#include "japan_dutch_settlement.hpp"
// Native C++17 port of v235 core/trade_type1. No Python runtime is used.
// Monetary arithmetic, simultaneous offers, labor reservations and monthly
// receipts follow the original value-economy-1 model. Public state is JSON.
// Province: owner/controller tags, habitable, market, x/y, urban/rural integer
// populations, buildings{kind:level}, optional building_order insertion array.
// Country: treasury, budget, stability, government.income_modifier, income_bonus,
// monthly_army_upkeep. Construction lives at world.building_projects[p][kind].
// Economy receipts/preferences live at world.economy and serialize directly.
#include <nlohmann/json.hpp>
#include "social_status.hpp"
#include <algorithm>
#include <cmath>
#include <array>
#include <cstdint>
#include <unordered_map>
#include <limits>
#include <map>
#include <set>
#include <stdexcept>
#include <string>
#include <utility>
#include <vector>

namespace wc {
using json = nlohmann::json;

namespace economy_detail {
inline const json& object(const json& parent, const std::string& field) {
    static const json empty = json::object();
    if (!parent.is_object()) return empty;
    auto it = parent.find(field);
    return it != parent.end() && it->is_object() ? *it : empty;
}
inline double num(const json& value, double fallback = 0.) {
    if (!value.is_number()) return fallback;
    double v = value.get<double>();
    return std::isfinite(v) ? v : fallback;
}
inline double num(const json& parent, const std::string& field, double fallback = 0.) {
    auto it = parent.is_object() ? parent.find(field) : parent.end();
    return it == parent.end() ? fallback : num(*it, fallback);
}
inline std::string str(const json& value, const std::string& fallback = "") {
    return value.is_string() ? value.get<std::string>() : fallback;
}
inline std::string str(const json& parent, const std::string& field, const std::string& fallback) {
    auto it = parent.is_object() ? parent.find(field) : parent.end();
    return it == parent.end() ? fallback : str(*it, fallback);
}
inline bool flag(const json& parent, const std::string& field, bool fallback = false) {
    auto it = parent.is_object() ? parent.find(field) : parent.end();
    return it != parent.end() && it->is_boolean() ? it->get<bool>() : fallback;
}
inline int integer(const json& parent, const std::string& field, int fallback = 0) {
    return static_cast<int>(num(parent, field, static_cast<double>(fallback)));
}
inline const json& tech_effects(const json& world,const std::string& tag) {
    static const json empty=json::object();
    if(str(world,"id","")!="japan_1400") return empty;
    return object(object(object(world,"countries"),tag),"jp_tech_effects");
}
// The campaign stores the sum of permanent percentage points per key.
// Resource-specific mine bonuses add to, rather than compound with, industry.
inline double production_factor(const json& tech,const json& p,const std::string& building,const json& spec) {
    if(tech.empty()) return 1.;
    double pct=0.;
    if(building=="Farm" || building=="Irrigated Rice" || building=="Wineyard" || building=="Fishery") pct=num(tech,"agriculture_output_pct");
    else if(building=="Mine" || building=="Lumber Camp" || num(spec,"craft_levels")>0.) {
        pct=num(tech,"industry_output_pct");
        if(building=="Mine") {
            const auto good=str(p,"resource","");
            if(good=="iron") pct+=num(tech,"iron_output_pct");
            if(good=="silver") pct+=num(tech,"silver_output_pct");
        }
    }
    return std::max(0.,1.+pct*.01);
}
inline constexpr int japan_trade_cap_pct=50;
inline double trade_rate(const json& model,const std::string& tag) {
    if(str(model,"map_id","")!="japan_1400") return 0.;
    const auto& nation=object(object(model,"nations"),tag);
    return .01*(num(object(nation,"jp_tech_effects"),"trade_income_pct")+num(nation,"jp_event_trade_pp")+num(nation,"history_trade_pp")+num(nation,"jp_court_trade_pp")+
        std::clamp(num(nation,"maritime_trade_pp"),0.,double(jp_maritime::trade_limit))+
        std::clamp(num(nation,"building_trade_pct"),0.,double(japan_trade_cap_pct)));
}
inline bool habitable(const json& p) {
    if (p.contains("habitable")) return flag(p,"habitable",false);
    std::string terrain = str(p,"terrain","");
    return terrain != "Ocean" && terrain != "Sea Zone" && !flag(p,"impassable") && !flag(p,"uninhabited");
}
inline const std::string& owner(const json& p) { return province_owner(p); }
inline bool controlled(const json& p) {
    const auto host = p.find("controller");
    return host == p.end() || !host->is_string() || host->get_ref<const std::string&>() == owner(p);
}
inline const json& levels(const json& p) {
    if(p.contains("buildings") && p["buildings"].is_object() && p.contains("urban") && p.contains("rural")) return p["buildings"];
    const auto& nested = object(p,"trade_type_1");
    return nested.contains("levels") ? object(nested,"levels") : object(p,"buildings");
}
inline int building_trade_pct(const json& p,const json& catalog) {
    if(!controlled(p) || !habitable(p))return 0;
    int total=0;
    for(const auto& [key,level]:levels(p).items()) {
        const auto& spec=object(catalog,key);
        if(integer(spec,"trade_bonus_pct")>0)
            total+=int(std::clamp(num(level),0.,double(japan_trade_cap_pct)));
    }
    return std::min(total,japan_trade_cap_pct);
}
inline std::vector<std::string> building_keys(const json& p) {
    std::vector<std::string> out;std::set<std::string> seen;
    auto order=p.find("building_order");
    if(order!=p.end()&&order->is_array()) for(const auto& key:*order) {
        auto s=str(key);if(levels(p).contains(s)&&seen.insert(s).second) out.push_back(s);
    }
    for(auto it=levels(p).begin();it!=levels(p).end();++it) if(seen.insert(it.key()).second) out.push_back(it.key());
    return out;
}
inline double coordinate(const json& p, bool y) {
    if (p.contains(y ? "y" : "x")) return num(p,y ? "y" : "x");
    auto it=p.find("position");
    if (it!=p.end() && it->is_array() && it->size()>=2) return num((*it)[y?1:0]);
    return 0.;
}
inline bool contains_tag(const json& values, const std::string& tag) {
    if (values.is_array()) for (const auto& v:values) if (str(v)==tag) return true;
    return false;
}
inline bool at_war(const json& world, const std::string& a, const std::string& b) {
    if (a==b) return false;
    const auto& relations=object(world,"relations");
    for (const auto& key : {a+":"+b,b+":"+a,a+"|"+b,b+"|"+a,a+">"+b,b+">"+a}) {
        auto it=relations.find(key);
        if (it!=relations.end()) {
            std::string state=it->is_object()?str(*it,"status",""):str(*it);
            if (state=="war" || state=="hostile") return true;
        }
    }
    auto nested=relations.find(a);
    if (nested!=relations.end() && nested->is_object() && nested->contains(b) && str((*nested)[b])=="war") return true;
    const auto& country=object(object(world,"countries"),a);
    if (contains_tag(country.value("at_war",json::array()),b) || contains_tag(country.value("wars",json::array()),b)) return true;
    const auto& military=object(world,"military");
    const json* wars=nullptr;
    if (military.contains("wars")) wars=&military["wars"];
    else if (world.contains("wars")) wars=&world["wars"];
    if (wars && (wars->is_object() || wars->is_array())) for (const auto& war:*wars) {
        if (!war.is_object() || !flag(war,"active",true)) continue;
        std::string attacker=str(war,"attacker",""), defender=str(war,"defender",str(war,"target",""));
        if ((attacker==a && defender==b)||(attacker==b && defender==a)) return true;
        auto sides=war.find("sides");
        if (sides!=war.end() && contains_tag(*sides,a) && contains_tag(*sides,b)) return true;
    }
    return false;
}
inline const json& prefs(const json& world) {
    const auto& state=object(world,"economy");
    return state.contains("preferences") ? object(state,"preferences") : object(world,"trade_preferences");
}
inline void require_number(const json& p,const std::string& k,double low=0.) {
    auto it=p.find(k);
    if(it==p.end() || !it->is_number() || !std::isfinite(it->get<double>()) || it->get<double>()<low)
        throw std::invalid_argument("Invalid economic number: "+k);
}
} // namespace economy_detail
#include "historic_trade.inc.hpp"

// Python's round(x,2) rounds the exact binary value, not x*100 rounded first.
// The 53-bit binary significand times100 fits uint64_t; this also works on MSVC
// where long double has no extra precision. Halfway cases use ties-to-even.
inline double economy_money(double value) {
    if (!std::isfinite(value)) throw std::invalid_argument("Nonfinite ducat amount");
    if (value==0.) return value;
    const bool negative=std::signbit(value);
    double magnitude=std::fabs(value);
    if (magnitude>9.e15) return value; // cents are below double resolution here.
    int exponent=0;
    double fraction=std::frexp(magnitude,&exponent);
    std::uint64_t significand=static_cast<std::uint64_t>(std::ldexp(fraction,53));
    std::uint64_t product=significand*100ULL, rounded=0;
    int shift=53-exponent;
    if (shift>=64) rounded=0;
    else if (shift>0) {
        rounded=product>>shift;
        const auto remainder=product-(rounded<<shift);
        const auto half=std::uint64_t{1}<<(shift-1);
        if (remainder>half || (remainder==half && (rounded&1ULL))) ++rounded;
    } else rounded=product<<(-shift);
    double result=static_cast<double>(rounded)/100.;
    return negative?-result:result;
}

// Overlay Japan's local catalogue once per campaign, after the Harbor's
// market-priced output and the Academy rules have been loaded.
inline void economy_japan_buildings(json& config) {
    auto& catalog=config["buildings"];
    for(const auto& [id,changes]:economy_detail::object(config,"japan_buildings").items()){
        if(id=="Harbor" && !catalog.contains(id))catalog[id]=config.at("japan_harbor");
        if(id=="Academy" && !catalog.contains(id))catalog[id]=config.at("japan_academy");
        catalog[id].update(changes);
    }
}

inline double workforce_available(const json& p,const std::string& kind) {
    using namespace economy_detail;
    if(kind=="elite") {
        if(p.contains("elite"))return num(p,"elite");
        const auto& d=object(p,"demographics");const auto it=d.find("social_counts");
        if(it!=d.end()&&it->is_binary()){const auto pair=json::from_msgpack(it->get_binary());return num(pair.at(0),"Elite");}
        return num(object(d,"social_counts"),"Elite");
    }
    return num(p,kind);
}
inline json labor_used(const json& province,const json& config) {
    using namespace economy_detail;
    json result={{"urban",0},{"rural",0},{"elite",0}};
    const auto& catalog=object(config,"buildings");
    for (auto it=levels(province).begin();it!=levels(province).end();++it) {
        auto spec=catalog.find(it.key());
        if (spec==catalog.end()) continue;
        auto kind=str(*spec,"workforce","urban");
        result[kind]=result.value(kind,0LL)+static_cast<long long>(num(*spec,"workers")*num(it.value()));
    }
    return result;
}

// A conversion keeps the original Farm and its workforce until completion.
// Only then do the 300 rice workers take over, freeing the other 700.
inline bool rice_conversion(const std::string& building,const json& job) {
    return building=="Irrigated Rice" && economy_detail::flag(job,"converts_farm");
}

// In Japan a disaster or migration may leave a previously legal job vacant.
// Only jobs that already existed (including reservations) can be short-staffed.
// Normal construction still checks the real local population.
inline void japan_record_vacancies(json& p,const json& config,const std::string& id,const json& world) {
    using namespace economy_detail;
    auto needed=labor_used(p,config);
    for(const auto& [key,job]:object(object(world,"building_projects"),id).items()){
        if(rice_conversion(key,job))continue;
        const auto& spec=object(object(config,"buildings"),key);
        const auto kind=str(spec,"workforce","urban");
        needed[kind]=integer(needed,kind)+integer(spec,"workers");
    }
    p.erase("jp_vacancies");
    for(const auto& kind:{"urban","rural","elite"})if(num(needed,kind)>workforce_available(p,kind))
        p["jp_vacancies"][kind]=int(num(needed,kind)-workforce_available(p,kind));
}

inline void japan_record_vacancies(json& world,const json& config,const std::string& id) {
    japan_record_vacancies(world.at("provinces").at(id),config,id,world);
}

inline bool valid_labor(const json& p,const json& labor,const std::string& kind,bool japan){
    using namespace economy_detail;
    const auto gap=num(labor,kind)-workforce_available(p,kind);
    if(gap<=0.)return true;
    const auto& vacancies=object(p,"jp_vacancies");
    const auto& service=object(p,"service_vacancies");
    return (japan && vacancies.contains(kind) && vacancies.at(kind).is_number_integer() && gap<=num(vacancies,kind)) ||
        (p.contains("levy_cooldown_until") && service.contains(kind) && service.at(kind).is_number_integer() && num(service,kind)>=0 && gap<=num(service,kind));
}

inline double local_development(const json& p) {
    using namespace economy_detail;const auto& d=object(p,"development");
    return num(d,"Agriculture")+num(d,"Commerce")+num(d,"Infrastructure");
}
inline double building_upkeep(const json& p,const json& spec) {
    using namespace economy_detail;
    return num(spec,"upkeep")+num(spec,"upkeep_per_development")*local_development(p);
}
inline double development_office_bonus(const json& p,const std::string& kind) {
    using namespace economy_detail;const auto& b=object(p,"buildings");double jobs=0.;
    for(const auto* name:{"Agricultural Office","Commercial Office","Public Works Office"})jobs+=1500.*num(b,name);
    if(jobs<=0.)return 0.;
    const auto office=kind=="Agriculture"?"Agricultural Office":kind=="Commerce"?"Commercial Office":"Public Works Office";
    return num(b,office)>0?.5*std::clamp(workforce_available(p,"elite")/jobs,0.,1.):0.;
}

// Separate building work (rare changes) from monthly population, weather,
// authority and occupation. Live finance and the standalone model share both.
struct ProductionBasis {
    double gross,operating,capacity,exports,crafts;
};
inline ProductionBasis production_basis(const json& province,const json& config,const json& technology,const json& labor) {
    using namespace economy_detail;
    double gross=0,operating=0,fixed_upkeep=0,capacity=0,exports=0,crafts=0;
    const bool vacancies=province.contains("jp_vacancies")||province.contains("service_vacancies");
    const auto& catalog=object(config,"buildings");
    for(const auto& key:building_keys(province)) {
        auto spec=catalog.find(key);
        if(spec==catalog.end()) continue;
        double n=num(levels(province).at(key));
        double staffed=n;
        if(num(*spec,"workers")>0){
            const auto group=str(*spec,"workforce","urban");
            const auto required=num(labor,group);
            if(required>0)staffed*=std::min(1.,workforce_available(province,group)/required);
        }
        gross+=staffed*num(*spec,"output")*production_factor(technology,province,key,*spec);
        // Whole-cent fees must not change how other buildings round half-cents.
        if(key=="Academy" || key=="River Dam" || key=="Irrigated Rice" || num(*spec,"upkeep_per_development")>0)fixed_upkeep+=n*building_upkeep(province,*spec);
        else operating+=n*building_upkeep(province,*spec);
        capacity+=staffed*num(*spec,"army_capacity"); exports+=staffed*num(*spec,"export_capacity");
        crafts+=staffed*num(*spec,"craft_levels");
    }
    return {gross,economy_money(economy_money(operating)+fixed_upkeep),capacity,exports,crafts};
}
inline double production_gross(const ProductionBasis& base,double effect,double authority,bool active) {
    return economy_money((active?base.gross:0.)*effect*std::clamp(authority/100.,0.,1.));
}

// The economy map needs only gross output. Use the same staffing, technology,
// weather, authority and rounding rules without constructing an inspector.
inline double province_gross(const json& p,const json& config,const json& technology) {
    using namespace economy_detail;
    if(!flag(p,"active",true))return 0.;
    const bool vacancies=p.contains("jp_vacancies") || p.contains("service_vacancies");
    const auto labor=labor_used(p,config);
    const auto base=production_basis(p,config,technology,labor);
    return production_gross(base,systems::effect(p,"production"),num(p,"authority",100.),true);
}

struct ProductionAmounts {
    double gross,households,upkeep,net;
};
inline ProductionAmounts price_production(const ProductionBasis& base,double population,double household_rate,
                                         double effect,double authority,bool active) {
    const double gross=production_gross(base,effect,authority,active);
    const double households=economy_money(population/1000.*household_rate);
    return {gross,households,economy_money(base.operating+households),economy_money(gross-base.operating-households)};
}

// As before, only an explicit inactive flag suppresses the standalone preview.
inline json province_economy(const json& province,const json& config,const json& technology=json()) {
    using namespace economy_detail;
    const auto labor=labor_used(province,config);
    auto base=production_basis(province,config,technology,labor);
    const auto& pop=province.contains("urban")?province:object(province,"trade_type_1");
    const bool active=flag(province,"active",true);
    auto amounts=price_production(base,num(pop,"urban")+num(pop,"rural"),num(object(config,"rules"),"household_upkeep_per_1000"),
                                  systems::effect(province,"production"),num(province,"authority",100.),active);
    return {{"gross",amounts.gross},{"operating",base.operating},{"households",amounts.households},
        {"upkeep",amounts.upkeep},{"net",amounts.net},{"army_capacity",active?base.capacity:0.},
        {"exports",active?base.exports:0.},{"crafts",active?base.crafts:0.},{"labor",labor}};
}

#include "county_accounts.inc.hpp"

inline void validate_economy_model(const json& model,bool has_aggregates=false) {
    using namespace economy_detail;
    if(str(model,"format","")!="value-economy-1") throw std::invalid_argument("Unsupported value economy format");
    for(const auto& key:{"rules","buildings","nations","regions","provinces"})
        if(!model.contains(key)||!model[key].is_object()||(model[key].empty()&&!(has_aggregates&&std::string_view(key)=="provinces")))
            throw std::invalid_argument(std::string("Missing economy model object: ")+key);
    if(!model.contains("routes")||!model["routes"].is_object()) throw std::invalid_argument("Invalid economy routes");
    if(!model.contains("month")||!model["month"].is_number_integer()||model["month"].get<long long>()<0) throw std::invalid_argument("Invalid economy month");
    const auto& rules=model["rules"];
    for(const auto& key:{"household_upkeep_per_1000","demand_per_1000","base_export_capacity","craft_bonus_per_level","maximum_craft_bonus"}) require_number(rules,key);
    if(num(rules,"maximum_craft_bonus")>.8) throw std::invalid_argument("Craft bonus cap exceeds0.8");
    for(const auto& nation:model["nations"]) require_number(nation,"treasury",-1.e15);
    for(const auto& spec:model["buildings"]) {
        std::string kind=str(spec,"workforce","");
        if(kind!="urban" && kind!="rural" && kind!="elite") throw std::invalid_argument("Invalid workforce kind");
        for(const auto& field:{"workers","output","upkeep","cost","army_capacity","export_capacity","craft_levels"}) require_number(spec,field);
        const auto name=str(spec,"name","");
        const bool self_staffed=name=="Harbor" || (str(model,"map_id","")=="japan_1400" &&
            (name=="Academy" || spec.contains("group")));
        if(!spec["workers"].is_number_integer()||num(spec,"workers")<0||(num(spec,"workers")==0 && !self_staffed)) throw std::invalid_argument("Invalid building workforce");
    }
    for(const auto& region:model["regions"]) if(!region.contains("player_controlled")||!region["player_controlled"].is_boolean()) throw std::invalid_argument("Invalid manual trade controller");
    for(const auto& p:model["provinces"]) {
        if(!model["nations"].contains(str(p,"owner",""))||!model["regions"].contains(str(p,"region",""))) throw std::invalid_argument("Unknown economy owner/region");
        if(p.contains("active")&&!p["active"].is_boolean()) throw std::invalid_argument("Invalid economic activity");
        for(const auto& key:{"urban","rural"}) if(!p.contains(key)||!p[key].is_number_integer()||num(p,key)<0) throw std::invalid_argument("Invalid population");
        for(auto it=object(p,"buildings").begin();it!=object(p,"buildings").end();++it)
            if(!model["buildings"].contains(it.key())||!it.value().is_number_integer()||num(it.value())<0) throw std::invalid_argument("Invalid building level");
        json labor=labor_used(p,model);
        for(const auto& key:{"urban","rural","elite"}) if(!valid_labor(p,labor,key,str(model,"map_id","")=="japan_1400")) throw std::invalid_argument("Insufficient province workforce");
    }
    std::map<std::string,double> shares;
    for(const auto& route:model["routes"]) {
        std::string source=str(route,"source",""),target=str(route,"target","");
        if(source==target||!model["regions"].contains(source)||!model["regions"].contains(target)) throw std::invalid_argument("Invalid trade endpoint");
        for(const auto& key:{"direction_bonus","transport_cost","risk","share"}) require_number(route,key);
        if(num(route,"risk")>1||num(route,"transport_cost")>1||num(route,"share")>100) throw std::invalid_argument("Trade coefficient out of range");
        shares[source]+=num(route,"share");
    }
    for(const auto& p:shares) if(p.second>100.0000001) throw std::invalid_argument("Export allocation exceeds100%");
}

inline double economy_route_base_factor(const json& route,const json& regions) {
    using namespace economy_detail;
    if(flag(route,"blocked")) return 0.;
    const auto& source=regions.at(str(route,"source",""));
    const auto& target=regions.at(str(route,"target",""));
    double margin=num(source,"craft_bonus")-num(target,"craft_bonus")+num(route,"direction_bonus")-num(route,"transport_cost")+num(target,"attraction_bonus");
    return std::max(0.,1.+margin)*(1.-num(route,"risk"));
}
inline double economy_route_factor(const json& route,const json& regions) {
    using namespace economy_detail;
    const double base=economy_route_base_factor(route,regions);
    const double extra=flag(route,"road_available")?std::clamp(num(route,"road_upgrade_bonus_percent")*.01,0.,.45):0.;
    const double rate=std::clamp(num(route,"road_bonus_rate"),0.,.05+extra);
    if(base>=1.)return base+(base-1.)*rate;
    // Improved roads can save freight on a losing shipment, at most to
    // break-even. Never reimburse the principal, risk or a blocked export.
    if(extra<=0 || base<=0 || flag(route,"blocked"))return base;
    const double road=num(route,"road_total_length"),sea=num(route,"road_sea_length");
    const double land_share=sea>0.?road/(road+sea):1.;
    return base+std::min(1.-base,num(route,"transport_cost")*land_share*extra*(1.-num(route,"risk")));
}

inline double economy_road_local_trade(const json& production,int tier) {
    return std::max(0.,economy_detail::num(production,"net"))*(tier==2?.20:tier==1?.10:0.);
}

// Exact standalone model boundary: useful both for fixtures and imported saves.
// Incoming value is never re-exported during this monthly forecast.
inline json economy_forecast(const json& model,json* owner_totals=nullptr,const CountyAccounts* accounts=nullptr) {
    using namespace economy_detail;
    validate_economy_model(model,accounts&&!accounts->empty());
    if(owner_totals)*owner_totals=json::object();
    const auto& rules=model["rules"];
    const bool japan=str(model,"map_id","")=="japan_1400";
    json regions=json::object(),offers=json::object(),rows=json::object(),income=json::object();
    std::map<std::string,double> incoming;
    for(auto it=model["regions"].begin();it!=model["regions"].end();++it)
        regions[it.key()]={{"population",0LL},{"gross",0.},{"upkeep",0.},{"net",0.},{"crafts",0.},
            {"export_capacity",num(rules,"base_export_capacity")},{"owners",json::object()}};
    for(auto it=model["nations"].begin();it!=model["nations"].end();++it) income[it.key()]=0.;
    for(const auto& p:model["provinces"]) {
        const auto& tech=object(object(model["nations"],owner(p)),"jp_tech_effects");
        json row=japan?province_economy(p,model,tech):province_economy(p,model);
        auto& region=regions.at(str(p,"region",""));
        region["population"]=region["population"].get<long long>()+static_cast<long long>(num(p,"urban")+num(p,"rural"));
        for(const auto& key:{"gross","upkeep","net","crafts"}) region[key]=num(region,key)+num(row,key);
        region["export_capacity"]=num(region,"export_capacity")+num(row,"exports");
        region["attraction_weight"]=num(region,"attraction_weight")+(flag(p,"active",true)?num(p,"market_attraction_bonus")*(num(p,"urban")+num(p,"rural")):0.);
        auto tag=owner(p);
        const int road=japan?japan_roads::level(p):0;
        // Visiting Dutch traders pay the province directly, outside the
        // export pool. Keep these receipts in the same snapshot as upkeep.
        const double dutch_trade=japan && flag(p,"active",true) && integer(levels(p),"Artificial Island")>0 ?
            num(object(model["buildings"],"Artificial Island"),"dutch_trade")+num(p,"dutch_bonus"):0.;
        const double local_trade=road?economy_road_local_trade(row,road)*(1.+trade_rate(model,tag)):0.;
        if(owner_totals) {
            auto& totals=*owner_totals;
            if(!totals.contains(tag))totals[tag]={{"gross",0.},{"upkeep",0.}};
            totals[tag]["gross"]=num(totals[tag],"gross")+num(row,"gross");
            totals[tag]["upkeep"]=num(totals[tag],"upkeep")+num(row,"upkeep");
            if(dutch_trade>0.)totals[tag]["trade_exact"]=num(totals[tag],"trade_exact")+dutch_trade;
            if(road>0) {
                // Freeze the bill with its owner on the same date as income.
                // Selling a province between national paydays cannot bill twice.
                auto& owner_row=totals[tag];
                owner_row["road_upkeep"]=num(owner_row,"road_upkeep")+japan_roads::upkeep(road);
                owner_row["road_local_trade"]=num(owner_row,"road_local_trade")+local_trade;
                owner_row["trade_exact"]=num(owner_row,"trade_exact")+local_trade;
            }
        }
        region["owners"][tag]=num(region["owners"],tag)+num(row,"net");
        // Local commerce reaches the owner directly. It does not inflate the
        // pool, merchant share or export capacity a second time.
        income[tag]=num(income,tag)+num(row,"net")+local_trade+dutch_trade;
    }
    if(accounts)accounts->post(model,regions,income,owner_totals);
    // Port receipts are local commerce. Keep them out of export supply and
    // freeze dues and operating costs together for staggered national paydays.
    if(japan)for(const auto& [tag,nation]:model["nations"].items()){
        if(!nation.contains("maritime_dues"))continue;
        const double dues=num(nation,"maritime_dues");
        income[tag]=num(income,tag)+dues;
        if(owner_totals){
            auto& row=(*owner_totals)[tag];
            row["trade_exact"]=num(row,"trade_exact")+dues;
            for(const auto key:{"maritime_dues","maritime_upkeep","maritime_trade_pp"})row[key]=num(nation,key);
        }
    }
    for(auto& region:regions) {
        for(const auto& key:{"gross","upkeep","net"}) region[key]=economy_money(num(region,key));
        double pool=0.;
        for(auto& v:region["owners"]) { v=economy_money(num(v)); pool+=std::max(0.,num(v)); }
        region["pool"]=pool;
        region["attraction_bonus"]=num(region,"attraction_weight")/std::max(1.,num(region,"population"));
        region["demand"]=num(region,"population")/1000.*num(rules,"demand_per_1000")*(1.+num(region,"attraction_bonus"));
        region["craft_bonus"]=std::min(num(rules,"maximum_craft_bonus"),num(region,"crafts")*num(rules,"craft_bonus_per_level"));
    }
    std::map<std::string,std::vector<std::string>> routes_by_source;
    std::map<std::string,double> factors;
    for (const auto& route : model["routes"].items()) {
        routes_by_source[str(route.value(),"source","")].push_back(route.key());
        factors[route.key()] = economy_route_factor(route.value(),regions);
    }
    std::map<std::string,int> capacity,used;
    std::set<std::string> selected,limited;
    std::map<std::string,double> requests,remaining;
    std::vector<std::string> manual,automatic;
    for(const auto& [id,route]:model["routes"].items()) {
        const auto source=str(route,"source",""),tag=str(route,"merchant_owner","");
        const auto& region=regions.at(source);
        requests[id]=0.;remaining[source]=std::min(num(region,"pool"),num(region,"export_capacity"));
        if(route.contains("merchant_capacity"))capacity[tag]=std::max(0,integer(route,"merchant_capacity"));
        if(flag(route,"blocked")||remaining[source]<=0||num(regions.at(str(route,"target","")),"demand")<=0)continue;
        if(flag(model["regions"].at(source),"player_controlled")) {
            if(num(route,"share")>0)manual.push_back(id);
        }else if(factors.at(id)>1.)automatic.push_back(id);
    }
    auto reserve=[&](const std::string& id) {
        const auto tag=str(model["routes"].at(id),"merchant_owner","");
        if(capacity.count(tag)&&used[tag]>=capacity.at(tag)){limited.insert(id);return false;}
        ++used[tag];selected.insert(id);return true;
    };
    // Explicit player allocations take priority over automatic exports. Legacy
    // overcommitted saves keep their policy, with smaller shares paused first.
    std::sort(manual.begin(),manual.end(),[&](const auto& a,const auto& b){
        const double x=num(model["routes"].at(a),"share"),y=num(model["routes"].at(b),"share");return x==y?a<b:x>y;});
    for(const auto& id:manual)if(reserve(id)) {
        const auto& r=model["routes"].at(id);requests[id]=num(regions.at(str(r,"source","")),"pool")*num(r,"share")/100.;
    }
    std::sort(automatic.begin(),automatic.end(),[&](const auto& a,const auto& b){return factors.at(a)==factors.at(b)?a<b:factors.at(a)>factors.at(b);});
    json potential=json::object();
    for(const auto& id:manual){const auto tag=str(model["routes"].at(id),"merchant_owner","");potential[tag]=integer(potential,tag)+1;}
    auto unconstrained=remaining;
    for(const auto& id:automatic) {
        const auto& r=model["routes"].at(id);const auto source=str(r,"source","");
        const double amount=std::min(unconstrained[source],num(regions.at(str(r,"target","")),"demand"));
        if(amount>0){unconstrained[source]-=amount;const auto tag=str(r,"merchant_owner","");potential[tag]=integer(potential,tag)+1;}
    }
    for(const auto& id:automatic) {
        const auto& r=model["routes"].at(id);const auto source=str(r,"source","");
        const double amount=std::min(remaining[source],num(regions.at(str(r,"target","")),"demand"));
        if(amount>0&&reserve(id)){requests[id]=amount;remaining[source]-=amount;}
    }
    for(auto ri=regions.begin();ri!=regions.end();++ri) {
        const auto& source=ri.value();
        const auto group = routes_by_source.find(ri.key());
        if (group == routes_by_source.end()) continue;
        const auto& routes = group->second;
        std::map<std::string,double> requested;
        for (const auto& id : routes) requested.emplace(id, 0.);
        for(const auto& id:routes)requested[id]=requests.at(id);
        double total=0.;for(const auto& r:requested) total+=r.second;
        double cap=std::min(num(source,"pool"),num(source,"export_capacity"));
        double scale=total?std::min(1.,cap/total):1.;
        for(const auto& id:routes) {
            const auto& r=model["routes"][id];double amount=requested[id]*scale;
            offers[id]={{"requested",requested[id]},{"offered",amount},{"factor",factors.at(id)}};
            incoming[str(r,"target","")]+=amount;
        }
    }
    for(auto it=model["routes"].begin();it!=model["routes"].end();++it) {
        const auto& route=it.value();auto sourceId=str(route,"source",""),target=str(route,"target","");
        const auto& source=regions.at(sourceId);auto row=offers.at(it.key());
        double scale=incoming[target]?std::min(1.,num(regions.at(target),"demand")/incoming[target]):1.;
        double accepted=num(row,"offered")*scale,returned=accepted*num(row,"factor"),profit=returned-accepted;
        row["accepted"]=accepted;row["returned"]=returned;row["profit"]=profit;
        const double base_factor=economy_route_base_factor(route,regions);
        row["base_factor"]=base_factor;row["base_profit"]=accepted*(base_factor-1.);
        for(const auto& [key,value]:route.items())if(key.rfind("road_",0)==0||key.rfind("historic_",0)==0)row[key]=value;
        if(flag(route,"historic_sea"))row["historic_trading"]=accepted>0.;
        row["road_bonus_income"]=japan ? accepted*(num(row,"factor")-base_factor)
            : accepted*std::max(0.,base_factor-1.)*std::clamp(num(route,"road_bonus_rate"),0.,.05);
        row["merchant_owner"]=str(route,"merchant_owner","");row["merchant_limited"]=limited.count(it.key())!=0;
        row["active"]=num(row,"offered")>0;row["income"]=returned;row["cost"]=accepted;
        row["unsold"]=num(row,"offered")-accepted;row["source"]=sourceId;row["target"]=target;
        double pool=num(source,"pool");
        const auto player=str(model,"player_tag","");
        const double player_share=pool>0?std::max(0.,num(source["owners"],player))/pool:0.;
        // Only a country's own positive trading gain earns its bonus. Do
        // not increase the export principal, subsidise losses or pay twice
        // on the separate paved-road uplift.
        const double potential=accepted*std::max(0.,base_factor-1.);
        const double player_gain=(profit+potential*trade_rate(model,player))*player_share;
        row["player_profit"]=economy_money(player_gain);
        row["player_road_bonus_income"]=economy_money(num(row,"road_bonus_income")*player_share);
        row["player_profit_exact"]=player_gain;
        row["player_road_bonus_income_exact"]=num(row,"road_bonus_income")*player_share;
        row["manual"]=flag(model["regions"].at(sourceId),"player_controlled");row["automatic"]=!flag(model["regions"].at(sourceId),"player_controlled");
        for(auto o=source["owners"].begin();o!=source["owners"].end();++o) {
            if(num(o.value())<=0 || pool<=0) continue;
            const double earned=(profit+potential*trade_rate(model,o.key()))*num(o.value())/pool;
            income[o.key()]=num(income,o.key())+earned;
            if(owner_totals) {
                auto& owner=(*owner_totals)[o.key()];
                owner["trade_exact"]=num(owner,"trade_exact")+earned;
            }
        }
        for(const auto& key:{"requested","offered","accepted","returned","profit","unsold","base_profit","road_bonus_income","income","cost"}) row[key]=economy_money(num(row,key));
        rows[it.key()]=std::move(row);
    }
    for(auto& value:income) value=economy_money(num(value));
    json usage=json::object();
    for(const auto& row:rows)if(flag(row,"active")&&!str(row,"merchant_owner","").empty()) {
        const auto tag=str(row,"merchant_owner","");usage[tag]=integer(usage,tag)+1;
    }
    return {{"regions",std::move(regions)},{"routes",std::move(rows)},{"income",std::move(income)},{"merchant_usage",std::move(usage)},{"merchant_potential",std::move(potential)}};
}

inline jp_land_use::Site japan_land_site(const json& p,const std::string& id) {
    using namespace economy_detail;
    // Expansion charts carry their survey with the province. The original
    // mainland continues to use its compiled elevation table.
    const auto& survey=object(p,"island_survey");
    if(!survey.empty()) {
        const int farms=std::clamp(integer(survey,"arable"),1,35);
        const int mines=std::clamp(integer(survey,"quarries"),0,12);
        const int agriculture=std::clamp(integer(object(p,"development"),"Agriculture"),0,5);
        const auto label=frontier::member(p) ?
            (mines>=6 ? "Highlands" : str(p,"terrain","")=="Hills" ? "Foothills" : str(p,"terrain","")=="Desert" ? "Drylands" : "Lowlands") :
            ming::member(p) ?
            (mines>=6 ? "Ming highlands" : str(p,"terrain","")=="Hills" ? "Ming foothills" : "Ming lowlands") :
            str(p,"region_pack","")=="korea" ?
            (mines>=6 ? "Korean highlands" : str(p,"terrain","")=="Hills" ? "Korean foothills" : "Korean lowlands") :
            (farms<9 ? "Coastal islet" : mines>=6 ? "Island uplands" : "Island lowlands");
        return {label,
                farms+agriculture, std::min(5,1+farms/6), mines, 0,
                mines>0 && !jp_land_use::has_deposit(str(p,"resource","")), mines==0};
    }
    return jp_land_use::survey(id,str(p,"terrain",""),str(p,"vegetation","")=="Farmlands",
                               integer(object(p,"development"),"Agriculture"),str(p,"resource",""));
}

inline void seed_economy(json& world,const json& config,bool fresh_campaign=false) {
    using namespace economy_detail;
    if(!world.contains("provinces")||!world["provinces"].is_object()) world["provinces"]=json::object();
    if(!world.contains("countries")||!world["countries"].is_object()) world["countries"]=json::object();
    const bool survey_start=fresh_campaign && str(world,"id","")=="japan_1400";
    for(auto& [id,p]:world["provinces"].items()) {
        bool inhabited=habitable(p);
        bool already_populated=p.contains("urban")&&p.contains("rural");
        const auto& old=object(p,"trade_type_1");
        if(!p.contains("urban")) p["urban"]=old.contains("urban")?old["urban"]:json(inhabited?integer(config,"initial_urban",2000)+integer(object(p,"development"),"Commerce")*1000:0);
        if(!p.contains("rural")) p["rural"]=old.contains("rural")?old["rural"]:json(inhabited?integer(config,"initial_rural",20000)+integer(object(p,"development"),"Agriculture")*1000:0);
        if(!p.contains("economy_seeded")) {
            json b=object(p,"buildings");
            if(old.contains("levels")) b=object(old,"levels");
            else if(inhabited&&(!already_populated || (fresh_campaign&&p.value("seed_workforce_buildings",false))) && (!survey_start || b.empty())) {
                int farms=integer(p,"rural")/1000;
                if(survey_start) {
                    const auto site=japan_land_site(p,id);
                    if(site.opening_mines>0) {
                        // Both buildings employ 1,000. Leave one rural crew
                        // available for the player's first construction order.
                        const int mines=std::min(farms,site.opening_mines);
                        if(mines>0) b["Mine"]=mines;
                        farms=std::max(0,farms-mines-1);
                    }
                    // Existing Japanese ports are part of the opening survey.
                    // Keep the seed-dependent workforce buildings and let
                    // saved or explicitly authored province levels stand.
                    const int port=integer(object(config,"japan_opening_harbors"),id);
                    if(port>0 && port<=10 && object(config,"_harbor_sites").contains(id) &&
                       controlled(p) && owner(p)!="Neutral")
                        b["Harbor"]=port;
                }
                b["Farm"]=farms;
                b["Smithy"]=integer(p,"urban")/200;
            }
            p["buildings"]=b;p["economy_seeded"]=true;
        }
        if(!p.contains("building_order")||!p["building_order"].is_array()) {
            p["building_order"]=json::array();
            // These are the insertion-ordered initial levels in Runtime.seed.
            for(const auto& key:{"Farm","Smithy"}) if(object(p,"buildings").contains(key)) p["building_order"].push_back(key);
            for(auto it=object(p,"buildings").begin();it!=object(p,"buildings").end();++it)
                if(it.key()!="Farm"&&it.key()!="Smithy") p["building_order"].push_back(it.key());
        }
        if(!p.contains("controller")) p["controller"]=owner(p);
    }
    for(auto& country:world["countries"]) {
        if(!country.contains("treasury")) country["treasury"]=100.;
        if(!country.contains("stability")) country["stability"]=75.;
    }
    if(!world.contains("economy")||!world["economy"].is_object()) world["economy"]=json::object();
    auto& state=world["economy"];
    if(!state.contains("schema")) state["schema"]=1;
    if(!state.contains("month")) state["month"]=nullptr;
    for(const auto& key:{"frozen","food","last_build"}) if(!state.contains(key)) state[key]=json::object();
    if(!state.contains("food_day")) state["food_day"]=nullptr;
    if(!state.contains("preferences")) state["preferences"]=object(world,"trade_preferences");
    if(!state.contains("paid")) state["paid"]=json::array();
}

// Translate normalized world state into the exact model. Market centre policy
// belongs to its legal owner, not to the owner of every province in the region.
inline json economy_model(const json& world,const json& config,const std::string& override_hub="",const json& override_preference=json(),CountyAccounts* accounts=nullptr) {
    using namespace economy_detail;
    json data={{"format","value-economy-1"},{"month",0},{"rules",object(config,"rules")},
        {"buildings",object(config,"buildings")},{"nations",json::object()},
        {"regions",json::object()},{"provinces",json::object()},{"routes",json::object()}};
    data["player_tag"]=str(world,"player_tag","");
    const bool japan=str(world,"id","")=="japan_1400";
    if(japan)data["map_id"]="japan_1400";
    const auto& provinces=object(world,"provinces");
    for(auto it=object(world,"countries").begin();it!=object(world,"countries").end();++it) {
        data["nations"][it.key()]={{"name",str(it.value(),"name",it.key())},{"treasury",0.}};
        if(japan && it->contains("jp_tech_effects"))
            data["nations"][it.key()]["jp_tech_effects"]=object(it.value(),"jp_tech_effects");
        if(japan && it->contains("jp_court_trade_pp"))
            data["nations"][it.key()]["jp_court_trade_pp"]=num(*it,"jp_court_trade_pp");
        if(japan && it->contains("history_trade_pp"))data["nations"][it.key()]["history_trade_pp"]=num(*it,"history_trade_pp");
        if(japan && it->contains("jp_event_trade_pp"))
            data["nations"][it.key()]["jp_event_trade_pp"]=num(*it,"jp_event_trade_pp");
        if(japan && it->contains("jp_maritime")){
            const auto orders=jp_maritime::totals(world,config,it.key());
            if(orders.upkeep>0.){
                auto& n=data["nations"][it.key()];
                n["maritime_dues"]=orders.dues;
                n["maritime_upkeep"]=orders.upkeep;
                n["maritime_trade_pp"]=orders.trade;
            }
        }
    }
    std::map<std::string,std::string> centres;
    const auto& definitions=object(world,"market_centres");
    const auto player=str(world,"player_tag","");
    if(accounts)accounts->begin(config);
    for(auto it=provinces.begin();it!=provinces.end();++it) {
        const auto& p=it.value();if(!habitable(p)) continue;
        auto hub=str(p,"market","");if(hub.empty()) hub="local:"+owner(p);
        if(!centres.count(hub)) {
            auto definition=definitions.find(hub);
            std::string centre=it.key(),name=str(p,"name",it.key());
            if(definition!=definitions.end()) {
                centre=definition->is_string()?str(*definition):str(*definition,"province",str(*definition,"centre",centre));
                if(definition->is_object()) name=str(*definition,"name",name);
            }
            if(!provinces.contains(centre)) centre=it.key();
            centres[hub]=centre;
            data["regions"][hub]={{"name",name},{"centre",centre},{"player_controlled",false}};
        }
        auto tag=owner(p);if(tag=="Neutral") continue;
        if(!data["nations"].contains(tag)) data["nations"][tag]={{"name",tag},{"treasury",0.}};
        if(accounts && japan){
            // Geography survives conquest. AI outside county regions needs only one
            // local balance per market and owner, never a detailed UI model.
            const auto county=ming::member(p)?str(p,"area","Ming"):
                str(p,"region_pack","")=="korea"?str(p,"area","Korea"):"";
            if(!county.empty()||tag!=player){
                accounts->observe(it.key(),p,hub,county,config,object(data["nations"].at(tag),"jp_tech_effects"));
                continue;
            }
        }
        if(japan){
            const auto bonus=building_trade_pct(p,object(config,"buildings"));
            if(bonus>0){
                auto& nation=data["nations"][tag];
                nation["building_trade_pct"]=std::min(japan_trade_cap_pct,integer(nation,"building_trade_pct")+bonus);
            }
        }
        json v={{"name",str(p,"name",it.key())},{"owner",tag},{"region",hub},
            {"urban",integer(p,"urban")},{"rural",integer(p,"rural")},{"buildings",levels(p)},{"active",controlled(p)}};
        v["elite"]=workforce_available(p,"elite");v["development"]=object(p,"development");
        if(p.contains("building_order")) v["building_order"]=p["building_order"];
        if(japan && dutch::founded(p))v["dutch_bonus"]=dutch::bonus(p);
        if(japan && p.contains("jp_vacancies"))v["jp_vacancies"]=p.at("jp_vacancies");
        if(p.contains("service_vacancies")){
            if(!p.contains("levy_cooldown_until"))throw std::invalid_argument("Missing provincial service date.");
            v["service_vacancies"]=p.at("service_vacancies");
            v["levy_cooldown_until"]=p.at("levy_cooldown_until");
        }
        if(japan && p.contains("road_upgrade"))v["road_upgrade"]=japan_roads::level(p);
        if(japan && p.contains("resource"))v["resource"]=p.at("resource");
        if(p.contains("weather_effects"))v["weather_effects"]=province_ram::weather_view(p);
        v["identity_production_multiplier"]=num(p,"identity_production_multiplier",1.);v["levy_production_multiplier"]=num(p,"levy_production_multiplier",1.);v["impress_production_multiplier"]=num(p,"impress_production_multiplier",1.);v["authority"]=num(p,"authority",100.);v["market_attraction_bonus"]=num(p,"market_attraction_bonus");
        data["provinces"][it.key()]=v;
    }
    if(accounts)accounts->finish(data["nations"]);
    auto scenario=str(world,"scenario",str(world,"scenario_id",str(world,"map_id",str(world,"id","world_1400"))));
    const auto& overrides=object(object(config,"route_overrides"),scenario);
    const auto& preferences=prefs(world);
    for(const auto& pair:centres) {
        const auto& source=pair.first;const auto& p=provinces.at(pair.second);
        auto controller=owner(p);
        json pref=source==override_hub?override_preference:object(preferences,source);
        if(str(pref,"owner","")!=controller) pref=json::object();
        data["regions"][source]["player_controlled"]=flag(pref,"manual");
        std::vector<std::pair<double,std::string>> distances;
        for(const auto& target:centres) if(target.first!=source) {
            const auto& q=provinces.at(target.second);
            double d=std::hypot(coordinate(p,false)-coordinate(q,false),coordinate(p,true)-coordinate(q,true));
            distances.push_back({d,target.first});
        }
        std::sort(distances.begin(),distances.end());std::set<std::string> destinations;
        for(std::size_t n=0;n<std::min<std::size_t>(3,distances.size());++n) destinations.insert(distances[n].second);
        for(auto it=object(pref,"shares").begin();it!=object(pref,"shares").end();++it) destinations.insert(it.key());
        const auto prefix=source+">";
        for(auto it=overrides.begin();it!=overrides.end();++it) if(it.key().rfind(prefix,0)==0) destinations.insert(it.key().substr(prefix.size()));
        if(historic_trade::enabled(world))for(const auto& leg:historic_trade::links){
            if(source==leg.a)destinations.insert(leg.b);
            if(source==leg.b)destinations.insert(leg.a);
        }
        for(const auto& target:destinations) {
            if(target==source||!centres.count(target)) continue;
            const auto& q=provinces.at(centres.at(target));
            double d=std::hypot(coordinate(p,false)-coordinate(q,false),coordinate(p,true)-coordinate(q,true));
            auto id=source+">"+target;
            json route={{"source",source},{"target",target},{"share",num(object(pref,"shares"),target)},
                {"direction_bonus",num(config,"default_direction_bonus",.06)},
                {"transport_cost",std::min(.15,d/20000.)},{"risk",std::min(.2,d/15000.)},
                {"blocked",at_war(world,controller,owner(q))||!controlled(p)||!controlled(q)}};
            const auto& over=object(overrides,id);
            for(const auto& field:{"direction_bonus","transport_cost","risk"}) if(over.contains(field)) route[field]=over[field];
            data["routes"][id]=route;
        }
    }
    // Explicit route fixtures/imports are supported, but political/occupation
    // blocking is always recomputed so stale fixture flags cannot bypass war.
    if(world.contains("economy_routes") && world["economy_routes"].is_object()) {
        data["routes"]=world["economy_routes"];
        for(auto& r:data["routes"]) {
            auto a=str(r,"source",""),b=str(r,"target","");
            if(!centres.count(a)||!centres.count(b)) continue;
            const auto& p=provinces.at(centres.at(a));const auto& q=provinces.at(centres.at(b));
            r["blocked"]=flag(r,"blocked")||at_war(world,owner(p),owner(q))||!controlled(p)||!controlled(q);
            const auto pref=a==override_hub?override_preference:object(preferences,a);
            if(str(pref,"owner","")==owner(p))r["share"]=num(object(pref,"shares"),b);
        }
    }
    std::map<std::string,int> merchant_capacity;
    for(auto& route:data["routes"]) {
        const auto a=str(route,"source",""),b=str(route,"target","");
        if(!centres.count(a)||!centres.count(b))continue;
        const auto tag=owner(provinces.at(centres.at(a)));
        route["merchant_owner"]=tag;
        const auto& countries=object(world,"countries");
        if(countries.contains(tag)&&countries.at(tag).contains("merchant_population")) {
            if(!merchant_capacity.count(tag))merchant_capacity[tag]=trade_merchants::route_capacity(world,tag);
            route["merchant_capacity"]=merchant_capacity.at(tag);
        }else if(tag=="Neutral")route["merchant_capacity"]=0;
        route.update(trade_road_bonus(world,config,a,b,centres.at(a),centres.at(b)));
        historic_trade::connect(world,route);
    }
    return data;
}

inline json economy_route_candidates(const json& world,const json& config,const json& model,const json& forecast) {
    using namespace economy_detail;
    json candidates=json::object();
    const auto& regions=object(forecast,"regions");
    const auto& definitions=object(model,"regions");
    const auto& provinces=object(world,"provinces");
    const auto scenario=str(world,"id","");
    const auto& overrides=object(object(config,"route_overrides"),scenario);
    std::map<std::string,double> incoming;
    std::map<std::string,int> manual_usage;
    for(const auto& row:object(forecast,"routes")) {
        incoming[str(row,"target","")]+=num(row,"offered");
        if(flag(row,"active")&&flag(definitions.at(str(row,"source","")),"player_controlled"))++manual_usage[str(row,"merchant_owner","")];
    }
    for(const auto& [source,definition]:definitions.items()) {
        const auto centre=str(definition,"centre","");const auto& p=provinces.at(centre);
        const auto tag=owner(p),player=str(world,"player_tag","");
        if(!player.empty()&&tag!=player)continue;
        int source_manual=0;
        for(const auto& row:object(forecast,"routes"))if(str(row,"source","")==source&&flag(row,"active")&&flag(definition,"player_controlled"))++source_manual;
        const int cap=object(world,"countries").contains(tag)?trade_merchants::route_capacity(world,tag):0;
        for(const auto& [target,target_definition]:definitions.items()) {
            if(source==target)continue;
            const auto& q=provinces.at(str(target_definition,"centre",""));
            const double distance=std::hypot(coordinate(p,false)-coordinate(q,false),coordinate(p,true)-coordinate(q,true));
            const auto id=source+">"+target;
            if(world.contains("economy_routes")&&world["economy_routes"].is_object()&&!object(model,"routes").contains(id))continue;
            json route={{"source",source},{"target",target},{"direction_bonus",num(config,"default_direction_bonus",.06)},
                {"transport_cost",std::min(.15,distance/20000.)},{"risk",std::min(.2,distance/15000.)},
                {"blocked",at_war(world,tag,owner(q))||!controlled(p)||!controlled(q)}};
            for(const auto field:{"direction_bonus","transport_cost","risk"})if(object(overrides,id).contains(field))route[field]=overrides.at(id).at(field);
            if(object(model,"routes").contains(id))route=object(model,"routes").at(id);
            else {
                route.update(trade_road_bonus(world,config,source,target,centre,str(target_definition,"centre","")));
                historic_trade::connect(world,route);
            }
            const auto& current=object(object(forecast,"routes"),id);
            const double offered=flag(route,"blocked")?0.:std::min(num(regions.at(source),"pool"),num(regions.at(source),"export_capacity"));
            const double other=std::max(0.,incoming[target]-num(current,"offered"));
            const double accepted=(other+offered)>0?offered*std::min(1.,num(regions.at(target),"demand")/(other+offered)):0.;
            const double factor=economy_route_factor(route,regions),base=economy_route_base_factor(route,regions);
            route["forecast_income"]=economy_money(accepted*factor);route["forecast_cost"]=economy_money(accepted);
            route["forecast_profit"]=economy_money(accepted*(factor-1.));
            route["road_bonus_income"]=economy_money(accepted*(factor-base));
            const double pool=num(regions.at(source),"pool");
            const double share=pool>0?std::max(0.,num(object(regions.at(source),"owners"),player))/pool:0.;
            const double player_gain=accepted*((factor-1.)+std::max(0.,base-1.)*trade_rate(model,player))*share;
            route["forecast_player_profit"]=economy_money(player_gain);
            route["forecast_player_road_bonus_income"]=economy_money(accepted*(factor-base)*share);
            route["forecast_player_profit_exact"]=player_gain;
            route["forecast_player_road_bonus_income_exact"]=accepted*(factor-base)*share;
            route["forecast_basis"]="source_100_percent_single_destination";
            route["forecast_requires_merchant"]=true;route["merchant_owner"]=tag;
            route["merchant_available"]=cap-(manual_usage[tag]-source_manual)>0;
            route["active"]=flag(current,"active");route["manual"]=flag(definition,"player_controlled");
            route["automatic"]=!flag(definition,"player_controlled");route["current_profit"]=num(current,"profit");
            route["merchant_limited"]=flag(current,"merchant_limited");
            candidates[id]=std::move(route);
        }
    }
    return candidates;
}

inline json economy_snapshot(const json& world,const json& config,bool with_candidates=false,CountyAccounts* accounts=nullptr) {
    using namespace economy_detail;
    json model=economy_model(world,config,"",json(),accounts),owners=json::object(),centres=json::object();
    for(auto r=model["regions"].begin();r!=model["regions"].end();++r) centres[r.key()]=r.value()["centre"];
    if(model["provinces"].empty()&&(!accounts||accounts->empty())) return {{"model",nullptr},{"forecast",{{"regions",json::object()},{"routes",json::object()},{"income",json::object()}}},{"owners",owners},{"centres",centres}};
    auto forecast=economy_forecast(model,&owners,accounts);
    for(auto it=owners.begin();it!=owners.end();++it) {
        auto& r=it.value();double base=num(r,"gross")-num(r,"upkeep"),trade=num(forecast["income"],it.key())-base;
        r["trade"]=trade;r["income"]=num(r,"gross")+std::max(0.,trade);
        r["cost"]=num(r,"upkeep")+std::max(0.,-trade);r["net"]=base+trade;
        for(auto& [key,v]:r.items()) if(key!="trade_exact") v=economy_money(num(v));
    }
    if(str(world,"id","")=="japan_1400")jp_shogunate::assess(world,owners);
    json candidates=with_candidates?economy_route_candidates(world,config,model,forecast):json::object();
    return {{"model",std::move(model)},{"forecast",std::move(forecast)},{"owners",std::move(owners)},{"centres",std::move(centres)},{"candidates",std::move(candidates)}};
}

inline std::string economy_trade_usage_signature(const json& world) {
    using namespace economy_detail;
    std::uint64_t hash=1469598103934665603ull;
    auto add=[&](const std::string& value){for(unsigned char c:value){hash^=c;hash*=1099511628211ull;}hash^=255;hash*=1099511628211ull;};
    std::map<std::string,int> tasks;
    for(const auto& task:object(object(world,"actors"),"tasks"))if(str(task,"role","")=="merchant")++tasks[str(task,"owner","")];
    std::set<std::string> seat_owners;
    for(const auto& [hub,definition]:object(world,"market_centres").items()) {
        add(hub);const auto centre=definition.is_string()?str(definition):str(definition,"province",str(definition,"centre",""));
        add(centre);const auto& p=object(object(world,"provinces"),centre);add(owner(p));add(str(p,"controller",""));seat_owners.insert(owner(p));
        const auto& preference=object(prefs(world),hub);
        if(str(preference,"owner","")==owner(p)) {
            if(flag(preference,"manual")) {
                add("manual");
                for(const auto& [target,share]:object(preference,"shares").items())if(num(share)>0){add(target);add(std::to_string(num(share)));}
            }else {
                // AI periodically persists an explicit default automatic policy.
                // It is the same allocation as the absent policy, not a change.
                for(const auto& [target,share]:object(preference,"shares").items()){add("auto_extra");add(target);}
            }
        }
    }
    if(historic_trade::enabled(world)){
        add(std::to_string(historic_trade::wind(world)));
        // The canal can change the best destination without a change of wind.
        add(integer(object(world,"date"),"year")>=1415?"canal":"relay");
        const auto& ps=object(world,"provinces");
        for(const auto& link:historic_trade::links)if(*link.from){
            for(const auto* id:{link.from,link.to}){
                const auto& p=object(ps,id);
                if(historic_trade::port(p)){add(owner(p));seat_owners.insert(owner(p));}else add("-");
            }
        }
    }
    const auto& countries=object(world,"countries");const auto& state=object(world,"economy");
    const auto& potential=object(state,"trade_route_potential");
    for(const auto& tag:seat_owners)if(countries.contains(tag)) {
        const int slots=std::max(0,trade_merchants::capacity(countries.at(tag))-tasks[tag]);
        // A 12->11 slot change cannot affect a node with at most one funded
        // profitable outbound route. Zero-cash seats similarly need no scan.
        add(tag);add(std::to_string(std::min(slots,state.contains("trade_route_potential")?integer(potential,tag):slots)));
    }
    for(const auto& war:object(object(world,"military"),"wars"))if(flag(war,"active",true)&&seat_owners.count(str(war,"attacker",""))&&seat_owners.count(str(war,"defender",""))){add(str(war,"attacker",""));add(str(war,"defender",""));}
    return std::to_string(hash);
}
inline void economy_apply_trade_route_usage(json& world,const json& market) {
    using namespace economy_detail;
    const auto& usage=object(object(market,"forecast"),"merchant_usage");
    std::map<std::string,int> tasks;
    for(const auto& task:object(object(world,"actors"),"tasks"))if(str(task,"role","")=="merchant")++tasks[str(task,"owner","")];
    for(auto& [tag,country]:world["countries"].items()) {
        country["trade_routes_used"]=integer(usage,tag);
        trade_merchants::update_summary(country,tasks[tag]);
    }
    historic_trade::record_lanes(world,market);
    world["economy"]["trade_route_potential"]=object(object(market,"forecast"),"merchant_potential");
    world["economy"]["trade_usage_signature"]=economy_trade_usage_signature(world);
}
inline void economy_refresh_trade_route_usage(json& world,const json& config,bool force=true,CountyAccounts* accounts=nullptr) {
    using namespace economy_detail;
    if(!force&&str(object(world,"economy"),"trade_usage_signature","")==economy_trade_usage_signature(world))return;
    economy_apply_trade_route_usage(world,economy_snapshot(world,config,false,accounts));
}

inline double economy_military_upkeep(const json& world,const std::string& tag) {
    using namespace economy_detail;
    const auto& country=object(object(world,"countries"),tag);
    if(country.contains("monthly_army_upkeep")) return num(country,"monthly_army_upkeep");
    double sum=0.;const auto& military=object(world,"military");
    auto add=[&](const json& army) {
        if(army.contains("owner") && owner(army)!=tag) return;
        if(str(army,"status","")=="disbanded") return;
        auto it=army.find("regiments");if(it==army.end()||!it->is_array()) return;
        for(const auto& r:*it) {
            const auto* unit=japan_units::find(str(r,"unit","infantry"));
            const double rate=unit?unit->upkeep:1.;
            sum+=std::max(0.,num(r,"men"))/200.*rate;
        }
    };
    for(const auto& army:object(military,"armies")) add(army);
    for(auto it=object(military,"garrisons").begin();it!=object(military,"garrisons").end();++it) {
        auto g=it.value();
        if(!g.contains("owner")) {
            const auto& p=object(object(world,"provinces"),it.key());g["owner"]=str(p,"controller",owner(p));
        }
        add(g);
    }
    return std::ceil(sum-1.e-9);
}

inline json economy_totals(const json& world,const json& config,const std::string& tag,const json& summary=json(),double military_upkeep=-1.,const ProvinceIds* owned=nullptr,bool budget_details=false) {
    using namespace economy_detail;
    json snap,base=summary;
    if(base.is_null()) {snap=economy_snapshot(world,config);base=object(snap["owners"],tag);}
    const auto& country=object(object(world,"countries"),tag);
    // Pay only whole cents, carrying sub-cent trade gains and losses between months.
    // Older frozen reports contain only the amount already rounded for that month.
    if(base.contains("trade_exact")) {
        const double posted=economy_money(num(base,"trade_exact")+num(country,"trade_remainder"));
        base["trade"]=posted;
        base["income"]=num(base,"gross")+std::max(0.,posted);
        base["cost"]=num(base,"upkeep")+std::max(0.,-posted);
    }
    const auto& supplied=country.contains("budget")?object(country,"budget"):object(country,"budgets");
    const auto& defaults=world.contains("budget_defaults")?object(world,"budget_defaults"):object(world,"default_budgets");
    auto budget=[&](const std::string& k,double d) {const double value=num(supplied,k,num(defaults,k,d));return k=="taxation"&&num(country,"revolt_tax_cap_until")>num(world,"day")?std::min(value,num(country,"revolt_tax_cap",50.)):value;};
    const auto& gov=object(country,"government");
    const auto& tech=tech_effects(world,tag);
    // Tax research affects domestic revenue only. Trade is credited to
    // its actual recipients before individual cash rounding, above.
    double income=(num(base,"income")+num(base,"gross")*num(tech,"tax_income_pct")*.01)*(.55+budget("taxation",50.)/100.);
    income=income*num(gov,"income_modifier",num(country,"income_modifier",1.))+num(country,"income_bonus",num(object(country,"technology_effects"),"income_bonus"));
    double stability=num(country,"stability",75.);
    income*=stability<25?.90:stability>=80?1.05:1.;income*=num(country,"law_income_multiplier",1.)*num(country,"advisor_income_multiplier",1.);
    if(military_upkeep<0) military_upkeep=economy_military_upkeep(world,tag);
    military_upkeep*=std::max(0.,1.+num(tech,"army_upkeep_pct")*.01);
    double cost=num(base,"cost")+military_upkeep*(.25+budget("army_maintenance",75.)/100.)*num(country,"law_army_upkeep_multiplier",1.)*num(country,"advisor_army_upkeep_multiplier",1.)*(jp_shogunate::holder(world)==tag?.85:1.);
    int count = owned ? static_cast<int>(owned->size()) : 0;
    if (!owned) for (const auto& p : object(world,"provinces")) if (owner(p)==tag) ++count;
    cost+=(budget("diplomatic",25.)+budget("cultural",25.))*std::max(1,count)/250.;
    cost=state_finance::price(world,tag,cost)+state_finance::interest(country);
    // Published road upkeep is fixed gold, independent of inflation,
    // military funding or how many trade routes cross a province.
    const bool japan=str(world,"id","")=="japan_1400";
    if(japan)cost+=num(base,"road_upkeep")+num(base,"maritime_upkeep");
    if(num(country,"bankrupt_until",-1)>num(world,"day"))income*=.75;
    const double estate_diversion=economy_money(income*std::clamp(num(country,"estate_diversion_rate"),0.,1.));
    income=economy_money(income-estate_diversion);cost=economy_money(cost);
    const double budget_revenue=income;
    // Inter-clan transfers are already assessed in gold. Do not levy tax or
    // estate diversion again, and do not inflate the outgoing tariff.
    if(japan && base.contains("shogun_tag")) {
        const double tariff=num(base,"shogun_tariff");
        income=economy_money(income+std::max(0.,tariff));
        cost=economy_money(cost+std::max(0.,-tariff));
    }
    json result={{"income",income},{"upkeep",cost},{"net",economy_money(income-cost)},{"trade",num(base,"trade")},
        {"gross",income},{"cost",cost},{"estate_diversion",estate_diversion},{"loan_interest",state_finance::interest(country)},{"debt",state_finance::debt(country)},{"inflation",num(country,"inflation")}};
    // Only the Finance query requests descriptive line items. Daily/monthly
    // settlement keeps its existing allocation cost and authoritative formulas.
    if(budget_details){
        const double army=military_upkeep*(.25+budget("army_maintenance",75.)/100.)*num(country,"law_army_upkeep_multiplier",1.)*num(country,"advisor_army_upkeep_multiplier",1.)*(jp_shogunate::holder(world)==tag?.85:1.);
        result["budget_lines"]={
            {"army_maintenance",{{"amount",economy_money(state_finance::price(world,tag,army))},{"regiment_upkeep",military_upkeep},{"funding_multiplier",.25+budget("army_maintenance",75.)/100.},{"law_multiplier",num(country,"law_army_upkeep_multiplier",1.)},{"advisor_multiplier",num(country,"advisor_army_upkeep_multiplier",1.)},{"shogun_multiplier",jp_shogunate::holder(world)==tag?.85:1.}}},
            {"cultural",{{"amount",economy_money(state_finance::price(world,tag,budget("cultural",25.)*std::max(1,count)/250.))}}},
            {"diplomatic",{{"amount",economy_money(state_finance::price(world,tag,budget("diplomatic",25.)*std::max(1,count)/250.))}}},
            {"development",{{"amount",0.}}},
            {"taxation",{{"amount",budget_revenue},{"revenue_multiplier",.55+budget("taxation",50.)/100.},{"estate_diversion",estate_diversion}}}};
        result["budget_provinces"]=std::max(1,count);
    }
    if(japan){
        result["road_upkeep"]=num(base,"road_upkeep");
        result["road_local_trade"]=num(base,"road_local_trade");
        if(base.contains("shogun_tag")) {
            for(const auto key:{"shogun_tag","shogun_tariff","shogun_payers"})result[key]=base.at(key);
            result["shogun_tariff_pct"]=jp_shogunate::tariff_pct;
            result["shogun_force_bonus"]=str(base,"shogun_tag","")==tag?jp_shogunate::force_bonus:0;
        }
        if(base.contains("maritime_dues"))for(const auto key:{"maritime_dues","maritime_upkeep","maritime_trade_pp"})result[key]=num(base,key);
    }
    return result;
}

// Ready entry points assume seed_economy ran at campaign start/load. They avoid
// repairing every province for each staggered country payment. Only the
// frozen receipts persist across saves, never the derived county accounts.
inline void freeze_economy_ready(json& world,const json& config,int month,CountyAccounts* accounts=nullptr) {
    auto& state=world.at("economy");
    if(state["month"].is_null()||state["month"]!=month) {
        const auto market=economy_snapshot(world,config,false,accounts);
        economy_apply_trade_route_usage(world,market);
        state["frozen"]=market["owners"];state["month"]=month;state["paid"]=json::array();
    }
}
inline void freeze_economy(json& world,const json& config,int month) {
    seed_economy(world,config);freeze_economy_ready(world,config,month);
}
inline json collect_economy_country_ready(json& world,const json& config,const std::string& tag,int month,const ProvinceIds* owned=nullptr) {
    using namespace economy_detail;
    freeze_economy_ready(world,config,month);auto& state=world["economy"];
    if(contains_tag(state["paid"],tag)) return {{"ok",false},{"message","Already settled this month."}};
    if(!object(world,"countries").contains(tag)) return {{"ok",false},{"message","Unknown country."}};
    json totals=economy_totals(world,config,tag,object(state["frozen"],tag),-1.,owned);auto& country=world["countries"][tag];
    const double actual_interest=state_finance::interest_due(world,country),adjustment=actual_interest-num(totals,"loan_interest");
    for(const auto key:{"upkeep","cost"})totals[key]=economy_money(num(totals,key)+adjustment);totals["net"]=economy_money(num(totals,"net")-adjustment);totals["loan_interest"]=actual_interest;
    for(auto& loan:country["loans"])loan["last_interest_day"]=world.at("day");
    country["treasury"]=economy_money(num(country,"treasury",100.)+num(totals,"net"));
    const auto& frozen=object(state["frozen"],tag);
    if(frozen.contains("trade_exact")) {
        const double remainder=num(country,"trade_remainder")+num(frozen,"trade_exact")-num(totals,"trade");
        if(std::abs(remainder)<1.e-12) country.erase("trade_remainder");
        else country["trade_remainder"]=remainder;
    }
    state["paid"].push_back(tag);
    country["last_economy_report"]={{"income",totals["income"]},{"upkeep",totals["upkeep"]},{"net",totals["net"]},{"trade",totals["trade"]}};
    if(totals.contains("shogun_tag"))
        for(const auto key:{"shogun_tag","shogun_tariff","shogun_payers","shogun_tariff_pct","shogun_force_bonus"})
            country["last_economy_report"][key]=totals.at(key);
    if(totals.contains("road_upkeep"))
        for(const auto key:{"road_upkeep","road_local_trade"})country["last_economy_report"][key]=totals.at(key);
    if(totals.contains("maritime_dues"))
        for(const auto key:{"maritime_dues","maritime_upkeep","maritime_trade_pp"})country["last_economy_report"][key]=totals.at(key);
    if(!country.contains("finance_history")||!country["finance_history"].is_array()) country["finance_history"]=json::array();
    auto& history=country["finance_history"];
    history.push_back({{"month",month},{"income",totals["income"]},{"deficit",std::max(0.,num(totals,"upkeep")-num(totals,"income"))},{"total",country["treasury"]}});
    while(history.size()>100) history.erase(history.begin());
    totals["ok"]=true;return totals;
}
inline json collect_economy_country(json& world,const json& config,const std::string& tag,int month) {
    seed_economy(world,config);return collect_economy_country_ready(world,config,tag,month);
}
inline void settle_economy(json& world,const json& config,int month) {
    freeze_economy(world,config,month);
    std::vector<std::string> owners;
    for(auto it=world["countries"].begin();it!=world["countries"].end();++it) if(it.key()!="Neutral") owners.push_back(it.key());
    for(const auto& tag:owners) collect_economy_country_ready(world,config,tag,month);
}

inline int free_workers(const json& world,const json& config,const std::string& id,const std::string& kind) {
    using namespace economy_detail;
    const auto& p=object(object(world,"provinces"),id);
    double labor=num(labor_used(p,config),kind);
    for(const auto& [key,job]:object(object(world,"building_projects"),id).items()){
        if(rice_conversion(key,job))continue;
        const auto& rule=object(object(config,"buildings"),key);
        if(str(rule,"workforce","")==kind)labor+=num(rule,"workers");
    }
    return std::max(0,static_cast<int>(workforce_available(p,kind)-labor));
}

inline bool rice_needs_farm(const json& world,const json& config,const std::string& id) {
    using namespace economy_detail;
    const auto& p=object(object(world,"provinces"),id);
    const auto& rice=object(object(config,"buildings"),"Irrigated Rice");
    return integer(levels(p),"Farm")>0 && free_workers(world,config,id,"rural")<integer(rice,"workers");
}

inline std::string economy_workforce_message(const json& world,const json& config,const std::string& id,const std::string& building) {
    using namespace economy_detail;
    const auto& p=object(object(world,"provinces"),id);if(!habitable(p)) return "Construction requires inhabitable land.";
    const auto& spec=object(object(config,"buildings"),building);if(spec.empty()) return "Unknown building.";
    const auto kind=str(spec,"workforce","urban");
    const auto needed=integer(spec,"workers");
    if(!needed)return "";
    const auto free=free_workers(world,config,id,kind);
    if(building=="Irrigated Rice" && integer(levels(p),"Farm")>0)return "";
    if(free>=needed)return "";
    return "Needs "+std::to_string(needed)+" "+kind+" workers. Free workers after construction reservations: "+std::to_string(free)+".";
}
inline int economy_construction_days(const json& config,const std::string& building,const json& construction_rules=json()) {
    using namespace economy_detail;
    const auto& source=construction_rules.is_object()?construction_rules:object(config,"construction");
    const auto& definitions=object(source,"buildings");
    if(definitions.contains(building)) return std::max(1,integer(definitions,building,30));
    if(building=="River Dam") return 450;
    if(building=="Irrigated Rice") return 75;
    if(source.contains("default_days")) return std::max(1,integer(source,"default_days",30));
    if(building=="Farm") return 30;
    if(building=="Mine"||building=="Market") return 60;
    return building=="Fort"?120:90;
}
inline double construction_cost(const json& world,const std::string& tag,const std::string& building,const json& spec,int levels_before=0) {
    using namespace economy_detail;
    const auto& tech=tech_effects(world,tag);
    // The full island contract is a fixed lump sum, including the sign.
    if(building=="Artificial Island" && str(world,"id","")=="japan_1400")return num(spec,"cost");
    const double pct=num(tech,"building_cost_pct")+((building=="Farm" || building=="Irrigated Rice")?num(tech,"farm_build_cost_pct"):0.);
    const double scale=spec.contains("group") && str(world,"id","")=="japan_1400"?1.+.05*std::max(0,levels_before):1.;
    return state_finance::price(world,tag,num(spec,"cost")*scale*std::max(0.,1.+pct*.01));
}
inline int construction_term(const json& world,const std::string& tag,const json& config,const std::string& building,const json& rules) {
    using namespace economy_detail;
    const int days=economy_construction_days(config,building,rules);
    const double speed=std::max(.01,1.+num(tech_effects(world,tag),"building_speed_pct")*.01);
    return std::max(1,static_cast<int>(std::ceil(days/speed-1.e-9)));
}
inline int academy_slots_used(const json& world,const std::string& tag) {
    using namespace economy_detail;
    int total=0;
    for(const auto& p:object(world,"provinces")) if(owner(p)==tag) total+=integer(levels(p),"Academy");
    for(const auto& jobs:object(world,"building_projects"))
        if(str(object(jobs,"Academy"),"owner","")==tag) ++total;
    return total;
}
inline std::string japan_site_blocker(const json& world,const json& config,const json& p,const std::string& id,const std::string& building) {
    using namespace economy_detail;
    if(building=="River Dam" || building=="Irrigated Rice"){
        const int limit=integer(p,"jp_irrigation_limit");
        if(limit<=0)return "No suitable river site with space for a reservoir and rice fields.";
        const bool dam=integer(levels(p),"River Dam")==1;
        if(building=="River Dam")return dam?"This province already has a River Dam.":"";
        if(!dam)return "Complete a River Dam in this province first.";
        if(integer(levels(p),building)>=limit)
            return "The reservoir already waters all "+std::to_string(limit)+" rice fields.";
    }
    if(building=="Artificial Island" && !object(config,"_harbor_sites").contains(id))
        return "Requires a sea coast. Inland lakes cannot host a trading island.";
    if(building=="Fishery"){
        if(config.contains("_fishery_sites"))return object(config,"_fishery_sites").contains(id)?"":"Requires a sea coast or lake shore.";
        if(object(config,"_harbor_sites").contains(id))return "";
        const auto& provinces=object(world,"provinces");
        auto neighbors=p.find("neighbors");
        if(neighbors!=p.end() && neighbors->is_array())for(const auto& key:*neighbors) {
            const auto& adjacent=object(provinces,str(key));
            if(str(adjacent,"terrain","")=="Lake")return "";
        }
        return "Requires a sea coast or lake shore.";
    }
    if(building=="Pasture" && str(p,"terrain","")!="Plains")return "Pastures require Plains terrain.";
    if(building=="Nitrary" && (str(p,"terrain","")=="Tundra" || str(p,"terrain","")=="Savanna" || str(p,"terrain","")=="Savannah"))return "Nitraries cannot be built in Tundra or Savanna.";
    if(building=="Lumber Camp" && str(p,"vegetation","")!="Forest")
        return "Requires forest vegetation.";
    if(jp_land_use::applies(building)) {
        const auto site=japan_land_site(p,id);
        if(building=="Mine" && site.no_space)
            return "No space for a mining camp between the settlement and the shore.";
        if(building=="Mine" && !site.quarry && !(site.name==nullptr && (str(p,"terrain","")=="Hills" || str(p,"terrain","")=="Mountains")) && !jp_land_use::has_deposit(str(p,"resource","")))
            return "Requires a mineral deposit or exposed stone in uplands or high mountains.";
        if(site.name && integer(levels(p),building)>=site.cap(building))
            return std::string(site.name)+" limit reached ("+std::to_string(site.cap(building))+").";
    }
    if(building=="Wineyard"){
        const auto climate=str(p,"climate","Temperate");
        if(climate!="Temperate" && climate!="Continental")
            return "Requires a temperate or continental climate.";
        if(str(p,"resource","")!="fruit" && str(p,"vegetation","")!="Farmlands")
            return "Requires fruit or farmland.";
    }
    return "";
}
inline std::string building_research_blocker(const json& country,const json& config,const json& spec) {
    using namespace economy_detail;
    for(const auto& tech:spec.value("requires",json::array()))
        if(!contains_tag(country.value("technologies",json::array()),str(tech)))
            return "Research "+str(object(config,"_technology_names"),str(tech),"the required technology")+" first.";
    return "";
}
inline json building_visibility(const json& world,const json& config,const json& p,const std::string& id,const std::string& building,const json& spec,const std::string& tag) {
    using namespace economy_detail;
    // Foreign inspection reports completed structures, irrespective of the observer's research.
    if(owner(p)!=tag)return {{"visible",num(levels(p),building)>0},{"read_only",true},{"reason","Completed building. View only."}};
    if(!habitable(p))return {{"visible",false},{"reason","Construction requires inhabitable land."}};
    const auto& country=object(object(world,"countries"),tag);
    const auto research=building_research_blocker(country,config,spec);
    if(!research.empty())return {{"visible",false},{"reason",research}};
    if(!meets_values(country,spec))return {{"visible",false},{"reason","Required national Values are not met."}};
    auto site=p;site["buildings"][building]=0;
    const auto reason=japan_site_blocker(world,config,site,id,building);
    if(!reason.empty())return {{"visible",false},{"reason",reason}};
    if(building=="Harbor"&&!object(config,"_harbor_sites").contains(id))return {{"visible",false},{"reason","Requires a sea coast."}};
    if(local_development(p)<num(spec,"minimum_development"))return {{"visible",false},{"reason","Insufficient local development."}};
    return {{"visible",true},{"reason",""}};
}
inline json construction_check(const json& world,const json& config,const std::string& id,const std::string& building,const std::string& tag,const json& construction_rules,bool event_grant=false) {
    using namespace economy_detail;
    auto fail=[](const std::string& s,const char* kind="local"){return json{{"ok",false},{"message",s},{"availability",kind}};};
    const auto& provinces=object(world,"provinces");
    const auto p=provinces.find(id);
    if(p==provinces.end())return fail("Unknown province.");
    if(!habitable(*p))return fail("Construction requires inhabitable land.");
    if(owner(*p)!=tag)return fail("You do not own this province.");
    if(!controlled(*p))return fail("This province is occupied.");
    const auto& catalog=object(config,"buildings");
    const auto spec=catalog.find(building);
    if(spec==catalog.end())return fail("Unknown building.");
    if(!meets_values(object(object(world,"countries"),tag),*spec))return fail("Required national Values are not met.","values");
    const auto research=building_research_blocker(object(object(world,"countries"),tag),config,*spec);
    if(!research.empty())return fail(research,"technology");
    if(object(object(world,"building_projects"),id).contains(building)) return fail("This building is already under construction.","busy");
    if(spec->contains("group")){
        if(str(world,"id","")!="japan_1400")return fail("This building belongs to the Japan campaign.");
        const auto reason=japan_site_blocker(world,config,*p,id,building);
        if(!reason.empty())return fail(reason);
    }
    if(building=="Harbor" && (str(world,"id","")!="japan_1400" || !object(config,"_harbor_sites").contains(id)))
        return fail("Requires a sea coast. Inland lakes cannot host a harbor.");
    if(building=="Academy") {
        if(str(world,"id","")!="japan_1400") return fail("Academies are available only in Japan.");
        if(integer(levels(*p),building)>0) return fail("Only one Academy per province.");
        if(academy_slots_used(world,tag)>=5) return fail("National limit of five Academies, including those under construction.");
    }
    if(building=="Fort"&&num(levels(*p),building)>0) return fail("Fort already exists.");
    const auto& countries=object(world,"countries");
    if(!countries.contains(tag))return fail("Unknown country.");
    const auto minimum=integer(*spec,"minimum_development");
    if(state_finance::development(*p)<minimum)return fail("Requires "+std::to_string(minimum)+" total development.");
    if(num(*spec,"max_level",1.e9)<=num(levels(*p),building))return fail("Building maximum level reached.");
    auto error=economy_workforce_message(world,config,id,building);if(!error.empty()) return fail(error,"resources");
    // The event option, not the normal construction price, funds a free level.
    if(event_grant && str(world,"id","")=="japan_1400")return {{"ok",true}};
    const double cost=construction_cost(world,tag,building,*spec,integer(levels(*p),building));
    if(num(countries.at(tag),"treasury")<cost)
        return fail("Insufficient treasury. Available gold: "+json(economy_money(num(countries.at(tag),"treasury"))).dump()+".","resources");
    return {{"ok",true},{"cost",cost},{"days",construction_term(world,tag,config,building,construction_rules)}};
}

inline std::string construction_removal_blocker(const json& world,const std::string& id,const std::string& building,const std::string& tag) {
    using namespace economy_detail;
    const auto& provinces=object(world,"provinces");
    const auto province=provinces.find(id);
    if(province==provinces.end())return "Unknown province.";
    if(owner(*province)!=tag)return "You do not own this province.";
    if(!controlled(*province))return "This province is occupied.";
    if(object(object(world,"building_projects"),id).contains(building))return "The current project must finish before removal.";
    if(integer(object(*province,"buildings"),building)<=0)return "There is no completed level to remove.";
    if(building=="River Dam" || building=="Farm"){
        const auto& jobs=object(object(world,"building_projects"),id);
        if(building=="River Dam" && (jobs.contains("Irrigated Rice") || integer(levels(*province),"Irrigated Rice")>0))
            return "Finish any rice project and remove all Irrigated Rice fields before removing the dam.";
        if(building=="Farm" && integer(levels(*province),"Farm")==1 && flag(object(jobs,"Irrigated Rice"),"converts_farm"))
            return "This Farm is reserved for conversion to Irrigated Rice.";
    }
    if(building=="Artificial Island"){
        const auto& country=object(object(world,"countries"),tag);
        if(country.contains("recruitment_queue"))for(const auto& order:country.at("recruitment_queue"))
            if(str(order,"unit","")=="dutch_musketeers" && str(order,"province","")==id && integer(order,"remaining")>0)
                return "Finish or cancel Dutch Musketeer recruitment here before removing the island.";
    }
    return "";
}

inline json construction_previews(const json& world,const json& config,const json& province,const std::string& id,
    const std::string& tag,const json& construction_rules,const std::vector<std::string>* holdings=nullptr) {
    using namespace economy_detail;
    json previews=json::object();
    json operating_province=province;
    // Estimate a completed level at current authority and weather. Eligibility
    // separately reports ownership, occupation and other present constraints.
    operating_province["active"]=true;
    const auto& tech=tech_effects(world,tag);
    const auto before=province_economy(operating_province,config,tech);
    const auto existing=levels(operating_province);
    operating_province["buildings"]=existing;
    const bool japan=str(world,"id","")=="japan_1400";
    const auto& jobs=object(object(world,"building_projects"),id);
    int total_trade=0;
    if(japan){
        const auto& ps=object(world,"provinces");
        const auto& buildings=object(config,"buildings");
        auto capped=[&](const json& p){
            total_trade+=building_trade_pct(p,buildings);
            if(total_trade<japan_trade_cap_pct)return false;
            total_trade=japan_trade_cap_pct;
            return true;
        };
        if(holdings){
            for(const auto& site:*holdings)if(capped(ps.at(site)))break;
        }else for(const auto& p:ps)if(owner(p)==tag && capped(p))break;
    }
    for(const auto& [building,spec]:object(config,"buildings").items()){
        const auto level=integer(existing,building);
        const int queued=japan && jobs.contains(building)?1:0;
        const bool conversion=japan && building=="Irrigated Rice" &&
            (queued ? rice_conversion(building,jobs.at(building)) : rice_needs_farm(world,config,id));
        if(conversion)operating_province["buildings"]["Farm"]=integer(existing,"Farm")-1;
        operating_province["buildings"][building]=level+1;
        const auto after=province_economy(operating_province,config,tech);
        if(conversion)operating_province["buildings"]["Farm"]=integer(existing,"Farm");
        if(existing.contains(building))operating_province["buildings"][building]=existing.at(building);
        else operating_province["buildings"].erase(building);
        const auto eligibility=construction_check(world,config,id,building,tag,construction_rules);
        const auto visibility=building_visibility(world,config,province,id,building,spec,tag);
        const auto removal=construction_removal_blocker(world,id,building,tag);
        auto delta=[&](const std::string& key){return economy_money(num(after,key)-num(before,key));};
        previews[building]={{"availability",str(eligibility,"availability",flag(eligibility,"ok")?"ready":"local")},
            {"visible",flag(visibility,"visible")},{"read_only",flag(visibility,"read_only")},{"built",level},{"hidden_reason",str(visibility,"reason","")},{"eligible",flag(eligibility,"ok")||str(eligibility,"availability","")=="resources"},{"can_build",flag(eligibility,"ok")},{"reason",str(eligibility,"message","")},{"removal_blocker",removal},
            {"cost",construction_cost(world,tag,building,spec,level+queued)},{"days",construction_term(world,tag,config,building,construction_rules)},
            {"level",level+1+queued},{"gross",delta("gross")},{"upkeep",delta("operating")},{"net",delta("net")},
            {"workers",integer(spec,"workers")},{"workforce",str(spec,"workforce","urban")},
            {"army_capacity",num(spec,"army_capacity")},{"export_capacity",num(spec,"export_capacity")},
            {"craft_bonus",num(spec,"craft_levels")*num(object(config,"rules"),"craft_bonus_per_level")*100.},
            {"trade_good",str(province,"resource","none")},{"development_speed",num(spec,"development_speed")},{"development_type",str(spec,"development_type","")}};
        if(japan && spec.contains("group")){
            auto& view=previews[building];
            view["group"]=spec.at("group");
            view["max_level"]=integer(spec,"max_level");
            if(jp_land_use::applies(building)) {
                const auto site=japan_land_site(province,id);
                if(site.name) {
                    view["landform"]=site.name;
                    view["max_level"]=site.cap(building);
                    view["built"]=level;
                    view["free_workers"]=free_workers(world,config,id,str(spec,"workforce","urban"));
                    if(building=="Mine" && site.quarry)view["secondary_deposit"]="stone";
                    if(building=="Farm")view["farm_expansion"]=std::max(0,std::min(40-site.farms,
                        5-integer(object(province,"development"),"Agriculture")));
                }
            }
            view["base_cost"]=num(spec,"cost");
            view["queued"]=queued;
            view["trade_bonus_pct"]=integer(spec,"trade_bonus_pct");
            view["trade_total_pct"]=total_trade;
            view["trade_cap_pct"]=japan_trade_cap_pct;
            view["research_points"]=integer(spec,"research_points");
            if(building=="River Dam" || building=="Irrigated Rice"){
                const bool rice=building=="Irrigated Rice";
                const int limit=integer(province,"jp_irrigation_limit");
                view["irrigation_limit"]=limit;
                view["rice_levels"]=integer(existing,"Irrigated Rice");
                view["dam_built"]=integer(existing,"River Dam")==1;
                view["converts_farm"]=conversion;
                view["food"]=rice ? jp_irrigation::yield-int(conversion) : 0;
                // The old population model credits at most forty ordinary Farms.
                const bool displaced=conversion && integer(existing,"Farm")<=40;
                view["food_capacity"]=rice ? int(std::round((jp_irrigation::yield-int(displaced))*
                    jp_irrigation::residents_per_food*jp_irrigation::agriculture_factor(num(tech,"agriculture_output_pct")))) : 0;
                if(rice)view["max_level"]=limit;
                if(queued)view["days_left"]=integer(jobs.at(building),"days")-integer(jobs.at(building),"progress");
            }
        }
        if(building=="Artificial Island"){
            auto& view=previews[building];
            view["dutch_trade"]=num(spec,"dutch_trade");
            view["controlled"]=controlled(province);
            view["settled"]=dutch::founded(province);
            view["months"]=integer(object(province,"dutch_settlement"),"months");
            view["wait_months"]=dutch::wait_months;
            view["settlers"]=dutch::settlers(province);
            view["merchants"]=dutch::merchants(province);
            view["bonus"]=dutch::bonus(province);
            if(queued)view["days_left"]=integer(jobs.at(building),"days")-integer(jobs.at(building),"progress");
        }
        if(building=="Harbor")previews[building]["goods"]=object(spec,"goods");
        if(building=="Academy") {
            previews[building]["research_bonus_pct"]=10;
            previews[building]["national_limit"]=5;
            previews[building]["national_reserved"]=academy_slots_used(world,tag);
        }
    }
    return previews;
}

inline json construction_start_ready(json& world,const json& config,const std::string& id,const std::string& building,const std::string& tag,int day,const json& construction_rules=json(),bool convert_farm=false) {
    using namespace economy_detail;
    const auto check=construction_check(world,config,id,building,tag,construction_rules);
    if(!flag(check,"ok"))return check;
    const bool conversion=building=="Irrigated Rice" && rice_needs_farm(world,config,id);
    if(conversion && !convert_farm)
        return {{"ok",false},{"message","Too few free workers. Confirm conversion of one Farm into Irrigated Rice."},{"converts_farm",true}};
    const double cost=num(check,"cost");
    const int days=integer(check,"days");
    auto& country=world["countries"][tag];
    country["treasury"]=economy_money(num(country,"treasury")-cost);
    if(!world.contains("building_projects")||!world["building_projects"].is_object()) world["building_projects"]=json::object();
    world["building_projects"][id][building]={{"owner",tag},{"start_day",day},{"last_day",day},{"progress",0},{"days",days}};
    if(conversion){
        world["building_projects"][id][building]["converts_farm"]=true;
        return {{"ok",true},{"message","Farm conversion started. The Farm will keep producing until the rice field is ready."},
            {"cost",cost},{"days",days},{"converts_farm",true}};
    }
    const auto message=building=="Artificial Island"?"Artificial Island Project started.":building+" level construction started.";
    return {{"ok",true},{"message",message},{"cost",cost},{"days",days}};
}
inline json construction_start(json& world,const json& config,const std::string& id,const std::string& building,const std::string& tag,int day,const json& construction_rules=json(),bool convert_farm=false) {
    seed_economy(world,config);return construction_start_ready(world,config,id,building,tag,day,construction_rules,convert_farm);
}
inline json construction_advance(json& world,const json& config,int day) {
    using namespace economy_detail;
    json events=json::array();
    if(!world.contains("building_projects")||!world["building_projects"].is_object()) return events;
    auto& all=world["building_projects"];
    for(auto pi=all.begin();pi!=all.end();) {
        const auto id=pi.key();auto& jobs=pi.value();
        for(auto ji=jobs.begin();ji!=jobs.end();) {
            const auto building=ji.key();auto& job=ji.value();auto tag=str(job,"owner","");
            auto p=world["provinces"].find(id);
            if(p==world["provinces"].end()||owner(*p)!=tag) {events.push_back({{"type","cancelled"},{"province",id},{"building",building},{"owner",tag}});ji=jobs.erase(ji);continue;}
            if(day<=integer(job,"last_day")) {++ji;continue;}
            job["last_day"]=day;
            if(!controlled(*p)) {++ji;continue;}
            job["progress"]=integer(job,"progress")+1;
            if(integer(job,"progress")>=integer(job,"days",economy_construction_days(config,building))) {
                const bool conversion=rice_conversion(building,job);
                if((building=="Irrigated Rice" || building=="River Dam") &&
                    (!japan_site_blocker(world,config,*p,id,building).empty() || (conversion && integer(levels(*p),"Farm")<=0))){
                    events.push_back({{"type","cancelled"},{"province",id},{"building",building},{"owner",tag}});
                    ji=jobs.erase(ji);continue;
                }
                if(conversion)(*p)["buildings"]["Farm"]=integer(levels(*p),"Farm")-1;
                (*p)["buildings"][building]=integer(object(*p,"buildings"),building)+1;
                if(building=="Artificial Island")(*p)["dutch_settlement"]={{"months",0},{"founded",false},{"built_day",day}};
                if(!p->contains("building_order")||!(*p)["building_order"].is_array()) (*p)["building_order"]=json::array();
                if(!contains_tag((*p)["building_order"],building)) (*p)["building_order"].push_back(building);
                events.push_back({{"type","completed"},{"province",id},{"building",building},{"owner",tag}});ji=jobs.erase(ji);
                if(conversion)japan_record_vacancies(world,config,id);
            } else ++ji;
        }
        if(jobs.empty()) pi=all.erase(pi);else ++pi;
    }
    return events;
}
inline json construction_remove_level(json& world,const std::string& id,const std::string& building,const std::string& tag) {
    using namespace economy_detail;
    const auto reason=construction_removal_blocker(world,id,building,tag);
    if(!reason.empty())return {{"ok",false},{"message",reason}};
    auto& p=world["provinces"][id];
    p["buildings"][building]=integer(object(p,"buildings"),building)-1;
    if(building=="Artificial Island"){
        p.erase("dutch_settlement");
        return {{"ok",true},{"message","Island removed. Residents remain in the province. Construction costs are not refunded."}};
    }
    return {{"ok",true},{"message","Removed one level and freed its workers. Construction costs are not refunded."}};
}

inline double economy_army_capacity(const json& world,const json& config,const std::string& tag,const ProvinceIds* owned=nullptr) {
    using namespace economy_detail;
    double result=num(config,"base_army_capacity",600.);
    if(str(world,"id","")=="japan_1400") {
        result+=num(object(object(world,"countries"),tag),"jp_event_army_limit");
        if(!tag.empty() && tag==jp_shogunate::holder(world))result+=jp_shogunate::force_bonus;
    }
    const auto& provinces = object(world,"provinces");
    const auto& catalog = object(config,"buildings");
    auto add_capacity = [&](const json& province) {
        if (!controlled(province)) return;
        const auto& buildings = levels(province);
        for (auto it=buildings.begin(); it!=buildings.end(); ++it)
            result += num(object(catalog,it.key()),"army_capacity") * num(it.value());
    };
    if (owned) {
        for (const auto& id : *owned) add_capacity(provinces.at(id));
    } else {
        for (const auto& p : provinces) if (owner(p)==tag) add_capacity(p);
    }
    return std::max(0.,result);
}
inline double economy_military_men(const json& world,const std::string& tag) {
    using namespace economy_detail;
    double result=0.;
    for(const auto& a:object(object(world,"military"),"armies")) if(owner(a)==tag&&str(a,"status","")!="disbanded") {
        if(a.contains("regiments")&&a["regiments"].is_array()) for(const auto& r:a["regiments"]) result+=std::max(0.,num(r,"men"));
        else result+=num(a,"men");
    }
    for(auto it=object(object(world,"military"),"garrisons").begin();it!=object(object(world,"military"),"garrisons").end();++it) {
        const auto& g=it.value();const auto& p=object(object(world,"provinces"),it.key());
        if(str(g,"owner",str(p,"controller",owner(p)))!=tag) continue;
        if(g.contains("regiments")&&g["regiments"].is_array()) for(const auto& r:g["regiments"]) result+=std::max(0.,num(r,"men"));
    }
    return result;
}
inline bool economy_can_recruit(const json& world,const json& config,const std::string& tag,int additional=200,bool queued=false,const ProvinceIds* owned=nullptr) {
    using namespace economy_detail;
    double extra=0.;const auto& country=object(object(world,"countries"),tag);
    if(queued&&country.contains("recruitment_queue")&&country["recruitment_queue"].is_array())
        for(const auto& order:country["recruitment_queue"]) extra+=num(order,"remaining")*200.;
    return economy_military_men(world,tag)+extra+additional<=economy_army_capacity(world,config,tag,owned);
}
inline double economy_food_allowance(const json& world,const std::string& tag) {
    using namespace economy_detail;
    const bool japan=str(world,"id","")=="japan_1400";
    double supply=0.;
    for(const auto& p:object(world,"provinces")) if(owner(p)==tag&&controlled(p)&&habitable(p))
        supply+=(std::max(0.,num(levels(p),"Farm"))+(japan ? jp_irrigation::food(p) : 0.))*jp_irrigation::history_food(p);
    return supply;
}
inline json economy_estate_availability(const json& world,const std::string& tag) {
    using namespace economy_detail;
    const auto& row=object(object(object(world,"economy"),"frozen"),tag);
    bool shortage=num(row,"gross")<num(row,"upkeep");
    return {{"missing",shortage?json::array({"Household provisioning"}):json::array()},
        {"required",0},{"penalty",shortage?3.:0.},{"basis","ducat household upkeep"}};
}
inline json economy_set_trade_preferences(json& world,const std::string& hub,const std::string& tag,bool manual,const json& shares,const json& config=json()) {
    using namespace economy_detail;
    if(!shares.is_object()) return {{"ok",false},{"message","Shares must be a destination object."}};
    double total=0.;
    for(const auto& v:shares) {
        if(!v.is_number()||!std::isfinite(v.get<double>())||num(v)<0||num(v)>100) return {{"ok",false},{"message","Allocation must be0..100%."}};
        total+=num(v);
    }
    if(total>100.0000001) return {{"ok",false},{"message","Source allocations may total at most100%."}};
    const auto& centre=object(world,"market_centres");auto it=centre.find(hub);
    if(it==centre.end()) return {{"ok",false},{"message","Unknown market centre."}};
    auto id=it->is_string()?str(*it):str(*it,"province",str(*it,"centre",""));
    if(owner(object(object(world,"provinces"),id))!=tag) return {{"ok",false},{"message","Only the market centre owner controls its policy."}};
    if(config.is_object()&&object(world,"countries").contains(tag)) {
        const json preference={{"owner",tag},{"manual",manual},{"shares",shares}};
        auto model=economy_model(world,config,hub,preference);
        for(const auto& [target,value]:shares.items())if(target==hub||!model["regions"].contains(target))
            return {{"ok",false},{"message","Unknown or identical trade destination."}};
        for(const auto& [target,value]:shares.items())if(num(value)>0&&world.contains("economy_routes")&&!model["routes"].contains(hub+">"+target))
            return {{"ok",false},{"message","This imported economy has no configured trade link to that destination."}};
        auto limited=[&](const json& m) {
            int count=0;const auto forecast=economy_forecast(m);
            for(const auto& [key,row]:forecast["routes"].items())
                if(str(row,"merchant_owner","")==tag&&flag(row,"merchant_limited")&&flag(m["regions"].at(str(row,"source","")),"player_controlled"))++count;
            return count;
        };
        const int paused=limited(model);
        if(paused>0&&paused>limited(economy_model(world,config)))return {{"ok",false},
            {"message","Each active trade route needs one available merchant. Reduce another route or release a merchant task."},
            {"merchant_capacity",trade_merchants::route_capacity(world,tag)}};
    }
    world["economy"]["preferences"][hub]={{"owner",tag},{"manual",manual},{"shares",shares}};
    return {{"ok",true},{"message","Export allocation updated for the next unsettled month."}};
}
inline json economy_ai_build_ready(json& world,const json& config,const std::string& tag,int day,int month,const json& construction_rules=json(),const ProvinceIds* owned=nullptr) {
    using namespace economy_detail;
    auto& state=world.at("economy");
    if(object(state,"last_build").contains(tag)&&state["last_build"][tag]==month) return {{"ok",false},{"message","AI construction already considered this month."}};
    state["last_build"][tag]=month;
    const auto& provinces = object(world,"provinces");
    const auto local_ids = owned ? ProvinceIds{} : owned_province_ids(provinces,tag);
    const auto& holdings = owned ? *owned : local_ids;
    const auto& country = object(object(world,"countries"),tag);
    const auto& catalog = object(config,"buildings");
    const auto& projects = object(world,"building_projects");
    const double balance = num(country,"treasury");
    // A large, peaceful AI realm plans from its latest national totals and
    // a rotating sample of sites. All actual orders still run the full price,
    // construction and workforce checks. War and small states use every site.
    bool quiet=str(world,"id","")=="japan_1400" && owned && tag!=str(world,"player_tag","") &&
               holdings.size()>64 && country.contains("army_capacity");
    if(quiet)for(const auto& war:object(object(world,"military"),"wars"))
        if(flag(war,"active") && (str(war,"a","")==tag || str(war,"b","")==tag)){quiet=false;break;}
    const bool room=quiet?economy_military_men(world,tag)+200<=num(country,"army_capacity"):
        economy_can_recruit(world,config,tag,200,false,&holdings);
    ProvinceIds rotation;
    if(quiet){
        const size_t offset=(size_t(month)*64)%holdings.size();
        rotation.reserve(65);
        for(size_t i=0;i<64;++i)rotation.push_back(holdings[(i+offset)%holdings.size()]);
        const auto capital=str(country,"capital","");
        if(std::binary_search(holdings.begin(),holdings.end(),capital) &&
           std::find(rotation.begin(),rotation.end(),capital)==rotation.end())rotation.push_back(capital);
    }
    const auto& candidates=quiet?rotation:holdings;
    std::vector<std::string> choices=room?
        std::vector<std::string>{"Smithy","Market","Farm","Mine","Pasture","Nitrary","Armory"}:
        std::vector<std::string>{"Armory","Smithy","Market","Farm","Mine","Pasture","Nitrary"};
    const bool japan=str(world,"id","")=="japan_1400" && catalog.contains("Barracks");
    if(japan){
        // A single training area lets compound requirements share facilities.
        // Leave the capital when it is occupied and choose another home site.
        std::string base;
        const auto capital=str(country,"capital","");
        int study=0,trade=0,highest=-1;
        std::string reservoir,paddies;
        int reservoir_rank=0,remaining_fields=0;
        bool building_dam=false;
        double pending_fees=0.;
        // Keep national limits and committed upkeep exact, even outside
        // the search window. Do not lose an irrigation project mid-build.
        for(const auto& id:holdings){
            const auto& p=provinces.at(id);
            if(!controlled(p)||!habitable(p))continue;
            const auto& jobs=object(projects,id);
            const auto& built=levels(p);
            const int rank=(id==capital?100:0)+integer(built,"Barracks")+integer(built,"Stable");
            if(rank>highest){base=id;highest=rank;}
            trade+=building_trade_pct(p,catalog);
            const int limit=integer(p,"jp_irrigation_limit");
            if(limit>0 && catalog.contains("River Dam") && catalog.contains("Irrigated Rice")){
                building_dam|=jobs.contains("River Dam");
                const int remaining=limit-integer(built,"Irrigated Rice");
                if(integer(built,"River Dam")){
                    if(remaining>remaining_fields && !jobs.contains("Irrigated Rice") &&
                        economy_workforce_message(world,config,id,"Irrigated Rice").empty()){
                        remaining_fields=remaining;
                        paddies=id;
                    }
                } else if(!jobs.contains("River Dam") && integer(p,"rural")>=integer(catalog.at("Irrigated Rice"),"workers")){
                    const int score=limit*100+std::min(99,integer(p,"rural")/1000);
                    if(score>reservoir_rank){reservoir_rank=score;reservoir=id;}
                }
            }
            for(const auto& [key,level]:built.items())
                study+=integer(object(catalog,key),"research_points")*integer(built,key);
            for(const auto& [key,project]:jobs.items()){
                const auto& spec=object(catalog,key);
                study+=integer(spec,"research_points");
                trade+=integer(spec,"trade_bonus_pct");
                pending_fees+=num(spec,"upkeep");
            }
        }
        if(base.empty())return {{"ok",false},{"message","No controlled construction site."}};
        const auto& built=levels(provinces.at(base));
        const auto& jobs=object(projects,base);
        const double surplus=num(object(country,"last_economy_report"),"net")-pending_fees;
        const auto known=[&](const std::string& tech){
            return country.contains("technologies") && contains_tag(country.at("technologies"),tech);
        };
        json investment;
        auto invest=[&](const std::string& key){
            const auto& spec=catalog.at(key);
            if(jobs.contains(key) || surplus<building_upkeep(provinces.at(base),spec) ||
               balance<30.+construction_cost(world,tag,key,spec,integer(built,key)))return false;
            investment=construction_start_ready(world,config,base,key,tag,day,construction_rules);
            return investment.value("ok",false);
        };
        // A prosperous realm funds one staffed State office at the annual
        // review, using the same construction checks as player orders.
        if(month%12==0 && balance>=400.) {
            for(const std::string office:{"Agricultural Office","Commercial Office","Public Works Office"}) {
                const auto& spec=object(catalog,office);
                if(!spec.empty() && !integer(built,office) &&
                   num(object(provinces.at(base),"development"),str(spec,"development_type",""))<10 && invest(office))return investment;
            }
        }
        // One priority per month. Remaining funds can grow income between
        // investments, so new realms are not locked into upkeep-heavy starts.
        if(month%3==0 || !room || !integer(built,"Barracks")){
            std::vector<std::string> schools{"Barracks","Archery School","Stable"};
            if(known("JP_MIL_01"))schools.insert(schools.end(),{"Training Ground","Yari School"});
            if(known("JP_IND_04"))schools.push_back("Armory");
            if(known("JP_MIL_03"))schools.push_back("Military Academy");
            if(known("JP_MIL_07"))schools.insert(schools.begin()+1,"Gunsmith");
            if(known("JP_IND_06"))schools.push_back("Cannon Foundry");
            for(const auto& key:schools)if(!integer(built,key) && invest(key))return investment;
            if(!room && invest("Barracks"))return investment;
        }
        if(month%3==1 && study<30){
            for(const std::string school:{"Temple School","Library","Printing House"})
                if(study+integer(catalog.at(school),"research_points")<=30 && invest(school))return investment;
        }
        // Exploit an existing reservoir before financing another. Leave a
        // reserve for the first field and avoid taking on unaffordable upkeep.
        if(!paddies.empty() && surplus>=0.){
            const auto& spec=catalog.at("Irrigated Rice");
            if(balance>=50.+construction_cost(world,tag,"Irrigated Rice",spec,integer(levels(provinces.at(paddies)),"Irrigated Rice")))
                return construction_start_ready(world,config,paddies,"Irrigated Rice",tag,day,construction_rules,true);
        }
        if(!building_dam && paddies.empty() && !reservoir.empty() && month%3==2){
            const auto& dam=catalog.at("River Dam");
            const double reserve=80.+construction_cost(world,tag,"Irrigated Rice",catalog.at("Irrigated Rice"));
            if(surplus>=num(dam,"upkeep")+3. && balance>=construction_cost(world,tag,"River Dam",dam)+reserve)
                return construction_start_ready(world,config,reservoir,"River Dam",tag,day,construction_rules);
        }
        choices={"Fishery","Lumber Camp","Mine","Weavery","Wineyard","Paper Mill","Granary","Tax Office",
                 "Porcelain Kiln","Glassworks","Luxury Weavery","Jeweler","Farm","Smithy"};
        // Vary the investment rather than exhausting the first category.
        std::rotate(choices.begin(),choices.begin()+(unsigned(month)%choices.size()),choices.end());
        if(month%4==2 && trade<japan_trade_cap_pct)
            choices.insert(choices.begin(),{"Market","Harbor","Warehouse","Caravan Station","Post Station","Trade Center"});
    }
    if(num(country,"governed_territories")>num(country,"administrative_capacity",50)||num(country,"corruption")>10)choices.insert(choices.begin(),"Courthouse");
    // Only prosperous clans can gamble on reclaiming land. Search all
    // controlled holdings below, since the capital can be inland.
    if(japan && month%6==2 && catalog.contains("Artificial Island") &&
       balance>=num(catalog.at("Artificial Island"),"cost")+200. &&
       num(object(country,"last_economy_report"),"net")>=5. &&
       std::none_of(projects.begin(),projects.end(),[&](const json& jobs){return str(object(jobs,"Artificial Island"),"owner","")==tag;}))
        choices.insert(choices.begin(),"Artificial Island");
    // Reserve the maintenance for expensive academies before other investments.
    bool plan_academy=false;
    if(str(world,"id","")=="japan_1400" && catalog.contains("Academy")) {
        const auto& spec=catalog.at("Academy");
        const double upkeep=state_finance::price(world,tag,num(spec,"upkeep"));
        if(balance>=construction_cost(world,tag,"Academy",spec)+std::max(30.,upkeep*12.) &&
           num(object(country,"last_economy_report"),"net")>upkeep &&
           std::none_of(projects.begin(),projects.end(),[&](const json& jobs){return str(object(jobs,"Academy"),"owner","")==tag;}) &&
           academy_slots_used(world,tag)<5) {
            plan_academy=true;
            choices.insert(choices.begin(),"Academy");
        }
    }
    if(!japan)for (const auto& building : catalog.items())
        if (std::find(choices.begin(), choices.end(), building.key()) == choices.end()) choices.push_back(building.key());
    for (const auto& building : choices) {
        const auto spec = catalog.find(building);
        if (building=="Academy" && !plan_academy) continue;
        if (spec == catalog.end() || balance < construction_cost(world,tag,building,*spec) + 30.) continue;
        for (const auto& id : candidates) {
            if (!controlled(provinces.at(id)) || object(projects,id).contains(building)) continue;
            if(japan && balance<30.+construction_cost(world,tag,building,*spec,integer(levels(provinces.at(id)),building)))continue;
            if (!economy_workforce_message(world,config,id,building).empty()) continue;
            auto result = construction_start_ready(world,config,id,building,tag,day,construction_rules);
            if (result.value("ok",false)) return result;
        }
    }
    return {{"ok",false},{"message","No affordable staffed AI construction."}};
}
inline json economy_ai_build(json& world,const json& config,const std::string& tag,int day,int month,const json& construction_rules=json()) {
    seed_economy(world,config);return economy_ai_build_ready(world,config,tag,day,month,construction_rules);
}
inline void economy_apply_development_population(json& province,const json& previous_development) {
    using namespace economy_detail;
    const auto& development=object(province,"development");
    province["urban"]=integer(province,"urban")+std::max(0,integer(development,"Commerce")-integer(previous_development,"Commerce"))*1000;
    province["rural"]=integer(province,"rural")+std::max(0,integer(development,"Agriculture")-integer(previous_development,"Agriculture"))*1000;
    refresh_social_status(province);
}

// Save validation mirrors Runtime.validate_save with normalized country tags.
// It is separate from seeding: loading must reject malformed data rather than
// silently manufacture missing population or repair an overbooked workforce.
inline void validate_economy_state(const json& world,const json& config) {
    using namespace economy_detail;
    const auto& countries=object(world,"countries");const auto& provinces=object(world,"provinces");
    if(countries.empty()||provinces.empty()) throw std::invalid_argument("Missing economic world state");
    for(const auto& country:countries) require_number(country,"treasury",-1.e15);
    if(!world.contains("economy")||!world["economy"].is_object()) throw std::invalid_argument("Missing economic receipts");
    const auto& state=world["economy"];
    if(integer(state,"schema")!=1) throw std::invalid_argument("Invalid economic receipt schema");
    for(const auto& field:{"frozen","preferences","food","last_build"})
        if(!state.contains(field)||!state[field].is_object()) throw std::invalid_argument("Invalid economic ledger");
    for(const auto& field:{"month","food_day"})
        if(!state.contains(field)||(!state[field].is_null()&&(!state[field].is_number_integer()||num(state,field)<0))) throw std::invalid_argument("Invalid economic clock");
    if(!state.contains("paid")||!state["paid"].is_array()) throw std::invalid_argument("Invalid economic payments");
    std::set<std::string> paid;
    for(const auto& value:state["paid"]) {
        auto tag=str(value);
        if(!value.is_string()||!countries.contains(tag)||!paid.insert(tag).second) throw std::invalid_argument("Invalid or duplicated monthly payment");
    }
    if(state["month"].is_null()&&(!paid.empty()||!state["frozen"].empty())) throw std::invalid_argument("Payments need a settlement month");
    if(!state["food_day"].is_null()&&num(state,"food_day")>num(world,"day",num(world,"turn_number",0))) throw std::invalid_argument("Provision clock is ahead of campaign");
    for(auto it=state["food"].begin();it!=state["food"].end();++it) {
        if(!countries.contains(it.key())||!it.value().is_object()||it.value().size()!=1||!it.value().contains("food")||!it.value()["food"].is_number_integer()||num(it.value(),"food")<0) throw std::invalid_argument("Invalid daily provision allowance");
    }
    for(auto it=state["last_build"].begin();it!=state["last_build"].end();++it)
        if(!countries.contains(it.key())||!it.value().is_number_integer()||num(it.value())<0) throw std::invalid_argument("Invalid AI construction receipt");
    for(const auto& pref:state["preferences"]) {
        if(!pref.is_object()||!pref.contains("owner")||!pref["owner"].is_string()||!countries.contains(str(pref["owner"]))||!pref.contains("manual")||!pref["manual"].is_boolean()||!pref.contains("shares")||!pref["shares"].is_object()) throw std::invalid_argument("Invalid regional trade policy");
        double sum=0.;for(const auto& share:pref["shares"]) {
            if(!share.is_number()||!std::isfinite(share.get<double>())||num(share)<0||num(share)>100) throw std::invalid_argument("Invalid export share");
            sum+=num(share);
        }
        if(sum>100.0000001) throw std::invalid_argument("Export allocation exceeds100%");
    }
    if(str(world,"id","")=="japan_1400") for(const auto& country:countries)
        if(country.contains("jp_grain_reserve")) require_number(country,"jp_grain_reserve");
    for(const auto& country:countries) if(country.contains("trade_remainder")) {
        require_number(country,"trade_remainder",-.005000001);
        if(num(country,"trade_remainder")>.005000001) throw std::invalid_argument("Invalid fractional trade balance");
    }
    for(auto it=state["frozen"].begin();it!=state["frozen"].end();++it) {
        const auto& row=it.value();
        const bool roads=str(world,"id","")=="japan_1400" && row.contains("road_upkeep");
        const bool maritime=str(world,"id","")=="japan_1400" && row.contains("maritime_dues");
        const bool tariff=str(world,"id","")=="japan_1400" && row.contains("shogun_tag");
        const auto expected=6u+(row.contains("trade_exact")?1u:0u)+(roads?2u:0u)+(maritime?3u:0u)+(tariff?3u:0u);
        if(!countries.contains(it.key())||!row.is_object()||row.size()!=expected) throw std::invalid_argument("Invalid frozen settlement owner");
        if(roads) {
            require_number(row,"road_upkeep");
            require_number(row,"road_local_trade");
        }
        if(maritime){
            for(const auto key:{"maritime_dues","maritime_upkeep","maritime_trade_pp"})require_number(row,key);
            if(num(row,"maritime_upkeep")>1.35 || num(row,"maritime_dues")>10. ||
               num(row,"maritime_trade_pp")>jp_maritime::trade_limit)
                throw std::invalid_argument("Invalid frozen port settlement");
        }
        if(row.contains("trade_exact")) require_number(row,"trade_exact",-1.e15);
        for(const auto& field:{"gross","upkeep","trade","income","cost","net"}) require_number(it.value(),field,-1.e15);
    }
    if(str(world,"id","")=="japan_1400")jp_shogunate::validate(state.at("frozen"),world);
    for(auto it=provinces.begin();it!=provinces.end();++it) {
        const auto& p=it.value();
        for(const auto& field:{"urban","rural"}) if(!p.contains(field)||!p[field].is_number_integer()||num(p,field)<0) throw std::invalid_argument("Invalid saved population");
        if(!p.contains("buildings")||!p["buildings"].is_object()) throw std::invalid_argument("Missing economic building levels");
        const auto academy=num(object(p,"buildings"),"Academy");
        const bool school_job=object(object(world,"building_projects"),it.key()).contains("Academy");
        // A conquest may legitimately take a nation above five. The cap
        // governs new projects and bonuses, not ownership of existing sites.
        if((academy>0 || school_job) && (str(world,"id","")!="japan_1400" || academy+(school_job?1:0)>1))
            throw std::invalid_argument("Invalid Japanese Academy location or level");
        if(p.contains("road_upgrade") && (str(world,"id","")!="japan_1400" || !p.at("road_upgrade").is_number_integer() ||
                num(p,"road_upgrade")<0 || num(p,"road_upgrade")>2))throw std::invalid_argument("Invalid provincial road level");
        const auto islands=num(object(p,"buildings"),"Artificial Island");
        const bool island_job=object(object(world,"building_projects"),it.key()).contains("Artificial Island");
        if((islands>0 || island_job) && (str(world,"id","")!="japan_1400" ||
                !object(config,"_harbor_sites").contains(it.key()) || islands+(island_job?1:0)>1))
            throw std::invalid_argument("Invalid Japanese trading island location or level");
        const auto& jobs=object(object(world,"building_projects"),it.key());
        const auto dams=num(levels(p),"River Dam"),rice=num(levels(p),"Irrigated Rice");
        if(dams>0 || rice>0 || jobs.contains("River Dam") || jobs.contains("Irrigated Rice")){
            const auto cap=integer(p,"jp_irrigation_limit");
            if(str(world,"id","")!="japan_1400" || !habitable(p) || cap<=0 || dams+jobs.count("River Dam")>1 ||
                    ((rice>0 || jobs.contains("Irrigated Rice")) && dams!=1) || rice+jobs.count("Irrigated Rice")>cap)
                throw std::invalid_argument("Invalid Japanese river dam or irrigated rice site, level or reservation");
        }
        if(p.contains("dutch_settlement"))dutch::validate(p,integer(object(p,"buildings"),"Artificial Island"));
        const auto ports=num(object(p,"buildings"),"Harbor");
        const bool dock_job=object(object(world,"building_projects"),it.key()).contains("Harbor");
        if((ports>0 || dock_job) && (!object(config,"_harbor_sites").contains(it.key()) || ports+(dock_job?1:0)>10))
            throw std::invalid_argument("Invalid Japanese harbor location or level");
        auto labor=labor_used(p,config);
        for(auto b=p["buildings"].begin();b!=p["buildings"].end();++b)
            if(!object(config,"buildings").contains(b.key())||!b.value().is_number_integer()||num(b.value())<0||(b.key()=="Fort"&&num(b.value())>1)) throw std::invalid_argument("Invalid economic building level");
        for(auto job=object(object(world,"building_projects"),it.key()).begin();job!=object(object(world,"building_projects"),it.key()).end();++job) {
            const auto& rule=object(object(config,"buildings"),job.key());if(rule.empty()) throw std::invalid_argument("Unknown reserved workforce");
            const auto& j=job.value();
            const bool conversion=rice_conversion(job.key(),j);
            if(j.contains("converts_farm") && (!conversion || integer(levels(p),"Farm")<=0))
                throw std::invalid_argument("Invalid Farm conversion reservation");
            const auto kind=str(rule,"workforce","urban");
            if(!conversion)labor[kind]=num(labor,kind)+num(rule,"workers");
            if(!j.is_object()||!countries.contains(str(j,"owner",""))) throw std::invalid_argument("Invalid construction owner");
            for(const auto& field:{"start_day","last_day","progress","days"})
                if(!j.contains(field)||!j[field].is_number_integer()||num(j,field)<0) throw std::invalid_argument("Invalid construction clock");
            if(num(j,"days")<1||num(j,"progress")>=num(j,"days")||num(j,"start_day")<1||num(j,"last_day")<num(j,"start_day")) throw std::invalid_argument("Invalid construction progress");
        }
        for(const auto& kind:{"urban","rural","elite"}) if(!valid_labor(p,labor,kind,str(world,"id","")=="japan_1400")) throw std::invalid_argument("Overbooked economic workforce");
    }
    for(auto it=object(world,"building_projects").begin();it!=object(world,"building_projects").end();++it)
        if(!provinces.contains(it.key())) throw std::invalid_argument("Unknown construction province");
}

} // namespace wc
