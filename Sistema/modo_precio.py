"""Display either reconciled net totals or the positive-price reference."""
MODES={'neto':'Cálculo anterior (neto)','sin_ceros':'Cálculo nuevo (sin ceros)'}

def ratio(amount,units):
    return amount/units if amount is not None and units is not None and units>0 else None

def share(amount):
    from participacion import split_cents
    return None if amount is None else split_cents(round(amount*100))[0]/100

IGV_FACTOR=1.18

def _with_igv(row):
    # Simulación: el promedio original se toma como base sin IGV.
    return igv_view(row,True)

def igv_view(row,enabled):
    if bool(row.get('precio_con_igv'))==enabled:return row
    keys=('precio_medio','precio_base')
    if enabled:
        original={key:row.get(key) for key in keys}
        changes={key:value*IGV_FACTOR if value is not None else None for key,value in original.items()}
        return dict(row,precio_con_igv=True,_precio_original=original,**changes)
    result=dict(row,**row['_precio_original'])
    del result['_precio_original']
    del result['precio_con_igv']
    return result

def apply_kpis(k,mode,con_igv=False):
    result=dict(k,modo_precio=mode)
    if mode=='neto':
        sales,units=k.get('ventas'),k.get('unidades')
        bs,bu=k.get('ventas_base'),k.get('unidades_base')
        amount=k.get('participacion_importe')
        result.update(precio_medio=ratio(sales,units),precio_base=ratio(bs,bu),
                      precio_importe=sales,precio_unidades=units,precio_base_importe=bs,precio_base_unidades=bu,
                      participacion_por_unidad=ratio(amount,units),participacion_por_unidad_base=ratio(share(bs),bu))
    return _with_igv(result) if con_igv else result

def apply_series(rows,mode,con_igv=False):
    if mode=='neto':
        rows=[dict(r,precio_medio=ratio(r.get('soles'),r.get('unidades')),precio_base=ratio(r.get('base_soles'),r.get('base_unidades'))) for r in rows]
    return [_with_igv(r) for r in rows] if con_igv else rows

def apply_rankings(groups,mode,con_igv=False):
    if mode=='neto':
        groups={g:[dict(r,precio_medio=ratio(r.get('total'),r.get('unidades')),
                   precio_base=ratio(r.get('base'),r.get('base_unidades')) if r.get('comparable') else None) for r in rows] for g,rows in groups.items()}
    return {g:[_with_igv(r) for r in rows] for g,rows in groups.items()} if con_igv else groups

def apply_periods(data,mode):
    if mode!='neto':return data
    result=dict(data)
    for key in ('current','base'):
        f=data[key]
        result[key]=dict(f,price=ratio(f['sales'],f['units']),income=ratio(f['share'],f['units']))
    return result
