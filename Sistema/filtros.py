"""Una o varias opciones por dimensión; dimensiones distintas se intersectan."""
def filter_values(value):
    if value is None or value=='Todas':return []
    values=value if isinstance(value,(list,tuple,set)) else [value]
    return sorted({str(v) for v in values if v is not None and str(v) not in ('','Todas')})

DIMENSION_EXPRESSIONS={
    'linea':"CASE WHEN UPPER(TRIM(COALESCE(NULLIF(NULLIF(TRIM(v.categoria),''),'Sin clasificar'),NULLIF(TRIM(p.linea),''),'Sin ficha'))) IN ('POLO','POLOS') THEN 'Sin clasificar' ELSE COALESCE(NULLIF(NULLIF(TRIM(v.categoria),''),'Sin clasificar'),NULLIF(TRIM(p.linea),''),'Sin ficha') END",
    'modelo':"COALESCE(NULLIF(v.modelo,''),'Sin clasificar')",
    'color':"COALESCE(NULLIF(v.color,''),'Sin clasificar')",
    'talla':"COALESCE(NULLIF(v.talla,''),'Sin clasificar')",
    'familia':"COALESCE(NULLIF(p.estilo,''),NULLIF(v.modelo,''),'Sin clasificar')",
}
def dimension_expr(col):
    return DIMENSION_EXPRESSIONS.get(col,('p.' if col in ('temporada','sku_padre') else 'v.')+col)

# A chart shows alternatives within its own dimension, respecting every other filter.
CHART_LEVEL={'tienda':0,'linea':1,'modelo':2,'familia':3,'color':4,'talla':4}

def chart_scopes(filters,keys):
    active={k:v for k,v in filters.items() if filter_values(v)}
    scopes={}
    for key in keys:
        scope={k:v for k,v in active.items() if k!=key}
        if scope!=active:
            signature=tuple(sorted(scope))
            scopes.setdefault(signature,(scope,set()))[1].add(key)
    return list(scopes.values())

def sql_filters(filters,args):
    clause=''
    for col,value in (filters or {}).items():
        if col not in ('tienda','categoria','modelo','talla','color','linea','temporada','sku_padre','familia'):raise ValueError('Filtro no permitido')
        values=filter_values(value)
        if values:
            clause+=' AND '+dimension_expr(col)+' IN ('+','.join('?' for _ in values)+')';args.extend(values)
    return clause

# Labels describe the data in the card, not the selection inside its own dimension.
FILTER_LABELS = {
    'tienda':'Tienda', 'linea':'Línea', 'modelo':'Modelo', 'color':'Color',
    'talla':'Talla', 'temporada':'Temporada', 'sku_padre':'Familia de producto',
    'familia':'Familia de estilo', 'categoria':'Categoría',
}

def card_filter_context(filters, dimension=None):
    """Ordered (dimension label, values) for constraints applied to this card."""
    return [(label, values) for key,label in FILTER_LABELS.items()
            if key != dimension and (values := filter_values((filters or {}).get(key)))]

def context_caption(context):
    return ' · '.join(' / '.join(values) for _,values in context)

def context_detail(context):
    return '\n'.join(label+': '+', '.join(values) for label,values in context)
