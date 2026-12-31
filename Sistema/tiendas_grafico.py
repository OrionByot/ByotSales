"""Métricas del gráfico de tiendas, sin modificar los importes del reporte."""
from decimal import Decimal, ROUND_HALF_UP

MODES={
    'Participación · Soles':(False,False),
    'Participación · Unidades':(False,True),
    'Variación · Soles':(True,False),
    'Variación · Unidades':(True,True),
}

def variation_sort_key(row):
    """Negative, zero, positive, unknown; ties resolved by store name."""
    value=row.get("store_value")
    return value is None, value if value is not None else 0, str(row["etiqueta"])

def measures(rows,mode):
    delta,units=MODES[mode]
    field,base=('unidades','base_unidades') if units else ('total','base')
    scale=Decimal('0.000001' if units else '0.01')
    quant=lambda value:Decimal(str(value)).quantize(scale,rounding=ROUND_HALF_UP)
    usable=[dict(row,store_amount=quant(row[field])) for row in rows
            if row.get('current_known',True) and row.get(field) is not None]
    if delta:
        result=[]
        for row in usable:
            if not row.get('comparable') or not row.get('base_known',True) or row.get(base) is None:continue
            value=row['store_amount']-quant(row[base])
            result.append(dict(row,store_value=value,store_delta=value,store_share=None))
        return sorted(result,key=variation_sort_key)
    total=sum((r['store_amount'] for r in usable),Decimal(0))
    for row in usable:
        share=row['store_amount']/total if total>0 else None
        row.update(store_value=row['store_amount'],store_delta=None,store_share=share)
    return sorted(usable,key=lambda r:(-r['store_amount'],str(r['etiqueta'])))
