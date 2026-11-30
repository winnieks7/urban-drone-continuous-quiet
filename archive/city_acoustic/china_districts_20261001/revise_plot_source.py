"""Create the district-aware figure source from the archived study-area script."""
from pathlib import Path
BASE=Path(__file__).resolve().parent;OLD=BASE.parent/'china_study_area_20261001'
s=(OLD/'plot_study_area.py').read_text()
s=s.replace('from shapely.ops import transform','from shapely.ops import transform,unary_union')
s=s.replace('from shapely.geometry import shape,box,Point','from shapely.geometry import shape,box,Point,LineString')
s=s.replace("COLORS={'L'", "DISTRICT='#8D9BA6'\nANCHORS={'L':(338500,3471000),'M':(365000,3442500),'H':(376000,3449500)}\nCOLORS={'L'")
s=s.replace("def read(name):return json.loads((BASE/'source_data'/name).read_text())", "def read(name):\n    local=BASE/'source_data'/name\n    return json.loads((local if local.exists() else BASE.parent/'china_study_area_20261001/source_data'/name).read_text())")
anchor='def fit(ax,bounds,pad=0):'
addition='''def draw_lines(ax,g,color=DISTRICT,lw=.45,z=4):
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
    (QA/'district_label_positions.json').write_text(json.dumps(rows,indent=2)+'\\n')


'''
s=s.replace(anchor,addition+anchor)
s=s.replace("    land=shape(ctx['land']);city=shape(ctx['shanghai'])", "    land=shape(ctx['land']);city=shape(ctx['shanghai'])\n    districts=read('districts_utm.geojson')['features']\n    boundaries=unary_union([shape(f['geometry']).boundary for f in districts]).difference(city.boundary)")
s=s.replace("        draw_geometry(ax,city.intersection(viewport),CITY,edge='#A2B1BA',lw=.5,z=2)\n        for f in cells:draw_geometry(ax,shape(f['geometry']).intersection(viewport),GRID,edge='white',lw=.22,z=3)", "        draw_geometry(ax,city.intersection(land).intersection(viewport),CITY,z=2)\n        draw_lines(ax,city.boundary.intersection(viewport),color='#8499A5',lw=.60,z=2.5)\n        # A quiet continuous fill keeps the sampling frame subordinate to the district lines.\n        # Every original grid-cell polygon is retained; no source geometry is shrunk or masked.\n        for f in cells:draw_geometry(ax,shape(f['geometry']).intersection(viewport),GRID,z=3)\n        draw_lines(ax,boundaries.intersection(viewport),lw=.40 if ax is b else .55,z=6)")
s=s.replace("    anchors={'L':(338500,3471000),'M':(365000,3442500),'H':(376000,3449500)}", "    anchors=ANCHORS")
s=s.replace("    title(a,'a','Eastern China');title(b,'b','Shanghai context');title(c,'c','Selected study tiles')", "    district_labels(fig,c,districts,tiles)\n    title(a,'a','Eastern China');title(b,'b','Shanghai districts');title(c,'c','Selected study tiles')")
s=s.replace("        Line2D([0],[0],ls=(0,(3,2)),lw=.8,color=INK,label='Enlarged extent in c')],loc='center',bbox_to_anchor=(.50,.198),ncol=2,handlelength=2,columnspacing=2)", "        Line2D([0],[0],color=DISTRICT,lw=.7,label='District boundary'),\n        Line2D([0],[0],ls=(0,(3,2)),lw=.8,color=INK,label='Enlarged extent in c')],loc='center',bbox_to_anchor=(.50,.203),ncol=3,handlelength=2,columnspacing=1.6)")
s=s.replace("fig.text(x,.137", "fig.text(x,.147")
s=s.replace("        fig.text(x,.095", "        fig.text(x,.116,'Jiading / Putuo / Changning' if code=='L' else 'Pudong New Area',fontsize=6.1,color=MUTED)\n        fig.text(x,.084")
s=s.replace("fig.text(x,.060", "fig.text(x,.052")
s=s.replace("'Context: Natural Earth; GADM 4.1  |  City maps: WGS84 / UTM zone 51N'", "'Natural Earth; © OpenStreetMap contributors, ODbL  |  WGS84 / UTM zone 51N'")
s=s.replace("selected_tiles=3,city_offshore_context_is_cropped=True", "selected_tiles=3,districts=16,district_source='OpenStreetMap',all_district_linework_within_viewport_retained=True,city_offshore_context_is_cropped=True")
(BASE/'plot_study_area.py').write_text(s)
