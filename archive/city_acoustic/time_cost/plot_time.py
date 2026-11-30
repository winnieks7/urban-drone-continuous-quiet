"""All registered time-cost intervals; no favorable-case selection."""
from pathlib import Path
import csv,json,numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
BASE=Path(__file__).resolve().parent

def main():
    s=json.loads((BASE/'summary/summary.json').read_text())
    rows=list(csv.DictReader((BASE/'summary/paired_time.csv').open()))
    cats=['positive','numerical_zero','unresolved'];colors=['#397bb5','#82b58a','#e2b55f']
    labels=['Positive minimum time cost','Numerically zero (total ≤ 1 ms)','Unresolved']
    fig,ax=plt.subplots(1,2,figsize=(12.4,4.1),gridspec_kw={'width_ratios':[1,1.3]})
    left=np.zeros(3)
    for cat,color,label in zip(cats,colors,labels):
        val=np.array([s['views'][v][cat] for v in ['pre_solve','standalone','cumulative']])
        ax[0].barh(range(3),val,left=left,color=color,label=label,height=.65)
        for y,(start,n) in enumerate(zip(left,val)):
            if n>=5:ax[0].text(start+n/2,y,str(n),ha='center',va='center',fontsize=10,color='white' if cat=='positive' else '#222')
        left+=val
        group=[r for r in rows if r['cumulative_delta_classification']==cat]
        x=[int(r['index']) for r in group];lo=[float(r['cumulative_delta_mean_lower']) for r in group];hi=[float(r['cumulative_delta_mean_upper']) for r in group]
        ax[1].vlines(x,lo,hi,color=color,linewidth=1.2,alpha=.9)
        ax[1].scatter(x,lo,color=color,s=9,zorder=3)
    ax[0].set_yticks(range(3),['Prior witnesses + bounds','Own-arm solve + fallback','Combined evidence']);ax[0].invert_yaxis()
    ax[0].set_xlim(0,116);ax[0].set_xlabel('Fixed customer sets (116 feasible, nonempty)')
    ax[0].set_title('(a) Certified time-cost classification',loc='left',fontsize=11)
    ax[0].legend(loc='upper left',bbox_to_anchor=(0,-.22),fontsize=8,frameon=False)
    ax[1].set_xlabel('Original registered problem index')
    ax[1].set_ylabel('Minimum mean time increase: bound interval (s)')
    ax[1].set_title('(b) Every selected problem, cumulative bounds',loc='left',fontsize=11)
    ax[1].axhline(0,color='#777',linewidth=.7);ax[1].set_xlim(-3,181)
    for a in ax:a.spines[['top','right']].set_visible(False);a.tick_params(labelsize=8)
    fig.text(.99,.015,'Conditional on previously proven full-customer feasibility; fixed simulation model.',ha='right',fontsize=8,color='#555')
    fig.subplots_adjust(left=.17,right=.985,top=.88,bottom=.30,wspace=.40)
    for ext in ['png','pdf']:fig.savefig(BASE/f'summary/time_cost.{ext}',dpi=240,bbox_inches='tight')
    plt.close(fig)

if __name__=='__main__':main()
