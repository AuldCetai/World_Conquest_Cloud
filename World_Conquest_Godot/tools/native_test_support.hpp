#pragma once
#include "../native/simulation.hpp"
#include <fstream>
#include <iostream>
using wc::json;
int checks=0;
void check(bool value,const char* message) {if(!value)throw std::runtime_error(message);++checks;}
json read(const std::string& path){std::ifstream input(path);if(!input)throw std::runtime_error(path);return json::parse(input);}
json rules() {
    return {{"battle_rules",read("data/content/battle_rules.json")},{"country_rules",read("data/content/country_governance.json")},{"world_systems_rules",read("data/content/world_systems.json")},{"economy_rules",read("data/content/trade_type_1.json")},{"construction_rules",read("data/content/construction.json")},
        {"content_rules",read("data/content/wc_content.json")},{"nation_rules",read("data/content/nation_systems.json")},
        {"event_rules",{{"secret_objectives",json::array()},{"global_events",json::array()},{"player_events",json::array()}}},
        {"goods_rules",read("data/content/trade_goods.json")},{"war_rules_json",read("data/content/casus_belli.json").dump()},
        {"map",read("data/scenarios/japan_1400/map.json")},{"country","JASH"},{"seed",235}};
}
