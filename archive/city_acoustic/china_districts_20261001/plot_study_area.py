"""Reproducible multi-scale study-area figure; no optimization or simulated map data."""
from pathlib import Path
import sys,json
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.path import Path as MPath
from matplotlib.patches import PathPatch,Patch,Rectangle
from matplotlib.lines import Line2D
from shapely.geometry import shape,box,Point,LineString
from shapely.geometry.polygon import orient
from shapely.ops import transform,unary_union
from pyproj import Transformer,CRS
BASE=Path(__file__).resolve().parent;QA=BASE/'qa';FIG=BASE/'figures'
sys.path.insert(0,str(BASE/'tools'))
from audit_panel_alignment import require_matplotlib_panel_alignment
INK='#263B4B';MUTED='#687D89';LAND='#F3F2EE';WATER='#EAF2F5';CITY='#FFFFFF';GRID='#D6DDE1'
DISTRICT='#8D9BA6'
ANCHORS={'L':(338500,3471000),'M':(365000,3442500),'H':(376000,3449500)}
COLORS={'L':'#277D99','M':'#B68043','H':'#84668E'}
plt.rcParams.update({'font.family':'sans-serif','font.sans-serif':['DejaVu Sans'],'font.size':7,
 'text.color':INK,'axes.labelcolor':INK,'axes.edgecolor':'#B8C6CD','axes.linewidth':.6,
 'legend.fontsize':6,'legend.frameon':False,'svg.fonttype':'none','pdf.fonttype':42,
 'ps.fonttype':42,'savefig.facecolor':'white'})

def read(name):
    local=BASE/'source_data'/name
    return json.loads((local if local.exists() else BASE.parent/'china_study_area_20261001/source_data'/name).read_text())
def parts(g):
    if g.is_empty:return
    if g.geom_type=='Polygon':yield g
    elif hasattr(g,'geoms'):
        for p in g.geoms:yield from parts(p)

def draw_geometry(ax,g,face,edge='none',lw=.4,z=1,alpha=1):
    for p in parts(g):
        p=orient(p,1);v=[];codes=[]
        for ring in [p.exterior,*p.interiors]:
            xy=np.asarray(ring.coords);v.extend(xy)
            codes.extend([MPath.MOVETO]+[MPath.LINETO]*(len(xy)-2)+[MPath.CLOSEPOLY])
        ax.add_patch(PathPatch(MPath(v,codes),facecolor=face,edgecolor=edge,linewidth=lw,zorder=z,alpha=alpha))

def draw_lines(ax,g,color=DISTRICT,lw=.45,z=4):
    if g.is_empty:return
    if g.geom_type in ['LineString','LinearRing']:
        xy=np.asarray(g.coords);ax.plot(xy[:,0],xy[:,1],color=color,lw=lw,zorder=z)
    elif hasattr(g,'geoms'):
        for part in g.geoms:draw_lines(ax,part,color,lw,z)


def district_labels(fig,ax,districts,tiles):
    # Fit full words inside their own district polygon, with no opaque masks.
    fig.canvas.draw();renderer=fig.canvas.get_renderer()
    view=box(ax.get_xlim()[0],ax.get_ylim()[0],ax.get_xlim()[1],ax.get_ylim()[1]).buffer(-600)
    occupied=[shape(t['geometry']).buffer(500) for t in tiles]
    for t in tiles:
        end=ANCHORS[t['code']];start=np.array(t['origin_utm_m'])+1000
        occupied.extend([LineString([start,end]).buffer(600),Point(end).buffer(1100)])
    rows=[]
    for name,display in [('Jiading','Jiading'),('Putuo','Putuo'),('Pudong New Area','Pudong New Area')]:
        poly=shape(next(f['geometry'] for f in districts if f['properties']['name']==name)).intersection(view)
        artist=ax.text(0,0,display,fontsize=5.8,color='#667E8C',ha='center',va='center',zorder=7)
        extent=artist.get_window_extent(renderer)
        hx=extent.width*(ax.get_xlim()[1]-ax.get_xlim()[0])/ax.bbox.width/2+250
        hy=extent.height*(ax.get_ylim()[1]-ax.get_ylim()[0])/ax.bbox.height/2+250
        origin=poly.representative_point()
        if name=='Pudong New Area':origin=Point(369000,3437500)
        candidates=[]
        for x in np.linspace(poly.bounds[0]+hx,poly.bounds[2]-hx,65):
            for y in np.linspace(poly.bounds[1]+hy,poly.bounds[3]-hy,65):
                rectangle=box(x-hx,y-hy,x+hx,y+hy)
                if poly.covers(rectangle) and not any(rectangle.intersects(o) for o in occupied):
                    candidates.append(((x-origin.x)**2+(y-origin.y)**2,x,y,rectangle))
        assert candidates,'No clear district-label position: '+name
        _,x,y,rectangle=min(candidates,key=lambda t:t[0]);artist.set_position((x,y));occupied.append(rectangle.buffer(200))
        rows.append(dict(name=name,position_utm=[x,y],text_box_with_clearance_utm=list(rectangle.bounds),inside_own_district=True))
    (QA/'district_label_positions.json').write_text(json.dumps(rows,indent=2)+'\n')


def fit(ax,bounds,pad=0):
    x0,y0,x1,y1=bounds;cx=(x0+x1)/2;cy=(y0+y1)/2
    w=x1-x0+2*pad;h=y1-y0+2*pad
    pos=ax.get_position();fig=ax.figure
    ratio=pos.width*fig.get_figwidth()/(pos.height*fig.get_figheight())
    w=max(w,h*ratio);h=w/ratio
    ax.set_xlim(cx-w/2,cx+w/2);ax.set_ylim(cy-h/2,cy+h/2)
    ax.set_aspect('equal',adjustable='datalim')

def title(ax,letter,s):
    ax.text(0,1.052,letter,fontweight='bold',fontsize=9,va='bottom',transform=ax.transAxes)
    ax.text(.095,1.052,s,fontsize=7.4,va='bottom',transform=ax.transAxes)

def frame(fig,rect):
    ax=fig.add_axes(rect,facecolor=WATER);ax.set_xticks([]);ax.set_yticks([])
    return ax

def bar(ax,km):
    x0,x1=ax.get_xlim();y0,y1=ax.get_ylim();x=x0+.08*(x1-x0);y=y0-.062*(y1-y0)
    ax.plot([x,x+km*1000],[y,y],color=INK,lw=1.6,clip_on=False)
    ax.text(x+km*500,y-.045*(y1-y0),f'{km:g} km',fontsize=6,ha='center',va='top')

def north(ax,inverse,forward):
    x0,x1=ax.get_xlim();y0,y1=ax.get_ylim();cx=(x0+x1)/2;cy=(y0+y1)/2
    lon,lat=inverse.transform(cx,cy);nx,ny=forward.transform(lon,lat+.01)
    d=np.array([nx-cx,ny-cy]);d/=np.linalg.norm(d)
    # Convert true north in metric coordinates to an axes-fraction direction.
    d=d/np.array([x1-x0,y1-y0]);d=d/np.linalg.norm(d)*.052
    tail=np.array([.88,-.095]);head=tail+d
    ax.annotate('',head,tail,xycoords='axes fraction',textcoords='axes fraction',
        arrowprops=dict(arrowstyle='-|>',color=INK,lw=.75,shrinkA=0,shrinkB=0),annotation_clip=False)
    ax.text(.94,-.070,'N',transform=ax.transAxes,fontsize=6.5,va='center')

def main():
    tiles=read('selected_tiles.json');cells=read('eligible_cells_utm.geojson')['features'];ctx=read('city_context_utm.json')
    land=shape(ctx['land']);city=shape(ctx['shanghai'])
    districts=read('districts_utm.geojson')['features']
    boundaries=unary_union([shape(f['geometry']).boundary for f in districts]).difference(city.boundary)
    reg=CRS.from_proj4('+proj=laea +lat_0=32 +lon_0=117 +datum=WGS84 +units=m +no_defs')
    reg_f=Transformer.from_crs(4326,reg,always_xy=True);utm=Transformer.from_crs(4326,32651,always_xy=True);ll=Transformer.from_crs(32651,4326,always_xy=True)
    fig=plt.figure(figsize=(183/25.4,124/25.4))
    a=frame(fig,[.030,.31,.235,.575]);b=frame(fig,[.303,.31,.295,.575]);c=frame(fig,[.636,.31,.334,.575])
    fit(a,transform(reg_f.transform,box(108,24,128,40)).bounds)
    fit(b,[295000,3380000,420000,3532000])
    fit(c,[335000,3440000,379000,3468000])
    region_land=transform(reg_f.transform,shape(read('regional_land_wgs84.json')))
    draw_geometry(a,region_land.intersection(box(a.get_xlim()[0],a.get_ylim()[0],a.get_xlim()[1],a.get_ylim()[1])),LAND)
    # Physical regional locator: no country-boundary claims are added.
    x,y=reg_f.transform(112,35);a.text(x,y,'CHINA',fontsize=8,color=MUTED,ha='center')
    x,y=reg_f.transform(123.2,26.5);a.text(x,y,'East China\nSea',fontsize=6.2,color=MUTED,ha='center',linespacing=1.4)
    p=Point(np.mean([t['centre_lonlat'][0] for t in tiles]),np.mean([t['centre_lonlat'][1] for t in tiles]));x,y=reg_f.transform(p.x,p.y)
    a.scatter(x,y,s=17,color='#A15E56',zorder=6,edgecolors='white',linewidths=.6)
    tx,ty=reg_f.transform(119,29)
    a.annotate('Shanghai',(x,y),(tx,ty),ha='right',va='center',fontsize=7,fontweight='bold',
        arrowprops=dict(arrowstyle='-',color='#A15E56',lw=.65,shrinkA=4,shrinkB=5))
    # All geographic context is clipped only to the displayed map viewport.
    for ax in [b,c]:
        viewport=box(*[ax.get_xlim()[0],ax.get_ylim()[0],ax.get_xlim()[1],ax.get_ylim()[1]])
        draw_geometry(ax,land.intersection(viewport),LAND)
        draw_geometry(ax,city.intersection(land).intersection(viewport),CITY,z=2)
        draw_lines(ax,city.boundary.intersection(viewport),color='#8499A5',lw=.60,z=2.5)
        # A quiet continuous fill keeps the sampling frame subordinate to the district lines.
        # Every original grid-cell polygon is retained; no source geometry is shrunk or masked.
        for f in cells:draw_geometry(ax,shape(f['geometry']).intersection(viewport),GRID,z=3)
        draw_lines(ax,boundaries.intersection(viewport),lw=.40 if ax is b else .55,z=6)
        for t in tiles:draw_geometry(ax,shape(t['geometry']),COLORS[t['code']],edge=COLORS[t['code']],lw=.9,z=5)
    # City panel retains every eligible cell, including cells outside the context boundary.
    city_view=box(b.get_xlim()[0],b.get_ylim()[0],b.get_xlim()[1],b.get_ylim()[1])
    assert all(city_view.covers(shape(f['geometry'])) for f in cells)
    zoom_view=box(c.get_xlim()[0],c.get_ylim()[0],c.get_xlim()[1],c.get_ylim()[1])
    bx,by,bw,bh=zoom_view.bounds[0],zoom_view.bounds[1],zoom_view.bounds[2]-zoom_view.bounds[0],zoom_view.bounds[3]-zoom_view.bounds[1]
    b.add_patch(Rectangle((bx,by),bw,bh,fill=False,edgecolor=INK,lw=.7,ls=(0,(3,2)),zorder=6))
    # Labels stay in open spaces; leader endpoints avoid text and tile interiors.
    anchors=ANCHORS
    for t in tiles:
        x,y=np.array(t['origin_utm_m'])+1000;tx,ty=anchors[t['code']]
        c.annotate(t['code'],(x,y),(tx,ty),fontsize=8.5,fontweight='bold',color=COLORS[t['code']],ha='center',va='center',
            arrowprops=dict(arrowstyle='-',color=COLORS[t['code']],lw=.8,shrinkA=5,shrinkB=4),zorder=8)
    district_labels(fig,c,districts,tiles)
    title(a,'a','Eastern China');title(b,'b','Shanghai districts');title(c,'c','Selected study tiles')
    bar(b,20);bar(c,5);north(b,ll,utm);north(c,ll,utm)
    a.text(.5,-.072,'Regional locator',transform=a.transAxes,ha='center',va='center',fontsize=6,color=MUTED)
    fig.legend(handles=[Patch(facecolor=GRID,edgecolor='white',label='Eligible 2 km × 2 km cells (n = 234)'),
        Line2D([0],[0],color=DISTRICT,lw=.7,label='District boundary'),
        Line2D([0],[0],ls=(0,(3,2)),lw=.8,color=INK,label='Enlarged extent in c')],loc='center',bbox_to_anchor=(.50,.203),ncol=3,handlelength=2,columnspacing=1.6)
    labels=['Lower record volume','Middle record volume','Higher record volume']
    for x,t,lab in zip([.037,.366,.695],tiles,labels):
        code=t['code'];lon,lat=t['centre_lonlat']
        fig.text(x,.147,f'{code}  {lab}',fontsize=7,fontweight='bold',color=COLORS[code])
        fig.text(x,.116,'Jiading / Putuo / Changning' if code=='L' else 'Pudong New Area',fontsize=6.1,color=MUTED)
        fig.text(x,.084,f"{int(t['selection_quantile']*100)}th percentile · {t['orders']:,} records",fontsize=6.5)
        fig.text(x,.052,f'{lon:.4f}° E, {lat:.4f}° N',fontsize=6.2,color=MUTED)
    fig.text(.5,.020,'Natural Earth; © OpenStreetMap contributors, ODbL  |  WGS84 / UTM zone 51N',fontsize=5.8,ha='center',color=MUTED)
    require_matplotlib_panel_alignment(fig,axes=[a,b,c],panel_ids=['a','b','c'],json_out=QA/'study_area.alignment.json',
        overlay_svg=QA/'study_area.alignment.svg',row_groups=[dict(id='geographic-scales',panels=['a','b','c'])],
        exemptions=[dict(panels=['a','b','c'],checks=['panel-width'],reason='Geographic hierarchy uses a smaller regional locator and larger city/selected-tile panels.')],
        tolerance_pt=1.5,gutter_tolerance_pt=1.5,strict=True,require_panel_labels=True)
    limits={name:dict(xlim=list(ax.get_xlim()),ylim=list(ax.get_ylim())) for name,ax in zip(['regional','city','zoom'],[a,b,c])}
    city_count=sum(city_view.covers(shape(f['geometry'])) for f in cells)
    zoom_count=sum(zoom_view.intersects(shape(f['geometry'])) for f in cells)
    (QA/'map_extents.json').write_text(json.dumps(dict(limits=limits,complete_eligible_cells_city=city_count,eligible_cells_intersecting_zoom=zoom_count,selected_tiles=3,districts=16,district_source='OpenStreetMap',all_district_linework_within_viewport_retained=True,city_offshore_context_is_cropped=True,scale_bars_km=[20,5],north='true north derived at each panel centre',regional_projection=reg.to_string()),indent=2)+'\n')
    fig.savefig(FIG/'study_area.pdf',dpi=600)
    fig.savefig(FIG/'study_area.svg',dpi=600)
    fig.savefig(FIG/'study_area.png',dpi=400)
    plt.close(fig)
    print(json.dumps(dict(passed=True,city_cells=city_count,zoom_intersections=zoom_count)))
if __name__=='__main__':main()
