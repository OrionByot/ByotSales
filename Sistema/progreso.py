"""Avance por consultas terminadas; validar no equivale a descargar."""
def progress_values(summary,finished=False,interrupted=False):
    summary=summary or {}
    days=set(summary.get('esperados',()))
    months=set(summary.get('meses_esperados',()))
    expected={(d,d) for d in days}|months
    valid_tasks=({(d,d) for d in summary.get('validados',())}|set(summary.get('meses_validados',())))&expected
    no_data=({(d,d) for d in summary.get('sin_datos',())}|set(summary.get('meses_sin_datos',())))&expected-valid_tasks
    errors=set(summary.get('errores',()))&expected-valid_tasks-no_data
    valid=len(valid_tasks);unavailable=len(no_data)
    total=len(expected);done=len(valid_tasks|no_data|errors)
    pct=100*done/total if total else 0
    label=f'{done}/{total} consultas · {pct:.0f}% · {valid} validadas'
    if unavailable:label+=f' · {unavailable} sin datos'
    if errors:label+=f' · {len(errors)} con error'
    if interrupted:label+=' · Interrumpido'
    elif finished and done<total:label+=' · Pendientes'
    return pct,label
