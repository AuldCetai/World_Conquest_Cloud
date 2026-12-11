#pragma once
// Native v235 core/intelligence.py + the presentation portion of ensure_intelligence.
// Province.continent distinguishes chartable "Sea Zone" from true "Ocean";
// terrain alone cannot: the authored Japan map calls both water terrains Ocean.
// Persist world.intelligence in saves; update after loading and after mutations.
#include "economy.hpp"
#include "military.hpp"
#include <algorithm>
#include <map>
#include <set>
#include <stdexcept>
#include <string>
#include <vector>

namespace wc {
namespace intelligence_detail {
using economy_detail::object;using economy_detail::num;using economy_detail::str;
using economy_detail::flag;using economy_detail::owner;
inline const json& array(const json& parent,const std::string& field) {
    static const json empty=json::array();auto it=parent.find(field);
    return it!=parent.end()&&it->is_array()?*it:empty;
}
inline std::string observer(const json& world,const std::string& requested) {
    return requested.empty()?str(world,"player_tag",str(world,"player_country","")):requested;
}
inline std::set<std::string> strings(const json& values) {
    std::set<std::string> result;if(values.is_array())for(const auto& v:values)if(v.is_string())result.insert(str(v));return result;
}
inline json values(const std::set<std::string>& values) {json out=json::array();for(const auto& v:values)out.push_back(v);return out;}
inline std::string pair(const std::string& a,const std::string& b) {return a<b?a+"|"+b:b+"|"+a;}
inline bool allied(const json& world,const std::string& a,const std::string& b) {
    if(a==b)return true;
    const auto& r=object(object(object(world,"military"),"relations"),pair(a,b));
    if(str(r,"status","")=="alliance")return true;
    const auto& relations=object(world,"relations");
    for(const auto& key:{a+":"+b,b+":"+a,pair(a,b)}) {
        auto it=relations.find(key);if(it!=relations.end()&&(it->is_object()?str(*it,"status",""):str(*it))=="alliance")return true;
    }
    return strings(array(object(object(world,"countries"),a),"allies")).count(b)>0;
}
inline std::map<std::string,std::string> subjects(const json& world) {
    std::map<std::string,std::string> out;
    for(auto it=object(world,"initial_subjects").begin();it!=object(world,"initial_subjects").end();++it) {
        auto target=it->is_string()?str(it.value()):str(it.value(),"overlord","");if(!target.empty())out[it.key()]=target;
    }
    const auto& native=object(object(world,"nation"),"subjects");
    const auto& dynamic=native.empty()?object(object(world,"military"),"subjects"):native;
    for(auto it=dynamic.begin();it!=dynamic.end();++it)if(is_military_subject(str(it.value(),"kind","")))out[it.key()]=str(it.value(),"overlord","");
    for(auto it=object(world,"countries").begin();it!=object(world,"countries").end();++it)
        if(is_military_subject(str(it.value(),"subject_kind",""))&&!str(it.value(),"overlord","").empty())out[it.key()]=str(it.value(),"overlord","");
    return out;
}
inline std::set<std::string> ancestors(std::string tag,const std::map<std::string,std::string>& contracts) {
    std::set<std::string> found;
    while(contracts.count(tag)&&!found.count(tag)) {found.insert(tag);tag=contracts.at(tag);}
    found.insert(tag);return found;
}
inline bool related(const json& world,const std::string& tag,const std::string& viewer,const std::map<std::string,std::string>& contracts) {
    return tag==viewer||allied(world,viewer,tag)||ancestors(tag,contracts).count(viewer)||ancestors(viewer,contracts).count(tag);
}
inline std::string location(const json& army) {
    const auto& move=object(army,"movement");if(move.empty())return str(army,"province","");
    auto status=str(move,"status",str(army,"status",""));
    return str(move,status=="engaged"||status=="sieging"?"target":"source",str(army,"province",""));
}
inline bool live(const json& army) {
    auto status=str(army,"status","");if(status=="disbanded"||status=="merged"||status=="retired"||status=="destroyed")return false;
    if(army.contains("regiments")&&army["regiments"].is_array()) {
        for(const auto& r:army["regiments"])if(num(r,"men")>0)return true;return false;
    }
    return num(army,"men")>0;
}
inline bool ocean(const json& p) {
    if(p.contains("continent"))return str(p,"continent","")=="Ocean";
    if(p.contains("water_type"))return str(p,"water_type","")=="Ocean";
    if(p.contains("ocean"))return flag(p,"ocean");
    return flag(p,"water")&&str(p,"terrain","")=="Ocean";
}
inline bool terra_incognita(const json& world) {
    if(world.contains("terra_incognita"))return flag(world,"terra_incognita");
    return str(world,"map_id",str(world,"id",""))=="world_1401_1350";
}
inline std::string capital(const json& world,const std::string& tag) {
    const auto& ps=object(world,"provinces");const auto& c=object(object(world,"countries"),tag);
    auto id=str(c,"capital",str(c,"capital_province",""));
    if(ps.contains(id)&&owner(ps[id])==tag)return id;
    for(auto it=ps.begin();it!=ps.end();++it)if(owner(it.value())==tag&&!flag(it.value(),"water"))return it.key();return "";
}
inline const json& state(const json& world,const std::string& tag) {return object(object(object(world,"intelligence"),"observers"),tag);}
inline bool developer_reveal(const json& world,const std::string& tag) {
    return tag==str(world,"player_tag","")&&flag(object(world,"developer"),"reveal_map");
}
inline bool visible_army(const json& world,const json& army,const std::string& tag,const std::set<std::string>& visible,const std::map<std::string,std::string>& contracts) {
    return related(world,owner(army),tag,contracts)||visible.count(location(army));
}
} // namespace intelligence_detail

// Source visibility is shared with allies and ancestor/descendant vassals, not
// every sibling merely because it has the same overlord. Tributaries do not share.
inline bool intelligence_related(const json& world,const std::string& owner,const std::string& viewer) {
    return intelligence_detail::related(world,owner,viewer,intelligence_detail::subjects(world));
}
inline bool intelligence_explored(const json& world,const std::string& province,const std::string& observer="") {
    using namespace intelligence_detail;auto tag=intelligence_detail::observer(world,observer);const auto& s=state(world,tag);
    if(developer_reveal(world,tag))return object(world,"provinces").contains(province);
    const auto& known=array(s,"known");
    return !flag(s,"initialized")||std::find(known.begin(),known.end(),province)!=known.end();
}
inline bool intelligence_army_visible(const json& world,const json& army,const std::string& observer="") {
    using namespace intelligence_detail;auto tag=intelligence_detail::observer(world,observer);const auto& s=state(world,tag);
    if(developer_reveal(world,tag))return true;
    return !flag(s,"initialized")||visible_army(world,army,tag,strings(array(s,"visible")),subjects(world));
}
inline bool intelligence_army_visible(const json& world,const std::string& army_id,const std::string& observer="") {
    const auto& armies=economy_detail::object(economy_detail::object(world,"military"),"armies");
    return armies.contains(army_id)&&intelligence_army_visible(world,armies[army_id],observer);
}

// Returns changed province IDs for redraw. Known provinces only accumulate;
// current sight and last-seen political knowledge are recomputed independently.
inline json intelligence_update(json& world,const std::string& observer="") {
    using namespace intelligence_detail;
    const auto tag=intelligence_detail::observer(world,observer);
    if(tag.empty()||!object(world,"countries").contains(tag))throw std::invalid_argument("Unknown intelligence observer");
    if(!world.contains("intelligence")||!world["intelligence"].is_object())world["intelligence"]=json::object();
    auto& all=world["intelligence"];all["schema"]=1;
    if(!all.contains("observers")||!all["observers"].is_object())all["observers"]=json::object();
    auto& s=all["observers"][tag];if(!s.is_object())s=json::object();
    const auto& ps=object(world,"provinces");auto known=strings(array(s,"known")),before=known,old_visible=strings(array(s,"visible"));
    const auto contracts=subjects(world);
    std::set<std::string> sources,visible,changed;
    std::map<std::string_view,bool> shares_sight;
    auto shares = [&](std::string_view controller) {
        auto [entry, added] = shares_sight.try_emplace(controller,false);
        if (added) entry->second = related(world,std::string(controller),tag,contracts);
        return entry->second;
    };
    for (auto it=ps.begin(); it!=ps.end(); ++it)
        if (shares(state_finance::text_view(it.value(),"controller",owner(it.value())))) sources.insert(it.key());
    for(const auto& a:object(object(world,"military"),"armies"))if(live(a)&&shares(owner(a))) {
        auto id=location(a);if(ps.contains(id))sources.insert(id);
    }
    visible=sources;
    for(const auto& id:sources)for(const auto& neighbor:array(ps.at(id),"neighbors"))if(neighbor.is_string()&&ps.contains(str(neighbor)))visible.insert(str(neighbor));
    const bool ti=terra_incognita(world);
    if(!flag(s,"initialized")) {
        if(ti) {
            auto cap=capital(world,tag);auto home=str(object(ps,cap),"region","");std::set<std::string> regions={home};
            for(const auto& r:array(object(world,"initial_visibility"),home))regions.insert(str(r));
            // An absent home-region assignment must not reveal every blank water
            // record; source RegionCatalog never assigns those to a land region.
            if(!home.empty())for(auto it=ps.begin();it!=ps.end();++it)
                if(regions.count(str(it.value(),"region",""))&&!ocean(it.value()))known.insert(it.key());
            for(const auto& id:array(object(world,"initial_known_water"),home))if(id.is_string()&&ps.contains(str(id))&&!ocean(ps.at(str(id))))known.insert(str(id));
        }
        s["initialized"]=true;
    }
    known.insert(visible.begin(),visible.end());
    if(!ti)for(auto it=ps.begin();it!=ps.end();++it)if(!ocean(it.value()))known.insert(it.key());
    // A changed/malformed topology cannot retain nonexistent province IDs.
    for(auto it=known.begin();it!=known.end();)if(!ps.contains(*it))it=known.erase(it);else++it;
    for(const auto& id:before)if(!known.count(id))changed.insert(id);for(const auto& id:known)if(!before.count(id))changed.insert(id);
    for(const auto& id:old_visible)if(!visible.count(id))changed.insert(id);for(const auto& id:visible)if(!old_visible.count(id))changed.insert(id);
    if(!s.contains("seen_owners")||!s["seen_owners"].is_object())s["seen_owners"]=json::object();
    if(!s.contains("seen_controllers")||!s["seen_controllers"].is_object())s["seen_controllers"]=json::object();
    for(const auto& id:known)if(visible.count(id)||!s["seen_owners"].contains(id)) {
        auto legal=owner(ps.at(id)),control=str(ps.at(id),"controller",legal);
        if(str(s["seen_owners"],id,"")!=legal||str(s["seen_controllers"],id,"")!=control)changed.insert(id);
        s["seen_owners"][id]=legal;s["seen_controllers"][id]=control;
    }
    bool sight_changed=before!=known||old_visible!=visible;
    s["revision"]=static_cast<int>(num(s,"revision"))+(sight_changed?1:0);
    s["schema"]=2;s["known"]=values(known);s["visible"]=values(visible);all["active_observer"]=tag;
    return values(changed);
}

inline json intelligence_view(const json& world,const std::string& observer="",bool include_location_lists=true) {
    using namespace intelligence_detail;auto tag=intelligence_detail::observer(world,observer);const auto& s=state(world,tag);
    auto known=strings(array(s,"known")),visible=strings(array(s,"visible"));auto contracts=subjects(world);
    const bool reveal=developer_reveal(world,tag);
    if(reveal)for(const auto& item:object(world,"provinces").items()){known.insert(item.key());visible.insert(item.key());}
    json result={{"visibility",json::object()},{"territory_owner",json::object()},{"territory_controller",json::object()},
        {"armies",json::array()},{"revision",num(s,"revision")}};
    if(include_location_lists){result["known"]=values(known);result["visible"]=values(visible);}
    for(auto it=object(world,"provinces").begin();it!=object(world,"provinces").end();++it) {
        const auto& p=it.value();auto id=it.key();
        result["visibility"][id]=visible.count(id)?2:known.count(id)?1:0;
        // Like map_observed_owner, unknown provinces use a live fallback; their
        // owner color is hidden by visibility0 and must not be used by an inspect UI.
        result["territory_owner"][id]=reveal?owner(p):str(object(s,"seen_owners"),id,owner(p));
        result["territory_controller"][id]=reveal?str(p,"controller",owner(p)):str(object(s,"seen_controllers"),id,str(p,"controller",owner(p)));
    }
    for(auto it=object(object(world,"military"),"armies").begin();it!=object(object(world,"military"),"armies").end();++it) {
        const auto& a=it.value();if(!live(a)||!visible_army(world,a,tag,visible,contracts))continue;
        auto view=a;auto physical=location(a);view["id"]=it.key();view["province"]=physical;
        view.erase("reinforce_retry_day");
        if(owner(a)!=tag)view.erase("reinforce_army");
        const bool friendly=related(world,owner(a),tag,contracts);const auto& movement=object(a,"movement");
        view["friendly"]=friendly;view["hostile"]=military_detail::war(world,owner(a),tag);view["known_strength"]=friendly||(tag==str(world,"player_tag","")&&flag(object(world,"developer"),"reveal_information"));
        if(view["known_strength"].get<bool>())view["morale"]=military_detail::morale(a);
        if(!view["known_strength"].get<bool>()) {
            for(const auto key:{"men","regiments","morale","fortitude","leader_skills","general_id","composition","label"})view.erase(key);
        }
        auto status=str(a,"status","");view["moving"]=status=="moving"||status=="returning";
        if(!movement.empty()) {
            auto& m=view["movement"];auto source=str(m,"source",physical),target=str(m,"target",physical);
            json route=json::array();
            if(friendly) {
                for(const auto& id:array(m,"route")){if(!id.is_string()||!known.count(str(id)))break;route.push_back(id);}
                m["route"]=route;view["route"]=route;view["target"]=target;
                if(!route.empty())m["destination"]=route.back();else m["destination"]=target;
            }else {
                m.erase("destination");m.erase("waypoints");view.erase("destination");view.erase("waypoints");
                if(!visible.count(source)) {
                    view.erase("movement");view["moving"]=false;view.erase("target");view.erase("route");
                }else {
                    if(!visible.count(target)) {
                        target=source;m["target"]=source;m["departure_day"]=static_cast<int>(num(world,"day"));m["arrival_day"]=static_cast<int>(num(world,"day"))+1;m["hide_route"]=true;
                    }
                    route.push_back(source);if(target!=source)route.push_back(target);
                    m["route"]=route;view["route"]=route;view["target"]=target;
                }
            }
        }
        result["armies"].push_back(std::move(view));
    }
    return result;
}

inline void validate_intelligence_state(const json& world) {
    using namespace intelligence_detail;if(!world.contains("intelligence"))return;
    const auto& all=world["intelligence"];if(!all.is_object()||!all.contains("observers")||!all["observers"].is_object())throw std::invalid_argument("Invalid intelligence observers");
    const auto& ps=object(world,"provinces");const auto& countries=object(world,"countries");
    for(auto it=all["observers"].begin();it!=all["observers"].end();++it) {
        if(!countries.contains(it.key())||!it.value().is_object())throw std::invalid_argument("Unknown saved observer");const auto& s=it.value();
        if(!s.contains("initialized")||!s["initialized"].is_boolean())throw std::invalid_argument("Invalid intelligence initialization");
        for(const auto& field:{"known","visible"}) {
            if(!s.contains(field)||!s[field].is_array())throw std::invalid_argument("Invalid saved visibility list");std::set<std::string> seen;
            for(const auto& id:s[field])if(!id.is_string()||!ps.contains(str(id))||!seen.insert(str(id)).second)throw std::invalid_argument("Unknown or duplicated explored province");
        }
        auto known=strings(s["known"]);for(const auto& id:s["visible"])if(!known.count(str(id)))throw std::invalid_argument("Visible province is not explored");
        for(const auto& field:{"seen_owners","seen_controllers"}) {
            if(!s.contains(field)||!s[field].is_object())throw std::invalid_argument("Invalid remembered politics");
            for(auto p=s[field].begin();p!=s[field].end();++p)
                if(!known.count(p.key())||!p.value().is_string()||(str(p.value())!="Neutral"&&!countries.contains(str(p.value()))))throw std::invalid_argument("Invalid remembered country");
        }
        if(s["seen_owners"].size()!=s["seen_controllers"].size())throw std::invalid_argument("Incomplete remembered politics");
        for(auto p=s["seen_owners"].begin();p!=s["seen_owners"].end();++p)if(!s["seen_controllers"].contains(p.key()))throw std::invalid_argument("Remembered politics keys disagree");
    }
}

inline json intelligence_map_diagnostics(const json& world) {
    using namespace intelligence_detail;json issues=json::array();std::set<std::string> regions;
    for(auto it=object(world,"provinces").begin();it!=object(world,"provinces").end();++it) {
        auto region=str(it.value(),"region","");if(!region.empty())regions.insert(region);
        if(!flag(it.value(),"water")&&region.empty())issues.push_back("Land province lacks a region: "+it.key());
    }
    for(auto it=object(world,"initial_visibility").begin();it!=object(world,"initial_visibility").end();++it) {
        if(!regions.count(it.key()))issues.push_back("Initial region key has no assigned provinces: "+it.key());
        if(it.value().is_array())for(const auto& r:it.value())if(!regions.count(str(r)))issues.push_back("Reveal target has no assigned provinces: "+str(r));
    }
    for(auto it=object(world,"initial_known_water").begin();it!=object(world,"initial_known_water").end();++it)if(it.value().is_array())for(const auto& id:it.value())
        if(!object(world,"provinces").contains(str(id))||ocean(object(object(world,"provinces"),str(id))))issues.push_back("Invalid charted sea location: "+str(id));
    return issues;
}
} // namespace wc
