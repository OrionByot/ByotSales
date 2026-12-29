"""Filtros laterales: conservan el alto de los informes y todos los controles."""
import tkinter as tk
from tkinter import ttk,font as tkfont
from filtro_visual import FilterVar
from busqueda import matches,search_key
from temas import palette_for

class InlineFacet(ttk.Frame):
    def __init__(self,parent,sidebar,key,label,variable):
        super().__init__(parent)
        self.sidebar=sidebar;self.key=key;self.label=label;self.variable=variable
        self.values=['Todas'];self.multiple=True;self.popup=None;self.expanded=False
        self.current=[];self.pending=None;self.highlighted=None;self.marquee_job=None;self.marquee_offset=0;self.marquee_signature=();self.marquee_focused=False
        self.head=tk.Frame(self,bd=0);self.head.pack(fill='x')
        self.title=tk.Button(self.head,anchor='w',relief='flat',bd=0,padx=10,pady=7,cursor='hand2',font=('Segoe UI',10,'bold'),command=self.open,takefocus=True,highlightthickness=2)
        self.title.pack(side='left',fill='x',expand=True)
        self.caption_font=tkfont.Font(root=self.title,font=self.title.cget('font'))
        self.title.bind('<FocusIn>',lambda e:self.paint_focus(True));self.title.bind('<FocusOut>',lambda e:self.paint_focus(False))
        self.title.bind('<Left>',lambda e:(self.open(),'break')[-1])
        self.title.bind('<Return>',lambda e:(self.open(),'break')[-1]);self.title.bind('<Down>',lambda e:self.sidebar.move_focus(self.key,1));self.title.bind('<Up>',lambda e:self.sidebar.move_focus(self.key,-1))
        self.clear=tk.Button(self.head,text='\u00d7',relief='flat',bd=0,padx=8,cursor='hand2',command=lambda:self.sidebar.clear_one(self.key))
        self.clear.pack(side='right')
        self.popup=tk.Toplevel(self);self.popup.withdraw();self.popup.overrideredirect(True);self.popup.transient(sidebar.owner.root)
        self.shell=tk.Frame(self.popup,highlightthickness=1,bd=0);self.shell.pack(fill='both',expand=True)
        self.content=ttk.Frame(self.shell,padding=(12,10,12,10));self.content.pack(fill='both',expand=True);self.query=tk.StringVar()
        toolbar=ttk.Frame(self.content);toolbar.pack(fill='x',pady=(0,8))
        ttk.Label(toolbar,text=self.label,font=('Segoe UI',12,'bold')).pack(side='left')
        ttk.Button(toolbar,text='\u00d7',width=2,style='Compact.TButton',command=self.close_inline).pack(side='right')
        self.popup.bind('<Escape>',lambda e:self.return_focus())
        self.chips=tk.Frame(self.content,bd=0);self.chips.pack(fill='x',pady=(0,4))
        ttk.Label(self.content,text='Buscar '+self.label.lower(),font=('Segoe UI',9)).pack(anchor='w',pady=(0,2))
        self.search_entry=ttk.Entry(self.content,textvariable=self.query);self.search_entry.pack(fill='x',pady=(0,5))
        self.hint=ttk.Label(self.content,text='',font=('Segoe UI',9));self.hint.pack(anchor='w')
        self.suggestion=ttk.Label(self.content,text='',font=('Segoe UI',9,'bold'),wraplength=285);self.suggestion.pack(anchor='w',fill='x')
        self.search_entry.bind('<Down>',lambda e:self.move_highlight(1));self.search_entry.bind('<Up>',lambda e:self.move_highlight(-1));self.search_entry.bind('<Return>',self.confirm_highlight)
        holder=ttk.Frame(self.content);holder.pack(fill='both',expand=True)
        self.list=tk.Listbox(holder,height=6,selectmode='multiple',exportselection=False,font=('Segoe UI',10),relief='flat',bd=0,highlightthickness=0,activestyle='none')
        bar=ttk.Scrollbar(holder,orient='vertical',command=self.list.yview);bar.pack(side='right',fill='y')
        self.list.pack(side='left',fill='both',expand=True);self.list.configure(yscrollcommand=bar.set)
        self.list.bind('<Button-1>',self.click);self.list.bind('<space>',self.key_pick);self.list.bind('<Return>',self.confirm_highlight);self.list.bind('<Down>',lambda e:self.move_highlight(1));self.list.bind('<Up>',lambda e:self.move_highlight(-1));self.list.bind('<MouseWheel>',self.list_scroll)
        self.search_entry.bind('<Right>',lambda e:self.return_focus())
        self.list.bind('<Right>',lambda e:self.return_focus())
        self.query.trace_add('write',lambda *_:self.search_changed())
        self.variable.trace_add('write',lambda *_:self.update_caption())
        self.update_caption()
    def palette(self):return getattr(self.sidebar.owner,'active_palette',None) or palette_for('Claro')
    def __getitem__(self,key):return self.values if key=='values' else super().__getitem__(key)
    def __setitem__(self,key,value):
        if key=='values':self.values=list(value);self.request_draw()
        else:super().__setitem__(key,value)
    def open(self):
        if self.expanded:self.close_inline();return
        for other in self.sidebar.owner.filter_boxes.values():
            if other is not self:other.close_inline()
        self.expanded=True;self.highlighted=None;self.query.set('');self.update_caption();self.position_popup();self.popup.deiconify();self.popup.lift();self.search_entry.focus_force()
    def close_inline(self):
        if self.expanded:
            self.expanded=False;self.popup.withdraw();self.update_caption()
    def position_popup(self):
        if not self.expanded:return
        root=self.sidebar.owner.root
        pal=self.palette();self.shell.configure(highlightbackground=pal['accent'],bg=pal['card'])
        root.update_idletasks()
        width=318;height=min(355,max(210,root.winfo_height()-24))
        x=max(root.winfo_rootx()+6,self.head.winfo_rootx()-width-8)
        y=max(root.winfo_rooty()+6,min(self.head.winfo_rooty(),root.winfo_rooty()+root.winfo_height()-height-6))
        self.popup.geometry(f'{width}x{height}{x:+d}{y:+d}')

    def request_draw(self):
        if self.expanded and self.pending is None:self.pending=self.after_idle(self.draw)
    def draw(self):
        self.pending=None
        if not self.expanded or not self.winfo_exists():return
        pal=self.palette();position=self.list.yview()[0]
        self.list.configure(background=pal['card'],foreground=pal['ink'],selectbackground=pal['accent'],selectforeground=self.accent_ink(pal['accent']))
        chosen=set(self.variable.selected)
        self.current=[v for v in self.values if v!='Todas' and matches(v,self.query.get())]
        q=search_key(self.query.get());self.current.sort(key=lambda v:(0 if search_key(v)==q else 1 if search_key(v).startswith(q) else 2,search_key(v)))
        self.list.delete(0,'end')
        for i,value in enumerate(self.current):
            self.list.insert('end',('\u2611 ' if value in chosen else '\u2610 ')+str(value))
            if value in chosen:self.list.itemconfigure(i,background=pal['selected'],foreground=pal['ink'])
        self.hint.configure(text=f'{len(self.current)} opciones  |  {len(chosen)} seleccionadas')
        self.list.yview_moveto(position)
        if self.highlighted not in self.current:self.highlighted=self.current[0] if self.current else None
        self.paint_highlight()
    def list_scroll(self,event):
        self.list.yview_scroll(-int(event.delta/120),'units');return 'break'
    def click(self,event):
        i=self.list.nearest(event.y);bbox=self.list.bbox(i)
        if bbox and bbox[1]<=event.y<bbox[1]+bbox[3]:
            self.highlighted=self.current[i];self.pick(i);self.paint_highlight()
        self.list.focus_set();self.list.activate(i);return 'break'
    def key_pick(self,event):
        if self.highlighted in self.current:self.pick(self.current.index(self.highlighted))
        return 'break'
    @staticmethod
    def accent_ink(color):
        try:
            r,g,b=(int(color[i:i+2],16) for i in (1,3,5))
            return '#111827' if (r*299+g*587+b*114)/1000>155 else '#ffffff'
        except (ValueError,IndexError):return '#ffffff'
    def caption_parts(self):
        chosen=tuple(str(v) for v in self.variable.selected)
        if chosen!=self.marquee_signature:
            self.marquee_signature=chosen;self.marquee_offset=0
        arrow='\u25c0 ' if self.expanded else '\u25c2 '
        label={'sku_padre':'Familia SKU','familia':'Familia / estilo'}.get(self.key,self.label)
        plural={'tienda':'Tiendas','linea':'L\u00edneas','modelo':'Modelos','color':'Colores','talla':'Tallas','temporada':'Temporadas','sku_padre':'Familias SKU','familia':'Familias / estilos'}.get(self.key,label)
        if not chosen:return arrow+label,'',''
        if len(chosen)==1:return arrow+label+' \u00b7 ',chosen[0],''
        return arrow+plural+' (',', '.join(chosen),')'

    def render_title(self):
        prefix,body,suffix=self.caption_parts()
        width=self.head.winfo_width()
        if width<60:width=285
        available=max(18,width-max(28,self.clear.winfo_reqwidth())-26)
        measure=self.caption_font.measure
        budget=max(12,available-measure(prefix+suffix))
        if not body or measure(body)<=budget:
            self.title.configure(text=prefix+body+suffix);return False
        loop=body+'   \u00b7   ';start=self.marquee_offset%len(loop)
        text=(loop+loop)[start:start+len(loop)]
        part=''
        for ch in text:
            if measure(part+ch)>budget:break
            part+=ch
        self.title.configure(text=prefix+part+suffix)
        return True

    def stop_marquee(self):
        if self.marquee_job is not None:
            self.after_cancel(self.marquee_job);self.marquee_job=None

    def tick_marquee(self):
        self.marquee_job=None
        if not self.marquee_focused or not self.sidebar.opened or not self.title.winfo_ismapped():return
        self.marquee_offset+=1
        if self.render_title():self.marquee_job=self.after(160,self.tick_marquee)

    def update_marquee(self,focused):
        self.marquee_focused=focused
        overflow=self.render_title()
        if not focused or not overflow or not self.sidebar.opened:self.stop_marquee()
        elif self.marquee_job is None:self.marquee_job=self.after(650,self.tick_marquee)

    def paint_focus(self,focused):
        pal=self.palette();color=pal['selected'] if self.variable.selected else pal['card']
        self.title.configure(highlightbackground=pal['accent'] if focused else color,highlightcolor=pal['accent'])
        if focused:self.sidebar.last_focus=self.key
        self.update_marquee(focused)
    def search_changed(self):
        self.highlighted=None;self.request_draw()
    def paint_highlight(self):
        self.list.selection_clear(0,'end');pal=self.palette()
        if self.highlighted in self.current:
            idx=self.current.index(self.highlighted);self.list.selection_set(idx);self.list.activate(idx);self.list.see(idx)
            self.suggestion.configure(text=('Sugerencia: '+str(self.highlighted)) if self.query.get().strip() else 'Flechas para elegir | Enter para confirmar',foreground=pal['accent'])
        else:self.suggestion.configure(text='Sin coincidencias',foreground=pal['muted'])
    def flush_draw(self):
        if self.pending is not None:
            self.after_cancel(self.pending);self.pending=None;self.draw()
    def move_highlight(self,step):
        self.flush_draw()
        if self.current:
            idx=self.current.index(self.highlighted) if self.highlighted in self.current else 0
            self.highlighted=self.current[max(0,min(len(self.current)-1,idx+step))]
            self.paint_highlight()
        return 'break'
    def return_focus(self):
        self.close_inline();self.title.focus_force();self.paint_focus(True);return 'break'
    def confirm_highlight(self,event=None):
        self.flush_draw()
        if self.highlighted in self.current:
            self.pick(self.current.index(self.highlighted));return self.return_focus()
        return 'break'
    def pick(self,i):
        if not 0<=i<len(self.current):return
        val=self.current[i];chosen=set(self.variable.selected)
        if val in chosen:chosen.remove(val)
        else:chosen.add(val)
        self.variable.set(sorted(chosen));self.event_generate('<<ComboboxSelected>>')
    def remove_value(self,value):
        self.variable.set([v for v in self.variable.selected if v!=value]);self.event_generate('<<ComboboxSelected>>')
    def update_caption(self):
        pal=self.palette();chosen=list(self.variable.selected);color=pal['selected'] if chosen else pal['card']
        self.head.configure(bg=color)
        self.paint_focus(self.title.focus_get()==self.title)
        self.title.configure(bg=color,fg=pal['ink'],activebackground=pal['selected'],activeforeground=pal['ink'])
        self.clear.configure(bg=color,fg=pal['muted'],activebackground=pal['selected'],activeforeground=pal['ink'],state='normal' if chosen else 'disabled',disabledforeground=color)
        self.chips.configure(bg=pal['card'])
        for w in self.chips.winfo_children():w.destroy()
        if chosen:
            for value in chosen[:2]:
                label=str(value);short=label if len(label)<=26 else label[:25]+'\u2026'
                tk.Button(self.chips,text=short+'  \u00d7',command=lambda v=value:self.remove_value(v),font=('Segoe UI',9),cursor='hand2',anchor='w',relief='flat',bd=0,padx=7,pady=2,bg=pal['selected'],fg=pal['ink'],activebackground=pal['card'],activeforeground=pal['ink']).pack(anchor='w',padx=8,pady=(3,0))
            if len(chosen)>2:tk.Button(self.chips,text=f'+{len(chosen)-2} m\u00e1s',command=self.open,anchor='w',relief='flat',bd=0,bg=pal['card'],fg=pal['accent'],cursor='hand2').pack(anchor='w',padx=8)
        self.request_draw()

class FilterSidebar:
    def __init__(self,owner,parent):
        self.owner=owner;self.parent=parent;self.opened=False;self.layout=None;self.last_focus='tienda';self.nav_actions={}
        self.frame=ttk.Frame(parent,width=326,padding=(12,10))
        self.frame.pack_propagate(False)
        title=ttk.Frame(self.frame);title.pack(fill='x',pady=(0,7))
        ttk.Label(title,text='Filtros',font=('Segoe UI',16,'bold')).pack(side='left')
        ttk.Button(title,text='×',width=3,style='Compact.TButton',command=self.hide).pack(side='right')
        self.caption=tk.StringVar(value='Sin filtros activos')
        ttk.Label(self.frame,textvariable=self.caption,wraplength=275,font=('Segoe UI',10)).pack(fill='x',pady=(0,8))
        self.dependency_note=tk.StringVar(value='')
        ttk.Label(self.frame,textvariable=self.dependency_note,wraplength=275,font=('Segoe UI',10)).pack(fill='x')
        footer=ttk.Frame(self.frame);footer.pack(side='bottom',fill='x',pady=(9,0))
        self.nav_actions['limpiar']=self.action_button(footer,'limpiar','Limpiar',self.clear);self.nav_actions['limpiar'].pack(side='left')
        self.nav_actions['listo']=self.action_button(footer,'listo','Listo',self.hide);self.nav_actions['listo'].pack(side='right')
        area=ttk.Frame(self.frame);area.pack(fill='both',expand=True)
        self.canvas=tk.Canvas(area,width=270,highlightthickness=0)
        scroll=ttk.Scrollbar(area,orient='vertical',command=self.canvas.yview);scroll.pack(side='right',fill='y')
        self.canvas.pack(side='left',fill='both',expand=True);self.canvas.configure(yscrollcommand=scroll.set)
        self.body=ttk.Frame(self.canvas,padding=(0,0,7,6));window=self.canvas.create_window((0,0),window=self.body,anchor='nw')
        self.body.bind('<Configure>',lambda event:self.canvas.configure(scrollregion=self.canvas.bbox('all')))
        self.canvas.bind('<Configure>',lambda event:self.canvas.itemconfigure(window,width=event.width))
        owner.filters={};owner.filter_boxes={};owner.extra_filters=[]
        self.labels=dict([('tienda','Tienda'),('linea','Línea'),('modelo','Modelo'),('color','Color'),('talla','Talla'),('temporada','Temporada'),('sku_padre','Familia de producto (SKU padre)'),('familia','Familia / estilo')])
        self.clear_buttons={}
        self.advanced_keys=('temporada','sku_padre','familia')
        self.advanced_open=False
        ttk.Label(self.body,text='Filtros principales',font=('Segoe UI',11,'bold')).pack(anchor='w',pady=(1,6))
        principal=ttk.Frame(self.body);principal.pack(fill='x')
        ttk.Separator(self.body).pack(fill='x',pady=(5,7))
        self.advanced_button=self.action_button(self.body,'avanzados','Filtros avanzados',self.toggle_advanced);self.nav_actions['avanzados']=self.advanced_button
        self.advanced_button.pack(fill='x',pady=(0,5))
        self.advanced_frame=ttk.Frame(self.body)
        for key,label in self.labels.items():
            variable=FilterVar(owner.root);owner.filters[key]=variable
            field=InlineFacet(self.advanced_frame if key in self.advanced_keys else principal,self,key,label,variable)
            field.pack(fill='x',pady=(0,5));field.bind('<<ComboboxSelected>>',lambda event,key=key:self.changed(key))
            owner.filter_boxes[key]=field

        # Shared update settings are displayed next to the update action.
        owner.month_selection=None;owner.selection_caption=tk.StringVar(value='Rango libre: usa Desde y Hasta')
        owner.recheck_all=tk.BooleanVar(value=False);owner.quick_monthly=tk.BooleanVar(value=True)
        owner.download_mode=tk.StringVar(value='Meses primero y días después')
        self.bind_scroll(self.body)
        self.canvas.bind('<MouseWheel>',self.scroll)
        parent.bind('<Configure>',self.resize,add='+')
        owner.root.bind('<Button-1>',self.dismiss_outside,add='+')
        for key in ('Up','Down','Left','Right'):owner.root.bind('<KeyPress-'+key+'>',self.recover_focus,add='+')
        self.update_caption()

    def action_button(self,parent,key,label,command):
        button=tk.Button(parent,text=label,command=command,relief='flat',bd=0,padx=10,pady=5,
                         font=('Segoe UI',10),cursor='hand2',takefocus=True,highlightthickness=2)
        button.bind('<FocusIn>',lambda e:self.paint_action(key,button,True))
        button.bind('<FocusOut>',lambda e:self.paint_action(key,button,False))
        button.bind('<Up>',lambda e:self.move_focus(key,-1))
        button.bind('<Down>',lambda e:self.move_focus(key,1))
        button.bind('<Return>',lambda e:(button.invoke(),'break')[-1])
        button.bind('<Left>',lambda e:self.horizontal_action(key,-1))
        button.bind('<Right>',lambda e:self.horizontal_action(key,1))
        self.paint_action(key,button,False)
        return button

    def paint_action(self,key,button,focused):
        pal=getattr(self.owner,'active_palette',None) or palette_for('Claro')
        if focused:self.last_focus=key
        button.configure(bg=pal['card'],fg=pal['ink'],activebackground=pal['selected'],
                         activeforeground=pal['ink'],highlightbackground=pal['accent'] if focused else pal['card'],
                         highlightcolor=pal['accent'])

    def navigation_keys(self):
        keys=[k for k in self.labels if k not in self.advanced_keys]+['avanzados']
        if self.advanced_open:keys+=list(self.advanced_keys)
        return keys+['limpiar','listo']

    def focus_key(self,key):
        if not self.opened:return
        if key not in self.navigation_keys():key='tienda'
        widget=self.nav_actions.get(key)
        if widget is None:widget=self.owner.filter_boxes[key].title
        widget.focus_force()
        self.last_focus=key
        if key in self.nav_actions:self.paint_action(key,widget,True)
        else:self.owner.filter_boxes[key].paint_focus(True)

    def focus_initial(self):
        if self.opened:self.focus_key(self.last_focus)

    def move_focus(self,key,step):
        visible=self.navigation_keys()
        if key in visible:
            idx=max(0,min(len(visible)-1,visible.index(key)+step))
            self.focus_key(visible[idx])
        return 'break'

    def horizontal_action(self,key,direction):
        if key=='avanzados':
            if direction<0 and not self.advanced_open:self.toggle_advanced()
            elif direction>0 and self.advanced_open:self.toggle_advanced()
        elif key=='limpiar' and direction>0:self.focus_key('listo')
        elif key=='listo' and direction<0:self.focus_key('limpiar')
        return 'break'

    def recover_focus(self,event):
        if not self.opened or any(f.expanded for f in self.owner.filter_boxes.values()):return
        if event.widget.winfo_class() in ('Entry','TEntry','TCombobox','Text','Treeview','Listbox','Spinbox','TSpinbox'):return
        valid=[f.title for f in self.owner.filter_boxes.values()]+list(self.nav_actions.values())
        if event.widget in valid:return
        self.focus_initial()
        if event.keysym=='Left' and self.last_focus in self.owner.filter_boxes:self.owner.filter_boxes[self.last_focus].open()
        return 'break'

    def dismiss_outside(self,event):
        if not self.opened:return
        for field in self.owner.filter_boxes.values():
            if str(event.widget).startswith(str(field.head)):return
        for field in self.owner.filter_boxes.values():
            if field.expanded:field.close_inline()

    def toggle_advanced(self):
        self.advanced_open=not self.advanced_open
        if self.advanced_open:self.advanced_frame.pack(fill='x',pady=(3,0))
        else:
            for key in self.advanced_keys:self.owner.filter_boxes[key].close_inline()
            self.advanced_frame.pack_forget()
        self.update_caption()

    def clear_one(self,key):
        self.owner.filters[key].set('Todas');self.changed(key)

    def bind_scroll(self,widget):
        if not isinstance(widget,tk.Listbox):widget.bind('<MouseWheel>',self.scroll,add='+')
        for child in widget.winfo_children():self.bind_scroll(child)
    def scroll(self,event):
        for field in self.owner.filter_boxes.values():field.close_inline()
        if self.canvas.yview()!=(0.0,1.0):self.canvas.yview_scroll(-int(event.delta/120),'units')
        return 'break'
    def update_caption(self):
        count=sum(bool(variable.selected) for variable in self.owner.filters.values())
        self.caption.set(f'{count} filtro'+('s activos' if count!=1 else ' activo') if count else 'Todas las tiendas y productos')
        pal=getattr(self.owner,'active_palette',None) or palette_for('Claro');self.canvas.configure(background=pal['bg'])
        for field in self.owner.filter_boxes.values():field.update_caption()
        for key,button in self.nav_actions.items():self.paint_action(key,button,button.focus_get()==button)
        if hasattr(self,'advanced_button'):
            n=sum(bool(self.owner.filters[k].selected) for k in self.advanced_keys)
            self.advanced_button.configure(text='Filtros avanzados'+(f' ({n})' if n else '')+('  ▾' if self.advanced_open else '  ▸'))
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
        if mode==self.layout:
            for field in self.owner.filter_boxes.values():
                if field.expanded:field.position_popup()
            return
        self.frame.pack_forget();self.frame.place_forget();self.layout=mode
        if mode=='docked':self.frame.pack(side='right',fill='y',before=self.owner.pages,padx=(9,0))
        else:
            self.frame.place(relx=1,rely=0,anchor='ne',relheight=1,width=326)
            self.frame.lift()
    def show(self):
        if hasattr(self.owner,'remember_filter_view'):self.owner.remember_filter_view()
        self.opened=True;self.owner.show_extra=True;self.layout=None
        context=getattr(self.owner,'_linked_filter_range',None)
        if context is not None:
            from filtros_vinculados import refresh_linked_filters
            try:refresh_linked_filters(self.owner,*context)
            except ValueError:pass  # Editing an incomplete range does not discard prior options.
        self.update_caption();self.resize();self.owner.root.after_idle(self.focus_initial)
    def hide(self):
        if hasattr(self.owner,'remember_filter_view'):self.owner.remember_filter_view()
        for field in self.owner.filter_boxes.values():field.close_inline();field.stop_marquee()
        self.opened=False;self.owner.show_extra=False;self.layout=None
        self.frame.pack_forget();self.frame.place_forget();self.update_caption()
    def toggle(self):
        if self.opened:self.hide()
        else:self.show()
