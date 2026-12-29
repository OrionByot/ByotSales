"""Instantánea del Pareto de ventas; comparación homologada y filtros sin conexión."""
from datetime import date, timedelta
from pathlib import Path
import json
import sqlite3

def last_year(value):
    try:
        return value.replace(year=value.year-1)
    except ValueError:
        return value.replace(year=value.year-1, day=28)

def report_data(db, start, end, grain, filters=None, months=None):
    from app import buckets, selected_reports
    from calidad import comparison_with_zeros
    from filtros import filter_values, sql_filters
    a,b=date.fromisoformat(start),date.fromisoformat(end)
    if not 0<=(b-a).days<=3700:
        raise ValueError('Elige un periodo válido de hasta diez años.')
    from dias_cero import verified_zero_days
    reports, covered, zero_days = {}, set(), set()
    for first,last,_ in buckets(start,end,grain):
        chosen,days=selected_reports(db,first.isoformat(),last.isoformat(),grain,months)
        reports.update((r['id'],r) for r in chosen)
        verified=verified_zero_days(db,first.isoformat(),last.isoformat(),months)-days
        covered.update(days|verified);zero_days.update(verified)
    if not reports and not zero_days:return None
    wanted=sum(1 for i in range((b-a).days+1) if months is None or ((a+timedelta(days=i)).year,(a+timedelta(days=i)).month) in months)
    filters = filters or {}
    normalized={key:filter_values(val) for key,val in filters.items()}
    comparable,reason,annual,_=comparison_with_zeros(db,list(reports.values()),zero_days,start,end,months)
    args=list(reports)
    where='v.report_id IN ('+','.join('?' for _ in args)+')'+sql_filters(normalized,args)
    joined=" FROM ventas v LEFT JOIN productos p ON p.sku=v.sku WHERE "+where
    result=list(db.execute("""SELECT
        coalesce(nullif(trim(p.linea),''),'Sin ficha'),
        coalesce(nullif(trim(v.tienda),''),'Sin tienda'),
        coalesce(nullif(trim(v.modelo),''),'Sin clasificar'),
        coalesce(sum(v.unidades),0),coalesce(sum(v.centimos),0),
        coalesce(sum(v.base_unidades),0),coalesce(sum(v.base_centimos),0),
        count(v.base_unidades)=count(*),count(v.base_centimos)=count(*)
        """+joined+" GROUP BY 1,2,3",args))
    if not result and not zero_days:return None
    covers_units=bool(comparable and annual and all(r[7] for r in result))
    covers_soles=bool(comparable and annual and all(r[8] for r in result))
    if not comparable:
        note='Sin comparación anual: '+reason.rstrip('.')+'.'
    elif not annual:
        note='Sin comparación anual: la base adjunta no corresponde al mismo periodo del año anterior.'
    elif not (covers_units and covers_soles):
        note='La base anual está incompleta; no se muestra variación para la métrica que falta.'
    elif len(covered)<wanted:
        note='Comparación sobre los mismos días disponibles. El periodo seleccionado no tiene cobertura completa.'
    else:
        note='Comparación sobre los mismos días de ambos años.'
    scope=[f'{key}: {", ".join(values)}' for key,values in normalized.items() if values]
    if months:
        scope.append('meses: '+', '.join(f'{y}-{m:02d}' for y,m in sorted(months)))
    return dict(start=start,end=end,previous_start=last_year(a).isoformat(),previous_end=last_year(b).isoformat(),
                coverage=f'{len(covered)}/{wanted} días',note=note,scope=' · '.join(scope) or 'Sin filtros',
                base_units=covers_units,base_soles=covers_soles,rows=[list(r[:7]) for r in result])

def render_report(data):
    payload=json.dumps(data,ensure_ascii=False,allow_nan=False).replace('<','\\u003c').replace('>','\\u003e').replace('&','\\u0026')
    template=Path(__file__).with_name('pareto_ventas.html').read_text(encoding='utf8')
    from html import escape
    return template.replace('/*PARETO_DATA*/',payload,1).replace('BYOTSALES · PARETO','BYOTSALES · '+escape(data.get('brand','PARETO')))

def export_pareto(app):
    from tkinter import filedialog,messagebox
    try:
        start,end=app.start.get().strip(),app.end.get().strip()
        scope={k:v.get() for k,v in app.filters.items()}
        data=report_data(app.db,start,end,app.grain.get(),scope,app.report_months())
        if data is None:
            messagebox.showinfo('Exportar Pareto','No hay ventas con el periodo y los filtros elegidos.',parent=app.root)
            return
        data['brand']=app.module.nombre
        html=render_report(data)
        path=filedialog.asksaveasfilename(parent=app.root,title='Guardar Pareto de ventas',defaultextension='.html',
            initialfile=f'Pareto_{start}_{end}.html',filetypes=[('Informe HTML','*.html')])
        if path:
            Path(path).write_text(html,encoding='utf-8')
            messagebox.showinfo('Pareto guardado','Abre el HTML para comparar años y filtrar por tienda o línea, sin internet.',parent=app.root)
    except (OSError,ValueError,ArithmeticError,TypeError,sqlite3.Error) as error:
        messagebox.showerror('No se pudo exportar el Pareto',str(error),parent=app.root)
