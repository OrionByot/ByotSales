"""Edición local de productos y reglas con vista previa y deshacer."""
import json,csv,tkinter as tk
from tkinter import ttk,messagebox,filedialog
from clasificacion import FIELDS,MODES,save_overrides,save_rule,preview,undo,missing_field,pending_polo
from busqueda import live_search,matches,search_key

LABELS={'categoria':'Categoría','modelo':'Modelo','talla':'Talla','color':'Color'}

def ranked_choices(query,values,aliases=()):
    from clasificacion import norm
    q=norm(query)
    if not q:return list(values)
    preferred={norm(v) for pattern,v in aliases if norm(pattern).rstrip('*')==q}
    def rank(value):
        v=norm(value)
        if v==q:return (0,v)
        if v in preferred:return (1,v)
        if v.startswith(q):return (2,len(v),v)
        if q in v:return (3,len(v),v)
        return (4,v)
    return sorted((v for v in values if rank(v)[0]<4),key=rank)

class SuggestBox(ttk.Combobox):
    def __init__(self,parent,**options):
        super().__init__(parent,**options)
        self.options=[];self.aliases=[];self.typed=None;self.completed=None
        self.configure(postcommand=self.before_open)
        self.bind('<KeyRelease>',self.on_key,add='+')
        self.bind('<<ComboboxSelected>>',lambda _e:self.reset(),add='+')
        self.bind('<FocusIn>',lambda _e:self.reset(),add='+')

    def set_choices(self,values,aliases=()):
        self.options=sorted({str(v) for v in values if v not in (None,'','Sin clasificar')},key=str.casefold)
        self.aliases=list(aliases);self.reset()

    def reset(self):
        self.typed=None;self.completed=None;self.configure(values=self.options)

    def before_open(self):
        query=self.typed if self.completed==self.get() or self.typed==self.get() else None
        self.configure(values=ranked_choices(query or '',self.options,self.aliases))

    def on_key(self,event):
        if event.keysym in ('Up','Down','Left','Right','Tab','Return','Escape','Home','End','Prior','Next','Shift_L','Shift_R','Control_L','Control_R','Alt_L','Alt_R'):return
        q=self.get();self.typed=q;self.completed=None
        choices=ranked_choices(q,self.options,self.aliases);self.configure(values=choices)
        if not q or not choices or event.keysym in ('BackSpace','Delete') or not event.char or not event.char.isprintable():return
        # A suffix is a visible suggestion, not a saved change.
        top=choices[0]
        if top.casefold().startswith(q.casefold()) and len(top)>len(q):
            self.set(top);self.icursor(len(q));self.selection_range(len(q),'end');self.completed=top

def clean_value(value):
    return '' if value in (None,'Sin clasificar') else str(value).strip()

def edited_fields(original,values):
    return [f for f in FIELDS if ('' if pending_polo(f,original.get(f)) else clean_value(original.get(f)))!=clean_value(values.get(f))]

def suggested_pattern(description,old,new):
    from clasificacion import matches
    # Never infer an unrelated abbreviation. Only suggest words actually present.
    for value in (clean_value(old),clean_value(new)):
        if value and matches(description,value,'Palabra/frase'):return value
    return ''

def original_ficha_fields(raw):
    from clasificacion import norm
    try: fields=json.loads(raw or '{}')
    except (ValueError,TypeError):fields={}
    if not isinstance(fields,dict):return []
    excluded=('PRECIO','COSTO','VENTA','IMPORTE','UNIDADES','MIX TIENDAS','STOCK','MARGEN')
    return [(str(k),str(v) if v not in (None,'') else '(Sin dato)') for k,v in fields.items()
            if not any(term in norm(k) for term in excluded)]

class ClassificationEditor:
    def __init__(self,owner,parent=None):
        self.owner=owner;self.db=owner.db
        if parent is None:
            self.window=tk.Toplevel(owner.root);self.window.title('Productos y diccionario');self.window.resizable(True,True)
            from ventana_area import fit_window
            fit_window(self.window,owner.root,1260,820)
        else:
            self.window=ttk.Frame(parent);self.window.pack(fill='both',expand=True)
        w=self.window
        header=ttk.Frame(w,padding=(5,2));header.pack(fill='x');ttk.Label(header,text='Edita un SKU concreto o enseña al programa cómo interpretar nuevas descripciones.',font=('Segoe UI',11,'bold')).pack(side='left')
        ttk.Button(header,style='Compact.TButton',text='Deshacer último cambio',command=self.undo).pack(side='right')
        self.status=tk.StringVar();ttk.Label(w,textvariable=self.status,padding=(10,0,10,2),wraplength=1160).pack(fill='x')
        self.tabs=ttk.Notebook(w);self.tabs.pack(fill='both',expand=True,padx=10,pady=(0,4));self.products=ttk.Frame(self.tabs);self.rules=ttk.Frame(self.tabs);self.tabs.add(self.products,text='Productos');self.tabs.add(self.rules,text='Diccionario y reglas')
        self.build_products();self.build_rules()
        if parent is None:self.refresh()
        else:self.status.set('El cat\u00e1logo se carga al abrir esta pesta\u00f1a.')
        live_search(self.window,self.search,self.refresh_products)
        live_search(self.window,self.rule_search,self.refresh_rules)

    def tree(self,parent,columns):
        frame=ttk.Frame(parent);frame.pack(fill='both',expand=True);tree=ttk.Treeview(frame,columns=[c[0] for c in columns],show='headings',selectmode='browse')
        for key,title,width in columns:tree.heading(key,text=title);tree.column(key,width=width,minwidth=65,stretch=key in ('descripcion','patron','nota'))
        vs=ttk.Scrollbar(frame,orient='vertical',command=tree.yview);vs.pack(side='right',fill='y');hs=ttk.Scrollbar(frame,orient='horizontal',command=tree.xview);hs.pack(side='bottom',fill='x');tree.pack(fill='both',expand=True);tree.configure(yscrollcommand=vs.set,xscrollcommand=hs.set);return tree

    def build_products(self):
        tools=ttk.Frame(self.products,padding=(5,3));tools.pack(fill='x');ttk.Label(tools,text='Buscar SKU o descripción').pack(side='left');self.search=tk.StringVar();entry=ttk.Entry(tools,textvariable=self.search,width=30);entry.pack(side='left',padx=6);entry.bind('<Return>',lambda e:self.refresh_products())
        self.product_scope=tk.StringVar(value='Todos');scope=ttk.Combobox(tools,textvariable=self.product_scope,values=['Todos','Faltantes','Sin color','Sin modelo','Sin talla','Sin categoría','Conflictos','Corregidos por SKU'],state='readonly',width=20);scope.pack(side='left');scope.bind('<<ComboboxSelected>>',lambda e:self.refresh_products());ttk.Button(tools,style='Compact.TButton',text='Buscar',command=self.refresh_products).pack(side='left',padx=6)
        self.product_page=0;self.page_size=700;self.product_sort=('sku',False)
        self.page_caption=tk.StringVar()
        paging=ttk.Frame(tools);paging.pack(side='right')
        self.page_back=ttk.Button(paging,text='<',width=3,style='Compact.TButton',command=lambda:self.change_product_page(-1));self.page_back.pack(side='left')
        ttk.Label(paging,textvariable=self.page_caption).pack(side='left',padx=5)
        self.page_next=ttk.Button(paging,text='>',width=3,style='Compact.TButton',command=lambda:self.change_product_page(1));self.page_next.pack(side='left')
        self.product_tree=self.tree(self.products,[('sku','SKU',95),('descripcion','Descripción original',340),('categoria','Categoría',110),('modelo','Modelo',140),('talla','Talla',65),('color','Color',110),('revision','Estado',210)])
        for field in self.product_tree['columns']:self.product_tree.heading(field,command=lambda f=field:self.sort_products(f))
        self.product_tree.bind('<<TreeviewSelect>>',self.choose_product)
        self.product_tree.bind('<Motion>', self.hover_cell_text)
        self.product_tree.bind('<Button-1>', self.start_tree_text)
        self.product_tree.bind('<B1-Motion>',self.drag_cell_text)
        self.product_tree.bind('<ButtonRelease-1>',self.end_cell_text)
        self.product_tree.bind('<Double-1>', self.edit_cell_product)
        self.product_tree.bind('<Button-3>', self.cell_text_menu)
        self.product_tree.bind('<Control-c>', self.copy_current_cell)
        self.product_tree.bind('<Configure>', lambda e: self.close_cell_text())
        self.product_tree.bind('<MouseWheel>',lambda e:self.close_cell_text(),add='+')
        form=ttk.LabelFrame(self.products,text='Corregir este SKU',padding=5);form.pack(side='bottom',fill='x',pady=(8,0),before=self.product_tree.master);self.product_vars={};self.product_boxes={}
        for i,f in enumerate(FIELDS):
            part=ttk.Frame(form);part.grid(row=0,column=i,sticky='ew',padx=5);form.columnconfigure(i,weight=1);ttk.Label(part,text=LABELS[f]).pack(anchor='w');var=tk.StringVar();self.product_vars[f]=var;box=SuggestBox(part,textvariable=var,width=18);box.pack(fill='x')
            self.product_boxes[f]=box
        self.source_text=tk.StringVar(value='Selecciona un producto para consultar su clasificación.');ttk.Label(form,textvariable=self.source_text,wraplength=1120).grid(row=1,column=0,columnspan=4,sticky='w',padx=5,pady=4)
        tools=ttk.Frame(form);tools.grid(row=2,column=0,columnspan=4,sticky='ew');ttk.Button(tools,style='Compact.TButton',text='Guardar corrección del SKU',command=self.save_product).pack(side='left');self.rule_from_button=ttk.Button(tools,style='Compact.TButton',text='Usar producto para crear una regla',command=self.from_product);self.rule_from_button.pack(side='left',padx=8);ttk.Button(tools,style='Compact.TButton',text='Ver ficha original',command=self.open_original_ficha).pack(side='left',padx=4)
        ttk.Label(form,text='Los campos vacíos vuelven a usar reglas o inferencia. La corrección del SKU tiene prioridad sobre el diccionario.',wraplength=1100).grid(row=3,column=0,columnspan=4,sticky='w',pady=(6,0))

    def open_original_ficha(self):
        sku=getattr(self,'selected_sku',None)
        if not sku:
            messagebox.showinfo('Ficha original','Selecciona un SKU mediante doble clic.',parent=self.window);return
        row=self.db.execute('SELECT * FROM productos WHERE sku=?',(sku,)).fetchone()
        fields=original_ficha_fields(row['ficha_json']) if row is not None else []
        report=self.product_rows.get(sku) or getattr(self,'last_rule_context',{}).get('original',{})
        existing=getattr(self,'original_ficha_window',None)
        if existing is not None and existing.winfo_exists():existing.destroy()
        win=tk.Toplevel(self.window);self.original_ficha_window=win
        win.title('Ficha original de Oechsle - SKU '+str(sku));win.geometry('740x570');win.minsize(460,320)
        win.transient(self.window.winfo_toplevel())
        ttk.Label(win,text='Ficha original de Oechsle',font=('Segoe UI',14,'bold'),padding=(14,11)).pack(anchor='w')
        caption='SKU '+str(sku)
        if row is not None and row['fuente']:caption+='  |  '+str(row['fuente'])
        ttk.Label(win,text=caption,wraplength=690,padding=(14,0,14,9)).pack(anchor='w')
        body=ttk.Frame(win,padding=(14,0,14,10));body.pack(fill='both',expand=True)
        palette=getattr(self.owner,'active_palette',{'card':'white','ink':'black'})
        text=tk.Text(body,wrap='word',font=('Segoe UI',11),background=palette['card'],foreground=palette['ink'],relief='flat',padx=12,pady=8,exportselection=False)
        text.tag_configure('field',font=('Segoe UI',10,'bold'),spacing1=7)
        bar=ttk.Scrollbar(body,orient='vertical',command=text.yview);bar.pack(side='right',fill='y');text.pack(fill='both',expand=True);text.configure(yscrollcommand=bar.set)
        if not fields:
            text.insert('end','No se conserva una ficha original completa para este SKU.\n\n')
            if report.get('descripcion'):text.insert('end','Descripción original de venta:\n'+str(report['descripcion']))
            if row is not None:
                for key,label in [('linea','Línea registrada'),('estilo','Estilo registrado'),('sku_padre','SKU padre'),('temporada','Temporada'),('marca','Marca')]:
                    if row[key]:text.insert('end','\n'+label+': '+str(row[key]))
        else:
            for label,value in fields:
                text.insert('end',label+'\n','field');text.insert('end',value+'\n')
        text.configure(state='disabled')
        def copy_all():
            text.clipboard_clear();text.clipboard_append(text.get('1.0','end-1c'))
        text.bind('<Control-a>',lambda e:(text.tag_add('sel','1.0','end-1c'),'break')[-1])
        text.bind('<Escape>',lambda e:win.destroy())
        footer=ttk.Frame(win,padding=(14,0,14,10));footer.pack(fill='x')
        ttk.Label(footer,text='Solo lectura. Selecciona texto y copia con Ctrl+C.').pack(side='left')
        ttk.Button(footer,text='Copiar ficha',style='Compact.TButton',command=copy_all).pack(side='right',padx=(6,0))
        ttk.Button(footer,text='Cerrar',style='Compact.TButton',command=win.destroy).pack(side='right')
        win.bind('<Escape>',lambda e:win.destroy());text.focus_set()

    def close_cell_text(self):
        editor=getattr(self,'cell_text_editor',None)
        self.cell_text_editor=None
        self.hover_text_cell=None
        if editor is not None and editor.winfo_exists():
            editor.destroy()

    def cell_at(self,event):
        tree=self.product_tree
        if tree.identify_region(event.x,event.y)!='cell':return None
        row=tree.identify_row(event.y);column=tree.identify_column(event.x)
        if not row or not column:return None
        return row,column

    def hover_cell_text(self,event):
        if getattr(self,'text_dragging',False):return
        cell=self.cell_at(event)
        if not cell or getattr(self,'hover_text_cell',None)==cell:return
        editor=getattr(self,'cell_text_editor',None)
        if editor is not None and editor.winfo_exists() and editor.selection_present() and editor.focus_get()==editor:
            return
        self.show_cell_text(*cell,focus=False)

    def start_tree_text(self,event):
        cell=self.cell_at(event)
        if not cell:
            self.close_cell_text();return
        editor=self.show_cell_text(*cell,focus=False)
        if editor:return self.start_cell_text(event)

    def start_cell_text(self,event):
        editor=getattr(self,'cell_text_editor',None)
        if editor is None or not editor.winfo_exists():return
        editor.focus_set()
        index=editor.index('@'+str(event.x_root-editor.winfo_rootx()))
        editor.selection_clear();editor.icursor(index)
        self.text_anchor=index;self.text_dragging=True
        return 'break'

    def drag_cell_text(self,event):
        editor=getattr(self,'cell_text_editor',None)
        if not getattr(self,'text_dragging',False) or editor is None or not editor.winfo_exists():return
        idx=editor.index('@'+str(event.x_root-editor.winfo_rootx()))
        first,last=sorted((self.text_anchor,idx))
        editor.selection_range(first,last);editor.icursor(idx)
        return 'break'

    def end_cell_text(self,event):
        self.text_dragging=False

    def edit_cell_product(self,event):
        cell=self.cell_at(event)
        if cell:return self.edit_product_cell(*cell)

    def edit_product_cell(self,row,column):
        tree=self.product_tree
        self.text_dragging=False
        if not tree.exists(row):return 'break'
        if getattr(self,'selected_sku',None)!=row:
            tree.selection_set(row);tree.focus(row)
            self.choose_product()
        cols=list(tree['columns'])
        name=cols[int(column[1:])-1]
        field=name if name in self.product_boxes else 'modelo'
        self.show_cell_text(row,column,focus=False)
        self.product_boxes[field].focus_set()
        return 'break'

    def show_cell_text(self,row,column,focus=True):
        tree=self.product_tree
        self.close_cell_text()
        if not tree.exists(row):return
        bbox=tree.bbox(row,column)
        if not bbox:return
        self.hover_text_cell=(row,column)
        self.active_text_cell=(row,column)
        x,y,w,h=bbox
        value=tree.set(row,column)
        style=ttk.Style(tree)
        bg=style.lookup('Treeview','background') or 'white'
        fg=style.lookup('Treeview','foreground') or 'black'
        if row in tree.selection():
            bg=style.lookup('Treeview','background',('selected',)) or bg
            fg=style.lookup('Treeview','foreground',('selected',)) or fg
        editor=tk.Entry(tree,exportselection=False,relief='flat',borderwidth=0,highlightthickness=0,
                        readonlybackground=bg,foreground=fg,cursor='xterm')
        editor.insert(0,value);editor.configure(state='readonly')
        editor.place(x=x+2,y=y,width=max(4,w-3),height=h)
        self.cell_text_editor=editor
        if focus:editor.focus_set()
        editor.icursor(0)
        editor.bind('<Button-1>',self.start_cell_text)
        editor.bind('<B1-Motion>',self.drag_cell_text)
        editor.bind('<ButtonRelease-1>',self.end_cell_text)
        editor.bind('<Double-1>',lambda e:self.edit_product_cell(row,column))
        editor.bind('<Escape>',lambda e:(self.close_cell_text(),tree.focus_set(),'break')[-1])
        editor.bind('<Control-c>',lambda e:self.copy_cell_fragment(editor))
        editor.bind('<Control-a>',lambda e:(editor.selection_range(0,'end'),'break')[-1])
        editor.bind('<MouseWheel>',lambda e:(self.close_cell_text(),tree.yview_scroll(-int(e.delta/120),'units'),'break')[-1])
        editor.bind('<Button-3>',lambda e:self.text_editor_menu(e,row,column))
        return editor

    def copy_cell_fragment(self,editor):
        if editor.winfo_exists():
            value=editor.get()[editor.index('sel.first'):editor.index('sel.last')] if editor.selection_present() else editor.get()
            editor.clipboard_clear();editor.clipboard_append(value)
        return 'break'

    def text_editor_menu(self,event,row,column):
        editor=self.cell_text_editor
        menu=tk.Menu(editor,tearoff=False)
        def copy_fragment():
            if editor.winfo_exists():
                self.copy_cell_fragment(editor)
        menu.add_command(label='Copiar',command=copy_fragment)
        menu.add_command(label='Editar producto',command=lambda:self.edit_product_cell(row,column))
        try:menu.tk_popup(event.x_root,event.y_root)
        finally:menu.grab_release()
        return 'break'

    def copy_current_cell(self,event=None):
        tree=self.product_tree
        row,column=getattr(self,'active_text_cell',('', '#2'))
        selection=tree.selection()
        if not selection:return 'break'
        if row!=selection[0]:row,column=selection[0],'#2'
        if tree.exists(row):
            tree.clipboard_clear();tree.clipboard_append(tree.set(row,column))
        return 'break'

    def cell_text_menu(self,event):
        cell=self.cell_at(event)
        if not cell:return
        row,column=cell
        self.product_tree.selection_set(row)
        self.active_text_cell=cell
        menu=tk.Menu(self.product_tree,tearoff=False)
        menu.add_command(label='Seleccionar fragmento',command=lambda:self.show_cell_text(row,column))
        menu.add_command(label='Copiar celda',command=self.copy_current_cell)
        try:menu.tk_popup(event.x_root,event.y_root)
        finally:menu.grab_release()
        return 'break'

    def _product_cache(self):
        revision=self.revision()
        if getattr(self,'_product_cache_revision',None)==revision:return
        self.known_values={};self.known_aliases={}
        for field,box in self.product_boxes.items():
            vals={r[0] for r in self.db.execute('SELECT DISTINCT '+field+" FROM ventas WHERE "+field+" IS NOT NULL AND "+field+"!=''")}
            aliases=[(r[0],r[1]) for r in self.db.execute('SELECT patron,valor FROM reglas_clasificacion WHERE campo=? AND activo=1',(field,))]
            vals.update(v for _,v in aliases);vals={v for v in vals if not pending_polo(field,v)}
            aliases=[(k,v) for k,v in aliases if not pending_polo(field,v)]
            self.known_values[field]=vals;self.known_aliases[field]=aliases;box.set_choices(vals,aliases)
        self._corrected_skus={r[0] for r in self.db.execute('SELECT sku FROM catalogo')}
        self._catalog_rows=[(dict(r),search_key(str(r['sku'])+' '+str(r['descripcion'] or ''))) for r in self.db.execute(
            """SELECT * FROM (SELECT v.*,ROW_NUMBER() OVER(PARTITION BY v.sku ORDER BY r.activo DESC,v.report_id DESC,v.descripcion) position
            FROM ventas v JOIN reports r ON r.id=v.report_id) WHERE position=1 ORDER BY sku""")]
        self._product_cache_revision=revision

    def refresh_products(self):
        self._product_cache()
        query=search_key(self.search.get());scope=self.product_scope.get()
        signature=(query,scope)
        if getattr(self,'_product_filter_signature',None)!=signature:self.product_page=0
        self._product_filter_signature=signature
        words=query.split()
        rows=[]
        for r,searchable in self._catalog_rows:
            if not all(word in searchable for word in words):continue
            if scope=='Faltantes' and not any(missing_field(f,r[f]) for f in FIELDS):continue
            if scope=='Sin categor\u00eda' and not missing_field('categoria',r['categoria']):continue
            if scope=='Sin color' and not missing_field('color',r['color']):continue
            if scope=='Sin modelo' and not missing_field('modelo',r['modelo']):continue
            if scope=='Sin talla' and not missing_field('talla',r['talla']):continue
            if scope=='Conflictos' and 'Conflicto' not in r['revision']:continue
            if scope=='Corregidos por SKU' and r['sku'] not in self._corrected_skus:continue
            rows.append(r)
        field,reverse=self.product_sort
        self._filtered_products=sorted(rows,key=lambda r:(search_key(r.get(field)),str(r['sku'])),reverse=reverse)
        self.render_product_page()

    def sort_products(self,field):
        current,reverse=self.product_sort
        self.product_sort=(field,not reverse if current==field else False)
        self.product_page=0;self.refresh_products()

    def change_product_page(self,step):
        self.product_page+=step;self.render_product_page()

    def render_product_page(self):
        self.close_cell_text();self.product_rows={};self.product_tree.delete(*self.product_tree.get_children());self.selected_sku=None
        for var in self.product_vars.values():var.set('')
        self.update_rule_suggestions()
        self.source_text.set('Selecciona un producto para consultar su clasificaci\u00f3n.')
        rows=self._filtered_products;total=len(rows);pages=max(1,(total+self.page_size-1)//self.page_size)
        self.product_page=max(0,min(self.product_page,pages-1))
        first=self.product_page*self.page_size;last=min(first+self.page_size,total)
        for r in rows[first:last]:
            self.product_rows[r['sku']]=r
            self.product_tree.insert('','end',iid=r['sku'],values=[('Pendiente: polo MC/ML' if c=='categoria' and pending_polo(c,r[c]) else 'Sin clasificar: categoria' if c=='revision' and pending_polo('categoria',r['categoria']) else r[c]) for c in ('sku','descripcion',*FIELDS,'revision')])
        self.page_caption.set(f'{self.product_page+1}/{pages}')
        self.page_back.configure(state='normal' if self.product_page else 'disabled')
        self.page_next.configure(state='normal' if self.product_page+1<pages else 'disabled')
        self.status.set(f'Productos encontrados: {total}. Mostrando {first+1 if total else 0}-{last}. P\u00e1gina {self.product_page+1}/{pages}.')
        self.product_tree.yview_moveto(0)

    def choose_product(self,_=None):
        selected=self.product_tree.selection()
        if not selected:return
        self.selected_sku=selected[0];r=self.product_rows.get(self.selected_sku)
        if r is None:return
        if getattr(self,'last_rule_context',{}).get('sku')!=self.selected_sku:self.last_rule_context={}
        self.update_rule_suggestions()
        for f,var in self.product_vars.items():var.set(r[f] if r[f]!='Sin clasificar' and not pending_polo(f,r[f]) else '')
        origin=self.db.execute('SELECT detalle FROM clasificacion_origen WHERE sku=? AND descripcion=?',(r['sku'],r['descripcion'])).fetchone();sources=json.loads(origin[0]) if origin else {}
        labels=[]
        for f in FIELDS:
            source=sources.get(f,'Inferencia')
            if source.startswith('Regla: '):
                rule=self.db.execute('SELECT patron,valor FROM reglas_clasificacion WHERE id=?',(source[7:],)).fetchone();source=('Diccionario: '+rule['patron']+' → '+rule['valor']) if rule else 'Regla guardada'
            labels.append(LABELS[f]+': '+source)
        self.source_text.set('SKU '+r['sku']+' · '+' | '.join(labels))

    def changed(self,message):
        from filtros import filter_values,dimension_expr
        for field,var in self.owner.filters.items():
            current=filter_values(var.get())
            if not current:continue
            if field not in ('tienda','categoria','modelo','talla','color','linea','temporada','sku_padre','familia'):continue
            expr=dimension_expr(field)
            valid={r[0] for r in self.db.execute('SELECT DISTINCT '+expr+' FROM ventas v LEFT JOIN productos p ON p.sku=v.sku')}
            if any(v not in valid for v in current):var.set([v for v in current if v in valid])
        self.owner.refresh();self.refresh();self.status.set(message)

    def run_catalog_job(self,title,action,summary=None,after_success=None,mutates=True):
        import queue,threading,sqlite3
        if self.owner.connection_busy():
            messagebox.showinfo('Operación en curso','Espera a que termine la operación actual.',parent=self.window);return
        filename=self.db.execute('PRAGMA database_list').fetchone()[2]
        self.owner.catalog_busy=True
        dialog=tk.Toplevel(self.owner.root);dialog.title(title);dialog.transient(self.owner.root);dialog.resizable(False,False)
        dialog.protocol('WM_DELETE_WINDOW',lambda:None)
        body=ttk.Frame(dialog,padding=16);body.pack(fill='both',expand=True)
        phase=tk.StringVar(value=title+'…');ttk.Label(body,textvariable=phase,wraplength=420,font=('Segoe UI',11,'bold')).pack(anchor='w',pady=(0,8))
        ttk.Label(body,text='Espera a que termine. Tus datos se conservan durante el proceso.',wraplength=420).pack(anchor='w')
        bar=ttk.Progressbar(body,mode='indeterminate',length=320);bar.pack(fill='x',pady=12);bar.start(12)
        from ventana_area import fit_window
        fit_window(dialog,self.owner.root,480,180)
        dialog.grab_set();dialog.update_idletasks()
        results=queue.Queue()
        def work():
            try:
                from contextlib import closing
                with closing(sqlite3.connect(filename,timeout=30)) as db:
                    db.row_factory=sqlite3.Row
                    with db:result=action(db)
                results.put((True,result))
            except Exception as exc:results.put((False,str(exc)))
        closed=[False];close_job=[None]
        def close():
            if closed[0]:return
            closed[0]=True
            if close_job[0] is not None:
                try:dialog.after_cancel(close_job[0])
                except tk.TclError:pass
            self.owner.catalog_busy=False
            if dialog.winfo_exists():
                try:dialog.grab_release()
                except tk.TclError:pass
                dialog.destroy()
        def finish(result):
            try:
                if mutates:self.changed(summary(result) if summary else 'Cambios guardados.')
                if after_success:after_success(result)
            except Exception as exc:
                close()
                messagebox.showerror('Actualizar vista',('Los cambios se guardaron, pero no se pudo actualizar la vista: ' if mutates else 'No se pudo mostrar el resultado: ')+str(exc),parent=self.window);return
            bar.stop();bar.configure(mode='determinate',maximum=100,value=100)
            phase.set(summary(result) if summary else 'Operación completada.')
            ttk.Button(body,style='Compact.TButton',text='Cerrar',command=close).pack(anchor='e')
            dialog.protocol('WM_DELETE_WINDOW',close);close_job[0]=dialog.after(1500,close)
        def poll():
            try:ok,result=results.get_nowait()
            except queue.Empty:dialog.after(80,poll);return
            if not ok:
                close();messagebox.showerror(title,result,parent=self.window);return
            phase.set('Actualizando tablas y gráficos…' if mutates else 'Preparando resultado…')
            dialog.update_idletasks();dialog.after(30,lambda:finish(result))
        if filename:
            threading.Thread(target=work,daemon=True).start();dialog.after(80,poll)
        else:
            def local_work():
                try:results.put((True,action(self.db)))
                except Exception as exc:results.put((False,str(exc)))
                poll()
            dialog.after(30,local_work)

    def save_product(self):
        if not getattr(self,'selected_sku',None):
            messagebox.showinfo('Clasificación','Selecciona primero un producto.',parent=self.window);return
        sku=self.selected_sku;original=dict(self.product_rows[sku]);values={f:clean_value(v.get()) for f,v in self.product_vars.items()}
        fields=edited_fields(original,values)
        if not fields:
            messagebox.showinfo('Clasificación','No hay cambios en este SKU.',parent=self.window);return
        previous=self.db.execute('SELECT * FROM catalogo WHERE sku=?',(sku,)).fetchone()
        # Only the fields the user changed become manual overrides. Other fields keep their rules.
        row={'sku':sku,**{f:values[f] if f in fields else clean_value(previous[f]) if previous else '' for f in FIELDS}}
        context={'sku':sku,'original':original,'values':values,'fields':fields}
        def retain(_):
            if sku not in self.product_rows:
                position=next((i for i,r in enumerate(self._filtered_products) if r['sku']==sku),None)
                if position is not None:
                    self.product_page=position//self.page_size;self.render_product_page()
            if sku in self.product_rows:
                self.product_tree.selection_set(sku);self.product_tree.see(sku);self.choose_product()
            else:
                # A corrected product can leave a pending-only filter; keep the correction available for a rule.
                for f,var in self.product_vars.items():var.set(values[f])
                self.source_text.set('SKU '+sku+' guardado. Ya no coincide con el filtro actual; puedes crear una regla con la corrección.')
            self.last_rule_context=context
            self.update_rule_suggestions()
        self.run_catalog_job('Guardando SKU',lambda db:save_overrides(db,[row]),lambda count:f'SKU {sku} guardado. Clasificaciones actualizadas: {count}.',retain)

    def build_rules(self):
        tools=ttk.Frame(self.rules,padding=(5,3));tools.pack(fill='x');self.rule_search=tk.StringVar();entry=ttk.Entry(tools,textvariable=self.rule_search,width=30);entry.pack(side='left');entry.bind('<Return>',lambda e:self.refresh_rules());ttk.Button(tools,style='Compact.TButton',text='Buscar regla',command=self.refresh_rules).pack(side='left',padx=6)
        self.only_conflicts=tk.BooleanVar();ttk.Checkbutton(tools,text='Solo conflictos del Excel',variable=self.only_conflicts,command=self.refresh_rules).pack(side='left');ttk.Button(tools,style='Compact.TButton',text='Exportar diccionario CSV',command=self.export_rules).pack(side='right')
        self.rule_tree=self.tree(self.rules,[('activo','Estado',100),('campo','Campo',95),('patron','Patrón',280),('valor','Significado',160),('modo','Coincidencia',145),('prioridad','Prioridad',75),('nota','Origen y observación',280)])
        self.rule_tree.bind('<<TreeviewSelect>>',self.choose_rule)
        form=ttk.LabelFrame(self.rules,text='Crear o editar una regla',padding=5);form.pack(side='bottom',fill='x',pady=(7,0),before=self.rule_tree.master);self.rule_boxes={};self.rule_vars={'campo':tk.StringVar(value='modelo'),'patron':tk.StringVar(),'valor':tk.StringVar(),'modo':tk.StringVar(value='Palabra/frase'),'prioridad':tk.StringVar(value='100'),'activo':tk.BooleanVar(value=True)}
        for i,(field,label,choices) in enumerate([('campo','Campo',FIELDS),('patron','Palabra o patrón',None),('valor','Significado',None),('modo','Coincidencia',MODES),('prioridad','Prioridad',None)]):
            col=ttk.Frame(form);col.grid(row=0,column=i,padx=4,sticky='ew');form.columnconfigure(i,weight=2 if field=='patron' else 1);ttk.Label(col,text=label).pack(anchor='w')
            if choices:box=ttk.Combobox(col,textvariable=self.rule_vars[field],values=choices,state='readonly',width=19 if field=='modo' else 10)
            elif field in ('patron','valor'):box=SuggestBox(col,textvariable=self.rule_vars[field],width=24 if field=='patron' else 18);self.rule_boxes[field]=box
            else:box=ttk.Entry(col,textvariable=self.rule_vars[field],width=13)
            box.pack(fill='x')
        self.rule_vars['campo'].trace_add('write',lambda *_:self.update_rule_suggestions())
        ttk.Checkbutton(form,text='Regla activa',variable=self.rule_vars['activo']).grid(row=1,column=0,sticky='w',pady=6)
        tools=ttk.Frame(form);tools.grid(row=1,column=1,columnspan=4,sticky='ew');ttk.Button(tools,style='Compact.TButton',text='Nueva regla',command=self.new_rule).pack(side='left');ttk.Button(tools,style='Compact.TButton',text='Ver coincidencias',command=self.preview).pack(side='left',padx=6);ttk.Button(tools,style='Compact.TButton',text='Guardar y aplicar regla',command=self.save_rule).pack(side='left')
        ttk.Label(form,text='Ejemplo: color, prefijo BLANC*, significado BLANCO. Palabra/frase respeta palabras completas. Mayor prioridad gana; si empata, gana el patrón más específico. La corrección por SKU siempre tiene prioridad.',wraplength=1120).grid(row=2,column=0,columnspan=5,sticky='w')
        palette=getattr(self.owner,'active_palette',{'card':'white','ink':'black'});self.preview_text=tk.Text(form,height=5,wrap='word',background=palette['card'],foreground=palette['ink']);self.preview_text.grid(row=3,column=0,columnspan=5,sticky='ew',pady=(6,0));self.preview_text.configure(state='disabled')

    def refresh_rules(self):
        self.rule_rows={};self.rule_tree.delete(*self.rule_tree.get_children());query=self.rule_search.get().casefold()
        for r in self.db.execute('SELECT * FROM reglas_clasificacion ORDER BY prioridad DESC,campo,patron,valor'):
            if self.only_conflicts.get() and not r['nota'].startswith('Conflicto del Excel'):continue
            if not matches(' '.join(str(r[k]) for k in ('campo','patron','valor','nota')),query):continue
            self.rule_rows[r['id']]=dict(r);status='Activa' if r['activo'] else 'Por revisar' if r['nota'].startswith('Conflicto del Excel') else 'Desactivada'
            self.rule_tree.insert('','end',iid=r['id'],values=(status,LABELS[r['campo']],r['patron'],r['valor'],r['modo'],r['prioridad'],r['origen']+' · '+r['nota']))

    def update_rule_suggestions(self):
        if not hasattr(self,'rule_boxes') or not hasattr(self,'known_values'):return
        field=self.rule_vars['campo'].get()
        aliases=self.known_aliases.get(field,[])
        vals=self.known_values.get(field,[])
        self.rule_boxes['valor'].set_choices(vals,aliases)
        words={p for p,_ in aliases}
        sku=getattr(self,'selected_sku',None)
        if sku in getattr(self,'product_rows',{}):words.update(str(self.product_rows[sku]['descripcion']).split())
        self.rule_boxes['patron'].set_choices(words)

    def choose_rule(self,_=None):
        selected=self.rule_tree.selection()
        if not selected:return
        self.edit_rule=dict(self.rule_rows[selected[0]])
        for key,var in self.rule_vars.items():var.set(self.edit_rule[key])

    def new_rule(self):
        self.edit_rule={};self.rule_tree.selection_remove(self.rule_tree.selection())
        for key,value in {'campo':'modelo','patron':'','valor':'','modo':'Palabra/frase','prioridad':'100','activo':True}.items():self.rule_vars[key].set(value)

    def from_product(self):
        context=getattr(self,'last_rule_context',{})
        sku=getattr(self,'selected_sku',None)
        if sku and sku in self.product_rows:
            original=self.product_rows[sku];values={f:clean_value(v.get()) for f,v in self.product_vars.items()}
            fields=edited_fields(original,values)
            if fields or context.get('sku')!=sku:context={'sku':sku,'original':original,'values':values,'fields':fields}
        if not context:
            messagebox.showinfo('Crear regla','Selecciona un producto o corrige un campo primero.',parent=self.window);return
        eligible=[f for f in FIELDS if clean_value(context['values'].get(f))]
        changed=[f for f in context['fields'] if f in eligible]
        if not eligible:
            messagebox.showinfo('Crear regla','Completa primero el valor que quieres enseñar.',parent=self.window);return
        def draft(field):
            self.new_rule();self.rule_vars['campo'].set(field)
            original=context['original'];value=context['values'][field];description=original.get('descripcion','')
            self.rule_vars['patron'].set(suggested_pattern(description,original.get(field),value))
            self.rule_vars['valor'].set(value)
            self.rule_boxes['patron'].set_choices({p for p,_ in self.known_aliases.get(field,[])}|set(description.split()))
            self.tabs.select(self.rules)
            self.status.set('Regla de '+LABELS[field]+' a partir del SKU '+context['sku']+'. Revisa el patrón y las coincidencias antes de aplicar.')
        if len(changed)==1:
            draft(changed[0]);return
        # Multiple or no edits: never silently prefer Color.
        menu=tk.Menu(self.rule_from_button,tearoff=False)
        for f in (changed or eligible):
            menu.add_command(label=LABELS[f]+': '+context['values'][f],command=lambda f=f:draft(f))
        try:menu.tk_popup(self.rule_from_button.winfo_rootx(),self.rule_from_button.winfo_rooty()+self.rule_from_button.winfo_height())
        finally:menu.grab_release()

    def rule_value(self):
        values=dict(getattr(self,'edit_rule',{}));values.update({k:v.get() for k,v in self.rule_vars.items()})
        if values.get('nota','').startswith('Conflicto del Excel') and values['activo']:
            values['nota']='Regla revisada por el usuario';values['prioridad']=max(100,int(values['prioridad']))
        return values

    def preview(self):
        try:r=self.rule_value()
        except (ValueError,TypeError) as exc:messagebox.showerror('Revisar regla',str(exc),parent=self.window);return
        def show(result):
            count,rows=result;text=f"Coincidencias conocidas: {count}. Campo {r['campo']} → {r['valor']}\n"+'\n'.join(row['sku']+' · '+row['descripcion'] for row in rows)
            self.preview_text.configure(state='normal');self.preview_text.delete('1.0','end');self.preview_text.insert('1.0',text);self.preview_text.configure(state='disabled')
        self.run_catalog_job('Buscando coincidencias',lambda db:preview(db,r),lambda result:f'{result[0]} coincidencias encontradas.',show,mutates=False)

    def save_rule(self):
        try:r=self.rule_value()
        except (ValueError,TypeError) as exc:messagebox.showerror('Revisar regla',str(exc),parent=self.window);return
        self.run_catalog_job('Guardando y aplicando regla',lambda db:save_rule(db,r),lambda count:f'Regla guardada. Clasificaciones actualizadas: {count}.',lambda _:self.new_rule())

    def undo(self):
        self.run_catalog_job('Deshaciendo último cambio',undo,lambda count:f'Cambio deshecho. Clasificaciones actualizadas: {count}.')

    def export_rules(self):
        path=filedialog.asksaveasfilename(parent=self.window,defaultextension='.csv',initialfile='Diccionario_ByotSales.csv',filetypes=[('CSV para Excel','*.csv')])
        if not path:return
        with open(path,'w',encoding='utf-8-sig',newline='') as f:
            writer=csv.writer(f,delimiter=';');writer.writerow(['campo','patron','valor','modo','prioridad','activo','origen','nota']);writer.writerows(tuple(r[k] for k in ('campo','patron','valor','modo','prioridad','activo','origen','nota')) for r in self.db.execute('SELECT * FROM reglas_clasificacion ORDER BY campo,patron'))
        self.status.set('Diccionario exportado para consulta. Los cambios se guardan desde este editor.')

    def revision(self):return (self.db.total_changes,self.db.execute('PRAGMA data_version').fetchone()[0])

    def refresh_if_changed(self):
        if getattr(self,'last_revision',None)!=self.revision():self.refresh()

    def refresh(self):
        self.refresh_products();self.refresh_rules();self.last_revision=self.revision()
