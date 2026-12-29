#pragma once
#include "bluewater.hpp"
#include <random>

// Map additions only. The caller operates on an uncommitted save copy, and
// applies the ordinary economy, court and military validators before commit.
namespace wc::southern {
using json = nlohmann::json;
inline constexpr auto version = "southern_expansion_version";
inline bool member(const json& row) {
    auto field=row.find("region_pack");
    return field!=row.end() && *field=="southern";
}

struct Arrivals {
    std::vector<std::string> countries;
    std::vector<std::string> provinces;
};

// Keep the old 8059-to-8213 water validator strict. The intermediate chart
// has no southern land yet, including on the other side of a sea adjacency.
inline json ocean_stage(const json& chart) {
    json old;
    for(const auto field:{"id","province_setup_revision","administrative_setup_revision",
                          "world_rect","region_modules",bluewater::version})
        old[field]=chart.at(field);
    auto& cells=old["provinces"]=json::object();
    const auto& survey=chart.at("provinces");
    for(const auto& [id,p]:survey.items()){
        if(member(p))continue;
        if(!p.value("water",false)){
            cells[id]={{"water",false}};
            continue;
        }
        auto& water=cells[id]=p;
        auto& adjacent=water.at("neighbors");
        for(auto it=adjacent.begin();it!=adjacent.end();){
            const auto next=survey.find(it->get_ref<const std::string&>());
            if(next!=survey.end() && member(*next))it=adjacent.erase(it);
            else ++it;
        }
    }
    return old;
}

inline const char* restore(json& world,const json& chart,bool& offshore,Arrivals& added) {
    static constexpr auto bad="Saved southern survey does not match the installed geography.";
    if(!chart.contains(version))return world.contains(version)?bad:bluewater::restore(world,chart,offshore);
    if(chart.at(version)!=1 || chart.at("id")!="japan_1400" || world.at("id")!=chart.at("id")
        || chart.value(bluewater::version,0)!=1 || chart.value("province_setup_revision",0)!=291
        || world.value("province_setup_revision",0)!=291)return bad;
    if(world.contains(version)){
        if(world.at(version)!=chart.at(version) || world.value(bluewater::version,0)!=1)return bad;
        // An already upgraded save must pass the caller's full ID check, too.
        return nullptr;
    }
    if(!world.contains(bluewater::version)){
        if(const auto problem=bluewater::restore(world,ocean_stage(chart),offshore))return problem;
    }
    auto& loaded=world.at("provinces");
    const auto& cells=chart.at("provinces");
    if(world.at(bluewater::version)!=1 || loaded.size()!=8213 || cells.size()<=loaded.size())return bad;
    auto& countries=world.at("countries");
    const auto& nations=chart.at("countries");
    int next_index=0;
    for(const auto& c:countries)next_index=std::max(next_index,c.value("index",-1)+1);
    for(const auto& tag:chart.at("country_order")){
        const auto& code=tag.get_ref<const std::string&>();
        if(!nations.contains(code) || !member(nations.at(code)))continue;
        if(countries.contains(code))return bad;
        added.countries.push_back(code);
        auto& c=countries[code]=nations.at(code);
        c["index"]=next_index++;
        c["budget"]={{"taxation",50},{"army_maintenance",75},{"diplomatic",25},{"cultural",25},{"development",50}};
        c["governance"]="tribal_council";
        c["technologies"]=json::array();
        c["recruitment_queue"]=json::array();
        if(!c.contains("treasury"))c["treasury"]=100.;
        if(!c.contains("stability"))c["stability"]=75.;
        if(!c.contains("resources"))c["resources"]={{"food",8},{"iron",5},{"wood",6},{"spices",4}};
        world["country_order"].push_back(code);
    }
    if(added.countries.empty())return bad;
    std::mt19937 local(world.value("person_seed",235u)^0x51534f55u);
    std::uniform_int_distribution<int> income(4,7);
    for(const auto& [id,p]:cells.items()){
        if(!member(p)){
            if(!loaded.contains(id) || loaded.at(id).value("water",false)!=p.value("water",false))return bad;
            continue;
        }
        if(loaded.contains(id)||p.at("id")!=id||p.value("water",false))return bad;
        auto& row=loaded[id]=p;
        // A newly surveyed island can belong to a realm on the old chart.
        // Never revive an eliminated court in the middle of a saved war.
        const auto& tag=p.at("owner").get_ref<const std::string&>();
        if(tag!="Neutral"&&(!countries.contains(tag)||countries.at(tag).value("eliminated",false))){
            if(!nations.contains(tag)||member(nations.at(tag)))return bad;
            row["owner"]="Neutral";
            row["controller"]="Neutral";
            row["cores"]=json::object();
        }
        const auto& controller=row.at("controller").get_ref<const std::string&>();
        if(controller!="Neutral"&&!countries.contains(controller))return bad;
        row["base_income"]=income(local)+int((p.at("continent")=="Asia"||p.at("continent")=="Europe")&&p.at("resource")=="spices");
        row["development_focus"]="Agriculture";
        row["development_progress"]=json::object();
        row["unrest"]=0.;
        added.provinces.push_back(id);
    }
    if(loaded.size()!=cells.size())return bad;
    // The survey owns connections. Only append links reaching new cells;
    // do not rewrite old ownership, forces, districts, improvements or events.
    for(const auto& id:added.provinces){
        for(const auto& next:cells.at(id).at("neighbors")){
            const auto& q=next.get_ref<const std::string&>();
            if(!cells.contains(q))return bad;
            const auto& other=cells.at(q);
            const auto& back=other.at("neighbors");
            if(std::find(back.begin(),back.end(),id)==back.end())return bad;
            if(member(other))continue;
            auto& target=loaded.at(q);
            auto& links=target.at("neighbors");
            if(std::find(links.begin(),links.end(),id)==links.end())links.push_back(id);
            if(other.contains("ferry_neighbors")&&other.at("ferry_neighbors").contains(id))
                target["ferry_neighbors"][id]=other.at("ferry_neighbors").at(id);
        }
    }
    for(const auto field:{"areas","market_centres","initial_visibility","initial_known_water"})
        if(chart.contains(field))for(const auto& [id,value]:chart.at(field).items())
            if(!world[field].contains(id))world[field][id]=value;
    for(const auto field:{"world_rect","region_modules","regional_trade_roads",version})
        world[field]=chart.at(field);
    world["log"].push_back("Southern provinces and their courts have joined the campaign.");
    return nullptr;
}
} // namespace wc::southern
