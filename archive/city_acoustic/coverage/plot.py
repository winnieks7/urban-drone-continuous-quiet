"""Report all registered capacity cells with bound intervals; no row selection."""
from pathlib import Path
import json,shutil
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.collections import LineCollection
BASE=Path(__file__).resolve().parent

def main():
    out=BASE/'summary';s=json.loads((out/'summary.json').read_text());groups=s['groups'];envs=list(dict.fromkeys(r['environment'] for r in groups))
    regimes=['finite_burst','periodic_burst','periodic_flow'];conditions=['q0','q6_r8','q6_r32'];labels=['No quiet requirement','6 min / 8 receivers','6 min / 32 receivers'];colors=['#828991','#327a99','#b25542']
    fig,axes=plt.subplots(3,1,figsize=(11,9),sharex=True,layout='constrained')
    for ax,regime in zip(axes,regimes):
        for k,(condition,label,color) in enumerate(zip(conditions,labels,colors)):
            rows=[next(r for r in groups if r['environment']==env and r['regime']==regime and r['condition']==condition) for env in envs]
            low=np.array([r['capacity_lower'] for r in rows]);high=np.array([r['capacity_upper'] for r in rows]);x=np.arange(len(envs))+(k-1)*.24
            ax.bar(x,low,width=.22,color=color,label=label);ax.errorbar(x,low,yerr=np.array([np.zeros(len(envs)),high-low]),fmt='none',color='black',capsize=3,lw=1)
            for xx,a,b in zip(x,low,high):ax.text(xx,b+1,f'{a}' if a==b else f'{a}–{b}',ha='center',fontsize=8)
        ax.set_title(regime.replace('_',' '),loc='left');ax.set_ylim(0,79);ax.set_ylabel('Orders served / 72');ax.grid(axis='y',alpha=.18);ax.set_axisbelow(True)
    axes[0].legend(ncol=3,loc='upper left',fontsize=9)
    axes[-1].set_xticks(range(len(envs)),['Road\nWest','Road\nEast','Road + links\nWest','Road + links\nEast','Road West\n4 aircraft'])
    fig.suptitle('Nested quiet protection and repeated operation\nSix paired demand seeds; bars: feasible capacities, whiskers: remaining upper bounds',fontsize=12)
    for ext in ['png','pdf']:fig.savefig(out/f'coverage_capacity.{ext}',dpi=200)
    plt.close(fig)
    city=json.loads((BASE/'inputs/road_west/city.json').read_text());xy={n['id']:np.asarray(n['xy'])/1000 for n in city['nodes']};receivers=np.asarray([r['xy'] for r in city['receivers']])/1000
    east=json.loads((BASE/'inputs/road_east/city.json').read_text())['depot'];fig,ax=plt.subplots(figsize=(7,7),layout='constrained')
    ax.add_collection(LineCollection([[xy[e['a']],xy[e['b']]] for e in city['edges']],colors='#c3c8cc',linewidths=.5))
    ax.scatter(receivers[8:,0],receivers[8:,1],color='#327a99',s=25,label='24 added residential points');ax.scatter(receivers[:8,0],receivers[:8,1],marker='^',color='#b25542',s=50,label='Original 8 residential points')
    for name,node in [('West depot',city['depot']),('East depot',east)]:ax.scatter(*xy[node],color='black',marker='s',s=40);ax.annotate(name,xy[node],xytext=(5,-15),textcoords='offset points',fontsize=9)
    ax.set(xlim=(-.03,city['width']/1000+.03),ylim=(-.03,city['height']/1000+.03),xlabel='Local east distance (km)',ylabel='Local north distance (km)',aspect='equal')
    ax.set_title('Fixed nested residential receiver set',pad=48)
    ax.legend(loc='lower center',bbox_to_anchor=(.5,1.01),fontsize=8);fig.supxlabel('© OpenStreetMap contributors · ODbL. Selected points do not represent all residents.',fontsize=8)
    for ext in ['png','pdf']:fig.savefig(out/f'receiver_coverage.{ext}',dpi=200)
    shutil.copyfile(__file__,out/'plot_source.py')

if __name__=='__main__':main()
