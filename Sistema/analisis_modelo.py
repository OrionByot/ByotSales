"""Análisis independiente de modelos sobre los reportes diarios vigentes."""
from datetime import date
from sqlite3 import Error as DatabaseError
from types import SimpleNamespace
import tkinter as tk
from tkinter import ttk,messagebox
from selector_fecha import date_field
from movimientos_modelo import COLUMNS, movement_rows, price_change, filter_rows, format_cell, csv_cell, movement_id

METRICS=('Unidades','Ventas (S/)','Precio promedio (S/)')
RANK_ACTIVE_CYAN='#65baff'

def validate_model_dates(start,end):
    first=date.fromisoformat(start.strip());last=date.fromisoformat(end.strip())
    if first>last:raise ValueError('Desde debe ser anterior o igual a Hasta.')
    if (last-first).days>3660:raise ValueError('El análisis de un modelo admite hasta 10 años por consulta.')
    return first.isoformat(),last.isoformat()


def model_data(db,start,end,model,filters=None,months=None,grain='Día'):
    from app import aggregate,selected_reports
    from calidad import sales_kpis
    from panel import ranking_rows
    start,end=validate_model_dates(start,end)
    if not isinstance(model,str) or not model.strip() or model=='Todas':raise ValueError('Elige un modelo específico')
    scope=dict(filters or {});scope['modelo']=model
    rows=aggregate(db,start,end,grain,scope,months);kpis=sales_kpis(db,rows,grain,scope,months)
    ids=set()
    for row in rows:ids.update(r['id'] for r in selected_reports(db,row['inicio'],row['fin'],grain,months)[0])
    groups=ranking_rows(db,ids,scope,kpis['base_comparable'])
    return rows,kpis,groups

def model_chart_context(db,start,end,model,filters,months,comparable):
    """Facet rankings omit only their own dimension; the model remains fixed."""
    from filtros_vinculados import report_ids
    from panel import ranking_rows
    ids=report_ids(db,start,end,months)
    scope=dict(filters or {},modelo=model)
    return {key:ranking_rows(db,ids,{k:v for k,v in scope.items() if k!=key},comparable,only={key})[key]
            for key in ('tienda','color','talla')}

def model_filter_choices(db,start,end,model,filters,months=None,changed=None):
    from filtros_vinculados import report_ids,linked_choices
    ids=report_ids(db,start,end,months)
    choices,selected,removed=linked_choices(db,ids,filters,changed,fixed={'modelo':model})
    # Exclude the current model only for the model selector itself.
    model_choices=linked_choices(db,ids,dict(selected,modelo='Todas'))[0]['modelo']
    return choices,selected,removed,model_choices

def selected_scroll_top(labels,selected,previous,height,step,content_height,preferred=None):
    """Keep the visible ranking position unless a selection has left the viewport."""
    from math import ceil,floor
    maximum=max(0,content_height-height)
    current=min(maximum,max(0,previous))
    marked=[i for i,label in enumerate(labels) if label in selected]
    if not marked or height<step:return current
    def bounds(indices):
        return 6+min(indices)*step,6+(max(indices)+1)*step
    low,high=bounds(marked)
    # If multiple selections cannot fit at once, keep the most recent visible.
    first_top=floor(low/step)*step
    last_top=ceil((high-height)/step)*step
    if last_top>first_top:
        focus=labels.index(preferred) if preferred in labels and preferred in selected else min(marked,key=lambda i:abs(6+i*step+step/2-(current+height/2)))
        low,high=bounds([focus])
    if low<current:
        current=floor(low/step)*step
    elif high>current+height:
        current=ceil((high-height)/step)*step
    return min(maximum,max(0,current))


class ModelWindow:
    def __init__(self,owner):
        import visual
        from modo_precio import MODES
        self.owner=owner;self.win=tk.Toplevel(owner.root);self.win.price_panel=self
        self.price_mode=getattr(owner,'price_mode','neto');self.price_mode_label=tk.StringVar(value=MODES[self.price_mode])
        if not hasattr(owner,'model_windows'):owner.model_windows=[]
        owner.model_windows.append(self)
        self.win.bind('<Destroy>',lambda event:owner.model_windows.remove(self) if event.widget is self.win and self in owner.model_windows else None)
        self.win.title('Análisis de modelo · tiendas, colores y tallas');self.win.transient(owner.root)
        self.win.geometry(f'{min(1200,owner.root.winfo_screenwidth()-70)}x{min(830,owner.root.winfo_screenheight()-100)}')
        self.start=tk.StringVar(value=owner.start.get());self.end=tk.StringVar(value=owner.end.get());self.initial_dates=(self.start.get(),self.end.get());self.months=owner.report_months()
        self.grain=tk.StringVar(value='Automático');self.metric=tk.StringVar(value='Unidades');self.filters={};self.filter_boxes={};self._changed_filter=None;self._last_rank_selection={}
        self._rank_layout={};self._rank_reveal_height={};self._rank_animation={};self._rank_goal={};self._rank_dragging=set();self._reset_rank_scroll=False
        self._rank_active=None;self._rank_reveal_after_filter=set();self._rank_event_tag=f'ModelRank{self.win}'
        self._last_refresh_key=None;self._refreshing=False;self._data_dirty=True
        self._refresh_job=None;self._redraw_job=None;self._redraw_follow=False
        self._move_search_job=None;self._move_batch_job=None;self._movement_data=None;self.visible_moves=[]
        self._movement_selection=set();self._movement_generation=0;self._rendered_move_count=0;self._rendered_query=None
        self.win.bind('<Destroy>',lambda e:self.cancel_jobs() if e.widget is self.win else None,add='+')
        top=ttk.Frame(self.win,padding=10);top.pack(fill='x')
        from filtros_vinculados import report_ids,linked_choices
        from lectura_temporal import read_pass
        try:
            a,b=validate_model_dates(self.start.get(),self.end.get())
            with read_pass(owner.db):models=linked_choices(owner.db,report_ids(owner.db,a,b,self.months),{'modelo':'Todas'})[0]['modelo']
        except (ValueError,DatabaseError):models=[]
        default=owner.filters['modelo'].get()
        if isinstance(default,(tuple,list)):default=default[0] if default else 'Todas'
        if default not in models:
            ranked=owner.sorted_ranking('modelo') if owner.rankings.get('modelo') else []
            default=next((str(r['etiqueta']) for r in ranked if r['etiqueta'] in models),models[0] if models else '')
        from filtro_visual import FilterVar,FilterBox
        self.model=FilterVar(self.win,value=default)
        ttk.Label(top,text='Modelo').pack(side='left');self.model_selector=FilterBox(top,textvariable=self.model,values=models,width=17,allow_multiple=False);self.model_selector.pack(side='left',padx=5)
        for label,var in [('Desde',self.start),('Hasta',self.end)]:ttk.Label(top,text=label).pack(side='left',padx=(8,3));date_field(top,var).pack(side='left')
        ttk.Button(top,text='Ver análisis',command=self.refresh).pack(side='right')
        filters=ttk.Frame(self.win,padding=(10,0,10,8));filters.pack(fill='x')
        from filtro_visual import FilterVar,FilterBox
        for col,label in [('tienda','Tienda'),('color','Color'),('talla','Talla'),('temporada','Temporada')]:
            ttk.Label(filters,text=label).pack(side='left',padx=(8,3));var=FilterVar(self.win);self.filters[col]=var
            box=FilterBox(filters,textvariable=var,values=['Todas'],width=12);self.filter_boxes[col]=box;box.pack(side='left',fill='x',expand=True);box.bind('<<ComboboxSelected>>',lambda e,col=col:self.filter_changed(col))
        self.summary=tk.StringVar();ttk.Label(self.win,textvariable=self.summary,font=('Segoe UI',11,'bold'),padding=(12,7),wraplength=1120).pack(fill='x')
        self.price_basis=tk.StringVar();ttk.Label(self.win,textvariable=self.price_basis,padding=(12,0,12,4),wraplength=1120).pack(fill='x')
        self.note=tk.StringVar();ttk.Label(self.win,textvariable=self.note,padding=(12,0,12,6),wraplength=1120).pack(fill='x')
        tools=ttk.Frame(self.win,padding=(12,0,12,6));tools.pack(fill='x')
        ttk.Button(tools,textvariable=self.price_mode_label,command=self.toggle_price_mode).pack(side='left',padx=8)
        self.clear_button=ttk.Button(tools,text='Limpiar filtros',command=self.clear_filters);self.clear_button.pack(side='left',padx=8)
        ttk.Label(tools,text='Clic en un gráfico para desplazar; clic en una barra para filtrar').pack(side='left',padx=5)
        ttk.Button(tools,text='Exportar detalle',command=self.export).pack(side='right')
        pages=ttk.Notebook(self.win);self.pages=pages;pages.pack(fill='both',expand=True,padx=10,pady=(0,10));graphs=ttk.Frame(pages);detail=ttk.Frame(pages);pages.add(graphs,text='Gráficos');pages.add(detail,text='Colores, tallas y tiendas')
        self.moves_page=ttk.Frame(pages,padding=8);pages.add(self.moves_page,text='Ventas por fecha y tienda')
        intro=ttk.Frame(self.moves_page);intro.pack(fill='x',pady=(0,5))
        ttk.Label(intro,text='Buscar fecha, tienda, SKU, color o talla:').pack(side='left')
        self.move_query=tk.StringVar();ttk.Entry(intro,textvariable=self.move_query,width=27).pack(side='left',padx=6)
        self.move_status=tk.StringVar();ttk.Label(intro,textvariable=self.move_status).pack(side='left',padx=6)
        ttk.Label(self.moves_page,text='Unidades e importes netos del reporte. El precio queda en blanco si no hay unidades e importe positivos. Los rangos no son fechas de tickets.',wraplength=1040).pack(fill='x',pady=(0,8))
        grid=ttk.Frame(self.moves_page);grid.pack(fill='both',expand=True);grid.rowconfigure(0,weight=1);grid.columnconfigure(0,weight=1)
        self.moves_tree=ttk.Treeview(grid,columns=[key for key,_,_ in COLUMNS],show='headings')
        for key,title,width in COLUMNS:
            self.moves_tree.heading(key,text=title)
            self.moves_tree.column(key,width=width,minwidth=width,stretch=False,anchor='w' if key in ('fecha','fecha_base','tienda','sku','color','talla') else 'e')
        xbar=ttk.Scrollbar(grid,orient='horizontal',command=self.moves_tree.xview);ybar=ttk.Scrollbar(grid,orient='vertical',command=self.moves_tree.yview)
        self.moves_tree.configure(xscrollcommand=xbar.set,yscrollcommand=ybar.set)
        self.moves_tree.grid(row=0,column=0,sticky='nsew');xbar.grid(row=1,column=0,sticky='ew');ybar.grid(row=0,column=1,sticky='ns')
        self.move_query.trace_add('write',lambda *_:self.schedule_movement_search())
        self.pages.bind('<<NotebookTabChanged>>',self.on_page_changed)
        for col in (0,1,2):graphs.columnconfigure(col,weight=1)
        graphs.rowconfigure(0,weight=2);graphs.rowconfigure(1,weight=3)
        self.trend=tk.Canvas(graphs,bg=owner.active_palette['card'],height=180,highlightthickness=0);self.trend.grid(row=0,column=0,columnspan=3,sticky='nsew',pady=(0,8))
        self.canvases={};self.rank_headers={};self.rank_frames={};self.rank_metrics={}
        for col,key in enumerate(('tienda','color','talla')):
            panel=tk.Frame(graphs,bg=owner.active_palette['card'],highlightthickness=2,highlightbackground=owner.active_palette['card'],highlightcolor=owner.active_palette['card'])
            panel.grid(row=1,column=col,sticky='nsew',padx=(0,6) if col<2 else (0,0))
            panel.columnconfigure(0,weight=1);panel.rowconfigure(1,weight=1)
            head=tk.Frame(panel,bg=owner.active_palette['card']);head.grid(row=0,column=0,columnspan=2,sticky='ew');head.columnconfigure(0,weight=1)
            header=tk.Label(head,anchor='w',font=('Segoe UI',11,'bold'),padx=12,pady=10,bg=owner.active_palette['card'],fg=owner.active_palette['ink'])
            header.grid(row=0,column=0,sticky='ew')
            var=tk.StringVar(self.win,value='Unidades');self.rank_metrics[key]=var
            metric=ttk.Combobox(head,textvariable=var,values=METRICS,state='readonly',width=19)
            metric.grid(row=0,column=1,sticky='e',padx=(0,6),pady=5)
            metric.bind('<<ComboboxSelected>>',lambda e:self.schedule_redraw(True))
            canvas=tk.Canvas(panel,bg=owner.active_palette['card'],height=280,width=250,highlightthickness=0)
            bar=ttk.Scrollbar(panel,orient='vertical',command=lambda *args,k=key:self.scrollbar_ranking(k,*args))
            canvas.configure(yscrollcommand=bar.set)
            canvas.grid(row=1,column=0,sticky='nsew');bar.grid(row=1,column=1,sticky='ns')
            self.canvases[key]=canvas;self.rank_headers[key]=header;self.rank_frames[key]=panel
            canvas.bind('<Configure>',lambda e:self.schedule_redraw(True))
            bar.bind('<ButtonPress-1>',lambda e,k=key:self.start_rank_drag(k),add='+')
            bar.bind('<ButtonRelease-1>',lambda e,k=key:self.end_rank_drag(k),add='+')
        self.graph_reset=tk.Button(graphs,text='Limpiar',command=self.clear_filters,bg='#f2ca5d',fg='#322400',activebackground='#ffde83',activeforeground='#322400',relief='flat',bd=0,padx=12,pady=6,font=('Segoe UI',10,'bold'),cursor='hand2')
        from escala_visual import install_scale
        self.curve_scale=install_scale(self.trend,self.grain,self.refresh_model_curve)
        trend_metric=ttk.Combobox(self.curve_scale,textvariable=self.metric,values=METRICS,state='readonly',width=20)
        trend_metric.pack(side='left',padx=(8,0));trend_metric.bind('<<ComboboxSelected>>',lambda e:self.schedule_redraw())
        self.trend.bind('<Configure>',lambda e:self.schedule_redraw())
        self.tree=ttk.Treeview(detail,columns=('grupo','nombre','unidades','soles','precio','base','indice'),show='headings')
        for key,title,width in [('grupo','Grupo',90),('nombre','Nombre',180),('unidades','Unidades',100),('soles','Ventas S/',130),('precio','Promedio S/ por unidad',160),('base','Venta base S/',130),('indice','Actual / base',110)]:self.tree.heading(key,text=title);self.tree.column(key,width=width,anchor='w' if key in ('grupo','nombre') else 'e')
        bar=ttk.Scrollbar(detail,orient='vertical',command=self.tree.yview);bar.pack(side='right',fill='y');self.tree.pack(fill='both',expand=True);self.tree.configure(yscrollcommand=bar.set)
        self.tree.bind('<Double-Button-1>',self.select_detail)
        self.model.trace_add('write',lambda *_:self.refresh())
        # Opening any list after editing dates must use the new date range too.
        self.model_selector.before_open=self.ensure_current
        for box in self.filter_boxes.values():box.before_open=self.ensure_current
        self.bind_rank_controls()
        self.refresh()

    def toggle_price_mode(self):
        if hasattr(self.owner,'toggle_price_mode'):
            self.owner.toggle_price_mode()
        else:self.sync_price_mode('sin_ceros' if self.price_mode=='neto' else 'neto')

    def sync_price_mode(self,mode):
        from modo_precio import MODES
        self.price_mode=mode;self.price_mode_label.set(MODES[mode]);self.refresh()

    def current_scope(self):
        start,end=validate_model_dates(self.start.get(),self.end.get())
        months=self.months if (start,end)==self.initial_dates else None
        return (self.model.get(),start,end,months,{k:v.get() for k,v in self.filters.items()})

    def refresh_key(self,scope):
        model,start,end,months,filters=scope
        return (model,start,end,None if months is None else frozenset(months),tuple(sorted(filters.items())),self.price_mode,bool(getattr(self.owner,'price_with_igv',False)))

    def ensure_current(self):
        return self.refresh()

    def invalidate_data(self):
        self._data_dirty=True
        if self._refresh_job is None and self.win.winfo_exists():
            self._refresh_job=self.win.after(80,self._refresh_after_revision)

    def _refresh_after_revision(self):
        self._refresh_job=None
        self.refresh(quiet=True)

    def refresh(self,quiet=False):
        if self._refreshing:return False
        self._refreshing=True
        try:
            scope=self.current_scope()
            if not self._data_dirty and self._last_refresh_key==self.refresh_key(scope):return True
            from lectura_temporal import read_pass
            with read_pass(self.owner.db):ok=self._refresh(scope)
            if ok:
                self._data_dirty=False;self._last_refresh_key=self.refresh_key(self.loaded_scope)
            else:self._last_refresh_key=None
            return ok
        except (ValueError,tk.TclError,DatabaseError) as error:
            self._data_dirty=True
            self.note.set('No se pudo actualizar el análisis: '+str(error)+'. Revisa el periodo.')
            if not quiet:messagebox.showerror('Análisis de modelo',str(error),parent=self.win)
            return False
        finally:self._refreshing=False

    def _refresh(self,scope):
        model,start,end,months,filters=scope
        if not isinstance(model,str) or not model or model=='Todas':
            _,_,_,models=model_filter_choices(self.owner.db,start,end,'Todas',filters,months)
            previous=getattr(self,'loaded_scope',(None,))[0]
            model=previous if previous in models else (models[0] if models else '')
            self.model_selector['values']=models
            if not model:
                self.clear_analysis('No hay modelos disponibles en el periodo elegido.')
                return False
            self.model.set(model)
        choices,selected,removed,models=model_filter_choices(self.owner.db,start,end,model,filters,months,self._changed_filter)
        self._changed_filter=None
        from filtros import filter_values
        for key,box in self.filter_boxes.items():
            box['values']=['Todas']+choices[key]
            if filter_values(self.filters[key].get())!=selected[key]:self.filters[key].set(selected[key] or 'Todas')
        self.model_selector['values']=models
        self.rows,self.kpis,self.groups=model_data(self.owner.db,start,end,model,{k:v.get() for k,v in self.filters.items()},months,'Año')
        self.loaded_scope=(model,start,end,months,{k:v.get() for k,v in self.filters.items()})
        from modo_precio import apply_kpis,apply_series,apply_rankings
        with_igv=getattr(self.owner,'price_with_igv',False)
        self.chart_context=apply_rankings(model_chart_context(self.owner.db,start,end,model,self.loaded_scope[4],months,self.kpis['base_comparable']),self.price_mode,with_igv)
        has_filters=any(v.selected for v in self.filters.values())
        self.clear_button.configure(state='normal' if has_filters else 'disabled')
        if has_filters:
            self.graph_reset.place(x=12,rely=1,y=-12,anchor='sw')
            self.graph_reset.lift()
        else:self.graph_reset.place_forget()
        self.kpis=apply_kpis(self.kpis,self.price_mode,with_igv);self.rows=apply_series(self.rows,self.price_mode,with_igv);self.groups=apply_rankings(self.groups,self.price_mode,with_igv)
        k=self.kpis;money=lambda value:'—' if value is None else f'S/ {value:,.2f}'
        units='—' if k['unidades'] is None else f"{k['unidades']:,.0f}"
        q=k.get('precio_base');delta=price_change(k['precio_medio'],q)
        base_label='Año pasado' if k.get('base_anio_anterior') else 'Periodo base'
        delta_text='' if delta is None else f'   |   Variación: {delta:+.2f}%'
        base_units=('-' if k['unidades_base'] is None else f"{k['unidades_base']:,.0f}")
        comparativo=not getattr(self.owner,'excel_comercial',False)
        share=f"   |   Tu participación: {money(k.get('participacion_importe'))}" if comparativo else ''
        self.summary.set(f"{model}   |   Precio por unidad actual{' con IGV' if with_igv else ''}: {money(k['precio_medio'])}   |   {base_label}: {money(q)}{delta_text}\n"
                         f"Unidades netas: {units} vs {base_units}   |   Ventas netas: {money(k['ventas'])} vs {money(k['ventas_base'])}{share}")
        index='-' if k['crecimiento_ventas'] is None else f"{k['crecimiento_ventas']*100:+.2f}%"
        unit_growth='-' if k['crecimiento_unidades'] is None else f"{k['crecimiento_unidades']*100:+.2f}%"
        def basis(amount,qty):
            return 'sin base de precio' if not qty else f'{money(amount)} ÷ {format_cell("unidades",qty)} unid.'
        self.price_basis.set(('Base del promedio (× 1,18 para la vista con IGV): ' if with_igv else 'Base del precio ponderado: ')+basis(k.get('precio_importe'),k.get('precio_unidades'))+
                             '  |  '+base_label+': '+basis(k.get('precio_base_importe'),k.get('precio_base_unidades'))+
                             ('\nTu participación por unidad: '+money(k.get('participacion_por_unidad'))+'  |  '+base_label+': '+money(k.get('participacion_por_unidad_base')) if comparativo else ''))
        self.note.set(f"Cobertura: {k['dias']}/{k['dias_solicitados']} días · Venta base: {money(k['ventas_base'])} · Variación neta: ventas {index}, unidades {unit_growth}. El cálculo activo aparece en el botón; no equivale a un promedio por ticket."+(' Colores y tallas del archivo comercial.' if not comparativo else ' Colores y tallas inferidos: revisar catálogo.')+(' Meses seleccionados en el panel.' if months is not None else ''))
        if removed:
            labels={'tienda':'Tienda','color':'Color','talla':'Talla','temporada':'Temporada'}
            self.note.set(self.note.get()+' Se ajustaron filtros incompatibles con el modelo: '+', '.join(labels[key] for key in removed)+'.')
        if k['resumenes_mensuales']:self.note.set(self.note.get()+f" Resúmenes mensuales en uso; detalle diario {k['dias_diarios']}/{k['dias_solicitados']}."+(' Hay diferencias por conciliar.' if k['meses_por_conciliar'] else ''))
        self.tree.delete(*self.tree.get_children())
        for group,label in [('color','Color'),('talla','Talla'),('tienda','Tienda')]:
            for r in sorted(self.groups[group],key=lambda r:-r['unidades']):
                index=r['total']/r['base'] if r['comparable'] and r['base']>0 else None
                self.tree.insert('','end',values=(label,r['etiqueta'],f"{r['unidades']:,.0f}",f"{r['total']:,.2f}",'—' if r['precio_medio'] is None else f"{r['precio_medio']:,.2f}",'—' if not r['comparable'] else f"{r['base']:,.2f}",'—' if index is None else f'{index*100:.2f}%'))
        self.invalidate_movements()
        self.refresh_model_curve(draw=False)
        self.redraw(follow_selection=True)
        if self.pages.select()==str(self.moves_page):self.render_movements()
        return True

    def clear_analysis(self,message):
        self.summary.set(message);self.price_basis.set('');self.note.set('')
        self.clear_button.configure(state='disabled');self.deactivate_rank();self.cancel_rank_jobs();self._rank_layout.clear()
        self.tree.delete(*self.tree.get_children())
        for canvas in (self.trend,*self.canvases.values()):canvas.delete('all')
        for name in ('groups','loaded_scope'):
            if hasattr(self,name):delattr(self,name)
        self.invalidate_movements()
        self.graph_reset.place_forget()

    def cancel_job(self,attr):
        handle=getattr(self,attr,None)
        if handle is not None:
            try:self.win.after_cancel(handle)
            except tk.TclError:pass
            setattr(self,attr,None)

    def cancel_jobs(self):
        for attr in ('_refresh_job','_redraw_job','_move_search_job','_move_batch_job'):self.cancel_job(attr)
        self.cancel_rank_jobs()
        for event in ('<Button-1>','<MouseWheel>','<Button-4>','<Button-5>'):
            try:self.win.unbind_class(self._rank_event_tag,event)
            except tk.TclError:pass

    def schedule_redraw(self,follow_selection=False):
        self._redraw_follow=self._redraw_follow or follow_selection
        if self._redraw_job is None:self._redraw_job=self.win.after_idle(self._perform_redraw)

    def _perform_redraw(self):
        self._redraw_job=None
        follow=self._redraw_follow;self._redraw_follow=False
        self.redraw(follow_selection=follow)

    def invalidate_movements(self):
        self._movement_selection.difference_update(movement_id(row) for row in self.visible_moves[:self._rendered_move_count])
        self._movement_selection.update(self.moves_tree.selection())
        self.cancel_job('_move_batch_job');self.cancel_job('_move_search_job')
        self._movement_generation+=1;self._movement_data=None;self.visible_moves=[];self._rendered_move_count=0
        self.moves_tree.delete(*self.moves_tree.get_children())
        self.move_status.set('Detalle disponible al abrir esta pestaña')

    def movement_data(self):
        if self._movement_data is None:
            if not hasattr(self,'loaded_scope'):return []
            model,start,end,months,filters=self.loaded_scope
            from lectura_temporal import read_pass
            with read_pass(self.owner.db):
                self._movement_data=movement_rows(self.owner.db,self.rows,'Año',dict(filters,modelo=model),months,self.kpis['base_comparable'])
        return self._movement_data

    def on_page_changed(self,event=None):
        if self.pages.select()==str(self.moves_page):
            if self._movement_data is None or self._move_batch_job is None and (self._rendered_move_count!=len(self.visible_moves) or self._rendered_query!=self.move_query.get()):
                self.render_movements()
        else:
            self.cancel_job('_move_batch_job');self.cancel_job('_move_search_job')

    def schedule_movement_search(self):
        self.cancel_job('_move_search_job')
        if self.pages.select()==str(self.moves_page):self._move_search_job=self.win.after(130,self._run_movement_search)

    def _run_movement_search(self):
        self._move_search_job=None
        if self.pages.select()==str(self.moves_page):self.render_movements()

    def render_movements(self):
        if not hasattr(self,'loaded_scope'):return
        self.cancel_job('_move_batch_job')
        self._movement_generation+=1;generation=self._movement_generation
        current_selection=set(self.moves_tree.selection())
        visible_ids={movement_id(row) for row in self.visible_moves[:self._rendered_move_count]}
        self._movement_selection.difference_update(visible_ids)
        self._movement_selection.update(current_selection)
        data=self.movement_data()
        self._rendered_query=self.move_query.get()
        self.visible_moves=filter_rows(data,self._rendered_query)
        self.moves_tree.delete(*self.moves_tree.get_children())
        self._rendered_move_count=0
        total=len(self.visible_moves)
        self.move_status.set(f'{total:,} de {len(data):,} filas')
        def insert_batch():
            self._move_batch_job=None
            if generation!=self._movement_generation or self.pages.select()!=str(self.moves_page):return
            first=self._rendered_move_count;last=min(first+200,total)
            for row in self.visible_moves[first:last]:
                iid=movement_id(row)
                self.moves_tree.insert('','end',iid=iid,values=[format_cell(key,row[key]) for key,_,_ in COLUMNS])
                if iid in self._movement_selection:self.moves_tree.selection_add(iid)
            self._rendered_move_count=last
            if last<total:self._move_batch_job=self.win.after(8,insert_batch)
        insert_batch()

    def chart_selected(self,key,label):
        return label in self.filters[key].selected

    def chart_filter(self,key,label):
        if key not in self.filters:return
        var=self.filters[key]
        selected=list(var.selected)
        if self.filter_boxes[key].multiple:
            if label in selected:selected.remove(label)
            else:selected.append(label)
            var.set(selected)
        else:var.set('Todas' if selected==[label] else label)
        if label in var.selected:self._last_rank_selection[key]=label
        elif self._last_rank_selection.get(key)==label:self._last_rank_selection.pop(key,None)
        self.filter_changed(key)

    def clear_filters(self):
        self._last_rank_selection.clear()
        self.deactivate_rank()
        for var in self.filters.values():var.set('Todas')
        self._changed_filter=None
        self._reset_rank_scroll=True
        try:self.refresh()
        finally:self._reset_rank_scroll=False

    def select_detail(self,event):
        item=self.tree.identify_row(event.y)
        if not item:return
        row=self.tree.item(item,'values')
        key={'Tienda':'tienda','Color':'color','Talla':'talla'}.get(row[0]) if row else None
        if key:self.chart_filter(key,str(row[1]))

    def filter_changed(self,key):
        self._rank_reveal_after_filter.add(key);self._changed_filter=key;self.refresh()

    def refresh_model_curve(self,draw=True):
        from escala_visual import curve_rows
        if not hasattr(self,'loaded_scope'):return
        model,start,end,months,filters=self.loaded_scope
        try:self.curve_rows=curve_rows(self.owner.db,start,end,self.grain.get(),dict(filters,modelo=model),months,annual_history=True)
        except (ValueError,tk.TclError,DatabaseError) as error:
            self.curve_rows=[]
            if not draw:raise
            if self.win.winfo_exists():messagebox.showerror('Revisar escala del gráfico',str(error),parent=self.win)
            self.redraw();return
        from modo_precio import apply_series
        self.curve_rows=apply_series(self.curve_rows,self.price_mode,getattr(self.owner,'price_with_igv',False))
        if draw:self.redraw()

    def cancel_rank_job(self,jobs,key):
        job=jobs.pop(key,None)
        if job is not None:
            try:self.win.after_cancel(job)
            except tk.TclError:pass

    def cancel_rank_jobs(self):
        for key in set(self._rank_animation):self.cancel_rank_job(self._rank_animation,key)
        self._rank_goal.clear()

    def animate_rank(self,key,target,duration=300):
        from time import monotonic
        canvas=self.canvases[key]
        layout=self._rank_layout.get(key)
        if not layout:return
        _,height,_,content=layout
        target=max(0,min(content-height,target))
        start=max(0,canvas.canvasy(0))
        self.cancel_rank_job(self._rank_animation,key)
        self._rank_goal.pop(key,None)
        if abs(target-start)<1:return
        self._rank_goal[key]=target
        begins=monotonic()
        def tick():
            if not self.win.winfo_exists() or not canvas.winfo_exists():return
            t=min(1,(monotonic()-begins)/(duration/1000))
            eased=t*t*(3-2*t)
            canvas.yview_moveto((start+(target-start)*eased)/content)
            if t<1:self._rank_animation[key]=self.win.after(16,tick)
            else:
                self._rank_animation.pop(key,None)
                self._rank_goal.pop(key,None)
        tick()

    def bind_rank_controls(self):
        # Own bindtag is first so scroll is routed even on a combobox/treeview whose
        # Tk class binding consumes the wheel. No application-global listeners.
        tag=self._rank_event_tag
        def register(widget):
            tags=widget.bindtags()
            if tag not in tags:widget.bindtags((tag,*tags))
            for child in widget.winfo_children():register(child)
        register(self.win)
        self.win.bind_class(tag,'<Button-1>',self.rank_click_event)
        for event in ('<MouseWheel>','<Button-4>','<Button-5>'):
            self.win.bind_class(tag,event,self.rank_wheel_event)

    def rank_key_for_widget(self,widget):
        while widget is not None:
            for key,panel in self.rank_frames.items():
                if widget is panel:return key
            if widget is self.win:break
            widget=getattr(widget,'master',None)
        return None

    def rank_click_event(self,event):
        key=self.rank_key_for_widget(event.widget)
        if key and key!=self._rank_active:
            self.activate_rank(key)
            # When clicking a bar for the first time, activation is the only action.
            # Controls and scrollbar retain their native click behavior.
            if event.widget is self.canvases[key]:return 'break'
        return None

    def rank_wheel_event(self,event):
        key=self.rank_key_for_widget(event.widget)
        if key is not None and key==self._rank_active:return self.scroll_ranking(key,event)
        # Even over another, not-yet-activated chart, the wheel leaves the old
        # card and restores its anchor. The outside widget retains native scroll.
        self.deactivate_rank()
        return None

    def paint_rank_active(self):
        bg=self.owner.active_palette['card']
        for key,panel in self.rank_frames.items():
            color=RANK_ACTIVE_CYAN if key==self._rank_active else bg
            panel.configure(highlightbackground=color,highlightcolor=color)

    def activate_rank(self,key):
        if key not in self.rank_frames or key==self._rank_active:return
        previous=self._rank_active
        self._rank_active=key
        self.paint_rank_active()
        if previous is not None:self.follow_rank(previous)
        # An explicit click interrupts an in-progress return on this card.
        self.cancel_rank_job(self._rank_animation,key)
        self._rank_goal.pop(key,None)

    def deactivate_rank(self):
        key=self._rank_active
        if key is None:return
        self._rank_active=None;self.paint_rank_active()
        self._rank_dragging.discard(key)
        self.follow_rank(key)

    def follow_rank(self,key):
        if key==self._rank_active or key not in self._rank_layout:return
        labels,height,step,content=self._rank_layout[key]
        c=self.canvases[key]
        selected=self.filters[key].selected
        target=selected_scroll_top(labels,selected,max(0,c.canvasy(0)),self._rank_reveal_height.get(key,height),step,content,self._last_rank_selection.get(key)) if selected else 0
        self.animate_rank(key,target)

    def start_rank_drag(self,key):
        self.activate_rank(key)
        self._rank_dragging.add(key)
        self.cancel_rank_job(self._rank_animation,key)
        self._rank_goal.pop(key,None)

    def end_rank_drag(self,key):
        self._rank_dragging.discard(key)

    def scrollbar_ranking(self,key,*args):
        if key!=self._rank_active or key not in self._rank_layout:return
        c=self.canvases[key]
        self.cancel_rank_job(self._rank_animation,key)
        self._rank_goal.pop(key,None)
        if args and args[0]=='scroll' and args[-1]=='units':
            c.yview_scroll(int(args[1])*self._rank_layout[key][2],'units')
        else:c.yview(*args)

    def scroll_ranking(self,key,event):
        if key!=self._rank_active:return None
        if key not in self._rank_layout:return 'break'
        c=self.canvases[key]
        if getattr(event,'num',None)==4:steps=-1
        elif getattr(event,'num',None)==5:steps=1
        else:steps=-getattr(event,'delta',0)/120
        if steps:
            target=self._rank_goal.get(key,max(0,c.canvasy(0)))+steps*self._rank_layout[key][2]
            self.animate_rank(key,target,duration=135)
        return 'break'

    def redraw(self,follow_selection=False):
        self.cancel_job('_redraw_job');self._redraw_follow=False
        if not hasattr(self,'groups'):return
        import visual
        proxy=SimpleNamespace(canvas=self.trend,results=getattr(self,'curve_rows',self.rows),kpis=self.kpis,price_with_igv=getattr(self.owner,'price_with_igv',False),chart_metrics={'tendencia':self.metric.get()})
        type(self.owner).draw_trend(proxy)
        if not hasattr(self,'_rank_fonts'):
            from tkinter import font as tkfont
            self._rank_fonts=(tkfont.Font(self.win,family='Segoe UI',size=10),tkfont.Font(self.win,family='Segoe UI',size=11,weight='bold'))
        label_font,value_font=self._rank_fonts
        step=max(34,value_font.metrics('linespace')+16)
        bg=self.owner.active_palette['card']
        self.trend.configure(bg=bg)
        for key,c in self.canvases.items():
            field={'Unidades':'unidades','Ventas (S/)':'total','Precio promedio (S/)':'precio_medio'}[self.rank_metrics[key].get()]
            previous=max(0,c.canvasy(0));goal=self._rank_goal.get(key)
            self.cancel_rank_job(self._rank_animation,key);self._rank_goal.pop(key,None)
            c.configure(bg=bg,yscrollincrement=1);c.delete('all')
            w=max(c.winfo_width(),250);h=max(c.winfo_height(),1)
            title={'tienda':'Tiendas','color':'Colores','talla':'Tallas'}[key]
            self.rank_headers[key].configure(text=title,bg=bg,fg=visual.NAVY,wraplength=max(64,w-170))
            self.rank_headers[key].master.configure(bg=bg)
            self.rank_frames[key].configure(bg=bg,highlightbackground=RANK_ACTIVE_CYAN if key==self._rank_active else bg,highlightcolor=RANK_ACTIVE_CYAN if key==self._rank_active else bg)
            from detalles import bind_bars,FILTER_GOLD
            from rendimiento import performance_color
            targets=[];bind_bars(c,targets,metric=field,show_performance=key=='tienda',show_growth=key!='tienda',on_select=lambda label,k=key:self.chart_filter(k,label),excel_comercial=getattr(self.owner,'excel_comercial',False))
            rows=sorted(self.chart_context[key],key=lambda r:(r[field] is None,-(r[field] or 0),str(r['etiqueta'])))
            from math import ceil
            # Keep the left selection above the floating control if it would cover a label.
            reserved=(self.graph_reset.winfo_reqheight()+16) if key=='tienda' and any(v.selected for v in self.filters.values()) else 0
            reveal_h=max(step,h-reserved)
            self._rank_reveal_height[key]=reveal_h
            content_height=h+max(0,ceil((len(rows)*step+12-reveal_h)/step))*step
            c.configure(scrollregion=(0,0,w,content_height))
            labels=[str(row['etiqueta']) for row in rows]
            self._rank_layout[key]=(labels,h,step,content_height)
            initial=min(previous,max(0,content_height-h))
            c.yview_moveto(initial/content_height)
            if self._reset_rank_scroll:target=0
            elif follow_selection and (key!=self._rank_active or key in self._rank_reveal_after_filter):
                target=selected_scroll_top(labels,self.filters[key].selected,initial,reveal_h,step,content_height,self._last_rank_selection.get(key)) if self.filters[key].selected else (0 if key!=self._rank_active else initial)
            else:target=initial if goal is None else goal
            self._rank_reveal_after_filter.discard(key)
            if abs(target-initial)>=1:self.animate_rank(key,target)
            if not rows:
                c.create_text(w/2,max(28,h/2),text='Sin datos para estos filtros',fill=visual.MUTED)
                continue
            values=[r[field] for r in rows if r[field] is not None] or [0]
            lo=min(0,min(values));hi=max(0,max(values));span=hi-lo or 1
            def number(r):
                value=r[field]
                return '—' if value is None else f"{value:,.0f}" if field=='unidades' and float(value).is_integer() else f"{value:,.2f}"
            value_width=max(value_font.measure(number(r)) for r in rows)+22
            left=max(62,min(int(w*.43),max(label_font.measure(str(r['etiqueta'])) for r in rows)+24))
            right=max(left+12,w-max(76,value_width))
            pos=lambda n:left+(right-left)*(n-lo)/span
            for i,r in enumerate(rows):
                y=6+i*step;mid=y+step/2;label=str(r['etiqueta']);caption=label
                while caption and label_font.measure(caption)>left-18:
                    caption=caption[:-1]
                if caption!=label:
                    while caption and label_font.measure(caption+'…')>left-18:caption=caption[:-1]
                    caption+='…'
                if self.chart_selected(key,label):
                    c.create_rectangle(6,y+2,w-6,y+step-2,outline=FILTER_GOLD,width=2,tags=('selection_frame',))
                c.create_text(12,mid,text=caption,anchor='w',fill=visual.INK,font=label_font)
                if r[field] is not None:
                    c.create_rectangle(pos(0),mid-8,pos(r[field]),mid+8,fill=performance_color(r,field),outline='')
                c.create_text(w-12,mid,text=number(r),anchor='e',fill=visual.INK,font=value_font)
                targets.append((8,y+3,w-5,y+step-3,r))

    def export(self):
        from tkinter import filedialog
        import csv
        if not self.ensure_current():return
        is_movements=self.pages.select()==str(self.moves_page)
        if is_movements:export_moves=filter_rows(self.movement_data(),self.move_query.get())
        path=filedialog.asksaveasfilename(parent=self.win,defaultextension='.csv',initialfile='Ventas_por_fecha_y_tienda.csv' if is_movements else 'Analisis_modelo.csv',filetypes=[('CSV para Excel','*.csv')])
        if not path:return
        try:
            with open(path,'w',encoding='utf-8-sig',newline='') as file:
                writer=csv.writer(file,delimiter=';')
                if is_movements:
                    writer.writerow(['Modelo',*(title for _,title,_ in COLUMNS)])
                    for row in export_moves:writer.writerow([csv_cell(self.loaded_scope[0]),*(csv_cell(row[key]) for key,_,_ in COLUMNS)])
                    return
                writer.writerow(['Modelo','Desde','Hasta','Meses','Filtros','Grupo','Nombre','Unidades','Ventas S/','Precio promedio S/','Venta base S/'])
                for group in ('color','talla','tienda'):
                    for r in self.groups[group]:writer.writerow([csv_cell(v) for v in [*self.loaded_scope[:3],str(self.loaded_scope[3]),str(self.loaded_scope[4]),group,r['etiqueta'],r['unidades'],r['total'],r['precio_medio'],r['base'] if r['comparable'] else '']])
        except OSError as error:messagebox.showerror('Exportar detalle',str(error),parent=self.win)

def open_model_analysis(owner):return ModelWindow(owner)
