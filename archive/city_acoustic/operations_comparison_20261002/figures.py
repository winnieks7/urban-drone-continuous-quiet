"""Vector figures from the full registered comparison tables."""
from pathlib import Path
import csv, json
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Patch

BASE=Path(__file__).resolve().parent
OUT=BASE/'figures'


def table(name):return list(csv.DictReader((BASE/'summary'/f'{name}.csv').open()))


def main():
    OUT.mkdir(exist_ok=True)
    summary=json.loads((BASE/'summary/summary.json').read_text());agg=summary['aggregate']
    plt.rcParams.update({'font.family':'DejaVu Sans','font.size':9,'axes.labelsize':9,'axes.titlesize':10,
        'pdf.fonttype':42,'ps.fonttype':42,'axes.spines.top':False,'axes.spines.right':False,
        'figure.dpi':160,'savefig.dpi':300})
    policies=['joint','route_eligible','batch_extended','exposure0','exposure60']
    names=['Joint scheduling','Route first, eligible routes','Batch scheduling, 190 rules',
           'Exposure first, +0 s/customer','Exposure first, +60 s/customer']
    colors=['#0072B2','#D55E00','#CCCCCC'];fig,axes=plt.subplots(1,3,figsize=(11.4,3.6),sharey=True)
    for ax,q,letter in zip(axes,[60,180,360],'abc'):
        for i,policy in enumerate(policies):
            row=agg[f'strict_{policy}_q{q}'];left=0
            for key,color in zip(['full','infeasible','unresolved'],colors):
                ax.barh(i,row[key],left=left,height=.61,color=color,edgecolor='white',linewidth=.6)
                if row[key]>=3:ax.text(left+row[key]/2,i,str(row[key]),ha='center',va='center',color='white' if key!='unresolved' else '#333333',fontsize=8)
                left+=row[key]
        ax.set_title(f'{letter}  {q//60}-minute continuous quiet',loc='left',fontweight='bold')
        ax.set_xlim(0,36);ax.set_xticks([0,12,24,36]);ax.set_xlabel('Scenario groups (n = 36)')
        ax.set_yticks(range(5),names);ax.grid(axis='x',alpha=.12);ax.set_axisbelow(True)
        ax.axhline(2.5,color='.78',lw=.7)
    axes[0].invert_yaxis()
    fig.legend(handles=[Patch(facecolor=c,label=l) for c,l in zip(colors,['All customers retained','Proved infeasible','Unresolved'])],
        loc='lower center',bbox_to_anchor=(.58,-.005),ncol=3,frameon=False)
    fig.subplots_adjust(left=.245,right=.99,bottom=.23,top=.85,wspace=.18)
    for suffix in ['pdf','svg','png']:fig.savefig(OUT/f'policy_retention.{suffix}',bbox_inches='tight')
    plt.close(fig)
    rows=table('natural_quiet');by={(int(r['index']),r['label']):r for r in rows}
    palette={'lower_demand':'#0072B2','middle_demand':'#E69F00','higher_demand':'#009E73'}
    fig,axes=plt.subplots(1,2,figsize=(9.2,4.1))
    for region,color in palette.items():
        pairs=[(float(by[(j,'strict_joint_q0')]['min_quiet']),float(by[(j,'strict_exposure60_q0')]['min_quiet']))
               for j in range(36) if by[(j,'strict_joint_q0')]['region']==region]
        axes[0].scatter([x for x,y in pairs],[y for x,y in pairs],s=32,c=color,alpha=.8,
                        edgecolors='white',linewidth=.5,label=region.replace('_demand','').capitalize()+' volume')
    ax=axes[0];ax.plot([0,480],[0,480],color='.6',ls='--',lw=.8)
    ax.axhline(360,color='.75',lw=.6);ax.axvline(360,color='.75',lw=.6)
    assert all(float(r['min_quiet'])<=480 for r in rows if r['min_quiet'] and r['label'] in ('strict_joint_q0','strict_exposure60_q0'))
    ax.set(xlim=(0,480),ylim=(0,480),xticks=[0,120,240,360,480],yticks=[0,120,240,360,480],
           xlabel='Completion-time objective: minimum quiet (s)',ylabel='Exposure objective: minimum quiet (s)')
    ax.set_title('a  Natural quiet without a quiet constraint',loc='left',fontweight='bold');ax.legend(frameon=False,fontsize=8)
    rows=[r for r in table('catalogue_effects') if r['q']=='0']
    for r in rows:
        j=int(r['index']);lo=float(r['per_customer_lower']);hi=float(r['per_customer_upper'])
        axes[1].plot([j,j],[lo,hi],color=palette[r['region']],lw=1.6)
        axes[1].plot(j,lo,'_',color=palette[r['region']],ms=5)
        axes[1].plot(j,hi,'_',color=palette[r['region']],ms=5)
    axes[1].set(xlabel='Scenario group',ylabel='Completion-time reduction (s/customer)',xlim=(-1,36),xticks=[0,5,11,17,23,29,35])
    axes[1].set_ylim(bottom=0);axes[1].set_title('b  Removing strict quiet pre-screening',loc='left',fontweight='bold')
    axes[1].axvline(11.5,color='.8',lw=.6);axes[1].axvline(23.5,color='.8',lw=.6)
    fig.tight_layout(w_pad=3)
    for suffix in ['pdf','svg','png']:fig.savefig(OUT/f'exposure_and_catalogue.{suffix}',bbox_inches='tight')
    plt.close(fig)
    (OUT/'CAPTIONS.md').write_text('''**Policy retention.** Feasibility of retaining the same reference customers in 36 Shanghai scenario groups with two UAVs and 32 protected receivers. Colours distinguish checked full-customer witnesses, proved infeasibility and unresolved models. Exposure-first rows additionally impose the stated completion-time allowance relative to a common feasible reference schedule; their infeasibility can therefore reflect that allowance. The other rows minimize completion time without this extra allowance. All schedules satisfy the same delivery windows and common acoustic/resource constraints. Stronger route and batch baselines are shown; the original variants are retained in the source tables.\n\n**Exposure and catalogue.** (a) Worst continuous quiet across protected receivers and rolling windows for the selected full-customer q=0 witnesses under the completion-time objective and the exposure objective with a 60-second-per-customer completion-time allowance. All 36 groups are shown; these are witness properties rather than a claim about every objective-tied optimum. (b) Paired reductions in minimum completion time when removing the q360 singleton pre-screen at q=0, holding customer identities fixed. Vertical segments are optimization-bound intervals, not statistical confidence intervals. Group order follows the frozen design; all groups, including zero changes, are retained.\n''')
    print('Saved two figures in PDF, SVG and PNG')


if __name__=='__main__':main()
