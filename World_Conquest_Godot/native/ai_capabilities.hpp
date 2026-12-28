#pragma once
#include "nation.hpp"
#include "military.hpp"
#include "country_actions.hpp"
#include "japan_ronin_court.hpp"
#include "estate_quests.hpp"
#include "map_trade.hpp"
namespace wc::actors { inline json decision(json&,const json&,const std::string&,const std::string&); }
namespace wc {

inline void ai_receipt(json& w,const std::string& tag,const std::string& capability,const json& result){
    auto& row=w["ai_capabilities"]["decisions"][tag][capability];if(!row.is_object())row=json::object();
    row["attempts"]=row.value("attempts",0)+1;row["day"]=w.at("day");
    if(result.value("ok",false))row["successes"]=row.value("successes",0)+1;
}
#include "japan_envoys.inc.hpp"
inline json ai_diplomatic_answer(json& w,int option){
    using namespace military_detail;auto& pending=w["events"]["pending"];if(pending.empty()||systems::text(pending[0],"type")!="ai_diplomacy")return result(false,"No diplomatic proposal.");
    const auto proposal=pending[0];if(option!=0&&option!=1)return result(false,"Choose Accept or Decline.");
    if(str(w,"id")=="japan_1400")return clan_answer(w,proposal,option);
    const auto actor=systems::text(proposal,"sender"),player=systems::text(w,"player_tag"),action=systems::text(proposal,"action");
    if(option==1){
        // A positive player answer must be deterministic, not a second AI roll.
        if(war(w,actor,player)||!w["countries"].contains(actor))return result(false,"The proposed agreement is no longer valid.");
        const auto cost=state_finance::power(w,actor,systems::diplomatic_cost(w,action));if(real(w["countries"][actor],"prestige")<cost){pending.erase(pending.begin());return result(true,"The sender can no longer afford this agreement.");}
        systems::reputation(w,actor,-cost,0);auto& rel=w["military"]["relations"][pair(actor,player)];
        if(action=="alliance")rel["status"]="alliance";else if(action=="non_aggression")rel["non_aggression_until"]=day(w)+4;else if(action=="access")rel["access_grants"][actor]=day(w)+90;
        else return result(false,"Unknown diplomatic proposal.");
    }
    pending.erase(pending.begin());return result(true,option?"Diplomatic agreement accepted.":"Diplomatic agreement declined.");
}
inline void ai_tactical_capabilities(json& w,const std::string& player){
    using namespace military_detail;if(day(w)%3)return;
    std::vector<std::string> ids;for(const auto& a:object(object(w,"military"),"armies").items())if(systems::text(a.value(),"owner")!=player&&systems::text(a.value(),"owner")!="Neutral"&&live(a.value()))ids.push_back(a.key());
    for(const auto& key:ids){const auto& a=w["military"]["armies"][key];if(systems::text(a,"status")!="moving"||morale(a)>.5)continue;
        const auto target=systems::text(object(a,"movement"),"target");if(w["provinces"].contains(target)&&systems::effect(w["provinces"][target],"attrition",0.)>=.003)ai_receipt(w,systems::text(a,"owner"),"stop_move",military_stop_move(w,systems::text(a,"owner"),key));
    }
}
// The military tick already has current holdings. Review readiness and
// envoys without another world census. The full planner still runs monthly.
inline void ai_field_reviews(json& w,const json& rules,const military_detail::CapitalIndex& index){
    using namespace military_detail;
    const auto& player=w.at("player_tag").get_ref<const std::string&>();
    const int today=day(w);
    const auto& provinces=w.at("provinces");
    std::set<std::string> fighting;
    for(const auto& war:object(object(w,"military"),"wars"))if(war.value("active",false)){
        fighting.insert(str(war,"a"));
        fighting.insert(str(war,"b"));
    }
    for(const auto& tag:index.active){
        if(tag==player || neutral(tag))continue;
        auto& country=w.at("countries").at(tag);
        const bool front=fighting.count(tag)!=0;
        const int offset=ai_review_day(tag);
        if(front && (today+offset)%7==0)country["budget"]["army_maintenance"]=100;
        // Allow the existing opening embassy round to complete first. Never
        // change a treaty cooldown or a human Accept/Decline decision.
        if(today<=28 || (today+offset)%(front?3:7)!=0 ||
           number(country,"jp_next_embassy")>today ||
           ai_review_day(tag)==number(w.at("date"),"day"))continue;
        const auto own=index.owned.find(tag);
        if(own==index.owned.end())continue;
        std::set<std::string> neighbours;
        for(const auto& id:own->second){
            const auto& p=provinces.at(id);
            if(!national_land(p))continue;
            for(const auto& edge:array(p,"neighbors"))if(edge.is_string()){
                auto pos=provinces.find(edge.get_ref<const std::string&>());
                if(pos==provinces.end())continue;
                const auto& other=province_owner(*pos);
                if(other!=tag && index.active.count(other))neighbours.insert(other);
            }
        }
        clan_envoys(w,rules,tag,neighbours);
    }
}
inline void ai_country_month(json& w,const json& nation_rules,const json& content,const json& economy,const std::string& tag,int month,const ProvinceIds* holdings=nullptr){
    using namespace nation_detail;
    if(tag==systems::text(w,"player_tag")||!known(w,tag))return;
    auto& ledger=w["ai_capabilities"];ledger["version"]=1;
    if(!ledger.contains("months"))ledger["months"]=json::object();
    if(ledger["months"].value(tag,-1)>=month)return;ledger["months"][tag]=month;
    auto& c=w["countries"][tag];const int day=integer(w,"day");ProvinceIds owned;std::set<std::string> neighbours;
    auto& provinces = w.at("provinces");
    const auto local_ids = holdings ? ProvinceIds{} : owned_province_ids(provinces,tag);
    for (const auto& id : holdings ? *holdings : local_ids) {
        const auto& province = provinces.at(id);
        if (!habitable(province)) continue;
        owned.push_back(id);
        for (const auto& neighbour : military_detail::array(province,"neighbors")) {
            if (!neighbour.is_string()) continue;
            const auto next = provinces.find(neighbour.get_ref<const std::string&>());
            if (next == provinces.end()) continue;
            const auto& other = owner(*next);
            if (other != tag && known(w,other)) neighbours.insert(other);
        }
    }
    if(owned.empty())return;
    bool fighting=false;for(const auto& other:neighbours)if(military_detail::war(w,tag,other))fighting=true;
    // Coalition opponents need not share a border with this clan.
    if(!fighting && systems::text(w,"id")=="japan_1400") {
        for(const auto& other:w.at("countries").items())if(military_detail::war(w,tag,other.key())){fighting=true;break;}
    }
    c["budget"]["army_maintenance"]=fighting?100:60;c["budget"]["cultural"]=num(c,"religious_unity",100)<80?50:25;c["budget"]["taxation"]=num(c,"stability",75)<40?35:50;
    ai_receipt(w,tag,"budget",systems::result(true,"Balanced budget"));
    for(const auto& id:owned){auto& p=w["provinces"][id];p["development_focus"]=num(object(p,"development"),"Infrastructure")<2?"Infrastructure":"Agriculture";}
    ai_receipt(w,tag,"development",systems::result(true,"Development focus"));
    if(!w.contains("jp_research_month") && num(c,"treasury")>140)for(const auto& tech:content.at("technologies")){
        auto answer=country_research(w,content,tag,tech.at("id"));ai_receipt(w,tag,"research",answer);if(answer.value("ok",false))break;
    }
    // A profitable peace does not turn every hereditary house into a republic.
    // Centralization requires a stable, prestigious, substantial tribal realm.
    if(!c.value("nomadic",false)&&num(c,"stability")>=80&&num(c,"prestige")>=60){
        const auto family=systems::text(c,"government_type");
        const std::string desired=family=="tribal"&&owned.size()>=10?"feudal_monarchy":family=="republic"?"merchant_republic":"";
        if(!desired.empty()&&systems::text(c,"governance")!=desired)ai_receipt(w,tag,"government",actors::decision(w,content,tag,"government_"+desired));
    }
    for(const auto& hub:object(w,"market_centres").items()){
        const auto id=hub.value().is_string()?str(hub.value()):systems::text(hub.value(),"province",systems::text(hub.value(),"centre"));
        if(w["provinces"].contains(id)&&owner(w["provinces"][id])==tag)ai_receipt(w,tag,"trade_policy",economy_set_trade_preferences(w,hub.key(),tag,false,json::object()));
    }
    if(num(c,"religious_unity",100)<20&&!c.contains("national_religion")){
        const auto religions=society_shares(w,tag,"religions",holdings);std::string preferred;double largest=70.;
        for(const auto& faith:religions.items())if(faith.value().get<double>()>largest){largest=faith.value();preferred=faith.key();}
        if(!preferred.empty())ai_receipt(w,tag,"national_religion",country_set_religion(w,tag,preferred));
    }
    const auto map_purchase=map_trade::ai_purchase(w,tag,neighbours);
    if(map_purchase.value("ok",false))ai_receipt(w,tag,"purchase_maps",map_purchase);
    const auto shares=nation_culture_shares(w,tag,"cultures",holdings);
    for(const auto& culture:shares.items())if(culture.key()!=systems::text(c,"primary_culture")&&num(culture.value(),"percentage")>=5&&culture_index(c,culture.key())<3){ai_receipt(w,tag,"culture",nation_change_acceptance_ready(w,nation_rules,tag,culture.key(),1,day,&shares));break;}
    if(object(c,"foreign_estates").size()>=4){std::string suspended;for(const auto& e:object(c,"foreign_estates").items())if(!systems::active(c,"foreign_estates",e.key(),e.value())){suspended=e.key();break;}
        if(!suspended.empty())ai_receipt(w,tag,"foreign_estates",systems::estate_action(w,tag,"foreign_estates:"+suspended,"suspend"));}
    for(const auto& culture:object(c,"culture_acceptance").items())if(str(culture.value())=="Accepted"||str(culture.value())=="Integrated"){
        const auto key=culture.key()+" Burghers";
        if(!object(c,"foreign_estates").contains(key))ai_receipt(w,tag,"foreign_estates",nation_accept_foreign_estate_ready(w,nation_rules,tag,culture.key(),"burghers",&shares));break;
    }
    for(const auto group:{"estates","foreign_estates"}){
        std::vector<std::string> names;for(const auto& e:object(c,group).items())names.push_back(e.key());
        for(const auto& name:names){auto& estate=c[group][name];if(!systems::active(c,group,name,estate))continue;const auto key=std::string(group)+":"+name;
            const auto kind=systems::text(estate,"type",name);
            if(num(estate,"loyalty",50)<35&&num(c,"treasury")>80)ai_receipt(w,tag,"estate_interactions",systems::estate_action(w,tag,key,"gift"));
            else if(num(estate,"embellishment",10)>25&&num(estate,"loyalty",50)>55)ai_receipt(w,tag,"estate_interactions",systems::estate_action(w,tag,key,"audit"));
            else if(num(c,"treasury")<20&&num(estate,"loyalty",50)>60)ai_receipt(w,tag,"estate_interactions",systems::estate_action(w,tag,key,"levy"));
            if(loyalty(estate,kind,nation_rules)<50)for(const auto& privilege:object(object(nation_rules,"estate_privileges"),kind).items()){
                const auto selected=estate.value("privileges",json::array());if(num(privilege.value(),"loyalty")>0&&std::find(selected.begin(),selected.end(),privilege.key())==selected.end()){ai_receipt(w,tag,"privileges",nation_toggle_privilege_ready(w,nation_rules,tag,name,privilege.key()));break;}
            }
        }
    }
    estate_quests::ai(w,nation_rules,tag,holdings);
    if(num(c,"religious_unity",100)<85)for(const auto& policy:systems::obj(systems::rules(w),"religious_policies").items()){
        if(!object(c,"religious_modifiers").contains(policy.key())||num(c["religious_modifiers"][policy.key()],"expires_day",1e12)<=day){auto answer=systems::religious_policy(w,tag,policy.key(),false);ai_receipt(w,tag,"religion",answer);if(answer.value("ok",false))break;}
    }
    // Foreign relations are reviewed once per month, with a conservative reserve.
    if(systems::text(w,"id")=="japan_1400")clan_envoys(w,nation_rules,tag,neighbours);
    else for(const auto& other:neighbours){
        if(military_detail::war(w,tag,other))continue;const auto& rel=military_detail::relation(w,tag,other);const double view=military_detail::opinion(w,tag,other);
        if(other!=systems::text(w,"player_tag")&&view>=40&&view<75&&num(c,"prestige")>=3&&military_detail::strength(w,other)>military_detail::strength(w,tag)*1.5&&num(rel,"non_aggression_until",-1)<day){ai_receipt(w,tag,"diplomacy",military_treaty(w,tag,other,"non_aggression"));break;}
        if(other!=systems::text(w,"player_tag")&&view>=50&&view<75&&num(c,"prestige")>=2&&num(rel,"access_until",-1)<day){ai_receipt(w,tag,"diplomacy",military_treaty(w,tag,other,"access"));break;}
        if(num(c,"treasury")>100&&view<75){ai_receipt(w,tag,"diplomacy",military_treaty(w,tag,other,"improve_relations"));break;}
        if(view>=75&&num(c,"prestige")>=5&&systems::text(rel,"status")!="alliance"){
            if(other==systems::text(w,"player_tag")){
                if(day>=num(w["countries"][other],"last_ai_offer",-90)+90){w["countries"][other]["last_ai_offer"]=day;w["events"]["pending"].push_back({{"type","ai_diplomacy"},{"sender",tag},{"action","alliance"},{"heading","Diplomatic proposal"},{"title",systems::text(c,"name",tag)+" proposes an alliance"},{"description","Accepting creates an alliance. You may be called into future wars."},{"options",json::array({{{"label","Decline"}},{{"label","Accept"}}})}});}
            }else if(!object(object(w,"nation"),"subjects").contains(other)&&military_detail::strength(w,tag)>military_detail::strength(w,other)*1.5&&num(c,"prestige")>=15)ai_receipt(w,tag,"subjects",nation_offer_subject(w,nation_rules,tag,other,fighting?"tributary":"vassal",day));
            else ai_receipt(w,tag,"diplomacy",military_treaty(w,tag,other,"alliance"));
            break;
        }
    }
    std::vector<std::string> armies;for(const auto& a:object(object(w,"military"),"armies").items())if(owner(a.value())==tag)armies.push_back(a.key());
    for(const auto& key:armies){auto& a=w["military"]["armies"][key];if(!military_detail::live(a)||systems::text(a,"status")!="stationed")continue;
        ai_receipt(w,tag,"replenishment",military_replenish(w,tag,key));
        const auto& p=w["provinces"][systems::text(a,"province")];const auto formation=systems::effect(p,"battle")<.9?"skirmish":"line";
        if(systems::text(a,"formation")!=formation)ai_receipt(w,tag,"formation",military_set_formation(w,tag,key,formation));
        if(military_detail::men(a)>2400&&num(p,"religious_supply",1)*systems::effect(p,"supply")<.8){json split=json::object();for(const auto& r:a["regiments"])split[systems::text(r,"unit")]=integer(split,systems::text(r,"unit"))+1;for(auto& v:split)v=v.get<int>()/2;ai_receipt(w,tag,"split",jp_service::split(w,tag,key,split));break;}
    }
    if(num(c,"treasury")<0&&!c.value("recruitment_queue",json::array()).empty())ai_receipt(w,tag,"recruitment_cancel",military_cancel_recruitment(w,tag));
    if(num(c,"treasury")<-50)for(const auto& id:owned){bool removed=false;for(const auto& building:object(w["provinces"][id],"buildings").items())if(num(object(object(economy,"buildings"),building.key()),"upkeep")>num(object(object(economy,"buildings"),building.key()),"output")&&building.key()!="Fort"&&building.key()!="Artificial Island"){
        auto answer=construction_remove_level(w,id,building.key(),tag);ai_receipt(w,tag,"remove_building",answer);if(answer.value("ok",false)){removed=true;break;}}
        if(removed)break;
    }
    systems::estate_weights(c);
}
} // namespace wc
