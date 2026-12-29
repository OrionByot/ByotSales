"""Edición local de productos y reglas con vista previa y deshacer."""
import json,csv,tkinter as tk
from tkinter import ttk,messagebox,filedialog
from clasificacion import FIELDS,MODES,save_overrides,save_rule,preview,undo
from busqueda import live_search,matches

LABELS={'categoria':'Categoría','modelo':'Modelo','talla':'Talla','color':'Color'}

class ClassificationEditor:
    def __init__(self,owner):
        self.owner=owner;self.db=owner.db;self.window=tk.Toplevel(owner.root);w=self.window;w.title('Clasificación de productos y diccionario');w.transient(owner.root)
        w.geometry(f'{min(1260,owner.root.winfo_screenwidth()-70)}x{min(820,owner.root.winfo_screenheight()-100)}')
        header=ttk.Frame(w,padding=10);header.pack(fill='x');ttk.Label(header,text='Edita un SKU concreto o enseña al programa cómo interpretar nuevas descripciones.',font=('Segoe UI',11,'bold')).pack(side='left')
        ttk.Button(header,text='Deshacer último cambio',command=self.undo).pack(side='right')
        self.status=tk.StringVar();ttk.Label(w,textvariable=self.status,padding=(10,0,10,6),wraplength=1160).pack(fill='x')
        self.tabs=ttk.Notebook(w);self.tabs.pack(fill='both',expand=True,padx=10,pady=(0,10));self.products=ttk.Frame(self.tabs);self.rules=ttk.Frame(self.tabs);self.tabs.add(self.products,text='Productos');self.tabs.add(self.rules,text='Diccionario y reglas')
        self.build_products();self.build_rules();self.refresh()
        live_search(self.window,self.search,self.refresh_products)
        live_search(self.window,self.rule_search,self.refresh_rules)

    def tree(self,parent,columns):
        frame=ttk.Frame(parent);frame.pack(fill='both',expand=True);tree=ttk.Treeview(frame,columns=[c[0] for c in columns],show='headings',selectmode='browse')
        for key,title,width in columns:tree.heading(key,text=title);tree.column(key,width=width,minwidth=65,stretch=key in ('descripcion','patron','nota'))
        vs=ttk.Scrollbar(frame,orient='vertical',command=tree.yview);vs.pack(side='right',fill='y');hs=ttk.Scrollbar(frame,orient='horizontal',command=tree.xview);hs.pack(side='bottom',fill='x');tree.pack(fill='both',expand=True);tree.configure(yscrollcommand=vs.set,xscrollcommand=hs.set);return tree

    def build_products(self):
        tools=ttk.Frame(self.products,padding=8);tools.pack(fill='x');ttk.Label(tools,text='Buscar SKU o descripción').pack(side='left');self.search=tk.StringVar();entry=ttk.Entry(tools,textvariable=self.search,width=30);entry.pack(side='left',padx=6);entry.bind('<Return>',lambda e:self.refresh_products())
        self.product_scope=tk.StringVar(value='Faltantes');scope=ttk.Combobox(tools,textvariable=self.product_scope,values=['Todos','Faltantes','Sin color','Sin modelo','Conflictos','Corregidos por SKU'],state='readonly',width=20);scope.pack(side='left');scope.bind('<<ComboboxSelected>>',lambda e:self.refresh_products());ttk.Button(tools,text='Buscar',command=self.refresh_products).pack(side='left',padx=6)
        self.product_tree=self.tree(self.products,[('sku','SKU',95),('descripcion','Descripción original',340),('categoria','Categoría',110),('modelo','Modelo',140),('talla','Talla',65),('color','Color',110),('revision','Estado',210)])
        self.product_tree.bind('<<TreeviewSelect>>',self.choose_product)
        form=ttk.LabelFrame(self.products,text='Corregir este SKU',padding=8);form.pack(fill='x',pady=8);self.product_vars={};self.product_boxes={}
        for i,f in enumerate(FIELDS):
            part=ttk.Frame(form);part.grid(row=0,column=i,sticky='ew',padx=5);form.columnconfigure(i,weight=1);ttk.Label(part,text=LABELS[f]).pack(anchor='w');var=tk.StringVar();self.product_vars[f]=var;box=ttk.Combobox(part,textvariable=var,width=18);box.pack(fill='x')
            self.product_boxes[f]=box
        self.source_text=tk.StringVar(value='Selecciona un producto para consultar su clasificación.');ttk.Label(form,textvariable=self.source_text,wraplength=1120).grid(row=1,column=0,columnspan=4,sticky='w',padx=5,pady=8)
        tools=ttk.Frame(form);tools.grid(row=2,column=0,columnspan=4,sticky='ew');ttk.Button(tools,text='Guardar corrección del SKU',command=self.save_product).pack(side='left');ttk.Button(tools,text='Usar producto para crear una regla',command=self.from_product).pack(side='left',padx=8)
        ttk.Label(form,text='Los campos vacíos vuelven a usar reglas o inferencia. La corrección del SKU tiene prioridad sobre el diccionario.',wraplength=1100).grid(row=3,column=0,columnspan=4,sticky='w',pady=(6,0))

    def refresh_products(self):
        query=self.search.get().strip().casefold();scope=self.product_scope.get();self.product_rows={};self.product_tree.delete(*self.product_tree.get_children())
        self.selected_sku=None
        for var in self.product_vars.values():var.set('')
        for field,box in self.product_boxes.items():box['values']=sorted({r[0] for r in self.db.execute('SELECT DISTINCT '+field+" FROM ventas WHERE "+field+" IS NOT NULL AND "+field+"!=''")} | {r[0] for r in self.db.execute('SELECT valor FROM reglas_clasificacion WHERE campo=?',(field,))})
        self.source_text.set('Selecciona un producto para consultar su clasificación.')
        rows=self.db.execute('''SELECT * FROM (SELECT v.*,ROW_NUMBER() OVER(PARTITION BY sku ORDER BY report_id DESC,descripcion) position FROM ventas v) WHERE position=1 ORDER BY sku''').fetchall()
        total=0
        for r in rows:
            if not matches(str(r['sku'])+' '+r['descripcion'],query):continue
            if scope=='Faltantes' and all(r[f] and r[f]!='Sin clasificar' for f in FIELDS):continue
            if scope=='Sin color' and r['color'] and r['color']!='Sin clasificar':continue
            if scope=='Sin modelo' and r['modelo'] and r['modelo']!='Sin clasificar':continue
            if scope=='Conflictos' and 'Conflicto' not in r['revision']:continue
            if scope=='Corregidos por SKU' and not self.db.execute('SELECT 1 FROM catalogo WHERE sku=?',(r['sku'],)).fetchone():continue
            total+=1
            if len(self.product_rows)>=700:continue
            self.product_rows[r['sku']]=dict(r);self.product_tree.insert('','end',iid=r['sku'],values=[r[c] for c in ('sku','descripcion',*FIELDS,'revision')])
        self.status.set(f'Productos encontrados: {total}. Mostrando {len(self.product_rows)}. Usa Buscar para localizar un SKU concreto.')

    def choose_product(self,_=None):
        selected=self.product_tree.selection()
        if not selected:return
        self.selected_sku=selected[0];r=self.product_rows[self.selected_sku]
        for f,var in self.product_vars.items():var.set(r[f] if r[f]!='Sin clasificar' else '')
        origin=self.db.execute('SELECT detalle FROM clasificacion_origen WHERE sku=? AND descripcion=?',(r['sku'],r['descripcion'])).fetchone();sources=json.loads(origin[0]) if origin else {}
        labels=[]
        for f in FIELDS:
            source=sources.get(f,'Inferencia')
            if source.startswith('Regla: '):
                rule=self.db.execute('SELECT patron,valor FROM reglas_clasificacion WHERE id=?',(source[7:],)).fetchone();source=('Diccionario: '+rule['patron']+' → '+rule['valor']) if rule else 'Regla guardada'
            labels.append(LABELS[f]+': '+source)
        self.source_text.set('SKU '+r['sku']+' · '+' | '.join(labels))

    def changed(self,message):
        from filtros import filter_values
        for field,var in self.owner.filters.items():
            current=filter_values(var.get());table='productos' if field in ('linea','temporada','sku_padre') else 'ventas';valid={r[0] for r in self.db.execute('SELECT DISTINCT '+field+' FROM '+table)}
            if current and any(v not in valid for v in current):var.set([v for v in current if v in valid])
        self.owner.refresh();self.refresh();self.status.set(message)

    def save_product(self):
        if not getattr(self,'selected_sku',None):messagebox.showinfo('Clasificación','Selecciona primero un producto.',parent=self.window);return
        try:
            count=save_overrides(self.db,[{'sku':self.selected_sku,**{f:v.get() for f,v in self.product_vars.items()}}]);self.changed(f'Corrección guardada para el SKU {self.selected_sku}. Clasificaciones actualizadas: {count}.')
        except (ValueError,TypeError) as e:messagebox.showerror('Revisar corrección',str(e),parent=self.window)

    def build_rules(self):
        tools=ttk.Frame(self.rules,padding=8);tools.pack(fill='x');self.rule_search=tk.StringVar();entry=ttk.Entry(tools,textvariable=self.rule_search,width=30);entry.pack(side='left');entry.bind('<Return>',lambda e:self.refresh_rules());ttk.Button(tools,text='Buscar regla',command=self.refresh_rules).pack(side='left',padx=6)
        self.only_conflicts=tk.BooleanVar();ttk.Checkbutton(tools,text='Solo conflictos del Excel',variable=self.only_conflicts,command=self.refresh_rules).pack(side='left');ttk.Button(tools,text='Exportar diccionario CSV',command=self.export_rules).pack(side='right')
        self.rule_tree=self.tree(self.rules,[('activo','Estado',100),('campo','Campo',95),('patron','Patrón',280),('valor','Significado',160),('modo','Coincidencia',145),('prioridad','Prioridad',75),('nota','Origen y observación',280)])
        self.rule_tree.bind('<<TreeviewSelect>>',self.choose_rule)
        form=ttk.LabelFrame(self.rules,text='Crear o editar una regla',padding=8);form.pack(fill='x',pady=7);self.rule_vars={'campo':tk.StringVar(value='modelo'),'patron':tk.StringVar(),'valor':tk.StringVar(),'modo':tk.StringVar(value='Palabra/frase'),'prioridad':tk.StringVar(value='100'),'activo':tk.BooleanVar(value=True)}
        for i,(field,label,choices) in enumerate([('campo','Campo',FIELDS),('patron','Palabra o patrón',None),('valor','Significado',None),('modo','Coincidencia',MODES),('prioridad','Prioridad',None)]):
            col=ttk.Frame(form);col.grid(row=0,column=i,padx=4,sticky='ew');form.columnconfigure(i,weight=2 if field=='patron' else 1);ttk.Label(col,text=label).pack(anchor='w')
            if choices:box=ttk.Combobox(col,textvariable=self.rule_vars[field],values=choices,state='readonly',width=19 if field=='modo' else 10)
            else:box=ttk.Entry(col,textvariable=self.rule_vars[field],width=24 if field=='patron' else 13)
            box.pack(fill='x')
        ttk.Checkbutton(form,text='Regla activa',variable=self.rule_vars['activo']).grid(row=1,column=0,sticky='w',pady=6)
        tools=ttk.Frame(form);tools.grid(row=1,column=1,columnspan=4,sticky='ew');ttk.Button(tools,text='Nueva regla',command=self.new_rule).pack(side='left');ttk.Button(tools,text='Ver coincidencias',command=self.preview).pack(side='left',padx=6);ttk.Button(tools,text='Guardar y aplicar regla',command=self.save_rule).pack(side='left')
        ttk.Label(form,text='Ejemplo: color, prefijo BLANC*, significado BLANCO. Palabra/frase respeta palabras completas. Mayor prioridad gana; si empata, gana el patrón más específico. La corrección por SKU siempre tiene prioridad.',wraplength=1120).grid(row=2,column=0,columnspan=5,sticky='w')
        palette=getattr(self.owner,'active_palette',{'card':'white','ink':'black'});self.preview_text=tk.Text(form,height=5,wrap='word',background=palette['card'],foreground=palette['ink']);self.preview_text.grid(row=3,column=0,columnspan=5,sticky='ew',pady=(6,0));self.preview_text.configure(state='disabled')

    def refresh_rules(self):
        self.rule_rows={};self.rule_tree.delete(*self.rule_tree.get_children());query=self.rule_search.get().casefold()
        for r in self.db.execute('SELECT * FROM reglas_clasificacion ORDER BY prioridad DESC,campo,patron,valor'):
            if self.only_conflicts.get() and not r['nota'].startswith('Conflicto del Excel'):continue
            if not matches(' '.join(str(r[k]) for k in ('campo','patron','valor','nota')),query):continue
            self.rule_rows[r['id']]=dict(r);status='Activa' if r['activo'] else 'Por revisar' if r['nota'].startswith('Conflicto del Excel') else 'Desactivada'
            self.rule_tree.insert('','end',iid=r['id'],values=(status,LABELS[r['campo']],r['patron'],r['valor'],r['modo'],r['prioridad'],r['origen']+' · '+r['nota']))

    def choose_rule(self,_=None):
        selected=self.rule_tree.selection()
        if not selected:return
        self.edit_rule=dict(self.rule_rows[selected[0]])
        for key,var in self.rule_vars.items():var.set(self.edit_rule[key])

    def new_rule(self):
        self.edit_rule={};self.rule_tree.selection_remove(self.rule_tree.selection())
        for key,value in {'campo':'modelo','patron':'','valor':'','modo':'Palabra/frase','prioridad':'100','activo':True}.items():self.rule_vars[key].set(value)

    def from_product(self):
        if not getattr(self,'selected_sku',None):return
        self.new_rule();field='color' if self.product_vars['color'].get() else 'modelo';value=self.product_vars[field].get();self.rule_vars['campo'].set(field);self.rule_vars['patron'].set(value);self.rule_vars['valor'].set(value);self.tabs.select(self.rules)

    def rule_value(self):
        values=dict(getattr(self,'edit_rule',{}));values.update({k:v.get() for k,v in self.rule_vars.items()})
        if values.get('nota','').startswith('Conflicto del Excel') and values['activo']:
            values['nota']='Regla revisada por el usuario';values['prioridad']=max(100,int(values['prioridad']))
        return values

    def preview(self):
        try:
            r=self.rule_value();count,rows=preview(self.db,r);text=f"Coincidencias conocidas: {count}. Campo {r['campo']} → {r['valor']}\n"+'\n'.join(row['sku']+' · '+row['descripcion'] for row in rows)
            self.preview_text.configure(state='normal');self.preview_text.delete('1.0','end');self.preview_text.insert('1.0',text);self.preview_text.configure(state='disabled')
        except (ValueError,TypeError) as e:messagebox.showerror('Revisar regla',str(e),parent=self.window)

    def save_rule(self):
        try:count=save_rule(self.db,self.rule_value());self.changed(f'Regla guardada. Clasificaciones actualizadas: {count}. También se aplicará a futuras descargas.');self.new_rule()
        except (ValueError,TypeError) as e:messagebox.showerror('Revisar regla',str(e),parent=self.window)

    def undo(self):
        try:count=undo(self.db);self.changed(f'Último cambio deshecho. Clasificaciones actualizadas: {count}.')
        except ValueError as e:messagebox.showinfo('Deshacer',str(e),parent=self.window)

    def export_rules(self):
        path=filedialog.asksaveasfilename(parent=self.window,defaultextension='.csv',initialfile='Diccionario_ByotSales.csv',filetypes=[('CSV para Excel','*.csv')])
        if not path:return
        with open(path,'w',encoding='utf-8-sig',newline='') as f:
            writer=csv.writer(f,delimiter=';');writer.writerow(['campo','patron','valor','modo','prioridad','activo','origen','nota']);writer.writerows(tuple(r[k] for k in ('campo','patron','valor','modo','prioridad','activo','origen','nota')) for r in self.db.execute('SELECT * FROM reglas_clasificacion ORDER BY campo,patron'))
        self.status.set('Diccionario exportado para consulta. Los cambios se guardan desde este editor.')

    def refresh(self):self.refresh_products();self.refresh_rules()
