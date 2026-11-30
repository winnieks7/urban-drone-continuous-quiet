"""Export static research figures from complete tabular results."""
from pathlib import Path
import json,csv
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
BASE=Path(__file__).resolve().parent

def main():
    s=json.loads((BASE/'summary/summary.json').read_text())
    costs=list(csv.DictReader((BASE/'summary/problem_costs.csv').open()))
    repaired=[r for r in costs if r['classification']=='repaired']
    fig,ax=plt.subplots(1,2,figsize=(12.3,4.3),gridspec_kw={'width_ratios':[1.4,1]})
    cats=['empty','already_compliant','repaired','cannot_preserve_all','unresolved']
    labels=['Empty commitments','Originally compliant','All customers preserved after repair',
            'Cannot preserve all customers','Unresolved']
    colors=['#c9cdd2','#8dbd8c','#397bb5','#c65b56','#e6be62']
    views=['pre_solve','standalone','cumulative'];left=np.zeros(3)
    for cat,label,color in zip(cats,labels,colors):
        vals=np.array([s['views'][v][cat] for v in views])
        ax[0].barh(range(3),vals,left=left,color=color,label=label,height=.65)
        for y,(x,w) in enumerate(zip(left,vals)):
            if w>=6:ax[0].text(x+w/2,y,str(w),ha='center',va='center',fontsize=10,
                color='white' if cat in ['repaired','cannot_preserve_all'] else '#242424')
        left+=vals
    ax[0].set_yticks(range(3),['Prior evidence','New run / unchanged cases','Combined evidence'])
    ax[0].invert_yaxis();ax[0].set_xlim(0,180);ax[0].set_xlabel('Fixed customer sets (all 180)')
    ax[0].set_title('(a) Feasibility of original commitments',loc='left',fontsize=11)
    ax[0].legend(loc='upper left',bbox_to_anchor=(0,-.23),ncol=2,fontsize=8,frameon=False)
    if repaired:
        ax[1].scatter([float(r['mean_latency_delta']) for r in repaired],
                      [float(r['flight_seconds_delta']) for r in repaired],s=32,alpha=.65,
                      color='#397bb5',edgecolors='white',linewidths=.4)
    ax[1].axhline(0,color='#777',linewidth=.8);ax[1].axvline(0,color='#777',linewidth=.8)
    ax[1].set_xlabel('Change in mean completion time (s)')
    ax[1].set_ylabel('Change in total flight time (s)')
    ax[1].set_title(f'(b) Paired witness costs ({len(repaired)} repairs)',loc='left',fontsize=11)
    for a in ax:
        a.spines[['top','right']].set_visible(False);a.tick_params(labelsize=9)
    fig.text(.99,.015,'Fixed model; secondary costs are not globally optimized.',ha='right',fontsize=8,color='#555')
    fig.subplots_adjust(left=.18,right=.985,top=.89,bottom=.29,wspace=.43)
    for ext in ['png','pdf']:fig.savefig(BASE/f'summary/fixed_customers.{ext}',dpi=240,bbox_inches='tight')
    plt.close(fig)

if __name__=='__main__':main()
