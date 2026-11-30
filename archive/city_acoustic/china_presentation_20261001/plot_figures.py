"""Publication figures from frozen city geometry and archived schedules/results."""
from pathlib import Path
import csv
import json
import sys
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.collections import PolyCollection, LineCollection
from matplotlib.colors import to_rgb
from matplotlib.lines import Line2D
from matplotlib.patches import Patch
from shapely.geometry import shape
from shapely.ops import triangulate

BASE=Path(__file__).resolve().parent
CITY=BASE.parent
DATA=CITY/'china_3d_figures/source_data'
FIG=BASE/'figures';QA=BASE/'qa'
sys.path.insert(0,str(BASE/'tools'))
from audit_panel_alignment import require_matplotlib_panel_alignment

INK='#263B4B';MUTED='#6C7C87';ROAD='#C0CBD0';ROOF='#CED8DE';RES='#C4876C'
COLORS={0:'#247BA0',1:'#D28B38',2:'#8667A2',7:'#3B8D77',8:'#C16F84',11:'#9B9839'}
STATUS=['#387E92','#C4806A','#DCE1E5']
AZ=np.deg2rad(40);EL=np.deg2rad(32)
PROJECTION=np.array([[np.cos(AZ),np.sin(AZ),0],[-np.sin(AZ)*np.sin(EL),np.cos(AZ)*np.sin(EL),np.cos(EL)]])
DEPTH=np.cross(PROJECTION[0],PROJECTION[1])
plt.rcParams.update({'font.family':'sans-serif','font.sans-serif':['DejaVu Sans'],
    'font.size':7,'axes.labelsize':7,'xtick.labelsize':6.5,'ytick.labelsize':6.5,
    'legend.fontsize':6.5,'text.color':INK,'axes.labelcolor':INK,'xtick.color':MUTED,
    'ytick.color':MUTED,'axes.edgecolor':'#AAB5BD','axes.linewidth':.65,'legend.frameon':False,
    'svg.fonttype':'none','pdf.fonttype':42,'ps.fonttype':42,'savefig.facecolor':'white'})


def read(p):return json.loads(p.read_text())
def parts(g):
    if g.geom_type=='Polygon':yield g
    elif hasattr(g,'geoms'):
        for p in g.geoms:yield from parts(p)


def roofs(p):
    if not p.interiors:return [p]
    out=[cut for tr in triangulate(p) for cut in parts(tr.intersection(p)) if cut.area>1e-9]
    assert all(len(c.interiors)==0 for c in out)
    assert abs(sum(c.area for c in out)-p.area)<max(1e-6,p.area*1e-8)
    return out


def xyz(xy,h=0):
    xy=np.asarray(xy)/1000
    return np.column_stack([xy,np.full(len(xy),h/1000*10)])


def project(points):return np.asarray(points)@PROJECTION.T


def meshes(scene):
    protected={r['building_id'] for r in scene['receivers']}
    faces=[];colors=[];flat=[];flatcolors=[]
    for b in scene['buildings']:
        color=RES if b['id'] in protected else ROOF
        for p in parts(shape(b['geometry'])):
            for r in roofs(p):
                xy=np.asarray(r.exterior.coords)[:-1]
                faces.append(xyz(xy,b['height']));colors.append(to_rgb(color))
                flat.append(xy/1000);flatcolors.append(to_rgb(color))
            for ring in [p.exterior,*p.interiors]:
                xy=np.asarray(ring.coords)
                for a,c in zip(xy[:-1],xy[1:]):
                    wall=np.vstack([xyz([a,c]),xyz([c,a],b['height'])])
                    edge=(c-a);norm=np.linalg.norm(edge)
                    assert norm>0
                    # Deterministic surface-tone variation; no simulated shadows.
                    tone=.69+.19*abs(float(edge@np.array([.8,.6]))/norm)
                    faces.append(wall);colors.append(np.array(to_rgb(color))*tone)
    order=np.argsort([f.mean(axis=0)@DEPTH for f in faces],kind='stable')
    return [project(faces[k]) for k in order],[colors[k] for k in order],flat,flatcolors


def roads(scene):
    xy={n['id']:np.asarray(n['xy'])/1000 for n in scene['nodes']}
    return xy,[np.array([xy[e['a']],xy[e['b']]]) for e in scene['edges']]


def frame(fig,rect):
    ax=fig.add_axes(rect)
    ax.set_axis_off()
    return ax


def label(ax,letter,title):
    ax.text(0,1.055,letter,transform=ax.transAxes,fontweight='bold',fontsize=9,va='bottom')
    ax.text(.075,1.055,title,transform=ax.transAxes,fontsize=8,va='bottom')


def spatial(ax,scene,mesh,case=None):
    tile=project(xyz([[0,0],[2000,0],[2000,2000],[0,2000]]))
    ax.add_collection(PolyCollection([tile],facecolors='#F4F6F6',edgecolors='#D1DADC',linewidths=.55,zorder=0))
    coords,lines=roads(scene)
    r=[project(np.column_stack([line,np.zeros(len(line))])) for line in lines]
    ax.add_collection(LineCollection(r,colors='#B8C5CC',linewidths=.35,zorder=1))
    polygons,colors,_,_=mesh
    ax.add_collection(PolyCollection(polygons,facecolors=colors,edgecolors='none',rasterized=True,zorder=2))
    visible_geometry=[tile,*polygons]
    for side,marker,col in [('west','s',INK),('east','D','#776885')]:
        p=project(np.r_[coords[scene[side+'_depot']],0][None,:])[0]
        ax.scatter(*p,s=21 if case else 13,marker=marker,color=col,edgecolor='white',linewidth=.5,zorder=4)
    if case:
        for r in sorted(case['arms'][0]['routes'],key=lambda x:len(x['points']),reverse=True):
            p=np.asarray(r['points']);v=project(xyz(p[:,:2],case['height_m']))
            visible_geometry.append(v)
            ax.plot(v[:,0],v[:,1],color=COLORS[r['job']],lw=1.25,zorder=5)
            k=np.argmin(abs(p[:,2]-r['service_completion']))
            ax.scatter(*v[k],color=COLORS[r['job']],s=17,edgecolor='white',linewidth=.55,zorder=6)
    # Identical projection and extents for all physical views.
    ax.set_xlim(-.10,2.92);ax.set_ylim(-.78,1.34);ax.set_aspect('equal',adjustable='datalim')
    points=np.concatenate(visible_geometry)
    ax._geometry_extent=[points[:,0].min(),points[:,0].max(),points[:,1].min(),points[:,1].max()]
    for poly in polygons:
        assert poly[:,0].min()>-.10 and poly[:,0].max()<2.92
        assert poly[:,1].min()>-.78 and poly[:,1].max()<1.34


def plan(ax,scene,mesh,case):
    _,_,polys,cols=mesh
    ax.add_collection(PolyCollection(polys,facecolors=cols,edgecolors='none',rasterized=True,zorder=1))
    coords,lines=roads(scene)
    ax.add_collection(LineCollection(lines,colors='#B5C1C8',linewidths=.35,zorder=2))
    rec=np.array([r['xy'] for r in scene['receivers']])/1000
    ax.scatter(rec[:,0],rec[:,1],marker='x',s=10,linewidths=.7,color='#7C5040',zorder=3)
    for side,marker,col in [('west','s',INK),('east','D','#776885')]:
        x,y=coords[scene[side+'_depot']]
        ax.scatter(x,y,s=24,marker=marker,color=col,edgecolor='white',linewidth=.6,zorder=5)
        ax.annotate(side[0].upper(),(x,y),xytext=(-.12 if side=='west' else 2.12,y),
            ha='right' if side=='west' else 'left',va='center',fontsize=6.5,fontweight='bold',
            arrowprops=dict(arrowstyle='-',lw=.5,color=INK,shrinkA=2,shrinkB=5),annotation_clip=False)
    for r in case['arms'][0]['routes']:
        p=np.asarray(r['points']);k=np.argmin(abs(p[:,2]-r['service_completion']));x,y=p[k,:2]/1000
        ax.scatter(x,y,s=20,color=COLORS[r['job']],edgecolor='white',linewidth=.5,zorder=5)
    ax.plot([0,2,2,0,0],[0,0,2,2,0],color='#B9C5CD',lw=.5,zorder=0)
    ax.annotate('',(1.87,2.16),(1.87,1.84),arrowprops=dict(arrowstyle='-|>',lw=.8,color=INK),annotation_clip=False)
    ax.text(1.87,2.23,'N',ha='center',fontsize=7)
    ax.plot([0,.5],[-.22,-.22],color=INK,lw=1.4,clip_on=False)
    ax.text(.25,-.38,'500 m',ha='center',fontsize=6)
    ax.set_xlim(-.10,2.15);ax.set_ylim(-.53,2.36);ax.set_aspect('equal',adjustable='datalim')


def save(fig,name,axes,ids,**kwargs):
    alignment=require_matplotlib_panel_alignment(fig,axes=axes,panel_ids=ids,
        json_out=QA/f'{name}.alignment.json',overlay_svg=QA/f'{name}.alignment.svg',
        tolerance_pt=1.5,gutter_tolerance_pt=1.5,strict=True,require_panel_labels=True,**kwargs)
    spatial_checks=[]
    for ax in axes:
        if hasattr(ax,'_geometry_extent'):
            x0,x1=ax.get_xlim();y0,y1=ax.get_ylim();a,b,c,d=ax._geometry_extent
            assert x0<=a<=b<=x1 and y0<=c<=d<=y1,'Projected data were clipped'
            spatial_checks.append(dict(limits=[x0,x1,y0,y1],geometry_extent=ax._geometry_extent,
                horizontal_points_per_unit=ax.get_position().width*fig.get_size_inches()[0]*72/(x1-x0)))
    if name=='all_scenes_3d':
        assert len(spatial_checks)==3
        assert all(np.allclose(s['limits'],spatial_checks[0]['limits'],rtol=0,atol=1e-9) for s in spatial_checks)
        assert all(abs(s['horizontal_points_per_unit']-spatial_checks[0]['horizontal_points_per_unit'])<1e-9 for s in spatial_checks)
    if spatial_checks:(QA/f'{name}.projection-checks.json').write_text(json.dumps(spatial_checks,indent=2)+'\n')
    fig.savefig(FIG/f'{name}.pdf',dpi=600)
    fig.savefig(FIG/f'{name}.svg',dpi=600)
    fig.savefig(FIG/f'{name}.png',dpi=400)
    plt.close(fig)
    return {'figure':name,'alignment':alignment['verdict']}


def scene_figure(scene,mesh,case):
    fig=plt.figure(figsize=(183/25.4,108/25.4))
    a=frame(fig,[.025,.22,.66,.64]);b=frame(fig,[.745,.22,.23,.64])
    spatial(a,scene,mesh,case);plan(b,scene,mesh,case)
    label(a,'a','Residential setting and flight paths');label(b,'b','Plan view')
    fig.text(.055,.967,'Shanghai · first registered case',fontsize=7,color=MUTED)
    fig.text(.055,.165,'60 m fixed flight height   ·   10× vertical exaggeration   ·   2 km × 2 km tile',fontsize=6.5,color=MUTED)
    fig.legend(handles=[Line2D([0],[0],color=c,lw=1.8,label=f'Order {j}') for j,c in COLORS.items()],
        loc='lower center',bbox_to_anchor=(.5,.102),ncol=6,handlelength=1.7,columnspacing=1.4)
    fig.legend(handles=[Patch(facecolor=ROOF,label='Buildings'),Patch(facecolor=RES,label='Protected residences'),
        Line2D([0],[0],marker='x',color='#7C5040',ls='',label='Receiver (plan view)'),
        Line2D([0],[0],marker='s',color=INK,ls='',label='West depot'),
        Line2D([0],[0],marker='D',color='#776885',ls='',label='East depot')],
        loc='lower center',bbox_to_anchor=(.5,.052),ncol=5,handlelength=1.1,columnspacing=1.15)
    fig.text(.5,.017,'CMAB building footprints and heights  |  OpenStreetMap contributors, ODbL',ha='center',fontsize=6,color=MUTED)
    return save(fig,'scene_3d',axes=[a,b],ids=['a','b'],
        row_groups=[{'id':'city-views','panels':['a','b']}],
        exemptions=[{'panels':['b'],'checks':['panel-width'],
                     'reason':'Complementary axonometric hero and smaller orthographic locator have intentionally different physical sizes.'}])


def style_time(ax):
    ax.set_proj_type('ortho');ax.view_init(elev=27,azim=-56);ax.set_box_aspect((1,1,1.05))
    ax.set_xlim(0,2);ax.set_ylim(0,2);ax.set_zlim(0,18)
    ax.set_xticks([0,1,2]);ax.set_yticks([0,1,2]);ax.set_zticks([0,6,12,18])
    ax.xaxis.set_rotate_label(False);ax.yaxis.set_rotate_label(False)
    ax.set_xlabel('Easting (km)',labelpad=4);ax.set_ylabel('Northing (km)',labelpad=4);ax.set_zlabel('Time (min)',labelpad=4)
    ax.tick_params(pad=0,labelsize=6)
    ax.grid(False)
    for axis in [ax.xaxis,ax.yaxis,ax.zaxis]:axis.pane.set_visible(False);axis.line.set_color('#ADB8BF');axis.line.set_linewidth(.5)


def time_figure(case):
    fig=plt.figure(figsize=(183/25.4,150/25.4));axes=[]
    w=.36;h=w*183/150
    for i,arm in enumerate(case['arms']):
        ax=fig.add_axes([.055+i*.51,.51,w,h],projection='3d',computed_zorder=False);axes.append(ax)
        for r in arm['routes']:
            p=np.array(r['points']);ax.plot(p[:,0]/1000,p[:,1]/1000,p[:,2]/60,color=COLORS[r['job']],lw=1.15)
            k=np.argmin(abs(p[:,2]-r['service_completion']))
            ax.scatter(p[k,0]/1000,p[k,1]/1000,p[k,2]/60,color=COLORS[r['job']],s=13,edgecolor='white',linewidth=.4,depthshade=False)
        style_time(ax)
        ax.text2D(0,1.0,'ab'[i],transform=ax.transAxes,fontsize=9,fontweight='bold')
    fig.text(.235,.966,'Reference schedule',ha='center',fontsize=8.5)
    fig.text(.235,.943,'2 UAVs · no joint quiet requirement',ha='center',fontsize=6.5,color=MUTED)
    fig.text(.745,.966,'Quiet-feasible schedule',ha='center',fontsize=8.5)
    fig.text(.745,.943,'3 UAVs · 360 s quiet per 900 s window',ha='center',fontsize=6.5,color=MUTED)
    fig.legend(handles=[Line2D([0],[0],color=c,lw=1.8,label=f'Order {j}') for j,c in COLORS.items()],
        loc='lower center',bbox_to_anchor=(.5,.423),ncol=6,handlelength=1.5,columnspacing=1.3)
    fig.text(.5,.405,'Same six customers and spatial routes; dots mark service completion.',ha='center',fontsize=6.5,color=MUTED)
    ax=fig.add_axes([.115,.135,.78,.205]);axes.append(ax)
    reference,quiet=case['arms'];t=np.array(reference['window_start_s'])/60
    r=np.array(reference['minimum_longest_quiet_s']);q=np.array(quiet['minimum_longest_quiet_s'])
    assert len(t)==361 and t[0]==0 and t[-1]==30 and r.min()==230 and q.min()==435
    ax.fill_between(t,r,365,where=r<365,color='#F2E2DB',zorder=0)
    ax.plot(t,r,color=MUTED,lw=1.25,ls=(0,(4,2)),zorder=3)
    ax.plot(t,q,color=STATUS[0],lw=1.6,zorder=4)
    ax.axhline(365,color=STATUS[1],lw=.9,ls=(0,(2,2)))
    ax.text(1,50,'Reference below\npadded target',fontsize=6,color='#9E5F47',va='bottom')
    ax.text(30.5,365,'365 s',fontsize=6,color='#9E5F47',va='center',clip_on=False)
    ax.set_xlim(0,30);ax.set_ylim(0,1000);ax.set_xticks([0,5,10,15,20,25,30]);ax.set_yticks([0,300,600,900])
    ax.set_xlabel('Start of aligned 900 s window (min)');ax.set_ylabel('Minimum longest quiet run\nacross receivers (s)')
    ax.spines[['top','right']].set_visible(False);ax.tick_params(length=2.5)
    label(ax,'c','Continuous quiet across 32 receivers')
    fig.legend(handles=[Line2D([0],[0],color=MUTED,ls='--',label='Reference · minimum 230 s'),
                       Line2D([0],[0],color=STATUS[0],label='Quiet feasible · minimum 435 s')],
        loc='lower center',bbox_to_anchor=(.5,.038),ncol=2,columnspacing=2.5)
    fig.text(.5,.014,'Third axis in a–b: elapsed time. Both schedules use the nominal source level.',ha='center',fontsize=6,color=MUTED)
    return save(fig,'spacetime_comparison',axes=axes,ids=['a','b','c'],row_groups=[{'id':'time-pair','panels':['a','b']}])


def retention_figure():
    with (CITY/'china_mitigation/summary/aggregate.csv').open() as f:rows=list(csv.DictReader(f))
    fig=plt.figure(figsize=(183/25.4,99/25.4));axes=[]
    names=['Nominal','+1 UAV','−3 dB source','Combined'];variants=['nominal','fleet3','quiet3db','combined']
    for i,quiet in enumerate([180,360]):
        ax=fig.add_axes([.145+i*.49,.26,.335,.53]);axes.append(ax)
        for j,variant in enumerate(variants):
            row=next(r for r in rows if int(r['q'])==quiet and r['variant']==variant)
            vals=[int(row[k]) for k in ['full_retention','retention_loss','retention_unresolved']]
            assert sum(vals)==36
            left=0
            for value,col in zip(vals,STATUS):
                if value:
                    ax.barh(j,value,left=left,height=.57,color=col,edgecolor='white',linewidth=.55)
                    if value<3:
                        dx=-1.4 if col==STATUS[1] else 1.4
                        ax.annotate(str(value),(left+value/2,j-.285),xytext=(left+value/2+dx,j-.50),
                            ha='center',va='center',fontsize=6.5,color=INK,
                            arrowprops=dict(arrowstyle='-',lw=.5,color=MUTED,shrinkA=3,shrinkB=1),annotation_clip=False)
                    else:
                        ax.text(left+value/2,j,str(value),ha='center',va='center',fontsize=6.5,
                            color='white' if col==STATUS[0] else INK)
                left+=value
        ax.set_yticks(range(4),names);ax.set_ylim(3.65,-.65);ax.set_xlim(0,36)
        ax.set_xticks([0,12,24,36]);ax.set_xlabel('Operational groups',labelpad=4)
        ax.spines[['top','right','left']].set_visible(False);ax.tick_params(axis='y',length=0,pad=7);ax.tick_params(axis='x',length=2.5)
        label(ax,'ab'[i],f'{quiet} s quiet per 900 s window')
    fig.text(.5,.94,'Customer commitments under fleet and source interventions',ha='center',fontsize=9)
    fig.legend(handles=[Patch(facecolor=c,label=l) for c,l in zip(STATUS,['Full retention','Full retention excluded','Unresolved'])],
        loc='lower center',bbox_to_anchor=(.5,.10),ncol=3,columnspacing=2)
    fig.text(.5,.044,'All 36 matched groups in every bar · 32 protected receivers · fixed original customer sets',ha='center',fontsize=6.5,color=MUTED)
    fig.text(.5,.018,'Source reduction is a hypothetical uniform 3 dB change.',ha='center',fontsize=6,color=MUTED)
    return save(fig,'mitigation_retention',axes=axes,ids=['a','b'],row_groups=[{'id':'quiet-pair','panels':['a','b']}])


def overview(scenes,meshes_):
    fig=plt.figure(figsize=(183/25.4,68/25.4));axes=[]
    titles=['Lower record volume','Middle record volume','Higher record volume']
    for i,(scene,mesh,title) in enumerate(zip(scenes,meshes_,titles)):
        ax=frame(fig,[.02+i*.332,.25,.29,.56]);axes.append(ax)
        spatial(ax,scene,mesh);label(ax,'abc'[i],title)
        ax.text(.5,-.07,f"{len(scene['buildings']):,} building features",transform=ax.transAxes,ha='center',fontsize=6,color=MUTED)
    fig.text(.5,.957,'Shanghai residential geometry at a common scale',ha='center',fontsize=9)
    fig.legend(handles=[Patch(facecolor=ROOF,label='Buildings'),Patch(facecolor=RES,label='Protected residences'),
        Line2D([0],[0],marker='s',ls='',color=INK,label='West depot'),Line2D([0],[0],marker='D',ls='',color='#776885',label='East depot')],
        loc='lower center',bbox_to_anchor=(.5,.085),ncol=4,columnspacing=1.8,handlelength=1.2)
    fig.text(.5,.05,'Each tile: 2 km × 2 km · 32 receivers · vertical exaggeration 10×',ha='center',fontsize=6,color=MUTED)
    fig.text(.5,.012,'Building geometry: CMAB. Corridors: OpenStreetMap contributors, ODbL.',ha='center',fontsize=6,color=MUTED)
    return save(fig,'all_scenes_3d',axes=axes,ids=['a','b','c'],row_groups=[{'id':'scene-row','panels':['a','b','c']}])


def main():
    assert not (BASE/'INVENTORY.json').exists(),'Use a new stage for further revisions'
    case=read(DATA/'case.json');scenes=[read(DATA/f'{r}_scene.json') for r in ['lower_demand','middle_demand','higher_demand']]
    meshes_=[meshes(s) for s in scenes]
    reports=[]
    for call in [lambda:scene_figure(scenes[0],meshes_[0],case),lambda:retention_figure(),lambda:time_figure(case),lambda:overview(scenes,meshes_)]:
        result=call();reports.append(result);print(json.dumps(result),flush=True)
    (QA/'render_manifest.json').write_text(json.dumps(reports,indent=2)+'\n')
    (QA/'geometry_counts.json').write_text(json.dumps([dict(region=s['region'],source_features=len(s['buildings']),faces=len(m[0])) for s,m in zip(scenes,meshes_)],indent=2)+'\n')


if __name__=='__main__':main()
