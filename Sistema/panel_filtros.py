"""Filtros laterales: conservan el alto de los informes y todos los controles."""
import tkinter as tk
from tkinter import ttk
from filtro_visual import FilterVar,FilterBox

class FilterSidebar:
    def __init__(self,owner,parent):
        self.owner=owner;self.parent=parent;self.opened=False;self.layout=None
        self.frame=ttk.Frame(parent,width=310,padding=(10,8),relief='solid',borderwidth=1)
        self.frame.pack_propagate(False)
        title=ttk.Frame(self.frame);title.pack(fill='x',pady=(0,7))
        ttk.Label(title,text='Filtros y opciones',font=('Segoe UI',13,'bold')).pack(side='left')
        ttk.Button(title,text='×',width=3,style='Compact.TButton',command=self.hide).pack(side='right')
        self.caption=tk.StringVar(value='Sin filtros activos')
        ttk.Label(self.frame,textvariable=self.caption,wraplength=275,font=('Segoe UI',10)).pack(fill='x',pady=(0,8))
        self.dependency_note=tk.StringVar(value='')
        ttk.Label(self.frame,textvariable=self.dependency_note,wraplength=275,font=('Segoe UI',10)).pack(fill='x')
        footer=ttk.Frame(self.frame);footer.pack(side='bottom',fill='x',pady=(9,0))
        ttk.Button(footer,text='Limpiar',style='Compact.TButton',command=self.clear).pack(side='left')
        ttk.Button(footer,text='Ver resultados',style='Compact.TButton',command=self.hide).pack(side='right')
        area=ttk.Frame(self.frame);area.pack(fill='both',expand=True)
        self.canvas=tk.Canvas(area,width=270,highlightthickness=0)
        scroll=ttk.Scrollbar(area,orient='vertical',command=self.canvas.yview);scroll.pack(side='right',fill='y')
        self.canvas.pack(side='left',fill='both',expand=True);self.canvas.configure(yscrollcommand=scroll.set)
        self.body=ttk.Frame(self.canvas,padding=(0,0,7,6));window=self.canvas.create_window((0,0),window=self.body,anchor='nw')
        self.body.bind('<Configure>',lambda event:self.canvas.configure(scrollregion=self.canvas.bbox('all')))
        self.canvas.bind('<Configure>',lambda event:self.canvas.itemconfigure(window,width=event.width))
        owner.filters={};owner.filter_boxes={};owner.extra_filters=[]
        labels=[('tienda','Tienda'),('linea','Línea'),('modelo','Modelo'),('color','Color'),('talla','Talla'),('temporada','Temporada'),('sku_padre','Familia de producto'),('familia','Familia / estilo del gráfico'),('categoria','Categoría inferida')]
        for key,label in labels:
            item=ttk.Frame(self.body);item.pack(fill='x',pady=(0,9))
            ttk.Label(item,text=label,font=('Segoe UI',10)).pack(anchor='w',pady=(0,3))
            variable=FilterVar(owner.root);owner.filters[key]=variable
            field=FilterBox(item,textvariable=variable,values=['Todas'],width=16);field.pack(fill='x')
            field.bind('<<ComboboxSelected>>',lambda event,key=key:self.changed(key));owner.filter_boxes[key]=field
        # Shared update settings are displayed next to the update action.
        owner.month_selection=None;owner.selection_caption=tk.StringVar(value='Rango libre: usa Desde y Hasta')
        owner.recheck_all=tk.BooleanVar(value=False);owner.quick_monthly=tk.BooleanVar(value=True)
        owner.download_mode=tk.StringVar(value='Meses primero y días después')
        self.bind_scroll(self.body)
        self.canvas.bind('<MouseWheel>',self.scroll)
        parent.bind('<Configure>',self.resize,add='+')
        self.update_caption()

    def bind_scroll(self,widget):
        widget.bind('<MouseWheel>',self.scroll,add='+')
        for child in widget.winfo_children():self.bind_scroll(child)
    def scroll(self,event):
        if self.canvas.yview()!=(0.0,1.0):self.canvas.yview_scroll(-int(event.delta/120),'units')
        return 'break'
    def update_caption(self):
        count=sum(bool(variable.selected) for variable in self.owner.filters.values())
        self.caption.set(f'{count} filtro'+('s activos' if count!=1 else ' activo') if count else 'Todos los productos y tiendas')
        if hasattr(self.owner,'filters_button'):
            self.owner.filters_button.configure(text='Filtros y opciones'+(f' · {count}' if count else '')+(' ▴' if self.opened else ' ▾'))
    def changed(self,key=None):
        if hasattr(self.owner,'remember_filter_view'):self.owner.remember_filter_view()
        self.owner._changed_filter=key
        self.update_caption();self.owner.refresh()
    def clear(self):
        for variable in self.owner.filters.values():variable.set('Todas')
        self.changed()
    def resize(self,event=None):
        if not self.opened:return
        mode='overlay' if self.parent.winfo_width()<1150 else 'docked'
        if mode==self.layout:return
        self.frame.pack_forget();self.frame.place_forget();self.layout=mode
        if mode=='docked':self.frame.pack(side='right',fill='y',before=self.owner.pages,padx=(9,0))
        else:
            self.frame.place(relx=1,rely=0,anchor='ne',relheight=1,width=310)
            self.frame.lift()
    def show(self):
        if hasattr(self.owner,'remember_filter_view'):self.owner.remember_filter_view()
        self.opened=True;self.owner.show_extra=True;self.layout=None
        context=getattr(self.owner,'_linked_filter_range',None)
        if context is not None:
            from filtros_vinculados import refresh_linked_filters
            try:refresh_linked_filters(self.owner,*context)
            except ValueError:pass  # Editing an incomplete range does not discard prior options.
        self.update_caption();self.resize()
    def hide(self):
        if hasattr(self.owner,'remember_filter_view'):self.owner.remember_filter_view()
        for field in self.owner.filter_boxes.values():
            if field.popup is not None:
                try:field.popup.destroy()
                except tk.TclError:pass
                field.popup=None
        self.opened=False;self.owner.show_extra=False;self.layout=None
        self.frame.pack_forget();self.frame.place_forget();self.update_caption()
    def toggle(self):
        if self.opened:self.hide()
        else:self.show()
