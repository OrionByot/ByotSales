"""XLSX de catálogo sin macros ni fórmulas, compatible con Excel y LibreOffice."""
from pathlib import Path,PurePosixPath
from xml.etree import ElementTree as ET
from zipfile import ZipFile,ZIP_DEFLATED
from xml.sax.saxutils import escape
import posixpath,re,math
NS='http://schemas.openxmlformats.org/spreadsheetml/2006/main'
R='http://schemas.openxmlformats.org/officeDocument/2006/relationships'
P='http://schemas.openxmlformats.org/package/2006/relationships'
HEADERS={
 'Productos':('productos',('SKU / Cód. OECHSLE','Descripción Producto','Marca','Estado','Categoría oficial','SKU Papá','Línea','Estilo','Temporada','Precio Vigente (céntimos)','Precio Costo Promedio (céntimos)')),
 'Catálogo':('catalogo',('SKU / Cód. OECHSLE','Categoría','Modelo','Talla','Color')),
 'Reglas':('reglas',('ID','Campo','Patrón','Valor','Modo','Prioridad','Activo (1/0)')),
 'Tipos':('tipos',('SKU / Cód. OECHSLE','Categoría','Modelo')),
}
MAX_TOTAL=150*1024*1024;MAX_XML=75*1024*1024;MAX_ENTRIES=256
MAX_ROWS=200000
def xml(z,name):
 if name not in z.namelist():raise ValueError('Falta un componente requerido del Excel.')
 raw=z.read(name)
 if re.search(br'<!DOCTYPE|<!ENTITY',raw,re.I):raise ValueError('No se admiten declaraciones XML externas.')
 try:return ET.fromstring(raw)
 except ET.ParseError as e:raise ValueError('XML de Excel no válido.') from e
def open_safe(path):
 z=ZipFile(path)
 try:
  infos=z.infolist()
  if len(infos)>MAX_ENTRIES or sum(i.file_size for i in infos)>MAX_TOTAL:raise ValueError('El Excel supera los límites de seguridad.')
  names=set()
  for i in infos:
   n=i.filename;p=PurePosixPath(n)
   if n in names or p.is_absolute() or '\\' in n or ':' in n or '..' in p.parts or i.file_size>MAX_XML or i.flag_bits&1:
    raise ValueError('Archivo Excel inseguro o duplicado.')
   names.add(n)
   if i.compress_size and i.file_size/i.compress_size>1000:raise ValueError('El Excel tiene una relación de compresión anómala.')
   if n.lower().endswith(('vbaproject.bin','.exe','.dll')) or 'externalLinks/' in n:raise ValueError('No se admiten macros ni vínculos externos.')
  for name in names:
   if name.endswith('.rels'):
    tree=xml(z,name)
    if any(e.get('TargetMode','').lower()=='external' for e in tree):raise ValueError('No se admiten relaciones externas en el Excel.')
  return z
 except BaseException:z.close();raise
def col(n):
 result=''
 while n:n,r=divmod(n-1,26);result=chr(65+r)+result
 return result
def colnum(label):
 n=0
 for c in label:n=n*26+ord(c)-64
 return n
def read_xlsx(path):
 from catalogo_portable import FORMAT,VERSION,SCHEMAS,validate
 with open_safe(path) as z:
  workbook=xml(z,'xl/workbook.xml');rels=xml(z,'xl/_rels/workbook.xml.rels')
  mapping={}
  for rel in rels:
   if rel.get('Type','').endswith('/worksheet'):
    t=rel.get('Target','')
    target=posixpath.normpath(t.lstrip('/') if t.startswith('/') else posixpath.join('xl',t))
    if not target.startswith('xl/worksheets/') or not target.endswith('.xml'):raise ValueError('Ruta de hoja no permitida.')
    if rel.get('Id') in mapping or target in mapping.values():raise ValueError('Referencias de hoja duplicadas.')
    mapping[rel.get('Id')]=target
  sheets=workbook.findall('{'+NS+'}sheets/{'+NS+'}sheet')
  if len(sheets)!=len(HEADERS) or {e.get('name') for e in sheets}!=set(HEADERS):raise ValueError('Usa exactamente las cuatro hojas de la plantilla.')
  strings=[]
  if 'xl/sharedStrings.xml' in z.namelist():
   strings=[''.join(x.text or '' for x in e.iter('{'+NS+'}t')) for e in xml(z,'xl/sharedStrings.xml')]
   if len(strings)>MAX_ROWS*15:raise ValueError('Demasiados textos.')
  out={}
  for sheet in sheets:
   key,headers=HEADERS[sheet.get('name')];types=SCHEMAS[key];result=[]
   root=xml(z,mapping.get(sheet.get('{'+R+'}id'),''))
   rows=root.findall('{'+NS+'}sheetData/{'+NS+'}row')
   if not rows or len(rows)>MAX_ROWS+1:raise ValueError('Cantidad de filas inválida.')
   if next(root.iter('{'+NS+'}f'),None) is not None:raise ValueError('No se admiten fórmulas: pega sólo valores.')
   last=0
   for row in rows:
    number=int(row.get('r','0'))
    if not 1<=number<=MAX_ROWS+1 or number<=last:raise ValueError('Orden de filas inválido.')
    last=number;values=[None]*len(headers);seen=set()
    for cell in row.findall('{'+NS+'}c'):
     ref=cell.get('r','');match=re.fullmatch(r'([A-Z]+)(\d+)',ref)
     if not match or int(match[2])!=number:raise ValueError('Referencia de celda inválida.')
     index=colnum(match[1])-1
     if not 0<=index<len(headers) or index in seen:raise ValueError('Columnas extra o duplicadas en la hoja.')
     seen.add(index);kind=cell.get('t','n');v=cell.find('{'+NS+'}v')
     if kind=='inlineStr':value=''.join(x.text or '' for x in cell.iter('{'+NS+'}t'))
     elif kind=='s':
      if v is None or v.text is None or not re.fullmatch(r'\d+',v.text):raise ValueError('Referencia de texto inválida.')
      i=int(v.text)
      if not 0<=i<len(strings):raise ValueError('Referencia de texto fuera de rango.')
      value=strings[i]
     elif kind in ('n','str'):
      if v is None or v.text in (None,''):value=None
      elif kind=='str':value=v.text
      else:
       try:
        val=float(v.text)
        if not math.isfinite(val) or not val.is_integer() or abs(val)>10**12:raise ValueError()
        value=int(val)
       except (ValueError,OverflowError):raise ValueError('Importe o valor entero inválido.')
     else:raise ValueError('Tipo de celda no admitido.')
     values[index]=value
    if number==1:
     if tuple(values)!=headers:raise ValueError('Encabezados incorrectos en '+sheet.get('name')+'. Usa la plantilla.')
    elif any(v is not None and v!='' for v in values):
     for field,value in zip(types,values):
      if field in ('sku','sku_padre','id') and value not in (None,'') and not isinstance(value,str):raise ValueError('SKU, SKU padre e ID deben estar en formato Texto para conservar ceros.')
     result.append(values)
   if rows[0].get('r')!='1':raise ValueError('Falta la fila de encabezados.')
   out[key]=result
  return validate({'formato':FORMAT,'version':VERSION,'datos':out})
def write_xlsx(path,payload):
 from catalogo_portable import validate,SCHEMAS
 payload=validate(payload);target=Path(path);temp=target.with_name(target.name+'.tmp')
 try:
  with ZipFile(temp,'w',compression=ZIP_DEFLATED,compresslevel=5) as z:
   sheets=list(HEADERS.items())
   z.writestr('[Content_Types].xml','<?xml version="1.0" encoding="UTF-8"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/><Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>'+''.join(f'<Override PartName="/xl/worksheets/sheet{i}.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>' for i in range(1,5))+'</Types>')
   z.writestr('_rels/.rels',f'<Relationships xmlns="{P}"><Relationship Id="rId1" Type="{R}/officeDocument" Target="xl/workbook.xml"/></Relationships>')
   z.writestr('xl/workbook.xml',f'<workbook xmlns="{NS}" xmlns:r="{R}"><sheets>'+''.join(f'<sheet name="{escape(name)}" sheetId="{i}" r:id="rId{i}"/>' for i,(name,_) in enumerate(sheets,1))+'</sheets></workbook>')
   z.writestr('xl/_rels/workbook.xml.rels',f'<Relationships xmlns="{P}">'+''.join(f'<Relationship Id="rId{i}" Type="{R}/worksheet" Target="worksheets/sheet{i}.xml"/>' for i in range(1,5))+f'<Relationship Id="rId5" Type="{R}/styles" Target="styles.xml"/></Relationships>')
   z.writestr('xl/styles.xml',f'<styleSheet xmlns="{NS}"><fonts count="2"><font><sz val="11"/><name val="Calibri"/></font><font><b/><color rgb="FFFFFFFF"/><sz val="11"/><name val="Calibri"/></font></fonts><fills count="3"><fill><patternFill patternType="none"/></fill><fill><patternFill patternType="gray125"/></fill><fill><patternFill patternType="solid"><fgColor rgb="FF17315B"/><bgColor indexed="64"/></patternFill></fill></fills><borders count="1"><border/></borders><cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs><cellXfs count="3"><xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/><xf numFmtId="49" fontId="0" fillId="0" borderId="0" xfId="0" applyNumberFormat="1"/><xf numFmtId="49" fontId="1" fillId="2" borderId="0" xfId="0" applyFont="1" applyFill="1"/></cellXfs><cellStyles count="1"><cellStyle name="Normal" xfId="0" builtinId="0"/></cellStyles></styleSheet>')
   for i,(name,(key,headers)) in enumerate(sheets,1):
    fields=SCHEMAS[key];data=payload['datos'][key]
    widths=[min(48,max(15,len(header)+4,32 if field=='descripcion' else 0)) for header,field in zip(headers,fields)]
    cols=''.join(f'<col min="{j}" max="{j}" width="{width}" customWidth="1" style="{1 if field not in ("precio_centimos","costo_centimos","activo","prioridad") else 0}"/>' for j,(width,field) in enumerate(zip(widths,fields),1))
    def row_xml(n,values):
     cells=[]
     for j,value in enumerate(values,1):
      if value is None:continue
      address=f'{col(j)}{n}'
      if isinstance(value,int):cells.append(f'<c r="{address}"><v>{value}</v></c>')
      else:cells.append(f'<c r="{address}" t="inlineStr" s="{2 if n==1 else 1}"><is><t xml:space="preserve">{escape(value)}</t></is></c>')
     return f'<row r="{n}">'+''.join(cells)+'</row>'
    prefix=f'<worksheet xmlns="{NS}"><sheetViews><sheetView workbookViewId="0"><pane ySplit="1" topLeftCell="A2" activePane="bottomLeft" state="frozen"/></sheetView></sheetViews><cols>{cols}</cols><sheetData>'
    suffix=f'</sheetData><autoFilter ref="A1:{col(len(headers))}{len(data)+1}"/></worksheet>'
    # Stream each row rather than constructing a massive XML string.
    with z.open(f'xl/worksheets/sheet{i}.xml','w') as sheet:
     sheet.write(prefix.encode());sheet.write(row_xml(1,headers).encode())
     for n,values in enumerate(data,2):sheet.write(row_xml(n,values).encode())
     sheet.write(suffix.encode())
  temp.replace(target)
 finally:
  if temp.exists():temp.unlink()
