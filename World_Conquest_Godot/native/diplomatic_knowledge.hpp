#pragma once
#include <nlohmann/json.hpp>
#include <algorithm>
#include <string>
#include "province_index.hpp"
namespace wc {
// Only borrow complete indexes while ownership is stable. Chart discovery,
// alliances and other changes are read live. Nested campaigns and worker
// threads cannot see a different world's province list.
class ContactScope {
    const nlohmann::json& world_;
    const Holdings& owners_;
    const ContactScope* previous_;
    static inline thread_local const ContactScope* current_=nullptr;
public:
    ContactScope(const nlohmann::json& w,const Holdings& owners)
        :world_(w),owners_(owners),previous_(current_){current_=this;}
    ContactScope(const ContactScope&)=delete;
    ContactScope& operator=(const ContactScope&)=delete;
    ~ContactScope(){current_=previous_;}
    static const ProvinceIds* owned(const nlohmann::json& w,const std::string& tag){
        if(!current_ || &current_->world_!=&w)return nullptr;
        static const ProvinceIds empty;
        const auto& groups=current_->owners_;
        const auto it=groups.find(tag);
        return it==groups.end()?&empty:&it->second;
    }
};
// Below military/intelligence in the include graph: shared by AI and commands.
// A missing AI observer is not omniscience. Initial charts plus present borders
// suffice until that observer has a persisted exploration record.
inline bool diplomatic_knows(const nlohmann::json& w,const std::string& a,const std::string& b) {
 using J=nlohmann::json;static const J empty=J::object();
 auto obj=[&](const J& o,const std::string& k)->const J&{auto i=o.find(k);return i!=o.end()&&i->is_object()?*i:empty;};
 auto text=[](const J& o,const char* k){auto i=o.find(k);return i!=o.end()&&i->is_string()?i->get<std::string>():std::string{};};
 const auto& countries=obj(w,"countries");if(!countries.contains(a)||!countries.contains(b)||b=="Neutral")return false;if(a==b)return true;
 const auto& ps=obj(w,"provinces");const auto& chart=obj(obj(obj(w,"intelligence"),"observers"),a);
 const auto& shared=obj(w,"starting_chart_groups");const auto& charts=obj(w,"starting_shared_charts");
 const auto group=shared.find(a);const J* starting=nullptr;
 if(group!=shared.end()&&group->is_string()){auto i=charts.find(group->get<std::string>());if(i!=charts.end()&&i->is_array())starting=&*i;}
 const auto known=chart.find("known");
 auto includes=[](const J& ids,const std::string& id){return ids.is_array()&&std::binary_search(ids.begin(),ids.end(),J(id));};
 const bool initialized=chart.value("initialized",false);
 std::string home;const auto cap=ps.find(text(countries.at(a),"capital"));if(cap!=ps.end())home=text(*cap,"region");
 const auto& links=obj(w,"initial_visibility");
 auto contact=[&](const std::string& province_id,const J& province){
  if(known!=chart.end()&&includes(*known,province_id))return true;
  if(!initialized){
   if(!w.value("terra_incognita",false))return true;
   if(starting&&includes(*starting,province_id))return true;
   const auto region=text(province,"region");if(!home.empty()&&region==home)return true;
   const auto l=links.find(home);if(l!=links.end()&&l->is_array()&&std::find(l->begin(),l->end(),J(region))!=l->end())return true;
  }
  // New territorial contact must work for AI too, without a full observer
  // refresh for every candidate. These are one-hop neighbours, not flood fill.
  const auto ns=province.find("neighbors");if(ns!=province.end()&&ns->is_array())for(const auto& id:*ns)if(id.is_string()){
   const auto p=ps.find(id.get<std::string>());if(p!=ps.end()&&text(*p,"owner")==a)return true;
  }
  return false;
 };
 if(const auto ids=ContactScope::owned(w,b)){
  for(const auto& id:*ids)if(contact(id,ps.at(id)))return true;
 }else{
  for(const auto& [id,p]:ps.items())if(province_owner(p)==b && contact(id,p))return true;
 }
 return false;
}
// A declaration gives its participants an actual charted seat of contact.
inline void diplomatic_encounter(nlohmann::json& w,const std::string& a,const std::string& b) {
 const auto& c=w.at("countries").at(b);const auto cap=c.value("capital",std::string{});
 if(cap.empty()||!w.at("provinces").contains(cap))return;
 auto& chart=w["intelligence"]["observers"][a];if(!chart.is_object())chart=nlohmann::json::object();
 if(!chart.contains("initialized"))chart["initialized"]=false;
 if(!chart.contains("visible"))chart["visible"]=nlohmann::json::array();
 if(!chart.contains("seen_owners"))chart["seen_owners"]=nlohmann::json::object();
 if(!chart.contains("seen_controllers"))chart["seen_controllers"]=nlohmann::json::object();
 auto& known=chart["known"];if(!known.is_array())known=nlohmann::json::array();
 const auto& province=w.at("provinces").at(cap);
 chart["seen_owners"][cap]=province.value("owner",std::string("Neutral"));
 chart["seen_controllers"][cap]=province.value("controller",province.value("owner",std::string("Neutral")));
 if(std::find(known.begin(),known.end(),cap)==known.end()){known.push_back(cap);std::sort(known.begin(),known.end());chart["revision"]=chart.value("revision",0)+1;}
}
inline constexpr const char* unknown_diplomatic_target="Discover at least one province of this nation first.";
} // namespace wc
