#pragma once
#include "province_ram.hpp"
#include "bluewater.hpp"
#include "sim_jobs.hpp"
#include <set>
#include <nlohmann/json.hpp>
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <map>
#include <string>
#include <stdexcept>
#include <vector>
#include <tuple>
#include "state_finance.hpp"
namespace wc::systems {
using json=nlohmann::json;
inline const json& obj(const json& j,const std::string& k){static const json empty=json::object();auto i=j.find(k);return i!=j.end()&&i->is_object()?*i:empty;}
inline double num(const json& j,const std::string& k,double d=0){auto i=j.find(k);return i!=j.end()&&i->is_number()?i->get<double>():d;}
inline std::string text(const json& j,const std::string& k,const std::string& d=""){auto i=j.find(k);return i!=j.end()&&i->is_string()?i->get<std::string>():d;}
inline const json& rules(const json& w){return obj(w,"world_systems_rules");}
inline bool active(const json& c,const std::string& group,const std::string& key,const json& e){
    if(group=="estates")return c.value("nomadic",false)?key=="clansmen":key!="clansmen";
    const auto status=text(obj(c,"culture_acceptance"),text(e,"culture"),"Neutral");
    return !c.value("nomadic",false)&&(status=="Accepted"||status=="Integrated");
}
inline void reputation(json& w,const std::string& tag,double prestige,double infamy){
    if(tag=="Neutral"||!obj(w,"countries").contains(tag))return;
    auto& c=w["countries"][tag];c["prestige"]=std::clamp(num(c,"prestige")+prestige,-100.,100.);c["infamy"]=std::max(0.,num(c,"infamy")+infamy);
}
inline double diplomatic_cost(const json& w,const std::string& action){return num(obj(rules(w),"diplomacy_costs"),action);}
inline double diplomatic_modifier(const json& w,const std::string& actor){const auto& c=obj(obj(w,"countries"),actor);return num(c,"prestige")*.2-num(c,"infamy")*.6;}
inline double effect(const json& p,const std::string& kind,double fallback=1.){return province_ram::weather(p,kind,fallback)*(kind=="production"?num(p,"levy_production_multiplier",1.)*num(p,"impress_production_multiplier",1.)*num(p,"identity_production_multiplier",1.)*(text(p,"history_owner")==text(p,"owner")?num(p,"history_production_multiplier",1.):1.):1.);}
inline double random(json& w){auto& state=w["world_systems"];std::uint64_t v=state.value("rng",std::uint64_t(244));if(!v)v=1;v^=v<<13;v^=v>>7;v^=v<<17;state["rng"]=v;return (v>>11)*(1.0/9007199254740992.0);}
inline std::string season(double latitude,int month){int m=latitude<0?(month+5)%12+1:month;return m==12||m<=2?"Winter":m<=5?"Spring":m<=8?"Summer":"Autumn";}
inline double latitude(const json& w,const json& p){
    if(p.contains("latitude")&&p["latitude"].is_number())return p["latitude"];
    const auto profiles=obj(rules(w),"latitude_profiles");const auto id=text(w,"id");
    if(profiles.contains(id)&&profiles[id].is_array()&&profiles[id].size()==2)return profiles[id][0].get<double>()+num(p,"y")*profiles[id][1].get<double>();
    return 80.-num(p,"y")/std::max(1.,num(w,"height",2400))*150.;
}
inline std::string climate(const json& w,const json& p){
    const auto authored=text(p,"climate");if(obj(rules(w),"climates").contains(authored))return authored;
    if(p.value("water",false))return "Marine";
    const auto land=text(p,"terrain"),veg=text(p,"vegetation");const auto lat=std::abs(latitude(w,p));
    if(land=="Desert")return "Hot desert";
    if(land=="Mountains"||land=="Highlands")return "Highland";
    if(lat>=63||veg=="Tundra")return "Polar";
    if(lat<23||veg=="Jungle")return "Tropical";
    return lat>=45?"Continental":"Temperate";
}
inline void weather_month(json& w,int month_index,int month,bool initial=false,bool offshore_only=false,bool southern_only=false){
    auto& state=w["world_systems"];if(!initial&&num(state,"weather_month",-1)>=month_index)return;
    const auto& config=rules(w);const auto& names=config.at("weather_names");
    // Consume the campaign random stream in its historical order before
    // distributing the expensive climate and transition calculations.
    struct Weather {json* province; bool extreme; double draw;};
    std::vector<Weather> updates;
    updates.reserve(w.at("provinces").size());
    const double extreme_rate=num(config,"extreme_jump_probability",.001);
    // Offshore weather follows the same transitions, without consuming
    // extra campaign draws that would reshuffle existing land and AI rolls.
    json offshore;
    const bool expanded=w.contains(bluewater::version);
    if(expanded && !initial)
        offshore["world_systems"]["rng"]=state.value("rng",std::uint64_t(244))^0x9e3779b97f4a7c15ULL;
    for(auto& p:w.at("provinces")){
        const bool sea=expanded && bluewater::member(p);
        if((offshore_only||southern_only) && !(offshore_only&&sea)
            && !(southern_only&&p.value("region_pack","")=="southern"))continue;
        auto& stream=sea?offshore:w;
        const bool extreme=!initial && random(stream)<extreme_rate;
        updates.push_back({&p,extreme,initial||extreme?0.:random(stream)});
    }
    sim_jobs::parallel_for(updates.size(),64,[&](size_t first,size_t end){
      for(size_t i=first;i<end;++i){
        auto& p=*updates[i].province;
        const auto kind=climate(w,p);const auto lat=latitude(w,p);const auto part=season(lat,month);
        const auto& allowed=config.at("climates").at(kind);int centre=static_cast<int>(num(obj(config,"climate_centres"),kind,4));
        if(kind!="Tropical")centre+=part=="Winter"?-2:part=="Summer"?2:0;
        int target=allowed[0];for(const auto& index:allowed)if(std::abs(index.get<int>()-centre)<std::abs(target-centre))target=index;
        int current=static_cast<int>(num(p,"weather_index",target));if(std::find(allowed.begin(),allowed.end(),current)==allowed.end())current=target;
        int next=target;
        if(updates[i].extreme){
            next=current;for(const auto& index:allowed)if(std::abs(index.get<int>()-current)>std::abs(next-current))next=index;
        }else if(!initial){
            auto weight=[&](int value){int delta=std::abs(value-current);double continuity=delta==0?.45:delta==1?1.:delta==2?.08:delta==3?.003:std::pow(.005,delta);return continuity*std::pow(.6,std::abs(value-target));};
            double total=0.;for(const auto& index:allowed)total+=weight(index.get<int>());
            double roll=updates[i].draw*total;next=current;
            for(const auto& index:allowed){roll-=weight(index.get<int>());if(roll<=0){next=index;break;}}
        }
        p["latitude"]=lat;p["climate"]=kind;p["season"]=part;p["weather_index"]=next;p["weather"]=names.at(next);p["weather_effects"]=config.at("weather_effects").at(next);
        if(province_ram::packed(p))province_ram::pack_numbers(p["weather_effects"],province_ram::weather_keys);
      }
    });
    if(!offshore_only&&!southern_only)state["weather_month"]=month_index;
}
inline double population(const json& p){return std::max(0.,num(p,"urban")+num(p,"rural"));}
inline double share(const json& p,const std::string& faith){const auto& parts=obj(obj(p,"demographics"),"religions");double sum=0;for(const auto& v:parts)if(v.is_number())sum+=std::max(0.,v.get<double>());return sum>0?std::max(0.,num(parts,faith))/sum:0.;}
inline std::string family(const json& w,const std::string& faith){return text(obj(rules(w),"religion_families"),faith,faith);}
inline void refresh_religion(json& w,const std::set<std::string>* scope=nullptr,
                             const std::vector<json*>* holdings=nullptr){
    // Keep the same province order for floating point totals. Fold the two
    // demographic reads into one and evaluate each country's policy just once.
    struct Faith {
        std::string name, group;
        double people=0., faithful=0., ht=1., he=1., disunity=0.;
    };
    struct Local { json* province; const Faith* policy; double heretic,heathen; };
    std::map<std::string,Faith> policies;
    for (const auto& [tag,c]:w.at("countries").items()) {
        if(scope && !scope->count(tag))continue;
        auto& faith=policies[tag];
        faith.name=text(c,"primary_religion");
        faith.group=family(w,faith.name);
    }
    const auto& groups=obj(rules(w),"religion_families");
    std::vector<Local> locations;
    locations.reserve(holdings?holdings->size():w.at("provinces").size());
    auto observe=[&](json& p){
        const auto tag=text(p,"owner");
        if(scope && !scope->count(tag))return;
        if(tag=="Neutral"||!p.value("habitable",false)) {
            p["religious_unrest"]=0.;p["religious_supply"]=1.;p["identity_production_multiplier"]=1.;p["identity_authority_penalty"]=0.;return;
        }
        auto& faith=policies[tag];
        const auto& parts=obj(obj(p,"demographics"),"religions");
        double total=0., heretic=0., heathen=0.;
        for(const auto& v:parts)if(v.is_number())total+=std::max(0.,v.get<double>());
        const double count=population(p);
        faith.people+=count;
        faith.faithful+=count*(total>0?std::max(0.,num(parts,faith.name))/total:0.);
        for(const auto& [name,v]:parts.items())if(name!=faith.name&&v.is_number()) {
            const double fraction=std::max(0.,v.get<double>())/std::max(.0001,total);
            (state_finance::text_view(groups,name,name)==faith.group?heretic:heathen)+=fraction;
        }
        locations.push_back({&p,&faith,heretic,heathen});
    };
    if(holdings){for(auto* p:*holdings)observe(*p);}
    else for(auto& p:w.at("provinces"))observe(p);
    const int day=static_cast<int>(num(w,"day",1));
    double next_expiry=scope?num(w.at("world_systems"),"next_policy_expiry",1e12):1e12;
    for(auto& entry:w["countries"].items()){
        if(scope && !scope->count(entry.key()))continue;
        auto& c=entry.value();c["religious_dirty"]=false;
        for(const auto& modifier:obj(c,"religious_modifiers"))if(num(modifier,"expires_day",1e12)>day)next_expiry=std::min(next_expiry,num(modifier,"expires_day",1e12));
        double heretic=num(c,"heretic_tolerance",-5),heathen=num(c,"heathen_tolerance",-5),authority=0;
        for(const auto& modifier:obj(c,"religious_modifiers"))if(num(modifier,"expires_day",1e12)>day&&meets_values(c,modifier)){heretic+=num(modifier,"heretic");heathen+=num(modifier,"heathen");authority+=num(modifier,"authority");}
        for(const auto& kind:{"government","national_values","national_ideas","laws"}){const auto& v=obj(c,kind);heretic+=num(v,"heretic_tolerance");heathen+=num(v,"heathen_tolerance");authority+=num(v,"authority_bonus");}
        auto& faith=policies.at(entry.key());
        const double unity=faith.people>0?100.*faith.faithful/faith.people:100.;
        c["religious_unity"]=std::clamp(unity,0.,100.);c["effective_heretic_tolerance"]=heretic;c["effective_heathen_tolerance"]=heathen;c["effective_authority"]=std::clamp(num(c,"base_authority",100.)+authority,0.,100.);
        faith.ht=std::max(0.,.5-.1*heretic);
        faith.he=std::max(0.,.5-.1*heathen);
        faith.disunity=(100.-std::clamp(unity,0.,100.))/100.;
    }
    w["world_systems"]["next_policy_expiry"]=next_expiry;
    for(const auto& [province,policy,heretic,heathen]:locations) {
        auto& p=*province;
        const double ht=policy->ht, he=policy->he, disunity=policy->disunity;
        const auto& c=obj(obj(w,"countries"),text(p,"owner"));
        const auto& cultures=obj(obj(p,"demographics"),"cultures");
        double culture_total=0.;for(const auto& value:cultures)if(value.is_number())culture_total+=std::max(0.,value.get<double>());
        const double primary=culture_total>0?std::max(0.,num(cultures,text(c,"primary_culture")))/culture_total:1.;
        const double culture_deficit=std::max(0.,1.-2.*primary);
        const double faith_deficit=std::max(0.,1.-2.*share(p,policy->name));
        p["religious_unrest"]=faith_deficit*std::clamp(20*heretic*ht+25*heathen*he+5*disunity*(ht+he)/2.,0.,100.);
        p["religious_supply"]=std::clamp(1.-faith_deficit*(disunity*.2+(heretic+heathen)*.2),.5,1.);
        p["identity_production_multiplier"]=(1.-.2*culture_deficit)*(1.-.2*faith_deficit);
        p["identity_authority_penalty"]=-20.*(culture_deficit+faith_deficit);
    }
}
inline void refresh_if_needed(json& w){
    if(num(obj(w,"world_systems"),"next_policy_expiry",1e12)<=num(w,"day")){
        refresh_religion(w);
        return;
    }
    std::set<std::string> dirty;
    for(const auto& [tag,c]:w.at("countries").items())if(c.value("religious_dirty",false))dirty.insert(tag);
    if(!dirty.empty())refresh_religion(w,&dirty);
}
inline void estate_weights(json& c){
    double power=0,rate=0;json weights=json::object();
    for(const auto group:{"estates","foreign_estates"})for(const auto& e:obj(c,group).items())if(active(c,group,e.key(),e.value()))power+=std::max(0.,num(e.value(),"power"));
    for(const auto group:{"estates","foreign_estates"})for(const auto& e:obj(c,group).items())if(!(std::string(group)=="estates"&&e.key()=="crown")&&active(c,group,e.key(),e.value())){double value=std::max(0.,num(e.value(),"power"))/std::max(1.,power)*std::clamp(num(e.value(),"embellishment",10.),0.,100.)/100.;weights[std::string(group)+":"+e.key()]=value;rate+=value;}
    c["estate_diversion_rate"]=std::clamp(rate,0.,1.);c["estate_diversion_weights"]=weights;
}
inline void initialize(json& w,const json& config){
    if(!config.is_object()||!config.contains("weather_names")||!config.contains("weather_effects")||config["weather_names"].size()!=config["weather_effects"].size())throw std::invalid_argument("World-system rules are required.");
    if(w.contains("world_systems")&&(!w["world_systems"].is_object()||w["world_systems"].value("version",0)!=1))throw std::invalid_argument("Unsupported saved world-system version.");
    if(w.contains("world_systems")){
        const auto& saved=w["world_systems"];
        if(saved.contains("estate_accounts_model")&&(!saved["estate_accounts_model"].is_number_integer()||num(saved,"estate_accounts_model")<1||num(saved,"estate_accounts_model")>2))throw std::invalid_argument("Unsupported estate accounts model.");
        if(!saved.contains("rng")||!saved["rng"].is_number_integer()||saved["rng"].get<std::uint64_t>()==0||(!saved["rng"].is_number_unsigned()&&saved["rng"].get<std::int64_t>()<0))throw std::invalid_argument("Invalid saved weather RNG.");
        for(const auto key:{"weather_month","last_month"})if(!saved.contains(key)||!saved[key].is_number_integer())throw std::invalid_argument("Invalid saved monthly receipt.");
    }
    if(w.contains("ai_capabilities")){
        const auto& saved=w["ai_capabilities"];
        if(!saved.is_object()||saved.value("version",1)!=1)throw std::invalid_argument("Unsupported AI planning state.");
        for(const auto key:{"months","decisions"})if(saved.contains(key)&&!saved[key].is_object())throw std::invalid_argument("Invalid AI planning receipts.");
        for(const auto& receipt:obj(saved,"months"))if(!receipt.is_number_integer()||receipt.get<int>()<0)throw std::invalid_argument("Invalid AI review month.");
        for(const auto& country:obj(saved,"decisions")){
            if(!country.is_object())throw std::invalid_argument("Invalid AI decision history.");
            for(const auto& decision:country){
                if(!decision.is_object())throw std::invalid_argument("Invalid AI decision receipt.");
                for(const auto key:{"attempts","successes","day"})if(decision.contains(key)&&(!decision[key].is_number_integer()||decision[key].get<int>()<0))throw std::invalid_argument("Invalid AI decision counter.");
                if(num(decision,"successes")>num(decision,"attempts"))throw std::invalid_argument("Invalid AI success count.");
            }
        }
    }
    for(const auto& p:w["provinces"])if(p.contains("weather_index")){
        if(!p["weather_index"].is_number_integer()||p["weather_index"].get<int>()<0||p["weather_index"].get<int>()>=static_cast<int>(config["weather_names"].size()))throw std::invalid_argument("Invalid saved weather category.");
        if(!obj(config,"climates").contains(text(p,"climate")))throw std::invalid_argument("Unknown saved climate.");
    }
    w["world_systems_rules"]=config;
    if(!w.contains("world_systems"))w["world_systems"]={{"version",1},{"rng",244},{"weather_month",-1},{"last_month",-1}};
    const bool crown_upgrade=num(w["world_systems"],"estate_accounts_model",1)<2;
    for(auto& c:w["countries"]){
        for(const auto key:{"prestige","infamy","heretic_tolerance","heathen_tolerance","base_authority"})if(!c.contains(key))c[key]=std::string(key).find("tolerance")!=std::string::npos?-5.:std::string(key)=="base_authority"?100.:std::string(key)=="prestige"?10.:0.;
        for(const auto& [key,low,high]:std::vector<std::tuple<std::string,double,double>>{{"prestige",-100,100},{"infamy",0,1e15},{"heretic_tolerance",-5,20},{"heathen_tolerance",-5,20}})if(!c[key].is_number()||!std::isfinite(c[key].get<double>())||c[key].get<double>()<low||c[key].get<double>()>high)throw std::invalid_argument("Invalid world-system country value: "+key);
        if(!c.contains("religious_modifiers"))c["religious_modifiers"]=json::object();
        if(!c["religious_modifiers"].is_object())throw std::invalid_argument("Invalid saved religious modifiers.");
        for(const auto& modifier:c["religious_modifiers"]){
            if(!modifier.is_object())throw std::invalid_argument("Invalid saved religious policy.");
            for(const auto key:{"heretic","heathen","authority","expires_day"})if(modifier.contains(key)&&(!modifier[key].is_number()||!std::isfinite(modifier[key].get<double>())))throw std::invalid_argument("Invalid saved religious effect.");
        }
        for(const auto group:{"estates","foreign_estates"})for(auto& item:c[group].items()){auto& e=item.value();
            if(std::string(group)=="estates"&&item.key()=="crown"){
                if(e.contains("wealth")&&(!e["wealth"].is_number()||!std::isfinite(num(e,"wealth"))||num(e,"wealth")<0))throw std::invalid_argument("Invalid former Crown wealth.");
                if(crown_upgrade)c["treasury"]=state_finance::money(num(c,"treasury")+num(e,"wealth"));
                e.erase("wealth");e.erase("embellishment");continue;
            }
            if(!e.contains("embellishment"))e["embellishment"]=10.;if(!e.contains("wealth"))e["wealth"]=0.;if(!e["embellishment"].is_number()||num(e,"embellishment")<0||num(e,"embellishment")>100||!e["wealth"].is_number()||num(e,"wealth")<0)throw std::invalid_argument("Invalid estate accounts.");}
        estate_weights(c);
    }
    w["world_systems"]["estate_accounts_model"]=2;
    if(crown_upgrade)w["log"].push_back("Estate accounts model2: Crown has no private wealth or embellishment; former Crown wealth returned to treasury once.");
}
inline json result(bool ok,const std::string& message){return {{"ok",ok},{"message",message}};}
inline json religious_policy(json& w,const std::string& tag,const std::string& policy,bool refresh=true){
    const auto& catalog=obj(rules(w),"religious_policies");if(!catalog.contains(policy))return result(false,"Unknown religious policy.");auto& c=w["countries"][tag];const auto& spec=catalog[policy];if(!meets_values(c,spec))return result(false,"National Values do not meet this policy requirement.");const int day=static_cast<int>(num(w,"day",1));
    const auto& previous=obj(obj(c,"religious_modifiers"),policy);if(!previous.empty()&&num(previous,"expires_day",1e12)>day)return result(false,"This policy is already active.");
    const double gold=state_finance::price(w,tag,num(spec,"gold")),prestige=state_finance::power(w,tag,num(spec,"prestige"));
    if(num(c,"treasury")<gold||num(c,"prestige")<prestige)return result(false,"Insufficient gold or prestige.");
    c["treasury"]=state_finance::money(num(c,"treasury")-gold);reputation(w,tag,-prestige,0);
    auto modifier=spec;if(spec.contains("days"))modifier["expires_day"]=day+spec["days"].get<int>();modifier["source"]=spec.at("source");c["religious_modifiers"][policy]=modifier;c["religious_dirty"]=true;if(refresh)refresh_religion(w);return result(true,"Religious policy adopted: "+text(spec,"name"));
}
inline json estate_action(json& w,const std::string& tag,const std::string& key,const std::string& action){
    auto& c=w["countries"][tag];const int day=static_cast<int>(num(w,"day",1));
    if(action=="diet"){
        return result(false,"Choose an Estate quest from the Diet before paying its cost.");
    }
    const auto colon=key.find(':');if(colon==std::string::npos)return result(false,"Choose an estate.");const auto group=key.substr(0,colon),name=key.substr(colon+1);
    if((group!="estates"&&group!="foreign_estates")||!obj(c,group).contains(name))return result(false,"Unknown estate.");auto& e=c[group][name];
    if(action=="suspend"&&group=="foreign_estates"){
        if(!c.contains("dormant_foreign_estates"))c["dormant_foreign_estates"]=json::object();
        c["dormant_foreign_estates"][name]=e;c["foreign_estates"].erase(name);estate_weights(c);return result(true,"Foreign estate suspended; privileges and wealth retained for restoration.");
    }
    if(group=="estates"&&name=="crown"&&(action=="audit"||action=="levy"))return result(false,"Crown has no private wealth or embellishment to audit or levy.");
    if(!active(c,group,name,e))return result(false,"Estate is inactive.");if(day<num(e,"last_interaction",-180)+180)return result(false,"Estate interactions have a 180-day cooldown.");
    const double gold=state_finance::price(w,tag,action=="gift"?25:action=="audit"?15:0),prestige=state_finance::power(w,tag,action=="audit"?3:action=="levy"?2:0);
    if(action!="gift"&&action!="audit"&&action!="levy")return result(false,"Unknown estate interaction.");
    if(num(c,"treasury")<gold||num(c,"prestige")<prestige)return result(false,"Insufficient gold or prestige.");
    if(action=="levy"&&num(e,"wealth")<=0)return result(false,"This estate has no saved wealth.");
    c["treasury"]=state_finance::money(num(c,"treasury")-gold);reputation(w,tag,-prestige,0);
    if(action=="gift"){e["loyalty"]=std::min(100.,num(e,"loyalty",50)+10);if(!(group=="estates"&&name=="crown"))e["embellishment"]=std::min(100.,num(e,"embellishment",10)+2);}
    if(action=="audit"){e["loyalty"]=std::max(0.,num(e,"loyalty",50)-8);e["embellishment"]=std::max(0.,num(e,"embellishment",10)-15);}
    if(action=="levy"){double amount=std::min(50.,num(e,"wealth"));c["treasury"]=num(c,"treasury")+amount;e["wealth"]=num(e,"wealth")-amount;e["loyalty"]=std::max(0.,num(e,"loyalty",50)-12);}
    e["last_interaction"]=day;estate_weights(c);return result(true,"Estate interaction applied: "+action);
}
inline void settle_estates(json& w,const std::string& tag,const json& finances){
    auto& c=w["countries"][tag];const double diverted=num(finances,"estate_diversion"),rate=num(c,"estate_diversion_rate");
    for(const auto& weight:obj(c,"estate_diversion_weights").items()){const auto split=weight.key().find(':');if(weight.key()=="estates:crown")continue;auto& e=c[weight.key().substr(0,split)][weight.key().substr(split+1)];e["wealth"]=num(e,"wealth")+(rate>0?diverted*weight.value().get<double>()/rate:0.);}
}
inline int rebel_regiments(json& c,int base){
    double fund=0;for(const auto group:{"estates","foreign_estates"})for(const auto& e:obj(c,group).items())if(!(std::string(group)=="estates"&&e.key()=="crown")&&active(c,group,e.key(),e.value())&&num(e.value(),"loyalty",50)<40)fund+=num(e.value(),"wealth");
    int extra=std::min(10,static_cast<int>(fund/100));double spend=extra*100.;
    for(const auto group:{"estates","foreign_estates"})for(auto& e:c[group].items())if(!(std::string(group)=="estates"&&e.key()=="crown")&&active(c,group,e.key(),e.value())&&num(e.value(),"loyalty",50)<40){double v=std::min(spend,num(e.value(),"wealth"));e.value()["wealth"]=num(e.value(),"wealth")-v;spend-=v;}
    return base+extra;
}
inline void monthly(json& w,int index,int month){
    if(num(obj(w,"world_systems"),"last_month",-1)>=index)return;w["world_systems"]["last_month"]=index;
    weather_month(w,index,month);refresh_religion(w);
    for(auto& c:w["countries"].items()){if(c.key()=="Neutral")continue;estate_weights(c.value());reputation(w,c.key(),.5,-1.-num(c.value(),"advisor_infamy_decay"));}
}
} // namespace wc::systems
