#pragma once
#include "world_systems.hpp"
namespace wc::advisor_types {
using systems::json;using systems::obj;using systems::num;using systems::text;
inline const std::vector<std::string>& names(){static const std::vector<std::string> n={"steward","quartermaster","negotiator","factor","chancellor","logistician"};return n;}
inline json bonus(const json& p,double weight=1.){
 const auto& s=obj(p,"skills");const auto type=text(p,"advisor_trait");double income=0,trade=0,upkeep=0,decay=0;
 if(type=="steward")income=1+num(s,"administrative");
 else if(type=="quartermaster")upkeep=-1-num(s,"military");
 else if(type=="factor")trade=1+num(s,"diplomatic");
 else if(type=="chancellor"){income=.5*(1+num(s,"administrative"));decay=.025*(1+num(s,"diplomatic"));}
 else if(type=="logistician"){upkeep=-.5*(1+num(s,"military"));trade=.5*(1+num(s,"administrative"));}
 else decay=.05*(1+num(s,"diplomatic"));
 return {{"income",income*weight},{"trade",trade*weight},{"upkeep",upkeep*weight},{"decay",decay*weight}};
}
}
