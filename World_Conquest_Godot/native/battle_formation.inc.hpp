// Included inside wc::military_detail after shared movement/casualty helpers.
// Slot refs use stable regiment IDs, never pointers or mutable array offsets.
inline bool routed(const json& a){return a.contains("routed_from")&&a.contains("movement");}
inline bool battle_ready(const json& r){return number(r,"men")>0&&real(r,"morale",1.)>.000001;}
struct BattleUnit {std::string army;std::size_t index;};
inline std::map<std::string,BattleUnit> battle_index(const json& w,const json& b){
    std::map<std::string,BattleUnit> out;const auto& armies=object(object(w,"military"),"armies");
    for(const auto& key:array(b,"participants"))if(key.is_string()&&armies.contains(key.get<std::string>())){
        const auto id=key.get<std::string>();const auto& a=armies.at(id);
        for(std::size_t n=0;n<array(a,"regiments").size();++n)out[str(a["regiments"][n],"regiment_id")]={id,n};
    }return out;
}
inline void validate_battle_formations(const json& w){
    for(const auto& b:object(object(w,"military"),"battles")){
        if(number(b,"formation_version")!=2||str(b,"status")=="resolved")continue;
        if(!b.contains("sides")||!b["sides"].is_array()||!b.contains("participants")||!b["participants"].is_array())throw std::invalid_argument("Invalid saved battle deployment.");
        const bool phased=str(b,"combat_mode")=="japan_phases";
        if(phased){
            const int days=number(b,"combat_days");
            const int length=number(b,"phase_length"); // Existing three-day saves finish their old report, then use daily phases.
            if(days<1 || (length!=1&&length!=3) || number(b,"phase_day")!=(days-1)%length+1 ||
               str(b,"phase")!=(((days-1)/length)%2?"Shock":"Fire"))
                throw std::invalid_argument("Invalid Japanese combat phase.");
        }
        const auto index=battle_index(w,b);std::set<std::string> occupied;
        for(const auto& side:b["sides"]){
            if(phased && (number(side,"die",-1)<0 || number(side,"die")>9))
                throw std::invalid_argument("Invalid saved phase die.");
            for(const auto row:{"front","back","reserve","retreated"}){
                if(!side.contains(row)||!side[row].is_array()||((std::string(row)=="front"||std::string(row)=="back")&&(side[row].size()<9||side[row].size()>(phased?11:9))))throw std::invalid_argument("Invalid battlefield row width.");
                for(const auto& id:side[row])if(!id.is_null()){
                    if(!id.is_string())throw std::invalid_argument("Invalid battlefield regiment ID.");
                    if(std::string(row)!="retreated"&&(!index.count(id.get<std::string>())||!occupied.insert(id.get<std::string>()).second))throw std::invalid_argument("Unknown/duplicated battlefield slot.");
                }
            }
            for(const auto key:{"flank_fought","flank_collapsed"})if(!side.contains(key)||!side[key].is_array()||side[key].size()!=2||!side[key][0].is_boolean()||!side[key][1].is_boolean())throw std::invalid_argument("Invalid saved flank state.");
        }
    }
}
inline void battle_fill(json& w,json& b){
    const auto index=battle_index(w,b);auto& armies=w["military"]["armies"];
    auto ready=[&](const std::string& id){auto it=index.find(id);return it!=index.end()&&live(armies[it->second.army])&&!routed(armies[it->second.army])&&battle_ready(armies[it->second.army]["regiments"][it->second.index]);};
    for(auto& side:b["sides"]){
        for(const auto row:{"front","back"})for(auto& cell:side[row])if(cell.is_string()&&!ready(cell.get<std::string>())){
            const auto id=cell.get<std::string>();auto it=index.find(id);
            if(it!=index.end()&&number(armies[it->second.army]["regiments"][it->second.index],"men")>0)side["retreated"].push_back(id);
            const bool dead=it==index.end()||number(armies[it->second.army]["regiments"][it->second.index],"men")==0;
            if(std::string(row)=="front"&&dead){const auto column=static_cast<std::size_t>(&cell-&side[row][0]);if(side["back"][column].is_string()&&ready(side["back"][column].get<std::string>())){cell=side["back"][column];side["back"][column]=nullptr;continue;}}
            cell=nullptr;
        }
        json reserve=json::array();for(const auto& id:side["reserve"])if(ready(id.get<std::string>()))reserve.push_back(id);else if(index.count(id.get<std::string>())&&number(armies[index.at(id.get<std::string>()).army]["regiments"][index.at(id.get<std::string>()).index],"men")>0)side["retreated"].push_back(id);side["reserve"]=reserve;
        // Cavalry prefers flanks; other front units prefer the five centre slots.
        for(const auto& id:reserve){const auto& unit=index.at(id.get<std::string>());const auto type=str(armies[unit.army]["regiments"][unit.index],"unit");
            const std::string row=japan_units::battery(type)?"back":"front";const std::vector<int> order=japan_units::mounted(type)?std::vector<int>{0,8,1,7,4,3,5,2,6}:std::vector<int>{4,3,5,2,6,1,7,0,8};
            for(int col:order)if(side[row][col].is_null()){side[row][col]=id;for(auto it=side["reserve"].begin();it!=side["reserve"].end();++it)if(*it==id){side["reserve"].erase(it);break;}break;}
        }
    }
}
inline void battle_enroll(json& w,json& b,const std::vector<std::string>& keys,bool fill=true){
    auto& armies=w["military"]["armies"];
    for(const auto& key:keys){auto& a=armies[key];if(!live(a)||routed(a)||men(a)<=0)continue;const auto owner=str(a,"owner");bool hostile=false;for(const auto& other:keys)if(other!=key&&live(armies[other])&&!routed(armies[other])&&war(w,owner,str(armies[other],"owner")))hostile=true;if(!hostile)continue;
        if(std::find(b["participants"].begin(),b["participants"].end(),key)!=b["participants"].end())continue;
        int side_id=-1;for(int n=0;n<static_cast<int>(b["sides"].size());++n){bool enemy=false;for(const auto& tag:b["sides"][n]["tags"])if(war(w,owner,tag.get<std::string>()))enemy=true;if(!enemy){side_id=n;break;}}
        if(side_id<0){side_id=static_cast<int>(b["sides"].size());auto skills=object(a,"leader_skills");b["sides"].push_back({{"tags",json::array()},{"founder",key},{"general",str(a,"general_id")},{"skills",skills},{"stratagem_pool",a.value("stratagem_pool",json::array())},{"front",json::array({nullptr,nullptr,nullptr,nullptr,nullptr,nullptr,nullptr,nullptr,nullptr})},{"back",json::array({nullptr,nullptr,nullptr,nullptr,nullptr,nullptr,nullptr,nullptr,nullptr})},{"reserve",json::array()},{"retreated",json::array()},{"flank_fought",json::array({false,false})},{"flank_collapsed",json::array({false,false})}});}
        auto& side=b["sides"][side_id];if(std::find(side["tags"].begin(),side["tags"].end(),owner)==side["tags"].end())side["tags"].push_back(owner);
        b["participants"].push_back(key);b["initial_men"][key]=men(a);
        for(const auto& r:a["regiments"])if(number(r,"men")>0){const auto id=str(r,"regiment_id");if(battle_ready(r))side["reserve"].push_back(id);else side["retreated"].push_back(id);}
    }if(fill)battle_fill(w,b);
}
inline int disband_trapped(json& w,json& a){
    const int current=men(a),returned=current/10;const auto tag=str(a,"owner");
    if(w["countries"].contains(tag)){
        w["countries"][tag]["manpower"]=number(w["countries"][tag],"manpower")+returned;
        w["countries"][tag]["military_losses"]=number(w["countries"][tag],"military_losses")+current-returned;
    }
    for(auto& r:a["regiments"]){r["men"]=0;r["morale"]=0.;}
    a.erase("movement");a.erase("routed_from");a.erase("request_replacements");a.erase("replacement_credit");
    a["disband_reason"]="unable_to_retreat";a["manpower_returned"]=returned;
    w["nation"]["assignments"].erase(str(a,"army_id"));update(a);return returned;
}
inline void battle_rout(json& w,json& b,const std::set<std::string>* present=nullptr){
    auto& armies=w["military"]["armies"];const auto& rules=object(w,"battle_rules");
    for(const auto& key:array(b,"participants")){if(present && !present->count(key.get<std::string>()))continue;
        auto& a=armies[key.get<std::string>()];if(!live(a)||routed(a)||men(a)<=0)continue;bool ready=false;for(const auto& r:a["regiments"])ready|=battle_ready(r);if(ready)continue;
        const auto tag=str(a,"owner");
        auto home=capital(w,tag);
        if(present && home==str(b,"province")){
            // A broken capital garrison should not restart the same fight the
            // next morning if there is another controlled province to rally in.
            const auto& provinces=object(w,"provinces");
            std::string refuge;
            for(const auto& neighbor:travel_neighbors(object(provinces,home))){
                if(!neighbor.is_string())continue;
                const auto id=neighbor.get<std::string>();
                const auto& site=object(provinces,id);
                if(str(site,"owner")==tag && controller(site)==tag && land(site)
                   && (refuge.empty() || id<refuge))refuge=id;
            }
            if(!refuge.empty())home=refuge;
        }
        auto reachable=[&](const std::string& id){return !id.empty()&&id!=str(b,"province")&&allowed(w,id,tag)&&!war(w,tag,controller(object(object(w,"provinces"),id)))&&!route(w,str(b,"province"),id,tag,true).empty();};
        if(!reachable(home)){
            home.clear();
            for(const auto& edge:travel_neighbors(object(object(w,"provinces"),str(b,"province"))))if(edge.is_string()&&reachable(edge.get<std::string>())){const auto id=edge.get<std::string>();if(home.empty()||id<home)home=id;}
        }
        const bool trapped=home.empty();
        const double pursuit=trapped ? men(a)-men(a)/10 : present ? men(a)*real(object(rules,"japan_phases"),"rout_loss",.04)
                                      : real(b["initial_men"],key.get<std::string>())*real(rules,"rout_loss",.1);
        int remaining=std::clamp(static_cast<int>(std::ceil(pursuit)),0,men(a)),lost=remaining;
        for(auto& r:a["regiments"]){int n=std::min(remaining,number(r,"men"));r["men"]=number(r,"men")-n;remaining-=n;}
        w["countries"][tag]["military_losses"]=number(w["countries"][tag],"military_losses")+lost;
        std::map<std::string,int> credit;for(const auto& other:array(b,"participants")){if(present && !present->count(other.get<std::string>()))continue;
            const auto enemy=str(armies[other.get<std::string>()],"owner");if(war(w,tag,enemy))credit[enemy]=1;}
        auto records=record_casualties(w,tag,credit,lost,static_cast<int>(credit.size()),present!=nullptr);
        if(!present)for(const auto& share:credit)add_battle_score(w,share.first,tag,lost/std::max(1,static_cast<int>(credit.size())));
        b["routs"].push_back({{"army",key},{"day",day(w)},{"loss",lost},{"wars",records}});update(a);if(!live(a))continue;
        if(trapped){const int returned=men(a);w["countries"][tag]["manpower"]=number(w["countries"][tag],"manpower")+returned;for(auto& r:a["regiments"])r["men"]=0;a["manpower_returned"]=returned;a["disband_reason"]="unable_to_retreat";w["nation"]["assignments"].erase(key.get<std::string>());update(a);continue;}
        if(home==str(b,"province")){for(auto& r:a["regiments"])r["morale"]=real(rules,"rally_morale",.25);a["status"]="returning";a["movement"]={{"source",home},{"target",home},{"arrival_day",day(w)+1},{"departure_day",day(w)},{"travel_days",1},{"route",json::array()}};}
        else dispatch(w,a,str(b,"province"),home,json::array(),true);
        a["routed_from"]=str(b,"id");
    }
}
#include "japan_command.inc.hpp"
#include "japan_combat.inc.hpp"

inline int battle_report_defender(const json& b){
    const int defender=number(b,"defender_side",-1),count=static_cast<int>(array(b,"sides").size());
    // Simultaneous contact on neutral ground has no terrain defender; use the
    // second formation for reporting without granting it a combat bonus.
    return defender>=0&&defender<count?defender:count>1?1:0;
}
inline void archive_battle_result(json& w,const json& b){
    const auto province=str(b,"province");const int defender=battle_report_defender(b);
    if(str(b,"status")=="resolved"){
        int winner=-1;std::set<int> contenders;
        const auto idx=battle_index(w,b);
        for(int i=0;i<static_cast<int>(b["sides"].size());++i)for(const auto row:{"front","back","reserve"})for(const auto& id:b["sides"][i][row])if(id.is_string()){
            auto it=idx.find(id.get<std::string>());
            if(it!=idx.end()){
                const auto& army=object(object(w["military"],"armies"),it->second.army);
                if(live(army)&&!routed(army)&&physical(army)==province&&battle_ready(army["regiments"][it->second.index]))contenders.insert(i);
            }
        }
        if(contenders.size()==1)winner=*contenders.begin();
        json ledger=object(b,"war_losses");
        if(ledger.empty())for(const auto& round:array(b,"history"))for(const auto& war:object(round,"wars").items())
            for(const auto& loss:war.value().items())ledger[war.key()][loss.key()]=number(ledger[war.key()],loss.key())+loss.value().get<int>();
        auto first_tag=[&](int side)->std::string{
            const auto& sides=array(b,"sides");if(side<0||side>=static_cast<int>(sides.size()))return "";
            const auto& tags=array(sides[side],"tags");return tags.empty()?"":tags[0].get<std::string>();
        };
        for(const auto& war:ledger.items()){
            if(!object(object(object(w["military"],"battle_history"),war.key()),str(b,"id")).empty())continue;
            json attack=json::object(),defend=json::object();int attack_total=0,defend_total=0;
            for(int i=0;i<static_cast<int>(b["sides"].size());++i)for(const auto& tv:b["sides"][i]["tags"]){
                const auto tag=tv.get<std::string>();const int loss=number(war.value(),tag);
                (i==defender?defend:attack)[tag]=loss;(i==defender?defend_total:attack_total)+=loss;
            }
            w["military"]["battle_history"][war.key()][str(b,"id")]=
                {{"id",str(b,"id")},{"province",province},{"start_day",number(b,"start_day")},{"end_day",day(w)},
                 {"attacker_tag",first_tag(defender==0?1:0)},{"defender_tag",first_tag(defender)},
                 {"attacker_losses",attack_total},{"defender_losses",defend_total},{"attacker_breakdown",attack},{"defender_breakdown",defend},
                 {"attacker_won",winner>=0&&winner!=defender},{"inconclusive",winner<0},{"warscore_change",real(object(b,"war_score_changes"),war.key())}};
        }
    }
}

inline void fight(json& w,const std::string& province,const std::vector<std::string>& keys,
                  const std::set<std::string>* arrivals=nullptr){
    auto& b=w["military"]["battles"][province];auto& armies=w["military"]["armies"];auto& p=w["provinces"][province];const auto& rules=object(w,"battle_rules");
    if(!b.is_object()||str(b,"status")=="resolved"||number(b,"formation_version")!=2){auto history=str(b,"status")=="resolved"?json::array():array(b,"history");b={{"formation_version",2},{"id",province+":"+std::to_string(day(w))},{"province",province},{"start_day",day(w)},{"last_day",-1},{"status","active"},{"history",history},{"participants",json::array()},{"initial_men",json::object()},{"sides",json::array()},{"routs",json::array()}};}
    if(number(b,"last_day",-1)==day(w))return;
    const bool phased=str(w,"id")=="japan_1400";
    battle_enroll(w,b,keys,!phased);const auto index=battle_index(w,b);
    json scores_before=json::object();
    const auto& current_wars=object(w["military"],"wars");
    for(int i=0;i<static_cast<int>(b["sides"].size());++i)for(int j=i+1;j<static_cast<int>(b["sides"].size());++j)
        for(const auto& a:b["sides"][i]["tags"])for(const auto& d:b["sides"][j]["tags"]){
            const auto key=pair(a.get<std::string>(),d.get<std::string>());auto war=current_wars.find(key);
            if(war!=current_wars.end()&&war->value("active",false))scores_before[key]=real(*war,"battle_score");
        }
    auto regiment=[&](const std::string& id)->json&{const auto& ref=index.at(id);return armies[ref.army]["regiments"][ref.index];};
    auto active=[&](const json& id){return id.is_string()&&index.count(id.get<std::string>())&&!routed(armies[index.at(id.get<std::string>()).army])&&battle_ready(regiment(id.get<std::string>()));};
    auto count_sides=[&](){int count=0;for(const auto& s:b["sides"]){bool any=false;for(const auto row:{"front","back","reserve"})for(const auto& id:s[row])any|=active(id);if(any)++count;}return count;};
    if(phased){
        japan_combat::resolve(w,b,keys,index,arrivals);
    }else{
    const int time_roll=die(w);
    const std::string time_of_day=time_roll<=3?"Morning":time_roll<=7?"Noon":"Dusk";
    if(count_sides()>=2){
        const auto& phase=time_of_day;
        const auto& catalog=object(rules,"stratagems");
        for(auto& side:b["sides"]){std::vector<std::string> pool;for(const auto& id:array(side,"stratagem_pool"))if(id.is_string()&&catalog.contains(id.get<std::string>()))pool.push_back(id);if(pool.empty())for(const auto& entry:catalog.items())pool.push_back(entry.key());side["stratagem"]=pool.empty()?"hold":pool[static_cast<std::size_t>(die(w)-1)%pool.size()];}
        struct Hit{int damage=0;std::map<std::string,int> credit;};std::map<std::string,Hit> hits;json rolls=json::array(),losses=json::object(),wars=json::object();
        for(int sn=0;sn<static_cast<int>(b["sides"].size());++sn){auto& side=b["sides"][sn];
            for(const auto row:{"front","back"})for(int col=0;col<9;++col){auto id=side[row][col];if(!active(id))continue;const auto source=id.get<std::string>();auto& r=regiment(source);const auto& actor=armies[index.at(source).army];const auto owner=str(actor,"owner");
                std::string target;int target_side=-1,target_col=-1,best=10000;
                for(int en=0;en<static_cast<int>(b["sides"].size());++en)if(en!=sn)for(int c=0;c<9;++c)for(const auto enemyrow:{"front","back"}){const auto cell=b["sides"][en][enemyrow][c];if(!active(cell))continue;const auto other=cell.get<std::string>();if(!war(w,owner,str(armies[index.at(other).army],"owner")))continue;int rank=std::abs(c-col)*10+(std::string(enemyrow)=="back"?1:0);if(rank<best){best=rank;target=other;target_side=en;target_col=c;}}
                if(target.empty())continue;auto& tr=regiment(target);const auto& defender=armies[index.at(target).army];auto& enemy=b["sides"][target_side];
                if(col<2||col>6)side["flank_fought"][col<2?0:1]=true;if(target_col<2||target_col>6)enemy["flank_fought"][target_col<2?0:1]=true;
                const auto& strategy=object(catalog,str(side,"stratagem"));const auto& counter=object(catalog,str(enemy,"stratagem"));
                const auto& offense_country=object(object(w,"countries"),owner);const auto& defense_country=object(object(w,"countries"),str(defender,"owner"));
                double protection=std::max(.1,real(tr,"fortitude",1.))*formation(defender,"defense")*(.75+.25*number(tr,"men")/200.)*(.75+.25*real(tr,"morale",1.));
                protection*=1.+real(defense_country,"professionalism")*.002+real(defense_country,"tradition")*.001+real(object(enemy,"skills"),"maneuver")*.02;
                if(std::find(enemy["tags"].begin(),enemy["tags"].end(),controller(p))!=enemy["tags"].end())protection*=(1.+defense(p))*(fort(p)?1.25:1.);
                protection*=real(counter,"defense",1.)*(str(counter,"counters")==str(side,"stratagem")?1.15:1.);
                const int roll=die(w);const std::string type=str(r,"unit"),weapon=type=="artillery"?"Shooting":type=="cavalry"?"Charge":"Melee";
                double offense=roll*real(rules,"casualty_scale",10.)*(number(r,"men")/200.)*real(r,"morale",1.)*formation(actor,weapon)*real(object(object(rules,"time_of_day_factors"),phase),type,1.)*systems::effect(p,"battle");
                offense*=1.+real(offense_country,"professionalism")*.002+real(offense_country,"tradition")*.001+real(object(side,"skills"),type=="artillery"?"fire":"shock")*.03;
                offense*=real(strategy,"attack",1.)*(str(strategy,"counters")==str(enemy,"stratagem")?1.25:1.);
                const int damage=std::max(1,static_cast<int>(std::nearbyint(offense/std::max(.1,protection))));auto& h=hits[target];h.damage+=damage;h.credit[owner]+=damage;rolls.push_back({{"unit",source},{"target",target},{"die",roll},{"damage",damage}});
            }
        }
        for(const auto& hit:hits){auto& r=regiment(hit.first);const auto& ref=index.at(hit.first);const int before=number(r,"men"),loss=std::min(before,hit.second.damage);r["men"]=before-loss;r["morale"]=std::max(0.,real(r,"morale",1.)-real(rules,"morale_casualty_scale",1.8)*loss/200.);
            const auto victim=str(armies[ref.army],"owner");losses[victim]=number(losses,victim)+loss;w["countries"][victim]["military_losses"]=number(w["countries"][victim],"military_losses")+loss;
            auto recorded=record_casualties(w,victim,hit.second.credit,loss,hit.second.damage);for(const auto& war:recorded.items())for(const auto& count:war.value().items())wars[war.key()][count.key()]=number(wars[war.key()],count.key())+count.value().get<int>();
            for(const auto& credit:hit.second.credit)add_battle_score(w,credit.first,victim,static_cast<int>(std::nearbyint(loss*static_cast<double>(credit.second)/hit.second.damage)));
        }
        battle_fill(w,b);
        for(auto& side:b["sides"])for(int flank=0;flank<2;++flank){bool occupied=false;for(int c=flank?7:0;c<(flank?9:2);++c)for(const auto row:{"front","back"})occupied|=active(side[row][c]);if(occupied)side["flank_collapsed"][flank]=false;
            if(!occupied&&side["flank_fought"][flank].get<bool>()&&!side["flank_collapsed"][flank].get<bool>()){side["flank_collapsed"][flank]=true;for(const auto row:{"front","back","reserve"})for(const auto& id:side[row])if(active(id))regiment(id.get<std::string>())["morale"]=real(regiment(id.get<std::string>()),"morale")*(1.-real(rules,"flank_morale_loss",.25));}
        }
        battle_rout(w,b);battle_fill(w,b);for(const auto& key:b["participants"])update(armies[key.get<std::string>()]);
        json strategies=json::array();for(const auto& s:b["sides"])strategies.push_back(s["stratagem"]);
        b["history"].push_back({{"day",day(w)},{"round","Daily combat"},{"time_of_day",phase},{"time_roll",time_roll},{"rolls",rolls.size()},{"dice",rolls},{"losses",losses},{"wars",wars},{"stratagems",strategies}});b["last_round"]="Daily combat";b["time_of_day"]=phase;
        if(b["history"].size()>18)b["history"][b["history"].size()-19].erase("dice");
        bool own=false;for(const auto& key:b["participants"])own|=str(armies[key.get<std::string>()],"owner")==str(w,"player_tag");if(own){std::string message="Battle "+str(p,"name",province)+" - "+phase+":";for(const auto& loss:losses.items())message+=" "+loss.key()+" "+std::to_string(loss.value().get<int>())+" lost;";w["log"].push_back(message);if(w["log"].size()>150)w["log"].erase(w["log"].begin());}
    }
    battle_rout(w,b);
    }
    if(!b.contains("unit_snapshot"))b["unit_snapshot"]=json::object();
    for(const auto& item:battle_index(w,b)){const auto& army=armies[item.second.army];if((routed(army)||physical(army)!=province)&&b["unit_snapshot"].contains(item.first)&&!(phased&&b["daily_damage"].contains(item.first)))continue;auto r=army["regiments"][item.second.index];r["owner"]=str(army,"owner");r["army"]=item.second.army;b["unit_snapshot"][item.first]=r;}
    // Keep an append-only result ledger per declaration, independent of the current
    // battle at a province and its bounded daily replay history.
    if(!b.contains("war_losses")){
        b["war_losses"]=json::object();
        for(const auto& round:array(b,"history"))if(number(round,"day")!=day(w))
            for(const auto& war:object(round,"wars").items())for(const auto& loss:war.value().items())
                b["war_losses"][war.key()][loss.key()]=number(b["war_losses"][war.key()],loss.key())+loss.value().get<int>();
    }
    if(!array(b,"history").empty()&&number(b["history"].back(),"day")==day(w))
        for(const auto& war:object(b["history"].back(),"wars").items())for(const auto& loss:war.value().items())
            b["war_losses"][war.key()][loss.key()]=number(b["war_losses"][war.key()],loss.key())+loss.value().get<int>();
    const int defender=battle_report_defender(b);
    for(const auto& score:scores_before.items()){
        const auto wi=current_wars.find(score.key());
        const auto id=str(wi.value(),"declaration_id");if(id.empty())continue;
        bool left=false,right=false;for(const auto& side:b["sides"])for(const auto& tag:side["tags"]){left|=tag==str(wi.value(),"a");right|=tag==str(wi.value(),"b");}
        if(!left||!right)continue;
        if(!b["war_losses"].contains(id))b["war_losses"][id]=json::object();
        bool a_defends=false;if(defender>=0&&defender<static_cast<int>(b["sides"].size()))
            for(const auto& tag:b["sides"][defender]["tags"])a_defends|=tag==str(wi.value(),"a");
        b["war_score_changes"][id]=real(b["war_score_changes"],id)+(real(wi.value(),"battle_score")-score.value().get<double>())*(a_defends?-1.:1.);
    }
    b["last_day"]=day(w);b["status"]=count_sides()>1?"active":"resolved";auto& history=b["history"];if(history.size()>180)history.erase(history.begin(),history.end()-180);
    archive_battle_result(w,b);

}
