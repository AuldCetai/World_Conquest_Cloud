#pragma once
#include "japan_landforms.hpp"
#include <algorithm>
#include <string>

namespace wc::jp_land_use {
// Only surveyed sites have terrain limits. The primary export is independent
// of local building stone, so a wooded ridge can support a working quarry.
inline bool has_deposit(const std::string& good) {
    return good=="iron" || good=="copper" || good=="silver" || good=="gold" ||
           good=="gems" || good=="coal" || good=="saltpeter" || good=="salt" || good=="clay" || good=="stone";
}

struct Site {
    const char* name;
    int farms;
    int vineyards;
    int mines;
    int opening_mines;
    bool quarry;
    bool no_space=false;
    int cap(const std::string& building) const {
        return building=="Farm" ? farms : building=="Wineyard" ? vineyards : mines;
    }
};
inline bool applies(const std::string& building) {
    return building=="Farm" || building=="Wineyard" || building=="Mine";
}

inline Site survey(const std::string& id,const std::string& terrain,bool farmland,
                   int agriculture,const std::string& good) {
    const auto relief=jp_landforms::lookup(id);
    if(relief.mean_m<0) return {nullptr,0,0,0,0,false};
    // A flat valley in a mountain province retains arable land. Conversely,
    // a province classified by its coastal town may contain a vast upland.
    const int score=relief.rough_pct/2 + relief.high_pct/3 + std::min(35,relief.mean_m/20)
                  + (terrain=="Mountains" ? 15 : terrain=="Hills" ? 5 : 0);
    // The survey found no safe hillside footprint between shore and town
    // south of Miyake and Hachijo. A handful of steep coastal DEM cells
    // would otherwise classify both tiny islands as high alpine quarries.
    const bool islet=id=="JPN-000500" || id=="JPN-000656";
    const int band=islet ? 1 : (score>=62 || (terrain=="Mountains" && score>=44)) ? 3 :
                   (score>=38 || terrain=="Mountains") ? 2 : score>=18 ? 1 : 0;
    constexpr const char* names[]={"Lowlands","Foothills","Uplands","High mountains"};
    constexpr int arable[]={35,29,23,17};
    constexpr int mines[]={3,5,8,12};
    constexpr int starting[]={0,0,1,3};
    const int extra=std::clamp(agriculture,0,5)+(farmland ? 2 : 0);
    const bool mineral=!islet && has_deposit(good);
    const bool quarry=!mineral && band>=2;
    return {islet ? "Coastal islet" : names[band],std::min(40,arable[band]+extra),5-band,
            mineral ? mines[band]+2 : quarry ? mines[band] : 0,
            starting[band],quarry,islet};
}
} // namespace wc::jp_land_use
