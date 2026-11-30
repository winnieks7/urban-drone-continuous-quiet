"""Complete method and scientific-bound figures; no selected-case filtering."""
from pathlib import Path
from collections import Counter
import json,csv,shutil
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
BASE=Path(__file__).resolve().parent

def main():
    out=BASE/'summary';s=json.loads((out/'summary.json').read_text());conditions=['q0','q6_r8','q6_r32'];names=['No quiet','6 min / 8 points','6 min / 32 points']
    fig,axes=plt.subplots(1,2,figsize=(10,4),layout='constrained')
    for k,alg in enumerate(['plain','reduced_bound']):
        rr=[next(r for r in s['method_summary'] if r['algorithm']==alg and r['condition']==c) for c in conditions];x=np.arange(3)+(k-.5)*.3;color=['#858d95','#297c98'][k]
        for ax,field in zip(axes,['capacity_certified','remaining_gap_sum']):
            values=[r[field] for r in rr];ax.bar(x,values,width=.28,color=color,label=alg)
            for xx,y in zip(x,values):ax.annotate(str(y),(xx,y),xytext=(0,4),textcoords='offset points',ha='center',fontsize=9)
    axes[0].set_ylim(0,103);axes[0].set_ylabel('Certified problem capacities / 90');axes[1].set_ylabel('Sum of remaining integer capacity gaps')
    for ax in axes:ax.set_xticks(range(3),names,fontsize=9);ax.grid(axis='y',alpha=.18);ax.set_axisbelow(True)
    axes[0].legend(fontsize=9);fig.suptitle('Standalone method results on the same fixed 270 problems\nHistorical or other-method solutions are excluded',fontsize=12)
    for ext in ['png','pdf']:fig.savefig(out/f'method_comparison.{ext}',dpi=200)
    plt.close(fig)
    with (out/'paired_comparison.csv').open() as f:paired=list(csv.DictReader(f))
    counts=Counter((int(r['plain_upper'])-int(r['plain_lower']),int(r['enhanced_upper'])-int(r['enhanced_lower'])) for r in paired);matrix=np.zeros((13,13))
    for (x,y),n in counts.items():matrix[y,x]=n
    fig,ax=plt.subplots(figsize=(6,5),layout='constrained');im=ax.imshow(matrix,origin='lower',cmap='Blues');ax.plot([-.5,12.5],[-.5,12.5],color='#b35743',ls='--',lw=1)
    for (x,y),n in counts.items():ax.text(x,y,str(n),ha='center',va='center',fontsize=9,color='white' if n>matrix.max()/2 else 'black')
    ax.set(xlabel='Plain remaining capacity gap',ylabel='Reduced-bound remaining capacity gap',title='All 270 paired outcomes\nNumbers are problem counts; below diagonal means smaller gap');fig.colorbar(im,ax=ax,label='Problems')
    for ext in ['png','pdf']:fig.savefig(out/f'paired_gaps.{ext}',dpi=200)
    plt.close(fig)
    groups=s['pooled_groups'];envs=list(dict.fromkeys(r['environment'] for r in groups));regimes=['finite_burst','periodic_burst','periodic_flow']
    fig,axes=plt.subplots(3,1,figsize=(11,9),sharex=True,layout='constrained')
    for ax,regime in zip(axes,regimes):
        for k,(condition,label,color) in enumerate(zip(conditions,['No quiet requirement','6 min / 8 receivers','6 min / 32 receivers'],['#858d95','#297c98','#b35743'])):
            rr=[next(r for r in groups if r['environment']==e and r['regime']==regime and r['condition']==condition) for e in envs];lo=np.array([r['capacity_lower'] for r in rr]);hi=np.array([r['capacity_upper'] for r in rr]);x=np.arange(len(envs))+(k-1)*.24
            ax.bar(x,lo,width=.22,color=color,label=label);ax.errorbar(x,lo,yerr=np.array([np.zeros(len(envs)),hi-lo]),fmt='none',color='black',capsize=3,lw=1)
            for xx,a,b in zip(x,lo,hi):ax.text(xx,b+1,str(a) if a==b else f'{a}–{b}',ha='center',fontsize=8)
        ax.set_title(regime.replace('_',' '),loc='left');ax.set_ylim(0,79);ax.set_ylabel('Orders served / 72');ax.grid(axis='y',alpha=.18);ax.set_axisbelow(True)
    axes[0].legend(ncol=3,loc='upper left',fontsize=9);axes[-1].set_xticks(range(5),['Road\nWest','Road\nEast','Road + links\nWest','Road + links\nEast','Road West\n4 aircraft'])
    fig.suptitle('Updated scientific capacities pooled from all valid evidence\nIncludes historical and both new methods; bounds are not confidence intervals',fontsize=12)
    for ext in ['png','pdf']:fig.savefig(out/f'pooled_capacity.{ext}',dpi=200)
    shutil.copyfile(__file__,out/'plot_source.py')

if __name__=='__main__':main()
