import contextlib,sqlite3,hashlib,json,shutil
from collections import defaultdict
from datetime import date,datetime,timedelta
from decimal import Decimal,ROUND_HALF_UP
import re,zipfile,xml.etree.ElementTree as ET

def sc_number(text):
    s=str(text or "0").strip().replace(" ","")
    if "," in s:
        s=s.replace(".","").replace(",",".") if s.rfind(",")>s.rfind(".") else s.replace(",","")
    d=Decimal(s)
    if not d.is_finite():raise ValueError("Hay un importe o cantidad no válido.")
    return d

def sc_date(v,base):
    try:return date.fromisoformat(v[:10]).isoformat()
    except ValueError:pass
    for fmt in ("%d/%m/%Y","%d-%m-%Y"):
        try:return datetime.strptime(v.split(" ")[0],fmt).date().isoformat()
        except ValueError:pass
    result=base+timedelta(days=int(sc_number(v)))
    if not 2000<=result.year<=2100:raise ValueError("Fecha fuera del rango esperado.")
    return result.isoformat()

def sc_xlsx(path):
    ns="{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
    columns="FAC_CODDOC FAC_SERIE FAC_DOCUM MOV_FECHA ART_CODIGO COL_CODIGO COL_NOMBRE TAL_CODIGO ART_NOMBRE LINEA MOM_CANT MOV_MONEDA MOM_VALOR MOM_PUNIT PARCIAL DESCUENTO MARCA".split()
    required=set(columns)-{"LINEA","MARCA","MOM_PUNIT","PARCIAL","DESCUENTO"}
    if not 0<path.stat().st_size<=100_000_000:raise ValueError("El Excel debe pesar como máximo 100 MB.")
    with zipfile.ZipFile(path) as z:
        files=z.infolist()
        if len(files)>2048 or len({m.filename for m in files})!=len(files):raise ValueError("Excel ambiguo o con demasiados archivos.")
        if any(m.flag_bits&1 for m in files):raise ValueError("El Excel no puede estar cifrado.")
        if sum(m.file_size for m in files)>400_000_000:raise ValueError("El Excel supera 400 MB descomprimidos.")
        if z.getinfo("xl/workbook.xml").file_size>2_000_000:raise ValueError("Metadatos de Excel demasiado grandes.")
        row_count=0
        info=ET.fromstring(z.read("xl/workbook.xml"))
        options=info.find(ns+"workbookPr")
        base=date(1904,1,1) if options is not None and options.get("date1904") in ("1","true") else date(1899,12,30)
        strings=[]
        if "xl/sharedStrings.xml" in z.namelist():
            with z.open("xl/sharedStrings.xml") as f:
                for _,el in ET.iterparse(f,events=("end",)):
                    if el.tag==ns+"si":
                        strings.append("".join(x.text or "" for x in el.iter(ns+"t")))
                        if len(strings)>1_000_000:raise ValueError("Excel con demasiados textos compartidos.")
                        el.clear()
        sheets=sorted(n for n in z.namelist() if re.fullmatch(r"xl/worksheets/sheet\d+\.xml",n))
        if not sheets:raise ValueError("El archivo no contiene hojas Excel.")
        found=False
        for sheet in sheets:
            mapping=None
            with z.open(sheet) as f:
                block=None
                for event,el in ET.iterparse(f,events=("start","end")):
                    if event=="start" and el.tag==ns+"sheetData":block=el
                    if event!="end" or el.tag!=ns+"row":continue
                    row_count+=1
                    if row_count>500_000:raise ValueError("Excel supera 500 000 filas.")
                    values={}
                    for c in el:
                        if c.tag!=ns+"c":continue
                        col=re.match(r"[A-Z]+",c.get("r",""))
                        if not col or (mapping is not None and col[0] not in mapping):continue
                        v=c.findtext(ns+"v","")
                        if c.get("t")=="s" and v:
                            ix=int(v)
                            if not 0<=ix<len(strings):raise ValueError("Índice de texto Excel inválido.")
                            v=strings[ix]
                        if c.get("t")=="inlineStr":v="".join(x.text or "" for x in c.iter(ns+"t"))
                        values[col[0]]=v.strip()
                    ordrow=el.get("r","?")
                    if block is not None:block.remove(el)
                    el.clear()
                    if mapping is None:
                        if required.issubset({v.upper() for v in values.values()}):
                            mapping={k:v.upper() for k,v in values.items() if v.upper() in columns};found=True
                        elif ordrow.isdecimal() and int(ordrow)>=30:break
                    elif any(values.values()):
                        yield base,ordrow,{v:values.get(k,"") for k,v in mapping.items()}
        if not found:raise ValueError("No encontré la cabecera del Excel base compatible.")

def actual_rows(db,ident):
    # El reporte contiene también variantes que solo existieron en el año base.
    return {(r[0],r[1]):list(r[2:]) for r in db.execute(
        "SELECT sku,tienda,descripcion,categoria,modelo,talla,color,unidades,centimos FROM ventas WHERE report_id=? AND (unidades<>0 OR centimos<>0)",(ident,))}

def base_rows(db,ident):
    return {(r[0],r[1]):(float(r[2] or 0),int(r[3] or 0)) for r in db.execute(
        "SELECT sku,tienda,base_unidades,base_centimos FROM ventas WHERE report_id=? AND (base_unidades<>0 OR base_centimos<>0)",(ident,))}

def amounts(bucket):
    return {k:(float(v[5]),int(v[6])) for k,v in bucket.items() if v[5] or v[6]}

def same_amounts(a,b):
    # Comprueba la granularidad real: tienda + SKU, además del total.
    return all(abs(a.get(k,(0,0))[0]-b.get(k,(0,0))[0])<=0.00001 and a.get(k,(0,0))[1]==b.get(k,(0,0))[1] for k in a.keys()|b.keys())

def daily_active(db,day):
    return db.execute("SELECT id,hash,archivo,base_inicio,base_fin FROM reports WHERE activo=1 AND inicio=? AND fin=?",(day,day)).fetchone()

def year_shift(day,years):
    d=date.fromisoformat(day)
    try:return d.replace(year=d.year+years).isoformat()
    except ValueError:return None

def write_version(db,day,bucket,digest,now,previous=None,event='Importado',brand=None):
    oldday=year_shift(day,-1)
    oldreport=daily_active(db,oldday) if oldday else None
    old=actual_rows(db,oldreport[0]) if oldreport else {}
    if oldreport is None:oldday=None
    # Preserva todas las versiones incluso si se vuelve a importar un Excel
    # antiguo o cambia la base de un año ya guardado.
    version=digest
    if previous or db.execute("SELECT 1 FROM reports WHERE hash=? AND inicio=? AND fin=?",(digest,day,day)).fetchone():
        version=hashlib.sha256((digest+'|'+day+'|'+str(previous[0] if previous else '')+'|'+str(oldreport[0] if oldreport else '')+'|'+now).encode()).hexdigest()
    if previous:db.execute("UPDATE reports SET activo=0 WHERE id=?",(previous[0],))
    rid=db.execute("""INSERT INTO reports(hash,archivo,inicio,fin,base_inicio,base_fin,importado,activo,verificado,conciliado,resumen_mensual)
        VALUES(?,?,?,?,?,?,?,1,?,1,0)""",(version,"Excel comercial",day,day,oldday,oldday,now,now)).lastrowid
    data=[]
    for key in bucket.keys()|old.keys():
        a=bucket.get(key);b=old.get(key)
        values=(a or b)[:5];units=float(a[5]) if a else 0;cents=int(a[6]) if a else 0
        data.append((rid,key[0],values[0],key[1],*values[1:],units,(float(b[5]) if b else 0) if oldday else None,cents,(int(b[6]) if b else 0) if oldday else None,"Catálogo revisado"))
        if a:
            db.execute("""INSERT OR IGNORE INTO productos(sku,descripcion,marca,categoria_oficial,linea,estilo,fuente)
                VALUES(?,?,?,?,?,?,'Excel comercial')""",(key[0],values[0],brand or '',values[1],values[1],values[2]))
    db.executemany("""INSERT INTO ventas(report_id,sku,descripcion,tienda,categoria,modelo,talla,color,unidades,base_unidades,centimos,base_centimos,revision) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)""",data)
    db.execute("INSERT INTO auditoria(report_id,evento,fecha,archivo,detalle) VALUES(?,?,?,?,?)",
        (rid,event,now,"Excel comercial",json.dumps({'anterior':previous[0] if previous else None,'sha256_fuente':digest,'base_report_id':oldreport[0] if oldreport else None})))
    return rid

def sc_import(path, destination, only_preview=False, replace_existing=False, expected_digest=None, brand=None):
    if not 0<path.stat().st_size<=100_000_000:raise ValueError("El Excel debe pesar como máximo 100 MB.")
    with path.open("rb") as source:initial_digest=hashlib.file_digest(source,"sha256").hexdigest()
    if expected_digest is not None and expected_digest!=initial_digest:raise ValueError("El Excel cambió después de revisar la vista previa. Vuelve a cargarlo.")
    groups=defaultdict(dict); rows=0; seen=set()
    known=defaultdict(set); inferred=unclassified=blank_brand=0
    if destination.is_file():
        with contextlib.closing(sqlite3.connect(destination.resolve().as_uri()+"?mode=ro",uri=True)) as stored:
            for model,line in stored.execute("""
                SELECT DISTINCT v.modelo,p.linea FROM ventas v
                JOIN productos p ON p.sku=v.sku
                WHERE trim(coalesce(v.modelo,''))<>'' AND trim(coalesce(p.linea,''))<>''
                  AND upper(p.linea) NOT IN ('SIN CLASIFICAR','SIN FICHA')"""):
                known[model.strip().upper()].add(line.strip())
    for base,n,item in sc_xlsx(path):
        doc=item["FAC_CODDOC"].zfill(2)
        if doc not in ("01","03","07") or item.get("MARCA","").strip().upper() not in ((brand or item.get("MARCA","")).strip().upper(),""):continue
        if not item["ART_CODIGO"]:continue
        if item["MOV_MONEDA"].upper() not in ("S","S/","PEN","SOLES"):raise ValueError("Fila "+n+": moneda distinta de soles. No importé el archivo.")
        try:
            day=sc_date(item["MOV_FECHA"],base)
            if not item["MOM_CANT"] or not item["MOM_VALOR"]:raise ValueError("Faltan cantidad o importe.")
            us=sc_number(item["MOM_CANT"]);ct=int((sc_number(item["MOM_VALOR"])*100).quantize(Decimal(1),rounding=ROUND_HALF_UP))
            if doc=="07":us=-abs(us);ct=-abs(ct)
        except (ValueError,ArithmeticError,OverflowError) as e:raise ValueError("Fila "+n+": fecha, cantidad o importe inválido.") from e
        model=item["ART_CODIGO"].upper()
        if not item.get("MARCA"):blank_brand+=1
        category=item.get("LINEA","").upper()
        if not category:
            options=known.get(model,set())
            if len(options)==1:category=next(iter(options));inferred+=1
            else:category="Sin clasificar";unclassified+=1
        cc=item["COL_CODIGO"];cc=cc.zfill(2) if cc.isdecimal() else cc
        size=item["TAL_CODIGO"].upper() or "Sin talla";store=item["FAC_SERIE"].upper() or "Sin serie"
        color=" · ".join(i for i in (cc,item["COL_NOMBRE"].upper()) if i) or "Sin color"
        key_document=(doc,store,item["FAC_DOCUM"],day,model,cc,size,category,us,ct,*(sc_number(item.get(k,"")) for k in ("MOM_PUNIT","PARCIAL","DESCUENTO")))
        if item["FAC_DOCUM"]:
            if key_document in seen:continue
            seen.add(key_document)
        else:raise ValueError("Fila "+n+": falta el número de comprobante para validar duplicados.")
        sku="|".join((model,cc,size,category))
        key=(sku,store)
        entry=groups[day].setdefault(key,[item["ART_NOMBRE"] or model,category,model,size,color,Decimal(0),0])
        entry[5]+=us;entry[6]+=ct;rows+=1
    if not groups:raise ValueError("No encontré movimientos de venta de Excel en soles.")
    with path.open("rb") as source:digest=hashlib.file_digest(source,"sha256").hexdigest()
    if initial_digest!=digest:raise ValueError("El Excel cambió durante la lectura. Vuelve a cargarlo.")
    if not destination.is_file():
        if only_preview:raise ValueError("Falta la base local compatible.")
        from app import initialize_excel_comercial_schema
        destination.parent.mkdir(parents=True,exist_ok=True)
        with contextlib.closing(sqlite3.connect(destination)) as empty:initialize_excel_comercial_schema(empty)
    with contextlib.closing(sqlite3.connect(destination.resolve().as_uri()+"?mode=ro",timeout=20,uri=True) if only_preview else sqlite3.connect(destination,timeout=20)) as c:
        c.execute("PRAGMA foreign_keys=ON")
        c.execute("BEGIN" if only_preview else "BEGIN IMMEDIATE")
        added=overlaps=differences=revised=blocked=backfilled=0
        incoming=[];changed=set();potential_revisions=[]
        for day,bucket in sorted(groups.items()):
            active=daily_active(c,day)
            spanning=c.execute("SELECT 1 FROM reports WHERE activo=1 AND inicio<=? AND fin>=? AND inicio<>fin LIMIT 1",(day,day)).fetchone()
            if spanning:
                overlaps+=1;blocked+=1
                continue
            if active:
                overlaps+=1
                if not same_amounts(amounts(actual_rows(c,active[0])),amounts(bucket)):
                    differences+=1;potential_revisions.append(day)
                    if replace_existing:incoming.append((day,bucket,active))
                continue
            added+=1;incoming.append((day,bucket,None))
        now=datetime.now().isoformat(timespec="microseconds")
        if not only_preview and incoming:
            archive=destination.parent/'originales';archive.mkdir(exist_ok=True)
            stored=archive/(digest[:16]+'_'+path.name)
            if not stored.exists():shutil.copy2(path,stored)
            for day,bucket,active in incoming:
                write_version(c,day,bucket,digest,now,active,'Corregido por usuario' if active else 'Importado',brand)
                if active:revised+=1
                changed.add(day)
            # Importar un año previo puede completar automáticamente el campo base;
            # versiona el reporte posterior, sin alterar sus ventas actuales.
            for day in sorted(changed):
                later_day=year_shift(day,1)
                later=daily_active(c,later_day) if later_day else None
                if not later:continue
                previous=daily_active(c,day)
                if later[3:5]==(day,day) and same_amounts(base_rows(c,later[0]),amounts(actual_rows(c,previous[0]))):continue
                # El reporte posterior puede haber sido insertado en esta misma
                # transacción; normalmente ya tiene la comparación al día.
                write_version(c,later_day,actual_rows(c,later[0]),later[1],now,later,'Base histórica actualizada',brand)
                backfilled+=1
            c.commit()
        elif not only_preview:c.commit()
        else:
            backfilled=sum(bool(daily_active(c,year_shift(day,1))) for day,_,active in incoming if not active and year_shift(day,1))
            c.rollback()
    summary=dict(sha256_fuente=digest,desde=min(groups),hasta=max(groups),nuevos=added,existentes=overlaps,difieren=differences,corregibles=potential_revisions,bloqueados=blocked,corregidos=revised,bases_actualizadas=backfilled,filas=rows,inferidas=inferred,sin_linea=unclassified,marca_vacia=blank_brand)
    return summary
