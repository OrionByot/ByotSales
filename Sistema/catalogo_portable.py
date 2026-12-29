"""Formato portable de catálogo: exclusivamente fichas y diccionario local."""
from pathlib import Path
import json,sqlite3,hashlib,math
from datetime import datetime
from contextlib import closing
FORMAT='byotsales.catalogo';VERSION=1;MAX_BYTES=50*1024*1024;MAX_ROWS=200000
PRODUCTS=('sku','descripcion','marca','estado','categoria_oficial','sku_padre','linea','estilo','temporada','precio_centimos','costo_centimos')
CATALOG=('sku','categoria','modelo','talla','color')
RULES=('id','campo','patron','valor','modo','prioridad','activo')
TYPES=('sku','categoria','modelo')
SCHEMAS={'productos':PRODUCTS,'catalogo':CATALOG,'reglas':RULES,'tipos':TYPES}
TABLES={'productos':'productos','catalogo':'catalogo','reglas':'reglas_clasificacion'}
def _text(value,length=4000,required=False):
 if value is None and not required:return ''
 if not isinstance(value,str) or len(value)>length or '\0' in value or (required and not value.strip()):raise ValueError('Campo de texto inválido.')
 return value.strip()
def validate(payload):
 if not isinstance(payload,dict) or set(payload)!={'formato','version','datos'} or payload['formato']!=FORMAT or payload['version']!=VERSION:raise ValueError('Respaldo ByotSales incompatible.')
 data=payload['datos']
 if not isinstance(data,dict) or set(data)!=set(SCHEMAS):raise ValueError('El respaldo tiene campos/tablas inesperados.')
 from clasificacion import validate_rule
 normalized={}
 for name,fields in SCHEMAS.items():
  rows=data[name]
  if not isinstance(rows,list) or len(rows)>MAX_ROWS:raise ValueError('Demasiadas filas de '+name)
  clean=[];keys=set()
  for row in rows:
   if not isinstance(row,list) or len(row)!=len(fields):raise ValueError('Fila inválida en '+name)
   vals=[]
   for field,value in zip(fields,row):
    if field in ('precio_centimos','costo_centimos'):
     if value is not None and (type(value)!=int or abs(value)>10**12):raise ValueError('Importe de ficha inválido.')
     vals.append(value)
    elif field in ('prioridad','activo'):
     if type(value)!=int or (field=='activo' and value not in (0,1)) or (field=='prioridad' and not 0<=value<=1000):raise ValueError('Estado o prioridad de regla inválidos.')
     vals.append(value)
    else:vals.append(_text(value,4000 if field=='descripcion' else 250,field in ('sku','id','campo','patron','valor','modo')))
   if vals[0] in keys:raise ValueError('Código repetido en '+name)
   keys.add(vals[0])
   if name=='reglas':validate_rule(dict(zip(fields,vals)))
   clean.append(vals)
  normalized[name]=clean
 return {'formato':FORMAT,'version':VERSION,'datos':normalized}
def read_backup(path):
 path=Path(path)
 if not path.is_file() or not 0<path.stat().st_size<=MAX_BYTES:raise ValueError('Selecciona un respaldo de catálogo válido de hasta 50 MB.')
 if path.suffix.lower()=='.xlsx':
  from catalogo_xlsx import read_xlsx
  from zipfile import BadZipFile
  try:return read_xlsx(path)
  except (BadZipFile,KeyError,TypeError,OverflowError,RecursionError) as e:raise ValueError('No se pudo leer el Excel de catálogo.') from e
 def no_duplicates(pairs):
  out={}
  for key,value in pairs:
   if key in out:raise ValueError('Clave duplicada en el respaldo.')
   out[key]=value
  return out
 try:return validate(json.loads(path.read_text(encoding='utf-8-sig'),object_pairs_hook=no_duplicates))
 except (UnicodeError,json.JSONDecodeError,RecursionError) as e:raise ValueError('No se pudo leer el respaldo JSON.') from e
def export_data(db,types=None):
 data={}
 for name,table in TABLES.items():
  fields=SCHEMAS[name]
  data[name]=[list(r) for r in db.execute('SELECT '+','.join(fields)+' FROM '+table+' ORDER BY '+fields[0])]
 data['tipos']=[list(r) for r in (types or ())]
 return validate({'formato':FORMAT,'version':VERSION,'datos':data})
def write_backup(path,payload):
 payload=validate(payload);target=Path(path)
 if target.suffix.lower()=='.xlsx':
  from catalogo_xlsx import write_xlsx
  return write_xlsx(target,payload)
 content=json.dumps(payload,ensure_ascii=False,separators=(',',':')).encode('utf8')
 if len(content)>MAX_BYTES:raise ValueError('El respaldo excede el límite de 50 MB.')
 tmp=target.with_name(target.name+'.tmp')
 try:tmp.write_bytes(content);tmp.replace(target)
 finally:
  if tmp.exists():tmp.unlink()
def counts(payload):return {k:len(v) for k,v in payload['datos'].items()}
def fingerprint(db):
 h=hashlib.sha256()
 for r in db.execute('SELECT * FROM reports ORDER BY id'):h.update(repr(tuple(r)).encode())
 for r in db.execute('SELECT report_id,sku,descripcion,tienda,unidades,base_unidades,centimos,base_centimos FROM ventas ORDER BY report_id,sku,tienda'):h.update(repr(tuple(r)).encode())
 return h.hexdigest()
def import_data(db,payload,reclassificar=True):
 from clasificacion import reclassify,snapshot
 payload=validate(payload);data=payload['datos'];before=fingerprint(db)
 db.execute('BEGIN IMMEDIATE')
 try:
  snapshot(db,'Importar respaldo de catálogo')
  fields=PRODUCTS[1:]
  changes=[]
  for field in fields:
   changes.append(field+"=CASE WHEN productos.fuente IS NULL OR productos.fuente='' THEN COALESCE(NULLIF(excluded."+field+",''),productos."+field+") ELSE COALESCE(NULLIF(productos."+field+",''),excluded."+field+") END")
  changes.append("fuente=COALESCE(NULLIF(productos.fuente,''),'Respaldo de catálogo')")
  db.executemany('INSERT INTO productos('+','.join(PRODUCTS)+',fuente) VALUES('+','.join('?' for _ in PRODUCTS)+",'Respaldo de catálogo') ON CONFLICT(sku) DO UPDATE SET "+','.join(changes),data['productos'])
  db.executemany("INSERT OR IGNORE INTO reglas_clasificacion(id,campo,patron,valor,modo,prioridad,activo,origen,nota) VALUES(?,?,?,?,?,?,?,'Respaldo de catálogo','')",data['reglas'])
  db.executemany('INSERT OR IGNORE INTO catalogo(sku,categoria,modelo,talla,color) VALUES(?,?,?,?,?)',data['catalogo'])
  db.executemany("""INSERT INTO catalogo(sku,categoria,modelo,talla,color) VALUES(?,?,?,'','')
    ON CONFLICT(sku) DO UPDATE SET categoria=COALESCE(NULLIF(catalogo.categoria,''),excluded.categoria),modelo=COALESCE(NULLIF(catalogo.modelo,''),excluded.modelo)""",data['tipos'])
  changed=reclassify(db) if reclassificar else 0
  if fingerprint(db)!=before or db.execute('PRAGMA quick_check').fetchone()[0]!='ok':raise RuntimeError('La comprobación de integridad falló; se canceló el cambio.')
  result=counts(payload);result['clasificaciones_actualizadas']=changed
  db.execute('INSERT INTO auditoria(evento,fecha,archivo,detalle) VALUES(?,?,?,?)',('Respaldo de catálogo importado',datetime.now().isoformat(timespec='seconds'),None,json.dumps(result)))
  db.commit();return result
 except BaseException:db.rollback();raise
def import_for_module(module,payload):
 from app import initialize_excel_comercial_schema
 from clasificacion import migrate
 path=module.root/'datos'/'rtmoda.sqlite';path.parent.mkdir(parents=True,exist_ok=True)
 with closing(sqlite3.connect(path,timeout=10)) as db:
  db.row_factory=sqlite3.Row
  initialize_excel_comercial_schema(db);migrate(db)
  return import_data(db,payload,reclassificar=not module.excel_comercial)
def sample():
 return {'formato':FORMAT,'version':VERSION,'datos':{'productos':[['0000001','Camisa ejemplo','Marca ejemplo','Activo','Camisas','0000002','CAMISA MC','MODELO-01','Verano',12000,6000]],'catalogo':[['0000001','CAMISA MC','MODELO-01','M','AZUL']],'reglas':[['regla-demo','categoria','CAMISA MC','CAMISA MC','Palabra/frase',100,1]],'tipos':[['0000001','CAMISA MC','MODELO-01']]}}
