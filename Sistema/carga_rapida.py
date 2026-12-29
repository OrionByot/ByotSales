"""Carga manual de comparativos de Oechsle con fechas confirmadas."""
import hashlib
import json
import re
import shutil
from datetime import date
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

ISO=r'\d{4}-\d{2}-\d{2}'
REGISTERED_NAME=re.compile(rf'^({ISO})_(?:({ISO})_(?:mensual|periodo_manual)_)?ComparativoVentas',re.I)

def sales_dates(source, digest, db):
    matching=db.execute('SELECT DISTINCT inicio,fin,base_inicio,base_fin FROM reports WHERE hash=?',(digest,)).fetchall()
    if len(matching)==1:
        return tuple(x or '' for x in matching[0]), 'Período de un ZIP ya registrado en RTModa.'
    if len(matching)>1:
        return ('','','',''), 'Este ZIP tiene más de un registro histórico. Revisa el rango antes de continuar.'
    side=Path(str(source)+'.periodo.json')
    if side.is_file() and side.stat().st_size<=128*1024:
        try:
            data=json.loads(side.read_text('utf-8-sig'))
            keys=('inicio','fin','base_inicio','base_fin')
            raw=tuple(data.get(k) or '' for k in keys)
            valid_period(*raw)
            return raw, 'Período sugerido por el archivo de fechas que acompaña al ZIP. Confírmalo.'
        except (AttributeError, ValueError, TypeError, OSError):
            pass
    match=REGISTERED_NAME.match(source.name)
    if match:
        start,end=match[1],match[2] or match[1]
        try:
            valid_period(start,end,'','')
            return (start,end,'',''), 'Período sugerido por el prefijo de RTModa. Confírmalo.'
        except ValueError:
            pass
    return ('','','',''), 'El nombre del ZIP puede indicar cuándo se descargó, no cuándo se vendió. Elige el período del portal.'

def valid_period(start,end,base_start,base_end):
    try:
        a,b=(date.fromisoformat(v) for v in (start,end))
        if any(v.isoformat()!=s for v,s in ((a,start),(b,end))):raise ValueError()
    except (TypeError,ValueError):
        raise ValueError('Completa Desde y Hasta con fechas válidas.') from None
    if a>b:raise ValueError('Desde no puede ser posterior a Hasta.')
    if b>=date.today():raise ValueError('El período de venta debe terminar a más tardar ayer.')
    if bool(base_start)!=bool(base_end):
        raise ValueError('Completa las dos fechas base o deja ambas vacías.')
    if base_start:
        try:
            c,d=(date.fromisoformat(v) for v in (base_start,base_end))
        except (TypeError,ValueError):
            raise ValueError('Revisa las fechas del período base.') from None
        if c>d:raise ValueError('Revisa el orden de las fechas del período base.')
    return start,end,base_start,base_end

def open_quick_import(panel):
    from selector_fecha import date_field
    from app import ROOT, import_report
    from archivos import raw_reports_folder, store_daily_zip, write_manual_period
    root=panel.root
    win=tk.Toplevel(root);win.title('Subir ventas de Oechsle');win.transient(root);win.resizable(False,False)
    win.bind('<Escape>',lambda _e:win.destroy())
    body=ttk.Frame(win,padding=18);body.pack(fill='both',expand=True)
    ttk.Label(body,text='Subir ventas de Oechsle',style='Title.TLabel').pack(anchor='w',pady=(0,12))
    frow=ttk.Frame(body);frow.pack(fill='x')
    filename=tk.StringVar(win,value='Ningún archivo seleccionado')
    ttk.Label(frow,textvariable=filename,wraplength=395).pack(side='left',fill='x',expand=True,padx=(0,14))
    hint=tk.StringVar(win,value='Selecciona el ZIP o Excel de ventas. Si contiene un solo día, usa la misma fecha en Desde y Hasta.')
    ttk.Label(body,textvariable=hint,wraplength=560).pack(anchor='w',pady=(10,10))
    values=[tk.StringVar(win) for _ in range(4)]
    def date_row(parent, labels, variables):
        row=ttk.Frame(parent);row.pack(fill='x')
        for i,(label,var) in enumerate(zip(labels,variables)):
            box=ttk.Frame(row);box.grid(row=0,column=i,sticky='w',padx=(0,16))
            ttk.Label(box,text=label).pack(anchor='w',pady=(0,3))
            date_field(box,var,width=13).pack(anchor='w')
        return row
    row=date_row(body,('Ventas desde','Ventas hasta'),values[:2])
    def same_day():
        if values[0].get():values[1].set(values[0].get())
        else:hint.set('Elige primero la fecha en «Ventas desde».')
    ttk.Button(row,text='Un solo día',command=same_day).grid(row=0,column=2,sticky='s')
    base=ttk.LabelFrame(body,text='Comparación con otro período (opcional)',padding=8)
    date_row(base,('Base desde','Base hasta'),values[2:])
    def toggle_base():
        if base.winfo_manager():
            base.pack_forget()
        else:base.pack(fill='x',before=foot,pady=(4,6))
    ttk.Button(body,text='Fechas de comparación',style='Compact.TButton',command=toggle_base).pack(anchor='w',pady=(10,6))
    chosen={'path':None,'hash':None}
    def choose():
        path=filedialog.askopenfilename(parent=win,title='Elegir reporte de ventas de Oechsle',filetypes=[('Reportes Oechsle','*.zip *.xls *.xlsx')],initialdir=str(Path.home()/'Downloads'))
        if not path:return
        source=Path(path)
        try:
            if source.suffix.lower() not in ('.zip','.xls','.xlsx'):raise ValueError('Elige un ZIP o Excel de Oechsle.')
            if not 0<source.stat().st_size<=50_000_000:raise ValueError('El archivo debe pesar como máximo 50 MB.')
            with source.open('rb') as f:digest=hashlib.file_digest(f,'sha256').hexdigest()
            fields,note=sales_dates(source,digest,panel.db)
        except (OSError,ValueError) as e:
            messagebox.showerror('Revisar archivo',str(e),parent=win);return
        chosen.update(path=source,hash=digest)
        filename.set(source.name);hint.set(note)
        for v,value in zip(values,fields):v.set(value)
        if fields[2] and not base.winfo_manager():toggle_base()
    ttk.Button(frow,text='Elegir ZIP / Excel',command=choose).pack(side='right')
    def extended():
        win.destroy();panel.tabs.select(panel.imports)
    def submit():
        try:
            source,digest=chosen['path'],chosen['hash']
            if source is None:raise ValueError('Primero elige el archivo.')
            a,b,c,d=valid_period(*(v.get().strip() for v in values))
            with source.open('rb') as f:
                if hashlib.file_digest(f,'sha256').hexdigest()!=digest:raise ValueError('El archivo cambió. Vuelve a elegirlo.')
            seen=panel.db.execute('SELECT DISTINCT inicio,fin FROM reports WHERE hash=?',(digest,)).fetchall()
            if seen and (a,b) not in [tuple(r) for r in seen]:
                raise ValueError('Ese mismo archivo ya figura con otro período. No se volvió a guardar.')
            active=panel.db.execute('SELECT hash,conciliado FROM reports WHERE activo=1 AND inicio=? AND fin=?',(a,b)).fetchone()
            label=a if a==b else f'{a} a {b}'
            if active and active[0]!=digest and not active[1] and not messagebox.askyesno('Reporte existente',f'Ya hay un reporte manual para {label}. ¿Quieres cargar una nueva versión?',parent=win):return
            outcome=import_report(panel.db,source,a,b,c,d)
            archive_note=''
            if outcome:
                try:
                    if source.suffix.lower()=='.zip' and a==b:
                        dest=store_daily_zip(ROOT,source,a,c);write_manual_period(dest,a,c)
                    else:
                        folder=raw_reports_folder(ROOT)
                        dest=folder/(f'{a}_{b}_periodo_manual_{digest[:12]}'+source.suffix.lower())
                        if not dest.exists():shutil.copy2(source,dest)
                        side=Path(str(dest)+'.periodo.json')
                        if not side.exists():
                            side.write_text(json.dumps(dict(inicio=a,fin=b,base_inicio=c or None,base_fin=d or None,fuente='Carga manual; fechas confirmadas por el usuario',conciliado_con_portal=False),ensure_ascii=False,indent=2),encoding='utf-8')
                except OSError:
                    archive_note=' Los datos se guardaron, pero no se pudo copiar el archivo original a reportes crudos.'
        except Exception as e:
            messagebox.showerror('Revisar carga',str(e),parent=win);return
        win.destroy()
        panel.refresh()
        text=(f'Importado: {label}. Pendiente de conciliación con el portal.' if outcome else f'El reporte de {label} ya estaba registrado; no se duplicó.')+archive_note
        panel.status.set(text);messagebox.showinfo('Ventas de Oechsle',text,parent=root)
    foot=ttk.Frame(body);foot.pack(fill='x',pady=(10,0))
    ttk.Button(foot,text='Importación completa',command=extended).pack(side='left')
    ttk.Button(foot,text='Cancelar',command=win.destroy).pack(side='right')
    ttk.Button(foot,text='Confirmar e importar',command=submit).pack(side='right',padx=(0,8))
    return win
