"""Refresh the district seat table for the early Ming game map. Offline inputs
are described in data/regions/ming/SOURCES.md. Do not reorder shipped IDs."""
import csv, json, math, sys, re, zipfile
from pathlib import Path
import numpy as np
from scipy.spatial import cKDTree
import shapely as g
from shapely.geometry import shape

HERE=Path(__file__).resolve().parents[1]
OUT=HERE/'data/regions/ming'
SX=3000/17.8
SY=2400/16.1
COUNT=5071
def project(ll):
    return (np.asarray(ll)-[128.5,45.8])*[SX,-SY]
def unproject(p):
    return np.asarray(p)/[SX,-SY]+[128.5,45.8]
def read(path):return json.loads(Path(path).read_text('utf8'))
def save(path,data):Path(path).write_text(json.dumps(data,ensure_ascii=False,separators=(',',':'))+'\n','utf8')
def land_shape():
    return g.transform(shape(read(OUT/'terrain_coast.geojson')),project)

# Command seats followed by major cities, fortresses, ports and historic toponyms.
# JMNG is the imperial demesne. Other tags are the regional game factions.
REALMS=[
('JMNG','Ming Empire','Nanjing',118.79,32.06,'#c9432f','Zhu Yunwen','Zhu','Southern Zhili'),
('JM01','Yan','Beiping',116.39,39.91,'#b05642','Zhu Di','Zhu','Beiping'),
('JM02','Liaodong','Liaoyang',123.18,41.27,'#ca7448','Liaodong Commander','Han','Liaodong'),
('JM03','Jin','Taiyuan',112.55,37.87,'#ab4947','Zhu Jixi','Zhu','Shanxi'),
('JM04','Qin',"Xi'an",108.94,34.26,'#d58b39','Zhu Shangbing','Zhu','Shaanxi'),
('JM05','Gansu','Ganzhou',100.45,38.93,'#b88647','Hexi Commander','Song','Hexi Corridor'),
('JM06','Lu','Jinan',117.01,36.66,'#cc5e36','Shandong Governor','Zhao','Shandong'),
('JM07','Zhongyuan','Kaifeng',114.35,34.80,'#c27b4f','Henan Governor','Li','Henan'),
('JM08','Chu','Wuchang',114.32,30.54,'#ac3d39','Zhu Zhen','Zhu','Huguang'),
('JM09','Shu','Chengdu',104.07,30.66,'#c55538','Zhu Chun','Zhu','Sichuan'),
('JM10','Dian','Kunming',102.71,25.04,'#b87a54','Mu Sheng','Mu','Yunnan'),
('JM11','Guizhou Guard','Guizhou',106.71,26.58,'#c37f38','Frontier Commander','Yang','Guizhou'),
('JM12','Guangxi','Guilin',110.29,25.27,'#bb5947','Guangxi Governor','Wei','Guangxi'),
('JM13','Yue','Guangzhou',113.26,23.13,'#da784b','Guangdong Governor','Chen','Guangdong'),
('JM14','Gan','Nanchang',115.89,28.68,'#cf6737','Jiangxi Governor','Xu','Jiangxi'),
('JM15','Min','Fuzhou',119.30,26.08,'#b54035','Fujian Governor','Lin','Fujian'),
('JM16','Wu','Hangzhou',120.16,30.25,'#d78445','Zhejiang Governor','Shen','Zhejiang')]
POSTAL={'BJ':1,'TJ':1,'HB':1,'LN':2,'JL':2,'SX':3,'SA':4,'NX':4,'GS':5,'QH':5,'SD':6,'HE':7,'HU':8,'HN':8,'SC':9,'CQ':9,'YN':10,'GZ':11,'GX':12,'GD':13,'HA':13,'JX':14,'FJ':15,'ZJ':16,'AH':0,'JS':0,'SH':0}
ANCHORS="""Fengyang 117.56 32.87
Suzhou 120.62 31.32
Huai'an 119.15 33.50
Yangzhou 119.43 32.39
Zhenjiang 119.45 32.20
Changzhou 119.96 31.78
Wuxi 120.30 31.57
Songjiang 121.22 31.01
Shanghai 121.48 31.23
Huizhou 118.42 29.87
Luzhou 117.28 31.87
Anqing 117.05 30.52
Xuzhou 117.18 34.26
Ningguo 118.75 30.95
Ningbo 121.55 29.87
Jiaxing 120.75 30.75
Shaoxing 120.58 30.00
Wenzhou 120.65 28.01
Jinhua 119.65 29.08
Quzhou 118.88 28.94
Quanzhou 118.59 24.91
Zhangzhou 117.65 24.51
Yanping 118.18 26.64
Jian'an 118.30 27.03
Jingdezhen 117.21 29.29
Jiujiang 116.00 29.70
Ganzhou-Fu 114.94 25.84
Ji'an 114.99 27.12
Changsha 112.98 28.20
Hengzhou 112.61 26.90
Yuezhou 113.12 29.37
Changde 111.69 29.04
Jingzhou 112.24 30.34
Xiangyang 112.14 32.04
Hanyang 114.24 30.56
Chaozhou 116.62 23.66
Shaozhou 113.59 24.81
Zhaoqing 112.46 23.05
Qiongzhou 110.36 20.00
Yazhou 109.20 18.37
Leizhou 110.09 20.91
Wuzhou 111.30 23.47
Liuzhou 109.41 24.33
Nanning 108.32 22.82
Dali 100.16 25.69
Lijiang 100.23 26.87
Tengchong 98.49 25.02
Qujing 103.79 25.49
Chongqing 106.58 29.56
Guanxian 103.62 30.99
Baoning 105.98 31.58
Xuzhou-Fu 104.62 28.77
Kuizhou 109.47 31.02
Hanzhong 107.03 33.07
Yan'an 109.48 36.60
Fengxiang 107.40 34.52
Lanzhou 103.84 36.06
Xining 101.78 36.62
Suzhou-Guard 98.51 39.74
Liangzhou 102.64 37.93
Ningxia 106.28 38.47
Dongsheng 111.07 40.28
Datong 113.30 40.08
Pingyang 111.51 36.09
Lu'an 113.11 36.19
Luoyang 112.45 34.67
Nanyang 112.53 33.00
Zhengzhou 113.66 34.75
Zhangde 114.35 36.10
Weihui 114.06 35.40
Yanzhou 116.83 35.55
Qingzhou 118.48 36.68
Dengzhou 120.75 37.80
Laizhou 119.94 37.18
Jiaozhou 120.00 36.27
Dezhou 116.31 37.45
Baoding 115.48 38.87
Yongping 118.89 39.89
Santun 118.27 40.15
Zhigu 117.19 39.13
Zhending 114.57 38.14
Xuanfu 115.06 40.61
Kaiping 116.18 42.37
Daning 118.99 41.59
Guangning 121.79 41.60
Jinzhou 121.13 41.11
Shenyang 123.43 41.80
Kaiyuan 124.05 42.54
Jinzhou-Guard 121.72 39.10
Fenghuangcheng 124.06 40.46
Yalu-Ford 124.37 40.14"""
def dem():
    with np.load(OUT/'heights.npz') as data:
        tile=np.block([[data[f'{x}-{y}'] for x in range(195,219)] for y in range(92,117)])
    def sample(p):
        x,y=unproject(p).T
        u=((x+180)/360*65536-195*256).astype(int).clip(0,tile.shape[1]-1)
        v=(32768*(1-np.arcsinh(np.tan(np.deg2rad(y)))/math.pi)-92*256).astype(int).clip(0,tile.shape[0]-1)
        return tile[v,u].astype(float)
    return sample
def waters(folder):
    lakes=[g.Polygon(row['rings'][0],row['rings'][1:]) for row in read(folder/'lakes.json')]
    rivers=[g.LineString(row['points']).buffer(max(5.5,row['width']+3),quad_segs=2) for row in read(folder/'rivers.json')]
    return g.union_all(lakes).buffer(4).union(g.union_all(rivers))
def seats(land,folder):
    rng=np.random.default_rng(1400)
    dry=land.buffer(-6,quad_segs=2).difference(waters(folder))
    p=rng.uniform(land.bounds[:2],land.bounds[2:],(216000,2))
    g.prepare(dry)
    p=p[g.contains_xy(dry,p)]
    h=dem()
    neighborhood=np.stack([h(p+delta) for delta in [(0,0),(6,5),(5,-7),(-7,6),(-5,-6)]])
    rough=np.ptp(neighborhood,axis=0)
    # Increase district size on high, rugged ground and in the dry north-west.
    lon,lat=unproject(p).T
    cost=(1+np.minimum(rough/910,.47)+np.minimum(h(p)/6800,.24)+.20*((lat>36)&(lon<108)))
    cost*=np.sqrt(np.cos(.553)/np.cos(np.deg2rad(lat)))*rng.uniform(.90,1.10,len(p))
    tree=cKDTree(p)
    chosen=[];names=[];owner=[]
    closest=np.full(len(p),1.e12)
    def accept(pt,name='',tag=-1):
        chosen.append(pt);names.append(name);owner.append(tag)
        np.minimum(closest,np.sum((p-pt)**2,axis=1),out=closest)
    for i,rec in enumerate([(r[2],r[3],r[4]) for r in REALMS]+[line.split() for line in ANCHORS.splitlines()]):
        title,x,y=rec
        spot=project([float(x),float(y)])
        if not g.contains_xy(dry,spot[0],spot[1]):spot=p[tree.query(spot)[1]]
        if chosen and np.linalg.norm(np.array(chosen)-spot,axis=1).min()<16:continue
        accept(spot,title,i if i<len(REALMS) else -1)
    # Farthest point sampling, periodically discard seats already too close.
    while len(chosen)<COUNT:
        if len(chosen)%250==0:
            keep=closest>18**2
            closest=closest[keep];p=p[keep];cost=cost[keep]
        best=np.argmax(closest/(cost*cost))
        if closest[best]<16**2:raise ValueError('oversampling')
        accept(p[best])
    return np.round(chosen,4),names,owner
def gazetteer(folder):
    # GeoNames populated places only. Prefer existing seats over smaller villages.
    positions=[];names=[];priority=[]
    with zipfile.ZipFile(folder/'CN.zip') as archive:
        for record in archive.open('CN.txt'):
            row=record.decode().split('\t')
            if row[6]!='P' or row[7] not in ('PPL','PPLA','PPLA2','PPLA3','PPLA4','PPLC'):continue
            lon,lat=float(row[5]),float(row[4])
            if not (97<lon<126 and 18<lat<43):continue
            name=row[2].replace('’',"'").strip()
            if not re.fullmatch("[a-zA-Z' -]{2,26}",name) or re.search('New |District|Xincheng|Xinqu|Zhan$|Airport|Subdistrict|Office|[0-9]',name):continue
            names.append(name);positions.append((lon,lat))
            priority.append(1 if row[7]=='PPL' else .45)
    return cKDTree(project(positions)),np.array(names),np.array(priority)
def districts(points,owners,folder):
    features=read(folder/'states.geojson')['features']
    regions=np.full(len(points),-1)
    lon,lat=unproject(points).T
    for f in features:
        code=f['properties']['postal']
        if f['properties']['adm0_a3']!='CHN' or code not in POSTAL:continue
        geom=shape(f['geometry'])
        regions[g.contains_xy(geom,lon,lat)]=POSTAL[code]
    # The historic command areas combine several later administrative regions.
    regions[(lon<107)&(lat>33.2)&(lat<36)&(regions==5)]=4
    regions[(regions==-1)&(lat>38)&(lon<111.6)]=4
    regions[(regions==-1)&(lat>38)&(lon>=111.6)&(lon<114)]=3
    regions[(regions==-1)&(lat>38)&(lon>=114)&(lon<=120.5)]=1
    regions[(regions==-1)&(lat>38)&(lon>120.5)]=2
    regions[(lon>113)&(lon<115)&(lat<23.2)]=13
    unknown=regions<0
    regions[unknown]=regions[~unknown][cKDTree(points[~unknown]).query(points[unknown])[1]]
    regions[:len(REALMS)]=np.arange(len(REALMS))
    return regions
def refresh(folder):
    land=land_shape()
    points,names,owners=seats(land,folder)
    regions=districts(points,owners,folder)
    print('Sampled',len(points),'seats',np.bincount(regions),flush=True)
    gaz,text,bias=gazetteer(folder)
    dist,idx=gaz.query(points,k=48)
    seen=set(names);seen.discard('')
    for i in np.argsort(-dist[:,0]):
        if names[i]:continue
        for j in idx[i][np.argsort(dist[i]*bias[idx[i]])]:
            if text[j] not in seen:
                names[i]=str(text[j]);seen.add(names[i]);break
        else:
            title=str(text[idx[i,0]])+' ('+REALMS[regions[i]][1]+')'
            suffix=1;name=title
            while name in seen:
                suffix+=1;name=title+' '+str(suffix)
            names[i]=name;seen.add(name)
    with (OUT/'districts.csv').open('w',encoding='utf8',newline='') as f:
        writer=csv.writer(f,lineterminator='\n');writer.writerow(['district','x','y','command'])
        writer.writerows((name,x,y,REALMS[r][0]) for name,(x,y),r in zip(names,points,regions))
if __name__=='__main__':refresh(Path(sys.argv[1]))
