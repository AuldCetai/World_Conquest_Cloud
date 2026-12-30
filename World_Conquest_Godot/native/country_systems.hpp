#pragma once
#include "nation.hpp"
#include "government_reform_policy.hpp"
namespace wc {
inline std::string country_reform_geography(const json& w,const std::string& tag,const json& spec){
 const auto& c=systems::obj(systems::obj(w,"countries"),tag);
 if(spec.contains("requires_primary_culture")&&systems::text(c,"primary_culture")!=systems::text(spec,"requires_primary_culture"))return "Requires Japanese primary culture.";
 if(spec.value("requires_japanese_capital",false)&&!jp_shogunate::japanese_capital(w,tag))return "Requires a capital in a Japanese Region.";
 return "";
}
inline void country_shift_values(json& c,const json& shifts){for(const auto& item:shifts.items())c["values_base"][item.key()]=std::clamp(systems::num(systems::obj(c,"values_base"),item.key())+item.value().get<double>(),-5.,5.);}
inline void country_law_effects(json& w,const std::string& tag){
    auto& c=w["countries"][tag];const auto& rules=systems::obj(w,"country_rules");json values=systems::obj(c,"values_base"),effects=json::object();
    for(const auto& axis:rules.at("axes"))if(!values.contains(axis.at("id")))values[axis.at("id").get<std::string>()]=0;
    for(const auto& v:systems::obj(c,"idea_values").items())values[v.key()]=systems::num(values,v.key())+v.value().get<double>();
    for(auto& value:values)value=std::clamp(value.get<double>(),-5.,5.);c["values"]=values;
    double income=1,upkeep=1,manpower=1,levy_cost=1;double expansion_speed=std::clamp(systems::num(systems::obj(c,"idea_effects"),"expansion_speed",.1),.1,1.);c["conscription_fraction"]=.015;c["inactive_laws"]=json::array();c["inactive_reforms"]=json::array();
    auto apply=[&](const json& spec){const auto& e=systems::obj(spec,"effects");expansion_speed=std::max(expansion_speed,systems::num(e,"expansion_speed",.1));if(e.contains("conscription_fraction"))c["conscription_fraction"]=e["conscription_fraction"];income*=systems::num(e,"income_multiplier",1);upkeep*=systems::num(e,"army_upkeep_multiplier",1);manpower*=systems::num(e,"manpower_multiplier",1);levy_cost*=systems::num(e,"peasant_levy_cost_multiplier",1);for(const auto key:{"heretic_tolerance","heathen_tolerance","authority_bonus","estate_privilege_slots_bonus"})effects[key]=systems::num(effects,key)+systems::num(e,key);};
    apply(json{{"effects",systems::obj(c,"idea_effects")}});
    if(systems::num(values,"society")<=-3)effects["estate_privilege_slots_bonus"]=1;
    c["value_weapon_quality"]=systems::num(values,"progress")>=3?1:0;
    // Signed per-tier tradeoffs: the opposite pole applies the exact reverse.
    // Feed the existing economy/manpower/religion consumers, not a second model.
    for(const auto& axis:rules.at("axes")){
        const double tier=systems::num(values,systems::text(axis,"id"));const auto& e=systems::obj(axis,"per_tier_effects");
        income*=std::max(.01,1.+tier*systems::num(e,"income_multiplier"));
        upkeep*=std::max(.01,1.+tier*systems::num(e,"army_upkeep_multiplier"));
        manpower*=std::max(.01,1.+tier*systems::num(e,"manpower_multiplier"));
        effects["authority_bonus"]=systems::num(effects,"authority_bonus")+tier*systems::num(e,"authority_bonus");
    }
    for(const auto& chosen:systems::obj(c,"enacted_laws").items()){
        const auto& catalog=systems::obj(systems::obj(systems::obj(rules,"categories"),chosen.key()),"laws");if(!chosen.value().is_string()||!catalog.contains(chosen.value().get<std::string>()))throw std::invalid_argument("Unknown saved law.");const auto& law=catalog[chosen.value().get<std::string>()];
        if(meets_values(c,law))apply(law);else c["inactive_laws"].push_back(chosen.value());
    }
    const auto& tiers=systems::obj(systems::obj(rules,"government_reforms"),systems::text(c,"government_type"));bool prior=true;
    for(int tier=1;tier<=5;++tier){const auto key=std::to_string(tier),choice=systems::text(systems::obj(c,"reforms"),key);const auto& spec=systems::obj(systems::obj(tiers,key),choice);if(choice.empty()){prior=false;continue;}if(spec.empty())throw std::invalid_argument("Invalid reform for government family.");if(prior&&meets_values(c,spec)&&country_reform_geography(w,tag,spec).empty()&&(!spec.contains("tags")||std::find(spec["tags"].begin(),spec["tags"].end(),tag)!=spec["tags"].end())){apply(spec);}else{c["inactive_reforms"].push_back(choice);prior=false;}}
    if(systems::text(systems::obj(w,"mandate_state"),"holder")==tag){int n=0;for(const auto& spec:systems::obj(rules,"mandate").value("reforms",json::array()))if(++n<=systems::num(systems::obj(w,"mandate_state"),"reforms"))apply(spec);}
    c["expansion_speed"]=std::clamp(expansion_speed,.1,1.);c["laws"]=effects;c["estate_privilege_slots_bonus"]=systems::num(effects,"estate_privilege_slots_bonus");c["law_income_multiplier"]=income;c["law_army_upkeep_multiplier"]=upkeep;c["law_manpower_multiplier"]=manpower;c["law_peasant_levy_cost_multiplier"]=levy_cost;c["religious_dirty"]=true;
}
inline std::string country_reform_block(const json& w,const std::string& tag,int tier,const std::string& choice){
    const auto& c=systems::obj(systems::obj(w,"countries"),tag);const auto& config=systems::obj(w,"country_rules");const auto& spec=systems::obj(systems::obj(systems::obj(systems::obj(config,"government_reforms"),systems::text(c,"government_type")),std::to_string(tier)),choice);
    if(spec.contains("tags")&&std::find(spec["tags"].begin(),spec["tags"].end(),tag)==spec["tags"].end())return "This reform belongs to Kamchatkan fishing societies.";
    if(tier<1||tier>5||spec.empty())return "Reform is unavailable to this government type.";
    const auto lock=country_locked_reform(w,tag,std::to_string(tier));if(!lock.empty())return lock;
    for(int prior=1;prior<tier;++prior){const auto previous=systems::text(systems::obj(c,"reforms"),std::to_string(prior));const auto& earlier=systems::obj(systems::obj(systems::obj(systems::obj(config,"government_reforms"),systems::text(c,"government_type")),std::to_string(prior)),previous);if(previous.empty()||earlier.empty()||!meets_values(c,earlier))return "An active previous reform tier is required.";}
    if(int(systems::num(systems::obj(w,"date"),"year",1400))<1400+(tier-1)*50)return "This reform tier unlocks in "+std::to_string(1400+(tier-1)*50)+".";
    if(!meets_values(c,spec))return "Required national Values are not met.";
    const auto geography=country_reform_geography(w,tag,spec);if(!geography.empty())return geography;
    if(systems::text(systems::obj(c,"reforms"),std::to_string(tier))==choice)return "Already enacted.";
    if(systems::num(w,"day")<systems::num(systems::obj(c,"reform_days"),std::to_string(tier),-365)+365)return "This tier has a365-day cooldown.";
    if(systems::num(c,"treasury")<state_finance::price(w,tag,systems::num(spec,"gold"))||systems::num(c,"prestige")<state_finance::power(w,tag,systems::num(spec,"prestige")))return "Insufficient gold or prestige.";
    return "";
}
inline json country_reform(json& w,const std::string& tag,int tier,const std::string& choice,bool refresh=true){
    const auto reason=country_reform_block(w,tag,tier,choice);if(!reason.empty())return systems::result(false,reason);
    auto& c=w["countries"][tag];const auto& spec=w["country_rules"]["government_reforms"][c["government_type"].get<std::string>()][std::to_string(tier)][choice];
    c["treasury"]=state_finance::money(systems::num(c,"treasury")-state_finance::price(w,tag,systems::num(spec,"gold")));systems::reputation(w,tag,-state_finance::power(w,tag,systems::num(spec,"prestige")),0);c["reforms"][std::to_string(tier)]=choice;c["reform_days"][std::to_string(tier)]=w["day"];country_shift_values(c,systems::obj(spec,"values"));country_law_effects(w,tag);if(refresh)systems::refresh_religion(w);return systems::result(true,"Government reform enacted.");
}
inline void country_initialize(json& w,const json& rules){
    if(!rules.is_object()||rules.value("version",0)!=1)throw std::invalid_argument("Country rules version unsupported.");
    if(w.contains("country_model")&&(!w["country_model"].is_object()||w["country_model"].value("version",0)!=1))throw std::invalid_argument("Saved country model unsupported.");
    if(w.contains("government_model")&&(!w["government_model"].is_object()||w["government_model"].value("version",0)!=1))throw std::invalid_argument("Unsupported saved government model.");
    const bool clan_upgrade=!w.contains("japanese_clans_model");
    const bool upgrade=!w.contains("country_model"),government_upgrade=!w.contains("government_model");w["country_rules"]=rules;w["country_model"]={{"version",1}};
    for(auto& item:w["countries"].items()){auto& c=item.value();c["ignore_values_requirements"]=false;
        if(!c.contains("reform_award_year"))c["reform_award_year"]=int(systems::num(systems::obj(w,"date"),"year",1400));
        if(!c.contains("professionalism"))c["professionalism"]=0.;
        for(const auto key:{"enacted_laws","law_days","values_base","reforms","reform_days"}){if(!c.contains(key))c[key]=json::object();if(!c[key].is_object())throw std::invalid_argument("Invalid country law/value state.");}
        if(!c["enacted_laws"].contains("conscription"))c["enacted_laws"]["conscription"]="voluntary";
        for(const auto& value:c["values_base"])if(!value.is_number()||value.get<double>()<-5||value.get<double>()>5)throw std::invalid_argument("Invalid national value.");
        if(!c.contains("household")){auto authored=systems::obj(systems::obj(rules,"households"),item.key());c["household"]=authored;for(const auto key:{"ruler","heir","consort"})if(!c["household"].contains(key))c["household"][key]=systems::text(c,key,"Not recorded (TODO)");}
        if(!c["household"].is_object())throw std::invalid_argument("Invalid saved household.");
        for(const auto& day:c["law_days"])if(!day.is_number_integer()||day.get<int>()<0)throw std::invalid_argument("Invalid saved law cooldown.");
        if(government_upgrade&&c.contains("values"))c["values_base"]=c["values"];
        if(!c.contains("government_type")){
            auto kind=systems::text(c,"governance");const auto& overrides=systems::obj(rules,"government_type_by_tag");
            // Sedentary communities also govern by council. Keep this
            // separate from nomadic mobility, population and army rules.
            const bool local_council=systems::text(c,"region_pack")=="southern"&&
                systems::text(c,"settlement_kind")=="community";
            c["government_type"]=overrides.contains(item.key())?overrides[item.key()]:
                json(kind.find("republic")!=std::string::npos?"republic":(local_council||c.value("nomadic",false))?"tribal":"monarchy");
            if(kind=="tribal_council"){const auto type=c["government_type"].get<std::string>();c["governance"]=type=="republic"?"council_republic":type=="theocracy"?"theocracy":type=="tribal"?"tribal_council":"feudal_monarchy";c["government"]=systems::obj(systems::obj(rules,"government_bases"),type);}
        }
        if(clan_upgrade&&systems::text(c,"government_type")=="monarchy"&&systems::text(c,"primary_culture")=="Japanese"&&jp_shogunate::japanese_capital(w,item.key())&&!c["reforms"].contains("1"))c["reforms"]["1"]="japanese_clans";
        if(systems::text(c,"government_type")!="monarchy"&&systems::text(systems::obj(c,"reforms"),"1")=="japanese_clans"){
            c["reforms"]=json::object();w["log"].push_back("Japanese Clans reforms removed from a non-monarchical government; available again upon returning to monarchy.");
        }
        for(const auto& item:systems::obj(c,"reforms").items())if((item.key()!="1"&&item.key()!="2"&&item.key()!="3"&&item.key()!="4"&&item.key()!="5")||!item.value().is_string())throw std::invalid_argument("Invalid saved reform tier.");
        if(!systems::obj(rules,"government_reforms").contains(c["government_type"].get<std::string>()))throw std::invalid_argument("Unknown saved government type.");
                nation_limit_foreign_estates(c);systems::estate_weights(c);country_law_effects(w,item.key());
    }
    w["japanese_clans_model"]=1;w["government_model"]={{"version",1}};if(government_upgrade)w["log"].push_back("Government model1 initialized: four families, reforms and persistent signed Values.");
    if(upgrade)w["log"].push_back("Country model v1 initialized: Values/Laws and household records; foreign estates capped at four with excess kept dormant.");
}
inline json country_enact_law(json& w,const std::string& tag,const std::string& category,const std::string& law,bool refresh=true){
    const auto& config=systems::obj(w,"country_rules");const auto& catalog=systems::obj(systems::obj(systems::obj(config,"categories"),category),"laws");
    if(!catalog.contains(law))return systems::result(false,"Unknown law/category.");auto& c=w["countries"][tag];const int day=static_cast<int>(systems::num(w,"day"));
    if(systems::text(systems::obj(c,"enacted_laws"),category)==law)return systems::result(false,"This law is already enacted.");
    if(day<systems::num(systems::obj(c,"law_days"),category,-365)+systems::num(config,"law_cooldown_days",365))return systems::result(false,"This category has a 365-day cooldown.");
    const auto& spec=catalog[law];if(!meets_values(c,spec))return systems::result(false,"Required Values or government type are not met.");const double gold=0,prestige=state_finance::power(w,tag,systems::num(spec,"prestige"));const auto ruler=systems::text(systems::obj(c,"household_people"),"ruler");if(!systems::obj(systems::obj(w,"people"),"records").contains(ruler))return systems::result(false,"No ruling person available.");auto& person=w["people"]["records"][ruler];const double legitimacy=systems::num(spec,"legitimacy",5.);if(systems::num(c,"stability")<systems::num(spec,"stability"))return systems::result(false,"Insufficient stability for mobilization.");if(systems::num(c,"prestige")<prestige||systems::num(person,"legitimacy",100)<legitimacy)return systems::result(false,"Insufficient prestige or ruler legitimacy.");person["legitimacy"]=systems::num(person,"legitimacy",100)-legitimacy;
    if(category=="conscription"){const double old=systems::num(c,"conscription_fraction",.015),next=systems::num(systems::obj(spec,"effects"),"conscription_fraction",.015);if(next>old){c["mobilization_pending"]=int(systems::num(c,"manpower_capacity")*(next/old-1));c["mobilization_daily"]=systems::num(c,"mobilization_pending")/180.;c["stability"]=std::max(0.,systems::num(c,"stability")-systems::num(spec,"stability"));}else c["mobilization_pending"]=0;}
    c["treasury"]=state_finance::money(systems::num(c,"treasury")-gold);systems::reputation(w,tag,-prestige,0);c["enacted_laws"][category]=law;c["law_days"][category]=day;
    country_shift_values(c,systems::obj(spec,"values"));country_law_effects(w,tag);if(refresh)systems::refresh_religion(w);return systems::result(true,"Enacted "+systems::text(spec,"name")+".");
}
inline void country_ai_laws(json& w,const std::string& tag){
    auto& c=w["countries"][tag];if(tag==systems::text(w,"player_tag")||systems::num(c,"prestige")<3)return;
    for(const auto& category:systems::obj(systems::obj(w,"country_rules"),"categories").items()){
        if(systems::obj(c,"enacted_laws").contains(category.key())&&category.key()!="conscription")continue;std::string preferred;double best=-1e30;
        for(const auto& law:systems::obj(category.value(),"laws").items()){if(!meets_values(c,law.value()))continue;const auto& e=systems::obj(law.value(),"effects");double score=(systems::num(e,"income_multiplier",1)-1)*100+(systems::num(e,"manpower_multiplier",1)-1)*60+(1-systems::num(e,"army_upkeep_multiplier",1))*50+(100-systems::num(c,"religious_unity",100))*.1*(systems::num(e,"heretic_tolerance")+systems::num(e,"heathen_tolerance"));if(category.key()=="conscription"){
            bool war=false;for(const auto& record:systems::obj(systems::obj(w,"military"),"wars"))if(record.value("active",false)&&(systems::text(record,"a")==tag||systems::text(record,"b")==tag))war=true;
            score=100-std::abs(systems::num(e,"conscription_fraction",.02)-(war?.05:.02))*1000;
        }if(score>best){best=score;preferred=law.key();}}
        if(preferred.empty())continue;auto answer=country_enact_law(w,tag,category.key(),preferred,false);ai_receipt(w,tag,"laws",answer);if(answer.value("ok",false))break;
    }
}
inline void country_ai_reforms(json& w,const std::string& tag){
 if(tag==systems::text(w,"player_tag"))return;
 const auto type=systems::text(w["countries"][tag],"government_type");
 for(int tier=1;tier<=5;++tier){if(systems::obj(w["countries"][tag],"reforms").contains(std::to_string(tier)))continue;
  std::string choice;double best=-1e30;
  for(const auto& option:systems::obj(systems::obj(systems::obj(systems::obj(w,"country_rules"),"government_reforms"),type),std::to_string(tier)).items())
   if(country_reform_block(w,tag,tier,option.key()).empty()&&systems::num(option.value(),"ai_priority")>best){choice=option.key();best=systems::num(option.value(),"ai_priority");}
  if(!choice.empty())ai_receipt(w,tag,"government_reforms",country_reform(w,tag,tier,choice,false));return;
 }
}

inline void country_annual_reforms(json& w){
 const int year=int(systems::num(systems::obj(w,"date"),"year",1400));
 if(systems::num(w,"last_reform_award_year",-1)>=year)return;w["last_reform_award_year"]=year;
 for(auto& [tag,c]:w["countries"].items()){
  if(int(systems::num(c,"reform_award_year",year))>=year)continue;c["reform_award_year"]=year;if(systems::num(c,"governed_territories")<=0)continue;
  systems::reputation(w,tag,mandate_effects::yearly_prestige(w,tag),0);
  if(jp_shogunate::holder(w)==tag){systems::reputation(w,tag,10.,-5.);const auto ruler=systems::text(systems::obj(c,"household_people"),"ruler");if(systems::obj(systems::obj(w,"people"),"records").contains(ruler)){auto& person=w["people"]["records"][ruler];person["legitimacy"]=std::clamp(systems::num(person,"legitimacy",100)+5.,0.,100.);}}

  const auto& tiers=systems::obj(systems::obj(w["country_rules"],"government_reforms"),systems::text(c,"government_type"));
  for(const auto& [tier,choice]:systems::obj(c,"reforms").items()){
   const auto& spec=systems::obj(systems::obj(tiers,tier),choice.get<std::string>());if(!meets_values(c,spec)||!country_reform_geography(w,tag,spec).empty())continue;const auto& award=systems::obj(spec,"annual_reward");
   c["treasury"]=state_finance::money(systems::num(c,"treasury")+systems::num(award,"gold"));systems::reputation(w,tag,systems::num(award,"prestige"),0);
   c["manpower"]=std::min(int(systems::num(c,"manpower_capacity")),int(systems::num(c,"manpower"))+int(systems::num(award,"manpower")));
   if(systems::num(award,"imperial_support")!=0&&w.contains("ronin_court")){
    auto& support=w["ronin_court"]["court"]["support"];support[tag]=std::clamp(systems::num(support,tag)+systems::num(award,"imperial_support"),0.,100.);
   }
   const auto ruler=systems::text(systems::obj(c,"household_people"),"ruler");if(systems::obj(systems::obj(w,"people"),"records").contains(ruler)){auto& p=w["people"]["records"][ruler];p["legitimacy"]=std::clamp(systems::num(p,"legitimacy",100)+systems::num(award,"legitimacy"),0.,100.);}
  }
 }
}
} // namespace wc
