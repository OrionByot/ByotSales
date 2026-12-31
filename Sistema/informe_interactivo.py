"""Documento HTML autónomo: copia del periodo filtrado, sin conexiones externas."""
import json, gzip, base64
from pathlib import Path
from datetime import datetime,timezone,timedelta

def report_data(db,start,end,grain,filters=None,months=None,history_years=0):
    from lectura_temporal import read_pass
    with read_pass(db):
        return _report_data(db,start,end,grain,filters,months,history_years)

def _report_data(db,start,end,grain,filters=None,months=None,history_years=0):
    filters={k:list(v) if isinstance(v,(tuple,set)) else v for k,v in (filters or {}).items()}
    from app import aggregate,selected_reports,iso
    from calidad import sales_kpis
    from panel import ranking_rows
    start=iso(start);end=iso(end)
    if start>end:raise ValueError('Desde debe ser anterior o igual a Hasta.')
    if (datetime.fromisoformat(end)-datetime.fromisoformat(start)).days>3700:raise ValueError('Elige como máximo diez años.')
    rows=aggregate(db,start,end,grain,filters,months);kpis=sales_kpis(db,rows,grain,filters,months)
    ids=set()
    for row in rows:ids.update(r['id'] for r in selected_reports(db,row['inicio'],row['fin'],grain,months)[0])
    ranks=ranking_rows(db,ids,filters,kpis['base_comparable'])
    from resumenes import report_days,daily_reconciliation
    reports=[r for r in db.execute('SELECT * FROM reports WHERE activo=1 AND inicio>=? AND fin<=? ORDER BY inicio,fin,id',(start,end)) if months is None or all((d.year,d.month) in months for d in report_days(r))]
    sources=[]
    for r in reports:
        item={k:r[k] for k in ('id','inicio','fin','base_inicio','base_fin','conciliado','resumen_mensual')}
        complete,same,_=daily_reconciliation(db,r) if r['resumen_mensual'] else (False,False,[])
        item.update(detalle_completo=complete,detalle_coincide=same);sources.append(item)
    columns=['report_id','sku','tienda','linea','temporada','familia','modelo','color','talla','categoria','unidades','base_unidades','centimos','base_centimos','pendiente','sku_padre','descripcion']
    where='v.report_id IN ('+','.join('?' for _ in reports)+')' if reports else '0';args=[r['id'] for r in reports]
    from filtros import sql_filters
    where+=sql_filters(filters,args)
    records=[list(r) for r in db.execute('''SELECT v.report_id,v.sku,v.tienda,CASE WHEN UPPER(TRIM(COALESCE(NULLIF(NULLIF(TRIM(v.categoria),''),'Sin clasificar'),NULLIF(TRIM(p.linea),''),'Sin ficha'))) IN ('POLO','POLOS') THEN 'Sin clasificar' ELSE COALESCE(NULLIF(NULLIF(TRIM(v.categoria),''),'Sin clasificar'),NULLIF(TRIM(p.linea),''),'Sin ficha') END,COALESCE(p.temporada,''),COALESCE(NULLIF(p.estilo,''),NULLIF(v.modelo,''),'Sin clasificar'),v.modelo,v.color,v.talla,v.categoria,v.unidades,v.base_unidades,v.centimos,v.base_centimos,CASE WHEN v.revision!='Catálogo revisado' THEN 1 ELSE 0 END,COALESCE(p.sku_padre,''),COALESCE(v.descripcion,'') FROM ventas v LEFT JOIN productos p ON p.sku=v.sku WHERE '''+where,args)]
    history=None
    from curva_anual import independent_history,prior_bounds,candidates
    histories={}
    if independent_history(start,end):
        previous=prior_bounds(start,end)
        history=candidates(db,*previous) if previous else []
    for offset in range(2,min(5,history_years)+1):
        previous=prior_bounds(start,end,offset);histories[str(offset)]=candidates(db,*previous) if previous else []
    if history or histories:
        pools=[history or [],*histories.values()]
        ids=sorted({r['id'] for pool in pools for r in pool if r['source'] in ('actual','base') and r['id']}- {r['id'] for r in reports})
        if ids:
            extra='v.report_id IN ('+','.join('?' for _ in ids)+')'
            extra_args=list(ids);extra+=sql_filters(filters,extra_args)
            records.extend(list(r) for r in db.execute('''SELECT v.report_id,v.sku,v.tienda,CASE WHEN UPPER(TRIM(COALESCE(NULLIF(NULLIF(TRIM(v.categoria),''),'Sin clasificar'),NULLIF(TRIM(p.linea),''),'Sin ficha'))) IN ('POLO','POLOS') THEN 'Sin clasificar' ELSE COALESCE(NULLIF(NULLIF(TRIM(v.categoria),''),'Sin clasificar'),NULLIF(TRIM(p.linea),''),'Sin ficha') END,COALESCE(p.temporada,''),COALESCE(NULLIF(p.estilo,''),NULLIF(v.modelo,''),'Sin clasificar'),v.modelo,v.color,v.talla,v.categoria,v.unidades,v.base_unidades,v.centimos,v.base_centimos,CASE WHEN v.revision!='Catálogo revisado' THEN 1 ELSE 0 END,COALESCE(p.sku_padre,''),COALESCE(v.descripcion,'') FROM ventas v LEFT JOIN productos p ON p.sku=v.sku WHERE '''+extra,extra_args))
    from dias_cero import verified_zero_days,paired_zero_dates
    from datetime import date
    unavailable=[{'inicio':row[0],'fin':row[1]} for row in db.execute('SELECT inicio,fin FROM reports WHERE activo=1 AND inicio<=? AND fin>=? AND (inicio<? OR fin>?)',(end,start,start,end))]
    return {'intervalos_sin_desglose':unavailable,'dias_cero_base':paired_zero_dates(db,start,end,months),'dias_cero_verificados':sorted(d.isoformat() for d in verified_zero_days(db,start,end,months)),'fecha_corte':date.today().isoformat(),'historico_anual':history,'historico_multianual':histories,'version':'2.2','grain_summary':grain,'desde':start,'hasta':end,'escala':grain,'filtros':filters or {},'meses':sorted(f'{y}-{m:02d}' for y,m in months) if months else [],'generado':datetime.now(timezone(timedelta(hours=-5))).strftime('%d/%m/%Y %H:%M (Lima)'),'filas':rows,'kpis':kpis,'rankings':ranks,'reportes':sources,'columnas':columns,'movimientos':records}

def pack_payload(data):
    raw=json.dumps(data,ensure_ascii=False,allow_nan=False,separators=(',',':')).encode('utf-8')
    # Level 7 is close to level 9's size but far faster on daily-report payloads.
    # Keep maximum compression for large reports near the mobile size ceiling.
    compressed=base64.b64encode(gzip.compress(raw,compresslevel=7,mtime=0))
    if len(compressed)>=8_000_000:
        compressed=base64.b64encode(gzip.compress(raw,compresslevel=9,mtime=0))
    if len(compressed)<len(raw):return 'gzip-base64',compressed.decode('ascii')
    payload=raw.decode('utf-8').replace('&','\\u0026').replace('<','\\u003c').replace('>','\\u003e').replace('\u2028','\\u2028').replace('\u2029','\\u2029')
    return 'json',payload

def html_size_message(path):
    size=Path(path).stat().st_size
    msg=f'Tama\u00f1o del archivo: {size/1_000_000:.2f} MB.'
    if size>=10_000_000:
        msg+='\nSupera el l\u00edmite de 10 MB para el visor de WhatsApp. Puedes compartirlo por otro medio o exportar un periodo o selecci\u00f3n menor.'
    return msg

def write_report(path,data,layout='escritorio'):
    data=dict(data,layout=layout)
    if layout not in ('escritorio','movil','adaptable'):raise ValueError('Formato desconocido')
    encoding,payload=pack_payload(data)
    template=Path(__file__).with_name('plantilla_reporte.html').read_text(encoding='utf-8')
    decoder=Path(__file__).with_name('report_unpack.js').read_text(encoding='utf-8')
    engine=Path(__file__).with_name('reporte_motor.js').read_text(encoding='utf-8')
    layout_css=Path(__file__).with_name('reporte_layout.css').read_text(encoding='utf-8')
    Path(path).write_text(template.replace('/*RTMODA_LAYOUT*/',layout_css).replace('/*RTMODA_ENGINE*/',engine).replace('/*RTMODA_UNPACK*/',decoder).replace('/*RTMODA_ENCODING*/',encoding).replace('/*RTMODA_DATA*/',payload),encoding='utf-8')
