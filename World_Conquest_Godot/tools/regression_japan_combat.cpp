// Run from the game directory. --benchmark [seeds] exercises just the battle
// resolver with fresh, identical forces for each seed and no campaign AI.
#include "native_test_support.hpp"
#include <chrono>
#include <numeric>

namespace md = wc::military_detail;
using std::string;
using std::vector;

static const string field = "JPN-000632";
static const string west = "JPN-000599";
static const string south = "JPN-000633";
static const string left_tag = "JASH";
static const string right_tag = "JHOS";

static void war_between(json& world, const string& a, const string& b) {
    auto& military = world["military"];
    const auto key = md::pair(a,b);
    military["relations"][key] = {{"status","war"}};
    military["wars"][key] = {{"a",std::min(a,b)},{"b",std::max(a,b)},
        {"attacker",a},{"defender",b},{"declaration_id",key},{"active",true},
        {"battle_score",0.},{"casualties",{{a,0},{b,0}}}};
}

static json fixture(int left=3, int right=3, bool defended=false) {
    static const json map = read("data/scenarios/japan_1400/map.json");
    static const json battle_rules = read("data/content/battle_rules.json");
    json world = {{"id","japan_1400"},{"battle_rules",battle_rules},{"day",1},
                  {"military",{{"initial_armies_seeded",true},{"ai_war_enabled",false}}}};
    for (const string& key : {field,west,south})
        world["provinces"][key]=map.at("provinces").at(key);
    if (!defended) {
        auto& center=world["provinces"][field];
        center["owner"]=center["controller"]="Neutral";
        center["vegetation"]="Grassland";
        center["terrain"]="Plains";
        center["buildings"]=json::object();
    }
    world["countries"][left_tag]={{"capital",south}};
    world["countries"][right_tag]={{"capital",west}};
    wc::military_initialize(world);
    war_between(world,left_tag,right_tag);
    md::create(world,left_tag,field,"infantry",left);
    md::create(world,right_tag,field,"infantry",right);
    return world;
}

static void round_at(json& world, int day, const vector<string>& participants={"army-1","army-2"}) {
    world["day"]=day;
    world["military"]["current_day"]=day;
    md::fight(world,field,participants);
}

static const json& battle(const json& world) {
    return world.at("military").at("battles").at(field);
}

static bool standing(const json& army) {
    return md::live(army) && !md::routed(army) && md::men(army)>0;
}

static string add_third(json& world, bool all_hostile) {
    const string tag="JTEST";
    world["countries"][tag]={{"capital","home"}};
    auto& home=world["provinces"]["home"];
    home=world["provinces"][south];
    home["owner"]=home["controller"]=tag;
    war_between(world,tag,right_tag);
    if (all_hostile) war_between(world,tag,left_tag);
    return md::create(world,tag,field,"infantry",3);
}

static json distribution(const json& start, int seeds) {
    int wins[3]{}, unresolved=0, double_routs=0, destroyed=0, lost=0;
    vector<int> durations;
    const auto& original=start.at("military").at("armies");
    vector<string> ids;
    int initial=0;
    for (const auto& army : original.items()) {
        ids.push_back(army.key());
        initial+=md::men(army.value());
    }
    check(ids.size()==2 || ids.size()==3,"Benchmark accepts two or three armies");
    const auto begin=std::chrono::steady_clock::now();
    for (int seed=1;seed<=seeds;++seed) {
        auto world=start;
        world["military"]["rng_state"]=std::uint64_t(seed)*0x9e3779b97f4a7c15ULL;
        int days=0;
        auto keys=ids;
        const auto& forces=world.at("military").at("armies");
        do {
            round_at(world,++days,keys);
            if (ids.size()==3)
                keys.erase(std::remove_if(keys.begin(),keys.end(),[&](const string& id){return !standing(forces.at(id));}),keys.end());
        } while (days<120 && battle(world).at("status")=="active");
        durations.push_back(days);
        int winner=-1, survivors=0;
        bool wiped=false;
        for (int i=0;i<static_cast<int>(ids.size());++i) {
            const auto& army=forces.at(ids[i]);
            if (standing(army)) winner=i;
            if (!md::men(army)) wiped=true;
            survivors+=md::men(army);
        }
        if (battle(world).at("status")=="active") ++unresolved;
        else if (winner>=0) ++wins[winner];
        else ++double_routs;
        if (wiped) ++destroyed;
        lost+=initial-survivors;
    }
    const auto elapsed=std::chrono::duration<double>(std::chrono::steady_clock::now()-begin);
    std::sort(durations.begin(),durations.end());
    const int total=std::accumulate(durations.begin(),durations.end(),0);
    return {{"seeds",seeds},{"p10",durations[seeds/10]},{"median",durations[seeds/2]},
            {"p90",durations[seeds*9/10]},{"days",double(total)/seeds},{"loss_pct",lost*100./(initial*seeds)},
            {"left_wins",wins[0]},{"right_wins",wins[1]},{"third_wins",wins[2]},{"unresolved",unresolved},
            {"double_routs",double_routs},{"wipeouts",destroyed},{"us_per_day",elapsed.count()*1.e6/total}};
}

static void benchmark(int seeds) {
    check(seeds>0 && seeds<=10000,"Benchmark needs 1 to 10000 seeds");
    for (auto size : {3,9,15}) {
        auto sample=fixture(size,size);
        std::cout << "equal-" << size << " " << distribution(sample,seeds).dump() << std::endl;
    }
    std::cout << "six-v-three " << distribution(fixture(6,3),seeds).dump() << std::endl;
    std::cout << "three-v-six " << distribution(fixture(3,6),seeds).dump() << std::endl;
    std::cout << "Kyoto-defense " << distribution(fixture(3,3,true),seeds).dump() << std::endl;
    auto triangle=fixture();
    add_third(triangle,true);
    std::cout << "three-way " << distribution(triangle,seeds).dump() << std::endl;
}

static json saved_state(wc::Simulation& game) {
    return game.request({{"command","save"}}).at("state");
}

static void restore(wc::Simulation& game, json& input, const json& world) {
    input["command"]="load";
    input["save_json"]=json({{"format","world-conquest-godot-1"},{"state",world}}).dump();
    auto response=game.request(input);
    check(response.at("ok"),"A complete Japan campaign restores through native save_json");
}

static void march(json& army, const string& source, const string& target, int days) {
    army["province"]=source;
    army["status"]="moving";
    army["movement"]={{"source",source},{"target",target},{"departure_day",1},
                      {"arrival_day",1+days},{"travel_days",days},{"route",json::array()}};
}

// The map moves banners between towns. Contact is still resolved at a province,
// never while the banners merely share a stretch of road.
static void campaign_contact() {
    auto input=rules();
    input["command"]="start";
    wc::Simulation game;
    check(game.request(input).at("ok"),"Real Japan campaign starts");
    auto world=saved_state(game);
    check(world.at("id")=="japan_1400","Actual Japan scenario ID");
    for (const string& start : {west,south}) {
        const auto& neighbors=world.at("provinces").at(start).at("neighbors");
        check(std::find(neighbors.begin(),neighbors.end(),field)!=neighbors.end(),"Road enters Kyoto from a neighbor");
    }
    world["events"]["pending"]=json::array();
    world["military"]["armies"]=json::object();
    world["military"]["ai_war_enabled"]=false;
    world["nation"]["assignments"]=json::object();
    world["countries"][left_tag]["prestige"]=100.;
    world["day"]=world["military"]["current_day"]=4;
    const auto a=md::create(world,left_tag,south,"infantry",3);
    const auto b=md::create(world,right_tag,west,"infantry",3);
    auto& armies=world["military"]["armies"];
    const json advance={{"command","advance"},{"days",1},{"compact_snapshot",true}};
    for (const string test : {"converge","intercept","swap"}) {
        if (test=="converge") march(armies[a],south,field,5);
        if (test=="intercept") march(armies[a],field,south,10);
        if (test=="swap") march(armies[a],field,west,5);
        march(armies[b],west,field,5);
        restore(game,input,world);
        check(game.request({{"command","declare_war"},{"country",right_tag},{"casus_belli","no_cb"}}).at("ok"),
              "Armies at war before contact");
        game.request(advance);
        auto before=saved_state(game);
        check(before.at("day")==5 && before.at("military").at("battles").empty(),"No road battle before entry");
        game.request(advance);
        auto after=saved_state(game);
        const auto& forces=after.at("military").at("armies");
        check(after.at("day")==6,"Contact check at arrival day");
        if (test=="swap") {
            check(after.at("military").at("battles").empty() && md::physical(forces.at(a))==west &&
                  md::physical(forces.at(b))==field,"Simultaneous province swap leaves no shared province");
            continue;
        }
        check(battle(after).at("status")=="active" && battle(after).at("history").size()==1,"One battle on entry");
        for (const auto& key : {a,b}) {
            const auto& army=forces.at(key);
            check(army.at("status")=="engaged" && md::physical(army)==field,"Opponents fight inside Kyoto");
        }
        if (test=="intercept") {
            check(!forces.at(a).contains("movement"),"Interception cancels the unfinished outgoing move");
            continue;
        }
        wc::Simulation resumed;
        restore(resumed,input,after);
        check(battle(saved_state(resumed))==battle(after),"Loading leaves active combat unchanged");
        const json next={{"command","advance"},{"days",4},{"compact_snapshot",true}};
        game.request(next);
        resumed.request(next);
        auto direct=saved_state(game);
        auto loaded=saved_state(resumed);
        check(direct.at("day")==10 && loaded.at("day")==10,"Campaign advanced across the phase change");
        check(battle(direct)==battle(loaded) &&
              direct.at("military").at("armies")==loaded.at("military").at("armies") &&
              direct.at("military").at("rng_state")==loaded.at("military").at("rng_state"),
              "Save/load exactly preserves rolls, damage, movement and RNG");
    }
}

static bool contains_id(const json& slots, const json& id) {
    return std::find(slots.begin(),slots.end(),id)!=slots.end();
}

static void phase_clock() {
    auto world=fixture(15,15);
    auto& armies=world["military"]["armies"];
    armies["army-1"]["leader_skills"]={{"fire",2},{"shock",1}};
    armies["army-2"]["leader_skills"]={{"fire",1},{"shock",2}};
    json held;
    for (int day=1;day<=7;++day) {
        round_at(world,day);
        const auto& b=battle(world);
        const int phase_day=(day-1)%3+1;
        const string phase=day<=3 || day==7 ? "Fire" : "Shock";
        check(b.at("combat_mode")=="japan_phases" && b.at("combat_days")==day &&
              b.at("phase_length")==3 && b.at("phase_day")==phase_day && b.at("phase")==phase,
              "Fire and Shock alternate every three combat days");
        check(b.at("defender_side")==-1 && b.at("terrain_penalty")==0,"No defender on neutral open ground");
        const auto& last=b.at("history").back();
        check(last.at("round")==phase && last.at("phase_day")==phase_day,"Phase reflected in combat log");
        if (phase_day==1) held=last.at("side_dice");
        check(held.size()==2 && last.at("side_dice")==held,"Held side dice agree throughout the phase");
        auto index=md::battle_index(world,b);
        for (const auto& roll : last.at("dice")) {
            int side=index.at(roll.at("unit")).army=="army-1"?0:1;
            const auto& attacker=b.at("sides").at(side);
            int die=attacker.at("die");
            check(die>=0 && die<=9 && die==held.at(side) && roll.at("die")==die,"Each roll uses the side die");
            const int advantage=(phase=="Fire")== (side==0) ? 1 : -1;
            check(roll.at("modified")==die+advantage,"The current phase skill difference modifies the die");
            check(roll.at("damage")>=0 && roll.at("morale_damage")>=0 && roll.at("modified").is_number(),
                  "Damage is nonnegative and the modified score is recorded");
        }
        check(!last.at("dice").empty(),"Both phases produce attacks");
        int on_cards=0,inflicted=0,on_sides=0;
        for(const auto& row:b.at("daily_damage"))on_cards+=md::number(row,"men");
        for(const auto& hit:last.at("dice"))inflicted+=md::number(hit,"inflicted");
        for(const auto& summary:last.at("side_summaries"))on_sides+=md::number(summary,"losses");
        check(on_cards==inflicted && inflicted==on_sides,"Actual troop losses and damage displays agree");
        md::validate_battle_formations(world);
        const auto previous=world;
        round_at(world,day);
        check(previous==world,"A repeated tick consumes no dice or damage");
    }
    auto defended=fixture(3,3,true);
    defended["provinces"][field]["terrain"]="Mountains";
    round_at(defended,1);
    check(battle(defended).at("defender_side")==0 && battle(defended).at("terrain_penalty")==2,
          "Controller defends on mountains with the full penalty");
    for (const auto& hit : battle(defended).at("history").back().at("dice")) {
        bool attacker=md::battle_index(defended,battle(defended)).at(hit.at("unit")).army=="army-2";
        check(hit.at("modified")==md::number(hit,"die")-(attacker?2:0),"Only the attacker faces the terrain penalty");
    }
}

static void defender_guard() {
    auto site=fixture(6,6);
    auto control=site;
    control["battle_rules"]["japan_phases"]["defender_reduction"]=0.;
    const std::set<string> arriving={"army-1"};
    for(auto* world:{&site,&control})md::fight(*world,field,{"army-1","army-2"},&arriving);
    const auto& b=battle(site);
    check(b.at("defender_side")==1 && b.at("terrain_penalty")==0,"First arrival holds neutral open ground");
    const auto& rolls=b.at("history").back().at("dice");
    const auto& raw=battle(control).at("history").back().at("dice");
    bool protected_hit=false;
    const auto index=md::battle_index(site,b);
    for(std::size_t n=0;n<rolls.size();++n){
        const bool guarded=index.at(rolls[n].at("target")).army=="army-2";
        protected_hit|=guarded;
        check(std::abs(md::real(rolls[n],"morale_damage")-md::real(raw[n],"morale_damage")*(guarded?.95:1.))<1.e-8,
              "Guard reduces incoming morale damage only for the defender");
        check(guarded ? rolls[n].at("damage")<=raw[n].at("damage") : rolls[n].at("damage")==raw[n].at("damage"),
              "Guard never protects the attacker");
    }
    check(protected_hit,"Defender received incoming fire");
    auto saved=json::parse(site.dump());
    round_at(saved,2);
    check(battle(saved).at("defender_side")==1,"Defender persists across day and reload");
}

static void replacement_and_support() {
    auto world=fixture(10,9);
    round_at(world,1);
    const auto& side=battle(world).at("sides").front();
    check(side.at("reserve").size()==1,"Tenth infantry starts in reserve");
    const auto spare=side.at("reserve").front();
    const auto broken=side.at("front").at(4);
    auto& regs=world["military"]["armies"]["army-1"]["regiments"];
    auto index=md::battle_index(world,battle(world));
    check(std::abs(md::real(regs.at(index.at(spare).index),"morale")-.995)<1.e-8,
          "Reserve fatigue costs half a percentage point");
    regs.at(index.at(broken).index)["morale"]=0.;
    round_at(world,2);
    const auto& fresh=battle(world).at("sides").front();
    check(fresh.at("reserve").empty() && contains_id(fresh.at("front"),spare) &&
          contains_id(fresh.at("retreated"),broken),"A reserve replaces the broken front regiment");
    md::validate_battle_formations(world);

    auto supported=fixture(4,3);
    auto& army=supported["military"]["armies"]["army-1"];
    army["regiments"].back()["unit"]="artillery";
    md::update(army);
    round_at(supported,1);
    bool rear=false, shield=false;
    const auto& b=battle(supported);
    for (const auto& roll : b.at("history").back().at("dice")) {
        rear|=roll.at("rear").get<bool>();
        shield|=roll.at("supported").get<bool>();
    }
    check(b.at("sides").front().at("supported")==1 && rear && shield,
          "Rear artillery attacks and shields the infantry in its column");

    auto wider=fixture(9,1);
    round_at(wider,1);
    int attacks=0, flankers=0;
    for (const auto& roll : battle(wider).at("history").back().at("dice")) {
        if (roll.at("target")!="reg-10") continue;
        ++attacks;
        if (roll.at("flanking")) ++flankers;
    }
    check(attacks==3 && flankers==2,"Only the facing infantry and its two neighbors can hit a lone regiment");
    auto mounted=fixture(5,1);
    auto& cavalry=mounted["military"]["armies"]["army-1"];
    for (auto& r : cavalry["regiments"]) r["unit"]="cavalry";
    md::update(cavalry);
    round_at(mounted,1);
    check(battle(mounted).at("history").back().at("dice").size()==6,
          "Mounted regiments two columns away can also attack");
}

static void coalition(bool all_hostile) {
    auto world=fixture(3,all_hostile?3:6);
    auto& military=world["military"];
    const auto third=add_third(world,all_hostile);
    if (all_hostile) {
        auto& weak=military["armies"]["army-1"];
        for (auto& r : weak["regiments"]) { r["men"]=175; r["morale"]=.001; }
        md::update(weak);
    }
    const auto& forces=military.at("armies");
    vector<string> keys={"army-1","army-2",third};
    for (int day=1;day<=120;++day) {
        round_at(world,day,keys);
        md::validate_battle_formations(world);
        const auto& b=battle(world);
        check(b.at("sides").size()==(all_hostile?3:2),"Separate enemies, group cobelligerents");
        const auto& last=b.at("history").back();
        for (const auto& roll : last.at("dice")) {
            const auto& snap=b.at("unit_snapshot");
            check(md::war(world,snap.at(roll.at("unit")).at("owner"),snap.at(roll.at("target")).at("owner")),
                  "No attacks against allies");
        }
        for (const auto& side : b.at("sides")) {
            int casualties=0;
            for (const auto& member : side.at("tags")) casualties+=md::number(last.at("losses"),member);
            check(casualties==side.at("losses_today"),"Side totals include rout losses exactly once");
        }
        if (b.at("status")=="resolved") break;
        keys.erase(std::remove_if(keys.begin(),keys.end(),[&](const string& id){return !standing(forces.at(id));}),keys.end());
    }
    const auto& b=battle(world);
    check(b.at("status")=="resolved","Coalitions and multi-way wars finish");
    for (const auto& army : forces.items()) {
        const auto victim=army.value().at("owner").get<string>();
        const int loss=b.at("initial_men").at(army.key()).get<int>()-md::men(army.value());
        int credited=0, logged=0;
        for (const auto& war : military.at("wars")) credited+=md::number(war.at("casualties"),victim);
        for (const auto& day : b.at("history")) logged+=md::number(day.at("losses"),victim);
        check(loss==credited && loss==logged && loss==md::number(world.at("countries").at(victim),"military_losses"),
              "Bilateral credit and history account for every casualty precisely once");
    }
    for (const auto& entry : military.at("wars").items()) {
        const auto& war=entry.value();
        const int net=md::number(war.at("casualties"),war.at("b"))-md::number(war.at("casualties"),war.at("a"));
        check(std::abs(md::real(war,"battle_score")*100-net)<1.e-6,"War score matches casualty shares exactly");
        for (const auto& victim : war.at("casualties").items()) {
            int ledger=0;
            for (const auto& day : b.at("history"))
                ledger+=md::number(md::object(day.at("wars"),entry.key()),victim.key());
            check(ledger==victim.value(),"Per-war record matches logged casualties including pursuit");
        }
    }
}

static void morale_break() {
    auto world=fixture(3,3);
    auto& army=world["military"]["armies"]["army-1"];
    for (auto& r : army["regiments"]) r["morale"]=.001;
    round_at(world,1);
    const auto& b=battle(world);
    check(b.at("status")=="resolved" && b.at("routs").size()==1,"Broken side flees on the day of collapse");
    check(md::routed(army) && army.at("movement").at("target")==south && md::men(army)>0,
          "Surviving men return to their own capital");
    const auto& side=b.at("sides").front();
    check(side.at("morale")==0 && side.at("morale_change")<0 && side.at("men")==md::men(army),
          "Morale collapse and remaining men are visible");
    check(600-md::men(army)==side.at("losses_today"),"Daily loss includes pursuit");
    const int arrival=army.at("movement").at("arrival_day");
    world["day"]=arrival;
    wc::military_tick(world,arrival);
    check(!md::routed(army) && md::physical(army)==south && md::morale(army)>=.25,
          "Routed survivors rally on arrival without rejoining the old battle");
}

static void legacy_scenarios() {
    // Same native fixture, changing only scenario ID. These exact day-one
    // values were recorded with the legacy resolver prior to Japan phases.
    for (const string id : {"world_1400","north_america"}) {
        auto world=fixture();
        world["id"]=id;
        round_at(world,1);
        const auto& b=battle(world);
        const auto& h=b.at("history").front();
        check(!b.contains("phase") && h.at("round")=="Daily combat" && h.at("time_of_day")=="Morning" &&
              h.at("time_roll")==3 && h.at("losses").at(left_tag)==130 && h.at("losses").at(right_tag)==156,
              "Old daily die and losses are preserved outside Japan");
        if (id=="world_1400") {
            world["id"]="japan_1400";
            round_at(world,2);
            const auto& updated=battle(world);
            check(updated.at("history").size()==2 && updated.at("history").front().at("time_roll")==3 &&
                  updated.at("phase")=="Fire" && updated.at("phase_day")==1 && !updated.contains("time_of_day"),
                  "An existing Japan battle keeps legacy history and starts the new clock on contact");
        }
    }
}

static void close_decisions() {
    // All regiments break at exactly the same fraction of the day. The saved
    // RNG must decide this once, independent of record insertion order.
    auto tie=fixture();
    for (auto& army : tie["military"]["armies"])
        for (auto& r : army["regiments"]) r["morale"]=.001;
    tie["battle_rules"]["japan_phases"]["morale_damage"]=0.;
    const auto draws=distribution(tie,64);
    check(draws.at("double_routs")==0 && draws.at("unresolved")==0 &&
          draws.at("left_wins")>10 && draws.at("right_wins")>10,"An exact morale tie leaves one side holding the field");
    auto replay=json::parse(tie.dump());
    round_at(tie,1);
    round_at(replay,1);
    check(battle(tie)==battle(replay) && battle(tie).at("routs").size()==1,"Tie-break and casualties replay exactly");

    auto triple=fixture();
    add_third(triple,true);
    const auto result=distribution(triple,96);
    check(result.at("double_routs")==0 && result.at("unresolved")==0,"Three equally matched enemies finish cleanly");
    for (const string key : {"left_wins","right_wins","third_wins"})
        check(result.at(key)>10 && result.at(key)<60,"Third-party attacks do not systematically favor a side index");
}

static void voluntary_retreat() {
    auto world=fixture(3,3,true);
    auto& army=world["military"]["armies"]["army-1"];
    check(!wc::military_retreat(world,left_tag,"army-1").at("ok").get<bool>(),"Stationary armies cannot retreat");
    world["day"]=2;
    wc::military_tick(world,2);
    check(army.at("status")=="engaged","Withdrawal fixture begins in contact");
    for (auto& r : army["regiments"]) r["morale"]=.10;
    check(wc::military_retreat(world,left_tag,"army-1").at("ok"),"Can leave even on the first Fire day");
    check(md::routed(army) && army.at("movement").at("target")==south && army.at("movement").at("voluntary"),
          "Voluntary retreat heads to the safe neighboring province");
    int arrival=army.at("movement").at("arrival_day"), survivors=md::men(army);
    world["day"]=3;
    wc::military_tick(world,3);
    check(battle(world).at("status")=="resolved" && md::men(army)==survivors,"No extra fight after leaving");
    world["day"]=arrival;
    wc::military_tick(world,arrival);
    check(!md::routed(army) && md::physical(army)==south && md::morale(army)<.25,"No free rally for a voluntary retreat");

    auto capital=fixture(3,3,true);
    capital["countries"][left_tag]["capital"]=field;
    auto& garrison=capital["military"]["armies"]["army-1"];
    for (auto& r : garrison["regiments"]) r["morale"]=.001;
    round_at(capital,1);
    check(md::routed(garrison) && garrison.at("movement").at("target")==south,
          "Broken garrison retreats out of a contested capital when possible");
}

static void state_and_modifiers() {
    auto world=fixture(3,3);
    round_at(world,1);
    for (const string bad : {"phase","combat_days","phase_day","phase_length","die"}) {
        auto copy=world;
        auto& b=copy["military"]["battles"][field];
        if (bad=="die") b["sides"][0]["die"]=10;
        else if (bad=="phase") b[bad]="Shock";
        else b[bad]=0;
        bool rejected=false;
        try { md::validate_battle_formations(copy); }
        catch (const std::invalid_argument&) { rejected=true; }
        check(rejected,"Invalid saved clock or out-of-range die rejected");
    }
    auto compare=[](int funding,int tradition,json tech) {
        auto test=fixture();
        auto& own=test["countries"][left_tag];
        own["budget"]["army_maintenance"]=funding;
        own["tradition"]=tradition;
        own["technologies"]=tech;
        round_at(test,1);
        auto sides=battle(test).at("sides");
        return std::pair<double,double>(sides[0].at("morale"),sides[1].at("morale"));
    };
    const auto base=compare(75,0,json::array());
    check(compare(100,0,json::array()).first>base.first && compare(0,0,json::array()).first<base.first,
          "At identical rolls, maintenance affects morale resistance");
    const auto tradition=compare(75,100,json::array());
    check(tradition.first>base.first && tradition.second<base.second,"Tradition helps morale and offense");
    check(compare(75,0,json::array({"metallurgy"})).second<base.second,"Metallurgy increases offensive pressure");
    check(compare(75,0,json::array({"military_engineering"})).first>base.first,"Engineering reduces incoming pressure");
}

int main(int argc, char** argv) try {
    if (argc>1 && string(argv[1])=="--benchmark") {
        benchmark(argc>2 ? std::stoi(argv[2]) : 256);
        return 0;
    }
    phase_clock();
    defender_guard();
    replacement_and_support();
    campaign_contact();
    coalition(false);
    coalition(true);
    close_decisions();
    voluntary_retreat();
    state_and_modifiers();
    morale_break();
    legacy_scenarios();
    std::cout << "PASS " << checks << " Japan combat checks\n";
} catch (const std::exception& e) {
    std::cerr << "FAIL " << e.what() << '\n';
    return 1;
}
