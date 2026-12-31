"""Dos intervalos libres. Los comparativos no sustituyen el historial habitual."""
import calendar,csv,hashlib,json
from pathlib import Path
from datetime import date,timedelta
import tkinter as tk
from tkinter import ttk,messagebox,filedialog

def validate_periods(values):
    keys=('inicio','fin','base_inicio','base_fin');r={k:date.fromisoformat(values[k]).isoformat() for k in keys}
    for a,b in [('inicio','fin'),('base_inicio','base_fin')]:
        length=(date.fromisoformat(r[b])-date.fromisoformat(r[a])).days+1
        if not 1<=length<=366:raise ValueError('Cada periodo debe tener entre 1 y 366 días, con Desde anterior o igual a Hasta.')
    return r

def comparison_path(root,ranges):
    key=hashlib.sha256(json.dumps(validate_periods(ranges),sort_keys=True).encode()).hexdigest()[:24]
    return Path(root)/'datos'/'comparaciones'/(key+'.sqlite')

def open_comparison_db(source,path):
    from app import database
    from clasificacion import reclassify
    db=database(path)
    try:
        with db:
            for table in ('catalogo','productos','reglas_clasificacion'):
                rows=source.execute('SELECT * FROM '+table).fetchall();cols=[r[1] for r in source.execute('PRAGMA table_info('+table+')')]
                db.execute('DELETE FROM '+table)
                db.executemany('INSERT INTO '+table+'('+','.join(cols)+') VALUES('+','.join('?' for _ in cols)+')',[tuple(r) for r in rows])
            reclassify(db)
        return db
    except Exception:db.close();raise

def figures(cents,units,days,expected,verified,source):
    from participacion import split_cents
    share=split_cents(cents)[0] if cents is not None else None
    return dict(sales=cents/100 if cents is not None else None,units=units,price=cents/100/units if cents is not None and units>0 else None,share=share/100 if share is not None else None,income=None,per_day=cents/100/days if cents is not None and days else None,days=days,expected=expected,complete=days==expected,verified=verified,source=source)

def comparison_data(db,ranges,filters=None,paired=False,rank_keys=None):
    from app import selected_reports
    from filtros import sql_filters
    from panel import ranking_rows
    r=validate_periods(ranges);out={'ranges':r};ranks={};metric_names=('sales','units')
    pair=db.execute('SELECT * FROM reports WHERE activo=1 AND inicio=? AND fin=? AND base_inicio=? AND base_fin=?',(r['inicio'],r['fin'],r['base_inicio'],r['base_fin'])).fetchone() if paired else None
    for label,a,b,prefix in [('current','inicio','fin',''),('base','base_inicio','base_fin','base_')]:
        expected=(date.fromisoformat(r[b])-date.fromisoformat(r[a])).days+1
        if paired:
            reps=[pair] if pair else [];days=expected if pair else 0
            zero_days=set()
        else:
            from dias_cero import historical_zero_days
            reps,covered=selected_reports(db,r[a],r[b],'Año')
            direct,known_prior=historical_zero_days(db,r[a],r[b])
            zero_days=(direct|known_prior)-covered
            days=len(covered|zero_days);prefix=''
        ids=[rep['id'] for rep in reps];cents=units=0 if zero_days else None
        if ids:
            args=list(ids);where='v.report_id IN ('+','.join('?' for _ in ids)+')'+sql_filters(filters,args)
            sums=db.execute('SELECT COALESCE(SUM(v.'+prefix+'centimos),0),COALESCE(SUM(v.'+prefix+'unidades),0) FROM ventas v LEFT JOIN productos p ON p.sku=v.sku WHERE '+where,args).fetchone();cents,units=sums
        out[label]=figures(cents,units,days,expected,bool(reps or zero_days) and all(rep['conciliado'] for rep in reps),'Comparativo descargado de Oechsle' if pair else 'Historial de ventas del periodo' if reps else 'Cero verificado' if zero_days else 'Sin datos')
        from precio_ventas import precio_positivo
        price,price_sales,price_units=precio_positivo(db,where,args,prefix) if ids else (None,0,0)
        from participacion import ingreso_por_unidad
        out[label].update(price=price,price_sales=price_sales,price_units=price_units,income=ingreso_por_unidad(price))
        counts=(0,0)
        if ids:
            counts=db.execute('SELECT COUNT(DISTINCT CASE WHEN v.'+prefix+'unidades!=0 OR v.'+prefix+'centimos!=0 THEN v.sku END),COUNT(DISTINCT CASE WHEN v.'+prefix+'unidades!=0 OR v.'+prefix+'centimos!=0 THEN v.tienda END) FROM ventas v LEFT JOIN productos p ON p.sku=v.sku WHERE '+where,args).fetchone()
        out[label].update(sku=counts[0],tiendas=counts[1],reportes=len(reps),conciliados=sum(bool(rep['conciliado']) for rep in reps))
        ranks[label]=ranking_rows(db,ids,filters,paired and label=='base',only=rank_keys)
        if paired and label=='base':
            for group,rows in ranks[label].items():
                for row in rows:row['total']=row['base'];row['unidades']=row['base_unidades'];row['precio_medio']=row['precio_base']
    out['comparable']=all(out[k]['complete'] and out[k]['verified'] for k in ('current','base'))
    out['different_days']=out['current']['expected']!=out['base']['expected']
    out['growth']={m:(out['current'][m]/out['base'][m]-1) if out['comparable'] and out['base'][m] is not None and out['base'][m]>0 else None for m in metric_names}
    out['rankings']=ranks
    return out

class PeriodComparison:
    def __init__(self,owner):
        from modo_precio import MODES
        self.price_mode=getattr(owner,'price_mode','neto');self.price_mode_label=tk.StringVar(value=MODES[self.price_mode])
        self.owner=owner;self.data=None;self.running=False;self.win=tk.Toplevel(owner.root);w=self.win;w.title('Comparar periodos · ByotSales');w.resizable(True,True);
        from ventana_area import fit_window
        fit_window(w,owner.root,1160,820,(900,650))
        dates=ttk.Frame(w,padding=12);dates.pack(fill='x');self.vars={};self.date_fields=[]
        start=owner.start.get();end=owner.end.get()
        def prior(s):
            d=date.fromisoformat(s);return d.replace(year=d.year-1,day=min(d.day,calendar.monthrange(d.year-1,d.month)[1])).isoformat()
        defaults=dict(inicio=start,fin=end,base_inicio=prior(start),base_fin=prior(end))
        from selector_fecha import date_field
        for col,(title,keys) in enumerate([('Periodo a comparar',('inicio','fin')),('Periodo base',('base_inicio','base_fin'))]):
            box=ttk.LabelFrame(dates,text=title,padding=10);box.grid(row=0,column=col,sticky='ew',padx=(0,12));dates.columnconfigure(col,weight=1)
            for i,(key,text) in enumerate(zip(keys,('Desde','Hasta'))):
                ttk.Label(box,text=text).grid(row=i,column=0,sticky='w',padx=(0,12),pady=3);var=tk.StringVar(value=defaults[key]);self.vars[key]=var;field=date_field(box,var);field.grid(row=i,column=1,sticky='w',pady=3);self.date_fields.append(field)
        buttons=ttk.Frame(w,padding=(12,0));buttons.pack(fill='x');self.view_button=ttk.Button(buttons,text='Ver comparación guardada',command=self.refresh);self.view_button.pack(side='left')
        self.download_button=ttk.Button(buttons,text='Actualizar comparación en Oechsle',command=self.download);self.download_button.pack(side='left',padx=8)
        ttk.Button(buttons,text='Detener',command=owner.stop_update).pack(side='left')
        self.message=tk.StringVar();ttk.Label(w,textvariable=self.message,wraplength=1100,padding=(12,8)).pack(fill='x')
        cards=ttk.Frame(w,padding=(12,0));cards.pack(fill='x');self.figures={}
        for i,(label,title) in enumerate([('current','PERIODO A COMPARAR'),('base','PERIODO BASE')]):
            card=ttk.LabelFrame(cards,text=title,padding=10);card.grid(row=0,column=i,sticky='nsew',padx=(0,10));cards.columnconfigure(i,weight=1);var=tk.StringVar();self.figures[label]=var;ttk.Label(card,textvariable=var,wraplength=520,justify='left').pack(fill='x')
        self.difference=tk.StringVar();ttk.Label(w,textvariable=self.difference,padding=12,wraplength=1100,font=('Segoe UI',10,'bold')).pack(fill='x')
        toolbar=ttk.Frame(w,padding=(12,0));toolbar.pack(fill='x');ttk.Label(toolbar,text='Comparar por').pack(side='left')
        self.group=tk.StringVar(value='Tiendas');self.groups={'Tiendas':'tienda','Modelos':'modelo','Líneas':'linea','Colores':'color','Tallas':'talla'}
        selector=ttk.Combobox(toolbar,textvariable=self.group,values=list(self.groups),state='readonly',width=15);selector.pack(side='left',padx=6);selector.bind('<<ComboboxSelected>>',lambda _:self.draw())
        self.metric=tk.StringVar(value='Ventas (S/)');metric=ttk.Combobox(toolbar,textvariable=self.metric,values=['Ventas (S/)','Unidades'],state='readonly',width=15);metric.pack(side='left');metric.bind('<<ComboboxSelected>>',lambda _:self.draw())
        ttk.Button(toolbar,textvariable=self.price_mode_label,command=self.toggle_price_mode).pack(side='left',padx=8)
        ttk.Button(toolbar,text='Exportar comparación',command=self.export).pack(side='right')
        self.canvas=tk.Canvas(w,height=210,highlightthickness=0);self.canvas.pack(fill='both',expand=True,padx=12,pady=8);self.canvas.bind('<Configure>',lambda _:self.draw())
        frame=ttk.Frame(w);frame.pack(fill='both',expand=True,padx=12,pady=(0,10));self.tree=ttk.Treeview(frame,columns=('name','current','base','diff'),show='headings',height=5)
        for key,title,width in [('name','Grupo',300),('current','Periodo a comparar',170),('base','Periodo base',170),('diff','Variación de totales',170)]:self.tree.heading(key,text=title);self.tree.column(key,width=width)
        bar=ttk.Scrollbar(frame,orient='vertical',command=self.tree.yview);bar.pack(side='right',fill='y');self.tree.pack(fill='both',expand=True);self.tree.configure(yscrollcommand=bar.set)
        w.protocol('WM_DELETE_WINDOW',lambda:w.withdraw() if self.running else w.destroy());self.refresh()

    def toggle_price_mode(self):
        from modo_precio import MODES
        self.price_mode='sin_ceros' if self.price_mode=='neto' else 'neto';self.price_mode_label.set(MODES[self.price_mode]);self.refresh()

    def ranges(self):return validate_periods({k:v.get().strip() for k,v in self.vars.items()})
    def filters(self):return {k:v.get() for k,v in self.owner.filters.items()}
    def refresh(self):
        from app import ROOT
        try:
            ranges=self.ranges();path=comparison_path(ROOT,ranges)
            if path.exists():
                db=open_comparison_db(self.owner.db,path)
                try:self.data=comparison_data(db,ranges,self.filters(),True)
                finally:db.close()
                if not self.data['current']['days']:self.data=comparison_data(self.owner.db,ranges,self.filters())
            else:self.data=comparison_data(self.owner.db,ranges,self.filters())
        except (ValueError,TypeError,OSError) as e:messagebox.showerror('Revisar periodos',str(e),parent=self.win);return
        from modo_precio import apply_periods
        self.data=apply_periods(self.data,self.price_mode)
        money=lambda v:'—' if v is None else f'S/ {v:,.2f}'
        for key in ('current','base'):
            f=self.data[key];a,b=('inicio','fin') if key=='current' else ('base_inicio','base_fin')
            self.figures[key].set(f"{ranges[a]} al {ranges[b]} · {f['expected']} días\nVentas: {money(f['sales'])}   |   Unidades: "+('—' if f['units'] is None else f"{f['units']:,.0f}")+f"\nPrecio venta / unidad: {money(f['price'])}   |   Tu participación: {money(f['share'])}\nTu ingreso por unidad: {money(f['income'])}   |   Venta por día disponible: {money(f['per_day'])}\nCobertura: {f['days']}/{f['expected']} días · "+('Validado' if f['verified'] else 'Pendiente de validación')+'\n'+f['source'])
        growth=self.data['growth'];pct=lambda n:'—' if n is None else f'{n:+.2%}'
        self.difference.set('Variación de totales · ventas: '+pct(growth['sales'])+' · unidades: '+pct(growth['units']))
        text='Los filtros del panel se aplican por igual a ambos periodos. No se mezclan estos comparativos con el historial diario.'
        if self.data['different_days']:text+=' Los periodos tienen distinta duración: compara también la venta por día; los porcentajes corresponden a los totales.'
        if not self.data['comparable']:text+=' Faltan datos o validación: no se calcula la variación del periodo completo. Actualizar comparación consulta ambos intervalos exactos en un único reporte.'
        self.message.set(text);self.draw()

    def ranking(self):
        if not self.data:return []
        key='unidades' if self.metric.get()=='Unidades' else 'total';group=self.groups[self.group.get()];maps={k:{r['etiqueta']:r[key] for r in self.data['rankings'][k][group]} for k in ('current','base')}
        current_known=self.data['current']['sales'] is not None;base_known=self.data['base']['sales'] is not None
        rows=[(n,maps['current'].get(n,0) if current_known else None,maps['base'].get(n,0) if base_known else None) for n in maps['current'].keys()|maps['base'].keys()]
        return sorted(rows,key=lambda r:(-(r[1] or 0),r[0]))
    def draw(self):
        from temas import PALETTES
        p=getattr(self.owner,'active_palette',PALETTES['Claro']);c=self.canvas;c.configure(bg=p['card']);c.delete('all');self.tree.delete(*self.tree.get_children());rows=self.ranking()
        for name,current,base in rows:
            change=(current/base-1) if self.data['comparable'] and current is not None and base is not None and base>0 else None
            fmt=lambda v:'—' if v is None else f'{v:,.2f}'
            self.tree.insert('','end',values=(name,fmt(current),fmt(base),'—' if change is None else f'{change:+.2%}'))
        w=max(700,c.winfo_width());h=max(180,c.winfo_height());c.create_text(12,12,text='Periodo a comparar',fill=p['accent'],anchor='nw');c.create_text(200,12,text='Periodo base',fill=p['muted'],anchor='nw')
        visible=rows[:5];values=[v for r in visible for v in r[1:] if v is not None];maximum=max([1]+[abs(v) for v in values]);left=200;zero=left+(w-left-95)*.5 if any(v<0 for v in values) else left;scale=(w-zero-85)/maximum
        for i,(name,current,base) in enumerate(visible):
            y=48+i*max(26,(h-60)/max(1,len(visible)));c.create_text(12,y+6,text=name[:27],fill=p['ink'],anchor='w')
            for value,color,offset in [(current,p['accent'],0),(base,p['muted'],10)]:
                if value is None:continue
                c.create_rectangle(zero,y+offset,zero+value*scale,y+offset+7,fill=color,outline='');c.create_text(min(w-5,max(left,zero+value*scale+5)),y+offset+3,text=f'{value:,.0f}',fill=p['ink'],anchor='w',font=('Segoe UI',8))
    def export(self):
        if not self.data:return
        path=filedialog.asksaveasfilename(parent=self.win,defaultextension='.csv',initialfile='comparacion_periodos_ByotSales.csv')
        if not path:return
        with open(path,'w',encoding='utf-8-sig',newline='') as f:
            writer=csv.writer(f);writer.writerow(['Periodo','Desde','Hasta','Ventas S/','Unidades','Precio venta por unidad: '+self.price_mode_label.get(),'Tu participación','Tu ingreso por unidad','Venta por día disponible','Días disponibles','Días solicitados','Fuente'])
            for key,a,b in [('current','inicio','fin'),('base','base_inicio','base_fin')]:
                v=self.data[key];writer.writerow(['Periodo a comparar' if key=='current' else 'Periodo base',self.data['ranges'][a],self.data['ranges'][b],*[v[k] for k in ('sales','units','price','share','income','per_day','days','expected','source')]])
            writer.writerow([]);writer.writerow(['Filtros',json.dumps(self.filters(),ensure_ascii=False)]);writer.writerow([self.group.get(),self.metric.get()+' · comparar',self.metric.get()+' · base']);writer.writerows(self.ranking())
    def download(self):
        owner=self.owner
        if owner.connection_busy():messagebox.showinfo('Actualización en curso','Espera a que termine o pulsa Detener antes de iniciar otra consulta.',parent=self.win);return
        try:
            ranges=self.ranges()
            if max(ranges['fin'],ranges['base_fin'])>=date.today().isoformat():raise ValueError('Para descargar, ambos periodos deben terminar como máximo ayer.')
            access=owner.account()
        except (ValueError,TypeError,OSError) as e:
            from renovar_acceso import MissingOechsleAccount
            if isinstance(e,MissingOechsleAccount):owner.request_credential_renewal('missing',self.download)
            else:messagebox.showerror('Revisar comparación',str(e),parent=self.win)
            return
        from app import ROOT
        from archivos import raw_reports_folder
        owner.open_collector()
        if not owner.collector or owner.collector.poll() is not None:return
        try:owner.collector.stdin.write(json.dumps(dict(comparacion=ranges,carpeta=str(raw_reports_folder(ROOT)),acceso=access))+'\n');owner.collector.stdin.flush()
        except (OSError,BrokenPipeError):self.message.set('No se pudo iniciar la comparación. Vuelve a intentarlo.');return
        owner._credential_retry=self.download
        self.job_ranges=ranges;self.running=True;self.validated=False;self.problem='';owner.comparison_job=self;owner.updating=True;owner.update_cancelled=False;owner.update_button.configure(state='disabled',text='COMPARANDO…');self.download_button.configure(state='disabled');self.view_button.configure(state='disabled')
        owner.status.set('Consultando los dos intervalos exactos en Oechsle.');owner.set_progress(0,'0/1 comparación validada · 0%');self.watch()
    def receive(self,line):
        owner=self.owner
        try:
            event=json.loads(line)
            if event.get('vista_png'):owner.show_live_frame(event['vista_png']);return
            text=event.get('mensaje','');owner.status.set(text)
            if self.win.winfo_exists():self.message.set(text)
            if event.get('archivo'):
                supplier=owner.verify_portal_supplier(event)
                from app import ROOT,import_report
                for key,field in [('inicio','fecha'),('fin','hasta'),('base_inicio','base'),('base_fin','base_hasta')]:
                    if event.get(field)!=self.job_ranges[key]:raise ValueError('Las fechas recibidas no coinciden con la comparación solicitada.')
                if event.get('tipo')!='Comparacion' or not event.get('totales'):raise ValueError('Falta identificar el comparativo o sus controles.')
                db=open_comparison_db(owner.db,comparison_path(ROOT,self.job_ranges))
                try:import_report(db,event['archivo'],event['fecha'],event['hasta'],event['base'],event['base_hasta'],event['totales'],comparacion_independiente=True)
                finally:db.close()
                owner.remember_portal_supplier(supplier)
                self.validated=True;owner.set_progress(100,'1/1 comparación validada · 100%')
            if event.get('sin_datos') or event.get('estado')=='Error':self.problem=text
            if event.get('fin'):
                if not self.validated and not self.problem:self.problem=text
                self.finish()
        except Exception as e:self.problem=str(e);owner.status.set('Revisar comparación: '+str(e))
    def watch(self):
        if getattr(self.owner,'comparison_job',None) is not self:return
        if self.owner.collector and self.owner.collector.poll() is None:self.owner.root.after(3000,self.watch)
        else:self.finish(interrupted=True)
    def finish(self,interrupted=False):
        owner=self.owner
        if getattr(owner,'comparison_job',None) is not self:return
        owner.comparison_job=None;owner.updating=False;self.running=False;owner.update_button.configure(state='normal',text='ACTUALIZAR REPORTES');owner.send_live_view(False)
        if self.win.winfo_exists():self.download_button.configure(state='normal');self.view_button.configure(state='normal')
        if self.validated and not interrupted and not getattr(owner,'update_cancelled',False):
            owner.status.set('Reporte listo · comparación de periodos actualizada')
            if self.win.winfo_exists():
                for k,v in self.job_ranges.items():self.vars[k].set(v)
                self.refresh()
            messagebox.showinfo('Reporte listo','Comparación descargada y validada. Se conservó por separado del historial diario.',parent=self.win if self.win.winfo_exists() else owner.root)
        else:
            text='Comparación pendiente. '+(self.problem or 'La consulta se interrumpió o no entregó un archivo válido. Se conserva la comparación anterior.')
            owner.status.set(text);owner.progress_text.set('Comparación pendiente · sin validación nueva');messagebox.showwarning('Comparación pendiente',text,parent=self.win if self.win.winfo_exists() else owner.root)

def open_period_comparison(owner):
    previous=getattr(owner,'period_comparison',None)
    if previous is not None and previous.win.winfo_exists():previous.win.deiconify();previous.win.lift();return
    owner.period_comparison=PeriodComparison(owner)
