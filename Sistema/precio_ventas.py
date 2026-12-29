"""Precio ponderado comparable a Oechsle: SKU y tienda por rango."""
def precio_positivo(db, where, args, prefijo=''):
    if prefijo not in ('','base_'):
        raise ValueError('Prefijo no compatible')
    cent,units='v.'+prefijo+'centimos','v.'+prefijo+'unidades'
    sql=f"""WITH agrupado AS (
        SELECT SUM({cent}) importe, SUM({units}) unidades
        FROM ventas v LEFT JOIN productos p ON p.sku=v.sku
        WHERE {where} GROUP BY v.sku,v.tienda
    ) SELECT COALESCE(SUM(importe),0),COALESCE(SUM(unidades),0)
    FROM agrupado WHERE importe>0 AND unidades>0"""
    centimos,unidades=db.execute(sql,args).fetchone()
    return (centimos/100/unidades if unidades else None, centimos/100, unidades)


def precios_positivos(db,where,args):
    """Current and base in one exact SKU/store grouping pass."""
    row=db.execute(f"""WITH g AS (
        SELECT SUM(v.centimos) c,SUM(v.unidades) u,SUM(v.base_centimos) bc,SUM(v.base_unidades) bu
        FROM ventas v LEFT JOIN productos p ON p.sku=v.sku WHERE {where} GROUP BY v.sku,v.tienda
    ) SELECT COALESCE(SUM(CASE WHEN c>0 AND u>0 THEN c END),0),
             COALESCE(SUM(CASE WHEN c>0 AND u>0 THEN u END),0),
             COALESCE(SUM(CASE WHEN bc>0 AND bu>0 THEN bc END),0),
             COALESCE(SUM(CASE WHEN bc>0 AND bu>0 THEN bu END),0) FROM g""",args).fetchone()
    c,u,bc,bu=row
    return (c/100/u if u else None,c/100,u),(bc/100/bu if bu else None,bc/100,bu)

def totales_y_precios(db, where, args):
    """One pass through SKU/store groups, preserving net and positive-price measures."""
    values=db.execute(f"""WITH grupos AS (
        SELECT SUM(v.unidades) u,SUM(v.centimos) c,
               SUM(v.base_unidades) bu,SUM(v.base_centimos) bc
        FROM ventas v LEFT JOIN productos p ON p.sku=v.sku
        WHERE {where} GROUP BY v.sku,v.tienda
    )
    SELECT COALESCE(SUM(u),0),COALESCE(SUM(c),0),COALESCE(SUM(bu),0),COALESCE(SUM(bc),0),
           SUM(CASE WHEN c>0 AND u>0 THEN c END),SUM(CASE WHEN c>0 AND u>0 THEN u END),
           SUM(CASE WHEN bc>0 AND bu>0 THEN bc END),SUM(CASE WHEN bc>0 AND bu>0 THEN bu END)
    FROM grupos""",args).fetchone()
    u,c,bu,bc,pc,pu,pbc,pbu=values
    return (u,c,bu,bc), (pc/100/pu if pu else None), (pbc/100/pbu if pbu else None)
