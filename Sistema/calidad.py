"""Versiones diarias, auditoría e indicadores con cobertura explícita."""
import hashlib,json,math
from datetime import date,timedelta

def migrate(db):
    columns={r[1] for r in db.execute('PRAGMA table_info(reports)')}
    for name,definition in [('activo','INTEGER NOT NULL DEFAULT 1'),('contenido','TEXT'),('verificado','TEXT'),('conciliado','INTEGER NOT NULL DEFAULT 0'),('resumen_mensual','INTEGER NOT NULL DEFAULT 0')]:
        if name not in columns:db.execute('ALTER TABLE reports ADD COLUMN '+name+' '+definition)
    db.execute('''CREATE TABLE IF NOT EXISTS auditoria(id INTEGER PRIMARY KEY,report_id INTEGER,evento TEXT NOT NULL,fecha TEXT NOT NULL,archivo TEXT,detalle TEXT)''')
    db.execute('CREATE TABLE IF NOT EXISTS consultas_sin_datos(fecha TEXT PRIMARY KEY,verificado TEXT NOT NULL,motivo TEXT NOT NULL,evidencia TEXT)')
    db.execute('CREATE TABLE IF NOT EXISTS estados_actualizacion(inicio TEXT NOT NULL,fin TEXT NOT NULL,estado TEXT NOT NULL,actualizado TEXT NOT NULL,PRIMARY KEY(inicio,fin))')
    db.execute('CREATE UNIQUE INDEX IF NOT EXISTS unica_version_vigente ON reports(inicio,fin) WHERE activo=1')
    db.commit()

def fingerprint(rows):
    # Se excluyen las clasificaciones inferidas: una corrección del catálogo no altera ventas.
    normalized=sorted([[str(r[0]),str(r[1]),str(r[2]),float(r[7]),float(r[8]),int(r[9]),int(r[10])] for r in rows])
    return hashlib.sha256(json.dumps(normalized,ensure_ascii=False,separators=(',',':')).encode()).hexdigest()

def report_fingerprint(db,report_id):
    rows=db.execute('SELECT sku,descripcion,tienda,categoria,modelo,talla,color,unidades,base_unidades,centimos,base_centimos,revision FROM ventas WHERE report_id=?',(report_id,)).fetchall()
    return fingerprint(rows)

def update_days(db,today=None):
    today=today or date.today();end=today-timedelta(days=1);recent=end-timedelta(days=6)
    first=db.execute('SELECT MIN(inicio) FROM reports WHERE activo=1').fetchone()[0]
    first=date.fromisoformat(first) if first else recent
    start=min(recent,max(first,end-timedelta(days=30)))
    from periodos import plan_update
    return plan_update(db,start.isoformat(),end.isoformat(),today)['pendientes']

def comparison_info(reps):
    base_days=set();prior_year=True
    for r in reps:
        if not r['base_inicio'] or not r['base_fin']:return False,'Faltan fechas del periodo base',False
        a=date.fromisoformat(r['inicio']);b=date.fromisoformat(r['fin']);c=date.fromisoformat(r['base_inicio']);d=date.fromisoformat(r['base_fin'])
        if (b-a).days!=(d-c).days:return False,'Los periodos comparados tienen distinta duración',False
        days={c+timedelta(days=i) for i in range((d-c).days+1)}
        if days & base_days:return False,'Hay fechas superpuestas en el periodo base',False
        base_days|=days
        for current,base in ((a,c),(b,d)):
            try:previous=current.replace(year=current.year-1)
            except ValueError:previous=current.replace(year=current.year-1,day=28)
            if previous!=base:prior_year=False
    return bool(reps),'Comparación sobre los mismos días disponibles',prior_year

def sales_kpis(db,results,grain,filters=None,months=None):
    from app import selected_reports
    ids=set();coverage=set();requested=set();daily_coverage=set();zero_days=set();zero_pairs=[]
    for bucket in results:
        reps,days=selected_reports(db,bucket['inicio'],bucket['fin'],grain,months)
        from dias_cero import verified_zero_days
        verified=verified_zero_days(db,bucket['inicio'],bucket['fin'],months)
        ids.update(r['id'] for r in reps);coverage|=days|verified
        uncovered=verified-days
        zero_days|=uncovered
        if uncovered:
            from dias_cero import paired_zero_dates
            paired=paired_zero_dates(db,bucket['inicio'],bucket['fin'],months)
            zero_pairs.extend({'inicio':d,'fin':d,'base_inicio':paired[d],'base_fin':paired[d]}
                              for d in sorted(x.isoformat() for x in uncovered) if d in paired)
        daily_coverage|=selected_reports(db,bucket['inicio'],bucket['fin'],'Día',months)[1]|verified
        d=date.fromisoformat(bucket['inicio']);end=date.fromisoformat(bucket['fin'])
        while d<=end:
            if months is None or (d.year,d.month) in months:requested.add(d)
            d+=timedelta(days=1)
    out={'dias':len(coverage),'dias_solicitados':len(requested),'cobertura_completa':bool(requested) and coverage==requested,'ventas':None,'unidades':None,'precio_medio':None,'crecimiento_ventas':None,'crecimiento_unidades':None,'ventas_base':None,'unidades_base':None,'indice_ventas':None,'indice_unidades':None,'base_comparable':False,'base_anio_anterior':False,'motivo_base':'Faltan fechas del periodo base','sku':None,'tiendas':None,'reportes':len(ids),'conciliados':0}
    from app import MODULE
    out.update(participacion_porcentaje=MODULE.porcentaje if MODULE else 100,participacion_importe=None,resto_importe=None,participacion_por_unidad=None)
    out.update(dias_diarios=len(daily_coverage),resumenes_mensuales=0,meses_por_conciliar=0)
    if not ids:
        if zero_days:
            out.update(ventas=0,unidades=0,sku=0,tiendas=0,participacion_importe=0,resto_importe=0)
        if zero_days and len(zero_pairs)==len(zero_days) and comparison_info(zero_pairs)[0]:
            out.update(ventas_base=0,unidades_base=0,base_comparable=True,base_anio_anterior=True,motivo_base='La venta base es cero o negativa; variación porcentual no disponible')
        return out
    reps=list(db.execute('SELECT * FROM reports WHERE id IN ('+','.join('?' for _ in ids)+')',list(ids)))
    from resumenes import daily_reconciliation
    out['resumenes_mensuales']=sum(bool(r['resumen_mensual']) for r in reps)
    out['meses_por_conciliar']=sum(daily_reconciliation(db,r)[:2]==(True,False) for r in reps if r['resumen_mensual'])
    out['conciliados']=sum(bool(r['conciliado']) for r in reps)
    where='v.report_id IN ('+','.join('?' for _ in ids)+')';args=list(ids)
    from filtros import sql_filters
    where+=sql_filters(filters,args)
    v=db.execute('''SELECT COALESCE(SUM(v.centimos),0),COALESCE(SUM(v.unidades),0),COALESCE(SUM(v.base_centimos),0),COALESCE(SUM(v.base_unidades),0),COUNT(DISTINCT CASE WHEN v.unidades!=0 OR v.centimos!=0 THEN v.sku END),COUNT(DISTINCT CASE WHEN v.unidades!=0 OR v.centimos!=0 THEN v.tienda END)
    FROM ventas v LEFT JOIN productos p ON p.sku=v.sku WHERE '''+where,args).fetchone()
    from precio_ventas import precio_positivo
    precio, importe_precio, unidades_precio=precio_positivo(db,where,args)
    out.update(ventas=v[0]/100,unidades=v[1],precio_medio=precio,precio_importe=importe_precio,precio_unidades=unidades_precio,sku=v[4],tiendas=v[5])
    from participacion import split_cents, ingreso_por_unidad
    share,rest=split_cents(v[0]);out.update(participacion_importe=share/100,resto_importe=rest/100,participacion_por_unidad=ingreso_por_unidad(precio))
    comparable,reason,prior_year=comparison_info(reps+zero_pairs)
    if len(zero_pairs)!=len(zero_days):
        comparable,reason,prior_year=False,'Faltan fechas base de días con cero verificado',False
    elif zero_pairs and not prior_year and comparable:
        comparable,reason=False,'Los ceros verificados no corresponden al periodo base elegido'
    out.update(base_comparable=comparable,base_anio_anterior=prior_year,motivo_base=reason)
    if comparable:
        price_base, amount_base, qty_base=precio_positivo(db,where,args,'base_')
        out.update(precio_base=price_base,precio_base_importe=amount_base,precio_base_unidades=qty_base,participacion_por_unidad_base=ingreso_por_unidad(price_base))
        out.update(ventas_base=v[2]/100,unidades_base=v[3],indice_ventas=v[0]/v[2] if v[2]>0 else None,indice_unidades=v[1]/v[3] if v[3]>0 else None)
        out['crecimiento_ventas']=(v[0]/v[2]-1) if v[2]>0 else None
        out['crecimiento_unidades']=(v[1]/v[3]-1) if v[3]>0 else None
        if v[2]<=0:out['motivo_base']='La venta base es cero o negativa; variación porcentual no disponible'
    return out


def comparison_with_zeros(db,reps,zero_days,start,end,months=None):
    """A tied zero is known on both dates; never silently sum incomplete or overlapping bases."""
    from dias_cero import paired_zero_dates
    zero_days={d.isoformat() if isinstance(d,date) else d for d in zero_days}
    dates=paired_zero_dates(db,start,end,months) if zero_days else {}
    pairs=[{'inicio':d,'fin':d,'base_inicio':dates[d],'base_fin':dates[d]} for d in sorted(zero_days) if d in dates]
    if len(pairs)!=len(zero_days):
        return False,'Faltan fechas base de días con cero verificado',False,pairs
    comparable,reason,annual=comparison_info(list(reps)+pairs)
    if pairs and not annual and comparable:
        return False,'Los ceros verificados no corresponden al periodo base elegido',False,pairs
    return comparable,reason,annual,pairs
