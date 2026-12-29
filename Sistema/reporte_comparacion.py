"""Copia interactiva de los dos rangos aplicados al panel, sin red."""
from informe_interactivo import pack_payload
from pathlib import Path

def write_comparison(path,panel,filters,layout='escritorio',brand='ByotSales',palette=None,source_excel=False):
    if layout not in ('escritorio','movil','adaptable'):raise ValueError('Formato desconocido')
    data={'ranges':panel['data']['ranges'],'kpis':panel['kpis'],'rows':panel['results'],'ranks':panel['rankings'],'note':panel['note'],'filters':filters,'layout':layout,'brand':brand,'source_excel':source_excel,'palette':palette or {}}
    if data['kpis'].get('precio_con_igv'):
        data['note']+=' Precio promedio con IGV simulado; ventas y participación sin cambios.'
    encoding,payload=pack_payload(data)
    template=Path(__file__).with_name('plantilla_comparacion.html').read_text(encoding='utf-8')
    decoder=Path(__file__).with_name('report_unpack.js').read_text(encoding='utf-8')
    Path(path).write_text(template.replace('/*RTMODA_UNPACK*/',decoder).replace('/*RTMODA_ENCODING*/',encoding).replace('__COMPARACION_DATA__',payload),encoding='utf-8')
