"""Diccionario editable. Los importes y descripciones originales no se modifican."""
import json,re,unicodedata,hashlib
from pathlib import Path
from datetime import datetime

FIELDS=('categoria','modelo','talla','color')
MODES=('Palabra/frase','Prefijo de palabra','Descripción exacta')

def norm(text):return ' '.join(''.join(c for c in unicodedata.normalize('NFKD',str(text or '')) if not unicodedata.combining(c)).upper().split())

def pending_polo(field,value):
    return field=='categoria' and norm(value) in ('POLO','POLOS')

def missing_field(field,value):
    return not norm(value) or norm(value)=='SIN CLASIFICAR' or pending_polo(field,value) or (field=='categoria' and norm(value)=='TIPO DE PANTALON PENDIENTE')


def validate_rule(rule):
    if rule.get('campo') not in FIELDS:raise ValueError('Elige categoría, modelo, talla o color.')
    if rule.get('modo','Palabra/frase') not in MODES:raise ValueError('Tipo de coincidencia no válido.')
    pattern=norm(rule.get('patron',''));value=str(rule.get('valor','')).strip()
    if not pattern or not value:raise ValueError('Completa el patrón y su significado.')
    if len(pattern)>250 or len(value)>120:raise ValueError('El patrón o el significado es demasiado largo.')
    if rule.get('modo')=='Prefijo de palabra' and (' ' in pattern or not pattern.rstrip('*') or '*' in pattern.rstrip('*')):raise ValueError('Usa un solo comienzo de palabra, por ejemplo BLANC o NEGRO*.')
    try:priority=int(rule.get('prioridad',100))
    except (ValueError,TypeError):raise ValueError('La prioridad debe ser un número entero.')
    if not 0<=priority<=1000:raise ValueError('La prioridad debe estar entre 0 y 1000.')
    return dict(rule,patron=pattern,valor=value,modo=rule.get('modo','Palabra/frase'),prioridad=priority,activo=int(bool(rule.get('activo',True))))

def matches(description,pattern,mode='Palabra/frase'):
    text=norm(description);pattern=norm(pattern)
    if mode=='Descripción exacta':return text==pattern
    if mode=='Prefijo de palabra':return any(t.startswith(pattern.rstrip('*')) for t in text.split())
    return bool(re.search(r'(?<!\w)'+re.escape(pattern)+r'(?!\w)',text))

def migrate(db):
    db.executescript('''CREATE TABLE IF NOT EXISTS reglas_clasificacion(id TEXT PRIMARY KEY,campo TEXT NOT NULL,patron TEXT NOT NULL,valor TEXT NOT NULL,modo TEXT NOT NULL,prioridad INTEGER NOT NULL DEFAULT 100,activo INTEGER NOT NULL DEFAULT 1,origen TEXT NOT NULL DEFAULT 'Usuario',nota TEXT NOT NULL DEFAULT '');
    CREATE TABLE IF NOT EXISTS clasificacion_origen(sku TEXT NOT NULL,descripcion TEXT NOT NULL,detalle TEXT NOT NULL,revision TEXT NOT NULL,PRIMARY KEY(sku,descripcion));
    CREATE TABLE IF NOT EXISTS clasificacion_config(clave TEXT PRIMARY KEY,valor TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS clasificacion_cambios(id INTEGER PRIMARY KEY,fecha TEXT NOT NULL,accion TEXT NOT NULL,anterior TEXT NOT NULL,deshecho INTEGER NOT NULL DEFAULT 0);''')
    seed=Path(__file__).with_name('diccionario_inicial.json')
    if seed.exists() and not db.execute("SELECT 1 FROM clasificacion_config WHERE clave='diccionario_inicial_v1'").fetchone():
        entries=json.loads(seed.read_text(encoding='utf-8'))['reglas']
        if db.execute('SELECT 1 FROM ventas LIMIT 1').fetchone():
            import sqlite3
            filename=db.execute('PRAGMA database_list').fetchone()[2]
            if filename:
                backup=Path(filename).parent/'copias'/'antes_diccionario_2_0.sqlite';backup.parent.mkdir(exist_ok=True)
                if not backup.exists():
                    with sqlite3.connect(backup) as destination:db.backup(destination)
        with db:
            for raw in entries:
                r=validate_rule(raw)
                db.execute('INSERT OR IGNORE INTO reglas_clasificacion VALUES(?,?,?,?,?,?,?,?,?)',tuple(r[k] for k in ('id','campo','patron','valor','modo','prioridad','activo','origen','nota')))
            db.execute("INSERT INTO clasificacion_config VALUES('diccionario_inicial_v1','1')")
            if entries:reclassify(db)

class Classifier:
    def __init__(self,db):
        self.catalog={r['sku']:dict(r) for r in db.execute('SELECT * FROM catalogo')}
        self.rules=[dict(r) for r in db.execute('SELECT * FROM reglas_clasificacion WHERE activo=1')]
        for r in self.rules:r['_pattern']=re.compile(r'(?<!\w)'+re.escape(r['patron'])+r'(?!\w)') if r['modo']=='Palabra/frase' else None
        self.rules_by_field={field:[r for r in self.rules if r['campo']==field] for field in FIELDS}
        self.cache={};self.details={}
        self.product_types={r[0]:tuple(r)[1:] for r in db.execute('SELECT sku,linea,estilo,descripcion FROM productos')}
    def resolve(self,sku,description):
        from app import classify
        sku=str(sku);key=(sku,description)
        if key in self.cache:return self.cache[key]
        values=list(classify(description)[:4]);sources={f:'Inferencia' for f in FIELDS};text=norm(description);conflicts=[]
        for i,field in enumerate(FIELDS):
            candidates=[r for r in self.rules_by_field[field] if (bool(r['_pattern'].search(text)) if r['_pattern'] else matches(text,r['patron'],r['modo']))]
            if candidates:
                score=max((r['prioridad'],len(r['patron'])) for r in candidates);best=[r for r in candidates if (r['prioridad'],len(r['patron']))==score]
                if len({r['valor'] for r in best})==1:values[i]=best[0]['valor'];sources[field]='Regla: '+best[0]['id']
                else:sources[field]='Conflicto de reglas';conflicts.append(field)
            override=(self.catalog.get(sku) or {}).get(field)
            if override:values[i]=override;sources[field]='Corrección por SKU';conflicts=[f for f in conflicts if f!=field]
        from tipos_catalogo import sale_type,official_model,GENERIC,norm as normalized_type
        raw=self.catalog.get(sku) or {}
        if not raw.get('categoria') or normalized_type(raw['categoria']) in GENERIC:
            typed=sale_type(sku,values[0],values[1],description,self.product_types.get(sku))
            if typed!=values[0]:
                values[0]=typed;sources['categoria']='Maestro de productos y tipos RT'
        if not raw.get('modelo'):
            identified=official_model(sku,values[1])
            if identified!=values[1]:
                values[1]=identified;sources['modelo']='Maestro de productos por SKU'
        missing=[f for f,v in zip(FIELDS,values) if missing_field(f,v)]
        verified=not missing and not conflicts and all(sources[f]!='Inferencia' for f in FIELDS)
        revision='Catálogo revisado' if verified else 'Conflicto de reglas' if conflicts else 'Sin clasificar: '+', '.join(missing) if missing else 'Reglas aplicadas; revisar inferencias' if any(v.startswith('Regla:') for v in sources.values()) else 'Revisar clasificación'
        self.details[key]=(json.dumps(sources,ensure_ascii=False),revision);self.cache[key]=tuple(values)+(revision,);return self.cache[key]
    def persist(self,db):
        db.executemany('INSERT OR REPLACE INTO clasificacion_origen VALUES(?,?,?,?)',[(sku,desc,source,review) for (sku,desc),(source,review) in self.details.items()])

def reclassify(db,skus=None):
    engine=Classifier(db);changed=0
    if skus is None:rows=db.execute('SELECT DISTINCT sku,descripcion FROM ventas').fetchall()
    else:
        keys=sorted(set(skus));rows=[]
        for start in range(0,len(keys),500):
            batch=keys[start:start+500]
            rows.extend(db.execute('SELECT DISTINCT sku,descripcion FROM ventas WHERE sku IN ('+','.join('?' for _ in batch)+')',batch).fetchall())
    for r in rows:
        values=engine.resolve(r['sku'],r['descripcion'])
        # Older versions can contain inconsistent fields in other matching rows.
        updated=db.execute('UPDATE ventas SET categoria=?,modelo=?,talla=?,color=?,revision=? WHERE sku=? AND descripcion IS ? AND (categoria IS NOT ? OR modelo IS NOT ? OR talla IS NOT ? OR color IS NOT ? OR revision IS NOT ?)',(*values,r['sku'],r['descripcion'],*values))
        if updated.rowcount:changed+=1
    engine.persist(db);return changed

def snapshot(db,action):
    before={'reglas':[dict(r) for r in db.execute('SELECT * FROM reglas_clasificacion')],'catalogo':[dict(r) for r in db.execute('SELECT * FROM catalogo')]}
    db.execute('INSERT INTO clasificacion_cambios(fecha,accion,anterior) VALUES(?,?,?)',(datetime.now().isoformat(timespec='seconds'),action,json.dumps(before,ensure_ascii=False)))

def save_overrides(db,rows):
    clean=[]
    for raw in rows:
        sku=str(raw.get('sku','')).strip()
        if not sku:raise ValueError('Falta el SKU del producto.')
        values=[str(raw.get(f,'') or '').strip() for f in FIELDS]
        if any(len(v)>120 for v in values):raise ValueError('Los nombres deben tener como máximo 120 caracteres.')
        clean.append((sku,*values))
    with db:
        snapshot(db,'Corrección de productos')
        db.executemany('INSERT OR REPLACE INTO catalogo(sku,categoria,modelo,talla,color) VALUES(?,?,?,?,?)',clean)
        return reclassify(db,skus=[r[0] for r in clean])

def import_reviewed_csv(db,rows):
    """Apply only edited cells; unchanged exported classifications stay inferred."""
    seen=set();changes=[]
    def clean(value):return '' if value in (None,'','Sin clasificar') else str(value).strip()
    for incoming in rows:
        sku=str(incoming.get('sku','')).strip()
        if not sku:raise ValueError('Falta el SKU del producto.')
        if sku in seen:raise ValueError('El CSV contiene un SKU repetido: '+sku)
        seen.add(sku)
        source=db.execute("""SELECT v.categoria,v.modelo,v.talla,v.color FROM ventas v JOIN reports r ON r.id=v.report_id
                             WHERE v.sku=? ORDER BY r.activo DESC,v.report_id DESC,v.descripcion LIMIT 1""",(sku,)).fetchone()
        existing=db.execute('SELECT * FROM catalogo WHERE sku=?',(sku,)).fetchone()
        result={'sku':sku};edited=False
        for f in FIELDS:
            value=clean(incoming.get(f));old=clean(source[f]) if source else clean(existing[f]) if existing else ''
            # The CSV writer escapes formula-like values for Excel.
            if value.startswith("'") and value[1:]==old:value=old
            changed=value!=old
            result[f]=value if changed else clean(existing[f]) if existing else ''
            edited|=changed
        if edited:changes.append(result)
    return save_overrides(db,changes) if changes else 0


def save_rule(db,raw):
    import uuid
    r=validate_rule(raw);r.setdefault('id',uuid.uuid4().hex);r.setdefault('origen','Usuario');r.setdefault('nota','')
    with db:
        snapshot(db,'Guardar regla')
        db.execute('INSERT OR REPLACE INTO reglas_clasificacion VALUES(?,?,?,?,?,?,?,?,?)',tuple(r[k] for k in ('id','campo','patron','valor','modo','prioridad','activo','origen','nota')))
        return reclassify(db)

def undo(db):
    row=db.execute('SELECT * FROM clasificacion_cambios WHERE deshecho=0 ORDER BY id DESC LIMIT 1').fetchone()
    if not row:raise ValueError('No hay cambios de clasificación para deshacer.')
    before=json.loads(row['anterior'])
    with db:
        db.execute('DELETE FROM reglas_clasificacion');db.execute('DELETE FROM catalogo')
        db.executemany('INSERT INTO reglas_clasificacion VALUES(?,?,?,?,?,?,?,?,?)',[tuple(r[k] for k in ('id','campo','patron','valor','modo','prioridad','activo','origen','nota')) for r in before['reglas']])
        db.executemany('INSERT INTO catalogo VALUES(?,?,?,?,?)',[tuple(r[k] for k in ('sku','categoria','modelo','talla','color')) for r in before['catalogo']])
        db.execute('UPDATE clasificacion_cambios SET deshecho=1 WHERE id=?',(row['id'],));return reclassify(db)

def preview(db,rule,limit=30):
    r=validate_rule(rule);candidates=db.execute("SELECT sku,descripcion FROM ventas UNION SELECT sku,descripcion FROM productos WHERE descripcion IS NOT NULL").fetchall();found=[];count=0
    for item in candidates:
        if matches(item['descripcion'],r['patron'],r['modo']):
            count+=1
            if len(found)<limit:found.append(dict(item))
    return count,found
