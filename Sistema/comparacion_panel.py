"""Comparación libre integrada: resumen, curvas y rankings de dos rangos reales."""
from datetime import date
from comparar_periodos import validate_periods,comparison_data,comparison_path,open_comparison_db

def combined_plan(db,ranges,mode,today,recheck=False):
    from periodos import plan_update,month_only_days
    from resumenes import monthly_plan
    r=validate_periods(ranges);plans=[plan_update(db,r[a],r[b],today,recheck_all=recheck) for a,b in [('inicio','fin'),('base_inicio','base_fin')]]
    days=set();pending=set();known=set();unavailable=set();monthly={}
    for p in plans:
        days.update(p['dias']);known.update(p['guardados']);unavailable.update(p['sin_datos'])
        pending.update(month_only_days(p['dias'],p['pendientes']) if mode=='Solo meses' else p['pendientes'])
        if mode!='Solo días':
            for task in monthly_plan(db,p,today,recheck):monthly[(task['inicio'],task['fin'])]=task
    if mode=='Solo meses':unavailable={d for p in plans for d in month_only_days(p['dias'],p['sin_datos'])}
    return dict(dias=sorted(days),pendientes=sorted(pending),guardados=known,sin_datos=unavailable,desde=min(days),hasta=max(days)),list(monthly.values())

def merge_rankings(data):
    output={}
    for group,current in data['rankings']['current'].items():
        a={r['etiqueta']:r for r in current};b={r['etiqueta']:r for r in data['rankings']['base'][group]};rows=[]
        for name in a.keys()|b.keys():
            x=a.get(name,{});y=b.get(name,{})
            rows.append(dict(etiqueta=name,total=x.get('total',0),unidades=x.get('unidades',0),base=y.get('total',0),base_unidades=y.get('unidades',0),precio_medio=x.get('precio_medio'),precio_base=y.get('precio_medio') if data['comparable'] else None,pendientes=x.get('pendientes',0)+y.get('pendientes',0),comparable=data['comparable'],current_known=data['current']['sales'] is not None,base_known=data['base']['sales'] is not None))
        output[group]=rows
    return output

def align_rows(current,base,grain):
    out=[];names={'Día':'Día','Semana':'Semana','Mes':'Mes','Trimestre':'Trimestre','Año':'Año'}
    for i in range(max(len(current),len(base))):
        a=current[i] if i<len(current) else {};b=base[i] if i<len(base) else {}
        row=dict(a) if a else dict(inicio=None,fin=None,cobertura='Sin posición en el periodo elegido',soles=None,unidades=None,fechas_actuales='')
        row.update(periodo=names.get(grain,'Posición')+f' {i+1}',base_soles=b.get('soles'),base_unidades=b.get('unidades'),precio_base=b.get('precio_medio'),fechas_base=b.get('fechas_actuales',''),base_cobertura=b.get('cobertura','Sin datos'),base_inicio=b.get('inicio'),base_fin=b.get('fin'))
        out.append(row)
    return out

def _comparison_curve(db,rows,grain):
    """Display the same verified zero coverage as the independent comparison figures."""
    from app import selected_reports
    from dias_cero import historical_zero_days,verified_zero_days
    from periodos import period_days
    from puntos import period_dates
    for row in rows:
        start,end=row['inicio'],row['fin']
        reps,covered=selected_reports(db,start,end,grain)
        direct,prior=historical_zero_days(db,start,end)
        zero_days=direct|prior
        if not (zero_days-covered-direct):continue
        covered|=zero_days
        out=row.copy()
        total=len(period_days(start,end))
        out['cobertura']=f'{len(covered)}/{total} días · incluye ceros verificados del historial'
        out['fechas_actuales']=period_dates(list(reps)+[{'inicio':d.isoformat(),'fin':d.isoformat()} for d in zero_days])
        if not reps:
            out.update(soles=0,unidades=0,precio_medio=None,zero_status='verificado')
        row.update(out)
    return rows


def integrated_data(db,root,ranges,grain,filters=None):
    from app import aggregate,selected_reports
    from calidad import sales_kpis
    r=validate_periods(ranges);local=comparison_data(db,r,filters);data=local;cache=comparison_path(root,r);paired=False
    if not local['comparable'] and cache.exists():
        aux=open_comparison_db(db,cache)
        try:
            saved=comparison_data(aux,r,filters,True)
            if saved['current']['days']:data=saved;paired=True
        finally:aux.close()
    current=_comparison_curve(db,aggregate(db,r['inicio'],r['fin'],grain,filters),grain)
    base=_comparison_curve(db,aggregate(db,r['base_inicio'],r['base_fin'],grain,filters),grain)
    if paired:
        for label,series in [('current',current),('base',base)]:
            local_fig=local[label];saved=data[label]
            matches=local_fig['complete'] and local_fig['verified'] and local_fig['sales']==saved['sales'] and local_fig['units']==saved['units']
            if not matches:
                for row in series:row['soles']=row['unidades']=row['precio_medio']=None;row['fechas_actuales']='';row['cobertura']='Sin desglose conciliado del comparativo'
                if len(series)==1:
                    row=series[0];row.update(soles=saved['sales'],unidades=saved['units'],precio_medio=saved['price'],fechas_actuales=row['inicio']+' al '+row['fin'],cobertura=f"{saved['days']}/{saved['expected']} días · comparativo consolidado")
    rows=align_rows(current,base,grain);k=sales_kpis(db,aggregate(db,r['inicio'],r['fin'],'Año',filters),'Año',filters)
    c=data['current'];b=data['base']
    k.update(ventas=c['sales'],unidades=c['units'],precio_medio=c['price'],precio_base=b['price'],precio_importe=c['price_sales'],precio_unidades=c['price_units'],precio_base_importe=b['price_sales'],precio_base_unidades=b['price_units'],participacion_importe=c['share'],resto_importe=(round(c['sales']-c['share'],2) if c['sales'] is not None else None),participacion_por_unidad=c['income'],participacion_por_unidad_base=b['income'],dias=c['days'],dias_solicitados=c['expected'],cobertura_completa=c['complete'],ventas_base=b['sales'],unidades_base=b['units'],base_comparable=data['comparable'],base_anio_anterior=False,crecimiento_ventas=data['growth']['sales'],crecimiento_unidades=data['growth']['units'])
    for key,field in [('ventas','sales'),('unidades','units')]:k['indice_'+key]=c[field]/b[field] if data['comparable'] and b[field] is not None and b[field]>0 else None
    note=f"Comparar: {r['inicio']} al {r['fin']} ({c['expected']} días). Base: {r['base_inicio']} al {r['base_fin']} ({b['expected']} días). Cobertura comparar {c['days']}/{c['expected']}; base {b['days']}/{b['expected']}."
    note+=' Curvas alineadas por posición del día, semana, mes o trimestre; toca los puntos para ver sus fechas reales.'
    if data['different_days']:note+=' Distinta duración: la variación compara totales; revisa también ventas por día.'
    if not data['comparable']:note+=' Falta cobertura o validación: no se calcula una variación completa.'
    if paired:note+=' Resumen de un comparativo guardado; la curva solo muestra el desglose disponible y conciliado.'
    k['motivo_base']=note;k['base_dias']=b['days'];k['base_dias_solicitados']=b['expected'];k['venta_por_dia']=c['per_day'];k['base_venta_por_dia']=b['per_day']
    k.update(sku=c['sku'],tiendas=c['tiendas'],reportes=c['reportes'],conciliados=c['conciliados'])
    return dict(results=rows,kpis=k,rankings=merge_rankings(data),note=note,data=data)
