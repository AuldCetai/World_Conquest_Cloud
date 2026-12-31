#include "native_test_support.hpp"
namespace md=wc::military_detail;
int main()try{
 auto w=read("data/scenarios/japan_1400/campaign_frontier.json");
 const auto data=read("data/regions/ming/frontier.json");
 w["day"]=1;
 auto& ps=w["provinces"];
 int guards=0,passes=0,first=0;
 for(const auto& [id,p]:ps.items())if(p.contains("ming_wall")){
   ++guards;
   const bool gate=p["ming_wall"].at("gate");
   passes+=gate;
   if(md::ming_wall_rating(w,p)!=int(gate))throw std::runtime_error("Wrong opening grade for "+id);
   if(md::str(p["ming_wall"],"name")=="Liaoxi Watch")++first;
 }
 check(guards==95&&passes==14,"Opening posts and passes");
 auto& gate=ps.at(data["gates"]["Juyong Pass"]["pid"].get<std::string>());
 auto& west=ps.at(data["gates"]["Jiayu Pass"]["pid"].get<std::string>());
 auto& east=ps.at(data["gates"]["Liaoxi Watch"]["pid"].get<std::string>());
 auto year=[&](int date){w["date"]={{"year",date},{"month",1},{"day",1}};};
 year(1435);check(md::ming_wall_rating(w,east)==1&&md::ming_wall_rating(w,gate)==1,"No extended defenses before 1436");
 year(1436);check(md::ming_wall_rating(w,east)==2&&md::ming_wall_rating(w,gate)==1,"First northeastern extension");
 year(1465);check(md::ming_wall_rating(w,west)==2&&md::ming_wall_rating(w,gate)==2,"First buildout");
 year(1522);check(md::ming_wall_rating(w,west)==3&&md::ming_wall_rating(w,gate)==3,"Strengthening");
 year(1567);check(md::ming_wall_rating(w,west)==4&&md::ming_wall_rating(w,gate)==4&&md::ming_wall_rating(w,east)==2,"Survey cap");
 auto post=gate;post["buildings"]["Fort"]=0;check(md::ming_wall_rating(w,post)==0,"No Fort");
 post=gate;post["controller"]="JASH";check(md::ming_wall_rating(w,post)==0,"Occupation");
 post=gate;post["agent_fort_weakened_until"]=2;check(md::ming_wall_rating(w,post)==0,"Sabotage");
 post=gate;post["urban"]=0;post["rural"]=0;check(md::ming_wall_rating(w,post)==0,"No residents");
 const auto id=md::str(gate,"id");
 auto& unit=w["military"]["garrisons"][id];
 unit={{"owner",md::controller(gate)},{"regiments",json::array()}};
 check(md::ming_wall_rating(w,gate)==0,"Empty garrison");
 unit["regiments"].push_back({{"men",100}});check(md::ming_wall_rating(w,gate)==4,"Garrison returned");
 unit["owner"]="JASH";check(md::ming_wall_rating(w,gate)==0,"Hostile garrison");
 unit["owner"]=md::controller(gate);
 auto& visible=w["intelligence"]["observers"]["JMNG"]["visible"];visible=json::array({id});
 auto info=wc::intelligence_view(w,"JMNG",false);
 check(info.at("ming_wall_ratings").size()==1&&info.at("ming_wall_ratings").at(id)==4,"Snapshot reveals no hidden posts");
 visible=json::array();check(wc::intelligence_view(w,"JMNG",false).at("ming_wall_ratings").empty(),"Loss of sight");
 std::cout<<checks<<" Ming frontier checks passed; "<<guards<<" districts, "<<passes<<" gates, "<<first<<" early northeastern sites\n";
 return 0;
}catch(const std::exception& e){std::cerr<<e.what()<<"\n";return 1;}
