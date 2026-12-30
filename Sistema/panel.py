"""Comparativos y rankings del mismo conjunto de reportes vigentes."""
import math
RED='#c0353e';YELLOW='#a66d00';GREEN='#18794e';BLUE='#2563a6';MUTED='#718097';NAVY='#17315b';INK='#26364e'
RING='#e7edf3'

def summary_difference(kpis,units=False):
    current=kpis.get('unidades' if units else 'ventas')
    base=kpis.get('unidades_base' if units else 'ventas_base')
    index=kpis.get('indice_unidades' if units else 'indice_ventas')
    if index is None or current is None or base is None:return None
    if not all(math.isfinite(n) for n in (current,base,index)):return None
    difference=round(current-base,2)
    sign='+' if difference>0 else '−' if difference<0 else ''
    if units:
        places=0 if float(difference).is_integer() else 2
        return f'{sign}{abs(difference):,.{places}f} unidades'
    return f'{sign}S/ {abs(difference):,.2f}'

def draw_summary(canvas,key,kpis):
    """Shared measured rows keep every card aligned at any Windows text scale."""
    from tkinter import font as tkfont
    canvas.delete('all');w=max(canvas.winfo_width(),210);h=max(canvas.winfo_height(),166)
    money=lambda value:'—' if value is None else f'S/ {value:,.2f}'
    number=lambda value:'—' if value is None else f'{value:,.0f}'
    if key=='price':
        canvas.create_text(14,12,text='PRECIO POR UNIDAD',anchor='nw',width=w-28,fill=MUTED,font=('Segoe UI',10,'bold'))
        canvas.create_text(14,50,text=money(kpis.get('precio_medio')),anchor='nw',width=w-28,fill=NAVY,font=('Segoe UI',26,'bold'))
        canvas.create_text(14,113,text='Según el método de precio elegido',anchor='nw',width=w-28,fill=MUTED,font=('Segoe UI',10))
        return
    rate=kpis.get('participacion_porcentaje')
    share_title='TU INGRESO' if rate is None else f'TU INGRESO · {rate:g}%'
    titles={'sales':'VENTAS EN SOLES','units':'UNIDADES VENDIDAS','share':share_title,'coverage':'COBERTURA'}
    normal=tkfont.Font(canvas,family='Segoe UI',size=10)
    large=tkfont.Font(canvas,family='Segoe UI',size=27,weight='bold')
    delta_font=tkfont.Font(canvas,family='Segoe UI',size=14,weight='bold')
    def variation(index):return ('▲ ' if index>1 else '▼ ' if index<1 else '= ')+f'{(index-1)*100:+.2f}%'
    comparisons=[kpis.get('indice_ventas'),kpis.get('indice_unidades')]
    ring_font=tkfont.Font(canvas,family='Segoe UI',size=9,weight='bold')
    ring_radius=max(25,math.ceil(max([ring_font.measure('—')]+[ring_font.measure(f'{i*100:.1f}%') for i in comparisons if i is not None])/2+8))
    accent_width=max([90]+[delta_font.measure(variation(i))+8 for i in comparisons if i is not None])
    title_width=max(65,w-28-accent_width-10)
    header_bottom=12+delta_font.metrics('linespace')
    # Measure all titles so the main values share one row, including wrapped titles.
    for name,title in titles.items():
        probe=canvas.create_text(14,12,text=title,anchor='nw',width=title_width if name in ('sales','units') else w-28,font=('Segoe UI',10,'bold'))
        header_bottom=max(header_bottom,canvas.bbox(probe)[3]);canvas.delete(probe)
    main_y=header_bottom+10
    main_height=max(ring_radius*2+8,large.metrics('linespace'))
    body_y=main_y+main_height+10
    body_height=max(58,normal.metrics('linespace')*3+10)
    status_offset=normal.metrics('linespace')*2+5
    status_texts=['Diferencia: '+summary_difference(kpis,units) if summary_difference(kpis,units) is not None else 'Sin comparación válida' for units in (False,True)]
    status_texts+=['Importe restante: '+money(kpis.get('resto_importe')),f"Detalle diario: {kpis.get('dias_diarios',0)} / {kpis.get('dias_solicitados',0)}"]
    for text in status_texts:
        probe=canvas.create_text(0,0,text=text,anchor='nw',width=w-28,font=('Segoe UI',10,'bold'))
        a,b,c,d=canvas.bbox(probe);body_height=max(body_height,status_offset+d-b+8);canvas.delete(probe)
    footer_height=max(35,normal.metrics('linespace')*2+14)
    minimum_height=body_y+body_height+10+footer_height
    if int(float(canvas.cget('height')))!=minimum_height:canvas.configure(height=minimum_height)
    footer_y=max(h-footer_height,minimum_height-footer_height)
    comparative=key in ('sales','units')
    canvas.create_text(14,12,text=titles[key],anchor='nw',width=title_width if comparative else w-28,fill=MUTED,font=('Segoe UI',10,'bold'),tags='summary_title')
    if key=='sales':value=money(kpis.get('ventas'))
    elif key=='units':value=number(kpis.get('unidades'))
    elif key=='share':value=money(kpis.get('participacion_importe'))
    else:value=f"{kpis.get('dias',0)} / {kpis.get('dias_solicitados',0)} días"
    size=27
    while size>10:
        large.configure(size=size)
        if large.measure(value)<=(w-ring_radius*2-48 if comparative else w-30):break
        size-=1
    canvas.create_text(14,main_y+main_height/2,text=value,anchor='w',fill=NAVY,font=('Segoe UI',size,'bold'),tags='summary_value')
    if comparative:
        units=key=='units';base=kpis.get('unidades_base' if units else 'ventas_base');index=kpis.get('indice_unidades' if units else 'indice_ventas')
        color=index_color(index);label=kpis.get('base_label') or ('Anterior' if kpis.get('base_anio_anterior',True) else 'Base')
        r=ring_radius;x=w-14-r;y=main_y+main_height/2
        canvas.create_text(14,body_y,text=label+': '+(number(base) if units else money(base)),anchor='nw',width=w-28,fill=MUTED,font=('Segoe UI',10),tags='summary_reference')
        difference=summary_difference(kpis,units)
        canvas.create_text(14,body_y+normal.metrics('linespace')*2+5,text='Diferencia: '+difference if difference is not None else 'Sin comparación válida',anchor='nw',width=w-28,fill=color,font=('Segoe UI',10,'bold'),tags='summary_status')
        if index is not None:
            canvas.create_text(w-14,12,text=variation(index),anchor='ne',fill=color,font=('Segoe UI',14,'bold'),tags='summary_delta')
        canvas.create_oval(x-r,y-r,x+r,y+r,width=5,outline=RING,tags='summary_ring')
        if index is not None:
            fraction=max(0,min(1,index))
            if fraction>=1:canvas.create_oval(x-r,y-r,x+r,y+r,width=5,outline=color)
            elif fraction>0:canvas.create_arc(x-r,y-r,x+r,y+r,start=90,extent=-fraction*360,style='arc',width=5,outline=color)
        canvas.create_text(x,y,text='—' if index is None else f'{index*100:.1f}%',fill=color,font=('Segoe UI',9,'bold'))
    else:
        if key=='share':
            context='Sobre las ventas netas del reporte';detail='Importe restante: '+money(kpis.get('resto_importe'))
        else:
            context='Cobertura general del periodo';detail=f"Detalle diario: {kpis.get('dias_diarios',0)} / {kpis.get('dias_solicitados',0)}"
        canvas.create_text(14,body_y,text=context,anchor='nw',width=w-28,fill=MUTED,font=('Segoe UI',10),tags='summary_reference')
        canvas.create_text(14,body_y+normal.metrics('linespace')*2+5,text=detail,anchor='nw',width=w-28,fill=INK,font=('Segoe UI',10),tags='summary_status')
    canvas.create_line(12,footer_y,w-12,footer_y,fill=RING,tags='summary_divider')
    footers={'sales':(('Venta / unidad con IGV' if kpis.get('precio_con_igv') else 'Venta / unidad'),money(kpis.get('precio_medio'))),'units':('Tiendas con ventas',number(kpis.get('tiendas'))),'share':('Tu ingreso / unidad',money(kpis.get('participacion_por_unidad'))),'coverage':('Resúmenes mensuales',number(kpis.get('resumenes_mensuales',0)))}
    label,value=footers[key]
    footer_font=tkfont.Font(canvas,family='Segoe UI',size=11,weight='bold')
    canvas.create_text(14,footer_y+8,text=label,anchor='nw',width=max(55,w-40-footer_font.measure(value)),fill=MUTED,font=('Segoe UI',10),tags='summary_footer_label')
    canvas.create_text(w-14,footer_y+8,text=value,anchor='ne',fill=NAVY,font=('Segoe UI',11,'bold'),tags='summary_footer_value')


def index_color(index):
    if index is None or not math.isfinite(index):return MUTED
    percent=round(index*100,2)
    if percent<90:return RED
    if percent<100:return YELLOW
    if percent<=110:return GREEN
    return BLUE

def ranking_rows(db,ids,filters=None,comparable=False,only=None):
    groups={'tienda':'v.tienda','linea':"CASE WHEN UPPER(TRIM(COALESCE(NULLIF(NULLIF(TRIM(v.categoria),''),'Sin clasificar'),NULLIF(TRIM(p.linea),''),'Sin ficha'))) IN ('POLO','POLOS') THEN 'Sin clasificar' ELSE COALESCE(NULLIF(NULLIF(TRIM(v.categoria),''),'Sin clasificar'),NULLIF(TRIM(p.linea),''),'Sin ficha') END",'modelo':"COALESCE(NULLIF(v.modelo,''),'Sin clasificar')",'color':"COALESCE(NULLIF(v.color,''),'Sin clasificar')",'familia':"COALESCE(NULLIF(p.estilo,''),NULLIF(v.modelo,''),'Sin clasificar')"}
    groups['talla']="COALESCE(NULLIF(v.talla,''),'Sin clasificar')"
    from filtros import filter_values,sql_filters
    chosen={k:v for k,v in groups.items() if only is None or k in only}
    if len(chosen)>=3:
        return _rankings_compact(db,ids,filters,comparable,chosen)
    filtered_catalog=any(filter_values((filters or {}).get(k)) for k in ('linea','temporada','sku_padre','familia'))
    output={};ids=sorted(ids)
    for key,expression in groups.items():
        if only is not None and key not in only:continue
        args=list(ids);where='v.report_id IN ('+','.join('?' for _ in ids)+')' if ids else '0'
        where+=sql_filters(filters,args)
        # A left join with the SKU master is only needed for catalogue fields.
        source='ventas v LEFT JOIN productos p ON p.sku=v.sku' if filtered_catalog or 'p.' in expression else 'ventas v'
        rows=db.execute('''WITH grupos AS (
          SELECT '''+expression+''' etiqueta,v.sku,v.tienda,
          SUM(v.centimos) centimos,SUM(v.unidades) unidades,
          SUM(v.base_centimos) base_centimos,SUM(v.base_unidades) base_unidades,
          SUM(CASE WHEN v.revision!='Catálogo revisado' THEN 1 ELSE 0 END) pendientes
          FROM '''+source+''' WHERE '''+where+'''
          GROUP BY etiqueta,v.sku,v.tienda
        ) SELECT etiqueta,SUM(centimos)/100.0 total,SUM(unidades) unidades,
          SUM(base_centimos)/100.0 base,SUM(base_unidades) base_unidades,
          SUM(pendientes) pendientes,
          SUM(CASE WHEN centimos>0 AND unidades>0 THEN centimos END)/100.0/
          SUM(CASE WHEN centimos>0 AND unidades>0 THEN unidades END) precio_medio,
          SUM(CASE WHEN base_centimos>0 AND base_unidades>0 THEN base_centimos END)/100.0/
          SUM(CASE WHEN base_centimos>0 AND base_unidades>0 THEN base_unidades END) precio_base
          FROM grupos GROUP BY etiqueta''',args)
        output[key]=[dict(row,comparable=comparable,precio_base=row['precio_base'] if comparable else None) for row in rows]
    return output

def _rankings_compact(db,ids,filters,comparable,groups):
    """Read the filtered sale ledger once, then regroup exact SKU/store totals.

    Keeping all dimension values in the compact intermediate preserves the
    original per-dimension SKU/store aggregation, including returns and zeros.
    """
    from filtros import sql_filters
    ids=sorted(ids);output={key:[] for key in groups}
    if not ids:return output
    args=list(ids)
    where='v.report_id IN ('+','.join('?' for _ in ids)+')'+sql_filters(filters,args)
    dimensions=', '.join(expr+' AS g_'+key for key,expr in groups.items())
    positions=','.join(map(str,range(1,len(groups)+3)))
    with_sql="""WITH compact AS MATERIALIZED (
        SELECT v.sku AS sku_id,v.tienda AS store_id,"""+dimensions+""",
        SUM(v.centimos) c,SUM(v.unidades) u,SUM(v.base_centimos) bc,SUM(v.base_unidades) bu,
        SUM(CASE WHEN v.revision!='Cat\u00e1logo revisado' THEN 1 ELSE 0 END) pendientes
        FROM ventas v LEFT JOIN productos p ON p.sku=v.sku WHERE """+where+""" GROUP BY """+positions+""") """
    parts=[]
    for key in groups:
        parts.append("""SELECT '"""+key+"""' dimension,etiqueta,SUM(c)/100.0 total,SUM(u) unidades,
          SUM(bc)/100.0 base,SUM(bu) base_unidades,SUM(pendientes) pendientes,
          SUM(CASE WHEN c>0 AND u>0 THEN c END)/100.0/SUM(CASE WHEN c>0 AND u>0 THEN u END) precio_medio,
          SUM(CASE WHEN bc>0 AND bu>0 THEN bc END)/100.0/SUM(CASE WHEN bc>0 AND bu>0 THEN bu END) precio_base
          FROM (SELECT g_"""+key+""" etiqueta,sku_id,store_id,SUM(c) c,SUM(u) u,SUM(bc) bc,SUM(bu) bu,SUM(pendientes) pendientes
                FROM compact GROUP BY etiqueta,sku_id,store_id) GROUP BY etiqueta""")
    for row in db.execute(with_sql+' UNION ALL '.join(parts),args):
        r=dict(row);key=r.pop('dimension');r['comparable']=comparable
        if not comparable:r['precio_base']=None
        output[key].append(r)
    return output


def ordered_rows(rows,units=False):
    return sorted(rows,key=lambda row:(-row['unidades' if units else 'total'],str(row['etiqueta'])))

def row_comparison(row,units=False):
    current=row['unidades' if units else 'total'];base=row['base_unidades' if units else 'base']
    index=current/base if row['comparable'] and base>0 else None
    return current,base if row['comparable'] else None,index

def draw_comparison(canvas,title,value,base,index,units=False,prior_year=True):
    canvas.delete('all');w=max(canvas.winfo_width(),190)
    color=index_color(index);x=w-49;y=52;r=31
    canvas.create_text(13,12,text=title,anchor='nw',fill=MUTED,font=('Segoe UI',9,'bold'))
    size=min(23,max(14,int((w-108)/max(1,len(value)*.62))))
    canvas.create_text(13,32,text=value,anchor='nw',fill=NAVY,font=('Segoe UI',size,'bold'))
    base_text='—' if base is None else (f'{base:,.0f}' if units else f'S/ {base:,.2f}')
    canvas.create_text(13,69,text=('Anterior: ' if prior_year else 'Base: ')+base_text,anchor='nw',width=max(65,w-108),fill=MUTED,font=('Segoe UI',8))
    change='Sin comparación válida' if index is None else f'{(index-1)*100:+.2f} % de variación'
    canvas.create_text(13,91,text=change,anchor='nw',fill=color,font=('Segoe UI',8,'bold'))
    canvas.create_oval(x-r,y-r,x+r,y+r,width=6,outline=RING)
    if index is not None:
        # El anillo expresa el avance hasta igualar la base; el número admite >100 %.
        fraction=max(0,min(1,index))
        if fraction>=1:canvas.create_oval(x-r,y-r,x+r,y+r,width=6,outline=color)
        elif fraction>0:canvas.create_arc(x-r,y-r,x+r,y+r,start=90,extent=-fraction*360,style='arc',width=6,outline=color)
    canvas.create_text(x,y,text='—' if index is None else f'{index*100:.2f}%',fill=color,font=('Segoe UI',9,'bold'))
    canvas.create_text(x,94,text='Anterior = 100%' if prior_year else 'Base = 100%',fill=MUTED,font=('Segoe UI',7))
