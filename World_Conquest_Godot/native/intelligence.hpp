#pragma once
// Native v235 core/intelligence.py + the presentation portion of ensure_intelligence.
// Province.continent distinguishes chartable "Sea Zone" from true "Ocean";
// terrain alone cannot: the authored Japan map calls both water terrains Ocean.
// Persist world.intelligence in saves; update after loading and after mutations.
#include "economy.hpp"
#include "military.hpp"
#include "sim_jobs.hpp"
#include <algorithm>
#include <limits>
#include <map>
#include <set>
#include <stdexcept>
#include <string>
#include <unordered_set>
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
    std::set<std::string> result;
    if(values.is_array())for(const auto& v:values)if(v.is_string())
        result.emplace_hint(result.end(),v.get_ref<const std::string&>());
    return result;
}
// Merge dense ordered objects without a tree search per key. Small observers
// still use direct lookups. Calls within one scan use increasing province IDs.
struct ProvinceCursor {
    const json::object_t& entries;
    json::object_t::const_iterator pos;
    const bool sparse;
    ProvinceCursor(const json& object,std::size_t visits) :
        entries(object.get_ref<const json::object_t&>()),pos(entries.begin()),
        sparse(visits<entries.size()/8) {}
    const json* next(const std::string& id) {
        if(sparse)pos=entries.find(id);
        else while(pos!=entries.end() && pos->first<id)++pos;
        if(pos==entries.end() || pos->first!=id)return nullptr;
        const auto* value=&pos->second;
        ++pos;
        return value;
    }
};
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
// Exact day-to-day inputs to the one-hop sight calculation on fixed maps.
// The observer's source locations, controller relationships and the legal
// owner of every province must all agree. Never keep pointers into a save.
class SightInputs {
    struct Territory {
        std::string owner,controller;
        bool shares=false;
    };
    std::vector<Territory> borders;
    std::set<std::string> armies;
public:
    void clear(){borders.clear();armies.clear();}
    bool unchanged(const json& world){
        const auto& ps=world.at("provinces");
        const auto& tag=world.at("player_tag").get_ref<const std::string&>();
        const auto contracts=subjects(world);
        std::map<std::string_view,bool> sources;
        auto shares=[&](const std::string& controller){
            auto [entry,added]=sources.try_emplace(controller,false);
            if(added)entry->second=related(world,controller,tag,contracts);
            return entry->second;
        };
        bool same=borders.size()==ps.size()&&!borders.empty();
        borders.resize(ps.size());
        size_t i=0;
        for(const auto& p:ps){
            const auto& legal=owner(p);
            const auto it=p.find("controller");
            const auto& host=it!=p.end() && it->is_string()?it->get_ref<const std::string&>():legal;
            const bool grants=shares(host);
            auto& prev=borders[i++];
            if(prev.owner!=legal || prev.controller!=host || prev.shares!=grants){
                same=false;
                prev={legal,host,grants};
            }
        }
        std::set<std::string> now;
        for(const auto& a:object(object(world,"military"),"armies"))
            if(live(a)&&shares(owner(a)))now.insert(location(a));
        same=same && armies==now;
        armies.swap(now);
        return same;
    }
};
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
inline json intelligence_update(json& world,const std::string& observer="",bool fixed_topology_tick=false) {
    using namespace intelligence_detail;
    const auto tag=intelligence_detail::observer(world,observer);
    if(tag.empty()||!object(world,"countries").contains(tag))throw std::invalid_argument("Unknown intelligence observer");
    if(!world.contains("intelligence")||!world["intelligence"].is_object())world["intelligence"]=json::object();
    auto& all=world["intelligence"];all["schema"]=1;
    if(!all.contains("observers")||!all["observers"].is_object())all["observers"]=json::object();
    auto& s=all["observers"][tag];if(!s.is_object())s=json::object();
    const auto& ps=object(world,"provinces");
    const auto contracts=subjects(world);
    const auto& old=array(s,"visible");
    // Borrow IDs from the province records for this update only. Add every
    // source's one-hop neighbourhood; never expand a neighbour a second hop.
    // A dense frontier used to search the province tree for every road.
    std::unordered_set<std::string_view> sight;
    sight.reserve(old.size());
    auto illuminate = [&](const std::string& id,const json& p) {
        sight.insert(id);
        for(const auto& adjacent:array(p,"neighbors"))if(adjacent.is_string())
            sight.insert(adjacent.get_ref<const std::string&>());
    };
    std::map<std::string_view,bool> shares_sight;
    auto shares = [&](std::string_view controller) {
        auto [entry, added] = shares_sight.try_emplace(controller,false);
        if (added) entry->second = related(world,std::string(controller),tag,contracts);
        return entry->second;
    };
    for (auto it=ps.begin(); it!=ps.end(); ++it) {
        const auto control=state_finance::text_view(it.value(),"controller");
        if(shares(control.data()?control:std::string_view(owner(it.value()))))
            illuminate(it.key(),it.value());
    }
    for(const auto& a:object(object(world,"military"),"armies"))if(live(a)&&shares(owner(a))) {
        const auto p=ps.find(location(a));
        if(p!=ps.end())illuminate(p.key(),p.value());
    }
    // Only advance_day on a previously initialized Japanese map can opt in.
    // Loads, edits and commands still reconcile the full chart. Never skip
    // ownership changes inside an otherwise identical field of view.
    if(fixed_topology_tick && flag(s,"initialized") && num(s,"schema")==2 &&
       old.size()==sight.size() && s.contains("known") && s.at("known").is_array()) {
        const auto& owners=object(s,"seen_owners");
        const auto& controllers=object(s,"seen_controllers");
        ProvinceCursor provinces(ps,old.size()),owner_cursor(owners,old.size()),controller_cursor(controllers,old.size());
        const std::string* last=nullptr;
        bool unchanged=owners.size()==s.at("known").size() && controllers.size()==owners.size();
        for(const auto& record:old) {
            if(!unchanged || !record.is_string()) {unchanged=false;break;}
            const auto& id=record.get_ref<const std::string&>();
            if((last && *last>=id) || !sight.count(id)) {unchanged=false;break;}
            last=&id;
            const auto* p=provinces.next(id);
            if(!p) {unchanged=false;break;}
            const auto& legal=owner(*p);
            const auto* remembered=owner_cursor.next(id);
            const auto* control=controller_cursor.next(id);
            if(!remembered || !remembered->is_string() || remembered->get_ref<const std::string&>()!=legal ||
               !control || !control->is_string() ||
               control->get_ref<const std::string&>()!=state_finance::text_view(*p,"controller",legal)) {
                unchanged=false;
                break;
            }
        }
        if(unchanged) {
            all["active_observer"]=tag;
            return json::array();
        }
    }
    // Leave stale or malformed neighbour IDs out of the saved chart.
    std::set<std::string> visible,changed;
    for(auto it=ps.begin();it!=ps.end();++it)if(sight.count(it.key()))
        visible.emplace_hint(visible.end(),it.key());
    auto known=strings(array(s,"known")),before=known,old_visible=strings(old);
    const bool ti=terra_incognita(world);
    if(!flag(s,"initialized")) {
        const auto group=str(object(world,"starting_chart_groups"),tag,"");
        for(const auto& id:array(object(world,"starting_shared_charts"),group))if(id.is_string())known.insert(str(id));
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

namespace intelligence_detail {
// Presentation only: build this from an already visibility-filtered army. The
// current leg uses its persisted clock; future known legs use the actual military
// travel formula and remain an estimate (weather, orders and contact can change).
inline json travel_view(const json& world,const json& army) {
    const auto& movement=object(army,"movement");
    const auto status=str(army,"status","");
    const bool marching=status=="moving"||status=="returning";
    const bool paused=status=="engaged"||status=="sieging"||status=="blocked";
    if(movement.empty()||(!marching&&!paused)||flag(movement,"hide_route"))return json();
    const auto source=str(movement,"source","");
    const auto target=str(movement,"target","");
    const auto& provinces=object(world,"provinces");
    if(source.empty()||target.empty()||source==target||!provinces.contains(source)||!provinces.contains(target))return json();
    if(!movement.contains("departure_day")||!movement["departure_day"].is_number()||
       !movement.contains("arrival_day")||!movement["arrival_day"].is_number())return json();
    const int departure=static_cast<int>(num(movement,"departure_day"));
    const int arrival=static_cast<int>(num(movement,"arrival_day"));
    if(arrival<=departure)return json();
    const int today=military_detail::day(world);
    const int remaining=std::max(0,arrival-today);
    const double progress=status=="engaged"||status=="sieging"?1.:
        std::clamp(static_cast<double>(today-departure)/(arrival-departure),0.,1.);
    json route=json::array({source,target});
    const bool friendly=flag(army,"friendly");
    if(friendly)for(const auto& waypoint:array(movement,"route")){
        if(!waypoint.is_string()||!provinces.contains(str(waypoint)))break;
        if(route.back()!=waypoint)route.push_back(waypoint);
    }
    int total=remaining;
    if(friendly&&!paused)for(std::size_t i=2;i<route.size();++i){
        total+=military_detail::travel_days(world,army,route[i-1].get<std::string>(),route[i].get<std::string>());
    }
    return {{"source",source},{"target",target},{"destination",route.back()},{"route",route},
        {"progress",progress},{"leg_days_remaining",paused?json():json(remaining)},
        {"days_remaining",paused?json():json(total)},{"arrival_day",paused?json():json(arrival)},
        {"eta_day",paused?json():json(today+total)},{"eta_estimated",paused||route.size()>2||!friendly},
        {"returning",status=="returning"},{"route_cancelled",flag(movement,"route_cancelled")},
        {"paused",paused},{"expected_battle_target",""},{"battle_forecast","unknown"},
        {"expected_battle_days_remaining",nullptr},{"expected_battle_arrival_day",nullptr}};
}

template<class Visible>
inline void add_travel_views(const json& world,json& armies,const Visible& in_view) {
    struct Presence {
        const json* army;
        std::string province;
        int begins,ends;
        bool uncertain;
    };
    const int today=military_detail::day(world);
    constexpr int indefinite=std::numeric_limits<int>::max();
    std::vector<std::vector<Presence>> paths(armies.size());
    // Both positions and orders come only from the already-filtered views.
    // Unexposed enemy continuation is treated as unknown, never read from save.
    for(std::size_t index=0;index<armies.size();++index) {
        auto& army=armies[index];
        const auto travel=travel_view(world,army);
        if(!travel.is_null())army["travel"]=travel;
        const bool routed=military_detail::routed(army);
        if(travel.is_null()||flag(travel,"paused")) {
            if(!routed)paths[index].push_back({&army,str(army,"province",""),today,indefinite,
                flag(object(army,"movement"),"hide_route")});
            continue;
        }
        const auto& route=array(travel,"route");
        int arrival=std::max(today+1,static_cast<int>(num(travel,"arrival_day")));
        // Routed formations are excluded from source contact until rallying on
        // arrival. Ordinary/manual returning legs still fight at their source.
        if(!routed)paths[index].push_back({&army,route[0].get<std::string>(),today,arrival,false});
        for(std::size_t leg=1;leg<route.size();++leg) {
            int departure=indefinite;
            if(leg+1<route.size())departure=arrival+military_detail::travel_days(world,army,
                route[leg].get<std::string>(),route[leg+1].get<std::string>());
            // Physical presence remains at a leg's source until the next leg
            // lands, not merely until its dispatch. End is exclusive: all legs
            // land before daily combat, so equal-day opposite marches swap.
            paths[index].push_back({&army,route[leg].get<std::string>(),arrival,departure,false});
            arrival=departure;
        }
    }
    std::map<std::string,std::vector<const Presence*>> by_province;
    for(const auto& path:paths)for(const auto& presence:path) {
        if(in_view(presence.province))by_province[presence.province].push_back(&presence);
    }
    for(std::size_t index=0;index<armies.size();++index) {
        auto& army=armies[index];
        if(!army.contains("travel"))continue;
        auto& travel=army["travel"];
        if(flag(travel,"paused"))continue;
        const auto tag=owner(army);
        int contact_day=indefinite;
        std::string contact;
        bool uncertain=false;
        for(const auto& own_presence:paths[index]) {
            if(!in_view(own_presence.province)){uncertain=true;continue;}
            const auto found=by_province.find(own_presence.province);
            if(found==by_province.end())continue;
            for(const auto* other:found->second) {
                if(!military_detail::war(world,tag,owner(*other->army)))continue;
                const int overlap=std::max({today+1,own_presence.begins,other->begins});
                if(overlap>=std::min(own_presence.ends,other->ends))continue;
                if(other->uncertain){uncertain=true;continue;}
                if(overlap<contact_day){contact_day=overlap;contact=own_presence.province;}
            }
        }
        travel["battle_forecast"]=contact.empty()?(uncertain?"unknown":"none_visible"):"expected";
        if(contact.empty())continue;
        travel["expected_battle_target"]=contact;
        travel["expected_battle_arrival_day"]=contact_day;
        travel["expected_battle_days_remaining"]=contact_day-today;
        // Never invent a route-completion time after an earlier expected fight.
        if(contact!=str(travel,"destination","")) {
            travel["days_remaining"]=nullptr;
            travel["eta_day"]=nullptr;
            travel["eta_estimated"]=true;
        }
    }
}
} // namespace intelligence_detail

inline json intelligence_view(const json& world,const std::string& observer="",bool include_location_lists=true) {
    using namespace intelligence_detail;auto tag=intelligence_detail::observer(world,observer);const auto& s=state(world,tag);
    const auto contracts=subjects(world);
    const bool reveal=developer_reveal(world,tag);
    const auto& ps=object(world,"provinces");
    // A fully revealed map already has one sorted, authoritative list of IDs.
    // Avoid allocating two extra trees per snapshot, without making invalid
    // routes visible or granting any new intelligence to a fogged observer.
    const auto known=reveal?std::set<std::string>{}:strings(array(s,"known"));
    const auto visible=reveal?std::set<std::string>{}:strings(array(s,"visible"));
    const auto in_view=[&](const std::string& id){return reveal?ps.contains(id):visible.contains(id);};
    const auto explored=[&](const std::string& id){return reveal?ps.contains(id):known.contains(id);};
    json result={{"visibility",json::object()},{"territory_owner",json::object()},{"territory_controller",json::object()},
        {"settlement_buildings",json::object()},
        {"armies",json::array()},{"revision",num(s,"revision")}};
    if(include_location_lists){
        if(reveal){
            auto& ids=result["known"]=json::array();
            ids.get_ref<json::array_t&>().reserve(ps.size());
            for(const auto& item:ps.items())ids.push_back(item.key());
            result["visible"]=ids;
        }else{result["known"]=values(known);result["visible"]=values(visible);}
    }
    const bool render_japanese_settlements = str(world,"id","") == "japan_1400";
    if (render_japanese_settlements) {
        auto& construction=result["building_projects"]=json::object();
        for(const auto& [id,jobs]:object(world,"building_projects").items()){
            const auto& p=object(object(world,"provinces"),id);
            if(!in_view(id)||owner(p)!=tag)continue;
            for(const auto& [name,job]:jobs.items()){
                if(str(job,"owner","")!=tag)continue;
                construction[id][name]={{"days",num(job,"days")},{"progress",num(job,"progress")},
                                        {"paused",!economy_detail::controlled(p)}};
            }
        }
        result["settlement_development"] = json::object();
        result["mine_limits"] = json::object();
        result["road_upgrades"] = json::object();
        result["road_voids"] = json::object();
        result["ming_wall_ratings"] = json::object();
        result["settlement_layout_seed"] = world.value("settlement_layout_seed", 0u);
    }
    const auto& seen_owners=object(s,"seen_owners");
    const auto& seen_controllers=object(s,"seen_controllers");
    // Hold stable references for the duration of this read-only snapshot.
    // Each tile seeks once, then walks its sorted visibility and memory ranges.
    struct ViewRow {
        const json::object_t::value_type* source;
        const std::string* owner=nullptr;
        const std::string* controller=nullptr;
        int visibility=0,road=0,mines=0,development=0,wall=-1;
        bool inhabited=false,road_void=false;
        json buildings;
    };
    std::vector<ViewRow> rows;
    rows.reserve(ps.size());
    for(const auto& item:ps.get_ref<const json::object_t&>())rows.push_back({&item});
    std::string weather_codes(render_japanese_settlements?rows.size():0,'-');
    sim_jobs::parallel_for(rows.size(),96,[&](std::size_t begin,std::size_t end){
        const auto& first=rows[begin].source->first;
        auto sight=visible.lower_bound(first),chart=known.lower_bound(first);
        ProvinceCursor owner_cursor(seen_owners,ps.size()),controller_cursor(seen_controllers,ps.size());
        if(!reveal){
            owner_cursor.pos=owner_cursor.entries.lower_bound(first);
            controller_cursor.pos=controller_cursor.entries.lower_bound(first);
        }
        for(auto i=begin;i<end;++i){
            auto& row=rows[i];
            const auto& [id,p]=*row.source;
            while(sight!=visible.end() && *sight<id)++sight;
            while(chart!=known.end() && *chart<id)++chart;
            const bool in_sight=reveal || (sight!=visible.end() && *sight==id);
            row.visibility=in_sight?2:chart!=known.end() && *chart==id?1:0;
            // Keep the live fallback for unknown territory. Visibility 0 hides
            // that colour, and inspection still checks exploration separately.
            const auto* remembered=reveal?nullptr:owner_cursor.next(id);
            const auto* controller=reveal?nullptr:controller_cursor.next(id);
            row.owner=remembered && remembered->is_string()?&remembered->get_ref<const std::string&>():&owner(p);
            if(controller && controller->is_string())row.controller=&controller->get_ref<const std::string&>();
            else {
                const auto live=p.find("controller");
                row.controller=live!=p.end() && live->is_string()?&live->get_ref<const std::string&>():&owner(p);
            }
            if(!in_sight && row.controller && *row.controller==tag)row.controller=row.owner;
            // Never disclose current weather or buildings through the fog.
            if(!in_sight)continue;
            if(render_japanese_settlements){
                const int index=static_cast<int>(num(p,"weather_index",-1));
                if(index>=0 && index<8)weather_codes[i]=static_cast<char>('0'+index);
            }
            if(!flag(p,"habitable"))continue;
            row.inhabited=true;
            if(render_japanese_settlements){
                row.road_void=*row.owner!="Neutral" && num(p,"urban")+num(p,"rural")<=0.;
                row.road=japan_roads::level(p);
                row.mines=japan_land_site(p,id).mines;
                if(p.contains("ming_wall"))row.wall=military_detail::ming_wall_post(world,p);
                const auto& dev=object(p,"development");
                row.development=static_cast<int>(num(dev,"Agriculture")+num(dev,"Commerce")+num(dev,"Infrastructure"));
            }
            if(flag(p,"water"))continue;
            for(const auto& [name,level]:object(p,"buildings").items()){
                if(level.is_number_integer() && level.get<std::int64_t>()>0)
                    row.buildings[name]=level;
            }
            if(render_japanese_settlements && row.buildings.contains("Artificial Island") && dutch::founded(p))
                row.buildings["Dutch Settlement"]=dutch::tier(p);
        }
    });
    // One writer per independent output tree. Ordered hints avoid costly
    // per-node lookups and merging or copying partial JSON maps.
    auto& visibility=result["visibility"].get_ref<json::object_t&>();
    auto& owners=result["territory_owner"].get_ref<json::object_t&>();
    auto& controllers=result["territory_controller"].get_ref<json::object_t&>();
    auto& settlements=result["settlement_buildings"].get_ref<json::object_t&>();
    auto* development_view=render_japanese_settlements?&result["settlement_development"].get_ref<json::object_t&>():nullptr;
    auto* mines=render_japanese_settlements?&result["mine_limits"].get_ref<json::object_t&>():nullptr;
    auto* roads=render_japanese_settlements?&result["road_upgrades"].get_ref<json::object_t&>():nullptr;
    auto* voids=render_japanese_settlements?&result["road_voids"].get_ref<json::object_t&>():nullptr;
    auto* walls=render_japanese_settlements?&result["ming_wall_ratings"].get_ref<json::object_t&>():nullptr;
    sim_jobs::parallel_for(render_japanese_settlements?7:4,1,[&](std::size_t begin,std::size_t end){
        for(auto layer=begin;layer<end;++layer)switch(layer){
            case 0: for(const auto& r:rows)owners.emplace_hint(owners.end(),r.source->first,*r.owner);break;
            case 1: for(const auto& r:rows)controllers.emplace_hint(controllers.end(),r.source->first,*r.controller);break;
            case 2: for(const auto& r:rows)visibility.emplace_hint(visibility.end(),r.source->first,r.visibility);break;
            case 3: for(auto& r:rows)if(!r.buildings.empty())settlements.emplace_hint(settlements.end(),r.source->first,std::move(r.buildings));break;
            case 4: for(const auto& r:rows)if(r.inhabited)development_view->emplace_hint(development_view->end(),r.source->first,r.development);break;
            case 5: for(const auto& r:rows)if(r.mines>0)mines->emplace_hint(mines->end(),r.source->first,r.mines);break;
            case 6: for(const auto& r:rows){
                if(r.road)roads->emplace_hint(roads->end(),r.source->first,r.road);
                if(r.road_void)voids->emplace_hint(voids->end(),r.source->first,true);
                if(r.wall>=0)walls->emplace_hint(walls->end(),r.source->first,r.wall);
            }break;
        }
    });
    if(render_japanese_settlements)result["weather_codes"]=std::move(weather_codes);
    military_detail::SupplyAtlas supply;
    const auto& armies=object(object(world,"military"),"armies");
    for(auto it=armies.begin();it!=armies.end();++it) {
        const auto& a=it.value();if(!live(a))continue;
        auto physical=location(a);
        const bool friendly=related(world,owner(a),tag,contracts);
        if(!friendly&&!in_view(physical))continue;
        auto view=a;view["id"]=it.key();view["province"]=physical;view.erase("travel");
        view.erase("reinforce_retry_day");
        view.erase("replacement_credit");
        if(render_japanese_settlements && owner(a)==tag)view["supply_line"]=supply.line(world,tag,physical).view();
        else view.erase("request_replacements");
        if(owner(a)==tag){view["replacement_home"]=military_detail::replacement_home(world,a);view["peasant_missing"]=military_detail::japan_missing(a);}
        if(owner(a)!=tag)view.erase("reinforce_army");
        const auto& movement=object(a,"movement");
        view["friendly"]=friendly;view["hostile"]=military_detail::war(world,owner(a),tag);view["known_strength"]=friendly||(tag==str(world,"player_tag","")&&flag(object(world,"developer"),"reveal_information"));
        const auto& commander=object(object(object(world,"nation"),"leaders"),str(a,"general_id",""));
        const auto& commander_person=object(object(object(world,"people"),"records"),str(commander,"person_id",""));
        const int command_skill=std::clamp(int(num(object(commander_person,"skills"),"military")),0,6);
        view["general_stars"]=(!commander.empty()&&!flag(commander,"retired")&&flag(commander_person,"alive",false))?(command_skill+1)/2:0;
        if(view["known_strength"].get<bool>())view["morale"]=military_detail::morale(a);
        if(render_japanese_settlements&&view["known_strength"].get<bool>()&&a.contains("general_id")){
            const auto& leader=object(object(object(world,"nation"),"leaders"),str(a,"general_id",""));
            if(leader.contains("jp_command"))view["jp_command"]=leader.at("jp_command");
        }
        if(!view["known_strength"].get<bool>()) {
            for(const auto key:{"men","regiments","morale","fortitude","leader_skills","general_id","composition","label"})view.erase(key);
        }
        auto status=str(a,"status","");view["moving"]=status=="moving"||status=="returning";
        if(!movement.empty()) {
            auto& m=view["movement"];auto source=str(m,"source",physical),target=str(m,"target",physical);
            json route=json::array();
            if(friendly) {
                for(const auto& id:array(m,"route")){if(!id.is_string()||!explored(str(id)))break;route.push_back(id);}
                m["route"]=route;view["route"]=route;view["target"]=target;
                if(!route.empty())m["destination"]=route.back();else m["destination"]=target;
            }else {
                m.erase("destination");m.erase("waypoints");view.erase("destination");view.erase("waypoints");
                if(!in_view(source)) {
                    view.erase("movement");view["moving"]=false;view.erase("target");view.erase("route");
                }else {
                    if(!in_view(target)) {
                        m.erase("crossing");m.erase("crossing_delay");
                        target=source;m["target"]=source;m["departure_day"]=static_cast<int>(num(world,"day"));m["arrival_day"]=static_cast<int>(num(world,"day"))+1;m["hide_route"]=true;
                    }
                    route.push_back(source);if(target!=source)route.push_back(target);
                    m["route"]=route;view["route"]=route;view["target"]=target;
                }
            }
        }
        result["armies"].push_back(std::move(view));
    }
    add_travel_views(world,result["armies"],in_view);
    if(render_japanese_settlements)result["historic_lanes"]=historic_trade::visible_lanes(world,in_view);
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
