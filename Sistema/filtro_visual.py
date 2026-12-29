import tkinter as tk
from tkinter import ttk
from filtros import filter_values
from busqueda import matches

class FilterVar(tk.StringVar):
    def __init__(self,master=None,value='Todas'):
        self.selected=filter_values(value);super().__init__(master,value=value)
    def get(self):return tuple(self.selected) if len(self.selected)>1 else self.selected[0] if self.selected else 'Todas'
    def set(self,value):
        self.selected=filter_values(value)
        super().set(' + '.join(self.selected) if self.selected else 'Todas')

class FilterBox(ttk.Frame):
    def __init__(self,parent,textvariable,values=(),width=17,allow_multiple=True,explicit_modes=False,**kwargs):
        super().__init__(parent);self.variable=textvariable;self.values=list(values);self.multiple=False;self.popup=None;self.allow_multiple=allow_multiple;self.explicit_modes=explicit_modes
        self.caption=tk.StringVar(self,value='Todas ▾')
        self.field=ttk.Button(self,textvariable=self.caption,width=width,command=self.open);self.field.pack(side='left',fill='x',expand=True)
        ttk.Style(self).configure('FilterMulti.TButton',font=('Segoe UI',11),padding=(3,2))
        self.toggle=ttk.Button(self,text='☷',width=7 if explicit_modes else 2,style='FilterMulti.TButton',command=self.toggle_multi)
        if allow_multiple:self.toggle.pack(side='right',padx=(4,0))
        def type_to_search(event):
            if event.char and event.char.isprintable() and event.char.strip() and not event.state&4:
                self.open(event.char);return 'break'
        self.field.bind('<KeyPress>',type_to_search,add='+')
        self.variable.trace_add('write',self.update_caption);self.update_caption()
        from detalles import bind_hover
        bind_hover(self.toggle,lambda:'Selección múltiple activada. Toca para volver a una sola opción.' if self.multiple else 'Activar selección múltiple para elegir varias opciones.')
        bind_hover(self.field,lambda:' + '.join(self.variable.selected) if self.variable.selected else 'Todas las opciones. Toca para elegir.')
    def update_caption(self,*_):
        selected=self.variable.selected
        if len(selected)>1:self.multiple=True
        label='Todas' if not selected else str(selected[0]) if len(selected)==1 else f'{len(selected)} seleccionadas'
        if len(label)>29:label=label[:27]+'…'
        self.caption.set(label+' ▾')
        self.toggle.configure(text='☑' if self.multiple else '☷')
        if self.explicit_modes:self.toggle.configure(text='Varias' if self.multiple else 'Una')
    def __setitem__(self,key,value):
        if key=='values':self.values=list(value)
        else:super().__setitem__(key,value)
    def __getitem__(self,key):return self.values if key=='values' else super().__getitem__(key)
    def toggle_multi(self):
        if not self.allow_multiple:return
        self.multiple=not self.multiple;self.toggle.configure(text='☑' if self.multiple else '☷')
        if not self.multiple and len(self.variable.selected)>1:
            self.variable.set(self.variable.selected[:1]);self.event_generate('<<ComboboxSelected>>')
        if self.popup is not None and self.popup.winfo_exists():self.popup.destroy();self.popup=None
        self.update_caption()
    def open(self,initial_query=''):
        before_open=getattr(self,'before_open',None)
        if before_open is not None:before_open()
        root=self._root();previous=getattr(root,'_rt_filter_popup',None)
        if previous is not None:
            try:
                same=previous is self.popup and previous.winfo_exists();previous.destroy()
                if same:self.popup=None;return
            except tk.TclError:pass
        from temas import palette_for
        palette=getattr(root,'_rt_palette',None) or palette_for('Claro')
        win=tk.Toplevel(self,background=palette['bg']);self.popup=win;root._rt_filter_popup=win;win.title('Seleccionar opciones');win.transient(self.winfo_toplevel());win.resizable(False,False)
        win.geometry(f'360x430+{max(0,min(self.winfo_rootx(),self.winfo_screenwidth()-380))}+{max(0,min(self.winfo_rooty()+self.winfo_height(),self.winfo_screenheight()-480))}')
        ttk.Label(win,text='Escribe para buscar · selección múltiple activada' if self.multiple else 'Escribe parte del nombre o código para buscar',padding=9,wraplength=340).pack(fill='x')
        search=tk.StringVar(value=initial_query);search_entry=ttk.Entry(win,textvariable=search,font=('Segoe UI',11));search_entry.pack(fill='x',padx=9,pady=(0,6))
        count=tk.StringVar();ttk.Label(win,textvariable=count,padding=(9,0,9,5)).pack(fill='x')
        area=ttk.Frame(win);area.pack(fill='both',expand=True,padx=9);canvas=tk.Canvas(area,background=palette['card'],highlightthickness=0);bar=ttk.Scrollbar(area,orient='vertical',command=canvas.yview);bar.pack(side='right',fill='y');canvas.pack(fill='both',expand=True);canvas.configure(yscrollcommand=bar.set);body=ttk.Frame(canvas);wid=canvas.create_window((0,0),window=body,anchor='nw')
        body.bind('<Configure>',lambda e:canvas.configure(scrollregion=canvas.bbox('all')));canvas.bind('<Configure>',lambda e:canvas.itemconfigure(wid,width=e.width))
        selected=set(self.variable.selected);choices={}
        def apply():self.variable.set(sorted(selected));win.destroy();self.popup=None;self.event_generate('<<ComboboxSelected>>')
        def pick(value,var):
            if not self.multiple:selected.clear();selected.add(value);apply();return
            if var.get():selected.add(value)
            else:selected.discard(value)
        def draw(*_):
            for child in body.winfo_children():child.destroy()
            query=search.get();choices.clear()
            hits=[value for value in self.values if value!='Todas' and matches(value,query)]
            count.set(f'{len(hits)} coincidencia'+('s' if len(hits)!=1 else ''))
            if not hits:
                ttk.Label(body,text='No hay coincidencias para esta búsqueda.' if query else 'No hay opciones para los filtros y el periodo elegidos.',wraplength=300,padding=8).pack(fill='x')
            for value in hits:
                var=tk.BooleanVar(value=value in selected);choices[value]=var
                button=ttk.Checkbutton(body,text=value,variable=var,command=lambda v=value,x=var:pick(v,x));button.pack(anchor='w',fill='x',pady=2)
                button.bind('<MouseWheel>',lambda e:canvas.yview_scroll(-int(e.delta/120),'units'))
        tools=ttk.Frame(win,padding=8);tools.pack(side='bottom',before=area,fill='x')
        def clear():selected.clear();draw()
        ttk.Button(tools,text='Todas',command=lambda:(clear(),apply())).pack(side='left')
        if self.multiple:ttk.Button(tools,text='Aplicar selección',command=apply).pack(side='right')
        def enter(event):
            if not self.multiple and choices:
                selected.clear();selected.add(next(iter(choices)));apply();return 'break'
        search_entry.bind('<Return>',enter)
        win.bind('<Escape>',lambda e:win.destroy());search.trace_add('write',draw);draw()
        win.after_idle(lambda:search_entry.focus_set() if win.winfo_exists() else None)
