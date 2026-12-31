// Included from expansion_governance.hpp in wc::expansion.
inline std::string commission_block(const json& w,const std::string& actor,const std::string& tag){
    const auto& m=obj(w,"mandate_state");
    if(!commissions::internal(w,tag) || num(obj(obj(w,"countries"),tag),"governed_territories")<=0)
        return "This jurisdiction is outside the imperial administration.";
    if(actor!=text(m,"holder") && actor!=tag)return "Only the Emperor or this local administration may issue a charge.";
    if(commissions::district(w,tag).days>0)return "This annual charge is already in force.";
    if(military_detail::war(w,tag,text(m,"holder")))return "Rival courts cannot coordinate during a war.";
    if(actor==tag && num(obj(obj(w,"countries"),actor),"treasury")<25.)return "The local treasury needs 25 gold.";
    if(actor!=tag && num(m,"value")<2.)return "The throne needs 2 Mandate.";
    return {};
}
inline json commission(json& w,const std::string& actor,const std::string& tag,const std::string& order){
    const auto* charge=commissions::lookup(order);
    if(!charge)return systems::result(false,"Unknown commission.");
    const auto reason=commission_block(w,actor,tag);
    if(!reason.empty())return systems::result(false,reason);
    auto& m=w["mandate_state"];
    if(actor==tag){
        auto& c=w["countries"][tag];c["treasury"]=economy_money(num(c,"treasury")-25.);
    }else m["value"]=num(m,"value")-2.;
    const auto& pact=w.at("nation").at("subjects").at(tag);
    m["commissions"][tag]={{"order",order},{"term",pact.value("since_day",0)},{"until",w.value("day",0)+365}};
    return systems::result(true,text(w["countries"][tag],"name")+" · "+charge->label+" for one year.");
}
// Keep the light daily nation snapshot free of per-subject army comparisons.
inline json provincial_book(const json& w,const std::string& actor){
    json entries=json::object(),orders=json::array();
    const auto holder=mandate_effects::holder(w);
    for(const auto& item:commissions::charges)
        orders.push_back({{"id",item.id},{"name",item.label},{"dues",item.dues},{"liberty",item.liberty},
            {"unrest",item.unrest},{"hiring",item.hiring}});
    for(const auto& [tag,s]:obj(obj(w,"nation"),"subjects").items()){
        if(!commissions::internal(w,tag))continue;
        const auto d=commissions::district(w,tag);
        const auto liberty=military_detail::subject_liberty(w,tag);
        const auto& c=obj(obj(w,"countries"),tag);
        entries[tag]={{"title",d.base.title},{"local",actor==tag},{"seat",text(c,"capital")},
            {"annual",d.charge?d.charge->label:"Ordinary administration"},{"days",d.days},
            {"dues",d.dues()},{"unrest",d.unrest()},{"hiring",d.hiring()},{"crisis",d.disputed},
            {"liberty",liberty},{"suspended",num(liberty,"value")>50.},{"block",commission_block(w,actor,tag)}};
    }
    const auto year=int(num(obj(w,"date"),"year",1400));
    return {{"districts",entries},{"orders",orders},{"ruler",holder==actor},{"year",year}};
}
inline void commission_ai(json& w,const std::string& actor){
    if(actor!=mandate_effects::holder(w)||num(obj(w,"mandate_state"),"value")<45.)return;
    // At most one intervention a quarter. Reserve political capital for
    // reforms and leave the human governor's own choice open.
    const int day=int(num(w,"day"));
    auto& m=w["mandate_state"];
    if(day-int(num(m,"last_visit",-90))<90)return;
    const military_detail::MilitaryPlanningIndex index(w);
    std::string choice,order;double best=0;
    for(const auto& [tag,s]:obj(obj(w,"nation"),"subjects").items()){
        if(tag==text(w,"player_tag")||!commission_block(w,actor,tag).empty())continue;
        const double liberty=num(military_detail::subject_liberty(w,tag),"value");
        const auto d=commissions::district(w,tag);
        const auto& c=obj(obj(w,"countries"),tag);
        if(liberty>=43 && liberty<60 && best<3){best=3;choice=tag;order="relief";}
        else if(d.base.hiring<=-10 && liberty<42 && (!index.enemies(tag).empty() || !index.enemies(actor).empty()) && best<2){best=2;choice=tag;order="muster";}
        else if(liberty<30 && num(c,"stability")>=65 && best<1){best=1;choice=tag;order="audit";}
    }
    if(!choice.empty())commission(w,actor,choice,order);
    m["last_visit"]=day;
}
