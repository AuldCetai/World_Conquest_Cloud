// Japanese field battles. This file is included inside wc::military_detail.
// The saved state contains stable regiment IDs, phase rolls and day counters.
// All pointers and damage accumulators below are valid for one combat day only.
namespace japan_combat {
struct Soldier {
    json *army, *reg;
    std::string owner, type;
    int side;
    double discipline, resolve, tactics;
    int damage=0;
    double stress=0;
    std::map<std::string,int> credit;
    int start_men=0;
    double start_morale=0.;
    int crossing_penalty=0;
    bool ready() const { return live(*army) && !routed(*army) && battle_ready(*reg); }
};

struct Totals {
    int men=0;
    double spirit=0;
    double morale() const { return men ? spirit/men : 0.; }
};
inline Totals totals(const std::vector<std::string>& ids,const std::map<std::string,Soldier>& units){
    Totals out;
    for(const auto& id:ids){
        const auto& r=*units.at(id).reg;
        const int n=number(r,"men");
        out.men+=n;
        out.spirit+=n*real(r,"morale",1.);
    }
    return out;
}

// Close ranks around the centre as the line shortens. Keep the existing order
// within each type. Cavalry takes the wings of *this* line, even in a 3v3.
inline void deploy(json& side,const std::vector<std::string>& ids,const std::map<std::string,Soldier>& units){
    std::vector<std::string> foot, horse, guns;
    side["retreated"]=json::array();
    side["reserve"]=json::array();
    for(const auto& id:ids){
        const auto& u=units.at(id);
        if(!u.ready()){
            if(number(*u.reg,"men")>0)side["retreated"].push_back(id);
            continue;
        }
        (japan_units::battery(u.type)?guns:japan_units::mounted(u.type)?horse:foot).push_back(id);
    }
    auto& front=side["front"];
    auto& back=side["back"];
    for(auto& slot:front)slot=nullptr;
    for(auto& slot:back)slot=nullptr;
    const int width=static_cast<int>(front.size());
    std::vector<int> order;
    for(int col=0;col<width;++col)order.push_back(col);
    std::stable_sort(order.begin(),order.end(),[&](int a,int b){return std::abs(2*a-width+1)<std::abs(2*b-width+1);});
    int used=0;
    auto place=[&](const std::string& id){
        if(used<width)front[order[used++]]=id;
        else side["reserve"].push_back(id);
    };
    const int centre=std::min<int>(static_cast<int>(foot.size()),width-std::min<int>(4,static_cast<int>(horse.size())));
    for(int i=0;i<centre;++i)place(foot[i]);
    for(const auto& id:horse)place(id);
    for(std::size_t i=centre;i<foot.size();++i)place(foot[i]);
    // No screened battery can be targeted through the line. Without any
    // infantry or cavalry the guns must fight exposed, at reduced efficiency.
    int support=0;
    if(!used){for(const auto& id:guns)place(id);}
    else for(const auto& id:guns){
        if(support<used)back[order[support++]]=id;
        else side["reserve"].push_back(id);
    }
    side["supported"]=support;
}
inline void phase_roll(json& w,json& side,const json& catalog,bool first){
    if(!first && side.contains("die"))return;
    side["die"]=die(w)-1;
    std::vector<std::string> options;
    for(const auto& id:array(side,"stratagem_pool"))
        if(id.is_string() && catalog.contains(id.get<std::string>()))options.push_back(id);
    if(options.empty())for(const auto& item:catalog.items())options.push_back(item.key());
    const auto& career=object(side,"jp_command");
    const auto preferred=str(career,"preferred");
    if(!preferred.empty()&&std::find(options.begin(),options.end(),preferred)!=options.end()){
        const int weight=std::clamp(number(career,"preference_weight",2),2,3);
        for(int i=1;i<weight;++i)options.push_back(preferred);
    }
    side["stratagem"]=options.empty()?"hold":options[random_bits(w)%options.size()];
}
inline void merge_losses(json& wars,const json& changes){
    for(const auto& entry:changes.items())for(const auto& loss:entry.value().items()){
        auto& ledger=wars[entry.key()];
        ledger[loss.key()]=number(ledger,loss.key())+loss.value().get<int>();
    }
}
inline void resolve(json& w,json& b,const std::vector<std::string>& keys,const std::map<std::string,BattleUnit>& index,
                    const std::set<std::string>* arrivals){
    auto& sides=b["sides"];
    auto& armies=w["military"]["armies"];
    const auto& p=w["provinces"][str(b,"province")];
    const auto& cfg=object(object(w,"battle_rules"),"japan_phases");
    const auto& catalog=object(object(w,"battle_rules"),"stratagems");
    const int count=static_cast<int>(sides.size());
    const int elapsed=number(b,"combat_days");
    const bool fire=elapsed%2==0;
    const std::string phase=fire?"Fire":"Shock";
    const std::string skill=fire?"fire":"shock";
    b["combat_mode"]="japan_phases";
    b["combat_days"]=elapsed+1;
    b["phase"]=phase;
    b["phase_day"]=1;
    b["phase_length"]=1;
    b["last_round"]=phase;
    const int time_roll=die(w);
    const std::string time_of_day=time_roll<=3?"Morning":time_roll<=7?"Noon":"Dusk";
    b["time_of_day"]=time_of_day;

    std::map<std::string,int> team;
    int defender=-1;
    for(int i=0;i<count;++i){
        for(const auto& tag:array(sides[i],"tags")){
            team[tag.get<std::string>()]=i;
            if(tag==controller(p))defender=i;
        }
    }
    // Keep the side holding the field on first contact, including in allied
    // territory. Reinforcements cannot take the bonus away mid-battle.
    const int home=defender;
    if(elapsed>0 && b.contains("defender_side"))defender=number(b,"defender_side",-1);
    else if(arrivals && !arrivals->empty()){
        int holding=-1;
        for(const auto& id:array(b,"participants")){
            const auto& key=id.get_ref<const std::string&>();
            if(arrivals->count(key))continue;
            const auto side=team.find(str(armies.at(key),"owner"));
            if(side==team.end())continue;
            if(holding>=0 && holding!=side->second){holding=-1;break;}
            holding=side->second;
        }
        // With no unique holder (e.g. simultaneous arrivals), control decides.
        if(holding>=0)defender=holding;
    }
    const double wall=defender>=0 && defender==home ? ming_wall_rating(w,p)*.03 : 0.;
    if(wall>0.)b["ming_wall_reduction"]=wall;
    else b.erase("ming_wall_reduction");
    const double protection=defender<0?0.:std::clamp(real(cfg,"defender_reduction",.05),0.,.25)+wall;
    b["defender_reduction"]=protection;
    const int penalty=defender<0?0:str(p,"terrain")=="Mountains"?2:defense(p)>0?1:0;
    b["defender_side"]=defender;
    b["terrain_penalty"]=penalty;

    std::set<std::string> present(keys.begin(),keys.end());
    std::map<std::string,Soldier> units;
    std::vector<std::vector<std::string>> roster(count);
    std::vector<int> leadership(count,-1);
    std::vector<Totals> before(count);
    std::vector<japan_command::Bonus> command(count);
    std::map<std::string,int> officers;
    const auto& leaders=object(object(w,"nation"),"leaders");
    for(auto& side:sides)side.erase("crossing_penalty");
    for(const auto& entry:array(b,"participants")){
        const auto key=entry.get<std::string>();
        if(!present.count(key))continue;
        auto& a=armies.at(key);
        const auto owner=str(a,"owner");
        if(!live(a)||routed(a)||!team.count(owner))continue;
        const int i=team[owner];
        auto& side=sides[i];
        // The leg stays attached to an engaged army. Its actual arrival date
        // gives reinforcements their own short window, including after reload.
        int crossing=0;
        const auto& move=object(a,"movement");
        if(i!=defender && move.contains("crossing") && str(move,"target")==str(b,"province")){
            const int since=day(w)-number(move,"arrival_day",-10);
            if(since>=0 && since<3){
                const auto& source=object(object(w,"provinces"),str(move,"source"));
                crossing=ming::crossing(source,str(move,"target")).attack_penalty;
                if(crossing)side["crossing_penalty"]=std::max(crossing,number(side,"crossing_penalty"));
            }
        }
        // At the start of each phase choose a single present commander, never
        // stack several generals. Reinforcements do not reroll the current die.
        const auto& stats=object(a,"leader_skills");
        const auto leader=str(a,"general_id");
        if(!leader.empty()&&japan_command::serving(w,leader,owner)&&men(a)>0){
            japan_command::init(w,leader);
            officers[leader]=i;
        }
        // A veteran breaks a tie in skill, never displacing a stronger
        // commander in the phase specialty.
        const auto& career=object(object(leaders,leader),"jp_command");
        const int rating=8*(8*number(stats,skill)+number(stats,"maneuver"))+number(career,"rank");
        if(rating>leadership[i]){
            leadership[i]=rating;
            side["general"]=leader;
            side["general_name"]=str(object(leaders,leader),"name",leader);
            side.erase("command_lost");
            side["skills"]=stats;
            side["stratagem_pool"]=array(a,"stratagem_pool");
        }
        const auto& country=object(object(w,"countries"),owner);
        const double drill=std::clamp(real(country,"professionalism")*.01,0.,1.);
        const double tradition=std::clamp(real(country,"tradition")*.01,0.,1.);
        const double funding=std::clamp(real(object(country,"budget"),"army_maintenance",75.)*.01,0.,1.);
        const auto& tech=array(country,"technologies");
        const bool metallurgy=std::find(tech.begin(),tech.end(),"metallurgy")!=tech.end();
        const bool engineering=std::find(tech.begin(),tech.end(),"military_engineering")!=tech.end();
        const auto& bonuses=object(country,"jp_tech_effects");
        const double discipline=(1.+.10*drill+.05*tradition+(metallurgy?.04:0.)+.01*real(bonuses,"army_attack_pct"))*real(country,"weapon_effectiveness",1.)*(1.+real(object(country,"idea_effects"),"army_effectiveness"));
        const double resolve=.70+.40*funding+.12*tradition+.01*real(bonuses,"army_morale_pct");
        const double tactics=1.+.08*drill+(engineering?.08:0.)+.01*real(bonuses,"army_defense_pct");
        for(auto& r:a["regiments"]){
            const auto id=str(r,"regiment_id");
            if(number(r,"men")<=0 || !index.count(id))continue;
            const bool gunpowder=japan_units::firearm(str(r,"unit"))||japan_units::find(str(r,"unit"))->battery();
            const double power=(discipline+(japan_units::firearm(str(r,"unit"))?.01*real(bonuses,"firearm_attack_pct"):0.))*(gunpowder?.1+.9*real(country,"weapon_ammo_ratio",1.):1.);
            if(units.emplace(id,Soldier{&a,&r,owner,str(r,"unit"),i,power,resolve,tactics,0,0.,{},number(r,"men"),real(r,"morale",1.),crossing}).second)
                roster[i].push_back(id);
        }
    }

    json dice=json::array(),rolls=json::array(),strategies=json::array();
    json losses=json::object(),wars=json::object();
    const double reserve_loss=real(cfg,"reserve_loss",.005);
    for(int i=0;i<count;++i){
        auto& side=sides[i];
        const auto leader=str(side,"general");
        if(!leader.empty()&&officers.count(leader)&&officers.at(leader)==i)
            side["jp_command"]=object(object(leaders,leader),"jp_command");
        else if(!leader.empty() && leaders.contains(leader)){
            // A withdrawn or retired commander cannot keep lending bonuses
            // until the next phase. Keep the existing roll and stratagem.
            japan_command::clear(side);
            side["command_lost"]=true;
        }else side.erase("jp_command");
        int width=9;
        for(const auto& tag:array(side,"tags")){
            const auto& tech=array(object(object(w,"countries"),tag.get<std::string>()),"technologies");
            int extra=0;for(const auto id:{"JP_MIL_04","JP_MIL_06"})extra+=std::find(tech.begin(),tech.end(),id)!=tech.end();
            width=std::max(width,9+extra);
        }
        side["frontage"]=width;side["center_width"]=width-4;
        side["front"]=json::array();side["back"]=json::array();
        for(int col=0;col<width;++col){side["front"].push_back(nullptr);side["back"].push_back(nullptr);}
        deploy(side,roster[i],units);
        before[i]=totals(roster[i],units);
        phase_roll(w,side,catalog,true);
        rolls.push_back(side["die"]);
        strategies.push_back(side["stratagem"]);
        command[i]=japan_command::modifiers(side,fire,i==defender);
        const auto fatigue=reserve_loss*command[i].reserve;
        side["reserve_loss"]=fatigue;
        for(const auto& id:side["reserve"])units.at(id.get<std::string>()).stress+=fatigue;
    }
    const double weather=std::clamp(systems::effect(p,"battle"),.25,2.);
    const auto& factors=object(cfg,phase);

    std::set<int> overrun;
    if(count==2){double strength[2]={},morale[2]={};for(const auto& it:units){strength[it.second.side]+=it.second.start_men;morale[it.second.side]+=it.second.start_men*it.second.start_morale;}
        for(int i=0;i<2;++i)if(strength[i]>0 && ((elapsed==0&&strength[1-i]>=10*strength[i])||(morale[i]<=.001&&strength[1-i]>=2*strength[i]))){overrun.insert(i);b["overrun"]=i;std::string credit;for(const auto& it:units)if(it.second.side==1-i){credit=it.second.owner;break;}for(auto& it:units)if(it.second.side==i){it.second.damage=it.second.start_men;it.second.stress=2.;it.second.credit[credit]=it.second.start_men;}}
    }
    // Every attack sees the same start-of-day deployment. Accumulate all hits
    // first so processing the left or right side first never denies a reply.
    for(int i=0;i<count;++i){
        auto& side=sides[i];
        for(int col=0;col<static_cast<int>(side["front"].size());++col)for(int row=0;row<2;++row){
            const auto& slot=side[row?"back":"front"][col];
            if(!slot.is_string())continue;
            const auto source=slot.get<std::string>();
            const auto& u=units.at(source);
            if(overrun.count(i))continue;
            const auto* entry=japan_units::find(u.type);
            const bool mounted=entry && entry->mounted(),gun=entry && entry->battery();
            const int reach=mounted?2:1;
            int opposing=-1,distance=reach*2+1,target_col=-1;
            std::string target;
            // Break equal-distance ties cyclically. In a three-way battle
            // the first army in the save must not draw every attack.
            for(int offset=1;offset<count;++offset){
                const int j=(i+(fire?offset:count-offset))%count;
                const auto& front=sides[j]["front"];
                for(int c=0;c<static_cast<int>(front.size());++c){
                    const int gap=std::abs((2*col-static_cast<int>(side["front"].size()))-(2*c-static_cast<int>(front.size())));
                    if(!front[c].is_string() || gap>reach*2 || gap>=distance)continue;
                    const auto id=front[c].get<std::string>();
                    if(!war(w,u.owner,units.at(id).owner))continue;
                    opposing=j;target=id;target_col=c;distance=gap;
                }
            }
            if(opposing<0)continue;
            auto& foe=sides[opposing];
            auto& v=units.at(target);
            if(col<2 || col>=static_cast<int>(side["front"].size())-2)side["flank_fought"][col<2?0:1]=true;
            if(target_col<2 || target_col>=static_cast<int>(foe["front"].size())-2)foe["flank_fought"][target_col<2?0:1]=true;
            const auto& strategy=object(catalog,str(side,"stratagem"));
            const auto& counter=object(catalog,str(foe,"stratagem"));
            const int advantage=std::clamp(number(object(side,"skills"),skill)-number(object(foe,"skills"),skill),-6,6);
            const int modified=number(side,"die")+advantage-(opposing==defender?penalty:0)-u.crossing_penalty;
            const double quality=std::clamp(1.+.082*(modified-4.5),.30,1.90);
            const double strength=std::clamp(number(*u.reg,"men")/200.,0.,1.);
            const double spirit=std::clamp(real(*u.reg,"morale",1.),0.,1.);
            const double factor=real(factors,u.type,entry?(fire?entry->fire:entry->shock):1.);
            const bool supported=foe["back"][target_col].is_string();
            const auto attack_kind=fire?"Shooting":mounted?"Charge":"Melee";
            const double attack=command[i].attack*formation(*u.army,attack_kind)*real(strategy,"attack",1.)
                *(str(strategy,"counters")==str(foe,"stratagem")?1.10:1.);
            const double armour=command[opposing].defense*std::max(.1,real(*v.reg,"fortitude",1.))*v.tactics*formation(*v.army,"defense")
                *real(counter,"defense",1.)*(str(counter,"counters")==str(side,"stratagem")?1.08:1.)
                *(opposing==defender && opposing==home && fort(p)?1.12:1.);
            const double received=opposing==defender?1.-protection:1.;
            const auto& time_factors=object(object(object(w,"battle_rules"),"time_of_day_factors"),time_of_day);
            const double time_factor=real(time_factors,u.type,real(time_factors,gun?"artillery":mounted?"cavalry":"infantry",1.));
            const double effect=quality*factor*weather*time_factor*u.discipline*attack/std::max(.10,armour)
                *(supported?1.-real(cfg,"rear_shield",.12):1.)*(row?.60:gun?.55:1.)
                *(japan_units::battery(v.type)?1.5:1.)*(distance>0 && mounted?1.1:1.);
            const double raw=real(cfg,"casualties",6.8)*effect*strength*(.72+.28*spirit)*received;
            const int damage=std::max(0,static_cast<int>(std::nearbyint(raw)));
            // Morale pressure is not rounded casualty damage. Even a stalemate
            // wears down a line. Exhausted remnants exert less pressure.
            const double stress=(real(cfg,"daily_pressure",.018)*(row?.35:1.)
                +real(cfg,"morale_damage",.059)*effect*std::sqrt(strength)*(.80+.20*spirit))
                *(fire?.90:1.10)/v.resolve*command[i].pressure*command[opposing].morale_loss*received;
            v.damage+=damage;
            if(damage)v.credit[u.owner]+=damage;
            v.stress+=stress;
            if(supported)units.at(foe["back"][target_col].get<std::string>()).stress+=stress*real(cfg,"rear_stress",.35);
            dice.push_back({{"unit",source},{"target",target},{"die",side["die"]},{"modified",modified},
                {"damage",damage},{"morale_damage",stress},{"rear",row!=0},{"supported",supported},{"flanking",distance>0}});
        }
    }
    // If both lines would break today, compare when the last surviving
    // regiment of each side would lose its nerve. Stop the morale clock at
    // the penultimate break. Physical hits remain simultaneous. Only a true
    // tie needs a saved RNG draw, never the first ID in a dictionary.
    std::vector<double> holds(count,0.);
    for(const auto& item:units){
        const auto& u=item.second;
        if(!u.ready() || u.damage>=number(*u.reg,"men"))continue;
        const double endurance=real(*u.reg,"morale",1.)/std::max(1e-9,u.stress);
        holds[u.side]=std::max(holds[u.side],endurance);
    }
    const double last=holds.empty()?0.:*std::max_element(holds.begin(),holds.end());
    if(last>0. && last<=1. && std::count_if(holds.begin(),holds.end(),[](double t){return t>0.;})>1){
        std::vector<int> contenders;
        for(int i=0;i<count;++i)if(holds[i]==last)contenders.push_back(i);
        const int victor=contenders.size()==1 ? contenders.front() : contenders[random_bits(w)%contenders.size()];
        holds[victor]=0.;
        const double until=*std::max_element(holds.begin(),holds.end());
        for(const auto& id:roster[victor]){
            auto& u=units.at(id);
            if(!u.ready() || u.damage>=number(*u.reg,"men"))continue;
            const double start=real(*u.reg,"morale",1.);
            if(start/std::max(1e-9,u.stress)==last)u.stress=std::min(u.stress*until,std::max(0.,start-.001));
            else u.stress*=until;
        }
        b["held_field"]=victor;
    }
    for(int side:overrun)for(const auto& key:present){
        auto& army=armies.at(key);bool belongs=false;
        for(const auto& tag:sides[side]["tags"])if(tag==str(army,"owner"))belongs=true;
        if(!belongs)continue;
        const int recovered=men(army)/10;army["manpower_returned"]=recovered;
        w["countries"][str(army,"owner")]["manpower"]=number(w["countries"][str(army,"owner")],"manpower")+recovered;
        // These men escape destruction; exclude them from battle casualty totals.
        int left=recovered;
        for(auto& [id,u]:units)if(u.army==&army){const int n=std::min(left,u.start_men);u.damage=u.start_men-n;left-=n;}
    }
    for(auto& entry:units){
        const auto& u=entry.second;
        auto& r=*u.reg;
        if(u.stress>0.)r["morale"]=std::max(0.,real(r,"morale",1.)-u.stress);
        if(!u.damage)continue;
        const int loss=std::min(number(r,"men"),u.damage);
        r["men"]=number(r,"men")-loss;
        auto& country=w["countries"][u.owner];
        country["military_losses"]=number(country,"military_losses")+loss;
        losses[u.owner]=number(losses,u.owner)+loss;
        merge_losses(wars,record_casualties(w,u.owner,u.credit,loss,u.damage,true));
    }
    for(int side:overrun)for(const auto& key:present){auto& army=armies.at(key);bool belongs=false;for(const auto& tag:sides[side]["tags"])if(tag==str(army,"owner"))belongs=true;if(belongs){for(auto& r:army["regiments"])r["men"]=0;army["disband_reason"]="overrun";if(object(object(w,"nation"),"assignments").contains(key))w["nation"]["assignments"].erase(key);update(army);}}
    for(int i=0;i<count;++i){
        auto& side=sides[i];
        deploy(side,roster[i],units);
        for(int flank=0;flank<2;++flank){
            const auto& front=side["front"];
            const bool occupied=front[flank?front.size()-2:0].is_string() || front[flank?front.size()-1:1].is_string();
            auto& collapsed=side["flank_collapsed"][flank];
            if(occupied)collapsed=false;
            else if(side["flank_fought"][flank].get<bool>() && !collapsed.get<bool>()){
                collapsed=true;
                for(const auto& id:roster[i]){
                    auto& r=*units.at(id).reg;
                    r["morale"]=real(r,"morale",1.)*(1.-real(cfg,"flank_shock",.10));
                }
            }
        }
        // Capture combat morale before the capital rally or retreat fatigue.
        const auto after=totals(roster[i],units);
        side["morale"]=after.morale();
        side["morale_change"]=after.morale()-before[i].morale();
    }
    // Daily UI deltas use actual values after all hits and flank checks,
    // before retreat fatigue or a capital rally. Never count overkill twice.
    auto& daily=b["daily_damage"]=json::object();
    for(const auto& item:units){
        const auto& u=item.second;
        daily[item.first]={{"men",u.start_men-number(*u.reg,"men")},
            {"morale",std::max(0.,u.start_morale-real(*u.reg,"morale",1.))}};
    }
    std::map<std::string,int> assigned;
    for(auto& roll:dice){
        const auto id=str(roll,"target");
        const auto& u=units.at(id);
        const int loss=number(daily[id],"men");
        int& running=assigned[id];
        const int before_hit=running;
        running+=number(roll,"damage");
        roll["inflicted"]=u.damage ? (running*loss)/u.damage-(before_hit*loss)/u.damage : 0;
    }
    const auto old_routs=b["routs"].size();
    battle_rout(w,b,&present);
    for(auto n=old_routs;n<b["routs"].size();++n){
        const auto& rout=b["routs"][n];
        const auto tag=str(armies.at(str(rout,"army")),"owner");
        losses[tag]=number(losses,tag)+number(rout,"loss");
        merge_losses(wars,object(rout,"wars"));
    }
    for(const auto& key:present)if(armies.contains(key) && live(armies.at(key)))update(armies.at(key));
    for(const auto& item:units){
        const auto& u=item.second;
        auto& delta=daily[item.first];
        const int pursuit=u.start_men-number(*u.reg,"men")-number(delta,"men");
        if(pursuit>0)delta["pursuit"]=pursuit;
    }
    json summaries=json::array();
    for(int i=0;i<count;++i){
        auto& side=sides[i];
        const int remaining=totals(roster[i],units).men;
        side["men"]=remaining;
        side["losses_today"]=before[i].men-remaining;
        summaries.push_back({{"men",remaining},{"losses",side["losses_today"]},{"morale",side["morale"]},
            {"morale_change",side["morale_change"]}});
    }
    auto& history=b["history"];
    if(!dice.empty())for(const auto& [id,side]:officers)
        japan_command::learn(w,id,str(b,"id"),str(sides.at(side),"general")==id);
    history.push_back({{"day",day(w)},{"round",phase},{"time_of_day",time_of_day},{"time_roll",time_roll},{"phase_day",b["phase_day"]},{"side_dice",rolls},
        {"side_summaries",std::move(summaries)},{"rolls",dice.size()},{"dice",std::move(dice)},{"losses",losses},{"wars",wars},{"stratagems",strategies}});
    if(history.size()>18)history[history.size()-19].erase("dice");
    if(team.count(str(w,"player_tag"))){
        std::string message="Battle "+str(p,"name",str(b,"province"))+" - "+phase+" at "+time_of_day+":";
        for(const auto& loss:losses.items())message+=" "+loss.key()+" -"+std::to_string(loss.value().get<int>());
        w["log"].push_back(message);
        if(w["log"].size()>150)w["log"].erase(w["log"].begin());
    }
}
} // namespace japan_combat
