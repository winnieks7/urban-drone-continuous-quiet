"""Illustrate the first registered group with checked schedules, not optimality claims."""
from pathlib import Path
import importlib.util
import json
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

BASE=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location('mitigation_case_evaluator',BASE/'evaluate.py')
ev=importlib.util.module_from_spec(spec);spec.loader.exec_module(ev)


def assign(schedule, fleet):
    availability=[-1.]*fleet;assignments=[]
    for o in sorted(schedule,key=lambda x:(x['departure'],x['end'],x['job'])):
        possible=[i for i,t in enumerate(availability) if t<=o['departure']+1e-8]
        assert possible
        k=min(possible);availability[k]=o['end'];assignments.append((k,o))
    return assignments


def rolling_minimum(energy,cfg):
    threshold=ev.core.PREF**2*10**(cfg['quiet_db']/10)
    good=energy<=threshold+1e-14;W=cfg['window']//cfg['step'];H=energy.shape[1]
    values=[]
    for start in range(H-W+1):
        longest=[]
        for row in good[:,start:start+W]:
            run=best=0
            for v in row:
                run=run+1 if v else 0;best=max(best,run)
            longest.append(best*cfg['step'])
        values.append(min(longest))
    return np.arange(len(values))*cfg['step'],np.asarray(values)


def main():
    out=BASE/'summary';assert out.exists()
    result=json.loads((BASE/'runs/g00/result.json').read_text())
    old=BASE.parent/'china_multidate/inputs'/result['environment']
    original=json.loads((old/'options.json').read_text())
    inst=next(i for i in original['instances'] if i['seed']==result['seed'])
    nominal=next(a for a in result['arms'] if a['variant']=='nominal' and a['q']==0)
    treated=next(a for a in result['arms'] if a['variant']=='fleet3' and a['q']==360)
    assert treated['retention']['lower']==result['target']
    records=[nominal['time_witness'],treated['time_witness']]
    variants=[ev.VARIANTS[0],ev.VARIANTS[1]]
    prepared=[];metadata=[]
    for record,v in zip(records,variants):
        m=ev.transform(original,v);d=ev.core.prepare(m,inst)
        assert ev.core.valid(m,inst,d,record['chosen'],'joint',record['quiet_seconds'])
        energy=d['energies'][:,:,record['chosen']].sum(axis=2)
        t,q=rolling_minimum(energy,m['cfg']);prepared.append((t,q))
        metadata.append(dict(variant=v['id'],source_shift_db=v['db'],fleet=v['fleet'],quiet_requirement=record['quiet_seconds'],
            chosen=record['chosen'],served_ids=record['metrics']['served_ids'],total_latency=record['metrics']['latency_seconds'],
            continuous_minimum_quiet=record['metrics']['minimum_quiet_lower_seconds'],
            minimum_aligned_window_quiet=float(q.min()),time_witness_source=record['witness_source']))
    plt.rcParams.update({'font.family':'DejaVu Sans','font.size':10,'pdf.fonttype':42})
    fig,axes=plt.subplots(3,1,figsize=(10,7.3),gridspec_kw={'height_ratios':[1,1.3,1.55]})
    cmap=plt.get_cmap('tab20')
    titles=['a  Reference schedule: 2 UAVs, no joint quiet requirement',
            'b  Quiet-feasible schedule: 3 UAVs, the same six customers']
    for ax,r,v,title in zip(axes[:2],records,variants,titles):
        for lane,o in assign(r['schedule'],v['fleet']):
            ax.broken_barh([(o['departure']/60,(o['end']-o['departure'])/60)],(lane-.32,.64),facecolors=cmap(o['job']%20),edgecolors='white')
            ax.text((o['departure']+o['end'])/120,lane,str(o['job']),ha='center',va='center',fontsize=8)
            ax.plot([o['arrival']/60]*2,[lane-.32,lane+.32],color='#222222',lw=.9)
        ax.set_yticks(range(v['fleet']),[f'UAV {i+1}' for i in range(v['fleet'])]);ax.set_ylim(-.65,v['fleet']-.35)
        ax.set_xlim(0,45);ax.set_title(title,loc='left',fontsize=10);ax.spines[['top','right']].set_visible(False)
        ax.set_xlabel('Time after the start of the release window (min)')
    for (t,q),label,color in zip(prepared,['Reference: 2 UAVs','Quiet feasible: 3 UAVs'],['#777777','#217da5']):
        axes[2].plot(t/60,q,label=label,color=color,lw=1.6)
    axes[2].axhline(365,color='#b64f3c',ls='--',lw=1.2,label='Padded grid target: 365 s')
    axes[2].set_xlim(0,30);axes[2].set_ylim(0,930);axes[2].set_ylabel('Minimum longest quiet run\nacross 32 receivers (s)')
    axes[2].set_xlabel('Start of each aligned 900 s window (min)')
    axes[2].set_title('c  Rolling quiet opportunities of the displayed schedules',loc='left',fontsize=10)
    axes[2].legend(loc='upper left',ncol=1,fontsize=8,frameon=False);axes[2].spines[['top','right']].set_visible(False)
    fig.tight_layout(rect=(0,.035,1,1))
    fig.text(.5,.008,'Group 00; fixed nominal source. Colours identify orders; ticks show service completion; bars include return and turnaround.',ha='center',fontsize=8)
    fig.savefig(out/'first_group_schedule.png',dpi=200);fig.savefig(out/'first_group_schedule.pdf');plt.close(fig)
    (out/'first_group_schedule.json').write_text(json.dumps(dict(group=0,selection='First registered group, post-hoc illustration; not a sample-frequency estimate',
        nominal_q360_retention=next(a['retention'] for a in result['settings'] if a['variant']=='nominal' and a['q']==360),
        schedules=metadata,scope='Checked schedule illustration; does not establish unique mechanism or time optimality'),indent=2)+'\n')
    print(json.dumps(metadata))


if __name__=='__main__':main()
