// Included from military.hpp, in wc::military_detail. The bilateral opinion
// field remains compatible with existing marriage, envoy and event rewards.
// Public circumstances and time-limited, directional memories are evaluated
// on demand. No daily world/province scans and no per-day save records.
inline int clan_opinion(const json& w,const std::string& observer,const std::string& target,json* reasons=nullptr,bool peace_talks=false){
    if(str(w,"id")!="japan_1400")return 0;
    int score=0;
    auto add=[&](const char* label,int value){
        score+=value;
        if(reasons && value)reasons->push_back({{"label",label},{"value",value}});
    };
    if(observer==target){add("Our own clan",200);return score;}
    const auto& r=relation(w,observer,target);
    const auto& countries=object(w,"countries");
    const auto& ours=object(countries,observer);
    const auto& theirs=object(countries,target);
    const int today=day(w);
    const auto& date=object(w,"date");
    const int month=(number(date,"year",1400)-1400)*12+number(date,"month",1);
    add("Diplomatic ties",number(r,"opinion"));
    add("Impressed our peasants",number(object(r,"impress_opinions"),observer));
    auto shared=[&](const char* k){
        const auto s=str(ours,k);
        return !s.empty()&&s!="Unknown"&&s==str(theirs,k);
    };
    if(shared("primary_culture"))add("Shared culture",6);
    if(shared("primary_religion"))add("Shared faith",4);
    if(str(r,"status")!="alliance" && jp_shogunate::japanese_capital(w,observer) && jp_shogunate::japanese_capital(w,target) && (jp_shogunate::holder(w)==target||jp_shogunate::holder(w)==observer))add("Shogunal rivalry",-50);
    const auto& deposition=object(object(r,"emperor_deposition"),observer);
    if(str(deposition,"offender")==target)add("Deposed our Emperor",-std::max(0,100-(month-number(deposition,"month",month))));
    add("Prestige",std::clamp(number(theirs,"prestige")/6,-12,12));
    add("Infamy",-int(real(theirs,"infamy")*.6));
    const auto& provinces=object(w,"provinces");
    const auto& home=object(provinces,str(ours,"capital"));
    const auto& away=object(provinces,str(theirs,"capital"));
    if(str(home,"owner")==observer && str(away,"owner")==target){
        if(!str(home,"market").empty()&&str(home,"market")==str(away,"market"))add("Shared market",6);
        if(title(w,home,"claims",target))add("They claim our capital",-30);
        else if(title(w,home,"cores",target))add("They contest our capital",-12);
        if(title(w,away,"claims",observer))add("Our claim on their capital",-16);
        else if(title(w,away,"cores",observer))add("Our ancestral seat in their lands",-8);
    }
    const auto status=str(r,"status");
    if(status=="alliance")add("Alliance",25);
    if(status=="war"){if(!peace_talks)add("At war",-120);}
    else if(number(r,"truce_until",-1)>=today)add("Recent hostilities",-12);
    if(status=="rival"||r.value("rival",false))add("Rivalry",-35);
    if(number(r,"non_aggression_until",-1)>=today)add("Non-aggression pact",12);
    if(number(r,"access_until",-1)>=today||number(object(r,"access_grants"),observer,-1)>=today)add("Military access",5);
    if(number(r,"jp_ties_until")>month)add("Marriage pact",10);
    auto memory=[&](const char* label,const char* actor,const char* stamp,int size,int period){
        if(str(r,actor)!=target)return;
        const int age=today-number(r,stamp,-period);
        if(age>=0&&age<period)add(label,-(size*(period-age)+period-1)/period);
    };
    memory("They invaded our lands","jp_invader","jp_invasion_day",50,1825);
    memory("They broke a pact","jp_breach_by","jp_breach_day",35,1095);
    memory("They declined our offer","jp_refused_by","jp_refusal_day",8,360);
    add("Opinion limit",std::clamp(score,-200,200)-score);
    return score;
}

inline json clan_opinion_view(const json& w,const std::string& observer,const std::string& target){
    json reasons=json::array();
    const int score=clan_opinion(w,observer,target,&reasons);
    const char* feeling=score>=80?"Devoted":score>=40?"Friendly":score>=15?"Cordial":
                        score<=-60?"Hostile":score<=-15?"Wary":"Neutral";
    return {{"score",score},{"attitude",feeling},{"reasons",std::move(reasons)}};
}

inline bool clan_war_candidate(const json& w,const std::string& a,const std::string& b,int regard){
    if(str(w,"id")!="japan_1400")return true;
    const auto& rel=relation(w,a,b);
    // Defenders of the realm use their standing troops chiefly to deter
    // attacks. They may act against aggressors or a notably infamous clan.
    if(a==jp_shogunate::holder(w) && regard>-25 && real(object(object(w,"countries"),b),"infamy")<25.)return false;
    if(number(rel,"truce_until",-1)>=day(w)||number(rel,"jp_offer_until",-1)>=day(w))return false;
    return regard<40 && !(rel.contains("jp_ties_until")&&regard>=0);
}

inline json clan_treaty_preview(const json& w,const std::string& a,const std::string& b,const std::string& action){
    const auto& countries=object(w,"countries");
    const auto& sender=object(countries,a);
    const auto& recipient=object(countries,b);
    const auto& r=relation(w,a,b);
    const int today=day(w);
    const bool allied=str(r,"status")=="alliance";
    const bool gift=action=="improve_relations",dissolve=action=="end_alliance";
    const double prestige=state_finance::power(w,a,systems::diplomatic_cost(w,action));
    const double gold=gift?state_finance::price(w,a,25.):action=="purchase_access"?state_finance::price(w,a,50.):0.;
    auto quote=[&](const std::string& reason,double chance=0.){
        return json{{"chance",chance},{"reason",reason},{"prestige",prestige},{"gold",gold}};
    };
    if(str(w,"id")!="japan_1400")return quote("Clan diplomacy is only available in Japan.");
    if(a==b || neutral(a) || neutral(b) || sender.empty() || recipient.empty())return quote("Choose two clans.");
    if(sender.value("eliminated",false)||recipient.value("eliminated",false)||capital(w,a).empty()||capital(w,b).empty())
        return quote("Both clans need a seat of power.");
    if(!diplomatic_knows(w,a,b))return quote(unknown_diplomatic_target);
    if(war(w,a,b))return quote("Conclude peace first.");
    if(gift){
        if(number(r,"opinion")>=200)return quote("Diplomatic ties are already at their maximum.");
    }else if(dissolve){
        if(!allied)return quote("There is no alliance to end.");
    }else if(action=="alliance"){
        if(allied)return quote("An alliance already exists.");
    }else if(action=="non_aggression"){
        if(allied)return quote("An alliance is already in force.");
        if(number(r,"non_aggression_until",-1)>=today)return quote("A non-aggression pact is already active.");
    }else if(action=="access"||action=="purchase_access"){
        if(access(w,a,b))return quote("Military access is already granted.");
    }else return quote("Unknown diplomatic action.");
    if(!gift&&!dissolve&&number(r,"jp_retry_day")>today&&str(r,"jp_refused_by")==b)
        return quote("Recent refusal. Try again in "+std::to_string(number(r,"jp_retry_day")-today)+" days.");
    if(real(sender,"prestige")<prestige)return quote("Insufficient prestige.");
    if(real(sender,"treasury")<gold)return quote("Insufficient gold for an envoy.");
    if(gift||dissolve)return quote("",1.);
    // The projected chance uses public factors only, never hidden enemy troops.
    const double base=action=="alliance"?.36:(action=="access"||action=="purchase_access")?.62:.55;
    const double trust=clan_opinion(w,b,a)*.0055;
    const double council=std::clamp(real(sender,"jp_court_trade_pp")*.015,-.05,.05);
    const double reluctance=action=="alliance"?std::clamp(real(recipient,"war_exhaustion")*.002,0.,.20):0.;
    return quote("",std::clamp(base+trust+council-reluctance+(action=="purchase_access"?.20:0.),.02,.98));
}

// Player consent bypasses the AI roll, while costs and eligibility are still
// rechecked. This path is only reached via the pending proposal dispatcher.
inline json clan_treaty(json& w,const std::string& a,const std::string& b,const std::string& action,bool consent=false){
    const auto q=clan_treaty_preview(w,a,b,action);
    if(!str(q,"reason").empty())return result(false,str(q,"reason"));
    auto& r=w["military"]["relations"][pair(a,b)];
    const bool dissolve=action=="end_alliance";
    systems::reputation(w,a,-real(q,"prestige"),dissolve?3.:0.);
    if(action=="improve_relations"){
        auto& c=w["countries"][a];
        c["treasury"]=state_finance::money(real(c,"treasury")-real(q,"gold"));
        const int gain=std::min(25,200-number(r,"opinion"));
        r["opinion"]=number(r,"opinion")+gain;
        return result(true,"Diplomatic ties improved by "+std::to_string(gain)+".");
    }
    if(dissolve){
        r["status"]="neutral";r["jp_breach_by"]=a;r["jp_breach_day"]=day(w);
        return result(true,"Alliance dissolved. Infamy +3.");
    }
    const bool accepted=consent || random_unit(w)<real(q,"chance");
    auto out=result(true,accepted?"Agreement accepted.":"Agreement declined.");
    out["accepted"]=accepted;out["chance"]=q.at("chance");
    if(accepted){
        if(action=="alliance")r["status"]="alliance";
        else {
            const int duration=action=="non_aggression"?365:90;
            const auto field=action=="non_aggression"?"non_aggression_until":"access_until";
            if(action=="non_aggression")r[field]=day(w)+duration-1;
            else {r["access_grants"][a]=day(w)+duration-1;if(action=="purchase_access"){auto& from=w["countries"][a];auto& to=w["countries"][b];from["treasury"]=state_finance::money(real(from,"treasury")-real(q,"gold"));to["treasury"]=state_finance::money(real(to,"treasury")+real(q,"gold"));}}
            out["expires_day"]=day(w)+duration-1;
        }
    }else{
        r["jp_refused_by"]=b;r["jp_refusal_day"]=day(w);r["jp_retry_day"]=day(w)+120;
    }
    const char* title=action=="alliance"?"an alliance":(action=="access"||action=="purchase_access")?"military access":"a non-aggression pact";
    event(w,a+" proposed "+title+" to "+b+(accepted?". Accepted.":". Declined."));
    return out;
}
