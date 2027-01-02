#pragma once
// Observation-safe presentation adapters. Commands still use the simulation
// planners; map/UI never receive raw enemy personnel or hidden tactical records.
#include "intelligence.hpp"
namespace wc {
inline json diplomacy_view(const json& world,const std::string& viewer,const std::string& tag) {
    using namespace military_detail;const auto& countries=object(world,"countries");if(!countries.contains(tag))return result(false,"Unknown country.");
    if(!diplomatic_knows(world,viewer,tag))return result(false,unknown_diplomatic_target);
    json out={{"ok",true},{"country",tag},{"allies",json::array()},{"enemies",json::array()},{"rivals",json::array()},{"subjects",json::array()},{"overlord",""},{"army_men",nullptr}};
    const bool japan=str(world,"id")=="japan_1400";
    if(japan){
        out["shogun"]=jp_shogunate::holder(world);
        out["clans"]=json::array();
        for(const auto& clan:countries.items()){
            if(neutral(clan.key()) || clan.value().value("eliminated",false)||!diplomatic_knows(world,viewer,clan.key()))continue;
            out["clans"].push_back({{"tag",clan.key()},{"opinion",clan_opinion(world,clan.key(),viewer)}});
        }
        if(viewer!=tag){
            out["their_opinion"]=clan_opinion_view(world,tag,viewer);
            out["our_opinion"]=clan_opinion_view(world,viewer,tag);
            for(const auto action:{"improve_relations","alliance","end_alliance","access","purchase_access","non_aggression"})
                out["treaties"][action]=clan_treaty_preview(world,viewer,tag,action);
        }
    }
    for(const auto& other:countries.items())if(!neutral(other.key())&&other.key()!=tag) {
        if(japan&&other.value().value("eliminated",false))continue;
        const auto& rel=relation(world,tag,other.key());const auto status=str(rel,"status");
        if(status=="alliance")out["allies"].push_back(other.key());if(war(world,tag,other.key()))out["enemies"].push_back(other.key());
        if(rel.value("rival",false)||status=="rival")out["rivals"].push_back(other.key());
    }
    for(const auto& contract:object(object(world,"nation"),"subjects").items()) {
        if(str(contract.value(),"overlord")==tag)out["subjects"].push_back({{"tag",contract.key()},{"kind",str(contract.value(),"kind")}});
        if(contract.key()==tag)out["overlord"]=str(contract.value(),"overlord");
    }
    out["prestige"]=real(countries[tag],"prestige");out["infamy"]=real(countries[tag],"infamy");out["diplomatic_standing"]=systems::diplomatic_modifier(world,tag);
    out["ruler"]=str(object(countries[tag],"household_people"),"ruler");out["ruler_name"]=str(object(object(object(world,"people"),"records"),str(out,"ruler")),"name","Unknown");
    out["capital"]=capital(world,tag);out["relation"]=relation(world,viewer,tag);
    if(tag==viewer||(viewer==str(world,"player_tag")&&object(world,"developer").value("reveal_information",false)))out["army_men"]=national_men(world,tag);
    return out;
}
inline json war_banners(const json& world,const std::string& viewer) {
    using namespace military_detail;json banners=json::array();std::set<std::string> seen;
    for(const auto& wi:object(object(world,"military"),"wars").items()) {
        const auto& war=wi.value();if(!war.value("active",false)||(str(war,"a")!=viewer&&str(war,"b")!=viewer))continue;
        const auto id=str(war,"declaration_id",wi.key());if(!seen.insert(id).second)continue;
        const auto& declaration=object(object(object(world,"military"),"declarations"),id);
        bool attack=false;for(const auto& tag:array(declaration,"attackers"))if(tag==viewer)attack=true;
        const auto enemy=declaration.empty()?(str(war,"a")==viewer?str(war,"b"):str(war,"a")):str(declaration,attack?"defender":"attacker");
        banners.push_back({{"id",id},{"enemy",enemy},{"score",real(war,"score")*(str(war,"a")==viewer?1.:-1.)}});
    }return banners;
}
inline json war_report(const json& world,const std::string& viewer,const std::string& id) {
    using namespace military_detail;bool allowed=false;for(const auto& banner:war_banners(world,viewer))if(banner["id"]==id)allowed=true;
    if(!allowed)return result(false,"This is not one of your active wars.");
    const auto& military=object(world,"military");auto declaration=object(object(military,"declarations"),id);
    if(declaration.empty())return result(false,"This campaign lacks the declaration record.");
    auto out=result(true,"");out["declaration"]=declaration;out["battle_history"]=json::array();
    for(const auto& battle:object(object(military,"battle_history"),id))out["battle_history"].push_back(battle);out["participants"]=json::object();out["battles"]=json::array();
    for(const auto side:{"attackers","defenders"})for(const auto& tv:array(declaration,side)) {
        auto tag=tv.get<std::string>();json losses=nullptr;bool complete=true;
        for(const auto& w:object(military,"wars"))if(str(w,"declaration_id")==id&&(str(w,"a")==tag||str(w,"b")==tag)) {
            if(!object(w,"casualties").contains(tag)){complete=false;continue;}
            if(losses.is_null())losses=0;losses=losses.get<int>()+number(object(w,"casualties"),tag);
        }
        if(!complete)losses=nullptr;
        json row={{"side",side},{"casualties",losses},{"men",nullptr},{"manpower",nullptr},{"war_exhaustion",nullptr}};
        if(tag==viewer||(viewer==str(world,"player_tag")&&object(world,"developer").value("reveal_information",false))){row["men"]=national_men(world,tag);row["manpower"]=number(object(object(world,"countries"),tag),"manpower");row["war_exhaustion"]=real(object(object(world,"countries"),tag),"war_exhaustion");}
        out["participants"][tag]=row;
    }
    for(const auto& battle:object(military,"battles").items()) {
        bool own=false;for(const auto& av:array(battle.value(),"participants"))if(str(object(object(military,"armies"),av.get<std::string>()),"owner")==viewer)own=true;
        if(!own)continue;json history=json::array();for(const auto& round:array(battle.value(),"history")) {
            if(!object(round,"wars").contains(id))continue;
            history.push_back({{"day",number(round,"day")},{"round",str(round,"round")},{"losses",object(object(round,"wars"),id)}});
        }
        if(!history.empty())out["battles"].push_back({{"province",battle.key()},{"status",str(battle.value(),"status")},{"history",history}});
    }return out;
}
// A spectator receives a deliberately small, reconstructed report. Never
// copy a deployment or live unit record into a public observation.
inline void japan_battle_intel(const json& w,const std::string& viewer,const json& battle,json& out){
    using namespace military_detail;
    const auto province=str(battle,"province");
    const auto& p=object(object(w,"provinces"),province);
    std::string source;
    if(controller(p)==viewer&&fort(p))source="Castle watch";
    if(source.empty())for(const auto& a:object(object(w,"military"),"armies")){
        if(str(a,"owner")!=viewer||!live(a)||men(a)<=0||a.contains("movement")||
           str(a,"general_id").empty()||number(object(a,"leader_skills"),"maneuver")<2)continue;
        const auto& edges=array(p,"neighbors");
        if(std::find(edges.begin(),edges.end(),physical(a))!=edges.end()){
            source="Field scouts";
            break;
        }
    }
    const auto contracts=intelligence_detail::subjects(w);
    bool shared=false;
    for(std::size_t n=0;n<out["sides"].size();++n){
        const auto& side=battle["sides"][n];
        bool ally=false;
        for(const auto& tag:array(side,"tags"))if(tag.is_string()&&
            intelligence_detail::related(w,tag.get_ref<const std::string&>(),viewer,contracts))ally=true;
        if((!ally&&source.empty())||!side.contains("men"))continue;
        shared|=ally;
        // Use the frozen daily snapshot. A neighbouring scout cannot see
        // commanders' names, exact morale, army IDs, dice or the damage log.
        const int group=ally?200:500;
        const int base=number(side,"men")/group*group;
        auto& contacts=out["sides"][n]["observation"];
        contacts={{"source",ally?"Allied dispatch":source},{"low",base},{"high",base+group-1}};
        if(side.contains("morale"))contacts["morale"]=real(side,"morale")>.65?"Steady":real(side,"morale")>.35?"Shaken":"Wavering";
        if(ally){
            contacts["commander"]=str(side,"general_name");
            contacts["stratagem"]=str(side,"stratagem");
        }
    }
    out["intel_source"]=source.empty()?(shared?"Allied dispatches":"Distant banners"):source;
}
inline json battle_report(const json& w,const std::string& viewer,const std::string& province){
    using namespace military_detail;const auto& battles=object(object(w,"military"),"battles");if(!battles.contains(province))return result(false,"No battle recorded here.");const auto& b=battles[province];bool own=false;
    for(const auto& key:array(b,"participants"))if(str(object(object(object(w,"military"),"armies"),key.get<std::string>()),"owner")==viewer)own=true;
    const auto visible=intelligence_detail::strings(intelligence_detail::array(intelligence_detail::state(w,viewer),"visible"));
    const bool seen=intelligence_detail::developer_reveal(w,viewer)||visible.count(province);
    if(!seen&&(!own||str(b,"status")=="active"))return result(false,"This battle is outside current sight.");
    if(viewer==str(w,"player_tag")&&object(w,"developer").value("reveal_information",false))own=true;
    if(!own){json public_battle={{"province",province},{"status",str(b,"status")},{"sides",json::array()},{"history",json::array()}};
        if(str(b,"combat_mode")=="japan_phases")public_battle["combat_mode"]="japan_phases";
        for(const auto& side:array(b,"sides"))public_battle["sides"].push_back({{"tags",array(side,"tags")},{"unknown",true},{"front",json::array()},{"back",json::array()},{"reserve",json::array()},{"retreated",json::array()}});
        if(str(w,"id")=="japan_1400"&&str(b,"combat_mode")=="japan_phases")japan_battle_intel(w,viewer,b,public_battle);
        return {{"ok",true},{"public_only",true},{"battle",public_battle},{"units",json::object()}};}
    return {{"ok",true},{"battle",b},{"units",object(b,"unit_snapshot")}};
}
inline json tactical_markers(const json& world,const std::string& viewer,const json& observed) {
    using namespace military_detail;json markers=json::array();const auto& ps=object(world,"provinces");
    const auto& vision=intelligence_detail::state(world,viewer);auto visible=intelligence_detail::strings(intelligence_detail::array(vision,"visible"));
    // Keep the observer's actual sight here even when the map is revealed.
    intelligence_detail::ProvinceCursor provinces(ps,visible.size());
    for(const auto& id:visible) {
        const auto* p=provinces.next(id);
        if(p&&fort(*p))markers.push_back({{"kind","fort"},{"province",id}});
    }
    const auto& military=object(world,"military");
    for(const auto kind:{"battles","sieges"})for(const auto& item:object(military,kind).items())if(visible.count(item.key())&&(str(item.value(),"status")!="resolved"||(std::string(kind)=="battles"&&number(item.value(),"last_day",-999)>=day(world)-1))) {
        json marker={{"kind",std::string(kind)=="battles"?"battle":"siege"},{"province",item.key()},{"resolved",str(item.value(),"status")=="resolved"}};
        if(std::string(kind)=="battles"){marker["flags"]=json::array();std::set<std::string> flags;for(const auto& side:array(item.value(),"sides"))for(const auto& tag:array(side,"tags"))flags.insert(tag.get<std::string>());for(const auto& tag:flags)marker["flags"].push_back(tag);}
        if(std::string(kind)=="sieges")marker["progress"]=real(item.value(),"progress");
        if(item.value().contains("ming_wall_reduction"))marker["ming_wall_reduction"]=item.value().at("ming_wall_reduction");
        markers.push_back(marker);
    }
    std::set<std::string> contact;std::map<std::string,std::set<std::string>> stationed;
    for(const auto& army:observed["armies"])stationed[str(army,"province")].insert(str(army,"owner"));
    for(const auto& army:observed["armies"]) {
        const auto target=str(army,"target");if(target.empty()||!visible.count(target))continue;
        for(const auto& other:stationed[target])if(war(world,str(army,"owner"),other))contact.insert(target);
    }
    for(const auto& id:contact)markers.push_back({{"kind","contact"},{"province",id}});
    return markers;
}
} // namespace wc
