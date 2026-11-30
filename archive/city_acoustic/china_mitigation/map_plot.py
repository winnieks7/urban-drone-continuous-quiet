"""Plot the three fixed Shanghai layouts and both registered depot positions."""
from pathlib import Path
import json
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.collections import LineCollection

BASE=Path(__file__).resolve().parent
INPUT=BASE.parent/'china_multidate/inputs'


def main():
    plt.rcParams.update({'font.family':'DejaVu Sans','font.size':9,'pdf.fonttype':42})
    fig,axes=plt.subplots(1,3,figsize=(12,4.7),sharey=True)
    details=[]
    for ax,name,label in zip(axes,['lower_demand','middle_demand','higher_demand'],
                            ['Lower record volume','Middle record volume','Higher record volume']):
        west=json.loads((INPUT/(name+'_west')/'city.json').read_text())
        east=json.loads((INPUT/(name+'_east')/'city.json').read_text())
        xy={n['id']:np.array(n['xy'])/1000 for n in west['nodes']}
        assert west['nodes']==east['nodes'] and west['instances']==east['instances']
        lines=[[xy[e['a']],xy[e['b']]] for e in west['edges']]
        ax.add_collection(LineCollection(lines,colors='#a6b0b8',linewidths=.7,zorder=1))
        destinations=sorted({j['destination_node'] for i in west['instances'] for j in i['jobs']})
        points=np.array([xy[i] for i in destinations])
        ax.scatter(*points.T,s=9,color='#6ca38d',label='Offered destinations',zorder=2)
        rec=np.array([r['xy'] for r in west['receivers']])/1000
        ax.scatter(*rec[8:].T,s=17,marker='x',color='#c46c48',linewidths=.9,label='Other 24 receivers',zorder=3)
        ax.scatter(*rec[:8].T,s=22,marker='x',color='#7d3427',linewidths=1.3,label='First 8 receivers',zorder=4)
        for city,mark,col,text in [(west,'s','#226188','W'),(east,'D','#593c80','E')]:
            pos=xy[city['depot']]
            ax.scatter(*pos,s=65,marker=mark,color=col,edgecolors='white',linewidths=.7,zorder=5,label=text+' depot')
            ax.annotate(text,pos,xytext=(5,5),textcoords='offset points',fontsize=9,color=col,fontweight='bold')
        ax.set_xlim(0,2);ax.set_ylim(0,2);ax.set_aspect('equal');ax.set_xticks([0,.5,1,1.5,2]);ax.set_yticks([0,.5,1,1.5,2])
        ax.set_title(label);ax.set_xlabel('Local easting (km)');ax.spines[['top','right']].set_visible(False)
        details.append(dict(region=name,west_depot=west['depot'],east_depot=east['depot'],
            road_nodes=len(xy),road_edges=len(lines),protected_receivers=len(rec),unique_offered_destination_nodes=len(destinations),
            task_samples=len(west['instances']),projection=west['projection'],origin_utm_m=west['origin_utm_m']))
    axes[0].set_ylabel('Local northing (km)')
    handles,labels=axes[0].get_legend_handles_labels()
    fig.legend(handles,labels,loc='lower center',bbox_to_anchor=(.5,.06),ncol=5,frameon=False,fontsize=8)
    fig.suptitle('Shanghai layouts used in the paired duration and intervention studies',fontsize=12,y=.98)
    fig.text(.5,.015,'Corridor graph: OpenStreetMap contributors (ODbL); residential receiver locations: CMAB. Destinations are synthetic.',ha='center',fontsize=8)
    fig.tight_layout(rect=(0,.18,1,.93))
    out=BASE/'summary';fig.savefig(out/'shanghai_layouts.png',dpi=220);fig.savefig(out/'shanghai_layouts.pdf');plt.close(fig)
    (out/'shanghai_layouts.json').write_text(json.dumps({'panels':details,'scope':'All three registered tiles; all offered destinations across six dates; no independent-city inference.'},ensure_ascii=False,indent=2)+'\n')
    print(json.dumps(details,ensure_ascii=False))


if __name__=='__main__':main()
