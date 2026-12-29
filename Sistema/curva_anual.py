"""Historial anual de ventas: fechas previas independientes, sin duplicar reportes."""
from bisect import bisect_left
from datetime import date,timedelta
from calendar import monthrange

def full_year(start,end):
    a,b=date.fromisoformat(start),date.fromisoformat(end)
    return a.year==b.year and (a.month,a.day,b.month,b.day)==(1,1,12,31)

def independent_history(start,end,today=None):
    now=today or date.today()
    a,b=date.fromisoformat(start),date.fromisoformat(end)
    return full_year(start,end) or (a.year==b.year==now.year and a<b and b>=now)

def prior_bounds(start,end,years=1):
    a,b=date.fromisoformat(start),date.fromisoformat(end)
    if years<1 or min(a.year,b.year)<=years:return None
    if a==b and (a.month,a.day)==(2,29) and monthrange(a.year-years,2)[1]!=29:return None
    def shifted(d,month_end=False):
        y=d.year-years
        limit=monthrange(y,d.month)[1]
        return date(y,d.month,limit if month_end else min(d.day,limit)).isoformat()
    return shifted(a),shifted(b,b>a and b.day==monthrange(b.year,b.month)[1])

def candidates(db,start,end):
    from lectura_temporal import memo
    return [dict(r) for r in memo(db,('historical_candidates',start,end),lambda:_candidates(db,start,end))]

def _candidates(db,start,end):
    from calidad import comparison_info
    result=[]
    for r in db.execute("""SELECT * FROM reports WHERE activo=1
       AND ((inicio>=? AND fin<=?) OR (base_inicio>=? AND base_fin<=?))
       ORDER BY id""",(start,end,start,end)):
        if start<=r['inicio']<=r['fin']<=end:
            result.append(dict(id=r['id'],source='actual',inicio=r['inicio'],fin=r['fin']))
        if r['base_inicio'] and r['base_fin'] and start<=r['base_inicio']<=r['base_fin']<=end:
            comparable,_,annual=comparison_info([r])
            if comparable and annual:
                result.append(dict(id=r['id'],source='base',inicio=r['base_inicio'],fin=r['base_fin']))
    from dias_cero import historical_zero_days
    direct,paired=historical_zero_days(db,start,end)
    for source,dates in (('actual_zero',direct),('base_zero',paired)):
        result.extend(dict(id=0,source=source,inicio=d.isoformat(),fin=d.isoformat()) for d in sorted(dates))
    return result

def choose(pool,start,end,grain,months=None):
    from periodos import period_days
    eligible=[]
    for r in pool:
        a,b=r['inicio'],r['fin']
        if start<=a<=b<=end and (grain!='Día' or a==b):
            days=period_days(a,b)
            if months is None or all((int(d[:4]),int(d[5:7])) in months for d in days):
                eligible.append((r,len(days)))
    eligible.sort(key=lambda t:(t[0]['fin'],t[0]['inicio'],t[0]['id'],t[0]['source']))
    ends=[r['fin'] for r,_ in eligible]
    scores=[(0,0,0,0)]; links=[None]
    for i,(r,n) in enumerate(eligible):
        j=bisect_left(ends,r['inicio'],0,i)
        prev=scores[j]
        score=(prev[0]+n,prev[1]+(n if r['source'] in ('actual','actual_zero') else 0),prev[2]-1,prev[3]+r['id'])
        if score>scores[-1]:
            scores.append(score);links.append((j,r))
        else:
            scores.append(scores[-1]);links.append(None)
    chosen=[];i=len(eligible)
    while i:
        if links[i] is None:i-=1
        else:i,r=links[i];chosen.append(r)
    return list(reversed(chosen)),scores[-1][0]

def rows_with_history(db,rows,start,end,grain,filters,months,years=1):
    from filtros import sql_filters
    from periodos import period_days
    from puntos import period_dates
    bounds=prior_bounds(start,end,years)
    pool=candidates(db,*bounds) if bounds else []
    earlier=None if months is None else {(y-years,m) for y,m in months}
    for row in rows:
        bounds=prior_bounds(row['inicio'],row['fin'],years)
        result=dict(row,base_unidades=None,base_soles=None,precio_base=None,fechas_base='',base_cobertura='Sin datos',historico_anual=True)
        if bounds:
            first,last=bounds
            selected,covered=choose(pool,first,last,grain,earlier)
            expected=len(period_days(first,last,earlier))
            if selected:
                args=[]; parts=[]
                for source in ('actual','base'):
                    ids=[r['id'] for r in selected if r['source']==source]
                    if not ids:continue
                    where='v.report_id IN ('+','.join('?'*len(ids))+')'
                    partargs=list(ids);where+=sql_filters(filters,partargs);args.extend(partargs)
                    prefix='base_' if source=='base' else ''
                    parts.append(f'SELECT v.sku,v.tienda,v.{prefix}unidades u,v.{prefix}centimos c FROM ventas v LEFT JOIN productos p ON p.sku=v.sku WHERE '+where)
                units,cents,price=0,0,None
                if parts:
                    query='''WITH amounts AS ('''+ ' UNION ALL '.join(parts)+'''), grouped AS (
                        SELECT sum(u) u,sum(c) c FROM amounts GROUP BY sku,tienda)
                        SELECT coalesce(sum(u),0),coalesce(sum(c),0),
                        sum(case when u>0 and c>0 then c end)/100.0/sum(case when u>0 and c>0 then u end)
                        FROM grouped'''
                    units,cents,price=db.execute(query,args).fetchone()
                result.update(base_unidades=units,base_soles=cents/100,precio_base=price,
                              fechas_base=period_dates(selected),base_cobertura=f'{covered}/{expected} días')
        yield result

def historical_downloads(db,start,end,months,mode,now,years=1):
    """Para el año en curso, pide solo lo que falte para cerrar la curva anterior."""
    from app import buckets
    from periodos import period_days,verification_due
    old=prior_bounds(start,end,years)
    if not old:return [],[],set()
    earlier=None if months is None else {(y-years,m) for y,m in months}
    pool=candidates(db,*old); missing=[]; periods=[]; unavailable=set()
    no_data={r['fecha']:r['verificado'] for r in db.execute('SELECT fecha,verificado FROM consultas_sin_datos')}
    for first,last,_ in buckets(*old,'Mes'):
        first=first.isoformat();last=last.isoformat()
        days=period_days(first,last,earlier)
        if not days:continue
        chosen,n=choose(pool,first,last,'Día' if mode=='Solo días' else 'Mes',earlier)
        if n==len(days):continue
        if len(days)>1 and mode!='Solo días':
            periods.append(dict(inicio=days[0],fin=days[-1]))
            if mode=='Solo meses':continue
        known={d for r in chosen for d in period_days(r['inicio'],r['fin'])}
        for day in days:
            if day in known:continue
            if day in no_data and not verification_due(no_data[day],today=now):unavailable.add(day)
            else:missing.append(day)
    return missing,periods,unavailable
