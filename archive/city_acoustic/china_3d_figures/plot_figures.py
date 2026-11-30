"""Physical city geometry and exact x-y-time traces for the archived first case."""
from pathlib import Path
import json
import sys
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.patches import Patch
from mpl_toolkits.mplot3d.art3d import Poly3DCollection, Line3DCollection
from shapely.geometry import shape
from shapely.ops import triangulate

BASE=Path(__file__).resolve().parent
sys.path.insert(0,str(BASE/'tools'))
from audit_panel_alignment import require_matplotlib_panel_alignment

FIG=BASE/'figures';QA=BASE/'qa';DATA=BASE/'source_data'
COLORS={0:'#287CA0',1:'#D18A39',2:'#8065A2',7:'#388F75',8:'#BD6070',11:'#9C8F36'}
plt.rcParams.update({'font.family':'sans-serif','font.sans-serif':['DejaVu Sans'],
    'font.size':7,'axes.labelsize':7,'xtick.labelsize':6,'ytick.labelsize':6,
    'legend.fontsize':6,'axes.linewidth':.6,'svg.fonttype':'none','pdf.fonttype':42,
    'ps.fonttype':42,'savefig.facecolor':'white','legend.frameon':False})


def read(p):return json.loads(p.read_text())
def parts(g):
    if g.geom_type=='Polygon':yield g
    elif hasattr(g,'geoms'):
        for p in g.geoms:yield from parts(p)


def roof_parts(p):
    if not p.interiors:return [p]
    out=[]
    for triangle in triangulate(p):
        for cut in parts(triangle.intersection(p)):
            if cut.area>1e-9:
                assert len(cut.interiors)==0
                out.append(cut)
    assert abs(sum(q.area for q in out)-p.area)<max(1e-6,p.area*1e-8)
    return out


def mesh(scene):
    protected={r['building_id'] for r in scene['receivers']}
    faces=[];colors=[]
    for b in scene['buildings']:
        h=b['height'];is_protected=b['id'] in protected
        roof='#C89078' if is_protected else '#CDD5DB'
        wall='#D5B29F' if is_protected else '#E0E5E8'
        for p in parts(shape(b['geometry'])):
            for rp in roof_parts(p):
                xy=np.asarray(rp.exterior.coords)[:-1]/1000
                faces.append([(x,y,h) for x,y in xy]);colors.append(roof)
            for ring in [p.exterior,*p.interiors]:
                xy=np.asarray(ring.coords)/1000
                for a,c in zip(xy[:-1],xy[1:]):
                    faces.append([(a[0],a[1],0),(c[0],c[1],0),(c[0],c[1],h),(a[0],a[1],h)])
                    colors.append(wall)
    return faces,colors


def style_3d(ax,zmax,zticks,zlabel,aspect):
    ax.set_proj_type('ortho');ax.view_init(elev=28,azim=-56)
    ax.set_xlim(0,2);ax.set_ylim(0,2);ax.set_zlim(0,zmax)
    ax.set_box_aspect(aspect)
    ax.set_xticks([0,1,2]);ax.set_yticks([0,1,2]);ax.set_zticks(zticks)
    ax.xaxis.set_rotate_label(False);ax.yaxis.set_rotate_label(False)
    ax.set_xlabel('Easting (km)',labelpad=6);ax.set_ylabel('Northing (km)',labelpad=6)
    ax.set_zlabel(zlabel,labelpad=5);ax.tick_params(pad=0,labelsize=6)
    ax.grid(False)
    for axis in [ax.xaxis,ax.yaxis,ax.zaxis]:
        axis.pane.set_visible(False)
        axis.line.set_color('#92999F');axis.line.set_linewidth(.5)


def draw_scene(ax,scene,case=None,compact=False):
    faces,colors=mesh(scene)
    collection=Poly3DCollection(faces,facecolors=colors,edgecolors='none',alpha=.98,zorder=2)
    collection.set_rasterized(True);ax.add_collection3d(collection)
    xy={n['id']:np.asarray(n['xy'])/1000 for n in scene['nodes']}
    roads=[[(xy[e['a']][0],xy[e['a']][1],0),(xy[e['b']][0],xy[e['b']][1],0)] for e in scene['edges']]
    ax.add_collection3d(Line3DCollection(roads,colors='#A2ADB4',linewidths=.3,zorder=1))
    for side,marker,col in [('west','s','#183C54'),('east','D','#62527F')]:
        x,y=xy[scene[side+'_depot']]
        ax.scatter([x],[y],[0],marker=marker,s=18 if compact else 28,color=col,depthshade=False,zorder=10)
    if case:
        # All six saved physical paths coincide across the displayed schedules.
        for route in sorted(case['arms'][0]['routes'],key=lambda r:len(r['points']),reverse=True):
            pts=np.asarray(route['points']);ax.plot(pts[:,0]/1000,pts[:,1]/1000,
                np.full(len(pts),case['height_m']),lw=1,color=COLORS[route['job']],zorder=20)
            k=np.argmin(abs(pts[:,2]-route['service_completion']))
            ax.scatter(pts[k,0]/1000,pts[k,1]/1000,case['height_m'],s=12,color=COLORS[route['job']],depthshade=False,zorder=21)
    style_3d(ax,80,[0,30,60],'Height (m)',(2,2,.8))
    if compact:
        ax.set_box_aspect((2,2,.8),zoom=.82)
        ax.set_xlabel('E (km)',labelpad=1,fontsize=6)
        ax.set_ylabel('N (km)',labelpad=1,fontsize=6)
        ax.set_zlabel('')  # Shared height label and units below all three panels.
    return len(faces)


def save(fig,name,**kwargs):
    # Measure final rendered axes rectangles before every export.
    alignment=require_matplotlib_panel_alignment(fig,json_out=QA/f'{name}.alignment.json',
        overlay_svg=QA/f'{name}.alignment.svg',tolerance_pt=1.5,gutter_tolerance_pt=1.5,strict=True,**kwargs)
    fig.savefig(FIG/f'{name}.pdf',dpi=600)
    fig.savefig(FIG/f'{name}.svg',dpi=600)
    fig.savefig(FIG/f'{name}.png',dpi=400)
    plt.close(fig)
    return alignment['verdict'] if 'verdict' in alignment else alignment


def physical_scene(scene,case):
    fig=plt.figure(figsize=(183/25.4,135/25.4))
    ax=fig.add_axes([.04,.20,.91,.75],projection='3d',computed_zorder=False)
    faces=draw_scene(ax,scene,case)
    fig.text(.5,.963,'Shanghai residential setting and shared physical flight paths',ha='center',fontsize=9)
    fig.text(.5,.914,'First registered case  |  32 residential receivers  |  Fixed flight height: 60 m',ha='center',fontsize=6.5)
    handles=[Line2D([0],[0],color=col,lw=1.5,label=f'Order {j}') for j,col in COLORS.items()]
    fig.legend(handles=handles,loc='lower center',bbox_to_anchor=(.5,.115),ncol=6,columnspacing=1.2,handlelength=1.8)
    handles=[Patch(facecolor='#CDD5DB',label='Other buildings'),Patch(facecolor='#C89078',label='Protected residential buildings'),
        Line2D([0],[0],marker='s',ls='',color='#183C54',label='West depot'),Line2D([0],[0],marker='D',ls='',color='#62527F',label='East depot')]
    fig.legend(handles=handles,loc='lower center',bbox_to_anchor=(.5,.073),ncol=4,columnspacing=1.1,handlelength=1.3)
    fig.text(.5,.042,'Building heights from CMAB; vertical scale exaggerated 10×. Receiver locations use ground projections.',ha='center',fontsize=6)
    fig.text(.5,.018,'Corridors: OpenStreetMap contributors (ODbL). Buildings provide context; shielding and reflections are not simulated.',ha='center',fontsize=5.8)
    return {'name':'scene_3d','faces':faces,'alignment':save(fig,'scene_3d')}


def spacetime(case):
    fig=plt.figure(figsize=(183/25.4,156/25.4))
    # Equal physical squares for the two comparable 3D panels; full-width curve below.
    width=.36;height=width*183/156
    axes=[fig.add_axes([x,.53,width,height],projection='3d',computed_zorder=False) for x in [.055,.565]]
    for ax,arm in zip(axes,case['arms']):
        for r in arm['routes']:
            p=np.asarray(r['points']);col=COLORS[r['job']]
            ax.plot(p[:,0]/1000,p[:,1]/1000,p[:,2]/60,color=col,lw=1.1,zorder=4)
            k=np.argmin(abs(p[:,2]-r['service_completion']))
            assert abs(p[k,2]-r['service_completion'])<1e-6
            ax.scatter(p[k,0]/1000,p[k,1]/1000,p[k,2]/60,color=col,s=10,depthshade=False,zorder=5)
        style_3d(ax,18,[0,6,12,18],'Time (min)',(1,1,1.15))
    for ax,letter in zip(axes,['a','b']):ax.text2D(0,.965,letter,transform=ax.transAxes,fontweight='bold',fontsize=9)
    fig.text(.235,.954,'Reference: 2 UAVs',ha='center',fontsize=8)
    fig.text(.235,.931,'No joint quiet requirement',ha='center',fontsize=6.5)
    fig.text(.745,.954,'Quiet feasible: 3 UAVs',ha='center',fontsize=8)
    fig.text(.745,.931,'360 s quiet per 900 s window',ha='center',fontsize=6.5)
    fig.legend(handles=[Line2D([0],[0],color=c,lw=1.5,label=f'Order {j}') for j,c in COLORS.items()],
               loc='lower center',bbox_to_anchor=(.5,.443),ncol=6,columnspacing=1.1,handlelength=1.6)
    fig.text(.5,.416,'Same six customers and spatial paths; vertical axis is time, not altitude. Dots mark service completion.',ha='center',fontsize=6)
    ax=fig.add_axes([.12,.135,.80,.235]);axes.append(ax)
    for arm,color,ls in zip(case['arms'],['#767C81','#237C9B'],['--','-']):
        ax.plot(np.array(arm['window_start_s'])/60,arm['minimum_longest_quiet_s'],color=color,ls=ls,lw=1.3)
    ax.axhline(365,color='#B56B45',ls=':',lw=1)
    ax.set_xlim(0,30);ax.set_ylim(0,960);ax.set_xticks([0,5,10,15,20,25,30]);ax.set_yticks([0,300,600,900])
    ax.set_xlabel('Start of aligned 900 s window (min)');ax.set_ylabel('Minimum longest quiet run\nacross receivers (s)')
    ax.spines[['top','right']].set_visible(False)
    ax.text(0,1.12,'c',transform=ax.transAxes,fontweight='bold',fontsize=9)
    fig.text(.55,.384,'Continuous quiet in the two displayed schedules',ha='center',fontsize=7.5)
    fig.legend(handles=[Line2D([0],[0],color='#767C81',ls='--',label='Reference: minimum 230 s'),
                        Line2D([0],[0],color='#237C9B',label='Quiet feasible: minimum 435 s'),
                        Line2D([0],[0],color='#B56B45',ls=':',label='Padded target: 365 s')],
               loc='lower center',bbox_to_anchor=(.5,.037),ncol=3,columnspacing=1.3,handlelength=2)
    fig.text(.5,.015,'Saved feasible schedules from group 00. The displayed comparison changes both fleet and the joint quiet requirement.',ha='center',fontsize=5.8)
    return {'name':'spacetime_comparison','alignment':save(fig,'spacetime_comparison',axes=axes,panel_ids=['a','b','c'],
        row_groups=[{'id':'paired-time-trajectories','panels':['a','b']}],require_panel_labels=True)}


def overview(scenes):
    fig=plt.figure(figsize=(183/25.4,86/25.4));axes=[];faces=[]
    width=.29;height=width*183/86
    for i,(scene,title) in enumerate(zip(scenes,['Lower record volume','Middle record volume','Higher record volume'])):
        ax=fig.add_axes([.015+i*.332,.20,width,height],projection='3d',computed_zorder=False);axes.append(ax)
        faces.append(draw_scene(ax,scene,compact=True))
        ax.text2D(0,1.07,'abc'[i],transform=ax.transAxes,fontweight='bold',fontsize=8)
        fig.text(.16+i*.332,.899,title,ha='center',fontsize=7)
    fig.text(.5,.963,'All three Shanghai layouts: residential geometry and paired depots',ha='center',fontsize=8)
    fig.legend(handles=[Patch(facecolor='#CDD5DB',label='Other buildings'),Patch(facecolor='#C89078',label='Protected residential buildings'),
        Line2D([0],[0],marker='s',ls='',color='#183C54',label='West depot'),Line2D([0],[0],marker='D',ls='',color='#62527F',label='East depot')],
        loc='lower center',bbox_to_anchor=(.5,.07),ncol=4,handlelength=1.2,columnspacing=1)
    fig.text(.5,.045,'Each tile: 2 km × 2 km; 32 receivers. E/N: easting/northing. Height: 0–80 m; vertical exaggeration 10×.',ha='center',fontsize=6)
    fig.text(.5,.012,'Building geometry and heights: CMAB. Corridor graph: OpenStreetMap contributors (ODbL).',ha='center',fontsize=6)
    return {'name':'all_scenes_3d','faces':faces,'alignment':save(fig,'all_scenes_3d',axes=axes,panel_ids=['a','b','c'],
        row_groups=[{'id':'all-three-scenes','panels':['a','b','c']}],require_panel_labels=True)}


def main():
    case=read(DATA/'case.json');scenes=[read(DATA/(r+'_scene.json')) for r in ['lower_demand','middle_demand','higher_demand']]
    reports=[]
    for result in [physical_scene(scenes[0],case),spacetime(case),overview(scenes)]:
        reports.append(result);print(json.dumps(result),flush=True)
    (QA/'render_manifest.json').write_text(json.dumps(reports,indent=2)+'\n')


if __name__=='__main__':main()
