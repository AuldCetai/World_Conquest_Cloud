#include "native_test_support.hpp"
namespace md=wc::military_detail;
static json visible(const json& w,const std::string& aid){auto snapshot=wc::intelligence_view(w,"JASH");for(const auto& a:snapshot["armies"])if(a["id"]==aid)return a;return json::object();}
int main()try{
 auto in=rules();in["command"]="start";wc::Simulation sim;check(sim.request(in).value("ok",false),"Start maintained Japan");auto w=sim.request({{"command","save"}})["state"];
 std::string aid;for(const auto& a:w["military"]["armies"].items())if(a.value()["owner"]=="JASH"){aid=a.key();break;}
 w["day"]=100;auto one=wc::nation_hire_general(w,in["nation_rules"],"JASH",100)["general"].get<std::string>();auto two=wc::nation_hire_general(w,in["nation_rules"],"JASH",100)["general"].get<std::string>();
 auto& army=w["military"]["armies"][aid];army["status"]="stationed";army.erase("general_id");w["nation"]["assignments"].erase(aid);
 auto debug=wc::nation_assign_general(w,in["nation_rules"],"JASH",aid,one);if(!debug.value("ok",false))std::cerr<<debug.dump()<<" army="<<aid<<" first="<<one<<" second="<<two<<"\n";check(debug.value("ok",false),"Assign available commander");
 check(wc::nation_assign_general(w,in["nation_rules"],"JASH",aid,two).value("ok",false),"Replace commander");check(w["nation"]["leaders"][one]["available_after_day"]==145,"Dismissal imposes exact 45-day cooldown");
 auto before=w;check(!wc::nation_assign_general(w,in["nation_rules"],"JASH",aid,one).value("ok",false)&&w==before,"Cooldown rejection is atomic");
 w["day"]=144;check(!wc::nation_assign_general(w,in["nation_rules"],"JASH",aid,one).value("ok",false),"Day 44 still unavailable");w["day"]=145;check(wc::nation_assign_general(w,in["nation_rules"],"JASH",aid,one).value("ok",false),"Day 45 available");
 auto unchanged=w;check(wc::nation_assign_general(w,in["nation_rules"],"JASH",aid,one).value("ok",false)&&unchanged==w,"Assigning same commander is idempotent");
 auto copy=army;copy.erase("general_id");w["military"]["armies"]["other"]=copy;before=w;check(!wc::nation_assign_general(w,in["nation_rules"],"JASH","other",one).value("ok",false)&&before==w,"Cannot bypass dismissal by transferring an assigned commander");
 auto survivor=w;survivor["military"]["armies"][aid]["status"]="destroyed";survivor["military"]["armies"][aid]["regiments"]=json::array();check(wc::nation_summary(survivor,in["nation_rules"],"JASH")["leaders"][one]["assigned_army"]=="","Destroyed armies do not occupy the general picker");check(wc::nation_assign_general(survivor,in["nation_rules"],"JASH","other",one).value("ok",false)&&!survivor["nation"]["assignments"].contains(aid),"Surviving general can command again after army loss without a stale transfer block");
 auto& person=w["people"]["records"][w["nation"]["leaders"][one]["person_id"].get<std::string>()];
 for(int skill=0;skill<=6;++skill){person["skills"]["military"]=skill;check(visible(w,aid).value("general_stars",-1)==(skill+1)/2,"Personal skill 0..6 maps to 0..3 stars");}
 army["owner"]="JUES";before=w;auto seen=visible(w,aid);check(!seen.empty()&&!seen["known_strength"].get<bool>()&&seen.contains("general_stars")&&!seen.contains("men")&&!seen.contains("general_id"),"Visible foreign command rating does not reveal strength/identity");check(before==w,"Star projection is read-only");
 auto hidden=w;hidden["military"]["armies"][aid]["province"]="UNKNOWN";check(visible(hidden,aid).empty(),"No badge metadata for hidden armies");army["owner"]="JASH";
 auto retired=w;retired["nation"]["leaders"][one]["retired"]=true;check(visible(retired,aid)["general_stars"]==0,"Retired commander contributes no stars");
 // Contract mark blocks even a same-family replacement, independently of a company lookup.
 w["day"]=200;army["regiments"][0]["ronin_company"]="contract-test";before=w;check(!wc::nation_assign_general(w,in["nation_rules"],"JASH",aid,two).value("ok",false)&&before==w,"Ronin command cannot be changed");
 auto encoded=json::parse(w.dump());check(encoded["nation"]["leaders"][two]["available_after_day"]==190,"Cooldown persists through serialization");
 // Same mechanism on the other two maintained settings, without Japanese services.
 for(const auto& map:{"world_1400","north_america"}){auto test=w;test["id"]=map;test.erase("ronin_court");test["military"]["armies"][aid]["regiments"][0].erase("ronin_company");check(wc::nation_assign_general(test,in["nation_rules"],"JASH",aid,two).value("ok",false),"Shared command rules enabled on regional maps");}
 std::cout<<"PASS "<<checks<<" focused command/star checks\n";return 0;
}catch(const std::exception& e){std::cerr<<"FAIL "<<e.what()<<" after "<<checks<<" checks\n";return 1;}
