from dataclasses import dataclass,asdict,replace
from pathlib import Path
import json,os,re,uuid,unicodedata,shutil,math
INSTALL=Path(os.environ.get('RTMODA_DATA_ROOT',Path(__file__).resolve().parent.parent))
REGISTRY=INSTALL/'marcas.json'
@dataclass(frozen=True)
class Modulo:
 id:str
 nombre:str
 titulo:str
 carpeta:str
 logo:str=''
 panel:str='app:run_window'
 portal_oechsle:bool=False
 excel_comercial:bool=False
 porcentaje:float=100.
 legacy:bool=False
 automatico:bool=False
 hora_programada:str=''
 proveedor_codigo:str=''
 modulos_activos:tuple[str,...]=('ventas','catalogo')
 @property
 def root(self):return INSTALL/self.carpeta
 @property
 def ventana(self):return ('ByotSales Piloto - ' if os.environ.get('BYOTSALES_PILOT')=='1' else 'ByotSales - ')+self.titulo
MODULOS=[]
INDEX={}
CORE_MODULES=('ventas','catalogo')
def module_ids(values):
 if not isinstance(values,(tuple,list)):raise ValueError('Módulos inválidos')
 if any(not isinstance(v,str) or not re.fullmatch(r'[a-z][a-z0-9_-]{0,70}',v) for v in values):raise ValueError('Módulo inválido')
 # Core modules are invariants; preserve optional and forward-compatible identifiers.
 return tuple(dict.fromkeys((*CORE_MODULES,*values)))
def enable_module(brand_id,module_id):
 old=INDEX[brand_id]
 enabled=module_ids((*old.modulos_activos,module_id))
 if enabled==old.modulos_activos:return old
 brand=replace(old,modulos_activos=enabled)
 MODULOS[MODULOS.index(old)]=brand;INDEX[brand.id]=brand
 try:save()
 except Exception:
  MODULOS[MODULOS.index(brand)]=old;INDEX[old.id]=old
  raise
 return brand
def validate_percentage(value):
 try:percentage=float(str(value).strip().replace(',', '.'))
 except (TypeError,ValueError):raise ValueError('Indica un porcentaje entre 0 y 100.') from None
 if not math.isfinite(percentage) or not 0<=percentage<=100:raise ValueError('Indica un porcentaje entre 0 y 100.')
 return percentage

def set_percentage(brand_id,value):
 """Change only the participation setting; do not touch sales or credentials."""
 old=INDEX[brand_id]
 percentage=validate_percentage(value)
 if old.porcentaje==percentage:return old
 brand=replace(old,porcentaje=percentage)
 pos=MODULOS.index(old);MODULOS[pos]=brand;INDEX[brand_id]=brand
 try:save()
 except Exception:
  MODULOS[pos]=old;INDEX[brand_id]=old
  raise
 return brand

def save():
 INSTALL.mkdir(parents=True,exist_ok=True);p=REGISTRY.with_suffix('.tmp')
 p.write_text(json.dumps([asdict(m) for m in MODULOS],ensure_ascii=False,indent=2),encoding='utf8');os.replace(p,REGISTRY)
def refresh():
 MODULOS.clear();INDEX.clear()
 if REGISTRY.exists():
  for data in json.loads(REGISTRY.read_text(encoding='utf8')):
   data=dict(data)
   # Accept older local registry field names without exposing old business labels.
   if 'excel_comercial' not in data:
    old_key=next((k for k in data if k.startswith('excel_')),None)
    if old_key:data['excel_comercial']=bool(data.pop(old_key))
   data['modulos_activos']=module_ids(data.get('modulos_activos',()))
   m=Modulo(**data)
   if not re.fullmatch(r'[a-z0-9][a-z0-9_-]{0,70}',m.id) or not m.root.resolve().is_relative_to(INSTALL.resolve()):raise ValueError('Registro inválido')
   MODULOS.append(m);INDEX[m.id]=m
 else:
  folders=[INSTALL]
  if INSTALL.exists():
   folders.extend(p for p in INSTALL.iterdir() if p.is_dir() and not p.is_symlink() and p.name not in ('Sistema','runtime','marcas'))
   brands=INSTALL/'marcas'
   if brands.is_dir() and not brands.is_symlink():folders.extend(p for p in brands.iterdir() if p.is_dir() and not p.is_symlink())
  for folder in folders:
   if not (folder/'datos'/'rtmoda.sqlite').is_file():continue
   relative='' if folder==INSTALL else folder.relative_to(INSTALL).as_posix()
   portal=not relative
   # Only infer source type from old portable layout. Modern installs copy registry too.
   ident='importada-'+uuid.uuid4().hex[:10]
   label='Marca importada '+str(len(MODULOS)+1)
   m=Modulo(ident,label,label,relative,portal_oechsle=portal,excel_comercial=not portal,porcentaje=100,legacy=True,automatico=False)
   MODULOS.append(m);INDEX[m.id]=m
  if MODULOS:save()
def create(name,source,logo='',percentage=100,old=None,automatic=False,credential=None,hora='',proveedor_codigo='',catalog_backup=None):
 name=name.strip();percentage=float(percentage)
 if not name or len(name)>60:raise ValueError('Indica un nombre válido.')
 if any(m.nombre.casefold()==name.casefold() and (not old or m.id!=old.id) for m in MODULOS):raise ValueError('Ya existe esa marca.')
 if source not in ('excel','oechsle') or not 0<=percentage<=100:raise ValueError('Fuente o participación no válida.')
 if automatic and source!='oechsle':raise ValueError('La descarga automática solo es compatible con Oechsle.')
 if hora and (not automatic or not re.fullmatch(r'(?:[01][0-9]|2[0-3]):[0-5][0-9]',hora)):raise ValueError('Indica una hora válida (HH:MM).')
 proveedor_codigo=proveedor_codigo.strip()
 if proveedor_codigo and not re.fullmatch(r'\d{4,18}',proveedor_codigo):raise ValueError('El código de proveedor debe contener de 4 a 18 dígitos.')
 if old and not proveedor_codigo:proveedor_codigo=old.proveedor_codigo
 slug=re.sub('[^a-z0-9]+','-',unicodedata.normalize('NFKD',name).encode('ascii','ignore').decode().lower()).strip('-')[:35] or 'marca'
 ident=old.id if old else slug+'-'+uuid.uuid4().hex[:10];folder=old.carpeta if old else 'marcas/'+ident
 root=INSTALL/folder;root.mkdir(parents=True,exist_ok=True);logo_name=old.logo if old else ''
 if logo:
  from logo_archivo import validate_logo,thumbnail
  p=validate_logo(logo)
  target=root/'datos'/('logo_original'+p.suffix.lower());target.parent.mkdir(parents=True,exist_ok=True)
  if p.resolve()!=target.resolve():shutil.copy2(p,target)
  thumb=target.parent/'logo_vista.png'
  logo_name=str((thumb if thumbnail(target,thumb) else target).relative_to(root))
 if automatic:
  from cuenta_windows import guardar,leer
  if credential:
   usuario,clave=credential
   guardar(usuario,clave,ident)
  elif not old or not leer(ident,old.legacy and not old.carpeta):raise ValueError('Completa el correo y contraseña de Oechsle.')
 m=Modulo(ident,name,name,folder,logo_name,portal_oechsle=source=='oechsle',excel_comercial=source=='excel',porcentaje=percentage,legacy=old.legacy if old else False,automatico=bool(automatic),hora_programada=hora,proveedor_codigo=proveedor_codigo,modulos_activos=old.modulos_activos if old else CORE_MODULES)
 if catalog_backup is not None:
  from catalogo_portable import import_for_module
  import_for_module(m,catalog_backup)
 if old:MODULOS[MODULOS.index(old)]=m
 else:MODULOS.append(m)
 INDEX[m.id]=m;save();return m
def seleccionado(argv):
 key=next((a.partition('=')[2] for a in argv if a.startswith('--modulo=')),None)
 return INDEX.get(key) or next(iter(MODULOS),None)
def abrir(m):
 from app import run_window
 return run_window()
refresh()
