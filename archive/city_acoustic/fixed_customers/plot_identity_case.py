"""Figure for the deterministic first identity-conflict example, without cost comparisons."""
from pathlib import Path
import json,numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.colors import ListedColormap
from matplotlib.patches import Patch
BASE=Path(__file__).resolve().parent

def main():
    d=json.loads((BASE/'summary/identity_example.json').read_text())
    if not d['exists']:return
    A=set(d['commitment']);arr=np.zeros((3,12),dtype=int)
    for i,s in enumerate(d['schedules']):
        for j in range(12):
            selected=j in s['customers']
            arr[i,j]=1 if selected and j in A else 2 if selected else 3 if j in A else 0
    fig,ax=plt.subplots(figsize=(10.8,3.7))
    colors=['#f1f2f4','#467fb1','#56aa95','#d87975']
    ax.imshow(arr,cmap=ListedColormap(colors),vmin=0,vmax=3,aspect='auto')
    ax.set_xticks(range(12),range(12));ax.set_xlabel('Original order ID')
    ax.set_yticks(range(3),['Original commitments R','Quiet schedule F\n(customer changes allowed)',
                           'Quiet schedule F_A\n(original customers only)'])
    ax.set_xticks(np.arange(-.5,12,1),minor=True);ax.set_yticks(np.arange(-.5,3,1),minor=True)
    ax.grid(which='minor',color='white',linewidth=3);ax.tick_params(which='minor',bottom=False,left=False)
    for i,s in enumerate(d['schedules']):
        for j in range(12):ax.text(j,i,'✓' if j in s['customers'] else '–',ha='center',va='center',color='white' if arr[i,j] else '#aaa')
        ax.text(11.7,i,f"Capacity [{s['lower']}, {s['upper']}]\nQuiet ≥ {s['quiet_lower_seconds']:g} s",ha='left',va='center',fontsize=10)
    ax.set_xlim(-.5,14.7);ax.set_ylim(2.5,-.5)
    for spine in ax.spines.values():spine.set_visible(False)
    ax.set_title('Equal delivery counts can conceal changed customers',loc='left',pad=16,fontsize=13)
    ax.legend(handles=[Patch(color=c,label=l) for c,l in zip(colors,['Not selected','Original customer served',
                 'Other customer substituted in','Original customer not served'])],
                 loc='upper left',bbox_to_anchor=(-.01,-.25),ncol=2,frameon=False,fontsize=9)
    fig.text(.99,.015,'Shown schedules are witnesses; no particular customer is proved inevitably cancelled.',ha='right',fontsize=8,color='#555')
    fig.subplots_adjust(left=.26,right=.98,top=.81,bottom=.35)
    for ext in ['png','pdf']:fig.savefig(BASE/f'summary/identity_example.{ext}',dpi=240,bbox_inches='tight')
    plt.close(fig)

if __name__=='__main__':main()
