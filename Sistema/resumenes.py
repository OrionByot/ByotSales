"""Consolidados mensuales: cobertura real sin repartir importes entre días."""
from datetime import date,timedelta

def report_days(report):
    a=date.fromisoformat(report['inicio']);b=date.fromisoformat(report['fin'])
    return {a+timedelta(days=i) for i in range((b-a).days+1)}

def daily_reconciliation(db,report):
    from lectura_temporal import memo
    ready,equal,daily=memo(db,('reconcile',report['id']),lambda:_reconcile(db,report))
    return ready,equal,list(daily)

def _reconcile(db,report):
    daily=list(db.execute('SELECT * FROM reports WHERE activo=1 AND conciliado=1 AND inicio=fin AND inicio>=? AND fin<=?',(report['inicio'],report['fin'])))
    from dias_cero import verified_zero_days
    daily_days={date.fromisoformat(r['inicio']) for r in daily}
    zero_days=verified_zero_days(db,report['inicio'],report['fin'])-daily_days
    if daily_days|zero_days!=report_days(report):return False,False,daily
    # Compara cada SKU y tienda, no solo el total: protege los filtros y rankings.
    def totals(ids):
        rows=db.execute('SELECT sku,tienda,SUM(centimos),SUM(base_centimos),SUM(unidades),SUM(base_unidades) FROM ventas WHERE report_id IN ('+','.join('?' for _ in ids)+') GROUP BY sku,tienda',ids)
        return {(r[0],r[1]):tuple(r)[2:] for r in rows}
    monthly=totals([report['id']]);detail=totals([r['id'] for r in daily]) if daily else {}
    same=all(all(a==b if a is None or b is None else abs(a-b)<.000001
                 for a,b in zip(monthly.get(key,(0,0,0,0)),detail.get(key,(0,0,0,0))))
             for key in monthly.keys()|detail.keys())
    # Las fechas de base incluyen los ceros verificados del detalle y deben
    # corresponder exactamente al resumen, no solo coincidir en mínimo y máximo.
    from calidad import comparison_with_zeros
    comparable,_,_,pairs=comparison_with_zeros(db,daily,zero_days,report['inicio'],report['fin'])
    if comparable and report['base_inicio'] and report['base_fin']:
        base_days=set().union(*(report_days({'inicio':d['base_inicio'],'fin':d['base_fin']}) for d in daily+pairs))
        same=same and base_days==report_days({'inicio':report['base_inicio'],'fin':report['base_fin']})
    else:same=False
    return True,bool(same),daily

def prefer_monthly(db,candidates,chosen,grain):
    if grain not in ('Mes','Trimestre','Año'):return chosen
    summaries=[r for r in candidates if r['resumen_mensual'] and r['conciliado']]
    locked=set()
    for report in sorted(summaries,key=lambda r:(-(date.fromisoformat(r['fin'])-date.fromisoformat(r['inicio'])).days,-r['id'])):
        days=report_days(report)
        if days & locked:continue
        conflicts=[r for r in chosen if report_days(r)&days]
        if any(not report_days(r)<=days for r in conflicts):continue
        complete,same,daily=daily_reconciliation(db,report)
        chosen=[r for r in chosen if not report_days(r)&days]+(daily if complete and same else [report])
        locked|=days
    return chosen

def monthly_plan(db,plan,today,recheck_all=False):
    from periodos import verification_due,verification_time
    groups={}
    for day in plan['dias']:groups.setdefault(day[:7],[]).append(day)
    tasks=[]
    for days in groups.values():
        if len(days)<2:continue
        start,end=days[0],days[-1]
        report=db.execute('SELECT * FROM reports WHERE activo=1 AND resumen_mensual=1 AND conciliado=1 AND inicio=? AND fin=?',(start,end)).fetchone()
        known_rows=list(db.execute('SELECT inicio,verificado,importado FROM reports WHERE activo=1 AND conciliado=1 AND inicio=fin AND inicio>=? AND fin<=?',(start,end)));known={r['inicio'] for r in known_rows}
        from dias_cero import verified_zero_days
        known|={d.isoformat() for d in verified_zero_days(db,start,end)}
        complete=set(days)<=known
        mismatch=bool(report and complete and not daily_reconciliation(db,report)[1])
        daily_due=any(verification_due(r['verificado'],r['importado'],today) for r in known_rows)
        if complete and not mismatch and not recheck_all and not daily_due:continue
        stale=bool(report and verification_due(report['verificado'],report['importado'],today))
        undated_mismatch=bool(mismatch and verification_time(report['verificado'],report['importado']) is None)
        if not report or recheck_all or stale or undated_mismatch:tasks.append({'inicio':start,'fin':end})
    return tasks
