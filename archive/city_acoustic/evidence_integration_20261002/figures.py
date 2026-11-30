"""Deterministic resource figure from the integrated evidence table."""
from pathlib import Path
import json
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

BASE=Path(__file__).resolve().parent
data=json.loads((BASE/'summary/summary.json').read_text())['aggregates']
variants=['nominal','fleet3','quiet3db','combined']
labels=['2 UAVs · nominal','3 UAVs · nominal','2 UAVs · −3 dB','3 UAVs · −3 dB']
plt.rcParams.update({'font.family':'DejaVu Sans','font.size':10,'pdf.fonttype':42,'ps.fonttype':42,
                     'axes.spines.top':False,'axes.spines.right':False})
fig,axes=plt.subplots(1,2,figsize=(12,4.0),sharey=True)
for ax,q,panel in zip(axes,[180,360],'ab'):
    rows=[next(r for r in data if r['variant']==v and r['q']==q and r['receivers']==32) for v in variants]
    for y,r in enumerate(rows):
        start=0
        for k,color in [('full','#247B8A'),('excluded','#C16A49'),('unresolved','#D1D5D8')]:
            n=r[k]
            ax.barh(y,n,left=start,height=.62,color=color,edgecolor='white',linewidth=.6)
            if n:ax.text(start+n/2,y,str(n),ha='center',va='center',fontsize=9,color='white' if k=='full' else '#202A30')
            start+=n
        assert start==36
    ax.set_title(f'{panel}   {q} s continuous quiet',loc='left',weight='bold',pad=13)
    ax.set_xlim(0,36.6);ax.set_xticks(range(0,37,6));ax.set_xlabel('Operational groups')
    ax.set_axisbelow(True);ax.grid(axis='x',color='#E2E5E7',linewidth=.6)
axes[0].set_yticks(range(4),labels);axes[0].invert_yaxis()
handles=[plt.Rectangle((0,0),1,1,color=c) for c in ['#247B8A','#C16A49','#D1D5D8']]
fig.legend(handles,['Full retention','Full retention excluded','Unresolved'],loc='lower center',ncol=3,frameon=False,bbox_to_anchor=(.56,.015))
fig.subplots_adjust(left=.16,right=.985,bottom=.25,top=.87,wspace=.10)
for suffix in ['png','pdf','svg']:fig.savefig(BASE/'figures'/f'mitigation_retention.{suffix}',dpi=300,facecolor='white')
plt.close(fig)
