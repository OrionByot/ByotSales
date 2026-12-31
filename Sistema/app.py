"""ByotSales: importación local, fechas verificadas y análisis sin duplicar periodos."""
from pathlib import Path
from datetime import date, datetime, timedelta
from decimal import Decimal, ROUND_HALF_UP
import csv, hashlib, io, json, re, sqlite3, zipfile, calendar, unicodedata
import tkinter as tk
import math
import sys
from tkinter import ttk, filedialog, messagebox
from lector_xls import read_xls

PROGRAM=Path(__file__).resolve().parent
INSTALL=PROGRAM.parent
from modulos_rtmoda import MODULOS, INDEX, seleccionado, abrir
MODULE=seleccionado(sys.argv)
EXCEL_COMERCIAL=MODULE.excel_comercial if MODULE else False
ROOT=MODULE.root if MODULE else INSTALL
DB=ROOT/'datos'/'rtmoda.sqlite'

def activate_module(module):
    global MODULE, EXCEL_COMERCIAL, ROOT, DB
    MODULE=module
    EXCEL_COMERCIAL=module.excel_comercial
    ROOT=module.root
    DB=ROOT/'datos'/'rtmoda.sqlite'

def cancel_panel_callbacks(root, pending):
    def widgets(w):
        yield w
        for c in w.winfo_children():
            yield from widgets(c)
    owners={name:w for w in widgets(root) for name in (w._tclCommands or ())}
    for token in pending:
        try:
            command=root.tk.call('after','info',token)[0]
            owners.get(command,root).after_cancel(token)
        except tk.TclError:
            pass
FIELDS=['sku','descripcion','tienda','categoria','modelo','talla','color','unidades','base_unidades','centimos','base_centimos','revision']

def norm(text):
    return ''.join(c for c in unicodedata.normalize('NFKD',str(text or '')) if not unicodedata.combining(c)).upper().strip()

def money(value):
    return int((Decimal(str(value or 0))*100).quantize(Decimal('1'),rounding=ROUND_HALF_UP))

def iso(value):
    return date.fromisoformat(value).isoformat()

def install_query_indexes(db):
    # Coincide exactamente con la expresión utilizada por filtros.dimension_expr.
    db.execute("CREATE INDEX IF NOT EXISTS ventas_modelo_report_idx ON ventas(COALESCE(NULLIF(modelo,''),'Sin clasificar'), report_id, tienda, sku)")
    db.execute('CREATE INDEX IF NOT EXISTS ventas_sku_report_idx ON ventas(sku,report_id DESC,descripcion)')
    db.commit()

def initialize_sales_schema(db):
    db.executescript('''
    PRAGMA foreign_keys=ON;
    CREATE TABLE IF NOT EXISTS reports(id INTEGER PRIMARY KEY,hash TEXT NOT NULL,archivo TEXT NOT NULL,inicio TEXT NOT NULL,fin TEXT NOT NULL,base_inicio TEXT,base_fin TEXT,importado TEXT NOT NULL,UNIQUE(hash,inicio,fin,base_inicio,base_fin));
    CREATE TABLE IF NOT EXISTS ventas(report_id INTEGER NOT NULL REFERENCES reports(id),sku TEXT NOT NULL,descripcion TEXT,tienda TEXT,categoria TEXT,modelo TEXT,talla TEXT,color TEXT,unidades REAL,base_unidades REAL,centimos INTEGER,base_centimos INTEGER,revision TEXT,UNIQUE(report_id,sku,tienda));
    CREATE TABLE IF NOT EXISTS catalogo(sku TEXT PRIMARY KEY,categoria TEXT,modelo TEXT,talla TEXT,color TEXT);
    CREATE TABLE IF NOT EXISTS productos(sku TEXT PRIMARY KEY,descripcion TEXT,marca TEXT,estado TEXT,categoria_oficial TEXT,sku_padre TEXT,linea TEXT,estilo TEXT,temporada TEXT,precio_centimos INTEGER,costo_centimos INTEGER,ficha_json TEXT,fuente TEXT);
    ''')
    from calidad import migrate
    migrate(db)

def initialize_excel_comercial_schema(db):
    initialize_sales_schema(db)
    db.executescript("""
    CREATE TABLE IF NOT EXISTS reglas_clasificacion(id TEXT PRIMARY KEY,campo TEXT NOT NULL,patron TEXT NOT NULL,valor TEXT NOT NULL,modo TEXT NOT NULL,prioridad INTEGER NOT NULL DEFAULT 100,activo INTEGER NOT NULL DEFAULT 1,origen TEXT NOT NULL DEFAULT 'Usuario',nota TEXT NOT NULL DEFAULT '');
    CREATE TABLE IF NOT EXISTS clasificacion_origen(sku TEXT NOT NULL,descripcion TEXT NOT NULL,detalle TEXT NOT NULL,revision TEXT NOT NULL,PRIMARY KEY(sku,descripcion));
    CREATE TABLE IF NOT EXISTS clasificacion_config(clave TEXT PRIMARY KEY,valor TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS clasificacion_cambios(id INTEGER PRIMARY KEY,fecha TEXT NOT NULL,accion TEXT NOT NULL,anterior TEXT NOT NULL,deshecho INTEGER NOT NULL DEFAULT 0);
    """)
    install_query_indexes(db)

def database(path=None):
    path=DB if path is None else Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    db=sqlite3.connect(path);db.row_factory=sqlite3.Row
    if EXCEL_COMERCIAL:
        initialize_excel_comercial_schema(db);return db
    initialize_sales_schema(db)
    from clasificacion import migrate as migrate_classification
    migrate_classification(db)
    from maestro import restore_missing
    restore_missing(db)
    from tipos_catalogo import VERSION,repair
    if not db.execute('SELECT 1 FROM clasificacion_config WHERE clave=?',(VERSION,)).fetchone() and not (MODULE and MODULE.legacy and db.execute('SELECT 1 FROM ventas LIMIT 1').fetchone()):
        with db:
            repair(db,once=True)
    install_query_indexes(db)
    return db

MAX_INPUT_BYTES=50_000_000
MAX_XML_BYTES=100_000_000
MAX_SHEET_ROWS=100_000
MAX_SHEET_COLS=256
MAX_SHEET_CELLS=4_000_000

def load_rows(path):
    source=Path(path)
    if not 0<source.stat().st_size<=MAX_INPUT_BYTES:raise ValueError('El archivo debe tener entre 1 byte y 50 MB.')
    raw=source.read_bytes()
    if raw[:4]==b'PK\x03\x04':
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            entries=z.infolist()
            if len(entries)>2048 or len(set(e.filename for e in entries))!=len(entries):
                raise ValueError('ZIP ambiguo o con demasiados archivos.')
            if sum(e.file_size for e in entries)>MAX_XML_BYTES:
                raise ValueError('El ZIP supera el límite de 100 MB descomprimidos.')
            if any(e.flag_bits&1 for e in entries):raise ValueError('El ZIP no puede estar cifrado.')
            if 'xl/workbook.xml' in z.namelist():
                import xml.etree.ElementTree as E
                ns={'s':'http://schemas.openxmlformats.org/spreadsheetml/2006/main'}
                strings=[]
                if 'xl/sharedStrings.xml' in z.namelist():
                    with z.open('xl/sharedStrings.xml') as f:
                        for _,v in E.iterparse(f,events=('end',)):
                            if v.tag=='{'+ns['s']+'}si':
                                strings.append(''.join(x.text or '' for x in v.iter('{'+ns['s']+'}t')))
                                v.clear()
                                if len(strings)>MAX_SHEET_CELLS:raise ValueError('Excel con demasiadas cadenas compartidas.')
                out=[];width=14;cells=0
                if 'xl/worksheets/sheet1.xml' not in z.namelist():raise ValueError('No se encontró la primera hoja del Excel.')
                with z.open('xl/worksheets/sheet1.xml') as f:
                    for _,row in E.iterparse(f,events=('end',)):
                        if row.tag!='{'+ns['s']+'}row':continue
                        if len(out)>=MAX_SHEET_ROWS:raise ValueError('Excel supera 100 000 filas.')
                        values={}
                        for c in row:
                            if c.tag!='{'+ns['s']+'}c':continue
                            ref=re.fullmatch(r'([A-Z]{1,3})[1-9][0-9]*',c.attrib.get('r',''))
                            if not ref:raise ValueError('Referencia de celda inválida en Excel.')
                            col=0
                            for ch in ref[1]:col=col*26+ord(ch)-64
                            if col>MAX_SHEET_COLS:raise ValueError('Excel supera 256 columnas.')
                            if col-1 in values:raise ValueError('Excel contiene una referencia de celda duplicada.')
                            cells+=1
                            if cells>MAX_SHEET_CELLS:raise ValueError('Excel con demasiadas celdas.')
                            v=c.find('s:v',ns);typ=c.attrib.get('t')
                            if typ=='inlineStr':
                                node=c.find('s:is',ns);value=''.join(x.text or '' for x in node.iter('{'+ns['s']+'}t')) if node is not None else ''
                            elif v is None or v.text is None:value=None
                            elif typ=='s':
                                ix=int(v.text)
                                if not 0<=ix<len(strings):raise ValueError('Índice de texto de Excel fuera de rango.')
                                value=strings[ix]
                            elif typ in ('str','e'):value=v.text
                            else:value=float(v.text)
                            values[col-1]=value
                        width=max(width,max(values,default=-1)+1)
                        out.append(values);row.clear()
                if len(out)*width>MAX_SHEET_CELLS:raise ValueError('Excel con demasiadas celdas de salida.')
                return [[row.get(i) for i in range(width)] for row in out]
            members=[e for e in entries if e.filename.lower().endswith(('.xls','.xlsx')) and not e.is_dir()]
            if len(members)!=1:raise ValueError('El ZIP debe contener un solo reporte Excel.')
            if members[0].file_size>MAX_INPUT_BYTES:raise ValueError('El reporte supera el límite de 50 MB.')
            if not members[0].filename.lower().endswith('.xls'):raise ValueError('Importa el XLSX fuera del ZIP.')
            return read_xls(z.read(members[0]))
    if raw[:8]==bytes.fromhex('d0cf11e0a1b11ae1'):return read_xls(raw)
    raise ValueError('Usa el XLS, XLSX o ZIP descargado de Oechsle.')

def import_master(db,path):
    rows=load_rows(path);header=[norm(x) for x in rows[0]]
    is_ficha=len(header)>=25 and 'EAN' in header[2] and 'ESTILO' in header[19]
    is_hierarchy=len(header)>=7 and 'CATEGORIA' in header[6]
    if not is_ficha and not is_hierarchy:raise ValueError('No se reconoce la ficha ni la jerarquía de productos.')
    seen=set();count=0
    with db:
        for row in rows[1:]:
            if not row[0]:continue
            sku=str(row[0]).removesuffix('.0').strip()
            if sku in seen:raise ValueError('Hay SKU duplicados en el maestro: '+sku)
            seen.add(sku);count+=1
            if is_ficha:
                db.execute('''INSERT INTO productos(sku,descripcion,marca,estado,sku_padre,linea,estilo,temporada,precio_centimos,costo_centimos,ficha_json,fuente) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)
                ON CONFLICT(sku) DO UPDATE SET descripcion=excluded.descripcion,marca=excluded.marca,estado=excluded.estado,sku_padre=excluded.sku_padre,linea=excluded.linea,estilo=excluded.estilo,temporada=excluded.temporada,precio_centimos=excluded.precio_centimos,costo_centimos=excluded.costo_centimos,ficha_json=excluded.ficha_json,fuente=excluded.fuente''',
                (sku,str(row[3]),str(row[5]),str(row[8]),str(row[4]),str(row[18]),str(row[19]),str(row[6]),money(row[12]),money(row[11]),json.dumps(dict(zip(rows[0],row)),ensure_ascii=False),Path(path).name))
            else:
                db.execute('''INSERT INTO productos(sku,descripcion,marca,estado,categoria_oficial,fuente) VALUES(?,?,?,?,?,?) ON CONFLICT(sku) DO UPDATE SET categoria_oficial=excluded.categoria_oficial''',
                (sku,str(row[2]),str(row[3]),str(row[4]),str(row[6]),Path(path).name))
        from maestro import clasificar_lineas_camisa
        clasificar_lineas_camisa(db)
        from tipos_catalogo import repair
        repair(db)
    digest=hashlib.sha256(Path(path).read_bytes()).hexdigest();archive=ROOT/'datos'/'originales';archive.mkdir(parents=True,exist_ok=True)
    target=archive/(digest[:12]+'_'+Path(path).name)
    if not target.exists():target.write_bytes(Path(path).read_bytes())
    return 'Ficha de productos' if is_ficha else 'Jerarquía',count

def classify(description,existing=None):
    text=norm(description);tokens=text.split();category='Sin clasificar';model='';size='';color=''
    for word,label in [('PANTALON','PANTALÓN'),('SACON','SACÓN'),('BERMUDA','BERMUDA'),('CAMISA','CAMISA'),('CASACA','CASACA'),('CHALECO','CHALECO'),('CHOMPA','CHOMPA'),('JEAN','JEAN'),('PULOVER','PULOVER'),('POLO','POLO')]:
        if word in tokens:
            category=label
            if word in ('CAMISA','POLO'):
                if re.search(r'\b(ML|M/L)\b',text):category+=' ML'
                elif re.search(r'\b(MC|M/C)\b',text):category+=' MC'
            break
    if tokens and re.fullmatch(r'(XXS|XS|S|M|L|XL|XXL|XXXL|2XL|3XL|[2-6][02468])',tokens[-1]):size=tokens[-1]
    # Colores y modelos inferidos requieren revisión; el catálogo manual tiene prioridad.
    if ' MD ' in ' '+text+' ':
        after=text.split(' MD ',1)[1].split()
        if after:model=after[0]
    elif ' HOMBRE ' in ' '+text+' ':
        after=text.split(' HOMBRE ',1)[1].split()
        if after:model=after[0]
    color_names={'NEGRO','BLANC','AZUL','BEIGE','VERDE','GRIS','MARR','CELES','GUIND','ROJO','NARAN','CHARC','PLATA','MORAD','AMARI','KAKHI','KHAKI','HUESO','ACERO','COMBO','MOSTA','TURQUE','NAVY','CRUDO','ROSAD'}
    for token in reversed(tokens[:-1] if size else tokens):
        if any(token.startswith(c) for c in color_names) or re.fullmatch(r'VER\d*',token):color=token;break
    if not color and 'ROS BB' in text:color='ROS BB'
    review='Revisar clasificación'
    if existing:
        category=existing['categoria'] or category;model=existing['modelo'] or model
        size=existing['talla'] or size;color=existing['color'] or color
        review='Catálogo revisado'
    return category,model,size,color,review

def validate_report_dates(db,path,digest,start,end,base_start,base_end,portal_verified=False):
    # No se confía en la fecha de descarga del nombre original de Oechsle.
    source=Path(path)
    known=db.execute('SELECT DISTINCT inicio,fin,base_inicio,base_fin FROM reports WHERE hash=?',(digest,)).fetchall()
    if not portal_verified and known and not any(r['inicio']==start and r['fin']==end and (not base_start or not r['base_inicio'] or (r['base_inicio']==base_start and r['base_fin']==base_end)) for r in known):
        raise ValueError('El mismo archivo ya está registrado con otras fechas. Se conserva el reporte vigente.')
    match=re.match(r'^(?:[0-9a-f]{12}_)?(\d{4}-\d{2}-\d{2})_(?:(\d{4}-\d{2}-\d{2})_(?:mensual|periodo_manual)_)?ComparativoVentas',source.name,re.I)
    if not match:
        match=re.match(r'^(?:[0-9a-f]{12}_)?(\d{4}-\d{2}-\d{2})_(\d{4}-\d{2}-\d{2})_periodo_manual_[a-f0-9]{12}',source.name,re.I)
    if match and (start,end)!=(match[1],match[2] or match[1]):
        raise ValueError('Las fechas no coinciden con el período registrado en el nombre del archivo.')
    side=Path(str(source)+'.periodo.json')
    if side.is_file():
        if side.stat().st_size>128*1024:raise ValueError('Archivo complementario de fechas demasiado grande.')
        try:
            metadata=json.loads(side.read_text('utf-8-sig'))
            a,b=iso(metadata['inicio']),iso(metadata['fin'])
            c,d=metadata.get('base_inicio'),metadata.get('base_fin')
            if (a,b)!=(start,end) or (base_start and c and d and (iso(c),iso(d))!=(base_start,base_end)):
                raise ValueError('Las fechas no coinciden con el archivo complementario.')
        except (KeyError,TypeError,AttributeError,UnicodeError) as e:
            raise ValueError('El archivo complementario no contiene fechas válidas.') from e

def csv_safe(value):
    # Nunca convertir importes numéricos negativos en texto; solo datos textuales.
    if isinstance(value,str) and (value.lstrip().startswith(('=','+','-','@')) or value[:1] in ('\t','\r','\n')):
        return "'"+value
    return value

def import_report(db,path,start,end,base_start='',base_end='',expected_totals=None,resumen_mensual=False,comparacion_independiente=False):
    start=iso(start);end=iso(end)
    if start>end:raise ValueError('La fecha inicial debe ser anterior a la final.')
    if (date.fromisoformat(end)-date.fromisoformat(start)).days>3700:raise ValueError('El período supera diez años.')
    if date.fromisoformat(end)>=date.today():raise ValueError('El período de ventas debe terminar como máximo ayer.')
    if resumen_mensual and (start[:7]!=end[:7] or start==end or expected_totals is None):raise ValueError('El resumen mensual requiere un intervalo dentro del mismo mes y totales de control del portal.')
    if bool(base_start)!=bool(base_end):raise ValueError('Completa ambas fechas del periodo base o deja ambas vacías.')
    if base_start:
        base_start=iso(base_start);base_end=iso(base_end)
        if base_start>base_end:raise ValueError('Revisa las fechas del periodo base.')
    if not 0<Path(path).stat().st_size<=MAX_INPUT_BYTES:raise ValueError('El archivo supera el límite de 50 MB o está vacío.')
    with Path(path).open('rb') as report_file:digest=hashlib.file_digest(report_file,'sha256').hexdigest()
    validate_report_dates(db,path,digest,start,end,base_start,base_end,expected_totals is not None)
    rows=load_rows(path)
    with Path(path).open('rb') as report_file:
        if hashlib.file_digest(report_file,'sha256').hexdigest()!=digest:raise ValueError('El archivo cambió durante la lectura. Vuelve a cargarlo.')
    if not rows or len(rows[0])<14 or 'PERIODO' not in norm(rows[0][8]) or 'BASE' not in norm(rows[0][9]):raise ValueError('La cabecera no corresponde a Comparativo de Ventas de Oechsle.')
    from clasificacion import Classifier
    classifier=Classifier(db)
    clean=[];seen=set()
    for number,row in enumerate(rows[1:],2):
        if not any(v is not None and v!='' for v in row):continue
        sku=str(row[0] or '').strip()
        if sku.upper()=='TOTAL':continue
        if sku.endswith('.0'):sku=sku[:-2]
        if not sku or not row[2] or not row[7]:raise ValueError(f'Fila {number}: falta SKU, descripción o tienda.')
        key=(sku,str(row[7]).strip())
        if key in seen:raise ValueError(f'Fila {number}: SKU y tienda repetidos; revisa el reporte antes de importarlo.')
        seen.add(key)
        for c in (8,9,11,12):
            if not isinstance(row[c],(int,float)) or not math.isfinite(row[c]):raise ValueError(f'Fila {number}: importe o unidades sin valor numérico válido.')
        cat=classifier.resolve(sku,str(row[2]).strip())
        clean.append([sku,str(row[2]).strip(),key[1],*cat[:4],float(row[8]),float(row[9]),money(row[11]),money(row[12]),cat[4]])
    totals={'unidades':sum(r[7] for r in clean),'base_unidades':sum(r[8] for r in clean),'centimos':sum(r[9] for r in clean),'base_centimos':sum(r[10] for r in clean)}
    if expected_totals is not None:
        if set(totals)!=set(expected_totals):raise ValueError('Faltan totales de control del portal.')
        for name,value in totals.items():
            expected=expected_totals[name]
            if not isinstance(expected,(int,float)) or not math.isfinite(expected) or abs(value-expected)>0.000001:raise ValueError(f'El total {name} del archivo no coincide con Oechsle. Se conserva la versión anterior.')
    if not clean and (expected_totals is None or any(totals.values())):raise ValueError('Reporte vacío sin confirmación de totales cero; se conserva el dato anterior.')
    if not clean and any(expected_totals.values()):raise ValueError('El archivo está vacío y el portal informa ventas.')
    from calidad import fingerprint,report_fingerprint
    content=fingerprint(clean)
    current=db.execute('SELECT * FROM reports WHERE inicio=? AND fin=? AND activo=1 ORDER BY id DESC',(start,end)).fetchone()
    if current and not base_start and current['conciliado'] and (current['contenido'] or report_fingerprint(db,current['id']))==content:
        # Una copia idéntica sin fecha base declarada conserva la comparación ya verificada.
        base_start=current['base_inicio'] or '';base_end=current['base_fin'] or ''
    now=datetime.now().isoformat(timespec='seconds')
    same=current and (current['contenido'] or report_fingerprint(db,current['id']))==content and (current['base_inicio'] or '')==base_start and (current['base_fin'] or '')==base_end
    if current and current['conciliado'] and expected_totals is None and not same:
        raise ValueError('El período ya está conciliado con Oechsle. Una carga manual diferente no puede reemplazarlo; verifica el período en el portal.')
    if start==end and expected_totals is None and not same:
        from dias_cero import verified_zero_days
        if verified_zero_days(db,start,end):
            raise ValueError('El día tiene cero ventas verificado. Vuelve a consultar Oechsle para validar una corrección.')
    if current and start!=end and not same and not resumen_mensual and not comparacion_independiente:
        raise ValueError('La sustitución requiere un reporte diario o resumen mensual conciliado.')
    # Guardar el original antes de cambiar la versión vigente.
    archive=ROOT/'datos'/'originales';archive.mkdir(parents=True,exist_ok=True)
    archived=archive/(digest[:12]+'_'+Path(path).name)
    if not archived.exists():archived.write_bytes(Path(path).read_bytes())
    if same:
        with db:
            if start==end:db.execute('DELETE FROM consultas_sin_datos WHERE fecha=?',(start,))
            checked=now if expected_totals is not None else current['verificado']
            db.execute('UPDATE reports SET verificado=?,contenido=?,conciliado=MAX(conciliado,?),resumen_mensual=MAX(resumen_mensual,?) WHERE id=?',(checked,content,int(expected_totals is not None),int(resumen_mensual),current['id']))
            db.execute('INSERT INTO auditoria(report_id,evento,fecha,archivo,detalle) VALUES(?,?,?,?,?)',(current['id'],'Sin cambios',now,Path(path).name,json.dumps(totals)))
        return None
    previous=db.execute('SELECT * FROM reports WHERE hash=? AND inicio=? AND fin=? AND COALESCE(base_inicio,\'\')=? AND COALESCE(base_fin,\'\')=?',(digest,start,end,base_start,base_end)).fetchone()
    with db:
        if start==end:db.execute('DELETE FROM consultas_sin_datos WHERE fecha=?',(start,))
        if current:db.execute('UPDATE reports SET activo=0 WHERE id=?',(current['id'],))
        if previous:
            ident=previous['id'];checked=now if expected_totals is not None else previous['verificado'];db.execute('UPDATE reports SET activo=1,contenido=?,verificado=?,conciliado=MAX(conciliado,?) WHERE id=?',(content,checked,int(expected_totals is not None),ident))
        else:
            cur=db.execute('INSERT INTO reports(hash,archivo,inicio,fin,base_inicio,base_fin,importado,activo,contenido,verificado,conciliado) VALUES(?,?,?,?,?,?,?,?,?,?,?)',(digest,Path(path).name,start,end,base_start or None,base_end or None,now,1,content,now if expected_totals is not None else None,int(expected_totals is not None)))
            ident=cur.lastrowid
            db.executemany('INSERT INTO ventas VALUES('+','.join('?' for _ in range(13))+')',[[ident,*r] for r in clean])
        classifier.persist(db)
        if not EXCEL_COMERCIAL:
            from tipos_catalogo import update_new_lines
            update_new_lines(db,clean)
        if resumen_mensual:db.execute('UPDATE reports SET resumen_mensual=1 WHERE id=?',(ident,))
        db.execute('INSERT INTO auditoria(report_id,evento,fecha,archivo,detalle) VALUES(?,?,?,?,?)',(ident,'Corregido' if current else 'Importado',now,Path(path).name,json.dumps({'anterior':current['id'] if current else None,'totales':totals})))
    return ident

def selected_reports(db,start,end,grain,months=None):
    from lectura_temporal import memo
    key=('reports',start,end,grain,frozenset(months) if months is not None else None)
    chosen,days=memo(db,key,lambda:_select_reports(db,start,end,grain,months))
    # Return fresh containers so callers cannot mutate the shared selections.
    return list(chosen),set(days)

def _select_reports(db,start,end,grain,months=None):
    """Máxima cobertura de intervalos sin duplicar ni distribuir ventas."""
    from bisect import bisect_left
    from resumenes import prefer_monthly,report_days
    candidates=list(db.execute('SELECT * FROM reports WHERE activo=1 AND inicio>=? AND fin<=? ORDER BY fin,inicio,id',(start,end)))
    eligible=[]
    for report in candidates:
        if grain=='Día' and report['inicio']!=report['fin']:continue
        days=report_days(report)
        if months is not None and not all((d.year,d.month) in months for d in days):continue
        eligible.append((report,len(days)))
    ends=[r['fin'] for r,n in eligible]
    scores=[(0,0,0,0)];links=[None]
    for i,(report,n) in enumerate(eligible):
        j=bisect_left(ends,report['inicio'],0,i)
        prev=scores[j]
        score=(prev[0]+n,prev[1]+(n if report['conciliado'] else 0),prev[2]+(n if report['inicio']==report['fin'] else 0),prev[3]+report['id'])
        if score>scores[-1]:
            scores.append(score);links.append((j,report))
        else:
            scores.append(scores[-1]);links.append(None)
    chosen=[];i=len(eligible)
    while i:
        if links[i] is None:i-=1
        else:
            i,report=links[i];chosen.append(report)
    chosen.reverse()
    chosen=prefer_monthly(db,[r for r,n in eligible],chosen,grain)
    return chosen,set().union(*(report_days(r) for r in chosen)) if chosen else set()

def buckets(start,end,grain):
    d=date.fromisoformat(start);last=date.fromisoformat(end)
    while d<=last:
        if grain=='Día':a=b=d;label=d.strftime('%d/%m/%Y')
        elif grain=='Semana':a=d-timedelta(days=d.weekday());b=a+timedelta(days=6);label='Semana '+a.strftime('%d/%m/%Y')
        elif grain=='Mes':a=d.replace(day=1);b=d.replace(day=calendar.monthrange(d.year,d.month)[1]);label=d.strftime('%m/%Y')
        elif grain=='Trimestre':
            m=((d.month-1)//3)*3+1;a=date(d.year,m,1);b=date(d.year,m+2,calendar.monthrange(d.year,m+2)[1]);label=f'T{(m-1)//3+1} {d.year}'
        else:a=date(d.year,1,1);b=date(d.year,12,31);label=str(d.year)
        yield max(a,date.fromisoformat(start)),min(b,last),label
        d=b+timedelta(days=1)

def aggregate(db,start,end,grain,filters=None,months=None):
    from lectura_temporal import memo
    from filtros import filter_values
    signature=tuple(sorted((k,tuple(filter_values(v))) for k,v in (filters or {}).items() if filter_values(v)))
    key=('aggregate',start,end,grain,signature,frozenset(months) if months is not None else None)
    rows=memo(db,key,lambda:_aggregate(db,start,end,grain,filters,months))
    return [dict(row) for row in rows]

def _aggregate(db,start,end,grain,filters=None,months=None):
    results=[];filters=filters or {}
    for a,b,label in buckets(start,end,grain):
        from periodos import period_days
        requested=period_days(a.isoformat(),b.isoformat(),months)
        if not requested:continue
        reps,coverage=selected_reports(db,a.isoformat(),b.isoformat(),grain,months)
        from dias_cero import verified_zero_days,paired_zero_dates
        zero_days=verified_zero_days(db,a.isoformat(),b.isoformat(),months)-coverage
        coverage |= zero_days
        ids=[r['id'] for r in reps];values=None;precio=precio_base=None
        if ids:
            where='report_id IN ('+','.join('?' for _ in ids)+')';args=list(ids)
            from filtros import sql_filters
            where+=sql_filters(filters,args)
            from precio_ventas import totales_y_precios
            values,precio,precio_base=totales_y_precios(db,where,args)
        crossing=db.execute('SELECT COUNT(*) FROM reports WHERE activo=1 AND inicio<=? AND fin>=? AND (inicio<? OR fin>?)',(b.isoformat(),a.isoformat(),a.isoformat(),b.isoformat())).fetchone()[0]
        status=f'{len(coverage)}/{len(requested)} días'
        if any(r['resumen_mensual'] for r in reps):
            _,daily_days=selected_reports(db,a.isoformat(),b.isoformat(),'Día',months)
            daily_days |= verified_zero_days(db,a.isoformat(),b.isoformat(),months)
            from resumenes import daily_reconciliation
            mismatch=any(daily_reconciliation(db,r)[:2]==(True,False) for r in reps if r['resumen_mensual'])
            status+=f' · resumen mensual · detalle {len(daily_days)}/{len(requested)}'+(' · por conciliar' if mismatch else '')
        zero_status=''
        if not ids:
            if zero_days:
                values=(0,0,0,0);zero_status='verificado';status+=' · cero verificado'
            elif grain=='Día' and a<date.today() and not crossing:
                values=(0,0,0,0);zero_status='provisional';status+=' · sin registro (provisional)'
            else:status='Sin desglose' if crossing else 'Sin datos'
        elif zero_days:status+=f' · {len(zero_days)} día(s) con cero verificado'
        from calidad import comparison_with_zeros
        comparable,_,prior,pairs=comparison_with_zeros(db,reps,zero_days,a.isoformat(),b.isoformat(),months)
        from puntos import period_dates
        if not comparable:precio_base=None
        results.append({'periodo':label,'inicio':a.isoformat(),'fin':b.isoformat(),'unidades':values[0] if values else None,'soles':values[1]/100 if values else None,'base_unidades':values[2] if values and comparable else None,'base_soles':values[3]/100 if values and comparable else None,'precio_medio':precio,'precio_base':precio_base,'cobertura':status,'zero_status':zero_status,'fechas_actuales':period_dates(list(reps)+[{'inicio':d.isoformat(),'fin':d.isoformat()} for d in zero_days]),'fechas_base':period_dates(list(reps)+(pairs if prior else []),True) if comparable else ''})
    return results

class App:
    def __init__(self,root):
        self.root=root;self.module=MODULE;self.excel_comercial=EXCEL_COMERCIAL;self.db=database();self.collector=None;self.manual_fetch_busy=False;self.last_run=None
        root._rt_building_db=self.db
        from estados import stop_states
        stop_states(self.db)
        root.title(MODULE.ventana)
        if not getattr(root,'_rt_switching',False):
            from ventana_area import fit_window
            fit_window(root,root,1320,900,(900,520))
            if not getattr(root,'_rt_starting',False):root.state('zoomed')
        style=ttk.Style();style.theme_use('clam');style.configure('TFrame',background='#f3f5f9');style.configure('TLabel',background='#f3f5f9',font=('Segoe UI',10));style.configure('TButton',font=('Segoe UI',10),padding=8)
        style.configure('Title.TLabel',font=('Segoe UI',18,'bold'),foreground='#17315b');style.configure('Treeview',rowheight=26,font=('Segoe UI',10));style.configure('Treeview.Heading',font=('Segoe UI',10,'bold'))
        style.configure('Compact.TButton',font=('Segoe UI',10),padding=(7,4))
        frame=ttk.Frame(root,padding=8);self.frame=frame;frame.pack(fill='both',expand=True)
        header=ttk.Frame(frame);header.pack(fill='x',pady=(0,5))
        from temas import PALETTES,load_theme,VISION_MODES,load_vision
        from escala_visual import wrap_toolbar
        header_left=ttk.Frame(header);brandbar=ttk.Frame(header_left)
        brandbar.pack(side='left')
        navigation=ttk.Frame(header_left);navigation.pack(side='left',padx=(8,0))
        appearance=ttk.Frame(header)
        self.status_header=(header,header_left,appearance)
        self.status_slot=ttk.Frame(appearance,width=36,height=1)
        self.status_slot.pack(side='left')
        wrap_toolbar(header,header_left,appearance,wrapped_anchor='e')
        self.theme_choice=tk.StringVar(value=load_theme(ROOT))
        self.vision_choice=tk.StringVar(value=load_vision(ROOT))
        look_menu=tk.Menu(appearance,tearoff=False)
        theme_menu=tk.Menu(look_menu,tearoff=False)
        vision_menu=tk.Menu(look_menu,tearoff=False)
        look_menu.add_cascade(label='Tema',menu=theme_menu)
        look_menu.add_cascade(label='Visión',menu=vision_menu)
        for label in PALETTES:theme_menu.add_radiobutton(label=label,variable=self.theme_choice,value=label,command=self.apply_theme)
        for label in VISION_MODES:vision_menu.add_radiobutton(label=label,variable=self.vision_choice,value=label,command=self.apply_theme)
        self.appearance_menus=(look_menu,theme_menu,vision_menu)

        from logo_marca import MarcaLogo
        self.brand_logo=MarcaLogo(brandbar,self.module)
        self.brand_logo.pack(side='left',padx=(0,7))
        heading=ttk.Frame(brandbar);heading.pack(side='left')
        self.brand_heading=ttk.Label(heading,text=self.module.nombre,style='BrandTitle.TLabel')
        self.brand_heading.pack(anchor='w')
        picker=ttk.Frame(brandbar);picker.pack(side='left',padx=(12,0))
        self.brand_picker=picker
        selector=ttk.Menubutton(picker,text='Marcas',style='Compact.TMenubutton')
        selector.pack(side='left',padx=(0,4))
        menu=tk.Menu(selector,tearoff=False);selector.configure(menu=menu)
        for module in MODULOS:menu.add_command(label=module.nombre,command=lambda m=module.id:self.change_brand(m))
        menu.add_separator()
        menu.add_command(label='+ Añadir marca',command=self.add_module)

        style.configure('BrandTitle.TLabel',font=('Segoe UI',14,'bold'))
        style.layout('Header.TNotebook.Tab',[('null',{'sticky':'nswe'})])
        tabs=ttk.Notebook(frame,style='Header.TNotebook');tabs.pack(fill='both',expand=True);self.tabs=tabs
        self.view=ttk.Frame(tabs,padding=10);self.imports=ttk.Frame(tabs,padding=15);self.auto=ttk.Frame(tabs,padding=15);self.catalog=ttk.Frame(tabs,padding=15)
        for page,label in ((self.view,'Ventas'),(self.imports,'Importar ventas'),(self.auto,'Descargas'),(self.catalog,'Catálogo')):
            tabs.add(page,text=label)
        self.brand_menu=menu
        self.navigation= navigation
        self.build_view()
        self.build_portable_catalog()
        if EXCEL_COMERCIAL:
            tabs.hide(self.auto)
            self.build_excel_comercial_import()
            self.start_excel_comercial_period()
            self.update_button.configure(text='Subir Excel comercial',command=self.import_excel_comercial)
            self.update_options.pack_forget()
        else:
            self.build_import();self.build_auto();root.after(10000,self.tick)
        from navegacion import BrandNavigation
        self.brand_navigation=BrandNavigation(self,self.navigation,appearance)
        self.appearance_menus=(*self.appearance_menus,self.brand_menu,*self.brand_navigation.menus)
        self.refresh()
        if hasattr(self,'apply_theme'):self.apply_theme(save=False)
        root._rt_active_panel=self
        root._rt_building_db=None

    def add_module(self):
        from marca_dialogo import dialog
        m=dialog(self.root)
        if m:self.change_brand(m.id)
    def edit_module(self):
        if self.connection_busy():
            messagebox.showinfo('ByotSales','Termina o detén la conexión antes de editar la marca.',parent=self.root);return
        from marca_dialogo import dialog
        m=dialog(self.root,self.module)
        if m:self.change_brand(m.id,force=True)
    def change_brand(self, module_id,force=False):
        root=self.root
        module=INDEX[module_id]
        if (module==self.module and not force) or getattr(root,'_rt_switching',False):
            return
        if self.connection_busy():
            messagebox.showinfo('ByotSales','Termina o detén la conexión antes de cambiar de marca.',parent=root)
            return
        for window in root.winfo_children():
            if isinstance(window,tk.Toplevel):
                if window.winfo_viewable() and not window.overrideredirect():
                    messagebox.showinfo('ByotSales','Cierra el detalle abierto antes de cambiar de marca.',parent=root)
                    return
        if not self.close_idle_collector():
            messagebox.showinfo('ByotSales','La conexi\u00f3n inactiva se est\u00e1 cerrando. Vuelve a elegir la marca en unos segundos.',parent=root)
            return
        window_children=set(root.winfo_children())
        cancel_panel_callbacks(root,root.tk.call('after','info'))
        states=getattr(root,'_rt_brand_states',{})
        states[self.module.id]={
            'dates':(self.start.get(),self.end.get()),
            'price_mode':self.price_mode,
            'schedule':(self.enabled.get(),self.hour.get(),self.last_run) if hasattr(self,'enabled') else None,
        }
        root._rt_brand_states=states
        self.frame.pack_forget()
        root._rt_switching=True
        root._rt_starting=True
        try:
            activate_module(module)
            panel=type(self)(root)
            saved=states.get(module.id)
            if saved:
                panel.start.set(saved['dates'][0]);panel.end.set(saved['dates'][1])
                if panel.price_mode!=saved['price_mode']:panel.toggle_price_mode()
                else:panel.refresh()
                if saved['schedule'] and hasattr(panel,'enabled') and not force:
                    enabled,hour,last_run=saved['schedule']
                    panel.enabled.set(enabled);panel.hour.set(hour);panel.last_run=last_run
        except Exception as error:
            cancel_panel_callbacks(root,root.tk.call('after','info'))
            active=getattr(root,'_rt_active_panel',None)
            failed_db=getattr(root,'_rt_building_db',None)
            if active is not None and active is not self:active.db.close()
            elif failed_db is not None:failed_db.close()
            for widget in set(root.winfo_children())-window_children:widget.destroy()
            activate_module(self.module)
            root._rt_active_panel=self
            root._rt_building_db=None
            root.title(self.module.ventana)
            self.frame.pack(fill='both',expand=True)
            self.apply_theme(save=False)
            if hasattr(self,'enabled'):root.after(10000,self.tick)
            updater=getattr(root,'_byotsales_updater',None)
            if updater is not None:updater.owner=self;updater.restart_jobs()
            messagebox.showerror('ByotSales',f'No se pudo abrir {module.nombre}. Se conservó el panel original.\n{error}',parent=root)
        else:
            self.frame.destroy()
            self.db.close()
            for widget in window_children:
                if isinstance(widget,tk.Toplevel) and widget.winfo_exists():widget.destroy()
        finally:
            root._rt_switching=False
            root._rt_starting=False

    def start_excel_comercial_period(self):
        latest=self.db.execute('SELECT MAX(fin) FROM reports WHERE activo=1').fetchone()[0]
        if latest:
            end=date.fromisoformat(latest)
            self.start.set(end.replace(day=1).isoformat())
            self.end.set(end.isoformat())

    def build_portable_catalog(self):
        row=ttk.Frame(self.catalog);row.pack(fill='x',pady=(0,3))
        ttk.Label(row,text='Catálogo',style='Title.TLabel').pack(side='left')
        actions=ttk.Frame(row);actions.pack(side='right')
        ttk.Button(actions,style='Compact.TButton',text='Exportar catálogo para revisión',command=self.export_catalog).pack(side='left',padx=(0,6))
        ttk.Button(actions,style='Compact.TButton',text='Importar catálogo revisado (CSV)',command=self.import_catalog).pack(side='left',padx=(0,12))
        ttk.Button(actions,style='Compact.TButton',text='Exportar respaldo',command=self.export_portable_catalog).pack(side='left',padx=(0,6))
        ttk.Button(actions,style='Compact.TButton',text='Importar respaldo',command=self.import_portable_catalog).pack(side='left',padx=(0,6))
        from editor_clasificacion import ClassificationEditor
        self.catalog_editor=ClassificationEditor(self,parent=self.catalog)
    def import_portable_catalog(self):
        if self.connection_busy():messagebox.showwarning('Catálogo','Termina la actualización antes de importar el catálogo.',parent=self.root);return
        path=filedialog.askopenfilename(parent=self.root,filetypes=[('Catálogo ByotSales','*.json *.xlsx'),('Excel','*.xlsx'),('JSON','*.json')])
        if not path:return
        from catalogo_portable import read_backup,counts,import_data
        try:
            data=read_backup(path);n=counts(data)
            if not messagebox.askokcancel('Importar catálogo',f"{n['productos']} fichas, {n['reglas']} reglas y {n['tipos']} tipos. Se conservarán tus ventas y correcciones.",parent=self.root):return
            commercial=self.excel_comercial
            self.catalog_editor.run_catalog_job('Importando respaldo',lambda db:import_data(db,data,reclassificar=not commercial),lambda result:f"Respaldo importado. Clasificaciones actualizadas: {result['clasificaciones_actualizadas']}.")
        except (ValueError,OSError,sqlite3.Error,RuntimeError) as error:messagebox.showerror('Catálogo',str(error),parent=self.root)
    def export_portable_catalog(self):
        from catalogo_portable import export_data,write_backup
        path=filedialog.asksaveasfilename(parent=self.root,defaultextension='.xlsx',initialfile=self.module.id+'-catalogo.xlsx',filetypes=[('Excel editable','*.xlsx'),('JSON portable','*.json')])
        if not path:return
        try:
            write_backup(path,export_data(self.db))
            messagebox.showinfo('Respaldo listo','Incluye únicamente fichas y clasificaciones. Consérvalo en privado.',parent=self.root)
        except (ValueError,OSError,sqlite3.Error) as error:messagebox.showerror('Catálogo',str(error),parent=self.root)
    def build_excel_comercial_import(self):
        ttk.Label(self.imports,text='Importar ventas de Excel',style='Title.TLabel').pack(anchor='w',pady=(0,8))
        ttk.Label(self.imports,text='Usa el Excel comercial compatible (.xlsx). Puedes dejar LÍNEA y MARCA vacías. Las filas con MARCA deben coincidir con el nombre del módulo. Cada marca mantiene sus datos separados.',wraplength=700).pack(anchor='w',pady=(0,14))
        ttk.Button(self.imports,text='Subir Excel comercial',command=self.import_excel_comercial).pack(anchor='w')

    def import_excel_comercial(self):
        file=filedialog.askopenfilename(parent=self.root,filetypes=[('Excel comercial','*.xlsx')])
        if not file:return
        from importador_excel import sc_import
        try:
            source=Path(file)
            info=sc_import(source,DB,only_preview=True,brand=self.module.nombre)
            summary=(f"{info['desde']} a {info['hasta']}\n"
                     f"Días nuevos: {info['nuevos']} · Días ya guardados: {info['existentes']}\n"
                     f"Días con diferencias por tienda/SKU: {info['difieren']}\n"
                     f"Días bloqueados por reportes de intervalos: {info['bloqueados']}\n"
                     f"Filas con línea reconocida: {info['inferidas']} · Sin clasificar: {info['sin_linea']}")
            replace=False
            if info['difieren']:
                periods=', '.join(info['corregibles'][:12]) + ('…' if len(info['corregibles'])>12 else '')
                replace=messagebox.askyesno('Revisión de ventas Excel',summary+f"\n\nFechas modificadas: {periods}. ¿Quieres reemplazar estos días conservando las versiones anteriores? Confirma SOLO si el Excel contiene sus ventas completas.",parent=self.root)
            if not info['nuevos'] and not replace:
                messagebox.showinfo('Sin cambios aplicados',summary,parent=self.root);return
            if info['marca_vacia']:
                summary+=f"\n\nHay {info['marca_vacia']} filas con MARCA vacía. Confirma que el Excel contiene ventas de esta marca."
            summary+=f"\n\nSe guardarán {info['nuevos']} días nuevos y {info['difieren'] if replace else 0} correcciones; se conservarán las versiones anteriores."
            if not messagebox.askokcancel('Confirmar importación Excel',summary,parent=self.root):return
            result=sc_import(source,DB,replace_existing=replace,expected_digest=info['sha256_fuente'],brand=self.module.nombre)
            self.start_excel_comercial_period()
            self.refresh()
            messagebox.showinfo(self.module.nombre,f"Días nuevos: {result['nuevos']} · Correcciones: {result['corregidos']} · Bases históricas completadas: {result['bases_actualizadas']}. Se conservaron las versiones anteriores.",parent=self.root)
        except Exception as error:
            messagebox.showerror(self.module.nombre,str(error),parent=self.root)

    def build_view(self):
        bar=ttk.Frame(self.view);bar.pack(fill='x');self.start=tk.StringVar(value=date.today().replace(day=1).isoformat());self.end=tk.StringVar(value=(date.today()-timedelta(days=1)).isoformat());self.grain=tk.StringVar(value='Mes')
        for label,var,width in [('Desde',self.start,12),('Hasta',self.end,12)]:
            ttk.Label(bar,text=label).pack(side='left',padx=4);ttk.Entry(bar,textvariable=var,width=width).pack(side='left')
        ttk.Combobox(bar,textvariable=self.grain,values=['Día','Semana','Mes','Trimestre','Año'],state='readonly',width=13).pack(side='left',padx=10)
        ttk.Button(bar,text='Actualizar',command=self.refresh).pack(side='left');ttk.Button(bar,text='Exportar CSV',command=self.export).pack(side='left',padx=5)
        filters=ttk.Frame(self.view);filters.pack(fill='x',pady=12);self.filters={};self.filter_boxes={}
        for idx,(col,label) in enumerate([('tienda','Tienda'),('linea','Línea oficial'),('temporada','Temporada'),('sku_padre','SKU padre'),('categoria','Categoría inferida'),('modelo','Modelo'),('talla','Talla'),('color','Color')]):
            sub=ttk.Frame(filters);sub.grid(row=idx//4,column=idx%4,padx=(0,20),pady=3,sticky='w');ttk.Label(sub,text=label).pack(anchor='w');v=tk.StringVar(value='Todas');self.filters[col]=v
            box=ttk.Combobox(sub,textvariable=v,values=['Todas'],width=17,state='readonly');box.pack();box.bind('<<ComboboxSelected>>',lambda e:self.refresh());self.filter_boxes[col]=box
        self.summary=tk.StringVar();ttk.Label(self.view,textvariable=self.summary,font=('Segoe UI',14,'bold')).pack(anchor='w',pady=8)
        self.canvas=tk.Canvas(self.view,height=175,bg='white',highlightthickness=0);self.canvas.pack(fill='x',pady=8);self.canvas.bind('<Configure>',lambda e:self.draw())
        table=ttk.Frame(self.view);table.pack(fill='both',expand=True)
        self.grid=ttk.Treeview(table,columns=('periodo','unidades','soles','cobertura'),show='headings',height=6)
        for c,title,width in [('periodo','Periodo',250),('unidades','Unidades',130),('soles','Venta neta (S/)',170),('cobertura','Cobertura',220)]:self.grid.heading(c,text=title);self.grid.column(c,width=width,anchor='w' if c in ('periodo','cobertura') else 'e')
        self.grid.pack(side='left',fill='both',expand=True)
        scroll=ttk.Scrollbar(table,orient='vertical',command=self.grid.yview);scroll.pack(side='right',fill='y');self.grid.configure(yscrollcommand=scroll.set)
        ttk.Label(self.view,text='Cero verificado si Oechsle confirma ausencia de ventas; días pendientes muestran cero provisional. No se distribuyen reportes acumulados.',wraplength=1050).pack(anchor='w',pady=10)

    def build_import(self):
        box=ttk.Frame(self.imports);box.pack(fill='x');self.file=tk.StringVar()
        ttk.Entry(box,textvariable=self.file,width=75).pack(side='left',fill='x',expand=True);ttk.Button(box,text='Elegir ZIP o Excel',command=self.pick).pack(side='left',padx=8)
        dates=ttk.Frame(self.imports);dates.pack(fill='x',pady=15);self.dates=[]
        for label,default in [('Inicio de ventas',(date.today()-timedelta(days=1)).isoformat()),('Fin de ventas',(date.today()-timedelta(days=1)).isoformat()),('Inicio base (opcional)',''),('Fin base (opcional)','')]:
            item=ttk.Frame(dates);item.pack(side='left',padx=(0,18));ttk.Label(item,text=label).pack(anchor='w');v=tk.StringVar(value=default);self.dates.append(v);ttk.Entry(item,textvariable=v,width=20).pack()
        ttk.Label(self.imports,text='Ventas: fechas AAAA-MM-DD elegidas en el portal. Ficha y jerarquía: se reconocen automáticamente y no usan estas fechas.',wraplength=1000).pack(anchor='w')
        ttk.Button(self.imports,text='Importar y limpiar',command=self.do_import).pack(anchor='w',pady=12)
        self.reports=ttk.Treeview(self.imports,columns=('id','desde','hasta','filas','estado'),show='headings',height=9)
        for c,title,width in [('id','Reporte y versión',160),('desde','Desde',120),('hasta','Hasta',120),('filas','Registros',100),('estado','Clasificación por revisar',220)]:self.reports.heading(c,text=title);self.reports.column(c,width=width)
        self.reports.pack(fill='both',expand=True)
        self.master_summary=tk.StringVar();ttk.Label(self.imports,textvariable=self.master_summary,wraplength=1000).pack(anchor='w',pady=8)
        ttk.Label(self.imports,text='Tu Excel anterior se conserva como referencia: sus fechas añadidas manualmente no se incorporan como ventas diarias.',wraplength=1000).pack(anchor='w',pady=12)

    def build_auto(self):
        account=ttk.LabelFrame(self.auto,text='Configurar una vez para actualizar con un clic',padding=10);account.pack(fill='x',pady=(0,12))
        self.account_user=tk.StringVar();self.account_password=tk.StringVar();self.account_status=tk.StringVar(value='Cuenta aún no configurada')
        ttk.Label(account,text='Correo de Oechsle').grid(row=0,column=0,sticky='w');ttk.Entry(account,textvariable=self.account_user,width=32).grid(row=1,column=0,padx=(0,15))
        ttk.Label(account,text='Contraseña').grid(row=0,column=1,sticky='w');ttk.Entry(account,textvariable=self.account_password,show='●',width=28).grid(row=1,column=1,padx=(0,15))
        ttk.Button(account,text='Guardar cuenta en Windows',command=self.save_account).grid(row=1,column=2)
        ttk.Label(account,textvariable=self.account_status).grid(row=2,column=0,columnspan=3,sticky='w',pady=(6,0))
        ttk.Label(account,text='Se guarda en el Administrador de credenciales de esta cuenta de Windows. No se incluye en exportaciones ni en el paquete del programa.',wraplength=980).grid(row=3,column=0,columnspan=3,sticky='w',pady=(4,0))
        try:
            from cuenta_windows import leer
            saved=leer(self.module.id,self.module.legacy and not self.module.carpeta)
            if saved:self.account_user.set(saved['usuario']);self.account_status.set('Cuenta configurada. Puedes usar Actualizar Oechsle.');saved=None
        except OSError:self.account_status.set('Para configurar el acceso, abre el programa directamente desde el Explorador de Windows.')
        ttk.Label(self.auto,text='Descargar cada día permite ver todas las escalas',font=('Segoe UI',14,'bold')).pack(anchor='w',pady=(0,10))
        ttk.Label(self.auto,text='1. Guarda tu cuenta una sola vez en Windows.\n2. En Ventas y tendencias, pulsa Actualizar Oechsle.\n3. El programa inicia sesión, cierra los anuncios informativos en secuencia y descarga y valida cada día. Después actualiza los gráficos y los KPI.',wraplength=1030).pack(anchor='w')
        ttk.Button(self.auto,text='Abrir conexión con Oechsle',command=self.open_collector).pack(anchor='w',pady=12)
        self.fetch_start=tk.StringVar(value=(date.today()-timedelta(days=1)).isoformat());self.fetch_end=tk.StringVar(value=self.fetch_start.get());row=ttk.Frame(self.auto);row.pack(anchor='w')
        for label,var in [('Desde',self.fetch_start),('Hasta',self.fetch_end)]:ttk.Label(row,text=label).pack(side='left',padx=5);ttk.Entry(row,textvariable=var,width=14).pack(side='left')
        ttk.Button(row,text='Descargar días',command=self.fetch).pack(side='left',padx=10)
        self.enabled=tk.BooleanVar(value=bool(self.module.hora_programada));self.hour=tk.StringVar(value=self.module.hora_programada or '08:00');ttk.Checkbutton(self.auto,text='Descargar ayer automáticamente mientras el programa esté abierto',variable=self.enabled).pack(anchor='w',pady=(20,5))
        sub=ttk.Frame(self.auto);sub.pack(anchor='w');ttk.Label(sub,text='Hora de esta PC (HH:MM)').pack(side='left');ttk.Entry(sub,textvariable=self.hour,width=8).pack(side='left',padx=10)
        ttk.Label(self.auto,text='El acceso automático usa la cuenta guardada en Windows. La programación es opcional y requiere que el programa y la PC permanezcan abiertos.',wraplength=1030).pack(anchor='w',pady=15)
        self.log=tk.Text(self.auto,height=12,font=('Consolas',10),wrap='word');self.log.pack(fill='both',expand=True)
        self.log.insert('end','Pulsa Actualizar Oechsle para descargar y validar los datos en segundo plano.\n')

    def pick(self):
        p=filedialog.askopenfilename(filetypes=[('Reportes Oechsle','*.zip *.xls *.xlsx')]);self.file.set(p or self.file.get())

    def save_account(self):
        try:
            from cuenta_windows import guardar
            guardar(self.account_user.get(),self.account_password.get(),self.module.id);self.account_password.set('');self.account_status.set('Cuenta guardada en Windows. El botón Actualizar Oechsle iniciará sesión automáticamente.')
            messagebox.showinfo('Cuenta configurada','Cuenta guardada en el Administrador de credenciales de Windows. Ya puedes actualizar con un clic.')
        except Exception as e:
            self.account_password.set('')
            messagebox.showerror('Configurar cuenta',str(e))

    def account(self):
        from cuenta_windows import leer
        saved=leer(self.module.id,self.module.legacy and not self.module.carpeta)
        if not saved:
            from renovar_acceso import MissingOechsleAccount
            raise MissingOechsleAccount('Configura el acceso de Oechsle para esta marca.')
        saved['proveedor']=self.portal_supplier() or self.module.proveedor_codigo
        return saved

    def portal_supplier(self):
        p=self.module.root/'datos'/'proveedor_oechsle.json'
        if not p.exists():return ''
        data=json.loads(p.read_text(encoding='utf8'))
        value=str(data.get('huella',''))
        if not re.fullmatch(r'[0-9a-f]{64}',value):raise ValueError('Identidad de proveedor local inválida.')
        return value

    def verify_portal_supplier(self,event):
        value=str(event.get('proveedor',''))
        if not re.fullmatch(r'[0-9a-f]{64}',value):raise ValueError('Falta confirmar el proveedor del reporte.')
        previous=self.portal_supplier()
        if previous and previous!=value:raise ValueError('Proveedor distinto al registrado en esta marca. No se importó el reporte.')
        return value

    def remember_portal_supplier(self,value):
        p=self.module.root/'datos'/'proveedor_oechsle.json';p.parent.mkdir(parents=True,exist_ok=True)
        if not p.exists():
            tmp=p.with_suffix('.tmp');tmp.write_text(json.dumps({'huella':value}),encoding='utf8');tmp.replace(p)

    def do_import(self):
        try:
            rows=load_rows(self.file.get());header=[norm(x) for x in rows[0]]
            if (len(header)>=25 and 'EAN' in header[2]) or (len(header)>=7 and 'CATEGORIA' in header[6]):
                kind,count=import_master(self.db,self.file.get());message=f'{kind}: {count:,} productos importados.'
            else:
                result=import_report(self.db,self.file.get(),*[v.get().strip() for v in self.dates]);message='Reporte importado. Pendiente de conciliación con Oechsle.' if result else 'Este archivo ya estaba importado; no se duplicó.'
            self.refresh();messagebox.showinfo('Importación',message)
        except Exception as e:messagebox.showerror('Revisar importación',str(e))

    def refresh(self):
        try:
            a=iso(self.start.get());b=iso(self.end.get())
            if a>b:raise ValueError('Revisa el intervalo de fechas.')
            if (date.fromisoformat(b)-date.fromisoformat(a)).days>3700:raise ValueError('Elige como máximo diez años.')
            months=self.report_months() if hasattr(self,'report_months') else None
            from filtros_vinculados import refresh_linked_filters
            refresh_linked_filters(self,a,b,months)
            self.results=aggregate(self.db,a,b,self.grain.get(),{k:v.get() for k,v in self.filters.items()},months)
            if not hasattr(self,'detail_grain'):
                self.grid.delete(*self.grid.get_children())
                for r in self.results:self.grid.insert('', 'end', values=(r['periodo'],'—' if r['unidades'] is None else f"{r['unidades']:,.0f}",'—' if r['soles'] is None else f"{r['soles']:,.2f}",r['cobertura']))
            known=[r for r in self.results if r['soles'] is not None]
            self.summary.set(f"Venta observada: S/ {sum(r['soles'] for r in known):,.2f}     Unidades: {sum(r['unidades'] for r in known):,.0f}" if known else 'No hay datos con ese nivel de detalle para este periodo.')
            if not EXCEL_COMERCIAL:
                self.reports.delete(*self.reports.get_children())
                for r in self.db.execute("SELECT r.id,r.inicio,r.fin,r.activo,COUNT(v.sku) n,SUM(CASE WHEN v.sku IS NOT NULL AND v.revision!='Catálogo revisado' THEN 1 ELSE 0 END) pendientes FROM reports r LEFT JOIN ventas v ON r.id=v.report_id GROUP BY r.id ORDER BY r.inicio,r.id DESC"):
                    self.reports.insert('','end',values=(str(r['id'])+(' · vigente' if r['activo'] else ' · anterior'),r['inicio'],r['fin'],r['n'],r['pendientes']))
                master=self.db.execute('SELECT COUNT(*),COUNT(linea),COUNT(DISTINCT sku_padre) FROM productos').fetchone()
                missing=self.db.execute('SELECT COUNT(DISTINCT v.sku) FROM ventas v LEFT JOIN productos p ON v.sku=p.sku WHERE p.sku IS NULL').fetchone()[0]
                self.master_summary.set(f'Maestro: {master[0]:,} SKU · Ficha: {master[1]:,} SKU · {master[2]:,} familias · SKU vendidos sin maestro: {missing}')
            self.draw()
            return True
        except Exception as e:
            messagebox.showerror('Revisar filtros',str(e))
            return False

    def draw(self):
        c=self.canvas;c.delete('all');rows=getattr(self,'results',[]);w=max(c.winfo_width(),600);h=max(c.winfo_height(),175);left=75;right=w-25
        values=[r['soles'] for r in rows if r['soles'] is not None]
        if not values:c.create_text(w/2,95,text='Faltan reportes diarios o del periodo elegido',fill='#65718a',font=('Segoe UI',12));return
        low=min(0,min(values));high=max(0,max(values));span=high-low or 1
        y=lambda v:h-35-(v-low)/span*(h-65)
        for v in (low,(low+high)/2,high):c.create_line(left,y(v),right,y(v),fill='#e5e9ef');c.create_text(left-8,y(v),text=f'{v:,.0f}',anchor='e',fill='#65718a')
        prev=None
        for i,r in enumerate(rows):
            x=left+(right-left)*(i/(len(rows)-1) if len(rows)>1 else .5)
            if r['soles'] is None:prev=None;continue
            yy=y(r['soles'])
            if prev:c.create_line(*prev,x,yy,fill='#2359ab',width=3)
            c.create_oval(x-4,yy-4,x+4,yy+4,fill='#2359ab',outline='')
            if len(rows)<14 or i%max(1,len(rows)//8)==0:c.create_text(x,h-15,text=r['periodo'],fill='#65718a',font=('Segoe UI',9))
            prev=(x,yy)

    def export(self):
        p=filedialog.asksaveasfilename(defaultextension='.csv',initialfile='ventas_ByotSales.csv')
        if p:
            with open(p,'w',encoding='utf-8-sig',newline='') as f:
                months=self.report_months() if hasattr(self,'report_months') else None
                names=', '.join(f'{y}-{m:02d}' for y,m in sorted(months)) if months else 'Todos dentro del rango'
                rows=getattr(self,'detail_results',self.results)
                fields=['periodo','inicio','fin','meses_incluidos','unidades','soles','base_unidades','base_soles','precio_medio','precio_base','cobertura','zero_status','fechas_actuales','fechas_base','base_inicio','base_fin','base_cobertura']
                out=csv.DictWriter(f,fieldnames=fields);out.writeheader();out.writerows({k:csv_safe(dict(r,meses_incluidos=names).get(k)) for k in fields} for r in rows)
            messagebox.showinfo('Exportación','CSV guardado. Puedes abrirlo en Excel.')

    def export_catalog(self):
        p=filedialog.asksaveasfilename(defaultextension='.csv',initialfile='catalogo_ByotSales.csv')
        if p:
            with open(p,'w',encoding='utf-8-sig',newline='') as f:
                out=csv.writer(f);out.writerow(['sku','descripcion','categoria','modelo','talla','color'])
                out.writerows(tuple(csv_safe(v) for v in row) for row in self.db.execute('SELECT sku,descripcion,categoria,modelo,talla,color FROM (SELECT v.*,ROW_NUMBER() OVER(PARTITION BY v.sku ORDER BY r.activo DESC,v.report_id DESC,v.descripcion) position FROM ventas v JOIN reports r ON r.id=v.report_id) WHERE position=1 ORDER BY sku'))

    def import_catalog(self):
        p=filedialog.askopenfilename(filetypes=[('Catálogo CSV','*.csv')])
        if not p:return
        try:
            with open(p,encoding='utf-8-sig',newline='') as f:rows=list(csv.DictReader(f))
            if not rows or not {'sku','categoria','modelo','talla','color'}<=set(rows[0]):raise ValueError('Usa las columnas del catálogo exportado.')
            from clasificacion import save_overrides
            self.catalog_editor.run_catalog_job('Importando catálogo revisado',lambda db:save_overrides(db,rows),lambda count:f'Catálogo importado. Clasificaciones actualizadas: {count}.')
        except Exception as e:messagebox.showerror('Revisar catálogo',str(e))

    def open_classification(self):
        self.tabs.select(self.catalog)
        self.catalog_editor.refresh_if_changed()

    def connection_busy(self):
        return bool(getattr(self,'updating',False) or getattr(self,'manual_fetch_busy',False) or getattr(self,'catalog_busy',False))

    def close_idle_collector(self):
        # The process can remain alive between jobs. Close its input so Node
        # releases Chromium normally, without interrupting a download.
        if self.connection_busy():return False
        proc=self.collector
        if proc and proc.poll() is None:
            import subprocess
            try:
                if proc.stdin and not proc.stdin.closed:proc.stdin.close()
            except OSError:pass
            try:proc.wait(timeout=3)
            except subprocess.TimeoutExpired:return False
        self.collector=None
        self.collector_stopping=False
        return True

    def request_credential_renewal(self,kind,retry=None):
        from renovar_acceso import show_renewal
        show_renewal(self,kind,retry)

    def handle_credential_failure(self,kind):
        from renovar_acceso import KINDS
        if kind not in KINDS or kind=='missing':return False
        # No retry is started until the user explicitly saves the requested fields.
        retry=getattr(self,'_credential_retry',None);self._credential_retry=None
        self.manual_fetch_busy=False;self.updating=False
        job=getattr(self,'comparison_job',None)
        if job is not None:
            self.comparison_job=None;job.running=False
            if job.win.winfo_exists():
                job.download_button.configure(state='normal');job.view_button.configure(state='normal')
                job.message.set('Acceso rechazado. Los reportes anteriores se conservan.')
        if hasattr(self,'update_button'):self.update_button.configure(state='normal',text='Actualizar Oechsle')
        if hasattr(self,'update_running_menu'):self.update_running_menu.unpost()
        if getattr(self,'update_summary',None) is not None:
            self.refresh_progress(finished=True,interrupted=True);self.update_summary=None
        from estados import stop_states
        stop_states(self.db)
        if hasattr(self,'update_period_states'):self.update_period_states()
        if hasattr(self,'send_live_view'):self.send_live_view(False)
        # Force a new browser session after an explicit rejection.
        if not self.close_idle_collector():self.collector_stopping=True
        text='Oechsle rechazó el acceso. Los datos anteriores se conservan.'
        self.status.set(text)
        if hasattr(self,'account_status'):self.account_status.set('Acceso pendiente de actualizar.')
        if hasattr(self,'log'):self.log.insert('end',text+'\n');self.log.see('end')
        self.request_credential_renewal(kind,retry)
        return True

    def _collector_event(self,proc,line):
        if proc is self.collector and getattr(self.root,'_rt_active_panel',None) is self:
            try:event=json.loads(line)
            except (ValueError,TypeError):event={}
            if isinstance(event,dict) and event.get('fin') and self.handle_credential_failure(event.get('acceso_error')):return
            if isinstance(event,dict) and event.get('fin'):self._credential_retry=None
            self.receive(line)

    def _collector_ended(self,proc):
        if proc is self.collector and getattr(self.root,'_rt_active_panel',None) is self:
            if self.manual_fetch_busy:
                self.manual_fetch_busy=False
                self.status.set('La conexi\u00f3n se cerr\u00f3. Los reportes guardados se conservan.')

    def open_collector(self):
        import subprocess,threading
        if self.collector and self.collector.poll() is None:
            if getattr(self,'collector_stopping',False):
                self.collector.terminate()
                try:self.collector.wait(timeout=3)
                except subprocess.TimeoutExpired:self.collector.kill()
            else:return
        from entorno import node_runtime
        node=node_runtime(INSTALL)
        if not node.exists():messagebox.showerror('Conexión','No se encontró el componente de navegador de esta PC.');return
        self.collector=subprocess.Popen([str(node),str(PROGRAM/'descargar.mjs')],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,encoding='utf-8',creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        self.collector_stopping=False
        proc=self.collector
        def read():
            try:
                for line in proc.stdout:self.root.after(0,self._collector_event,proc,line.strip())
            except (RuntimeError,tk.TclError,ValueError,OSError):pass
            finally:
                try:self.root.after(0,self._collector_ended,proc)
                except (RuntimeError,tk.TclError):pass
        threading.Thread(target=read,daemon=True).start()

    def receive(self,line):
        self.last_import_result=None
        self.last_unavailable_result=None
        try:
            event=json.loads(line)
            if event.get('fin'):self.manual_fetch_busy=False
            if event.get('vista_png'):
                handler=getattr(self,'show_live_frame',None)
                try:
                    if handler:handler(event['vista_png'])
                except Exception:pass
                return None
            from estados import set_state
            task=event.get('periodo')
            if task and event.get('estado'):set_state(self.db,iso(task['inicio']),iso(task['fin']),event['estado'])
            if event.get('sin_datos'):
                supplier=self.verify_portal_supplier(event)
                day=iso(event['sin_datos']);now=datetime.now().isoformat(timespec='seconds');evidence=Path(event['evidencia']).name
                existing=self.db.execute('SELECT id FROM reports WHERE activo=1 AND inicio=? AND fin=?',(day,day)).fetchone()
                if existing and self.db.execute('SELECT 1 FROM ventas WHERE report_id=? AND (unidades<>0 OR centimos<>0 OR base_unidades<>0 OR base_centimos<>0) LIMIT 1',(existing['id'],)).fetchone():
                    with self.db:self.db.execute('INSERT INTO auditoria(report_id,evento,fecha,archivo,detalle) VALUES(?,?,?,?,?)',(existing['id'],'Conflicto de consulta cero',now,evidence,json.dumps({'dia':day,'motivo':event['motivo']})))
                    raise ValueError('Oechsle informó cero pero hay un reporte vigente con movimientos; se conserva el anterior y el día queda pendiente de revisar.')
                with self.db:
                    self.db.execute('INSERT OR REPLACE INTO consultas_sin_datos VALUES(?,?,?,?)',(day,now,event['motivo'],evidence))
                    self.db.execute('INSERT INTO auditoria(evento,fecha,archivo,detalle) VALUES(?,?,?,?)',('Sin datos disponibles',now,evidence,json.dumps({'dia':day,'motivo':event['motivo']})))
                self.remember_portal_supplier(supplier)
                self.last_unavailable_result=day
                from dias_cero import verified_zero_days
                set_state(self.db,day,day,'Listo · cero verificado' if verified_zero_days(self.db,day,day) else 'Sin datos en Oechsle')
                self.refresh()
            if event.get('archivo'):
                supplier=self.verify_portal_supplier(event)
                monthly=event.get('tipo')=='Mensual'
                result=import_report(self.db,event['archivo'],event['fecha'],event.get('hasta',event['fecha']),event['base'],event.get('base_hasta',event['base']),event.get('totales'),resumen_mensual=monthly);self.remember_portal_supplier(supplier);self.refresh()
                self.last_import_result={'fecha':event['fecha'],'cambio':bool(result),'mensual':monthly,'hasta':event.get('hasta',event['fecha'])}
                set_state(self.db,event['fecha'],event.get('hasta',event['fecha']),'Listo · actualizado' if result else 'Listo · sin cambios')
                event['mensaje']=event['fecha']+(': actualizado y validado' if result else ': verificado, sin cambios')
            text=event.get('mensaje',line)
        except Exception as e:
            if 'task' in locals() and task:
                try:set_state(self.db,task['inicio'],task['fin'],'Error')
                except Exception:pass
            text='Revisar: '+str(e)+' · '+line
        self.log.insert('end',text+'\n');self.log.see('end')
        try:
            folder=ROOT/'datos';folder.mkdir(exist_ok=True)
            with (folder/'registro_actualizacion.log').open('a',encoding='utf-8') as log:log.write(datetime.now().isoformat(timespec='seconds')+' '+text+'\n')
        except OSError:pass
        return text

    def stop_update(self):
        self.update_cancelled=True
        self.collector_stopping=True
        if self.collector and self.collector.poll() is None:
            try:self.collector.stdin.write(json.dumps({'cancelar':True})+'\n');self.collector.stdin.flush()
            except OSError:pass
        if getattr(self,'updating',False) and hasattr(self,'update_button'):
            self.update_button.configure(state='disabled',text='DETENIENDO…')
        if hasattr(self,'status'):self.status.set('Deteniendo la conexión. Los datos validados se conservan.')

    def fetch(self):
        if self.connection_busy():
            messagebox.showinfo('ByotSales','Ya hay una consulta en curso.',parent=self.root);return
        try:
            a=iso(self.fetch_start.get());b=iso(self.fetch_end.get())
            if a>b or (date.fromisoformat(b)-date.fromisoformat(a)).days>365:raise ValueError('Elige de 1 a 366 días por solicitud.')
            access=self.account()
            if not self.collector or self.collector.poll() is not None or self.collector_stopping:self.open_collector()
            if not self.collector or self.collector.poll() is not None:return
            from archivos import raw_reports_folder
            self._credential_retry=self.fetch
            self.collector.stdin.write(json.dumps({'desde':a,'hasta':b,'carpeta':str(raw_reports_folder(ROOT)),'acceso':access})+'\n');self.collector.stdin.flush()
            self.manual_fetch_busy=True
        except Exception as e:
            from renovar_acceso import MissingOechsleAccount
            if isinstance(e,MissingOechsleAccount):self.request_credential_renewal('missing',self.fetch)
            else:messagebox.showerror('Descarga',str(e))

    def tick(self):
        now=datetime.now()
        if not self.connection_busy() and not getattr(self,'credential_dialog',None) and self.enabled.get() and now.strftime('%H:%M')==self.hour.get() and self.last_run!=now.date():
            self.last_run=now.date()
            if hasattr(self,'update_reports'):self.update_reports(scheduled=True)
            else:
                yesterday=(now.date()-timedelta(days=1)).isoformat();self.fetch_start.set(yesterday);self.fetch_end.set(yesterday);self.fetch()
        self.root.after(15000,self.tick)

def run_window():
    from visual import visual_class
    import sys
    root=tk.Tk()
    root.withdraw()
    if MODULE is None:
        from marca_dialogo import dialog
        m=dialog(root,welcome=True)
        if m is None:root.destroy();return
        activate_module(m)
    root._rt_starting=True
    from temas import load_theme,load_vision,palette_for
    palette=palette_for(load_theme(ROOT),load_vision(ROOT))
    root.configure(background=palette['bg'])
    root.attributes('-alpha',0.0)
    root.iconbitmap(str(PROGRAM/'RTModa-logo.ico'))
    instance=visual_class(App)(root)
    root.update_idletasks()
    root.state('zoomed')
    root.update_idletasks()
    instance.draw()
    root.update_idletasks()
    def reveal():
        instance.draw()
        root.update_idletasks()
        root._rt_starting=False
        root.attributes('-alpha',1.0)
    root.after(100,reveal)
    def close_window():
        active=getattr(root,'_rt_active_panel',instance)
        if active.connection_busy():
            messagebox.showinfo('ByotSales','Espera a que termine la operaci\u00f3n en curso antes de cerrar.',parent=root);return
        if not active.close_idle_collector():
            messagebox.showinfo('ByotSales','La conexi\u00f3n se est\u00e1 cerrando. Intenta nuevamente.',parent=root);return
        updater=getattr(root,'_byotsales_updater',None)
        if updater is not None:updater.stop()
        cancel_panel_callbacks(root,root.tk.call('after','info'))
        active.db.close();root.destroy()
    root.protocol('WM_DELETE_WINDOW',close_window)
    if '--configurar-cuenta' in sys.argv and not EXCEL_COMERCIAL:instance.tabs.select(instance.auto)
    if '--actualizar' in sys.argv and not EXCEL_COMERCIAL:root.after(1200,instance.update_reports)
    from keyboard_nav import install
    install(root)
    root.mainloop()

def main():
    from instancia import SingleInstance,activate_existing
    guard=SingleInstance()
    try:
        if not guard.acquired:
            activate_existing()
            return
        run_window()
    finally:
        guard.close()

if __name__=='__main__':
    sys.modules['app']=sys.modules[__name__]
    main()
