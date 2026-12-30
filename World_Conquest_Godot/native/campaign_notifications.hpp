#pragma once
#include <nlohmann/json.hpp>
namespace wc::campaign_notifications {
using json=nlohmann::json;
// Routine diplomacy is an inbox item, not an automatic stop of the simulation.
// Wars, surrenders, historical events and actual choices remain interrupting.
inline void collect(json& w){
 auto& events=w["events"];if(!events.contains("diplomatic_inbox"))events["diplomatic_inbox"]=json::array();auto& inbox=events["diplomatic_inbox"];
 if(!inbox.is_array()||inbox.size()>64)throw std::invalid_argument("Invalid diplomatic inbox.");
 auto& pending=events["pending"];for(auto it=pending.begin();it!=pending.end();){if(it->value("type",std::string{})!="ai_diplomacy"){++it;continue;}
 bool duplicate=false;for(const auto& item:inbox)if(item.value("sender",std::string{})==it->value("sender",std::string{})&&item.value("action",std::string{})==it->value("action",std::string{}))duplicate=true;
 if(!duplicate&&inbox.size()<64)inbox.push_back(*it);it=pending.erase(it);}
}
inline json open(json& w){auto& events=w["events"];auto& inbox=events["diplomatic_inbox"];if(!events["pending"].empty())return {{"ok",false},{"message","Resolve the current event first."}};if(!inbox.is_array()||inbox.empty())return {{"ok",false},{"message","No diplomatic messages."}};events["pending"].push_back(inbox[0]);inbox.erase(inbox.begin());return {{"ok",true},{"message","Diplomatic message opened."}};}
}
