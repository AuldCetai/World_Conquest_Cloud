#pragma once
#include <nlohmann/json.hpp>
#include <algorithm>
#include <cmath>
#include <stdexcept>
#include <string>
#include <set>
#include "frontier.hpp"

namespace wc::jp_shogunate {
using json=nlohmann::json;
inline constexpr const char *kyoto="JPN-000632";
inline constexpr int force_bonus=1800;
inline constexpr int tariff_pct=2;
inline bool japanese_capital(const json& w,const std::string& tag){
    const auto countries=w.find("countries"),provinces=w.find("provinces");
    if(countries==w.end()||provinces==w.end()||!countries->contains(tag))return false;
    const auto& c=countries->at(tag);const auto capital=c.find("capital");
    if(capital==c.end()||!capital->is_string())return false;
    const auto home=provinces->find(capital->get<std::string>());
    if(home==provinces->end())return false;
    static const std::set<std::string> regions={"Hokkaido","Tohoku","Kanto","Chubu","Kansai","Chugoku","Shikoku","Kyushu and islands","Japan"};
    return regions.count(home->value("region",std::string{}))>0;
}

// The office follows title to Kyoto, not an army's temporary occupation.
// Resolving against the map also handles annexations and older campaigns.
inline std::string holder(const json& world) {
    if(world.value("id",std::string{})!="japan_1400") return {};
    const auto provinces=world.find("provinces");
    const auto countries=world.find("countries");
    if(provinces==world.end() || countries==world.end())return {};
    const auto model=world.find("ronin_court");
    if(model!=world.end() && model->contains("court") && model->at("court").contains("title_holder")){
        const auto tag=model->at("court").value("title_holder",std::string{});
        if(tag.empty()||tag=="Neutral"||!countries->contains(tag))return {};
        // Most callers are bilateral opinion checks. A valid home seat proves
        // survival immediately. During a capital transfer retain the full scan.
        const auto& country=countries->at(tag);
        if(country.contains("capital") && country.at("capital").is_string()){
            const auto home=provinces->find(country.at("capital").get_ref<const std::string&>());
            if(home!=provinces->end() && home->value("habitable",false) &&
               !home->value("water",false) && home->value("owner",std::string{})==tag)return tag;
        }
        for(const auto& p:*provinces)if(p.value("habitable",false)&&!p.value("water",false)&&p.value("owner",std::string{})==tag)return tag;
        return {};
    }
    const auto seat=provinces->find(kyoto);
    if(seat==provinces->end() || !seat->value("habitable",false))return {};
    const auto tag=seat->value("owner",std::string{});
    return tag.empty() || tag=="Neutral" || !countries->contains(tag) ? std::string{} : tag;
}

// Each clan gets one field army. The capital's barracks are sized in the
// campaign start path so all clans can order at least one further regiment.
inline int opening_regiments(int holdings,bool shogun) {
    if(shogun)return 3+force_bonus/200;
    return holdings<=6 ? 2 : holdings<=15 ? 3 : holdings<=29 ? 4 : 5;
}

// A levy on production and positive trade, before tax/budget multipliers.
// Only the clan's own market receipts count. Posting the sum of the actual
// rounded assessments keeps transfers zero-sum to the last copper.
inline long long charge_cents(const json& row) {
    const double income=row.value("income",0.);
    if(!std::isfinite(income) || std::abs(income)>1.e15)
        throw std::invalid_argument("Invalid tariff basis.");
    return std::llround(std::max(0.,income)*tariff_pct);
}
inline void assess(const json& world,json& owners) {
    const auto tag=holder(world);
    if(tag.empty() || !owners.contains(tag))return;
    long long total=0;
    int count=0;
    for(auto& [clan,row]:owners.items()) {
        // Joseon and the Ming commanderies are outside the bakufu levy.
        if(clan==tag || clan=="Neutral" || ((clan=="JJOS" || frontier::external_realm(world,clan))&&!japanese_capital(world,clan)))continue;
        const auto due=charge_cents(row);
        row["shogun_tariff"]=-due/100.;
        total+=due;
        if(due>0)++count;
    }
    owners.at(tag)["shogun_tariff"]=total/100.;
    for(auto& [clan,row]:owners.items()) {
        if(clan=="Neutral" || ((clan=="JJOS" || frontier::external_realm(world,clan))&&!japanese_capital(world,clan)))continue;
        row["shogun_tag"]=tag;
        row["shogun_payers"]=count;
    }
}

// An annexation can fall between the first-day assessment and the clan's
// staggered payday. Close its share once, otherwise skipping its now-empty
// estate would mint (or destroy) gold on the other side of the transfer.
inline void close_estate(json& world,const std::string& tag) {
    if(world.value("id",std::string{})!="japan_1400" || !world.contains("economy"))return;
    auto& ledger=world.at("economy");
    if(!ledger.contains("frozen") || !ledger.at("frozen").contains(tag) || !ledger.contains("paid"))return;
    const auto& row=ledger.at("frozen").at(tag);
    auto& paid=ledger.at("paid");
    if(!row.contains("shogun_tariff") || std::find(paid.begin(),paid.end(),tag)!=paid.end())return;
    auto& country=world.at("countries").at(tag);
    country["treasury"]=std::round((country.value("treasury",0.)+row.at("shogun_tariff").get<double>())*100.)/100.;
    paid.push_back(tag);
}

// A title change during the month only affects the next assessment. Validate
// against the recorded recipient, since today's Kyoto owner can be different.
inline void validate(const json& rows, const json& world = json()) {
    std::string recipient;
    int count=0;
    long long total=0;
    for(const auto& [clan,row]:rows.items()) {
        if(!row.contains("shogun_tag"))continue; // old saves
        if(!row.at("shogun_tag").is_string() || !row.contains("shogun_tariff") ||
           !row.at("shogun_tariff").is_number() || !row.contains("shogun_payers") ||
           !row.at("shogun_payers").is_number_integer())
            throw std::invalid_argument("Invalid shogunate receipt.");
        const auto& tag=row.at("shogun_tag").get_ref<const std::string&>();
        if(tag.empty() || tag=="Neutral" || clan=="Neutral" || !rows.contains(tag) ||
           (frontier::external_realm(world,clan)&&!japanese_capital(world,clan)) || (frontier::external_realm(world,tag)&&!japanese_capital(world,tag)) ||
           (!recipient.empty() && recipient!=tag))
            throw std::invalid_argument("Invalid shogunate recipient.");
        recipient=tag;
        if(clan==tag)continue;
        const auto due=charge_cents(row);
        if(row.at("shogun_tariff").get<double>()!=-due/100.)
            throw std::invalid_argument("Invalid shogunate contribution.");
        total+=due;
        if(due>0)++count;
    }
    if(recipient.empty())return;
    for(const auto& [clan,row]:rows.items()) {
        if(clan!="Neutral" && clan!="JJOS" && !frontier::external_realm(world,clan) && (!row.contains("shogun_tag") || row.at("shogun_payers")!=count))
            throw std::invalid_argument("Incomplete shogunate ledger.");
    }
    if(rows.at(recipient).at("shogun_tariff").get<double>()!=total/100.)
        throw std::invalid_argument("Unbalanced shogunate tariffs.");
}
} // namespace wc::jp_shogunate
