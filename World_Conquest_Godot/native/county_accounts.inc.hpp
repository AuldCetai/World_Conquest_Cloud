#pragma once
// Included inside wc by economy.hpp. Derived state, owned by a Simulation.
// Only the live campaign path uses this. Standalone models, save validation
// and hypothetical trade policies keep the complete, independent input model.
class CountyAccounts {
    struct Key {
        std::string county,owner,hub;
        bool operator<(const Key& k) const {
            return std::tie(county,owner,hub)<std::tie(k.county,k.owner,k.hub);
        }
    };
    // Money is stored after per-province rounding. A road pays a tenth or
    // two tenths of positive net only, before the current national bonus.
    struct Amounts {
        int count=0,occupied=0,roads=0,trade_bonus=0;
        int64_t population=0,gross=0,upkeep=0,net=0,road_cost=0,road_tenths=0;
        double exports=0,crafts=0,attraction=0,dutch=0;
        void apply(const Amounts& v,int sign) {
            count+=sign*v.count; occupied+=sign*v.occupied; roads+=sign*v.roads;
            trade_bonus+=sign*v.trade_bonus; population+=sign*v.population;
            gross+=sign*v.gross; upkeep+=sign*v.upkeep; net+=sign*v.net;
            road_cost+=sign*v.road_cost; road_tenths+=sign*v.road_tenths;
            exports+=sign*v.exports; crafts+=sign*v.crafts;
            attraction+=sign*v.attraction; dutch+=sign*v.dutch;
        }
    };
    // Hot economic inputs. District names are interned once per campaign,
    // not copied into every price record. Keep integer population precision.
    struct Prices {
        int64_t population;
        double production,authority;
        uint32_t district;
        int road;
        bool operator==(const Prices&) const = default;
    };
    static_assert(sizeof(Prices)==32);
    struct Slot {
        std::vector<uint8_t> construction;
        double attraction=0.;
        std::string resource;
        std::array<double,4> tech{};
        bool vacancies=false;
        int urban_needed=0,rural_needed=0,elite_needed=0,development=0,bonus=0;
        double staffed_elite=0;
        int staffed_urban=0,staffed_rural=0;
        json local_gaps,service_gaps;
        ProductionBasis base{};
        Prices prices{};
        Amounts contribution;
        uint64_t seen=0;
    };
    std::unordered_map<std::string,Slot> slots;
    std::map<Key,Amounts> totals;
    std::map<Key,uint32_t> district_ids;
    std::vector<Key> districts;
    std::vector<uint8_t> comparison;
    uint32_t district(const Key& key) {
        const auto [it,added]=district_ids.try_emplace(key,static_cast<uint32_t>(districts.size()));
        if(added)districts.push_back(key);
        return it->second;
    }
    uint64_t pass=0;
    size_t visited=0;
    double household_rate=0.;
    static int64_t cents(double v){return std::llround(v*100.);}
    void remove(const Slot& s) {
        auto it=totals.find(districts.at(s.prices.district));
        if(it->second.count==1) {totals.erase(it);return;}
        it->second.apply(s.contribution,-1);
    }
public:
    // Per-pass counters let a regression catch accidental full recomputation.
    struct Work { size_t bases=0,priced=0,reassigned=0; } work;
    void begin(const json& config) {
        ++pass;
        visited=0;
        work={};
        household_rate=economy_detail::num(economy_detail::object(config,"rules"),"household_upkeep_per_1000");
    }
    void observe(const std::string& id,const json& p,const std::string& hub,const std::string& county,
                 const json& config,const json& tech) {
        using namespace economy_detail;
        auto& s=slots[id]; s.seen=pass; ++visited;
        const auto& buildings=levels(p);
        static const json no_order;
        const auto& order=p.contains("building_order")?p.at("building_order"):no_order;
        const auto& tag=owner(p);
        const auto resource=str(p,"resource","");
        const bool active=controlled(p);
        const int urban=integer(p,"urban"),rural=integer(p,"rural");
        if(urban<0||rural<0)throw std::invalid_argument("Invalid population");
        const auto population=static_cast<int64_t>(urban)+rural;
        const bool understaffed=p.contains("jp_vacancies")||p.contains("service_vacancies");
        const std::array<double,4> effects={num(tech,"agriculture_output_pct"),num(tech,"industry_output_pct"),
                                            num(tech,"iron_output_pct"),num(tech,"silver_output_pct")};
        const bool fresh=!s.contribution.count;
        if(p.contains("service_vacancies")&&!p.contains("levy_cooldown_until"))
            throw std::invalid_argument("Missing provincial service date.");
        const bool staff_changed=(s.elite_needed>0 && (workforce_available(p,"elite")!=s.staffed_elite || local_development(p)!=s.development)) || understaffed!=s.vacancies || (understaffed ?
            (s.staffed_urban!=urban || s.staffed_rural!=rural || s.local_gaps!=object(p,"jp_vacancies") ||
             s.service_gaps!=object(p,"service_vacancies")) : (urban<s.urban_needed || rural<s.rural_needed));
        // Compare an exact, self-delimiting encoding of both values, including
        // building order. A hash alone could miss a real construction edit.
        comparison.clear();
        json::to_msgpack(buildings,comparison);
        json::to_msgpack(order,comparison);
        const bool changed=fresh || s.construction!=comparison || s.resource!=resource ||
                           s.tech!=effects || staff_changed;
        if(changed) {
            const auto& catalog=object(config,"buildings");
            for(const auto& [key,n]:buildings.items())
                if(!catalog.contains(key)||!n.is_number_integer()||num(n)<0)
                    throw std::invalid_argument("Invalid building level");
            const auto labor=labor_used(p,config);
            if(!valid_labor(p,labor,"urban",true)||!valid_labor(p,labor,"rural",true))
                throw std::invalid_argument("Insufficient province workforce");
            s.base=production_basis(p,config,tech,labor);
            s.urban_needed=integer(labor,"urban");s.rural_needed=integer(labor,"rural");s.elite_needed=integer(labor,"elite");s.staffed_elite=s.elite_needed>0?workforce_available(p,"elite"):0.;s.development=int(local_development(p));
            s.construction=comparison;s.resource=resource;s.tech=effects;s.vacancies=understaffed;
            if(understaffed){
                s.staffed_urban=urban;s.staffed_rural=rural;
                s.local_gaps=object(p,"jp_vacancies");s.service_gaps=object(p,"service_vacancies");
            }
            ++work.bases;
        }
        const auto* previous=fresh?nullptr:&districts.at(s.prices.district);
        const bool moved=fresh || previous->owner!=tag || previous->hub!=hub || previous->county!=county;
        const double dutch_income=active && integer(buildings,"Artificial Island")>0 ?
            num(object(object(config,"buildings"),"Artificial Island"),"dutch_trade")+
            (dutch::founded(p)?dutch::bonus(p):0) : 0.;
        const auto attraction=num(p,"market_attraction_bonus");
        const Prices current{population,systems::effect(p,"production"),num(p,"authority",100.),
                             moved?district({county,tag,hub}):s.prices.district,japan_roads::level(p)};
        const bool control_changed=(s.contribution.occupied==0)!=active;
        if(!changed&&!control_changed&&current==s.prices&&attraction==s.attraction&&dutch_income==s.contribution.dutch)return;
        if(changed||control_changed)s.bonus=building_trade_pct(p,object(config,"buildings"));
        if(!fresh&&(moved||control_changed))++work.reassigned;
        auto row=price_production(s.base,double(population),household_rate,current.production,current.authority,active);
        ++work.priced;
        Amounts a;
        a.count=1;a.occupied=!active;a.population=population;a.trade_bonus=s.bonus;
        a.gross=cents(row.gross);a.upkeep=cents(row.upkeep);a.net=cents(row.net);
        a.roads=current.road!=0;a.road_cost=cents(japan_roads::upkeep(current.road));
        a.road_tenths=std::max<int64_t>(0,a.net)*current.road;
        a.dutch=dutch_income;
        if(active){a.exports=s.base.exports;a.crafts=s.base.crafts;a.attraction=attraction*population;}
        if(!fresh)remove(s);
        s.attraction=attraction;
        s.contribution=a;s.prices=current;
        totals[districts.at(current.district)].apply(a,1);
    }
    void finish(json& nations) {
        // A province may become neutral, or leave the simplified AI path
        // on conquest. Only visit stale slots if any went missing.
        if(visited!=slots.size())for(auto it=slots.begin();it!=slots.end();){
            if(it->second.seen==pass){++it;continue;}
            if(it->second.contribution.count)remove(it->second);
            it=slots.erase(it); ++work.reassigned;
        }
        for(const auto& [key,a]:totals)if(a.trade_bonus>0){
            auto& nation=nations.at(key.owner);
            nation["building_trade_pct"]=std::min(economy_detail::japan_trade_cap_pct,
                economy_detail::integer(nation,"building_trade_pct")+a.trade_bonus);
        }
    }
    bool empty() const { return totals.empty(); }
    void post(const json& model,json& regions,json& income,json* owners) const {
        using namespace economy_detail;
        for(const auto& [key,a]:totals) {
            auto& region=regions.at(key.hub);
            const auto& tag=key.owner;
            const double gross=a.gross/100.,cost=a.upkeep/100.,net=a.net/100.;
            region["population"]=region["population"].get<int64_t>()+a.population;
            region["gross"]=num(region,"gross")+gross;
            region["upkeep"]=num(region,"upkeep")+cost;
            region["net"]=num(region,"net")+net;
            region["crafts"]=num(region,"crafts")+a.crafts;
            region["export_capacity"]=num(region,"export_capacity")+a.exports;
            region["attraction_weight"]=num(region,"attraction_weight")+a.attraction;
            region["owners"][tag]=num(region["owners"],tag)+net;
            const double road=a.roads?a.road_tenths/1000.*(1.+trade_rate(model,tag)):0.;
            income[tag]=num(income,tag)+net+road+a.dutch;
            if(!owners)continue;
            auto& base=(*owners)[tag];
            base["gross"]=num(base,"gross")+gross;
            base["upkeep"]=num(base,"upkeep")+cost;
            if(a.roads || a.dutch>0.)base["trade_exact"]=num(base,"trade_exact")+a.dutch+road;
            if(a.roads) {
                base["road_upkeep"]=num(base,"road_upkeep")+a.road_cost/100.;
                base["road_local_trade"]=num(base,"road_local_trade")+road;
            }
        }
    }
    json view(const std::string& viewer) const {
        std::map<std::string,Amounts> owned;
        for(const auto& [key,a]:totals)if(!key.county.empty() && key.owner==viewer)owned[key.county].apply(a,1);
        json out=json::object();
        for(const auto& [county,a]:owned)out[county]={{"count",a.count},{"occupied",a.occupied},
            {"gross",a.gross/100.},{"upkeep",(a.upkeep+a.road_cost)/100.},{"net",(a.gross-a.upkeep-a.road_cost)/100.}};
        return out;
    }
};
