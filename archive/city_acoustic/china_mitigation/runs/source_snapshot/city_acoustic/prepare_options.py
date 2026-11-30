"""Prepare fixed-height, road-based scenario options and conservative 5s acoustic envelopes."""
from pathlib import Path
import json
import math
import numpy as np

BASE=Path(__file__).resolve().parent
CFG=dict(height=60.,speed=15.,hover=20.,turnaround=30.,fleet=2,horizon=1800,step=5,window=900,
         departure_step=30,quiet_db=45.,peak_db=60.,route_factor=1.2,exposure_factor=1.05,
         route_weights=[0.,5.,20.],seeds=[501,502,503,504],demands=[8,12],quiet_seconds=[0,240,480],
         methods=['joint','min_noise','batch'],seconds=10.)
PREF=20e-6

def source_energy(distance2,K,beta,cfg=CFG):
    return K*cfg['height']**beta/(cfg['height']**2+distance2)**(1+beta/2)

def segment_max(a,b,receivers,K,beta,cfg=CFG):
    a=np.asarray(a);b=np.asarray(b);delta=b-a;den=float(delta@delta)
    u=np.zeros(len(receivers)) if den==0 else np.clip((receivers-a)@delta/den,0,1)
    d=receivers-(a+u[:,None]*delta)
    return source_energy((d*d).sum(axis=1),K,beta,cfg)

def make_route(nodes,node_xy,receivers,K,Kh,beta,cfg=CFG):
    positions=[node_xy[n] for n in nodes];length=sum(math.dist(a,b) for a,b in zip(positions,positions[1:]));travel=length/cfg['speed']
    legs=[];start=0.
    for u,v in list(zip(nodes,nodes[1:])):
        a=node_xy[u];b=node_xy[v];duration=math.dist(a,b)/cfg['speed']
        legs.append(dict(a=a,b=b,start=start,end=start+duration,K=K,edge=f'{min(u,v)}_{max(u,v)}'))
        start+=duration
    legs.append(dict(a=positions[-1],b=positions[-1],start=start,end=start+cfg['hover'],K=Kh,edge=None));start+=cfg['hover']
    arrival=start
    for u,v in zip(nodes[:0:-1],nodes[-2::-1]):
        a=node_xy[u];b=node_xy[v];duration=math.dist(a,b)/cfg['speed']
        legs.append(dict(a=a,b=b,start=start,end=start+duration,K=K,edge=f'{min(u,v)}_{max(u,v)}'));start+=duration
    dt=cfg['step'];bins=int(math.ceil(start/dt-1e-10));energy=np.zeros((len(receivers),bins));edge_slots=set()
    for leg in legs:
        a=np.asarray(leg['a']);b=np.asarray(leg['b']);duration=leg['end']-leg['start']
        for slot in range(int(leg['start']//dt),min(bins,int(math.ceil(leg['end']/dt-1e-10)))):
            lo=max(leg['start'],slot*dt);hi=min(leg['end'],(slot+1)*dt)
            if hi<=lo:continue
            p=a+(b-a)*(lo-leg['start'])/duration;q=a+(b-a)*(hi-leg['start'])/duration
            energy[:,slot]=np.maximum(energy[:,slot],segment_max(p,q,receivers,leg['K'],beta,cfg))
            if leg['edge']:edge_slots.add((leg['edge'],slot))
    return dict(nodes=nodes,legs=legs,length=length,flight_seconds=2*travel,arrival=arrival,
                rotor_end=start,end=start+cfg['turnaround'],energy=energy.tolist(),
                exposure_upper=float(energy.sum()*dt),edge_slots=sorted(edge_slots))

def main():
    import networkx as nx
    city=json.loads((BASE/'inputs/city.json').read_text())
    sound=json.loads((BASE/'runs/source_validation_v1/source_validation.json').read_text())
    assert sound['gate']['pass_gate']
    K=sound['selected']['K'];beta=sound['selected']['beta'];Kh=sound['hover_K']
    xy={p['id']:p['xy'] for p in city['nodes']};receivers=np.asarray([r['xy'] for r in city['receivers']]);g=nx.Graph()
    for e in city['edges']:
        a=np.asarray(xy[e['a']]);b=np.asarray(xy[e['b']]);mid=(a+b)/2
        level=float(source_energy(((receivers-mid)**2).sum(axis=1),K,beta).mean()/(PREF**2*10**(CFG['quiet_db']/10)))
        weights={f'w{i}':e['length']*(1+factor*level) for i,factor in enumerate(CFG['route_weights'])}
        g.add_edge(e['a'],e['b'],**weights)
    routes={};seen_dest=sorted({j['destination_node'] for s in city['instances'] for j in s['jobs']})
    for dest in seen_dest:
        choices=[];first_length=None
        for i in range(len(CFG['route_weights'])):
            path=nx.shortest_path(g,city['depot'],dest,weight=f'w{i}')
            if path in [r['nodes'] for r in choices]:continue
            length=sum(math.dist(xy[a],xy[b]) for a,b in zip(path,path[1:]))
            if first_length is None:first_length=length
            if length>CFG['route_factor']*first_length+1e-6:continue
            choices.append(make_route(path,xy,receivers,K,Kh,beta))
        routes[str(dest)]=choices
    out=dict(cfg=CFG,source=dict(K=K,hover_K=Kh,beta=beta),city_file='city.json',receivers=receivers.tolist(),routes=routes,
        instances=city['instances'],note='Energy is a conservative per-5s-bin upper bound. Flight/hover only, no takeoff/landing or building shielding.')
    (BASE/'inputs/options.json').write_text(json.dumps(out)+'\n')
    print(json.dumps(dict(destinations=len(routes),route_counts={n:sum(len(r)==n for r in routes.values()) for n in [1,2,3]},
        max_oneway_length=max(r['length'] for rs in routes.values() for r in rs),K=K,hover_K=Kh,beta=beta),indent=2))

if __name__=='__main__':main()
