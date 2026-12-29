"""Estado visible de cada intervalo; nunca sustituye los datos guardados."""
from datetime import datetime,date

ACTIVE={'Consultando','Verificando','Generando','Descargando','Validando'}
PENDING={'Pendiente','Pendiente de verificación'}

def set_state(db,start,end,state):
    with db:db.execute('INSERT OR REPLACE INTO estados_actualizacion VALUES(?,?,?,?)',(start,end,state,datetime.now().isoformat(timespec='seconds')))

def stop_states(db):
    with db:db.execute("UPDATE estados_actualizacion SET estado='Pendiente · interrumpido' WHERE estado IN ('Consultando','Verificando','Generando','Descargando','Validando','Pendiente','Pendiente de verificación')")

def display_states(db,rows):
    if not rows:return []
    if any(not r.get('inicio') or not r.get('fin') for r in rows):
        valid=[r for r in rows if r.get('inicio') and r.get('fin')]
        labels=iter(display_states(db,valid))
        return [next(labels) if r.get('inicio') and r.get('fin') else 'Solo periodo base' for r in rows]
    first=min(r['inicio'] for r in rows);last=max(r['fin'] for r in rows)
    # Three reads for the visible table rather than up to three for every period.
    records=list(db.execute('SELECT * FROM estados_actualizacion WHERE inicio<=? AND fin>=? ORDER BY actualizado DESC',(last,first)))
    reports={}
    for r in db.execute('SELECT inicio,conciliado FROM reports WHERE activo=1 AND inicio=fin AND inicio BETWEEN ? AND ?',(first,last)):
        reports.setdefault(r[0],r[1])
    missing={r[0] for r in db.execute('SELECT fecha FROM consultas_sin_datos WHERE fecha BETWEEN ? AND ?',(first,last))}
    today=date.today().isoformat()
    days={}
    for record in records:
        if record['inicio']==record['fin']:days.setdefault(record['inicio'],[]).append(record)
    return [_display(row,days.get(row['inicio'],()) if row['inicio']==row['fin'] else
                     [r for r in records if r['inicio']<=row['fin'] and r['fin']>=row['inicio']],
                     lambda day:reports.get(day),lambda day:day in missing,today) for row in rows]

def display_state(db,row):
    return display_states(db,[row])[0]

def _display(row,states,report_for,missing,today):
    if row['inicio']>=today:return 'Periodo aún no terminado'
    # Un intervalo consolidado no representa el estado individual de un día.
    if row['inicio']==row['fin']:states=[r for r in states if r['inicio']==r['fin']]
    for allowed in (ACTIVE,{'Error'},PENDING,{'Pendiente · interrumpido'}):
        found=next((r for r in states if r['estado'] in allowed),None)
        if found:
            label=found['estado']
            if row['inicio']!=row['fin'] and found['inicio']==found['fin']:label+=' · '+found['inicio'][8:10]+'/'+found['inicio'][5:7]
            return label
    if row['inicio']==row['fin']:
        if row.get('zero_status')=='verificado':return 'Listo · cero verificado'
        if row.get('zero_status')=='provisional':return 'Pendiente · cero provisional'
        exact=next((r for r in states if r['inicio']==row['inicio'] and r['fin']==row['fin']),None)
        if exact:return exact['estado']
        validated=report_for(row['inicio'])
        if validated is not None:return 'Listo · validado' if validated else 'Guardado · por validar'
        if missing(row['inicio']):return 'Sin datos en Oechsle'
        return 'Pendiente'
    if 'resumen mensual' in row['cobertura']:return 'Resumen listo · detalle '+row['cobertura'].split('detalle ',1)[-1]
    if row['soles'] is None:return 'Pendiente'
    coverage=row['cobertura'].split(' ')[0].split('/')
    return 'Listo · detalle diario' if len(coverage)==2 and coverage[0]==coverage[1] else 'Detalle parcial'
