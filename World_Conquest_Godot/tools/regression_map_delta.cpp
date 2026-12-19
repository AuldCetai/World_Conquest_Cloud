#include "../native/map_transport.hpp"
#include <iostream>
#include <stdexcept>

using json=nlohmann::json;
static void check(bool ok,const char* why){if(!ok)throw std::runtime_error(why);}

int main() try {
    wc::MapTransport transport;
    json request={{"compact_snapshot",true},{"map_base",0},{"map_delta",true}};
    json reply={{"ok",true},{"visibility",{{"A",1},{"D",2}}}};
    json prior;
    auto send=[&]{
        auto wire=json::parse(transport.encode(reply,request));
        auto view=wire;
        if(wire.contains("reuse_map")||wire.contains("map_delta"))
            check(wire.at("map_base")==request.at("map_base"),"Wrong acknowledged base");
        if(wire.contains("reuse_map"))for(const auto& item:wire.at("reuse_map")){
            const auto key=item.get<std::string>();
            check(!view.contains(key),"Reused layer sent twice");
            view[key]=prior.at(key);
        }
        if(wire.contains("map_delta"))for(auto& [key,changes]:wire.at("map_delta").items()){
            check(!view.contains(key)&&!changes.empty()&&changes.size()<=64,"Bad patch");
            view[key]=prior.at(key);
            for(auto& [id,value]:changes.items()){
                if(value.is_null())view[key].erase(id);
                else view[key][id]=value;
            }
        }
        for(auto key:{"map_delta","reuse_map","map_base","map_frame"})view.erase(key);
        check(view==reply,"Reconstructed response differs from filtered snapshot");
        request["map_base"]=wire.at("map_frame");
        prior=std::move(view);
        return wire;
    };
    check(send().contains("visibility"),"First response must be full");
    reply["visibility"]={{"A",2},{"B",0}};
    auto delta=send();
    check(delta.at("map_delta").at("visibility").at("D").is_null()&&!delta.contains("reuse_map"),"Delta-only deletion");
    check(send().contains("reuse_map"),"Patch did not refresh the base");
    reply["settlement_buildings"]={{"A",{{"Mine",2},{"Farm",4}}},{"B",{{"Mine",1}}}};
    reply["territory_owner"]={{"A","JMNG"}};
    reply["territory_controller"]={{"A","JMNG"}};
    for(auto key:{"mine_limits","road_upgrades","settlement_development"})reply[key]={{"A",1}};
    send();
    reply["settlement_buildings"]={{"A",{{"Farm",3}}}};
    reply["territory_owner"]["A"]="JASH";
    reply["territory_controller"]["A"]="JASH";
    for(auto key:{"mine_limits","road_upgrades","settlement_development"})reply[key]=json::object();
    auto mixed=send();
    check(mixed.at("map_delta").size()==6&&mixed.at("reuse_map").size()==1,"Mixed layers");
    for(int i=0;i<64;i++)reply["visibility"][std::to_string(i)]=1;
    check(send().at("map_delta").at("visibility").size()==64,"64 changes should fit");
    for(int i=0;i<64;i++)reply["visibility"][std::to_string(i)]=2;
    reply["visibility"]["A"]=0;
    check(send().contains("visibility"),"65 changed values must rebase");
    reply["visibility"]=json::object();
    check(send().contains("visibility"),"Large clear must rebase");
    reply["road_upgrades"]["A"]=nullptr;
    check(send().contains("road_upgrades"),"Literal null sent as deletion");
    reply.erase("territory_owner");
    send();
    reply["territory_owner"]={{"A","JASH"}};
    check(send().contains("territory_owner"),"Absent layer reused");
    request.erase("map_delta");
    reply["visibility"]["C"]=2;
    check(send().contains("visibility"),"Legacy client received a patch");
    request["map_delta"]=true;
    request["map_base"]=1;
    check(!send().contains("map_base"),"Stale base");
    transport.reset();
    check(!send().contains("map_base"),"Reset retained layers");
    reply["map_markers"]=json::array({{{"province","A"},{"kind","fort"}}});
    request={{"prime_map",true}};
    auto initial=send();
    check(initial.contains("visibility") && initial.contains("map_markers"),"Priming must publish a full map");
    request.erase("prime_map");
    request["compact_snapshot"]=true;
    request["map_delta"]=true;
    auto first=send();
    check(!first.contains("visibility") && !first.contains("map_markers"),"First advance duplicated the initial map");
    reply["weather_codes"]="1-2";
    check(send().contains("weather_codes"),"Initial weather missing");
    check(!send().contains("weather_codes"),"Repeated weather not reused");
    reply["weather_codes"]="132";
    check(send().contains("weather_codes"),"Changed weather not sent");
    reply["map_overlay"]={{"mode","Development"},{"colors",{{"A","#000000"}}}};
    check(send().contains("map_overlay"),"First thematic layer missing");
    check(!send().contains("map_overlay"),"Same thematic layer resent");
    reply["map_overlay"]["colors"]["A"]="#ffffff";
    check(send().contains("map_overlay"),"Changed color must be sent");
    reply["map_overlay"]["mode"]="Unrest";
    check(send().contains("map_overlay"),"Mode change with identical colors skipped");
    request.erase("map_delta");
    check(send().contains("map_overlay"),"Older clients need the overlay");
    request["map_delta"]=true;
    reply.erase("map_overlay");
    send();
    reply["map_overlay"]={{"mode","Unrest"},{"colors",{{"A","#ffffff"}}}};
    check(send().contains("map_overlay"),"Reused inactive thematic layer");
    reply["map_markers"]=json::array();
    check(send().at("map_markers").empty(),"Cleared tactical markers must be sent");
    request["prime_map"]=true;
    check(!send().contains("map_base"),"Priming reused old layers");
    check(json::parse(transport.encode(reply,json::object()))==reply,"Legacy snapshot changed");
    std::cout<<"PASS map delta reconstruction, priming, limits and compatibility\n";
} catch(const std::exception& e){std::cerr<<e.what()<<'\n';return 1;}
