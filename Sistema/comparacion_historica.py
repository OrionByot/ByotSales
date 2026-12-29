"""Historical comparison within the same calendar scope, separate from attached base."""
from curva_anual import candidates,choose,prior_bounds,rows_with_history
from periodos import period_days
from filtros import sql_filters
from puntos import period_dates


def historical_snapshot(db,rows,start,end,grain,scope,months,years,only=None,include_totals=True):
    bounds=prior_bounds(start,end,years)
    empty=dict(covered=0,expected=0,complete=False,dates='',ranks={},sales=None,units=None,price=None,price_sales=None,price_units=None)
    if not bounds:return empty
    earlier=None if months is None else {(y-years,m) for y,m in months}
    pool=candidates(db,*bounds);selected=[];covered=expected=0
    for row in rows:
        pair=prior_bounds(row['inicio'],row['fin'],years)
        if not pair:continue
        picked,n=choose(pool,*pair,grain,earlier)
        selected.extend(picked);covered+=n;expected+=len(period_days(*pair,earlier))
    result=dict(empty,covered=covered,expected=expected,complete=bool(expected and covered==expected),dates=period_dates(selected))
    if not selected:return result
    parts=[];args=[]
    for source in ('actual','base'):
        ids=sorted({r['id'] for r in selected if r['source']==source})
        if not ids:continue
        p='base_' if source=='base' else ''
        local=list(ids);where='v.report_id IN ('+','.join('?' for _ in ids)+')'+sql_filters(scope,local)
        parts.append(f"""SELECT v.sku,v.tienda,CASE WHEN UPPER(TRIM(COALESCE(NULLIF(NULLIF(TRIM(v.categoria),''),'Sin clasificar'),NULLIF(TRIM(p.linea),''),'Sin ficha'))) IN ('POLO','POLOS') THEN 'Sin clasificar' ELSE COALESCE(NULLIF(NULLIF(TRIM(v.categoria),''),'Sin clasificar'),NULLIF(TRIM(p.linea),''),'Sin ficha') END linea,COALESCE(NULLIF(v.modelo,''),'Sin clasificar') modelo,COALESCE(NULLIF(v.color,''),'Sin clasificar') color,COALESCE(NULLIF(v.talla,''),'Sin clasificar') talla,COALESCE(NULLIF(p.estilo,''),NULLIF(v.modelo,''),'Sin clasificar') familia,v.{p}unidades u,v.{p}centimos c FROM ventas v LEFT JOIN productos p ON p.sku=v.sku WHERE """+where)
        args.extend(local)
    groups=tuple(k for k in ('tienda','linea','modelo','color','talla','familia') if only is None or k in only)
    if not parts:return dict(result,sales=0,units=0,ranks={key:[] for key in groups},price_sales=0,price_units=0)
    raw=' UNION ALL '.join(parts)
    grouped='WITH history AS ('+raw+'), grouped AS (SELECT sku,tienda,SUM(u) u,SUM(c) c FROM history GROUP BY sku,tienda) '
    if include_totals:
        c,u,pc,pu=db.execute(grouped+"SELECT COALESCE(SUM(c),0),COALESCE(SUM(u),0),COALESCE(SUM(CASE WHEN c>0 AND u>0 THEN c END),0),COALESCE(SUM(CASE WHEN c>0 AND u>0 THEN u END),0) FROM grouped",args).fetchone()
        result.update(sales=c/100,units=u,price=pc/100/pu if pu else None,price_sales=pc/100,price_units=pu)
    for key in groups:
        q='WITH history AS ('+raw+'), grouped AS (SELECT '+key+' etiqueta,sku,tienda,SUM(c) c,SUM(u) u FROM history GROUP BY etiqueta,sku,tienda) '
        result['ranks'][key]=[dict(etiqueta=r[0],total=r[1]/100,unidades=r[2],precio_medio=r[3]) for r in db.execute(q+"SELECT etiqueta,SUM(c),SUM(u),SUM(CASE WHEN c>0 AND u>0 THEN c END)/100.0/SUM(CASE WHEN c>0 AND u>0 THEN u END) FROM grouped GROUP BY etiqueta",args)]
    return result


def apply_historical_kpis(k,snapshot,years):
    k=dict(k)
    valid=bool(k.get('cobertura_completa') and snapshot['complete'] and k.get('ventas') is not None)
    label='Hace '+str(years)+' años'
    sales,units=(snapshot['sales'],snapshot['units']) if valid else (None,None)
    from participacion import ingreso_por_unidad
    price=snapshot['price'] if valid else None
    k.update(base_historica=True,base_anio_anterior=years==1,base_comparable=valid,base_label=label,ventas_base=sales,unidades_base=units,precio_base=price,precio_base_importe=snapshot['price_sales'] if valid else None,precio_base_unidades=snapshot['price_units'] if valid else None,participacion_por_unidad_base=ingreso_por_unidad(price),base_dias=snapshot['covered'],base_dias_solicitados=snapshot['expected'],motivo_base=f'{label}: cobertura {snapshot["covered"]}/{snapshot["expected"]} días. '+('Periodos homologados completos.' if valid else 'Comparación no válida: falta cobertura en uno o ambos periodos.'))
    for name,cur,base in [('ventas',k.get('ventas'),sales),('unidades',k.get('unidades'),units)]:
        index=cur/base if valid and base is not None and base>0 else None
        k['indice_'+name]=index;k['crecimiento_'+name]=index-1 if index is not None else None
    return k


def merge_historical(current,snapshot,comparable):
    result={}
    for key,rows in current.items():
        left={r['etiqueta']:r for r in rows};right={r['etiqueta']:r for r in snapshot['ranks'].get(key,[])}
        values=[]
        for name in sorted(left.keys()|(right.keys() if comparable else set()),key=str.casefold):
            a=left.get(name,dict(etiqueta=name,total=0,unidades=0,precio_medio=None,pendientes=0));b=right.get(name,{})
            values.append(dict(a,base=b.get('total',0) if comparable else None,base_unidades=b.get('unidades',0) if comparable else None,precio_base=b.get('precio_medio') if comparable else None,comparable=comparable))
        result[key]=values
    return result
