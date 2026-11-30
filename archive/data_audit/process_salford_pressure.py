"""Source-documented Pa to A-weighted diagnostic; not a certified meter or city model.

Independently implemented analog A-weighting poles/zeros, bilinear transform.
Design reference: https://www.mathworks.com/help/audio/ref/weightingfilter-system-object.html
Provider Pa/export evidence is pinned in provider_documentation_sources.json.
No additional factor of two, reference-tone scaling, or background subtraction.
"""
from pathlib import Path
import json
import csv
import numpy as np
from scipy import signal
from scipy.io import wavfile
from openpyxl import load_workbook
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

BASE=Path(__file__).resolve().parent/'salford_audio'
PREF=20e-6

def a_sos(fs):
    poles=-2*np.pi*np.array([20.598997,20.598997,107.65265,737.86223,12194.217,12194.217])
    zeros=np.zeros(4)
    _,h=signal.freqs_zpk(zeros,poles,1,worN=[2*np.pi*1000])
    z,p,k=signal.bilinear_zpk(zeros,poles,1/abs(h[0]),fs)
    sos=signal.zpk2sos(z,p,k)
    _,h1=signal.sosfreqz(sos,worN=[1000],fs=fs)
    sos[0,:3]/=abs(h1[0])  # explicit digital 1 kHz unity gain
    return sos

def db(energy):return 10*np.log10(np.maximum(energy,1e-30)/PREF**2)

def sanity():
    fs=50000;t=np.arange(2*fs)/fs;sos=a_sos(fs)
    x=np.sqrt(2)*np.sin(2*np.pi*1000*t)  # 1 Pa RMS = 93.9794 dB
    y=signal.sosfilt(sos,x)
    rms_db=float(db(np.mean(y[fs:]**2)))
    assert abs(rms_db-20*np.log10(1/PREF))<.001
    frequencies=np.array([31.5,63,125,250,500,1000,2000,4000,8000,10000])
    _,h=signal.sosfreqz(sos,worN=frequencies,fs=fs)
    assert abs(20*np.log10(abs(h[5])))<1e-9
    # Cross-check filtering energy against Parseval, including causal tail.
    rng=np.random.default_rng(303);x=rng.normal(size=100000)
    nfft=2**19;padded=np.pad(x,(0,nfft-len(x)))
    y=signal.sosfilt(sos,padded);frequencies_fft=np.fft.rfftfreq(nfft,1/fs)
    _,h=signal.sosfreqz(sos,worN=frequencies_fft,fs=fs)
    Y=np.fft.rfft(padded)*h;weights=np.full(len(Y),2.);weights[[0,-1]]=1
    spectral_energy=float(np.sum(weights*abs(Y)**2)/nfft)
    assert abs(np.sum(y*y)-spectral_energy)/spectral_energy<1e-9
    return dict(one_pa_1khz_db=rms_db,parseval_relative_error=float(abs(np.sum(y*y)-spectral_energy)/spectral_energy),
        frequencies_hz=frequencies.tolist(),response_db=(20*np.log10(abs(signal.sosfreqz(sos,worN=frequencies,fs=fs)[1]))).tolist(),
        note='Basic implementation checks, not IEC class certification.')

def main():
    checks=sanity();stats=[];timeseries=[]
    fig,ax=plt.subplots(figsize=(8.2,4.6),layout='constrained')
    wb=load_workbook(BASE/'version1_AcousticMetrics.xlsx',data_only=True,read_only=True)
    refs=[]
    for rownum,row in enumerate(wb['Overfligth'].iter_rows(values_only=True),start=1):
        if len(row)>2 and row[2]=='Ed_M3_10_F15_N_E_dw':
            refs.append(dict(sheet_row=rownum,event_number=row[0],M5_LAmax_db=row[17],M5_LAE_db=row[26]))
    for i,p in enumerate([BASE/f'Ed_M3_10_F15_N_E_dw_ev{event}_M5.wav' for event in [1,2,3]]):
        fs,x=wavfile.read(p);assert fs==50000 and x.ndim==1
        x=x.astype(np.float64);x-=x.mean()
        pa=signal.sosfilt(a_sos(fs),x)
        power=pa*pa
        alpha=np.exp(-1/(.125*fs))
        fast=signal.lfilter([1-alpha],[1,-alpha],power)
        lafast=db(fast);peak=float(lafast.max())
        above=np.flatnonzero(lafast>=peak-10)
        sel_whole=float(db(power.sum()/fs))
        sel_10=float(db(power[above[0]:above[-1]+1].sum()/fs))
        n=fs//10;bins=db(power.reshape(-1,n).mean(axis=1));t=(np.arange(len(bins))+.5)*.1
        item=dict(file=p.name,LAeq_20s_db=float(db(power.mean())),LAFmax_db=peak,
            LAE_20s_db=sel_whole,LAE_within_LAFmax_minus10_span_db=sel_10,
            above_minus10_span_seconds=float((above[-1]-above[0]+1)/fs),
            candidate_workbook_row=refs[i],
            candidate_LAFmax_difference_db=peak-refs[i]['M5_LAmax_db'],
            candidate_LAE20_difference_db=sel_whole-refs[i]['M5_LAE_db'],
            candidate_LAE10_difference_db=sel_10-refs[i]['M5_LAE_db'])
        assert abs(item['LAeq_20s_db']+10*np.log10(20)-sel_whole)<1e-10
        stats.append(item)
        for ti,level in zip(t,bins):timeseries.append(dict(file=p.name,time_seconds=float(ti),LAeq_100ms_db=float(level)))
        ax.plot(t,bins,lw=1.3,label=f'ev{i+1}')
    ax.set(xlabel='Time within stored 20 s clip (s)',ylabel='A-weighted 100 ms level (dB re 20 µPa)',xlim=(0,20))
    ax.set_title('Source-documented pressure histories\nMatrice 300, nominal 10 m / 15 m/s; illustrative A-weighting',loc='left',fontsize=12)
    ax.grid(alpha=.2);ax.legend()
    fig.supxlabel('Provider documents Pa and ground correction. Background retained; not urban exposure or welfare validation.',fontsize=8)
    for ext in ['png','pdf']:fig.savefig(BASE/f'pressure_envelopes.{ext}',dpi=200)
    with (BASE/'pressure_envelopes.csv').open('w') as f:
        w=csv.DictWriter(f,fieldnames=timeseries[0]);w.writeheader();w.writerows(timeseries)
    out=dict(status='provider-documented Pa, numeric consistency check; not independently calibrated measurement chain',
        checks=checks,files=stats,all_same_condition_workbook_rows=refs,
        mapping_note='WAV ev1-3 -> first three workbook rows is an unverified order assumption; all five rows retained.',
        limitations=['Calibration reference tone level not documented in retrieved sources.',
        'Exporter-to-version3 files has no independent hash-linked provenance.',
        'Approximate digital A-weighting, 125 ms exponential Fast, zero initial filter state; no class certification.',
        'No additional /2 or -6 dB applied. No background subtraction. Stored clips do not prove full event support.',
        'No urban reflection/diffraction model, hover profile, payload model, or welfare interpretation.'])
    (BASE/'pressure_diagnostics.json').write_text(json.dumps(out,indent=2)+'\n')
    print(json.dumps(out,indent=2))

if __name__=='__main__':main()
