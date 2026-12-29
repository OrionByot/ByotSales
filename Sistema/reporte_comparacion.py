"""Copia interactiva de los dos rangos aplicados al panel, sin red."""
import json
from pathlib import Path

def write_comparison(path,panel,filters,layout='escritorio',brand='ByotSales',palette=None,source_excel=False):
    if layout not in ('escritorio','movil','adaptable'):raise ValueError('Formato desconocido')
    data={'ranges':panel['data']['ranges'],'kpis':panel['kpis'],'rows':panel['results'],'ranks':panel['rankings'],'note':panel['note'],'filters':filters,'layout':layout,'brand':brand,'source_excel':source_excel,'palette':palette or {}}
    if data['kpis'].get('precio_con_igv'):
        data['note']+=' Precio promedio con IGV simulado; ventas y participación sin cambios.'
    payload=json.dumps(data,ensure_ascii=False,allow_nan=False,separators=(',',':')).replace('<','\\u003c').replace('>','\\u003e').replace('&','\\u0026')
    template=Path(__file__).with_name('plantilla_comparacion.html').read_text(encoding='utf-8')
    Path(path).write_text(template.replace('__COMPARACION_DATA__',payload),encoding='utf-8')
