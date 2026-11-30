"""Real road/building geometry with explicitly synthetic demand and air-corridor assumptions."""
from pathlib import Path
import json
import math
import numpy as np
import networkx as nx
from scipy.spatial import cKDTree
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.collections import LineCollection,PatchCollection
from matplotlib.patches import Polygon

ROOT=Path(__file__).resolve().parent.parent
OUT=Path(__file__).resolve().parent/'inputs'

def main():
    OUT.mkdir(exist_ok=True)
    src=ROOT/'data_audit/salford_osm'
    data=json.loads((src/'snapshot.json').read_text())
    south,west,north,east=json.loads((src/'source_metadata.json').read_text())['bbox']
    xscale=111320*math.cos(math.radians((south+north)/2));yscale=111320
    width=(east-west)*xscale;height=(north-south)*yscale
    def xy(g):return [(g['lon']-west)*xscale,(g['lat']-south)*yscale]
    def inside(p):return 0<=p[0]<=width and 0<=p[1]<=height
    allowed={'primary','secondary','tertiary','residential','unclassified','service','living_street','primary_link','secondary_link','tertiary_link'}
    graph=nx.Graph();buildings=[];homes=[]
    for o in data['elements']:
        tags=o.get('tags',{});geom=o.get('geometry',[])
        if o['type']!='way' or not geom:continue
        coords=[xy(g) for g in geom]
        if 'building' in tags and coords[0]==coords[-1]:
            buildings.append(coords)
            center=np.mean(coords[:-1],axis=0)
            if tags['building'] in {'house','semidetached_house','apartments','residential','dormitory','terrace','detached'} and inside(center):
                homes.append(dict(osm_id=o['id'],xy=center.tolist()))
        if tags.get('highway') in allowed:
            for a,b,p,q in zip(o['nodes'][:-1],o['nodes'][1:],coords[:-1],coords[1:]):
                if a==b or not inside(p) or not inside(q):continue
                length=math.dist(p,q)
                if length<=1e-6:continue
                graph.add_node(a,xy=p);graph.add_node(b,xy=q)
                graph.add_edge(a,b,length=length)
    components=list(nx.connected_components(graph));largest=max(components,key=len)
    original_nodes=graph.number_of_nodes();graph=graph.subgraph(largest).copy()
    nodeids=sorted(graph);points=np.asarray([graph.nodes[n]['xy'] for n in nodeids]);tree=cKDTree(points)
    depot=nodeids[int(tree.query([width*.1,height*.5])[1])]
    receivers=[]
    for ix in range(2):
        for iy in range(4):
            candidates=[h for h in homes if ix*width/2<=h['xy'][0]<(ix+1)*width/2 and iy*height/4<=h['xy'][1]<(iy+1)*height/4]
            assert candidates,'No residential receiver in spatial cell'
            target=[(ix+.5)*width/2,(iy+.5)*height/4]
            selected=min(candidates,key=lambda h:math.dist(h['xy'],target))
            receivers.append(dict(id=len(receivers),cell=[ix,iy],**selected))
    candidates=[]
    for h in homes:
        distance,k=tree.query(h['xy']);node=nodeids[int(k)]
        if distance<=120 and math.dist(graph.nodes[node]['xy'],graph.nodes[depot]['xy'])>=250:
            candidates.append(node)
    candidates=sorted(set(candidates));instances=[]
    for seed in [501,502,503,504]:
        rng=np.random.default_rng(seed);destinations=rng.choice(candidates,12,replace=False)
        releases=(rng.integers(0,10,12)*30).tolist()
        jobs=[dict(id=i,destination_node=int(node),release=releases[i],due=releases[i]+600) for i,node in enumerate(destinations)]
        for n in [8,12]:instances.append(dict(id=f's{seed}_n{n}',seed=seed,n=n,jobs=jobs[:n]))
    result=dict(bbox=[south,west,north,east],projection='local equirectangular at bbox midpoint, metres; geometric approximation',
        width=width,height=height,nodes=[dict(id=n,xy=graph.nodes[n]['xy']) for n in nodeids],
        edges=[dict(a=a,b=b,length=d['length']) for a,b,d in sorted(graph.edges(data=True))],depot=depot,
        receivers=receivers,instances=instances,eligible_demand_nodes=candidates,
        summary=dict(road_nodes_original=original_nodes,road_nodes_largest_component=len(nodeids),road_edges=graph.number_of_edges(),
            residential_building_candidates=len(homes),eligible_demand_nodes=len(candidates),receivers=len(receivers)),
        assumptions=['Road-centerline aerial corridors are a simulation scenario, not permitted or obstacle-validated airspace.',
        'Building representative points are vertex means; no population or actual demand attached.',
        'Eight protected points do not guarantee every resident or location in their spatial cells.',
        'Missing heights, actual takeoff/landing sites and intersection deconfliction are not validated.'])
    (OUT/'city.json').write_text(json.dumps(result,indent=2)+'\n')
    fig,ax=plt.subplots(figsize=(7.4,7.2),layout='constrained')
    ax.add_collection(PatchCollection([Polygon(np.asarray(p)/1000) for p in buildings],facecolor='#dedfe2',edgecolor='none'))
    ax.add_collection(LineCollection([[np.asarray(graph.nodes[a]['xy'])/1000,np.asarray(graph.nodes[b]['xy'])/1000] for a,b in graph.edges],colors='#919da6',linewidths=.7))
    r=np.asarray([r['xy'] for r in receivers])/1000;depotxy=np.asarray(graph.nodes[depot]['xy'])/1000
    ax.scatter(r[:,0],r[:,1],marker='^',s=65,color='#b44e40',label='Protected receiver (scenario)')
    for i,p in enumerate(r):ax.annotate(str(i+1),p,xytext=(5,5),textcoords='offset points',fontsize=9)
    ax.scatter(*depotxy,marker='s',s=75,color='#236e8a',label='Depot road node (scenario)')
    dd=np.asarray([graph.nodes[j['destination_node']]['xy'] for j in instances[1]['jobs']])/1000
    ax.scatter(dd[:,0],dd[:,1],s=35,facecolor='none',edgecolor='#836331',label='Example synthetic orders (seed 501)')
    ax.set(xlim=(0,width/1000),ylim=(0,height/1000),aspect='equal',xlabel='Local east distance (km)',ylabel='Local north distance (km)')
    ax.set_title('Salford road-based scenario inputs\nReal geometry; synthetic depot, receivers and orders',loc='left',fontsize=12)
    ax.legend(loc='upper right',fontsize=8)
    fig.supxlabel('© OpenStreetMap contributors · ODbL 1.0. Not an approved operational airspace map.',fontsize=8)
    for ext in ['png','pdf']:fig.savefig(OUT/f'city_scenario.{ext}',dpi=200)
    print(json.dumps(result['summary'],indent=2))

if __name__=='__main__':main()
