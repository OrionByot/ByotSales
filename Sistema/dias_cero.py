"""Cero de ventas verificado por evidencia del portal, sin crear movimientos."""
from datetime import date
from pathlib import Path
import json

def verified_zero_days(db,start,end,months=None):
    from lectura_temporal import memo
    def load():
        db_file=next((r[2] for r in db.execute('PRAGMA database_list') if r[1]=='main'), '')
        if not db_file:return frozenset()
        root=Path(db_file).resolve().parent.parent/'reportes crudos'
        result=set()
        for row in db.execute('SELECT fecha,evidencia FROM consultas_sin_datos WHERE fecha BETWEEN ? AND ?', (start,end)):
            day,filename=row
            try:
                d=date.fromisoformat(day)
                if d>=date.today() or not filename or Path(filename).name!=filename:continue
                if months is not None and (d.year,d.month) not in months:continue
                evidence=json.loads((root/filename).read_text(encoding='utf-8'))
                totals=evidence.get('totales_visibles') or {}
                if (evidence.get('inicio')==evidence.get('fin')==day and
                    evidence.get('fuente')=='Consulta al portal Oechsle' and
                    'no existen datos' in evidence.get('aviso','').lower() and
                    all(type(totals.get(k)) in (int,float) and totals[k]==0 for k in ('unidades','centimos','base_unidades','base_centimos'))):
                    result.add(d)
            except (OSError,ValueError,TypeError,AttributeError):continue
        return frozenset(result)
    return set(memo(db,('dias_cero',start,end,frozenset(months) if months is not None else None),load))


def paired_zero_dates(db,start,end,months=None):
    # A verified zero can also carry an explicitly dated zero for the previous year.
    from lectura_temporal import memo
    def load():
        verified=verified_zero_days(db,start,end,months)
        if not verified:return {}
        db_file=next((r[2] for r in db.execute('PRAGMA database_list') if r[1]=='main'),'')
        root=Path(db_file).resolve().parent.parent/'reportes crudos'
        result={}
        for day,filename in db.execute('SELECT fecha,evidencia FROM consultas_sin_datos WHERE fecha BETWEEN ? AND ?',(start,end)):
            try:
                d=date.fromisoformat(day)
                if d not in verified:continue
                previous=d.replace(year=d.year-1).isoformat()
                evidence=json.loads((root/filename).read_text(encoding='utf-8'))
                if evidence.get('base_inicio')==evidence.get('base_fin')==previous:
                    result[day]=previous
            except (OSError,ValueError,TypeError,AttributeError):continue
        return result
    return memo(db,('cero_base',start,end,frozenset(months) if months is not None else None),load)


def historical_zero_days(db,start,end,months=None):
    """Exact dates of a verified zero, direct or explicitly paired from the following year."""
    from lectura_temporal import memo
    def load():
        direct=verified_zero_days(db,start,end,months)
        first,last=date.fromisoformat(start),date.fromisoformat(end)
        inferred=set()
        if first.year<9999:
            # Search only subsequent years that can contain evidence for this interval.
            a=date(first.year+1,1,1)
            b=date(min(last.year+1,9999),12,31)
            for current,previous in paired_zero_dates(db,a.isoformat(),b.isoformat()).items():
                d=date.fromisoformat(previous)
                if first<=d<=last and (months is None or (d.year,d.month) in months):
                    inferred.add(d)
        return frozenset(direct),frozenset(inferred-direct)
    a,b=memo(db,('historical_zero',start,end,frozenset(months) if months is not None else None),load)
    return set(a),set(b)
