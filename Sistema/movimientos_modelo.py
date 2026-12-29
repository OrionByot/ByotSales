"""Detalle de Oechsle por periodo reportado, tienda y variante; no son tickets."""
from filtros import sql_filters
import hashlib,json

COLUMNS=(
    ('fecha','Fecha / rango actual',108),('fecha_base','Fecha / rango base',108),
    ('tienda','Tienda',132),('sku','SKU',116),('color','Color',75),('talla','Talla',48),
    ('unidades','Unid. actual',77),('venta','Importe actual S/',96),('precio','S/ por unid. actual',104),
    ('unidades_base','Unid. base',77),('venta_base','Importe base S/',96),('precio_base','S/ por unid. base',104),
    ('variacion','Var. precio %',85),
)

def price_change(now,prior):
    return (now/prior-1)*100 if now is not None and prior is not None and prior>0 else None

def movement_rows(db,buckets,grain,scope,months,comparable):
    from app import selected_reports
    selected=sorted({r['id'] for b in buckets for r in selected_reports(db,b['inicio'],b['fin'],grain,months)[0]})
    if not selected:return []
    args=list(selected)
    where='v.report_id IN ('+','.join('?' for _ in selected)+')'+sql_filters(scope,args)
    if comparable:
        where+=' AND (v.centimos!=0 OR v.unidades!=0 OR v.base_centimos!=0 OR v.base_unidades!=0)'
    else:
        where+=' AND (v.centimos!=0 OR v.unidades!=0)'
    rows=db.execute("""SELECT r.inicio,r.fin,r.base_inicio,r.base_fin,v.tienda,v.sku,v.color,v.talla,
        v.unidades,v.centimos,v.base_unidades,v.base_centimos
        FROM ventas v JOIN reports r ON r.id=v.report_id
        LEFT JOIN productos p ON p.sku=v.sku WHERE """+where+
        ' ORDER BY r.inicio DESC,r.fin DESC,v.tienda COLLATE NOCASE,v.sku',args)
    result=[]
    def fecha(a,b):return a if a==b or not b else f'{a} a {b}'
    for a,b,c,d,shop,sku,color,size,n,m,bn,bm in rows:
        p=m/100/n if n and n>0 and m and m>0 else None
        q=bm/100/bn if comparable and bn and bn>0 and bm and bm>0 else None
        result.append(dict(fecha=fecha(a,b),fecha_base=fecha(c,d) if comparable else None,
            tienda=shop,sku=sku,color=color,talla=size,unidades=n,venta=m/100 if m is not None else None,precio=p,
            unidades_base=bn if comparable else None,venta_base=bm/100 if comparable and bm is not None else None,
            precio_base=q,variacion=price_change(p,q)))
    return result

def filter_rows(rows,query):
    parts=query.casefold().split()
    if not parts:return rows
    fields=('fecha','fecha_base','tienda','sku','color','talla')
    result=[]
    for r in rows:
        text=' '.join(str(r.get(k) or '') for k in fields).casefold()
        if all(t in text for t in parts):result.append(r)
    return result

def format_cell(key,value):
    if value is None:return '—'
    if key in ('unidades','unidades_base'):return f'{value:,.0f}' if float(value).is_integer() else f'{value:,.2f}'
    if key=='variacion':return f'{value:+.2f}%'
    if key in ('venta','venta_base','precio','precio_base'):return f'{value:,.2f}'
    return str(value)


def csv_cell(value):
    """Neutralize only untrusted text; numeric negative values stay numeric in Excel."""
    if isinstance(value,str) and (value.lstrip().startswith(('=','+','-','@')) or value.startswith(('\t','\r','\n'))):return "'"+value
    if isinstance(value,float):return str(value).replace('.',',')
    return value


def movement_id(row):
    """A stable identity for preserving selections across search or data refreshes."""
    key=[row.get(k) for k in ('fecha','fecha_base','tienda','sku')]
    return 'm'+hashlib.sha1(json.dumps(key,ensure_ascii=False,separators=(',',':')).encode('utf8')).hexdigest()
