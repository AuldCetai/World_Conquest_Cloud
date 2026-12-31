// Included from expansion_governance.hpp inside wc::expansion.
// A council preview and a call use the same current treasuries, subject
// contracts and reserve limits. Never store a projected source of income.
namespace imperial_detail {
constexpr int cost = 4;
struct Share {
    std::string tag;
    long long cents;
    int men;
};

struct Plan {
    json view;
    std::vector<Share> shares;
};

inline json totals(const json& country,int troops) {
    return {{"gold",num(country,"treasury")},{"manpower",int(num(country,"manpower"))},
            {"troops",troops},{"population",country.value("merchant_population",0LL)}};
}

inline Plan assess(const json& w,const std::string& actor) {
    const auto& m=obj(w,"mandate_state");
    const auto& countries=obj(w,"countries");
    const auto& provinces=obj(w,"provinces");
    const auto holder=text(m,"holder");
    const auto& emperor=obj(countries,holder);
    const auto& court=obj(provinces,text(emperor,"capital"));
    const int cooldown=std::max(0,m.value("call_until",0)-w.value("day",0));
    const double mandate=std::clamp(num(m,"value"),0.,100.);
    const int room=std::max(0,int(num(emperor,"manpower_capacity"))-int(num(emperor,"manpower")));
    const bool ruler=!holder.empty() && holder==actor;
    std::string block;
    if(!ruler)block="Only the Emperor can issue an imperial call.";
    else if(emperor.value("eliminated",false) || num(emperor,"governed_territories")<=0 ||
            military_detail::controller(court)!=holder)block="Restore control of the imperial seat.";
    else if(cooldown>0)block="The annual imperial call has already been used.";
    else if(mandate<cost)block="An imperial call requires 4 Mandate.";

    // Index the army roster and active relations once per request. Reuse
    // the same strength cache for every local liberty calculation.
    military_detail::MilitaryPlanningIndex index(w);
    auto summary=[&](const std::string& tag){
        int n=0;
        for(const auto& [id,a]:index.owned(tag))
            if(military_detail::live(*a))n+=military_detail::men(*a);
        return totals(obj(countries,tag),n);
    };
    const auto crown=summary(holder);
    auto total=crown;
    std::set<std::string> at_war;
    for(const auto& war:obj(obj(w,"military"),"wars")){
        if(!war.value("active",false))continue;
        at_war.insert(text(war,"a"));
        at_war.insert(text(war,"b"));
    }
    Plan plan;
    int districts=0,cooperating=0,silver_sources=0,manpower_sources=0;
    long long silver=0,offered=0;
    for(const auto& [tag,s]:obj(obj(w,"nation"),"subjects").items()){
        if(!commissions::internal(w,tag))continue;
        ++districts;
        const auto local=summary(tag);
        total["gold"]=num(total,"gold")+num(local,"gold");
        for(const auto key:{"manpower","troops","population"})
            total[key]=total.at(key).get<long long>()+local.at(key).get<long long>();
        const auto& c=obj(countries,tag);
        const auto& seat=obj(provinces,text(c,"capital"));
        if(num(c,"governed_territories")<=0 || text(seat,"owner")!=tag ||
           military_detail::controller(seat)!=tag || at_war.count(tag) ||
           !index.enemies(tag).empty() || military_detail::disloyal_subject(w,tag))continue;
        ++cooperating;
        const double distance=std::hypot(num(seat,"x")-num(court,"x"),num(seat,"y")-num(court,"y"));
        const double rate=(.05+.001*mandate)/(1.+distance/2000.);
        const double floor_gold=std::max(50.,3.*num(c,"monthly_army_upkeep"));
        const int floor_men=std::max(200,int(std::ceil(.5*num(c,"manpower_capacity"))));
        const auto cents=static_cast<long long>(std::floor(std::max(0.,num(c,"treasury")-floor_gold)*100.*rate+1e-8));
        const int men=int(std::floor(std::max(0.,num(c,"manpower")-floor_men)*rate+1e-8));
        if(cents>0)++silver_sources;
        silver+=cents;
        offered+=men;
        if(cents>0 || men>0)plan.shares.push_back({tag,cents,men});
    }
    // Allocate a constrained call proportionately. Rounding cumulative
    // entitlements prevents either losing people or overdrawing a district.
    const long long taken=std::min<long long>(offered,room);
    long long seen=0,assigned=0;
    for(auto& row:plan.shares){
        if(!row.men)continue;
        seen+=row.men;
        const auto upto=seen*taken/offered;
        row.men=int(upto-assigned);
        assigned=upto;
        if(row.men>0)++manpower_sources;
    }
    total["gold"]=economy_money(num(total,"gold"));
    std::string silver_block=block,reserves_block=block;
    if(block.empty()){
        if(!silver)silver_block="No cooperating district has surplus silver.";
        if(!room)reserves_block="Imperial manpower reserves are full.";
        else if(!taken)reserves_block="No cooperating district can spare reservists.";
    }
    plan.view={{"holder",holder},{"ruler",ruler},{"crown",crown},{"total",total},
        {"districts",districts},{"cooperating",cooperating},{"mandate_cost",cost},{"cooldown",cooldown},
        {"silver",{{"amount",silver/100.},{"contributors",silver_sources},{"block",silver_block}}},
        {"reserves",{{"amount",taken},{"contributors",manpower_sources},{"block",reserves_block}}}};
    return plan;
}

// Preserve any fractional legacy balance. Ordinary two-decimal treasuries
// use integer cents for both halves of the transfer.
inline void transfer_gold(json& country,long long cents) {
    const auto balance=num(country,"treasury");
    const auto whole=std::llround(balance*100.);
    country["treasury"]=std::abs(balance-whole/100.)<1e-9 ? (whole+cents)/100. : balance+cents/100.;
}
}

inline json imperial_reserves(const json& w,const std::string& actor) {
    return imperial_detail::assess(w,actor).view;
}

inline json imperial_call(json& w,const std::string& actor,const std::string& type) {
    if(type!="silver" && type!="reserves")return systems::result(false,"Choose silver or manpower reserves.");
    if(actor.empty() || actor!=mandate_effects::holder(w))return systems::result(false,"Only the Emperor can issue an imperial call.");
    const auto plan=imperial_detail::assess(w,actor);
    const auto& choice=plan.view.at(type);
    const auto reason=text(choice,"block");
    if(!reason.empty())return systems::result(false,reason);
    auto& m=w.at("mandate_state");
    auto& countries=w.at("countries");
    const int until=w.value("day",0)+365;
    long long paid=0;
    auto contributors=json::object();
    for(const auto& row:plan.shares){
        const auto debit=type=="silver"?row.cents:row.men;
        if(!debit)continue;
        auto& district=countries.at(row.tag);
        if(type=="silver")imperial_detail::transfer_gold(district,-debit);
        else district["manpower"]=int(num(district,"manpower"))-int(debit);
        paid+=debit;
        const auto& contract=w.at("nation").at("subjects").at(row.tag);
        contributors[row.tag]={{"until",until},{"term",contract.value("since_day",0)}};
    }
    auto& crown=countries.at(actor);
    if(type=="silver")imperial_detail::transfer_gold(crown,paid);
    else crown["manpower"]=int(num(crown,"manpower"))+int(paid);
    m["value"]=num(m,"value")-imperial_detail::cost;
    m["call_until"]=until;
    m["call_contributors"]=std::move(contributors);
    auto result=systems::result(true,type=="silver"?"Provincial silver reached the imperial treasury.":"Provincial reservists joined the imperial reserve.");
    result["amount"]=choice.at("amount");
    result["contributors"]=choice.at("contributors");
    return result;
}

inline void reserve_ai(json& w,const std::string& actor) {
    const auto& m=obj(w,"mandate_state");
    if(actor==text(w,"player_tag") || actor!=text(m,"holder") || num(m,"value")<45. ||
       num(m,"call_until")>num(w,"day"))return;
    const auto& c=obj(obj(w,"countries"),actor);
    const bool short_of_men=num(c,"manpower")<.35*num(c,"manpower_capacity");
    const bool short_of_gold=num(c,"treasury")<std::max(50.,3.*num(c,"monthly_army_upkeep"));
    if(short_of_men && imperial_call(w,actor,"reserves").value("ok",false))return;
    if(short_of_gold)imperial_call(w,actor,"silver");
}
