#pragma once
#include "intelligence.hpp"

#include "ming.hpp"
namespace wc {
// Called once from NEW campaign initialization, never load or daily updates.
// Share charts, not current sight. Owned/allied FOW continues independently.
inline void starting_institution_charts(json& w) {
 using namespace intelligence_detail;std::set<std::string> members,known,regions;
 for(const auto& [tag,c]:object(w,"countries").items())
  if(jp_service::court_member(w,tag)||ming::member(c))members.insert(tag);
 for(const auto& tag:members){const auto home=str(object(object(w,"provinces"),capital(w,tag)),"region","");if(!home.empty())regions.insert(home);for(const auto& r:array(object(w,"initial_visibility"),home))regions.insert(str(r));}
 const std::set<std::string> korea={"Chungcheong","Gangwon","Gyeonggi","Gyeongsang","Hamgyeong","Hwanghae","Jeolla","Pyeongan","Korea"};
 regions.insert(korea.begin(),korea.end());
 const auto& ps=object(w,"provinces");
 for(const auto& [id,p]:ps.items()){
  if(!ocean(p)&&regions.count(str(p,"region","")))known.insert(id);
  if(members.count(owner(p))){known.insert(id);for(const auto& n:array(p,"neighbors"))if(n.is_string()&&ps.contains(str(n)))known.insert(str(n));}
 }
 for(const auto& tag:members){const auto home=str(object(ps,capital(w,tag)),"region","");for(const auto& id:array(object(w,"initial_known_water"),home))if(id.is_string()&&ps.contains(str(id))&&!ocean(ps.at(str(id))))known.insert(str(id));w["starting_chart_groups"][tag]="east_asian_courts";}
 w["starting_shared_charts"]["east_asian_courts"]=values(known);
}
} // namespace wc
