"""Predeclared, limited source-model check; not a new acoustic theory or urban validation."""
from pathlib import Path
import sys
import json
import argparse
import numpy as np
from scipy import signal,optimize
from scipy.io import wavfile

ROOT=Path(__file__).resolve().parent.parent
sys.path.insert(0,str(ROOT/'data_audit'))
from process_salford_pressure import a_sos,PREF
AUDIO=ROOT/'data_audit/salford_audio'

def load(name,hover=False):
    fs,x=wavfile.read(AUDIO/name)
    assert fs==50000 and x.ndim==1 and len(x)==1000000
    x=x.astype(float);x-=x.mean();pa=signal.sosfilt(a_sos(fs),x)
    energy=(pa.reshape(-1,fs//10)**2).mean(axis=1)
    background=0. if hover else float(np.median(np.r_[energy[:20],energy[-20:]]))
    return dict(name=name,time=(np.arange(len(energy))+.5)*.1,energy=np.maximum(energy-background,0),
                observed_energy=energy,background=background,peak_time=(int(energy.argmax())+.5)*.1)

def model(t,K,beta,t0,lateral=0.,height=10.,speed=15.):
    r2=height**2+lateral**2+(speed*(np.asarray(t)-t0))**2
    return K*height**beta/r2**(1+beta/2)

def db(x):return 10*np.log10(np.maximum(x,1e-30)/PREF**2)

def fit(train,beta):
    masks=[(abs(d['time']-d['peak_time'])<=3)&(d['energy']>=d['energy'].max()/100) for d in train]
    def residual(z):
        return np.concatenate([db(model(d['time'][m],np.exp(z[0]),beta,z[i+1]))-db(d['energy'][m])
                               for i,(d,m) in enumerate(zip(train,masks))])
    k0=np.mean([d['energy'].max()*100 for d in train])
    z0=[np.log(k0)]+[d['peak_time'] for d in train]
    lo=[-20]+[d['peak_time']-.75 for d in train];hi=[10]+[d['peak_time']+.75 for d in train]
    fit=optimize.least_squares(residual,z0,bounds=(lo,hi),xtol=1e-10,ftol=1e-10,gtol=1e-10)
    assert fit.success
    return dict(K=float(np.exp(fit.x[0])),beta=float(beta),train_t0=fit.x[1:].tolist(),
                optimizer_bound_hit=bool(np.any(np.isclose(fit.x,lo,atol=1e-5)) or np.any(np.isclose(fit.x,hi,atol=1e-5))),
                train_rmse_db=float(np.sqrt(np.mean(residual(fit.x)**2))),train_samples=sum(int(m.sum()) for m in masks))

def main(out):
    out=Path(out);out.mkdir(parents=True,exist_ok=False)
    train=[load(f'Ed_M3_10_F15_N_E_dw_ev{i}_M5.wav') for i in [1,2]]
    fits=[fit(train,b) for b in np.arange(0,4.0001,.25)]
    selected=min(fits,key=lambda r:r['train_rmse_db'])
    test=[load(f'Ed_M3_10_F15_N_E_dw_ev3_M{i}.wav') for i in range(1,10)]
    t0=test[4]['peak_time'];metrics=[];curves=[]
    for m,d in enumerate(test,start=1):
        angle=(m-5)*15;lateral=10*np.tan(np.deg2rad(angle))
        for label,f in [('isotropic',fits[0]),('selected',selected)]:
            pred=model(d['time'],f['K'],f['beta'],t0,lateral)
            mask=d['energy']>=d['energy'].max()/100
            item=dict(model=label,microphone=m,angle_degrees=angle,lateral_m=float(lateral),
                observed_sel_db=float(db(d['energy'].sum()*.1)),predicted_sel_db=float(db(pred.sum()*.1)),
                observed_peak100ms_db=float(db(d['energy'].max())),predicted_peak100ms_db=float(db(pred.max())),
                curve_rmse_db=float(np.sqrt(np.mean((db(pred[mask])-db(d['energy'][mask]))**2))),
                background_db=float(db(d['background'])),evaluation_t0=t0)
            item['sel_error_db']=item['predicted_sel_db']-item['observed_sel_db']
            item['peak_error_db']=item['predicted_peak100ms_db']-item['observed_peak100ms_db']
            metrics.append(item)
            curves.append(dict(model=label,microphone=m,time=d['time'].tolist(),observed_db=db(d['energy']).tolist(),predicted_db=db(pred).tolist()))
    hover=[load(f'Ed_M3_10_H00_N_C_nw_ev1_M{i}.wav',hover=True) for i in [1,5,9]]
    Kh=float(hover[1]['energy'].mean()*100)
    hover_metrics=[]
    for m,d in zip([1,5,9],hover):
        r2=100+(10*np.tan(np.deg2rad((m-5)*15)))**2
        pred=Kh*10**selected['beta']/r2**(1+selected['beta']/2)
        hover_metrics.append(dict(microphone=m,observed_leq_db=float(db(d['energy'].mean())),
            predicted_leq_db=float(db(pred)),error_db=float(db(pred)-db(d['energy'].mean()))))
    hold=[m for m in metrics if m['model']=='selected']
    med=float(np.median([abs(m['sel_error_db']) for m in hold]))
    maxsel=max(abs(m['sel_error_db']) for m in hold);maxpeak=max(abs(m['peak_error_db']) for m in hold)
    maxhover=max(abs(m['error_db']) for m in hover_metrics if m['microphone']!=5)
    passed=med<=3 and maxsel<=6 and maxpeak<=6 and maxhover<=6
    result=dict(train_files=[d['name'] for d in train],test_files=[d['name'] for d in test],
        training_candidates=fits,selected=selected,selected_beta_at_upper_bound=selected['beta']==4,
        parameter_units={'K':'Pa^2 m^2','hover_K':'Pa^2 m^2','beta':'dimensionless'},
        processing='process_salford_pressure.a_sos; 100ms bins; flyover end-background median subtraction; no additional ground correction',
        holdout_metrics=metrics,hover_K=Kh,hover_metrics=hover_metrics,
        gate=dict(pass_gate=passed,median_abs_sel_error_db=med,max_abs_sel_error_db=maxsel,max_abs_peak_error_db=maxpeak,max_lateral_hover_error_db=maxhover),
        limitations=['Only one withheld flight, nine correlated microphones; M5 diagnostics were previously seen.',
        '10m nominal height, 15m/s, zero added payload; no GPS or city propagation validation.',
        'Axisymmetric downward source and constant background are approximations.',
        '60m would be extrapolation; approximate non-certified A-weighting; flyover background subtraction assumed and hover retains background.',
        'No atmospheric absorption, urban reflections/diffraction, retarded-time/Doppler propagation, or measured trajectory.',
        'Heldout timing aligned using M5 peak, not independent measured trajectory.',
        'Hover center sets its scale; lateral hover check is diagnostic, no independent hover repetition.'])
    (out/'source_validation.json').write_text(json.dumps(result,indent=2)+'\n')
    (out/'curves.json').write_text(json.dumps(curves)+'\n')
    print(json.dumps(dict(selected=selected,gate=result['gate'],hover_metrics=hover_metrics),indent=2))

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--out',required=True);a=p.parse_args();main(a.out)
