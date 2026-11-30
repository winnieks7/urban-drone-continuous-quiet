"""Publication figures for all new-acceptance resource configurations."""
from pathlib import Path
import json
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
BASE=Path(__file__).resolve().parent
d=json.loads((BASE/'summary/summary.json').read_text());ag=d['aggregates']
variants=['nominal','fleet3','quiet3db','combined'];labels=['2 UAVs · nominal','3 UAVs · nominal','2 UAVs · −3 dB','3 UAVs · −3 dB']
plt.rcParams.update({'font.family':'DejaVu Sans','font.size':10,'pdf.fonttype':42,'ps.fonttype':42,
                     'axes.spines.top':False,'axes.spines.right':False})
fig,axes=plt.subplots(1,2,figsize=(12,4.2),sharey=True)
for ax,q,panel in zip(axes,[180,360],'ab'):
    for y,v in enumerate(variants):
        r=next(a for a in ag if a['q']==q and a['variant']==v);start=0
        for k,color in [('full','#247B8A'),('excluded','#C16A49'),('unresolved','#D1D5D8')]:
            n=r[k];ax.barh(y,n,left=start,height=.62,color=color,edgecolor='white',linewidth=.6)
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
for ext in ['png','pdf','svg']:fig.savefig(BASE/'figures'/f'new_commitment_retention.{ext}',dpi=300,facecolor='white')
plt.close(fig)

fig,axes=plt.subplots(1,2,figsize=(9.4,3.8),sharey=True)
for ax,q,panel in zip(axes,[180,360],'ab'):
    rows=[next(a for a in ag if a['q']==q and a['variant']==v) for v in ['nominal','quiet3db']]
    vals=[r['singleton_blocked_customers'] for r in rows]
    bars=ax.bar([0,1],vals,color=['#7D8790','#247B8A'],width=.52)
    for bar,v in zip(bars,vals):ax.annotate(str(v),(bar.get_x()+bar.get_width()/2,v),xytext=(0,5),textcoords='offset points',ha='center',weight='bold')
    ax.set_xticks([0,1],['Nominal source','−3 dB source'])
    ax.set_title(f'{panel}   {q} s quiet requirement',loc='left',weight='bold',pad=14)
    ax.set_axisbelow(True);ax.grid(axis='y',alpha=.18)
upper=max(a['singleton_blocked_customers'] for a in ag);axes[0].set_ylim(0,max(3,upper*1.25))
axes[0].set_ylabel('Accepted customer records without\nan individually eligible flight')
fig.tight_layout()
for ext in ['png','pdf','svg']:fig.savefig(BASE/'figures'/f'singleton_eligibility.{ext}',dpi=300,facecolor='white')
plt.close(fig)
(BASE/'figures/CAPTIONS.md').write_text('''**Retention after broader-catalogue acceptance.** All 36 Shanghai groups and the 315 accepted customer records are retained. Each row fixes customer identities and the complete physical catalogue while varying fleet size and a hypothetical uniform source-level reduction. Continuous quiet is required at all 32 receivers in every 900 s rolling window. Colours separate full retention, exclusion and unresolved settings. Counts use the final common pool of schedules and valid bounds.

**Individual-flight eligibility.** Number of accepted customer records with no option passing both the individual peak and padded quiet tests, from all 315 group-specific records. Nominal and reduced sources use the same physical route–departure catalogue. Fleet size does not affect these singleton tests. Counts refer to customer records across groups, not distinct residents. A singleton-qualified option alone does not establish that the whole customer set can be scheduled jointly.
''')

# Display every proved opposite fleet/source contrast at q360 (two cases).
import csv
contrasts=list(csv.DictReader((BASE/'summary/intervention_contrasts.csv').open()))
selected=[int(r['group']) for r in contrasts if int(r['q'])==360 and
          (r['fleet_full_source_excluded']=='True' or r['source_full_fleet_excluded']=='True')]
assert selected==[0,1]
cases=[json.loads((BASE/'runs'/f'g{i:02d}'/'result.json').read_text()) for i in selected]
fig,ax=plt.subplots(figsize=(10.5,3.65))
for row,case in enumerate(cases):
    for col,v in enumerate(variants):
        e=next(e for e in case['arms'] if e['variant']==v and e['q']==360);r=e['retention']
        assert r['lower']==r['upper']
        full=r['lower']==case['target'];color='#247B8A' if full else '#C16A49'
        ax.add_patch(plt.Rectangle((col-.46,row-.37),.92,.74,color=color))
        ax.text(col,row,f"{r['lower']} / {case['target']}",ha='center',va='center',fontsize=18,color='white',weight='bold')
ax.set_xlim(-.55,3.55);ax.set_ylim(1.55,-.75)
ax.set_xticks(range(4),['2 UAVs\nNominal','3 UAVs\nNominal','2 UAVs\n−3 dB','3 UAVs\n−3 dB'])
ax.xaxis.tick_top();ax.tick_params(axis='both',length=0,pad=10)
ax.set_yticks([0,1],['Group 00 · west\n6 accepted customers','Group 01 · east\n10 accepted customers'])
for spine in ax.spines.values():spine.set_visible(False)
fig.text(.59,.035,'Maximum retained customers / accepted customers · 360 s quiet',ha='center',fontsize=10)
fig.subplots_adjust(left=.25,right=.99,bottom=.15,top=.77)
for ext in ['png','pdf','svg']:fig.savefig(BASE/'figures'/f'paired_resource_cases.{ext}',dpi=300,facecolor='white')
plt.close(fig)
with (BASE/'figures/CAPTIONS.md').open('a') as f:
    f.write('\n**Opposite resource contrasts.** These are all q = 360 s cases with proved full retention under one single intervention and exclusion under the other. Entries give the closed maximum retained count divided by the accepted count, using fixed customers and physical catalogues within each row. Group 00 uses the western depot and group 01 the eastern depot in the lower-record-volume tile on 24 July 2022. Blue-green indicates full retention; terracotta indicates exclusion. The comparison between resource columns is paired within each group; the two rows contain different commitments. In group 01, newly accepted customer 11 has no individually eligible nominal-source option.\n')
