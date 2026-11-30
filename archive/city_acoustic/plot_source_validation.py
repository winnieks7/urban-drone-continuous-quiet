from pathlib import Path
import json,numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

BASE=Path(__file__).resolve().parent/'runs/source_validation_v1'
d=json.loads((BASE/'source_validation.json').read_text());curves=json.loads((BASE/'curves.json').read_text())
fig,axes=plt.subplots(1,2,figsize=(10.5,4.6),layout='constrained')
for label,color in [('isotropic','#929ca6'),('selected','#1c758a')]:
    rows=[m for m in d['holdout_metrics'] if m['model']==label]
    axes[0].plot([m['angle_degrees'] for m in rows],[m['sel_error_db'] for m in rows],'-o',color=color,label=label)
axes[0].axhline(0,color='black',lw=.7);axes[0].axhspan(-3,3,color='#dfece8',alpha=.45,zorder=-1)
axes[0].set(xlabel='Lateral microphone angle (degrees)',ylabel='Predicted minus measured SEL (dB)',title='Held-out flight: spatial transfer')
axes[0].legend();axes[0].grid(alpha=.2)
for m,col in [(1,'#a05a50'),(5,'#1c758a'),(9,'#8a7134')]:
    c=next(v for v in curves if v['model']=='selected' and v['microphone']==m)
    axes[1].plot(c['time'],c['observed_db'],color=col,lw=1.2,label=f'M{m} measured')
    axes[1].plot(c['time'],c['predicted_db'],color=col,lw=1.2,ls='--',label=f'M{m} model')
axes[1].set(xlim=(6,15),ylim=(30,75),xlabel='Stored-clip time (s)',ylabel='A-weighted 100 ms level (dB)',title='Temporal shape; background estimate removed')
axes[1].legend(fontsize=7,ncol=2);axes[1].grid(alpha=.2)
fig.suptitle(f"Limited open-field check: two training flights, one held-out flight | selected β = {d['selected']['beta']}",fontsize=12)
fig.supxlabel('Nine microphones are correlated observations of one flight. 10 m height; urban propagation is not validated.',fontsize=8)
for ext in ['png','pdf']:fig.savefig(BASE/f'source_validation.{ext}',dpi=200)
print('Source validation figures saved.')
