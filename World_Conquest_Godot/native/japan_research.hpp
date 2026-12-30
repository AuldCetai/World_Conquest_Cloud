#pragma once
#include "value_requirements.hpp"
#include "world_systems.hpp"
#include <bitset>
#include <chrono>
#include <set>

// Japan-only research. The static graph is built once, never serialized into
// a save. Only knowledge, banked/committed points and monthly rolls persist.
namespace wc::japan_tech {
using systems::json;
using systems::text;
using systems::num;
using systems::obj;
using std::string;

constexpr double monthly_base = 175.;
constexpr std::size_t max_rows = 256;
using Knowledge = std::bitset<max_rows>;

struct Row {
    string id, name, category;
    int year = 0, tier = 0;
    double cost = 0., chance = 0., bonus = 0.;
    bool innovation = false;
    Knowledge requires_all;
    std::vector<std::pair<string,double>> effects;
    bool available(int now, const Knowledge& known) const {
        return now >= year && (known & requires_all) == requires_all;
    }
    const char* sponsor() const {
        if(category=="military")return "clan";
        return category=="industry" || category=="agriculture" ? "temple" : "court";
    }
};

inline double rounded(double value) { return std::round(value*1000.)/1000.; }
inline bool valid_sponsor(const string& id) { return id=="court" || id=="clan" || id=="temple"; }
inline int period(const json& w) {
    const auto& d = w.at("date");
    return d.at("year").get<int>()*12 + d.at("month").get<int>();
}
inline bool last_day(const json& d) {
    using namespace std::chrono;
    if(d.at("day").get<unsigned>()<28)return false;
    const auto end = year{d.at("year").get<int>()}/month{d.at("month").get<unsigned>()}/last;
    return unsigned(end.day()) == d.at("day").get<unsigned>();
}

// One independently seeded draw per country, entry and month. Enumeration
// order, other countries' rolls and loading a save cannot alter this draw.
inline std::uint64_t mix(std::uint64_t value) {
    value = (value ^ (value >> 30))*UINT64_C(0xbf58476d1ce4e5b9);
    value = (value ^ (value >> 27))*UINT64_C(0x94d049bb133111eb);
    return value ^ (value >> 31);
}
inline std::uint64_t hash_text(const string& s) {
    std::uint64_t h=UINT64_C(14695981039346656037);
    for(unsigned char c:s)h=(h^c)*UINT64_C(1099511628211);
    return h;
}
inline double roll(std::uint64_t seed, const string& id) {
    return static_cast<double>(mix(seed ^ hash_text(id)) >> 11)*(100./9007199254740992.);
}

struct Rate {
    double nobles=0., sponsor=0., tech=0.;
    int academies=0, schools=0;
    double academy_pct() const { return 10.*std::min(5,academies); }
    double income() const { return rounded(monthly_base*(1.+(nobles+sponsor+tech+academy_pct())*.01)+schools); }
};

struct Realm {
    Knowledge known, nearby;
    bool active=false;
    int academies=0, schools=0;
};

class Catalog {
    std::vector<Row> rows;
    std::map<string,std::size_t> index;
    std::vector<std::pair<string,string>> edges;

    const Row* lookup(const string& id) const {
        const auto i=index.find(id);
        return i==index.end()?nullptr:&rows[i->second];
    }
    Knowledge known_by(const json& c) const {
        Knowledge result;
        if(!c.contains("technologies"))return result;
        for(const auto& item:c.at("technologies"))if(item.is_string()){
            const auto i=index.find(item.get_ref<const string&>());
            if(i!=index.end())result.set(i->second);
        }
        return result;
    }
    std::map<string,Realm> realms(const json& w, bool borders) const {
        std::map<string,Realm> result;
        for(const auto& [tag,c]:w.at("countries").items())if(tag!="Neutral"){
            auto& realm=result[tag];
            if(borders)realm.known=known_by(c);
        }
        const auto& provinces=w.at("provinces");
        for(const auto& p:provinces){
            auto realm=result.find(text(p,"owner"));
            if(realm==result.end() || !p.value("habitable",false))continue;
            realm->second.active=true;
            const auto controller=text(p,"controller");
            if(controller.empty() || controller==realm->first){
                const auto& buildings=obj(p,"buildings");
                const auto levels=[&](const char* id){return std::max(0,static_cast<int>(num(buildings,id)));};
                realm->second.academies+=levels("Academy");
                realm->second.schools+=2*levels("Temple School")+3*levels("Library")+5*levels("Printing House");
            }
        }
        if(borders)for(const auto& [left,right]:edges){
            const auto a=result.find(text(provinces.at(left),"owner"));
            const auto b=result.find(text(provinces.at(right),"owner"));
            if(a==b || a==result.end() || b==result.end() || !a->second.active || !b->second.active)continue;
            a->second.nearby|=b->second.known;
            b->second.nearby|=a->second.known;
        }
        return result;
    }
    Rate rate(const json& c,int academies,int schools=0) const {
        Rate result;
        const auto& nobles=obj(obj(c,"estates"),"nobility");
        if(systems::active(c,"estates","nobility",nobles))
            result.nobles=rounded(std::clamp(num(nobles,"power")*num(nobles,"loyalty")/120.,0.,25.));
        result.academies=academies;
        result.schools=std::min(30,schools);
        const auto& research=obj(c,"jp_research");
        const auto* row=lookup(text(research,"active"));
        if(row && text(research,"sponsor")==row->sponsor())result.sponsor=10.;
        result.tech=num(obj(c,"jp_tech_effects"),"research_speed_pct");
        return result;
    }
    static void sum_effects(json& totals,const Row& row) {
        for(const auto& [key,amount]:row.effects)
            totals[key]=rounded(num(totals,key)+amount);
    }
    static void award(json& c,const Row& row) {
        auto& study=c.at("jp_research");
        study["progress"].erase(row.id);
        if(study.at("active")==row.id)study["active"]="";
        c["technologies"].push_back(row.id);
        sum_effects(c["jp_tech_effects"],row);
        for(const auto& [key,amount]:row.effects)if(key=="stability_points")
            c["stability"]=std::clamp(num(c,"stability",75.)+amount,0.,100.);
    }
    // Spending occurs only on the active project, retaining the excess and
    // all partial progress on other branches. Diffusion never refunds a cost.
    double balanced_cost(const json& c,const Row& row) const {
        std::map<string,int> levels;for(const auto& r:rows)if(!r.innovation)levels.try_emplace(r.category,0);
        for(const auto& id:c.value("technologies",json::array()))if(id.is_string()){const auto* r=lookup(id);if(r&&!r->innovation)++levels[r->category];}
        int other=1000;for(const auto& [category,n]:levels)if(category!=row.category)other=std::min(other,n);
        const int lead=levels[row.category]+1-other;
        return rounded(row.cost*(1.+.2*std::max(0,lead-2)));
    }
    double progress_ceiling(const Row& row) const {
        int count=0;for(const auto& r:rows)if(!r.innovation&&r.category==row.category)++count;
        return rounded(row.cost*(1.+.2*std::max(0,count-2)));
    }
    bool invest(json& c,const Row& row) const {
        auto& study=c.at("jp_research");
        auto& progress=study.at("progress");
        const double bank=num(study,"points");
        const double prior=num(progress,row.id);
        const double cost=balanced_cost(c,row);
        const double used=std::min(bank,std::max(0.,cost-prior));
        study["points"]=rounded(bank-used);
        if(rounded(prior+used)<cost){
            progress[row.id]=rounded(prior+used);
            return false;
        }
        award(c,row);
        return true;
    }
    void choose_ai(json& c,const string& tag,int year,Knowledge& known) const {
        auto& study=c.at("jp_research");
        while(text(study,"active").empty()){
            std::size_t best=rows.size();
            const auto seed=mix(hash_text(tag)+known.count());
            for(std::size_t i=0;i<rows.size();++i){
                const auto& row=rows[i];
                if(row.innovation || known[i] || !row.available(year,known))continue;
                if(best==rows.size() || row.tier<rows[best].tier ||
                   (row.tier==rows[best].tier && roll(seed,row.id)<roll(seed,rows[best].id)))best=i;
            }
            if(best==rows.size())return;
            study["active"]=rows[best].id;
            study["sponsor"]=rows[best].sponsor();
            if(!invest(c,rows[best]))return;
            known.set(best);
        }
    }

public:
    bool enabled() const {return !rows.empty();}

    // Events use the same parent, prerequisites, year and derived effects as
    // normal research. One-off grants never advance the monthly RNG ledger.
    bool can_innovate(const json& country,const string& id,int year) const {
        const auto* row=lookup(id);
        if(!row || !row->innovation || !country.contains("jp_research"))return false;
        const auto known=known_by(country);
        return !known[index.at(id)] && row->available(year,known);
    }
    bool grant_innovation(json& country,const string& id,int year) const {
        if(!can_innovate(country,id,year))return false;
        award(country,*lookup(id));
        return true;
    }
    void configure(const json& content,bool japan) {
        rows.clear();index.clear();edges.clear();
        if(!japan || !content.contains("japan_technologies"))return;
        const auto& data=content.at("japan_technologies");
        if(!data.is_array() || data.size()>max_rows)throw std::invalid_argument("Invalid Japan research catalog.");
        for(const auto& src:data){
            const string id=text(src,"id");
            if(id.empty() || !index.emplace(id,index.size()).second)throw std::invalid_argument("Duplicate Japan research ID.");
        }
        for(const auto& src:data){
            Row row;
            row.id=text(src,"id");row.name=text(src,"name_en");row.category=text(src,"category");
            row.year=static_cast<int>(num(src,"available_from_year"));row.tier=static_cast<int>(num(src,"tier"));
            row.innovation=text(src,"type")=="innovation";
            row.cost=num(src,"research_cost_points");
            row.chance=num(src,row.innovation?"innovation_monthly_chance_pct":"technology_diffusion_monthly_chance_pct");
            row.bonus=num(src,"neighbor_innovation_bonus_pp");
            if((row.cost<=0.)!=row.innovation)throw std::invalid_argument("Invalid Japan research cost.");
            for(const auto& key:src.at("prerequisites_all"))row.requires_all.set(index.at(key.get<string>()));
            const auto parent=text(src,"parent_technology_id");
            if(row.innovation)row.requires_all.set(index.at(parent));
            for(const string prefix:{"effect_1_","effect_2_","effect_3_"}){
                const string key=text(src,prefix+"key");
                if(!key.empty())row.effects.emplace_back(key,num(src,prefix+"value"));
            }
            rows.push_back(std::move(row));
        }
        if(content.contains("japan_land_borders"))for(const auto& edge:content.at("japan_land_borders"))
            edges.emplace_back(edge.at(0).get<string>(),edge.at(1).get<string>());
    }
    void initialize(json& w) const {
        if(!enabled())return;
        for(auto& [tag,c]:w["countries"].items())if(tag!="Neutral"){
            if(!c.contains("technologies"))c["technologies"]=json::array();
            if(!c.contains("jp_research"))
                c["jp_research"]={{"active",""},{"progress",json::object()},{"points",0.},{"sponsor","court"}};
            const auto known=known_by(c);
            const auto& study=c.at("jp_research");
            const auto active=text(study,"active");
            const auto* current=lookup(active);
            if(!study.at("progress").is_object() || !valid_sponsor(text(study,"sponsor")) || num(study,"points",-1.)<0 ||
               (!active.empty() && (!current || current->innovation || known[index.at(active)] ||
                 !current->available(w.at("date").at("year"),known))))
                throw std::invalid_argument("Invalid saved Japan research project.");
            for(const auto& [id,value]:study.at("progress").items()){
                const auto* row=lookup(id);
                if(!row || row->innovation || !value.is_number() || value<0 || value>progress_ceiling(*row) || known[index.at(id)])
                    throw std::invalid_argument("Invalid saved Japan research progress.");
            }
            // Rebuild derived sums from IDs. Do not replay stability grants.
            auto& totals=c["jp_tech_effects"]=json::object();
            for(std::size_t i=0;i<rows.size();++i)if(known[i])sum_effects(totals,rows[i]);
        }
        begin_month(w);
    }
    void begin_month(json& w) const {
        if(!enabled())return;
        const int stamp=period(w);
        auto& ledger=w["jp_research_month"];
        if(num(ledger,"period")==stamp)return; // Includes a mid-month save/load.
        ledger={{"period",stamp},{"pending",json::object()},{"neighbors",json::object()}};
        const int year=w.at("date").at("year");
        const auto seed=mix(static_cast<std::uint64_t>(num(w,"settlement_layout_seed",235.)) ^ mix(stamp));
        auto countries=realms(w,true);
        for(auto& [tag,r]:countries)if(r.active){
            auto& nearby=ledger["neighbors"][tag]=json::array();
            const auto key=mix(seed^hash_text(tag));
            for(std::size_t i=0;i<rows.size();++i){
                const auto& row=rows[i];
                if(r.nearby[i])nearby.push_back(row.id);
                if(r.known[i] || !row.available(year,r.known) || (!r.nearby[i] && !row.innovation))continue;
                const double chance=row.chance+(row.innovation && r.nearby[i]?row.bonus:0.);
                if(roll(key,row.id)<chance)ledger["pending"][tag].push_back(row.id);
            }
            if(tag!=text(w,"player_tag"))choose_ai(w["countries"][tag],tag,year,r.known);
        }
    }

    void end_month(json& w) const {
        if(!enabled())return;
        auto& ledger=w.at("jp_research_month");
        if(ledger.value("settled",false) || num(ledger,"period")!=period(w))return;
        const auto& pending=ledger.at("pending");
        const int year=w.at("date").at("year");
        for(const auto& [tag,realm]:realms(w,false))if(realm.active){
            auto& c=w["countries"][tag];
            auto& study=c.at("jp_research");
            const auto grant=rate(c,realm.academies,realm.schools).income();
            const auto notify=[&](const Row& row,const string& source){
                if(tag==text(w,"player_tag"))w["log"].push_back(source+row.name+".");
            };
            auto known=known_by(c);
            if(pending.contains(tag))for(const auto& pick:pending.at(tag)){
                const auto id=pick.get<string>();
                const auto* row=lookup(id);
                if(!row || known[index.at(id)] || !row->available(year,known))continue;
                award(c,*row);
                known.set(index.at(id));
                notify(*row,row->innovation?"Innovation: ":"Knowledge spread: ");
            }
            study["points"]=rounded(num(study,"points")+grant);
            if(const auto* row=lookup(text(study,"active"));row && invest(c,*row)){
                known.set(index.at(row->id));
                notify(*row,"Researched ");
            }
            if(tag!=text(w,"player_tag"))choose_ai(c,tag,year,known);
        }
        ledger["settled"]=true;
        auto& history=w["log"];
        while(history.size()>150)history.erase(history.begin());
    }

    json select(json& w,const string& tag,const string& id,const string& sponsor) const {
        using systems::result;
        const auto* row=lookup(id);
        if(!row)return result(false,"Unknown Japanese technology.");
        if(row->innovation)return result(false,"Innovations appear automatically after the parent technology.");
        if(!valid_sponsor(sponsor))return result(false,"Choose a research sponsor.");
        const auto countries=realms(w,false);
        const auto realm=countries.find(tag);
        if(realm==countries.end() || !realm->second.active)return result(false,"This country has no territory.");
        auto& c=w["countries"][tag];
        const auto known=known_by(c);
        if(known[index.at(id)])return result(false,"Already researched.");
        if(w.at("date").at("year")<row->year)return result(false,"Available in "+std::to_string(row->year)+".");
        for(std::size_t i=0;i<rows.size();++i)if(row->requires_all[i] && !known[i])
            return result(false,"Research "+rows[i].name+" first.");
        auto& study=c.at("jp_research");
        study["active"]=id;
        study["sponsor"]=sponsor;
        return result(true,(invest(c,*row)?"Researched ":"Researching ")+row->name+".");
    }
    json info(const json& w,const json& content,const string& requested) const {
        const auto tag=requested.empty()?text(w,"player_tag"):requested;
        if(!enabled() || tag=="Neutral" || !w.at("countries").contains(tag))
            return systems::result(false,"Choose a Japanese country.");
        const auto& c=w.at("countries").at(tag);
        const auto& study=c.at("jp_research");
        const auto realm=realms(w,false).at(tag);
        const auto stats=rate(c,realm.academies,realm.schools);
        auto entries=content.at("japan_technologies");
        for(auto& e:entries)if(const auto* row=lookup(text(e,"id"));row&&!row->innovation){e["base_research_cost_points"]=row->cost;e["research_cost_points"]=balanced_cost(c,*row);e["specialization_multiplier"]=balanced_cost(c,*row)/row->cost;}
        return {{"ok",true},{"tag",tag},{"year",w.at("date").at("year")},{"alive",realm.active},
            {"known",c.at("technologies")},{"active",study.at("active")},{"sponsor",study.at("sponsor")},
            {"points",study.at("points")},{"progress",study.at("progress")},{"monthly_base",monthly_base},
            {"monthly_points",realm.active?stats.income():0.},{"nobility_pct",stats.nobles},
            {"school_points",stats.schools},{"school_total",realm.schools},{"academy_levels",stats.academies},{"academy_pct",stats.academy_pct()},
            {"sponsor_pct",stats.sponsor},{"technology_pct",stats.tech},
            {"neighbors_known",w.at("jp_research_month").at("neighbors").value(tag,json::array())},
            {"effects",c.at("jp_tech_effects")},{"entries",entries}};
    }
};
} // namespace wc::japan_tech
