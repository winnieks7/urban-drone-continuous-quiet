"""Complete predeclared perturbations and paired execution outcomes."""
from pathlib import Path
import json
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
BASE=Path(__file__).resolve().parent
s=json.loads((BASE/'summary/summary.json').read_text());ag={(a['q'],a['scenario']):a for a in s['aggregates']}
ids=['source02','source1','source3','position1','position2','position3','joint1','joint2','joint3']
labels=['Source +0.2 dB','Source +1 dB','Source +3 dB','Position P1','Position P2','Position P3','+1 dB + P1','+1 dB + P2','+1 dB + P3']
plt.rcParams.update({'font.family':'DejaVu Sans','font.size':10,'pdf.fonttype':42,'ps.fonttype':42,
    'axes.spines.top':False,'axes.spines.right':False})
colors=['#247B8A','#DDA53C','#C16A49','#D1D5D8']
def bars(name,keys,legend,paired):
    fig,axes=plt.subplots(1,2,figsize=(11.7,5.8),sharey=True)
    for ax,q,panel in zip(axes,[180,360],'ab'):
        total=(29 if q==180 else 12) if paired else 36
        for y,sid in enumerate(ids):
            a=ag[q,sid];left=0
            for k,col in zip(keys,colors if paired else [colors[0],colors[2],colors[3]]):
                val=a[k];ax.barh(y,val,left=left,height=.68,color=col,edgecolor='white',linewidth=.7)
                if val:ax.text(left+val/2,y,str(val),ha='center',va='center',fontsize=9,color='white' if col==colors[0] else '#172A31')
                left+=val
            assert left==total
        ax.set_xlim(0,total+.2);ax.set_xticks([0,6,12,18,24,29] if total==29 else range(0,total+1,3 if total==12 else 6))
        ax.set_xlabel('Groups with a nominal full schedule' if paired else 'All operational groups')
        ax.set_title(f'{panel}   {q} s quiet · n = {total}',loc='left',weight='bold',pad=12)
        ax.set_axisbelow(True);ax.grid(axis='x',color='#E3E6E8',linewidth=.6)
        for yy in [2.5,5.5]:ax.axhline(yy,color='#8B979D',linewidth=.55,linestyle=':')
    axes[0].set_yticks(range(9),labels);axes[0].invert_yaxis()
    used=colors if paired else [colors[0],colors[2],colors[3]]
    handles=[plt.Rectangle((0,0),1,1,color=c) for c in used]
    fig.legend(handles,legend,loc='lower center',ncol=2 if paired else 3,frameon=False,bbox_to_anchor=(.57,.015),fontsize=9)
    fig.subplots_adjust(left=.18,right=.985,top=.90,bottom=.21,wspace=.13)
    for ext in ['png','pdf','svg']:fig.savefig(BASE/'figures'/f'{name}.{ext}',dpi=300,facecolor='white')
    plt.close(fig)
bars('execution_recourse',['fixed_all','restored','failed_excluded','failed_unresolved'],
     ['Frozen schedule remains feasible','Recovered by rescheduling','Full recourse excluded','Recourse unresolved'],True)
bars('all_group_recourse',['full','excluded','unresolved'],['Full retention','Full retention excluded','Unresolved'],False)

fig,axes=plt.subplots(1,2,figsize=(12.2,5.8),sharey=True)
keys=['fixed_quiet_continuous','fixed_quiet_padded','fixed_peak','fixed_exposure','fixed_all']
for ax,q,panel in zip(axes,[180,360],'ab'):
    n=29 if q==180 else 12
    counts=np.array([[ag[q,sid][k] for k in keys] for sid in ids]);ax.imshow(counts/n,cmap='Blues',vmin=0,vmax=1,aspect='auto')
    for y in range(9):
        for x in range(5):ax.text(x,y,str(counts[y,x]),ha='center',va='center',color='white' if counts[y,x]/n>.55 else '#172A31',fontsize=10)
    ax.set_xticks(range(5),['Continuous\nquiet','Padded\nquiet','Peak','Exposure','All'])
    ax.xaxis.tick_top();ax.tick_params(axis='both',length=0,pad=7)
    ax.set_title(f'{panel}   {q} s quiet · {n} frozen schedules',loc='left',weight='bold',pad=46)
    for spine in ax.spines.values():spine.set_visible(False)
axes[0].set_yticks(range(9),labels)
fig.text(.59,.045,'Cells show the number of frozen schedules satisfying each condition',ha='center',fontsize=10)
fig.subplots_adjust(left=.18,right=.99,top=.77,bottom=.11,wspace=.10)
for ext in ['png','pdf','svg']:fig.savefig(BASE/'figures'/f'constraint_sensitivity.{ext}',dpi=300,facecolor='white')
plt.close(fig)
(BASE/'figures/CAPTIONS.md').write_text('''**Fixed execution and recovery by rescheduling.** The cohorts comprise all 29 and 12 archived nominal full-customer schedules at 180 and 360 s, respectively. Every row evaluates the same frozen schedules. Colours distinguish continued feasibility, recovery through a different schedule for the same customers, exclusion of full-customer recourse, and unresolved recourse. All model constraints, including absolute nominal-source exposure budgets, are retained. P1–P3 are three predeclared receiver displacement fields sampled uniformly within 10 m discs; each field is shared across dates and paired depots within a tile. Combined conditions add 1 dB to the corresponding field. Source shifts apply to flying and hovering contributions. These are sensitivity scenarios, not estimated failure probabilities.

**Recourse for all accepted customer sets.** Each row includes all 36 groups and their fixed accepted sets, including groups without an archived nominal full-customer schedule. Reoptimization can change routes and departures within the common physical catalogue, with perturbed coefficients known in advance. The source/position conditions match the paired execution figure. All exclusions and unresolved results remain in the denominator.

**Constraint-specific execution sensitivity.** Cells count frozen schedules satisfying each condition, with denominators 29 at 180 s and 12 at 360 s. Continuous quiet uses the continuous lower bound computed from the conservative acoustic envelope. Padded quiet uses the sufficient grid condition employed by the optimizer. Peak and exposure use the perturbed envelope and fixed nominal exposure budgets. All requires padded quiet, peak, exposure and the unchanged operating constraints. Columns overlap and should not be added.
''')
print('Three figure sets generated: PNG, PDF and SVG')
