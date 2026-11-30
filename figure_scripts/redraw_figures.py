"""Rebuild the manuscript figures from archived geometry and numerical records."""
from pathlib import Path
import ast, csv, hashlib, importlib.util, json, math, sys, types
from collections import defaultdict
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.collections import LineCollection, PolyCollection
from matplotlib.lines import Line2D
from matplotlib.patches import Patch, Rectangle
from shapely.geometry import shape, box
from shapely.ops import unary_union

import os
ROOT=Path(__file__).resolve().parents[1]
R=Path(os.environ['QUIET_FIGURE_OUTPUT']).resolve()
CITY=ROOT/'archive/city_acoustic'
FIG=R; QA=R/'diagnostics'; QA.mkdir(exist_ok=True)
INK='#263B4B'; MUTED='#6C7C87'; TEAL='#247B8A'; TERRA='#C16A49'; GREY='#D1D5D8'; GOLD='#DDA53C'
ROUTES={0:'#247BA0',1:'#D28B38',2:'#8667A2',7:'#3B8D77',8:'#C16F84',11:'#9B9839'}
VARS=['nominal','fleet3','quiet3db','combined']
VL=['2 UAVs, nominal','3 UAVs, nominal','2 UAVs, −3 dB','3 UAVs, −3 dB']
INPUTS={}; REPORT={}
NAMES={'1': 'china_districts_20261001__figures__study_area', '2': 'china_presentation_20261001__figures__scene_3d', '3': 'operations_comparison_20261002__figures__temporal_reorganization', '4': 'operations_comparison_20261002__figures__policy_retention', '5': 'evidence_integration_20261002__figures__time_costs', '6': 'china_presentation_20261001__figures__spacetime_comparison', '7': 'admission_mitigation_20261002__figures__paired_resource_cases', '8': 'execution_uncertainty_20261002__figures__execution_recourse', 'S1': 'operational_analysis__allowance_tradeoff', 'S2': 'china_mitigation__summary__shanghai_layouts', 'S3': 'china_presentation_20261001__figures__all_scenes_3d', 'S4': 'operations_comparison_20261002__figures__exposure_and_catalogue', 'S5': 'execution_uncertainty_20261002__figures__constraint_sensitivity'}

def style():
 plt.rcParams.update({'xtick.direction':'out','ytick.direction':'out','axes.grid':False,
  'axes.spines.left':True,'axes.spines.bottom':True,'savefig.bbox':None,
  'axes.titleweight':'normal','axes.titlelocation':'left','axes.labelweight':'normal'})
 plt.rcParams.update({'figure.dpi':100,'xtick.major.size':3.5,'ytick.major.size':3.5,'xtick.major.width':.8,'ytick.major.width':.8,'lines.linewidth':1.5,'patch.linewidth':1.0})
 plt.rcParams.update({'font.family':'sans-serif','font.sans-serif':['DejaVu Sans'],'font.size':7.2,'axes.labelsize':7.2,'axes.titlesize':8,
 'xtick.labelsize':6.5,'ytick.labelsize':6.5,'legend.fontsize':6.5,'legend.frameon':False,
 'text.color':INK,'axes.labelcolor':INK,'xtick.color':MUTED,'ytick.color':MUTED,
 'axes.edgecolor':'#AAB5BD','axes.linewidth':.6,'axes.spines.top':False,'axes.spines.right':False,
 'svg.fonttype':'none','pdf.fonttype':42,'ps.fonttype':42,'savefig.facecolor':'white','hatch.linewidth':.55})

def track(p):
 p=Path(p);INPUTS[str(p.relative_to(ROOT))]=hashlib.sha256(p.read_bytes()).hexdigest();return p

def read(p):return json.loads(track(p).read_text())
def table(p):return list(csv.DictReader(track(p).open()))
def module(name,path):
 spec=importlib.util.spec_from_file_location(name,path);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m

def panel(ax,letter,title,y=1.04):
 ax.text(0,y,letter,transform=ax.transAxes,fontweight='bold',fontsize=9,va='bottom')
 ax.annotate(title,xy=(0,y),xycoords='axes fraction',xytext=(14,0),textcoords='offset points',fontsize=7.5,va='bottom',annotation_clip=False)

def save(fig,num,axes,ids,rows=None,exemptions=None,columns=None):
 fig.canvas.draw()
 renderer=fig.canvas.get_renderer()
 texts=[]
 for t in fig.findobj(matplotlib.text.Text):
  if t.get_visible() and t.get_text().strip():
   bb=matplotlib.text.Text.get_window_extent(t,renderer)
   if bb.width>0 and bb.height>0:texts.append((t,bb))
 overlap=[]
 for i,(a,ba) in enumerate(texts):
  for b,bb in texts[i+1:]:
   if ba.overlaps(bb):overlap.append([a.get_text(),b.get_text()])
 outside=[t.get_text() for t,b in texts if b.x0<-.5 or b.y0<-.5 or b.x1>fig.bbox.x1+.5 or b.y1>fig.bbox.y1+.5]
 (QA/f'{num}.text_geometry.json').write_text(json.dumps({'overlap_candidates':overlap,'outside_candidates':outside},indent=2))
 for ext in ['pdf','svg','png']:
  fig.savefig(FIG/f'Figure_{num}.{ext}',dpi=400)
 REPORT[num]={'width_mm':float(fig.get_figwidth()*25.4),'height_mm':float(fig.get_figheight()*25.4),'panels':ids}
 plt.close(fig)

def routelegend(fig,y,ncol=6):
 fig.legend([Line2D([0],[0],color=c,lw=1.6) for c in ROUTES.values()],
  [f'Order {j}' for j in ROUTES],loc='lower center',bbox_to_anchor=(.5,y),ncol=ncol,columnspacing=1.1,handlelength=1.3)

spatial=module('spatial_source',CITY/'china_presentation_20261001/plot_figures.py')
style()
case=read(CITY/'china_3d_figures/source_data/case.json')
scenes=[read(CITY/f'china_3d_figures/source_data/{r}_scene.json') for r in ['lower_demand','middle_demand','higher_demand']]
meshes=[spatial.meshes(s) for s in scenes]


def fig1():
 m=module('district_source_revision',ROOT/'figure_scripts/map_source.py')
 m.BASE=CITY/'china_districts_20261001';m.QA=QA
 def tracked_read(n):
  p=m.BASE/'source_data'/n
  if not p.exists():p=m.BASE.parent/'china_study_area_20261001/source_data'/n
  return read(p)
 m.read=tracked_read
 from shapely.geometry import Point,LineString
 def labels(fig,ax,districts,tiles):
  fig.canvas.draw();renderer=fig.canvas.get_renderer()
  view=box(ax.get_xlim()[0],ax.get_ylim()[0],ax.get_xlim()[1],ax.get_ylim()[1]).buffer(-450)
  boundary=unary_union([shape(d['geometry']).boundary for d in districts])
  occupied=[shape(t['geometry']).buffer(450) for t in tiles]
  for tile in tiles:
   occupied.append(LineString([np.array(tile['origin_utm_m'])+1000,m.ANCHORS[tile['code']]]).buffer(400))
  results=[]
  for name in ['Jiading','Putuo','Pudong New Area','Changning']:
   poly=shape(next(d['geometry'] for d in districts if d['properties']['name']==name))
   visible=poly.intersection(view)
   anchor=visible.representative_point()
   if name=='Pudong New Area':anchor=Point(369000,3437500)
   if name=='Changning':
    joint=poly.intersection(shape(tiles[0]['geometry']))
    if not joint.is_empty:anchor=joint.representative_point()
   t=ax.text(0,0,name,fontsize=5.8,color='#667E8C',ha='center',va='center',zorder=9)
   bb=t.get_window_extent(renderer);dx=np.diff(ax.get_xlim())[0]/ax.bbox.width;dy=np.diff(ax.get_ylim())[0]/ax.bbox.height
   hx=bb.width*dx/2+180;hy=bb.height*dy/2+180
   area=view if name=='Changning' else visible
   candidates=[]
   for x in np.linspace(area.bounds[0]+hx,area.bounds[2]-hx,110):
    for y in np.linspace(area.bounds[1]+hy,area.bounds[3]-hy,110):
     if name=='Changning' and y>anchor.y-1500:continue
     rect=box(x-hx,y-hy,x+hx,y+hy)
     if area.covers(rect) and not rect.intersects(boundary) and not any(rect.intersects(o) for o in occupied):
      dist=(x-anchor.x)**2+(y-anchor.y)**2
      candidates.append((dist,x,y,rect))
   assert candidates,name
   _,x,y,rect=min(candidates,key=lambda z:z[0]);t.set_position((x,y));occupied.append(rect.buffer(200))
   if name=='Changning':
    ax.annotate('',(anchor.x,anchor.y),(x,y),arrowprops=dict(arrowstyle='-',lw=.5,color='#667E8C',shrinkA=13,shrinkB=2),zorder=7)
   results.append({'name':name,'label_xy':[x,y],'anchor_xy':[anchor.x,anchor.y],'label_clear_of_boundaries':True,'anchor_inside_district':poly.covers(anchor)})
  (QA/'district_label_positions.json').write_text(json.dumps(results,indent=2))
 m.district_labels=labels
 original_save=plt.Figure.savefig;original_close=plt.close;captured=[]
 def capture(fig,*a,**kw):
  if not captured:captured.append(fig)
 plt.Figure.savefig=capture;plt.close=lambda *a,**kw:None
 try:m.main()
 finally:plt.Figure.savefig=original_save;plt.close=original_close
 f=captured[0]
 save(f,'1',f.axes,['a','b','c'],[{'id':'map','panels':['a','b','c']}],
  [{'panels':['a','b','c'],'checks':['panel-width'],'reason':'Regional and city maps retain appropriate geographic aspect ratios.'}])


def fig2():
 style();f=plt.figure(figsize=(183/25.4,106/25.4))
 a=spatial.frame(f,[.025,.23,.55,.65]);b=spatial.frame(f,[.635,.23,.34,.65])
 scene=scenes[0];mesh=meshes[0];coords,_=spatial.roads(scene)
 spatial.spatial(a,scene,mesh,case)
 # Visual projection guides are not ascent/descent trajectories.
 west=coords[scene['west_depot']]*1000
 anchors=[(west,INK)]
 for r in case['arms'][0]['routes']:
  p=np.asarray(r['points']);k=np.argmin(abs(p[:,2]-r['service_completion']))
  anchors.append((p[k,:2],ROUTES[r['job']]))
 for xy,col in anchors:
  guide=spatial.project(np.vstack([spatial.xyz([xy],0),spatial.xyz([xy],case['height_m'])]))
  a.plot(*guide.T,color=col,lw=.65,ls=(0,(2,2)),alpha=.7,zorder=4)
  a.scatter(*guide[0],marker='o',s=9,facecolor='white',edgecolor=col,lw=.6,zorder=4)
 spatial.plan(b,scene,mesh,case)
 for t in list(b.texts):
  if t.get_text()=='N' or (t.get_text()=='' and hasattr(t,'arrow_patch')):t.remove()
 b.annotate('',(1.85,-.04),(1.85,-.34),arrowprops=dict(arrowstyle='-|>',lw=.8,color=INK),annotation_clip=False)
 b.text(1.68,-.20,'N',ha='center',va='center',fontsize=7)
 for r in sorted(case['arms'][0]['routes'],key=lambda x:len(x['points']),reverse=True):
  p=np.asarray(r['points'])[:,:2]/1000
  b.plot(*p.T,color=ROUTES[r['job']],lw=1.05,zorder=3.5)
 panel(a,'a','Flight paths above residences');panel(b,'b','Routes in plan view')
 routelegend(f,.105)
 f.legend([Patch(facecolor=spatial.ROOF),Patch(facecolor=spatial.RES),Line2D([],[],marker='x',color='#7C5040',ls=''),
  Line2D([],[],marker='s',color=INK,ls=''),Line2D([],[],marker='D',color='#776885',ls='')],
  ['Buildings','Protected residences','Receiver','West depot','East depot'],loc='lower center',bbox_to_anchor=(.5,.045),ncol=5,columnspacing=1)
 save(f,'2',[a,b],['a','b'],[{'id':'views','panels':['a','b']}],
  [{'panels':['a','b'],'checks':['panel-width'],'reason':'Axonometric and plan views have different widths.'}])


def fig3():
 style()
 sel=read(CITY/'operations_comparison_20261002/figures/mechanism_selection.json')
 g=read(CITY/f'operations_comparison_20261002/runs/g{sel["group"]:02d}/result.json')
 m=read(CITY/'china_multidate/inputs'/g['environment']/'options.json')
 inst=next(i for i in m['instances'] if i['seed']==g['seed'])
 # Load only the existing deterministic matrix constructor; no optimizer is called.
 tree=ast.parse(track(CITY/'solve_city.py').read_text())
 fn=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='prepare')
 ns={'np':np,'math':math,'defaultdict':defaultdict}
 exec(compile(ast.Module(body=[fn],type_ignores=[]),'<prepare>','exec'),ns)
 data=ns['prepare'](m,inst)
 sys.path.insert(0,str(CITY.parent/'data_audit'))
 from audit_continuous_quiet import quiet_gaps
 c=sel['receiver'];start=sel['window_start'];dt=m['cfg']['step'];H=m['cfg']['horizon'];W=m['cfg']['window'];pref=20e-6
 f,axes=plt.subplots(2,1,figsize=(183/25.4,112/25.4),sharex=True)
 exports=[]
 for ax,w,letter,title,col in zip(axes,[sel['baseline'],sel['quiet']],'ab',['Exposure first','Exposure + continuous quiet'],[MUTED,TEAL]):
  E=data['energies'][:,:,w['chosen']].sum(axis=2)[c];db=np.clip(10*np.log10(np.maximum(E,pref**2*100)/pref**2),20,None)
  ax.step(np.arange(len(E)+1)*dt,np.r_[db,db[-1]],where='post',color=col,lw=1.1)
  ax.axhline(45,color=TERRA,ls='--',lw=.8)
  gaps=quiet_gaps([(i*dt,(i+1)*dt) for i,e in enumerate(E) if e>pref**2*10**4.5+1e-14],H)
  a,b=max(((max(a,start),min(b,start+W)) for a,b in gaps if b>start and a<start+W),key=lambda z:z[1]-z[0])
  ax.axvspan(a,b,color='#96CEC0',alpha=.35)
  ax.text((a+b)/2,57,f'{b-a:g} s quiet in this window',ha='center',color='#176452',fontsize=7)
  panel(ax,letter,f'{title}, global minimum {w["metrics"]["minimum_quiet_lower_seconds"]:g} s')
  ax.set_ylim(19,65);ax.set_yticks([20,30,40,50,60]);ax.grid(axis='y',alpha=.15)
  exports.extend({'arm':letter,'time_s':i*dt,'pressure_squared':float(e),'display_dba':float(v)} for i,(e,v) in enumerate(zip(E,db)))
 axes[-1].set_xlim(start,start+W);axes[-1].set_xlabel('Time from scenario start (s)')
 f.supylabel('Drone contribution bound (dBA)',x=.025,fontsize=8)
 f.subplots_adjust(left=.105,right=.98,bottom=.12,top=.90,hspace=.36)
 save(f,'3',list(axes),['a','b'])
 (R/'figure3_trace.json').write_text(json.dumps(exports))


def fig4():
 style();agg=read(CITY/'operations_comparison_20261002/summary/summary.json')['aggregate']
 policies=['joint','route_eligible','batch_extended','exposure0','exposure60']
 labels=['Joint scheduling','Eligible route first','Batch: 190 rules','Exposure: +0 s/customer','Exposure: +60 s/customer']
 f,axes=plt.subplots(1,3,figsize=(183/25.4,91/25.4),sharey=True)
 for ax,q,letter in zip(axes,[60,180,360],'abc'):
  for i,pol in enumerate(policies):
   row=agg[f'strict_{pol}_q{q}'];left=0;vals=[row[k] for k in ['full','infeasible','unresolved']]
   for value,col in zip(vals,[TEAL,TERRA,GREY]):
    ax.barh(i,value,left=left,height=.58,color=col,edgecolor='white',lw=.4)
    # Exact counts appear once in the F / E / U column.
    left+=value
   assert left==36
   ax.text(1.035,i,' / '.join(map(str,vals)),transform=ax.get_yaxis_transform(),fontsize=6.2,va='center')
  ax.text(1.035,1.025,'F / E / U',transform=ax.transAxes,fontsize=6.2)
  panel(ax,letter,f'{q//60} min quiet',y=1.10)
  ax.set_xlim(0,36);ax.set_xticks([0,12,24,36]);ax.set_xlabel('Groups');ax.set_yticks(range(5),labels)
  ax.grid(axis='x',alpha=.15);ax.set_axisbelow(True);ax.axhline(2.5,color='.8',lw=.5)
 axes[0].invert_yaxis()
 f.legend([Patch(facecolor=c) for c in [TEAL,TERRA,GREY]],['Full retention (F)','Excluded (E)','Unresolved (U)'],ncol=3,loc='lower center',bbox_to_anchor=(.58,.02))
 f.subplots_adjust(left=.215,right=.895,bottom=.25,top=.80,wspace=.58)
 save(f,'4',list(axes),list('abc'),[{'id':'quiet','panels':list('abc')}])


def retention(num,path,extension=False):
 style();data=read(path)['aggregates'];f,axes=plt.subplots(1,2,figsize=(183/25.4,92/25.4),sharey=True)
 for ax,q,letter in zip(axes,[180,360],'ab'):
  rows=[next(r for r in data if r['variant']==v and r['q']==q and (not extension or r['receivers']==32)) for v in VARS]
  for y,r in enumerate(rows):
   left=0
   for key,col in [('full',TEAL),('excluded',TERRA),('unresolved',GREY)]:
    n=r[key];ax.barh(y,n,left=left,height=.62,color=col,edgecolor='white',lw=.4)
    if n:ax.text(left+n/2,y,str(n),ha='center',va='center',fontsize=6.8,color='white' if key=='full' else INK,zorder=5)
    left+=n
   assert left==36
  panel(ax,letter,f'{q} s continuous quiet',y=1.13)
  ax.set_xlim(0,36.3);ax.set_xticks(range(0,37,6));ax.set_xlabel('Operational groups');ax.grid(axis='x',alpha=.15);ax.set_axisbelow(True)
  if extension and q==360:
   ext=table(ROOT/'source_data/revision_20261115__extended_budget.csv')
   assert len(ext)==10 and sum(r['classification']=='excluded' for r in ext)==9
   ax.add_patch(Rectangle((26,-.31),9,.62,facecolor='none',edgecolor=TERRA,hatch='////',lw=.6,zorder=4))
   ax.annotate('9 of 10 excluded at 600 s',(30.5,-.31),xytext=(18.5,-1.03),ha='center',fontsize=6.4,
    arrowprops=dict(arrowstyle='-',color=TERRA,lw=.6,shrinkA=3,shrinkB=2),annotation_clip=False)
 axes[0].set_yticks(range(4),VL);axes[0].set_ylim(3.55,-.75)
 f.legend([Patch(facecolor=c) for c in [TEAL,TERRA,GREY]],['Full retention','Full retention excluded','Unresolved'],ncol=3,loc='lower center',bbox_to_anchor=(.57,.02))
 f.subplots_adjust(left=.195,right=.985,bottom=.25,top=.76,wspace=.10)
 save(f,num,list(axes),['a','b'],[{'id':'retention','panels':['a','b']}])


def gantt(ax,arm,letter,title):
 for r in arm['routes']:
  lane=r['vehicle']-1;col=ROUTES[r['job']]
  ax.barh(lane,(r['end']-r['departure'])/60,left=r['departure']/60,height=.55,color=col,edgecolor='white',lw=.4)
  ax.plot([r['service_completion']/60]*2,[lane+.275,lane+.39],color=INK,lw=.75)
  ax.text((r['departure']+r['end'])/120,lane,str(r['job']),ha='center',va='center',fontsize=6.5,color='white')
 finish=max(r['end'] for r in arm['routes'])/60
 ax.axvline(finish,color=MUTED,ls=':',lw=.75)
 ax.text(finish+.35,arm['fleet']-1,f'{finish:.2f} min',fontsize=6.3,va='center')
 ax.set_xlim(0,20);ax.set_xticks([0,5,10,15,20]);ax.set_ylim(-.65,arm['fleet']-.2)
 ax.set_yticks(range(arm['fleet']),[f'UAV {i+1}' for i in range(arm['fleet'])]);ax.set_xlabel('Elapsed time (min)')
 panel(ax,letter,title)


def quiet_curve(ax,letter):
 t=np.array(case['arms'][0]['window_start_s'])/60
 for arm,col,ls,title in zip(case['arms'],[MUTED,TEAL],['--','-'],['Reference','Quiet feasible']):
  vals=np.array(arm['minimum_longest_quiet_s']);ax.plot(t,vals,color=col,ls=ls,lw=1.3,label=title)
  rotor=max(r['rotor_end'] for r in arm['routes'])/60
  plateau=t[np.flatnonzero(vals==900)[0]]
  ax.axvline(rotor,color=col,ls=':',lw=.8)
  ax.annotate(f'Final return {rotor:.2f} min',(rotor,800 if title=='Reference' else 490),
   xytext=(17,770) if title=='Reference' else (8.0,470),ha='left',fontsize=6.2,color=col,
   arrowprops=dict(arrowstyle='-',lw=.5,color=col))
  REPORT.setdefault('schedule_times',[]).append({'schedule':title,'final_rotor_end_min':rotor,
    'turnaround_end_min':max(r['end'] for r in arm['routes'])/60,'first_full_quiet_window_start_min':float(plateau)})
 ax.axhline(365,color=TERRA,ls=(0,(3,2)),lw=.8);ax.text(30,390,'365 s',ha='right',color=TERRA,fontsize=6.3)
 ax.set_xlim(0,30);ax.set_ylim(0,1000);ax.set_xticks(range(0,31,5));ax.set_yticks([0,300,600,900])
 ax.set_xlabel('Start of aligned 900 s window (min)');ax.set_ylabel('Minimum longest\nquiet run (s)')
 panel(ax,letter,'Continuous quiet across 32 receivers');ax.legend(loc='lower right',ncol=2)


def fig6():
 style();f=plt.figure(figsize=(183/25.4,176/25.4));axes=[]
 for i,arm in enumerate(case['arms']):
  ax=f.add_axes([.065+i*.5,.60,.37,.355],projection='3d',computed_zorder=False);axes.append(ax)
  spatial.style_time(ax)
  ax.plot([0,2,2,0,0],[0,0,2,2,0],[0]*5,color='#C4CDD2',lw=.7)
  p0=np.array(arm['routes'][0]['points'][0])[:2]/1000
  ax.plot([p0[0]]*2,[p0[1]]*2,[0,18],color=MUTED,ls=':',lw=.8)
  for r in arm['routes']:
   p=np.asarray(r['points']);ax.plot(p[:,0]/1000,p[:,1]/1000,p[:,2]/60,color=ROUTES[r['job']],lw=1)
   ax.scatter(p[0,0]/1000,p[0,1]/1000,p[0,2]/60,marker='s',s=9,color=ROUTES[r['job']],depthshade=False)
   k=np.argmin(abs(p[:,2]-r['service_completion']))
   ax.scatter(p[k,0]/1000,p[k,1]/1000,p[k,2]/60,s=10,color=ROUTES[r['job']],depthshade=False,edgecolor='white',lw=.3)
  ax.text(p0[0]-.14,p0[1]-.10,0,'W',fontsize=6.5,color=INK,ha='right')
  ax.text2D(0,1.04,'ab'[i],transform=ax.transAxes,fontweight='bold',fontsize=9)
  ax.text2D(.08,1.04,'Reference: 2 UAVs' if i==0 else 'Quiet feasible: 3 UAVs',transform=ax.transAxes,fontsize=7.5)
 for i,arm in enumerate(case['arms']):
  ax=f.add_axes([.10+i*.49,.37,.36,.16]);axes.append(ax)
  gantt(ax,arm,'cd'[i],'Vehicle occupation')
 routelegend(f,.285)
 ax=f.add_axes([.10,.085,.86,.145]);axes.append(ax);quiet_curve(ax,'e')
 save(f,'6',axes,list('abcde'),[{'id':'space','panels':['a','b']},{'id':'gantt','panels':['c','d']}],
  [{'panels':['e'],'checks':['row','column'],'reason':'The bottom quiet curve intentionally spans both columns.'}])


def blocked(ax,ag,letter='a'):
 x=np.array([0,1]);width=.29
 for delta,v,col,name in [(-.17,'nominal',MUTED,'Nominal'),(.17,'quiet3db',TEAL,'−3 dB')]:
  vals=[next(a for a in ag if a['q']==q and a['variant']==v)['singleton_blocked_customers'] for q in [180,360]]
  for xx,yy in zip(x+delta,vals):
   ax.bar(xx,yy,width=width,color=col);ax.text(xx,yy+4,str(yy),ha='center',fontsize=7,fontweight='bold')
 ax.set_xticks(x,['180 s','360 s']);ax.set_ylabel('Blocked accepted orders');ax.set_ylim(0,53);ax.set_yticks([0,15,30,45])
 ax.set_xlabel('Required quiet duration');panel(ax,letter,'Individual-flight eligibility')
 ax.legend([Patch(facecolor=MUTED),Patch(facecolor=TEAL)],['Nominal','−3 dB'],loc='upper left',fontsize=6)
 ax.set_axisbelow(True)


def fig7():
 style();ag=read(CITY/'admission_mitigation_20261002/summary/summary.json')['aggregates']
 f=plt.figure(figsize=(183/25.4,108/25.4))
 a=f.add_axes([.10,.53,.30,.34]);blocked(a,ag)
 c=f.add_axes([.55,.53,.42,.34]);data=read(CITY/'admission_mitigation_20261002/summary/group01_added_customer.json')
 for variant,col,marker,label in [('nominal',TERRA,'o','Nominal'),('quiet3db',TEAL,'s','−3 dB')]:
  rows=[r for r in data['rows'] if r['variant']==variant];assert len(rows)==16
  c.plot(np.array([r['departure'] for r in rows])/60,[r['quiet'] for r in rows],color=col,marker=marker,ms=2.9,lw=.7,label=label)
  v=rows[0]['quiet'];label_y=352 if variant=='nominal' else v+3
  c.text(13.55,label_y,f'{v:g} s',ha='right',fontsize=6.5,color=col)
 c.axhline(360,color=INK,ls='--',lw=.7)
 c.text(6.1,365,'360 s requirement',fontsize=6.5)
 c.set_ylim(348,410);c.set_yticks([350,360,380,400]);c.set_xlim(5.8,13.7);c.set_xticks([6,8,10,12,13.5])
 c.set_xlabel('Candidate departure (min)');c.set_ylabel('Minimum continuous quiet (s)')
 panel(c,'b','Customer 11: all 16 options');c.legend(loc='upper right',ncol=2,fontsize=6.5)
 b=f.add_axes([.10,.12,.87,.19]);matrix=[]
 for i in [0,1]:
  case1=read(CITY/f'admission_mitigation_20261002/runs/g{i:02d}/result.json');row=[]
  b.text(-1.24,i,f'Group {i:02d} ({"west" if i==0 else "east"})\n{case1["target"]} accepted orders',ha='left',va='center',fontsize=6.5)
  for j,v in enumerate(VARS):
   r=next(a for a in case1['arms'] if a['variant']==v and a['q']==360)['retention'];assert r['lower']==r['upper']
   n=r['lower'];total=case1['target'];row.append([n,total]);col=TEAL if n==total else TERRA
   b.add_patch(Rectangle((j-.43,i-.22),.86,.44,facecolor=col,alpha=.14,edgecolor='none'))
   b.plot([j-.43,j-.43],[i-.22,i+.22],color=col,lw=1.1)
   b.text(j,i,f'{n} / {total}',ha='center',va='center',fontsize=7.2,color=INK)
  matrix.append(row)
 b.set_xlim(-1.3,3.55);b.set_ylim(1.48,-.55);b.set_yticks([])
 b.set_xticks(range(4),['2 UAVs\nNominal','3 UAVs\nNominal','2 UAVs\n−3 dB','3 UAVs\n−3 dB']);b.xaxis.tick_top();b.tick_params(length=0,pad=5)
 for spine in b.spines.values():spine.set_visible(False)
 panel(b,'c','Joint scheduling: retained / accepted orders',y=1.53)
 f.legend([Patch(facecolor=TEAL,alpha=.35),Patch(facecolor=TERRA,alpha=.35)],['Full retention','Full retention excluded'],loc='lower center',bbox_to_anchor=(.58,.015),ncol=2)
 save(f,'7',[a,c,b],['a','b','c'],[{'id':'diagnostics','panels':['a','b']}],
  [{'panels':['a','b'],'checks':['panel-width'],'reason':'The departure response has more x positions than the count comparison.'},{'panels':['c'],'checks':['row','column'],'reason':'The thin resource matrix spans the same outer edges as the diagnostic panels.'}])
 REPORT['customer11']={'options_per_source':16,'matrix':matrix,'nominal_quiet_s':357.5,'reduced_quiet_s':395.0,'padded_pass_counts':[sum(r['padded360'] for r in data['rows'] if r['variant']==v) for v in ['nominal','quiet3db']]}


PERT_IDS=['source02','source1','source3','position1','position2','position3','joint1','joint2','joint3']
PERT_LABELS=['Source +0.2 dB','Source +1 dB','Source +3 dB','Position P1','Position P2','Position P3','+1 dB + P1','+1 dB + P2','+1 dB + P3']

def execution(num,paired):
 style();raw=read(CITY/'execution_uncertainty_20261002/summary/summary.json')['aggregates'];ag={(a['q'],a['scenario']):a for a in raw}
 keys=['fixed_all','restored','failed_excluded','failed_unresolved'] if paired else ['full','excluded','unresolved']
 colors=[TEAL,GOLD,TERRA,GREY] if paired else [TEAL,TERRA,GREY]
 labels=['Fixed schedule feasible','Recovered by rescheduling','Full recourse excluded','Recourse unresolved'] if paired else ['Full retention','Full retention excluded','Unresolved']
 present=[i for i,k in enumerate(keys) if any(ag[q,s][k] for q in [180,360] for s in PERT_IDS)]
 if paired:assert present==[0,1,2]
 f,axes=plt.subplots(1,2,figsize=(183/25.4,111/25.4),sharey=True)
 for ax,q,letter in zip(axes,[180,360],'ab'):
  total=(29 if q==180 else 12) if paired else 36
  for y,sid in enumerate(PERT_IDS):
   left=0
   for k,col in zip(keys,colors):
    val=ag[q,sid][k];ax.barh(y,val,left=left,height=.67,color=col,edgecolor='white',lw=.45)
    if val:ax.text(left+val/2,y,str(val),ha='center',va='center',fontsize=6.7,color='white' if col==TEAL else INK)
    left+=val
   assert left==total
  panel(ax,letter,f'{q} s quiet (n = {total})')
  ax.set_xlim(0,total+.2);ax.set_xticks([0,6,12,18,24,29] if total==29 else range(0,total+1,3 if total==12 else 6))
  ax.set_xlabel('Nominally feasible groups' if paired else 'All operational groups');ax.grid(axis='x',alpha=.15);ax.set_axisbelow(True)
  for yy in [2.5,5.5]:ax.axhline(yy,color=MUTED,ls=':',lw=.5)
 axes[0].set_yticks(range(9),PERT_LABELS);axes[0].invert_yaxis()
 f.legend([Patch(facecolor=colors[i]) for i in present],[labels[i] for i in present],loc='lower center',bbox_to_anchor=(.58,.025),ncol=2 if paired else 3)
 f.subplots_adjust(left=.18,right=.985,top=.89,bottom=.21,wspace=.14)
 save(f,num,list(axes),['a','b'],[{'id':'execution','panels':['a','b']}])


def s1():
 style();rows=table(ROOT/'source_data/salford_allowance_grid.csv')
 f,axes=plt.subplots(1,3,figsize=(183/25.4,92/25.4),sharey=True)
 states=['within_allowance','above_allowance','retention_loss','unresolved_time','unresolved_retention'];cols=[TEAL,GOLD,TERRA,'#D1D5D8','#7D8790']
 for ax,q,letter in zip(axes,[60,180,360],'abc'):
  rr=[r for r in rows if int(r['q'])==q];bottom=np.zeros(5)
  for key,col in zip(states,cols):
   vals=np.array([int(r[key]) for r in rr]);ax.bar(range(5),vals,bottom=bottom,color=col,edgecolor='white',lw=.4,width=.75)
   if key=='within_allowance':
    for i,v in enumerate(vals):ax.text(i,v/2,str(v),ha='center',va='center',color='white',fontsize=7)
   bottom+=vals
  assert np.all(bottom==72)
  panel(ax,letter,f'{q//60} min quiet')
  ax.set_xticks(range(5),[r['allowance_mean_s'] for r in rr]);ax.set_xlabel('Mean time allowance (s)');ax.set_ylim(0,74);ax.set_yticks(range(0,73,12))
 axes[0].set_ylabel('Problems (n = 72)')
 f.legend([Patch(facecolor=c) for c in cols],['Retained, within allowance','Retainable, above allowance','Full retention excluded','Cost unresolved','Retention unresolved'],loc='lower center',bbox_to_anchor=(.53,.015),ncol=3)
 f.subplots_adjust(left=.075,right=.985,top=.87,bottom=.28,wspace=.16)
 save(f,'S1',list(axes),list('abc'),[{'id':'allowance','panels':list('abc')}])


def s2():
 style();f,axes=plt.subplots(1,3,figsize=(183/25.4,83/25.4),sharey=True)
 for ax,name,title,letter in zip(axes,['lower_demand','middle_demand','higher_demand'],['Lower volume','Middle volume','Higher volume'],'abc'):
  w=read(CITY/f'china_multidate/inputs/{name}_west/city.json');e=read(CITY/f'china_multidate/inputs/{name}_east/city.json')
  xy={n['id']:np.array(n['xy'])/1000 for n in w['nodes']}
  ax.add_collection(LineCollection([[xy[e['a']],xy[e['b']]] for e in w['edges']],colors='#ADB8BF',lw=.4))
  dest=sorted({j['destination_node'] for i in w['instances'] for j in i['jobs']});p=np.array([xy[i] for i in dest]);rec=np.array([r['xy'] for r in w['receivers']])/1000
  ax.scatter(*p.T,s=6,color='#6CA38D',label='Offered destinations')
  ax.scatter(*rec[8:].T,s=12,marker='x',color=TERRA,lw=.65,label='Other 24 receivers')
  ax.scatter(*rec[:8].T,s=15,marker='x',color='#7D3427',lw=1,label='First 8 receivers')
  for c,mark,col,l in [(w,'s',INK,'W'),(e,'D','#776885','E')]:
   p=xy[c['depot']];ax.scatter(*p,s=25,marker=mark,color=col,edgecolor='white',lw=.4,label=l+' depot')
  ax.set(xlim=(-.04,2.04),ylim=(-.04,2.04),xticks=[0,1,2],yticks=[0,1,2],xlabel='Easting (km)');ax.set_aspect('equal');panel(ax,letter,title)
 axes[0].set_ylabel('Northing (km)');handles,labels=axes[0].get_legend_handles_labels()
 f.legend(handles,labels,loc='lower center',bbox_to_anchor=(.52,.015),ncol=3)
 f.subplots_adjust(left=.07,right=.985,top=.86,bottom=.27,wspace=.21)
 save(f,'S2',list(axes),list('abc'),[{'id':'maps','panels':list('abc')}])


def s3():
 style();f=plt.figure(figsize=(183/25.4,138/25.4));axes=[]
 for y,arm,l,title in zip([.73,.43],case['arms'],'ab',['Reference: 2 UAVs','Quiet feasible: 3 UAVs']):
  ax=f.add_axes([.105,y,.84,.17]);gantt(ax,arm,l,title);axes.append(ax)
 ax=f.add_axes([.105,.10,.84,.20]);quiet_curve(ax,'c');axes.append(ax)
 save(f,'S3',axes,list('abc'),columns=[{'id':'time','panels':list('abc')}])


def s4():
 style();f=plt.figure(figsize=(183/25.4,64/25.4));axes=[]
 for i,(scene,mesh,title) in enumerate(zip(scenes,meshes,['Lower volume','Middle volume','Higher volume'])):
  ax=spatial.frame(f,[.025+i*.33,.25,.29,.59]);spatial.spatial(ax,scene,mesh);panel(ax,'abc'[i],title);axes.append(ax)
 f.legend([Patch(facecolor=spatial.ROOF),Patch(facecolor=spatial.RES),Line2D([],[],marker='s',color=INK,ls=''),Line2D([],[],marker='D',color='#776885',ls='')],
  ['Buildings','Protected residences','West depot','East depot'],loc='lower center',bbox_to_anchor=(.5,.045),ncol=4)
 save(f,'S3',axes,list('abc'),[{'id':'scenes','panels':list('abc')}])


def s5():
 style();rows=table(CITY/'operations_comparison_20261002/summary/natural_quiet.csv');by={(int(r['index']),r['label']):r for r in rows}
 palette={'lower_demand':'#247BA0','middle_demand':'#D28B38','higher_demand':'#3B8D77'}
 f,axes=plt.subplots(1,2,figsize=(183/25.4,93/25.4))
 for region,col in palette.items():
  pts=[(float(by[j,'strict_joint_q0']['min_quiet']),float(by[j,'strict_exposure60_q0']['min_quiet'])) for j in range(36) if by[j,'strict_joint_q0']['region']==region]
  axes[0].scatter(*np.array(pts).T,s=19,color=col,edgecolor='white',lw=.4,label=region.split('_')[0].capitalize())
 a=axes[0];a.plot([0,480],[0,480],color=MUTED,ls='--',lw=.6);a.axhline(360,color='.75',lw=.5);a.axvline(360,color='.75',lw=.5)
 a.set(xlim=(0,480),ylim=(0,480),xticks=[0,120,240,360,480],yticks=[0,120,240,360,480],xlabel='Time objective: minimum quiet (s)',ylabel='Exposure objective: minimum quiet (s)')
 panel(a,'a','Natural quiet');a.legend(fontsize=6,loc='upper left')
 rows=[r for r in table(CITY/'operations_comparison_20261002/summary/catalogue_effects.csv') if r['q']=='0'];a=axes[1];positive=[]
 for r in rows:
  j=int(r['index']);lo=float(r['per_customer_lower']);hi=float(r['per_customer_upper']);val=(lo+hi)/2
  if r['classification']=='zero':val=0
  col=palette[r['region']];a.vlines(j,0,val,color=col,lw=1.1);a.scatter(j,val,s=18,color=col,zorder=4,edgecolor='white',lw=.35)
  a.errorbar(j,(lo+hi)/2,yerr=(hi-lo)/2,color=INK,lw=.6,capsize=2,zorder=5)
  if r['classification']=='positive':
   positive.append({'group':j,'lower':lo,'upper':hi,'label':f'{val:.2f}'})
   a.annotate(f'{val:.2f}',(j,val),xytext=(-4,8) if j==11 else (0,8),textcoords='offset points',ha='right' if j==11 else 'center',fontsize=6.8)
 assert len(rows)==36 and len(positive)==4
 a.set(xlim=(-1.5,36),ylim=(-.25,6.7),xticks=[0,5,11,17,23,29,35],xlabel='Scenario group',ylabel='Time reduction (s/customer)');panel(a,'b','Removing strict quiet screening')
 a.axhline(0,color=MUTED,lw=.5)
 for boundary in [11.5,23.5]:a.axvline(boundary,color='#BCC5CB',ls=(0,(3,3)),lw=.6,zorder=0)
 f.subplots_adjust(left=.085,right=.98,bottom=.18,top=.87,wspace=.38)
 save(f,'S4',list(axes),['a','b'],[{'id':'comparison','panels':['a','b']}]);REPORT['catalogue_positive_labels']=positive


def s7():
 style();ag=read(CITY/'admission_mitigation_20261002/summary/summary.json')['aggregates'];f,axes=plt.subplots(1,2,figsize=(183/25.4,78/25.4),sharey=True)
 for ax,q,l in zip(axes,[180,360],'ab'):
  vals=[next(a for a in ag if a['q']==q and a['variant']==v)['singleton_blocked_customers'] for v in ['nominal','quiet3db']]
  ax.bar([0,1],vals,color=[MUTED,TEAL],width=.5)
  for x,y in enumerate(vals):ax.text(x,y+4,str(y),ha='center',fontweight='bold')
  ax.set_xticks([0,1],['Nominal','−3 dB']);ax.set_ylim(0,53);ax.set_yticks([0,15,30,45]);ax.set_axisbelow(True);panel(ax,l,f'{q} s quiet')
 axes[0].set_ylabel('Blocked accepted orders');f.subplots_adjust(left=.1,right=.98,bottom=.17,top=.86,wspace=.15)
 save(f,'S7',list(axes),['a','b'],[{'id':'eligibility','panels':['a','b']}])


def s9():
 style();ag={(a['q'],a['scenario']):a for a in read(CITY/'execution_uncertainty_20261002/summary/summary.json')['aggregates']}
 keys=['fixed_quiet_continuous','fixed_quiet_padded','fixed_peak','fixed_exposure','fixed_all']
 f,axes=plt.subplots(1,2,figsize=(183/25.4,111/25.4),sharey=True)
 for ax,q,l in zip(axes,[180,360],'ab'):
  n=29 if q==180 else 12;counts=np.array([[ag[q,s][k] for k in keys] for s in PERT_IDS]);ax.imshow(counts/n,cmap='Blues',vmin=0,vmax=1,aspect='auto')
  for y in range(9):
   for x in range(5):ax.text(x,y,str(counts[y,x]),ha='center',va='center',fontsize=7,color='white' if counts[y,x]/n>.55 else INK)
  ax.set_xticks(range(5),['Continuous\nquiet','Padded\nquiet','Peak','Exposure','All']);ax.xaxis.tick_top();ax.tick_params(length=0,pad=5)
  panel(ax,l,f'{q} s quiet (n = {n})',y=1.17)
  for s in ax.spines.values():s.set_visible(False)
 axes[0].set_yticks(range(9),PERT_LABELS);f.subplots_adjust(left=.18,right=.985,top=.79,bottom=.05,wspace=.12)
 save(f,'B1',list(axes),['a','b'],[{'id':'sensitivity','panels':['a','b']}])



def fig5():
 style();rows=table(CITY/'evidence_integration_20261002/summary/all_settings.csv')
 palette={'lower':'#247BA0','middle':'#D28B38','higher':'#3B8D77'}
 f,axes=plt.subplots(2,2,figsize=(183/25.4,125/25.4),sharex=True,sharey=True)
 plotted=[]
 for col,q in enumerate([180,360]):
  for row,(variant,metric) in enumerate([('nominal','premium'),('fleet3','saving')]):
   ax=axes[row,col]
   rr=sorted([r for r in rows if int(r['q'])==q and r['variant']==variant and r['receivers']=='32' and r[metric+'_mean_lower']],key=lambda r:int(r['group']))
   assert len(rr)==(35 if q==180 else 18)
   for r in rr:
    group=int(r['group']);lo=float(r[metric+'_mean_lower']);hi=float(r[metric+'_mean_upper']);color=palette[r['environment'].split('_')[0]]
    assert 0<=lo<=hi and np.isfinite(hi)
    # Capped ranges are bound intervals; no midpoint is presented as a solved optimum.
    ax.vlines(group,lo,hi,color=color,lw=1.15,zorder=3)
    ax.hlines([lo,hi],group-.24,group+.24,color=color,lw=.8,zorder=3)
    if hi-lo<=.001/int(r['target']):ax.scatter(group,(lo+hi)/2,s=13,color=color,edgecolor='white',lw=.3,zorder=4)
    plotted.append({'panel':'abcd'[row*2+col],'q':q,'metric':metric,'group':group,'lower':lo,'upper':hi,'target':int(r['target'])})
   ax.axhline(0,color='#AAB5BD',lw=.6,zorder=0)
   for boundary in [11.5,23.5]:ax.axvline(boundary,color='#D2D8DC',ls=(0,(3,3)),lw=.55,zorder=0)
   ax.set(xlim=(-1,36),ylim=(-7,180),xticks=[0,6,11,17,23,29,35],yticks=[0,60,120,180])
   panel(ax,'abcd'[row*2+col],f'{q} s quiet (n = {len(rr)})')
 axes[0,0].set_ylabel('Quiet premium (s/customer)')
 axes[1,0].set_ylabel('Extra-UAV saving (s/customer)')
 for ax in axes[1]:ax.set_xlabel('Scenario group')
 f.legend([Line2D([],[],marker='o',ls='',color=c,ms=4) for c in palette.values()],['Lower-volume tile','Middle-volume tile','Higher-volume tile'],ncol=3,loc='lower center',bbox_to_anchor=(.53,.053))
 point=Line2D([],[],marker='o',ls='',color=INK,ms=3.5)
 interval=axes[0,0].errorbar([],[],yerr=[],fmt='none',color=INK,capsize=2)
 f.legend([point,interval],['Resolved within tolerance','Optimization bounds'],ncol=2,loc='lower center',bbox_to_anchor=(.53,.003))
 f.subplots_adjust(left=.10,right=.975,bottom=.22,top=.90,hspace=.34,wspace=.15)
 save(f,'5',list(axes.flat),list('abcd'),[{'id':'premiums','panels':['a','b']},{'id':'savings','panels':['c','d']}],columns=[{'id':'180','panels':['a','c']},{'id':'360','panels':['b','d']}])
 with (R/'figure5_source_data.csv').open('w') as handle:
  writer=csv.DictWriter(handle,fieldnames=list(plotted[0]));writer.writeheader();writer.writerows(plotted)
 REPORT['time_costs']={'plotted_group_intervals':len(plotted),'groups_by_duration':{'180':35,'360':18},'source':'evidence_integration_20261002/summary/all_settings.csv'}

def main():
 funcs={'1':fig1,'2':fig2,'3':fig3,'4':fig4,'5':fig5,'6':fig6,'7':fig7,'8':lambda:execution('8',True),'S1':s1,'S2':s2,'S3':s4,'S4':s5,'B1':s9}
 for num in sys.argv[1:] or list(funcs):
  funcs[num]();print('saved',num,flush=True)
  old=json.loads((R/'figure_manifest.json').read_text()) if (R/'figure_manifest.json').exists() else {}
  old.update(REPORT);(R/'figure_manifest.json').write_text(json.dumps(old,indent=2)+'\n')
  old=json.loads((R/'figure_input_hashes.json').read_text()) if (R/'figure_input_hashes.json').exists() else {}
  old.update(INPUTS);(R/'figure_input_hashes.json').write_text(json.dumps(old,indent=2)+'\n')
if __name__=='__main__':main()
