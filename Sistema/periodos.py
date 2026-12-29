"""Periodos elegidos por el usuario y descargas diarias reanudables."""
from datetime import date,datetime,time,timedelta
import calendar

MONTHS=('Enero','Febrero','Marzo','Abril','Mayo','Junio','Julio','Agosto','Septiembre','Octubre','Noviembre','Diciembre')

def verification_time(verified,imported=None):
    for value in (verified,imported):
        if not value:continue
        try:
            stamp=datetime.fromisoformat(value.replace('Z','+00:00'))
            return stamp.astimezone().replace(tzinfo=None) if stamp.tzinfo else stamp
        except (ValueError,TypeError,AttributeError):continue
    return None

def verification_due(verified,imported=None,today=None,now=None):
    stamp=verification_time(verified,imported)
    if stamp is None:return False
    reference=now or (datetime.now() if today is None or today==date.today() else datetime.combine(today,time.min))
    if reference.tzinfo:reference=reference.astimezone().replace(tzinfo=None)
    return reference-stamp>=timedelta(days=7)

def month_only_days(days,pending):
    groups={}
    for day in days:groups.setdefault(day[:7],[]).append(day)
    return [day for day in pending if len(groups[day[:7]])==1]

def period_days(start,end,months=None):
    start=date.fromisoformat(start);end=date.fromisoformat(end)
    if start>end:raise ValueError('Desde debe ser anterior o igual a Hasta.')
    days=[];day=start
    while day<=end:
        if months is None or (day.year,day.month) in months:days.append(day.isoformat())
        day+=timedelta(days=1)
    return days

def month_bounds(year,months):
    if not 1900<=year<=2100 or not months or any(m not in range(1,13) for m in months):raise ValueError('Elige un año y al menos un mes.')
    first=min(months);last=max(months)
    return date(year,first,1).isoformat(),date(year,last,calendar.monthrange(year,last)[1]).isoformat()

def plan_update(db,start,end,today=None,months=None,recheck_all=False,now=None):
    today=today or date.today();last=today-timedelta(days=1)
    if date.fromisoformat(start)>last:raise ValueError('Elige días terminados: la descarga llega como máximo hasta ayer.')
    end=min(date.fromisoformat(end),last).isoformat()
    days=period_days(start,end,months)
    if not days:raise ValueError('No hay días terminados en los meses seleccionados.')
    if len(days)>366:raise ValueError('Puedes descargar hasta un año (366 días) por actualización. Selecciona cada año por separado.')
    known_rows={r['inicio']:r for r in db.execute('SELECT inicio,verificado,importado FROM reports WHERE activo=1 AND inicio=fin AND conciliado=1')};known=set(known_rows)
    missing_rows={r['fecha']:r for r in db.execute('SELECT fecha,verificado FROM consultas_sin_datos')}
    from dias_cero import verified_zero_days
    verified={d.isoformat() for d in verified_zero_days(db,start,end,months)}
    known |= verified
    unavailable=set(missing_rows)-known
    due={day for day,r in known_rows.items() if verification_due(r['verificado'],r['importado'],today,now)}
    retry_empty={day for day,r in missing_rows.items() if verification_due(r['verificado'],today=today,now=now)}-set(known_rows)
    pending=[day for day in days if recheck_all or (day not in known and day not in unavailable) or day in due or day in retry_empty]
    return {'dias':days,'pendientes':pending,'guardados':set(days)&known,'sin_datos':set(days)&unavailable,'desde':days[0],'hasta':days[-1]}
