// Included from military.hpp inside wc::military_detail.
// Careers follow the person across reassignments. A battle holds a copy of
// the command that actually fought that day, independent of later promotions.
namespace japan_command {
using std::string;
struct Trait {const char* title;const char* effect;};
inline constexpr Trait traits[]={
    {"Hawk's Eye","+6% attack during Fire"},
    {"Swift Hooves","+6% attack during Shock"},
    {"Evergreen","5% less morale damage from attacks"},
    {"Rising Tide","+8% attack with the preferred stratagem"},
    {"Castle Warden","+6% defense on home ground"},
    {"Mountain Resolve","+5% defense away from home ground"},
    {"White Crane","50% less reserve fatigue"},
    {"War Drums","+5% morale damage dealt"}
};
inline constexpr int levels[]={0,18,50,100,180};
inline constexpr const char* titles[]={"Captain","Commander","Field General","Senior General","Marshal"};
inline int tier(int xp){
    int i=0;
    while(i<4 && xp>=levels[i+1])++i;
    return i;
}
inline void sync(json& career){
    const int i=tier(number(career,"xp"));
    career["rank"]=i+1;
    career["rank_name"]=titles[i];
    career["next_xp"]=i<4?levels[i+1]:0;
    career["base_xp"]=levels[i];
    career["resistance_pct"]=i*1.5;
    career["preference_weight"]=i<2?2:3;
}
inline void init(json& w,const string& id){
    if(id.empty()||!campaign_features::enabled(w)||!object(object(w,"nation"),"leaders").contains(id))return;
    auto& leader=w["nation"]["leaders"][id];
    if(leader.value("retired",false))return;
    auto& career=leader["jp_command"];
    // An old campaign gets the same aptitude on every load. Do not draw
    // extra campaign RNG when hiring or when loading a legacy general.
    if(!career.is_object()){
        std::uint32_t seed=2166136261u;
        for(unsigned char c:str(leader,"owner")+"|"+id){seed^=c;seed*=16777619u;}
        const int index=int(seed%8);
        const auto& catalog=object(object(w,"battle_rules"),"stratagems");
        string preference;
        if(!catalog.empty()){
            auto it=catalog.begin();
            std::advance(it,(seed>>8)%catalog.size());
            preference=it.key();
        }
        career={{"trait_index",index},{"trait_name",traits[index].title},{"trait_effect",traits[index].effect},
            {"preferred",preference},{"preferred_name",str(object(catalog,preference),"name",preference)},
            {"xp",0},{"days",0},{"battles",0},{"wins",0}};
        sync(career);
    }
}
inline void player_log(json& w,const json& leader,const string& line){
    if(str(leader,"owner")!=str(w,"player_tag")||str(w,"player_tag").empty())return;
    auto& log=w["log"];
    log.push_back(str(leader,"name","General")+line);
    if(log.size()>150)log.erase(log.begin());
}
inline void award(json& w,json& leader,json& career,int gain){
    const int old=number(career,"rank",1);
    career["xp"]=std::min(10000000,number(career,"xp")+gain);
    if(tier(number(career,"xp"))+1==old)return;
    sync(career);
    player_log(w,leader," was promoted to "+str(career,"rank_name")+
               (number(career,"rank")==2?". Trait unlocked: "+str(career,"trait_name")+".":"."));
}
inline bool serving(const json& w,const string& id,const string& owner){
    const auto& g=object(object(object(w,"nation"),"leaders"),id);
    return !g.empty()&&!g.value("retired",false)&&str(g,"owner")==owner;
}
inline void learn(json& w,const string& id,const string& battle,bool commanding){
    auto& g=w.at("nation").at("leaders").at(id);
    auto& career=g.at("jp_command");
    if(number(career,"last_day",-1)==day(w))return;
    career["last_day"]=day(w);
    career["days"]=number(career,"days")+1;
    if(str(career,"last_battle")!=battle){
        career["last_battle"]=battle;
        career["battles"]=number(career,"battles")+1;
    }
    award(w,g,career,commanding?2:1);
}
inline void victory(json& w,const json& battle,const std::vector<string>& keys,const json& winning_side){
    const auto& tags=array(winning_side,"tags");
    for(const auto& key:keys){
        const auto& army=object(object(object(w,"military"),"armies"),key);
        const auto id=str(army,"general_id"),owner=str(army,"owner");
        if(id.empty()||!live(army)||men(army)<=0||routed(army)||!serving(w,id,owner)||
           std::find(tags.begin(),tags.end(),owner)==tags.end())continue;
        auto& g=w.at("nation").at("leaders").at(id);
        const auto battle_id=str(battle,"id");
        if(battle_id.empty()||str(object(g,"jp_command"),"last_battle")!=battle_id)continue;
        auto& career=g.at("jp_command");
        if(str(career,"last_victory")==battle_id)continue;
        career["last_victory"]=battle_id;
        career["wins"]=number(career,"wins")+1;
        award(w,g,career,4);
    }
}
inline void clear(json& side){
    side.erase("jp_command");
    side.erase("command_army");
    side["general"]="";
    side["general_name"]="";
    side["skills"]=json::object();
}
inline void on_death(json& w,const string& id){
    if(!campaign_features::enabled(w)||id.empty())return;
    const auto& leader=object(object(object(w,"nation"),"leaders"),id);
    if(leader.empty()||leader.value("retired",false)||!w.contains("military"))return;
    for(auto& army:w["military"]["armies"]){
        if(!live(army)||str(army,"general_id")!=id||men(army)<=0)continue;
        for(auto& r:army["regiments"])if(number(r,"men")>0)
            r["morale"]=std::max(0.,real(r,"morale",1.)-.04);
        player_log(w,leader," has died. "+str(army,"name","The army")+" lost 4 morale points.");
    }
    if(!object(w,"military").contains("battles"))return;
    for(auto& battle:w["military"]["battles"])if(str(battle,"status")=="active")
        for(auto& side:battle["sides"])if(str(side,"general")==id){
            clear(side);
            side["command_lost"]=true;
        }
}
struct Bonus {
    double attack=1.,defense=1.,morale_loss=1.,pressure=1.,reserve=1.;
};
inline Bonus modifiers(const json& side,bool fire,bool home){
    Bonus out;
    const auto& c=object(side,"jp_command");
    if(number(c,"rank",1)<2)return out;
    out.morale_loss=1.-.015*std::clamp(number(c,"rank")-1,0,4);
    switch(number(c,"trait_index",-1)){
        case 0:if(fire)out.attack=1.06;break;
        case 1:if(!fire)out.attack=1.06;break;
        case 2:out.morale_loss*=.95;break;
        case 3:if(str(c,"preferred")==str(side,"stratagem"))out.attack=1.08;break;
        case 4:if(home)out.defense=1.06;break;
        case 5:if(!home)out.defense=1.05;break;
        case 6:out.reserve=.5;break;
        case 7:out.pressure=1.05;break;
    }
    return out;
}
} // namespace japan_command
