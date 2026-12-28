#pragma once
#include "japan_event_effects.hpp"
#include "japan_event_geography.hpp"
#include <chrono>
#include <limits>

// Eligibility for the numbered 1.0 Japanese catalogue. The scheduler checks
// dates, size, prerequisites in the choice log, cooldown and chain delivery.
// This file never mutates the campaign or consumes its random stream.
namespace wc::jp_conditions {
namespace md=military_detail;
namespace fx=jp_effects;
using md::object;
using md::str;
using md::array;
using md::real;
using md::number;
using std::string;
inline constexpr int last_catalog_number=232;

template<class List> inline bool indexed(const List& list,const string& id){
    return std::binary_search(list.begin(),list.end(),std::string_view(id));
}
inline bool own_control(const json& p){return str(p,"owner")==md::controller(p);}
inline int pop(const json& p){
    return fx::numeric(p,"urban")&&fx::numeric(p,"rural") ? number(p,"urban")+number(p,"rural") : -1;
}
inline bool between(double value,double low,double high){return value>=low && value<=high;}
inline bool forest(const json& p){return str(p,"vegetation")=="Forest";}
inline bool mountain(const json& p){return str(p,"terrain")=="Mountains";}
inline bool place(const json& p,const string& needle){
    return str(p,"name")==needle || str(p,"historical_province")==needle;
}
inline bool tokai(const json& p){
    // The scenario spreads this Pacific-facing subregion across two map
    // regions: most of it in Chubu, but Mishima, Shimoda and Fuji in Kanto.
    static const std::set<string> names={"Tokai","Shizuoka","Hamamatsu","Toyohashi","Kakegawa",
        "Kikugawa","Fujieda","Shimoda","Fuji","Fujinomiya","Kosai","Anjo","Mishima"};
    return str(p,"region")=="Tokai" || str(p,"area")=="Tokai" ||
        ((str(p,"region")=="Chubu"||str(p,"region")=="Kanto") && names.count(str(p,"name")));
}
inline bool yamashiro(const json& p){
    // Kyoto, Uji and Fushimi are in historical Yamashiro. The map uses city
    // names rather than the historical province for these land polygons.
    return place(p,"Yamashiro")||str(p,"area")=="Yamashiro"||
        (str(p,"region")=="Kansai"&&(place(p,"Kyoto")||place(p,"Uji")||place(p,"Fushimi")));
}

struct Context {
    const json &w, &ps, &cs, &m, &c;
    string tag,oldest_war;
    int today,month,index;
    double stability,loyalty,gold,reserve,max_reserve;
    int total=0,peace_day=0,war_start=0,regiments=0,men=0,contributing=0;
    bool cavalry=false,archers=false,artillery=false,regular=false,firearm=false,breakaway=false;
    std::map<string,int> lands;
    std::set<string> active_wars;
    std::vector<string> owned;
    std::set<string> neighbors,enemies;

    Context(const json& world,const string& owner):
        w(world),ps(object(w,"provinces")),cs(object(w,"countries")),m(object(w,"military")),c(object(cs,owner)),tag(owner){
        const auto& date=object(w,"date");
        month=number(date,"month");
        index=12*(number(date,"year")-number(w,"start_year",1400))+month;
        today=number(w,"day");
        const auto missing=std::numeric_limits<double>::quiet_NaN();
        stability=real(c,"stability",missing);
        loyalty=real(fx::nobility(c),"loyalty",missing);
        gold=real(c,"treasury",missing);
        reserve=real(c,"manpower",missing);
        max_reserve=real(c,"manpower_capacity",missing);
        for(const auto& item:ps.items()){
            const auto& p=item.value();
            if(!md::national_land(p))continue;
            ++total;
            const auto owner_tag=str(p,"owner");
            if(cs.contains(owner_tag)&&!md::neutral(owner_tag))++lands[owner_tag];
            if(owner_tag!=tag){
                if(str(p,"jp_seceded_from")==tag && md::neutral(owner_tag))breakaway=true;
                continue;
            }
            owned.push_back(item.key());
            if(own_control(p)&&md::land(p)&&str(p,"resource","none")!="none")++contributing;
            if(md::controller(p)=="Neutral" && object(object(w,"nation"),"rebellions").contains(item.key()))breakaway=true;
        }
        for(const auto& id:owned)for(const auto& edge:array(ps.at(id),"neighbors"))if(edge.is_string()){
            const auto& p=object(ps,edge.get_ref<const string&>());
            const auto other=str(p,"owner");
            if(other!=tag && lands.count(other) && md::land(p))neighbors.insert(other);
        }
        peace_day=number(c,"jp_last_peace");
        for(const auto& other:cs.items())if(other.key()!=tag&&!md::neutral(other.key())){
            const auto& rel=md::relation(w,tag,other.key());
            const auto& war=object(object(m,"wars"),md::pair(tag,other.key()));
            // The treaty system always stores a 730-day truce. Older saves
            // predate the explicit last-peace timestamp.
            const int end=number(rel,"truce_until")-730;
            if(!war.empty() && end>0 && end<=today)peace_day=std::max(peace_day,end);
            if(str(rel,"status")!="war" && !war.value("active",false))continue;
            enemies.insert(other.key());
            const int start=number(war,"start_day");
            if(start>0 && start<=today){
                auto key=str(war,"declaration_id");
                if(key.empty())key=md::pair(tag,other.key())+":"+std::to_string(start);
                active_wars.insert(key);
                if(!war_start||start<war_start){war_start=start;oldest_war=key;}
            }
        }
        // Garrisons consume the same force limit, but the field regiment and
        // unit-type requirements count only surviving mobile units.
        for(const auto& g:object(m,"garrisons"))if(str(g,"owner")==tag)men+=md::men(g);
        for(const auto& a:object(m,"armies")){
            if(!md::live(a)||str(a,"owner")!=tag)continue;
            for(const auto& r:array(a,"regiments"))if(number(r,"men")>0){
                ++regiments;
                men+=number(r,"men");
                const auto type=md::lower_unit(str(r,"unit"));
                const auto* u=japan_units::find(type);
                if(!u)continue;
                archers|=type=="archers"||type=="horse_archers";
                cavalry|=u->mounted();
                artillery|=u->battery();
                firearm|=u->firearm;
                regular|=std::string_view(u->group)=="infantry";
            }
        }
    }

    int cutoff(int months_ago)const{
        using namespace std::chrono;
        const auto first=year{number(w,"start_year",1400)}/January/1;
        auto at=year_month_day{sys_days{first}+days{today-1}}-months{months_ago};
        if(!at.ok())at=at.year()/at.month()/last;
        return int((sys_days{at}-sys_days{first}).count())+1;
    }
    bool recent(int date,int months)const{return date>0 && date<=today && date>=cutoff(months);}
    bool war_for(int months)const{return war_start>0 && war_start<=cutoff(months);}
    bool has_neighbor(const json& p,const string& owner,const string& building="",int population=0)const{
        for(const auto& id:array(p,"neighbors"))if(id.is_string()){
            const auto& v=object(ps,id.get_ref<const string&>());
            if(!md::national_land(v)||!md::land(v)||str(v,"owner")!=owner)continue;
            if(!building.empty() && md::level(v,building)<1)continue;
            if(population>0 && pop(v)<population)continue;
            return true;
        }
        return false;
    }
    bool accepts(const string& partner,int n,const string& id)const{
        const auto& other=object(cs,partner);
        const auto& rel=md::relation(w,partner,tag);
        if(!lands.count(partner)||partner==tag||other.value("eliminated",false))return false;
        const bool at_war=enemies.count(partner)>0;
        if((n==200)!=at_war)return false;
        // A recorded individual reply outranks AI policy. Never speak for the
        // human in another clan's event, including a proposed harvest truce.
        const auto& answers=object(rel,"jp_consent");
        if(answers.contains(id))return answers[id].is_boolean()&&answers[id].get<bool>();
        if(partner==str(w,"player_tag")||other.value("unconditional_surrender",false))return false;
        const double security=real(other,"stability",-1.);
        if(security<20)return false;
        const double fatigue=real(other,"war_exhaustion");
        const bool allied=str(rel,"status")=="alliance";
        // Evaluate goodwill from the responding clan's perspective, as in clan_opinion.
        const bool treaty=number(rel,"non_aggression_until",-1)>=today || md::access_treaty_until(rel,partner)>=today;
        // The autumn truce requires a war. Weigh prior ties, invasions and
        // broken promises without penalising that same prerequisite again.
        const int opinion=n==200?md::clan_opinion(w,partner,tag,nullptr,true):md::opinion(w,partner,tag);
        const double goodwill=opinion+(allied?35.:0.)+(treaty?15.:0.)
            +.15*real(c,"prestige")+.18*(security-50.);
        if(n==200)return fatigue>=5. && goodwill+.8*fatigue>=3.;
        if(n==197)return goodwill>=40. && real(other,"treasury")>=50. && fatigue<40.;
        if(n==194)return goodwill>=10. && fatigue<60.;
        const double minimum=n==199?10.:(n==186||n==191||n==193?4.:0.);
        return goodwill-.18*fatigue>=minimum;
    }
    json diplomacy(int n,const string& id,const json& prior)const{
        const string first=str(prior,"partner"),second=str(prior,"partner2");
        if(n==197 && !(stability>=40))return nullptr;
        if(n==200 && !between(month,9,10))return nullptr;
        if(n>=191&&n<=195){
            if(n!=191 && (first.empty()||second.empty()))return nullptr;
            if(n==195){
                if(first==second || (!neighbors.count(first)&&!neighbors.count(second)))return nullptr;
                return json{{"partner",first},{"partner2",second}};
            }
            for(const auto& a:neighbors){
                if((!first.empty()&&first!=a)||!accepts(a,n,id))continue;
                for(const auto& b:neighbors){
                    if(b==a||(!second.empty()&&second!=b)||!accepts(b,n,id))continue;
                    return json{{"partner",a},{"partner2",b}};
                }
            }
            return nullptr;
        }
        if(n>=187&&n<=190){
            if(first.empty() || !lands.count(first) || enemies.count(first) || (n<=188&&!neighbors.count(first)))return nullptr;
            return json{{"partner",first}};
        }
        for(const auto& partner:neighbors){
            if((!first.empty()&&first!=partner) || !accepts(partner,n,id))continue;
            if(n==200){
                for(const auto& province:owned){
                    if(prior.contains("province")&&str(prior,"province")!=province)continue;
                    const auto& p=ps.at(province);
                    if(md::level(p,"Farm") && has_neighbor(p,partner))
                        return json{{"province",province},{"partner",partner}};
                }
                continue;
            }
            return json{{"partner",partner}};
        }
        return nullptr;
    }

    bool national(int n)const{
        const bool peace=enemies.empty();
        const auto ratio=[&](double v){return max_reserve>0 && reserve<v*max_reserve;};
        switch(n){
        case 1:return stability<=55 && lands.size()>=3 && regiments>=4;
        case 3:case 133:return regiments>=4;
        case 6:return stability>=35;
        case 8:return real(object(c,"last_economy_report"),"trade")>0;
        case 11:return owned.size()*5>=3*std::size_t(total) && peace && std::max(1,peace_day)<=cutoff(12);
        case 12:return !breakaway;
        case 14:case 29:case 89:case 96:case 97:case 116:case 136:case 144:
        case 162:case 170:case 182:return peace;
        case 16:return loyalty<=65;
        case 17:return stability<50;
        case 18:case 105:case 121:return !peace;
        case 19:return stability<=55&&(!peace||recent(peace_day,24));
        case 20:case 51:case 99:return peace&&stability>=50;
        case 21:return peace&&stability>=55;
        case 22:case 148:return peace&&between(loyalty,35,70)&&(n!=148||stability>=40);
        case 23:case 128:case 138:case 140:return stability>=40;
        case 25:return loyalty>=30;
        case 27:case 130:return peace&&stability>=65;
        case 28:return loyalty<=45&&regiments>=4;
        case 30:{
            if(regiments<6||owned.size()<3||enemies.empty())return false;
            const auto large=[&](const string& t){return lands.count(t)&&lands.at(t)>=8;};
            if(large(tag))for(const auto& opponent:enemies)if(large(opponent))return true;
            // A smaller participant qualifies only in the very same war.
            for(const auto& war:object(m,"wars"))
                if(war.value("active",false)&&active_wars.count(str(war,"declaration_id"))&&
                   large(str(war,"a"))&&large(str(war,"b")))return true;
            return false;
        }
        case 31:return war_for(6)&&regiments>=5;
        case 32:case 39:case 69:return !peace&&regiments>=5&&(n!=39||(between(month,9,10)&&stability<70));
        case 33:case 44:return !peace;
        case 34:return regiments>0&&fx::numeric(object(c,"jp_research"),"points");
        case 35:return !peace&&reserve>=100;
        case 36:return ratio(.8);
        case 37:return recent(peace_day,12)&&regiments>=3;
        case 38:return regiments>=10;
        case 41:return !peace&&cavalry;
        case 42:return cavalry;
        case 43:case 54:return regiments>=5;
        case 45:return war_for(12)&&stability<50&&ratio(.8);
        case 47:return recent(number(c,"jp_last_battle_lost"),3)&&ratio(.5);
        case 48:return !peace&&firearm;
        case 49:return firearm&&regular;
        case 50:return !peace&&artillery;
        case 52:return regiments>=3;
        case 53:return war_for(6);
        case 55:return regiments>=5&&recent(number(c,"jp_last_battle_won"),3);
        case 56:return loyalty<55&&stability<65;
        case 60:return loyalty<90;
        case 61:return loyalty<70&&gold<200;
        case 62:return regiments>=5&&between(loyalty,30,80);
        case 63:return peace&&stability<60&&loyalty<65;
        case 64:return peace&&stability>=40&&loyalty<85;
        case 65:return loyalty>=75&&gold<100;
        case 66:return loyalty<70;
        case 67:case 76:return loyalty<60;
        case 68:case 142:return between(loyalty,30,70);
        case 70:return loyalty<60&&(recent(number(c,"jp_last_battle_won"),6)||recent(number(c,"jp_last_war_won"),6));
        case 71:return between(loyalty,20,80);
        case 72:return stability<80&&loyalty<90;
        case 73:return loyalty>=60&&regiments>=5&&number(c,"army_capacity")>=men;
        case 74:return loyalty<70&&stability<80;
        case 75:return loyalty>=70;
        case 78:return loyalty>=75&&!str(object(c,"jp_research"),"active").empty();
        case 79:return stability<60&&loyalty<70;
        case 80:return stability>=60&&loyalty>=70;
        case 81:return peace&&stability>=45;
        case 90:return stability>=35;
        case 143:
            // A national decision requires a market anywhere in the realm
            // and an unoccupied coastal holding. Neither is the effect target.
            return stability>=35&&std::any_of(owned.begin(),owned.end(),[&](const string& id){
                return md::level(ps.at(id),"Market")>0;
            });
        case 91:case 103:return peace;
        case 95:case 178:return between(month,9,11);
        case 98:return gold<40;
        case 106:return stability<50;
        case 115:return stability<=75;
        case 118:return between(stability,35,75);
        case 129:return peace&&ratio(1.);
        case 131:return stability<=50&&loyalty<=60&&regiments>=4;
        case 132:return stability>=20;
        case 139:return peace&&between(stability,35,70);
        case 141:
            if(!peace)return true;
            for(const auto& item:object(m,"wars"))if(item.value("active",false)&&
                (neighbors.count(str(item,"a"))||neighbors.count(str(item,"b"))))return true;
            return false;
        case 145:return stability>=30;
        case 147:return peace&&between(stability,35,65);
        case 149:return peace&&stability>=55&&gold>=30;
        case 150:return peace&&between(stability,30,75);
        case 161:return contributing>=2;
        case 163:return fx::innovation_allowed(w,tag,"JP_INV_AGR_03A");
        case 165:return fx::innovation_allowed(w,tag,"JP_INV_AGR_05B");
        case 166:return stability>=50;
        case 167:
            for(const auto& partner:neighbors)if(!enemies.count(partner)&&fx::knows(cs.at(partner),"JP_ADM_07"))return true;
            return false;
        case 168:return fx::innovation_allowed(w,tag,"JP_INV_IND_04B");
        case 169:return peace&&recent(peace_day,24);
        case 177:return between(month,5,9);
        case 179:return between(month,4,8);
        case 181:return between(month,6,10);
        // Illustrated court tales share the ordinary pool and its cooldown.
        case 201:case 213:return peace;
        case 202:return between(month,3,6);
        case 204:return peace && between(month,8,10);
        case 206:return stability>=35;
        case 211:return !peace && regiments>=2;
        case 216:return peace && between(month,6,9);
        case 217:return std::any_of(neighbors.begin(),neighbors.end(),[&](const auto& neighbor){return enemies.count(neighbor);});
        case 220:return peace && !neighbors.empty();
        case 221:case 229:case 231:return peace;
        case 223:case 228:return !peace;
        case 224:return peace && stability>=50;
        case 225:return loyalty>=50;
        case 226:return stability<=60;
        case 227:return !neighbors.empty();
        default:return n>=1&&n<=last_catalog_number;
        }
    }

    bool site(int n,const string& id,const json& p)const{
        const bool held=own_control(p);
        auto count=[&](const string& alias){return md::level(p,fx::building(alias));};
        auto upgrade=[&](const string& alias){return fx::building_allowed(w,tag,id,alias);};
        auto quiet=[&](){return !object(m,"sieges").contains(id);};
        auto coast=[&](){return indexed(geo::coast,id);};
        auto river=[&](){return indexed(geo::rivers,id);};
        switch(n){
        case 1:case 3:case 5:case 11:case 28:return place(p,"Kyoto");
        case 2:case 4:case 20:return place(p,"Kyoto")&&held;
        case 6:case 7:case 9:case 143:return coast()&&held;
        case 8:case 10:case 181:return coast();
        case 18:
            if(place(p,"Kyoto"))for(const auto& other:owned)if(other!=id&&own_control(ps.at(other)))return true;
            return false;
        case 19:return yamashiro(p);
        case 21:
            if(place(p,"Kyoto"))return true;
            for(const auto& a:array(p,"neighbors"))if(a.is_string()&&place(object(ps,a.get_ref<const string&>()),"Kyoto"))return true;
            return false;
        case 23:return place(p,"Sakai")&&held&&count("market")>=2;
        case 26:return pop(p)>=5000 && (count("farm")>0||str(p,"vegetation")=="Farmlands");
        case 24:case 29:case 33:case 36:case 42:case 48:case 53:
        case 56:case 57:case 58:case 59:case 60:case 84:case 86:case 97:
        case 99:case 100:case 101:case 103:case 105:case 109:case 125:
        case 128:case 129:case 146:case 157:case 158:case 180:case 184:
            if(n==180)return held&&mountain(p);
            if(n==184)return held&&pop(p)>=5000;
            return held;
        case 31:case 32:case 34:case 35:return pop(p)>0;
        case 40:return archers || (held&&md::unit_available(w,tag,"archers")&&md::recruitable(p,tag));
        case 41:case 44:return mountain(p);
        case 46:return recent(number(p,"jp_last_cession"),6)&&str(p,"jp_cession_recipient")==tag;
        case 50:return indexed(geo::crossings,id);
        case 52:
            if(!mountain(p))return false;
            for(const auto& partner:neighbors)if(has_neighbor(p,partner))return true;
            return false;
        case 87:return has_neighbor(p,tag);
        case 91:return held&&count("market")>=2;
        case 92:return upgrade("smithy");
        case 93:return held&&quiet()&&mountain(p);
        case 94:return count("market")>=2;
        case 95:return held&&count("farm")>=2;
        case 102:return upgrade("market");
        case 104:return mountain(p)&&held&&count("mine")>=2;
        case 106:case 110:return held&&pop(p)>=1000;
        case 107:return upgrade("farm");
        case 108:return pop(p)>=1000;
        case 111:return river()&&count("farm")>=2;
        case 112:return mountain(p)&&held&&pop(p)>=20000&&count("farm")>=2;
        case 114:return pop(p)>=10000&&upgrade("farm");
        case 115:return held&&forest(p);
        case 116:return held&&coast();
        case 117:return pop(p)>=5000&&count("farm")>=3;
        case 118:return pop(p)>=5000&&count("farm")>=2;
        case 119:return pop(p)>=10000&&quiet()&&held;
        case 120:return pop(p)>=10000&&count("smithy")>=2&&held;
        case 121:return pop(p)>=1000&&count("farm")>=2&&held;
        case 122:return count("farm")>=2;
        case 123:return has_neighbor(p,tag,"Farm");
        case 124:return river()&&upgrade("farm");
        case 126:return pop(p)>=10000&&count("farm")>=1;
        case 127:return held&&count("farm")>=3;
        case 130:return count("farm")>=3;
        case 131:case 132:case 133:case 134:case 135:return place(p,"Kaga")&&(n!=134||held);
        case 138:return pop(p)>=3000&&held;
        case 139:return has_neighbor(p,tag);
        case 140:return river()&&held;
        case 141:return mountain(p)&&held;
        case 144:return coast()&&pop(p)>=5000;
        case 150:return pop(p)>=2000&&has_neighbor(p,tag,"",2000);
        case 151:case 154:return upgrade("gunsmith");
        case 159:return upgrade("mine");
        case 171:return coast()&&tokai(p)&&pop(p)>=10000;
        case 172:return str(p,"region")=="Chubu"&&pop(p)>=10000;
        case 173:return pop(p)>=3000;
        case 174:return pop(p)>=15000;
        case 175:return river()&&pop(p)>=5000;
        case 176:return river()&&pop(p)>=3000;
        case 177:case 179:return pop(p)>=5000;
        case 183:return pop(p)>=20000&&index-number(p,"jp_last_plague_month",-1000)>=12;
        case 185:return river();
        case 202:return held && count("farm")>0;
        case 203:case 215:return held && number(p,"urban")>=1000;
        case 207:return held && pop(p)>0;
        case 208:return held && coast();
        case 210:return held && number(p,"urban")>=500;
        case 212:return held && coast() && pop(p)>=5000;
        case 214:return held && pop(p)>=10000;
        case 219:return held && river();
        default:return true;
        }
    }

    bool buildings(int n,const json& event,const json& p)const{
        const bool any=n==136||n==141||n==146||n==162||n==196;
        for(const auto& item:array(event,"building_keys")){
            if(!item.is_string())return false;
            const auto& alias=item.get_ref<const string&>();
            if((n==126&&alias=="lumber_camp") || ((n==151||n==154)&&alias=="gunsmith") ||
               (n==143&&alias=="market") || (n==114&&alias=="farm"))continue;
            const auto key=fx::building(alias);
            if(key.empty())return false;
            if(any && md::level(p,key)>0)return true;
            if(!any && md::level(p,key)==0)return false;
        }
        return !any;
    }
    bool receiver(int n,const json& dest)const{
        if(!fx::populated(dest,tag))return false;
        if(n==112)return own_control(dest)&&str(dest,"terrain")!=""&&!mountain(dest)&&md::level(dest,"Farm");
        if(n==120)return own_control(dest)&&md::level(dest,"Smithy");
        if(n==126)return own_control(dest)&&forest(dest)&&md::level(dest,"Lumber Camp");
        return false;
    }
    json target(const json& event,const json& previous={})const{
        const int n=number(event,"number");
        const auto id=str(event,"id");
        if(str(w,"id")!="japan_1400"||c.empty()||c.value("eliminated",false)||id.empty()||
           n<1||n>last_catalog_number||owned.empty()||owned.size()<std::size_t(std::max(1,number(event,"min_provinces",1))))return nullptr;
        if(!national(n))return nullptr;
        for(const auto& tech:array(event,"required_tech_ids"))
            if(!tech.is_string()||!fx::knows(c,tech.get_ref<const string&>()))return nullptr;
        bool needs_population=false;
        for(const auto& sys:array(event,"requires_systems")){
            if(sys=="population")needs_population=true;
            if(sys=="nobility"&&!std::isfinite(loyalty))return nullptr;
            if(sys=="army"&&!m.contains("armies"))return nullptr;
            if(sys=="technology"&&!fx::numeric(object(c,"jp_research"),"points"))return nullptr;
            if(sys=="trade"&&!w.contains("economy"))return nullptr;
            if((sys=="war_state"||sys=="war_history"||sys=="diplomacy")&&(!m.contains("wars")||!m.contains("relations")))return nullptr;
            if(sys=="calendar"&&!between(month,1,12))return nullptr;
        }
        if(!previous.is_null()&&!previous.is_object())return nullptr;
        const bool followup=str(event,"trigger")=="chain_followup";
        const bool transfer=n==112||n==120||n==126;
        const bool local=str(event,"scope")=="province" || n<=5 || between(n,31,35) || between(n,56,60);
        const auto fixed=str(previous,"province"),dest=str(previous,"destination");
        if((followup&&local&&fixed.empty())||(previous.contains("province")&&fixed.empty())||
           (previous.contains("destination")&&dest.empty())||
           (previous.contains("partner")&&str(previous,"partner").empty())||
           (previous.contains("partner2")&&str(previous,"partner2").empty()))return nullptr;
        bool check_site=local || !array(event,"building_keys").empty() || !array(event,"geography_tags").empty()
            || n==21 || n==26 || n==139 || n==150;
        if(n==200)check_site=false; // select both the shared border farm and its adversary below
        json result=json::object();
        if(between(n,31,35)){
            // Never substitute a later conflict for the one that generated
            // the supply chain. The orderly close (#34) may outlive that war.
            auto campaign=str(previous,"war_id");
            if(campaign.empty() && n==31)campaign=oldest_war;
            if(campaign.empty() || (n!=34&&!active_wars.count(campaign)))return nullptr;
            result["war_id"]=campaign;
        }
        if(check_site){
            // Rotate the scan independently of the military RNG. At most one
            // candidate per country and event, regardless of holdings count.
            bool found=false;
            for(std::size_t step=0;step<owned.size();++step){
                const auto& site_id=owned[(step+std::size_t(index+37*n))%owned.size()];
                if(!fixed.empty()&&fixed!=site_id)continue;
                const auto& p=ps.at(site_id);
                if(needs_population&&!fx::populated(p,tag))continue;
                if(!buildings(n,event,p) || !site(n,site_id,p))continue;
                if(transfer){
                    for(const auto& other:owned)if(other!=site_id&&(dest.empty()||dest==other)&&receiver(n,ps.at(other))){
                        result["destination"]=other;
                        break;
                    }
                    if(!result.contains("destination"))continue;
                }
                if(local)result["province"]=site_id;
                found=true;
                break;
            }
            if(!found)return nullptr;
        }
        if(between(n,186,200))return diplomacy(n,id,previous);
        return result;
    }
};

inline json target(const json& w,const string& tag,const json& event,const json& previous={}){
    return Context(w,tag).target(event,previous);
}
} // namespace wc::jp_conditions
