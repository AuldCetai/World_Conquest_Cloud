"""Location-owned environmental rules; game runtime has no GIS dependencies."""
import math
TERRAIN_TRAVEL={'Plains':.8,'Hills':1.1,'Highlands':1.25,'Mountains':1.6,'Desert':1.25,'Marshland':1.5,'Savanna':.9,'Ocean':1.}
VEGETATION_TRAVEL={'Grassland':1.,'Sparse':1.,'Shrubland':1.05,'Forest':1.15,'Jungle':1.4,'Wetland':1.35,'Tundra':1.2,'None':1.,'Farmlands':.95}
def location_multiplier(terrain,vegetation):
    return TERRAIN_TRAVEL[terrain]*VEGETATION_TRAVEL[vegetation]
def edge_days(base,source,destination):
    return max(1,math.ceil(base*(location_multiplier(*source)+location_multiplier(*destination))/2-1e-9))
