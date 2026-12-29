"""Logo local; los SVG nunca se ejecutan ni se abren en el navegador."""
from pathlib import Path
from xml.etree import ElementTree
import re,shutil,subprocess,os
ALLOWED=('.png','.gif','.jpg','.jpeg','.ico','.svg')
def validate_logo(path):
 p=Path(path)
 if p.suffix.lower() not in ALLOWED or not 0<p.stat().st_size<=5*1024*1024:
  raise ValueError('Selecciona PNG, JPG, ICO, SVG o GIF de hasta 5 MB.')
 if p.suffix.lower()=='.svg':
  raw=p.read_bytes()
  if re.search(br'<!DOCTYPE|<!ENTITY',raw,re.I):raise ValueError('El SVG contiene una declaración no admitida.')
  try:root=ElementTree.fromstring(raw)
  except ElementTree.ParseError as err:raise ValueError('El SVG no tiene un formato válido.') from err
  if root.tag.split('}')[-1]!='svg':raise ValueError('El archivo no es un SVG.')
  dimensions=[]
  viewbox=root.get('viewBox','').replace(',',' ').split()
  if len(viewbox)==4:
   try:dimensions.append([float(viewbox[2]),float(viewbox[3])])
   except ValueError:raise ValueError('Dimensiones SVG inválidas.')
  viewport=[]
  for attr in ('width','height'):
   match=re.match(r'^([0-9.]+)',root.get(attr,''))
   if match:viewport.append(float(match[1]))
  if len(viewport)==2:dimensions.append(viewport)
  from math import isfinite
  for pair in dimensions:
   if any(not isfinite(n) for n in pair) or min(pair)<=0 or max(pair)/min(pair)>12 or max(pair)>100000:raise ValueError('Aspecto o dimensiones SVG fuera de rango.')
  for el in root.iter():
   tag=el.tag.split('}')[-1].lower()
   if tag in ('script','foreignobject','image','iframe','object','embed','animate','set','discard','filter'):raise ValueError('El SVG contiene elementos no admitidos para logos.')
   for key,value in el.attrib.items():
    name=key.split('}')[-1].lower()
    if name.startswith('on') or name in ('src','base') or (name=='href' and not value.startswith('#')):raise ValueError('El SVG contiene enlaces o eventos externos.')
    if any(not ref.strip().strip('"\'').startswith('#') for ref in re.findall(r'url\s*\(([^)]+)\)',value,re.I)):raise ValueError('El SVG contiene recursos externos.')
   text=el.text or ''
   if tag=='style' and ('@import' in text.lower() or any(not ref.strip().strip('"\'').startswith('#') for ref in re.findall(r'url\s*\(([^)]+)\)',text,re.I))):raise ValueError('El SVG contiene estilos externos.')
 else:
  try:
   from PIL import Image
  except ImportError:
   signatures={'.png':b'\x89PNG\r\n\x1a\n','.gif':b'GIF','.jpg':b'\xff\xd8','.jpeg':b'\xff\xd8','.ico':b'\x00\x00\x01\x00'}
   if not p.read_bytes()[:8].startswith(signatures[p.suffix.lower()]):raise ValueError('El archivo no coincide con su formato.')
  else:
   with Image.open(p) as image:
    if image.width*image.height>25_000_000:raise ValueError('La imagen es demasiado grande.')
    image.verify()
 return p
def thumbnail(path,target):
 p=validate_logo(path);target=Path(target)
 if p.suffix.lower()=='.svg':
  from entorno import node_runtime
  try:node=node_runtime(Path(__file__).resolve().parent.parent)
  except RuntimeError:return False
  if not node.is_file():return False
  try:subprocess.run([str(node),str(Path(__file__).with_name('render_logo.mjs')),str(p),str(target)],check=True,timeout=15,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
  except (OSError,subprocess.SubprocessError):return False
  return target.is_file()
 try:
  from PIL import Image
 except ImportError:
  if p.suffix.lower()=='.png':
   shutil.copy2(p,target);return True
  return False
 with Image.open(p) as image:
  image=image.convert('RGBA');image.thumbnail((160,160));image.save(target,format='PNG')
 return True
