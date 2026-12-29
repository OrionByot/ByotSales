"""Tipos comerciales de Comparativo, por códigos y maestro por SKU."""
import json,re,unicodedata
from functools import lru_cache
from pathlib import Path

VERSION='comparativo_tipos_rt_20261218_v2'
PREFIXES={}
APPROVED={}
GENERIC={'PANTALON','PANTALONES'}
PENDING='TIPO DE PANTALÓN PENDIENTE'
TARGET={'PANTALON DRILL','JEAN','CAMISA MC','CAMISA ML','CASACAS'}
CANON={'CASACA':'CASACAS','PANTALON DRIL':'PANTALON DRILL','PANTALONES DRILL':'PANTALON DRILL'}
MALFORMED={'INV18','INV19','INV20','INV21','INV22','INV23','INV24','INV25','INV26',
           'SUR18','SUR19','SUR20','SUR21','SUR22','SUR23','SUR24','SUR25','SUR26','SIN CLASIFICAR','NO IDENTIFICADO'}

def norm(text):
    return ' '.join(''.join(c for c in unicodedata.normalize('NFKD',str(text or '')) if not unicodedata.combining(c)).upper().split())

@lru_cache(maxsize=1)
def master():
    return json.loads(Path(__file__).with_name('maestro_tipos_catalogo.json').read_text(encoding='utf8'))['productos']

def type_for(sku, current, style, description, model):
    line=norm(current); m=norm(model).split(' ')[0]
    source=master().get(sku)
    known=CANON.get(source[0],source[0]) if source else ''
    codes=set()
    for text in (sku,style,description,model):
        match=re.match(r'^\s*(RT[A-Z0-9]{2})(?=[A-Z0-9\s\-/]|$)',norm(text))
        if match and match[1] in PREFIXES:codes.add(PREFIXES[match[1]])
    if len(codes)==1:return next(iter(codes))
    if len(codes)>1:return current or (PENDING if known in GENERIC else None)
    m_master=source[1] if source else ''
    approved=APPROVED.get(m) or APPROVED.get(m_master)
    if approved:return approved
    if line and line not in GENERIC|{norm(PENDING),'CAMISAS'}:
        return CANON.get(line,current)
    if known in TARGET:return known
    text=norm(description)+' '+norm(style)
    pants=line in GENERIC|{norm(PENDING)} or known in GENERIC or bool(re.search(r'\bPANTALON(?:ES)?\b',text))
    if pants:
        jeans=bool(re.search(r'\b(?:JEANS?|DENIM)\b',text))
        drill=bool(re.search(r'\b(?:DRIL+|DR)\b',text))
        if jeans!=drill:return 'JEAN' if jeans else 'PANTALON DRILL'
        return PENDING
    return current

def official_model(sku,value):
    record=master().get(sku)
    if not record:return value
    m=norm(record[1]); old=norm(value)
    if m in MALFORMED or not re.fullmatch(r'(?=.*[A-Z])[A-Z0-9][A-Z0-9_-]{1,22}',m):return value
    if old==m:return m
    if not old or old in MALFORMED or old=='#N/A' or old.startswith(m+' '):return m
    return value

def sale_type(sku,category,model,description,product):
    line,style,name=product or (None,None,None)
    kind=type_for(sku,line,style,name or description,model)
    if kind in TARGET or kind==PENDING:return {'CASACAS':'CASACA'}.get(kind,kind)
    if norm(category) in GENERIC:return PENDING
    return category

def repair(db,once=False):
    if once and db.execute("select 1 from clasificacion_config where clave=?",(VERSION,)).fetchone():return 0,0
    models={}
    for sku,m in db.execute("select distinct sku,modelo from ventas where modelo is not null and modelo<>''"):
        if sku not in models:models[sku]=set()
        models[sku].add(m)
    catalog={r[0]:(r[1],r[2]) for r in db.execute('select sku,categoria,modelo from catalogo')}
    products={r[0]:(r[1],r[2],r[3]) for r in db.execute('select sku,linea,estilo,descripcion from productos')}
    line_updates={}
    for sku in products.keys()|models.keys():
        old,style,description=products.get(sku,(None,None,None))
        hints=models.get(sku,set())
        label=next(iter(hints)) if len(hints)==1 else ''
        manual=catalog.get(sku,('',''))[0]
        if norm(manual) in TARGET|{'CASACA','CASACAS'}:
            new=CANON.get(norm(manual),norm(manual))
        else:
            new=type_for(sku,old,style,description,label)
        if new and new!=old:line_updates[sku]=new
    sales_updates=[]
    for sku,description,category,model in db.execute('select distinct sku,descripcion,categoria,modelo from ventas'):
        old,style,name=products.get(sku,(None,None,None))
        manual_category,manual_model=catalog.get(sku,('',''))
        category2=manual_category or sale_type(sku,category,model,description,(line_updates.get(sku,old),style,name))
        if norm(category2) in GENERIC:category2=PENDING
        model2=manual_model or official_model(sku,model)
        if (category2,model2)!=(category,model):sales_updates.append((category2,model2,sku,description,category,model))
    db.executemany("insert into productos(sku,linea) values(?,?) on conflict(sku) do update set linea=excluded.linea",line_updates.items())
    db.executemany("""update ventas set categoria=?,modelo=? where sku=? and descripcion is ? and categoria is ? and modelo is ?""",sales_updates)
    if once:db.execute("insert or replace into clasificacion_config(clave,valor) values(?,?)",(VERSION,'1'))
    return len(line_updates),len(sales_updates)

def update_new_lines(db,clean):
    skus={r[0]:(r[1],r[3],r[4]) for r in clean}
    if not skus:return
    registered={r[0]:r[1:] for r in db.execute('select sku,linea,estilo,descripcion from productos') if r[0] in skus}
    updates=[]
    for sku,(desc,category,model) in skus.items():
        line,style,name=registered.get(sku,(None,None,None))
        if line and norm(line) not in GENERIC|{norm(PENDING),'CAMISAS'}:continue
        value=type_for(sku,line,style,name or desc,model)
        if value and value!=line:updates.append((sku,value))
    db.executemany("insert into productos(sku,linea) values(?,?) on conflict(sku) do update set linea=excluded.linea",updates)
