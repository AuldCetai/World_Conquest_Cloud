// Shared by monthly and staggered field reviews. Existing cooldowns and
// player consent rules apply regardless of the planner that initiated it.
inline json clan_answer(json& w,const json& proposal,int option){
    using namespace military_detail;
    const auto actor=str(proposal,"sender"),player=str(w,"player_tag"),action=str(proposal,"action");
    auto& pending=w["events"]["pending"];
    pending.erase(pending.begin());
    if(!object(w,"countries").contains(actor)||actor==player||
        (action!="alliance" && action!="non_aggression" && action!="access" && action!="purchase_access"))
        return result(true,"The proposal has lapsed.");
    auto& r=w["military"]["relations"][pair(actor,player)];
    if(r.is_object())r.erase("jp_offer_until");
    if(!option){
        r["jp_refused_by"]=player;r["jp_refusal_day"]=day(w);r["jp_retry_day"]=day(w)+360;
        return result(true,"Proposal declined. This clan will wait a year before offering again.");
    }
    const auto answer=clan_treaty(w,actor,player,action,true);
    if(!answer.value("ok",false))return result(true,"Proposal lapsed. "+str(answer,"message"));
    return answer;
}

inline void clan_envoys(json& w,const json& rules,const std::string& tag,const std::set<std::string>& neighbours){
    using namespace military_detail;
    if(str(w,"id")!="japan_1400" || tag==str(w,"player_tag"))return;
    const int today=day(w);
    const auto& countries=object(w,"countries");
    const auto& sender=object(countries,tag);
    if(sender.empty() || sender.value("eliminated",false)||sender.value("unconditional_surrender",false)||
       today<number(sender,"jp_next_embassy")||capital(w,tag).empty())return;
    const auto player=str(w,"player_tag");
    const bool player_ready=today>=number(object(countries,player),"last_ai_offer",-120)+120 &&
                            array(object(w,"events"),"pending").empty();
    const MilitaryPlanningIndex index(w);
    const auto& foes=index.enemies(tag);
    const auto& allies=*index.allies(w,tag);
    const auto& clients=subjects(w);
    const auto shogun=jp_shogunate::holder(w);
    const double own_strength=std::max(200.,strength(w,tag));
    const auto& existing=object(object(w,"military"),"relations");
    int truces=0;
    auto partners=neighbours;
    partners.insert(allies.begin(),allies.end());
    for(const auto& [other,c]:countries.items()){
        if(other==tag||neutral(other)||c.value("eliminated",false))continue;
        const auto& r=object(existing,pair(tag,other));
        if(number(r,"non_aggression_until",-1)>=today)++truces;
        if(r.contains("jp_ties_until")||number(r,"opinion")>=25)partners.insert(other);
    }
    // A real common enemy can unite distant houses. No global friendship
    // shopping: other approaches stay local or follow existing ties.
    for(const auto& foe:foes)for(const auto& partner:index.enemies(foe))
        if(partner!=tag)partners.insert(partner);
    struct Plan {std::string clan,action; double score=0.; bool common=false;} best;
    std::set<std::string> corridors;
    if(!foes.empty()){
        const auto& provinces=object(w,"provinces");
        auto borders_foe=[&](const json& location){
            for(const auto& id:travel_neighbors(location))if(id.is_string()&&
                foes.count(province_owner(object(provinces,id.get_ref<const std::string&>()))))return true;
            return false;
        };
        if(scoped_capitals && scoped_capitals->world==&w){
            for(const auto& owner:neighbours){
                const auto group=scoped_capitals->owned.find(owner);
                if(foes.count(owner)||group==scoped_capitals->owned.end())continue;
                for(const auto& id:group->second)if(borders_foe(provinces.at(id))){corridors.insert(owner);break;}
            }
        }else for(const auto& location:provinces){
            const auto& owner=province_owner(location);
            if(neighbours.count(owner)&&!foes.count(owner)&&!corridors.count(owner)&&borders_foe(location))
                corridors.insert(owner);
        }
    }
    for(const auto& other:partners){
        const auto& c=object(countries,other);
        if(c.empty() || c.value("eliminated",false)||c.value("unconditional_surrender",false)||
           neutral(other)||foes.count(other)||other==tag)continue;
        const auto& rel=relation(w,tag,other);
        const int ours=opinion(w,tag,other);
        const bool allied=allies.count(other)>0;
        auto consider=[&](const std::string& action,double score,bool common=false){
            if(score<=best.score)return;
            if(action!="subject"&&!str(clan_treaty_preview(w,tag,other,action),"reason").empty())return;
            best={other,action,score,common};
        };
        if(allied){
            if(ours<=-20)consider("end_alliance",180.-ours);
            continue;
        }
        if(number(rel,"jp_retry_day")>today || number(rel,"truce_until",-1)>=today ||
           number(rel,"jp_offer_until",-1)>=today || ours<-12)continue;
        const auto& their_allies=*index.allies(w,other);
        bool common=false,conflict=false;
        for(const auto& foe:foes){
            if(index.enemies(other).count(foe))common=true;
            if(their_allies.count(foe))conflict=true;
        }
        for(const auto& ally:allies)if(index.enemies(other).count(ally))conflict=true;
        if(conflict)continue;
        const int theirs=opinion(w,other,tag);
        const bool human=other==player;
        const bool can_offer=!human||player_ready;
        const auto ratio=strength(w,other)/own_strength;
        const bool border=neighbours.count(other)>0;
        const bool danger=border&&ratio>=1.45;
        const bool pact=number(rel,"non_aggression_until",-1)>=today;
        const bool kin=rel.contains("jp_ties_until");
        const int trust=std::min(ours,theirs);
        // Prefer useful neighbours and marriage partners over alphabetical
        // order. Vary close ties deterministically without spending combat RNG.
        unsigned tie=2166136261u;
        for(unsigned char ch:tag+other+std::to_string(today/180))tie=(tie^ch)*16777619u;
        const double appeal=trust+(border?8:0)+(common?30:0)+(kin?18:0)+
                            std::min(ratio,2.)*5.+(tie%13);
        const bool independent=!clients.contains(tag)&&!clients.contains(other);
        const bool room=allies.size()<(foes.empty()?1u:2u) && (human||their_allies.size()<2);
        if(can_offer && independent && room && trust>=(common?10:32) && (border||kin||common))
            consider("alliance",95.+appeal,common);
        if(can_offer && border && !pact && truces<1 && trust>=-5 &&
           (danger || (!foes.empty() && !common && trust>=5)))
            consider("non_aggression",65.+appeal+(danger?20.:0.));
        // Access matters if this neighbour borders a current enemy.
        if(can_offer && corridors.count(other) && trust>=8 && !access(w,tag,other))
            {consider("access",80.+appeal);if(real(sender,"treasury")>=150.&&theirs<20)consider("purchase_access",90.+appeal);}
        if(!human && independent && border && trust>=55 && number(rel,"opinion")>=50 &&
           other!=shogun && ratio<.60 && real(sender,"prestige")>=systems::diplomatic_cost(w,"subject") &&
           number(rel,"jp_subject_retry")<=today)
            consider("subject",85.+appeal);
        const double reserve=foes.empty()?65.:125.;
        if(room && trust<38 && theirs>=-25 && real(sender,"treasury")>=reserve+state_finance::price(w,tag,25.) &&
           real(sender,"prestige")>=2 && (border||common||kin))
            consider("improve_relations",20.+appeal);
    }
    if(best.clan.empty())return;
    const auto& other=best.clan;
    const auto& action=best.action;
    auto& rel=w["military"]["relations"][pair(tag,other)];
    w["countries"][tag]["jp_next_embassy"]=today+90;
    if(action=="subject"){
        rel["jp_subject_retry"]=today+365;
        ai_receipt(w,tag,"subjects",nation_offer_subject(w,rules,tag,other,foes.empty()?"vassal":"tributary",today));
        return;
    }
    if(other==player && action!="end_alliance" && action!="improve_relations"){
        const auto title=action=="alliance"?"an alliance":(action=="access"||action=="purchase_access")?"military access":"a non-aggression pact";
        const std::string effect=action=="alliance"?"Our courts will grant one another military access and may call each other into wars.":
            (action=="access"||action=="purchase_access")?"Our armies request passage through your lands for 90 days, with no obligation to fight. A purchased agreement pays you 50 gold before inflation.":
            "For 365 days we pledge peace. Breaking the pact costs additional stability.";
        const std::string motive=best.common?"We face a common enemy. ":(action=="access"||action=="purchase_access")?"Our armies need passage to the front. ":
            action=="non_aggression"?"Our border needs peace. ":"Our houses would be stronger together. ";
        const int regard=opinion(w,tag,other);
        const std::string message=motive+effect+"\n\nTheir opinion of us: "+(regard>=0?"+":"")+
            std::to_string(regard)+". The sender pays the diplomatic cost.";
        w["events"]["pending"].push_back({{"type","ai_diplomacy"},{"sender",tag},{"action",action},
            {"heading","Clan envoy"},{"title",str(sender,"short_name",tag)+" proposes "+title},
            {"description",message},{"options",json::array({{{"label","Decline"}},{{"label","Accept"}}})}});
        w["countries"][player]["last_ai_offer"]=today;
        rel["jp_offer_until"]=today+1;
        ai_receipt(w,tag,"diplomacy",result(true,"Envoy sent."));
        return;
    }
    const auto outcome=military_treaty(w,tag,other,action);
    const bool accepted=outcome.value("accepted",outcome.value("ok",false));
    ai_receipt(w,tag,"diplomacy",result(accepted,str(outcome,"message")));
}
