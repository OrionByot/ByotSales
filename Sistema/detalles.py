"""Explicaciones de indicadores y detalles consultables, sin alterar sus cálculos."""
import tkinter as tk
from dataclasses import dataclass
from tkinter import ttk
from ventana_detalle import show_detail

def kpi_details(k,key):
    from panel import summary_difference
    money=lambda n:'No disponible' if n is None else f'S/ {n:,.2f}'
    num=lambda n:'No disponible' if n is None else f'{n:,.0f}'
    index=lambda n:'No disponible' if n is None else f'{n*100:.2f}% (variación {(n-1)*100:+.2f}%)'
    items={
      'sales':('Ventas netas',f"Total: {money(k.get('ventas'))}\nBase: {money(k.get('ventas_base'))}\nActual / base: {index(k.get('indice_ventas'))}\n\nSuma de ventas netas de los reportes vigentes incluidos. Incluye devoluciones y ajustes. El importe es anterior a aplicar tu participación."),
      'units':('Unidades netas',f"Unidades: {num(k.get('unidades'))}\nBase: {num(k.get('unidades_base'))}\nActual / base: {index(k.get('indice_unidades'))}\n\nSuma de unidades reportadas. Las devoluciones conservan su signo negativo."),
      'share':('Tu participación configurada',f"Ventas: {money(k.get('ventas'))}\nTu participación: {money(k.get('participacion_importe'))}\nImporte restante: {money(k.get('resto_importe'))}\nTu ingreso por unidad: {money(k.get('participacion_por_unidad'))}\n\nFórmula: ventas netas × participación, redondeadas una vez a céntimos. No descuenta costos ni otros ajustes de liquidación."),
      'price':('Precio promedio de venta por unidad',f"Importe considerado: {money(k.get('precio_importe'))}\nUnidades consideradas: {num(k.get('precio_unidades'))}\nPromedio actual: {money(k.get('precio_medio'))}\nPromedio base: {money(k.get('precio_base'))}\n\nEl botón Cálculo cambia la base del promedio, no los totales netos."),
      'income':('Ingreso por unidad',f"Precio por unidad según el cálculo activo: {money(k.get('precio_medio'))}\nPor unidad según participación: {money(k.get('participacion_por_unidad'))}\nPeriodo base según participación: {money(k.get('participacion_por_unidad_base'))}\n\nFórmula: Se usa la misma base que en el precio por unidad. En modo neto, divide la participación total entre las unidades netas. No equivale a utilidad."),
      'coverage':('Cobertura y calidad',f"Cobertura general: {k.get('dias',0)}/{k.get('dias_solicitados',0)} días\nDetalle diario: {k.get('dias_diarios',0)}/{k.get('dias_solicitados',0)} días\nResúmenes mensuales en uso: {k.get('resumenes_mensuales',0)}\nMeses por conciliar: {k.get('meses_por_conciliar',0)}\n\nUn resumen mensual permite ver su total, pero no crea ventas diarias. Los días sin archivo no se convierten en cero. Resúmenes y días no se suman juntos."),
    }
    if k.get('precio_con_igv'):
        title,body=items['price']
        items['price']=(title+' · Con IGV',body+'\nVista simulada: promedio original × 1,18 en actual y base.')
    if key in ('sales','units'):
        title,text=items[key]
        difference=summary_difference(k,key=='units')
        first,explanation=text.split('\n\n',1)
        items[key]=(title,first+'\nDiferencia frente a la base: '+(difference if difference is not None else 'No disponible')+'\n\n'+explanation)
    return items[key]

@dataclass(frozen=True)
class RankTip:
    title: str
    rows: tuple
    note: str = ''


def rank_table(row,excel_comercial=False,note=''):
    from modo_precio import share
    money=lambda n:'—' if n is None else f'S/ {n:,.2f}'
    num=lambda n:'—' if n is None else f'{n:,.2f}'.rstrip('0').rstrip('.')
    actual=row.get('current_known',True)
    comparable=row.get('comparable',False)
    base_known=row.get('base_known',comparable)
    a,u,p=(row.get(k) if actual else None for k in ('total','unidades','precio_medio'))
    b,bu,bp=(row.get(k) if base_known else None for k in ('base','base_unidades','precio_base'))
    def metric(label,current,base,fmt):
        change=current/base-1 if current is not None and base is not None and base>0 and comparable else None
        return label,fmt(current),fmt(base),'—' if change is None else f'{change:+.1%}',change
    rows=[metric('Ventas netas',a,b,money),metric('Unidades',u,bu,num),metric('Precio promedio con IGV' if row.get('precio_con_igv') else 'Precio promedio',p,bp,money)]
    if not excel_comercial:rows.append(metric('Participación configurada',share(a),share(b),money))
    notes=[]
    if not comparable:notes.append('Sin comparación válida.')
    if row.get('pendientes') and excel_comercial:notes.append('Clasificación pendiente de revisión.')
    if note:notes.append(note)
    return RankTip(str(row['etiqueta']),tuple(rows),'\n'.join(notes))


def rank_details(row,comparison=None,excel_comercial=False):
    table=rank_table(row,excel_comercial=excel_comercial)
    lines=[table.title,'Indicador | Actual | Base | Variación']
    lines.extend(' | '.join(values[:4]) for values in table.rows)
    if table.note:lines.append(table.note)
    if comparison is not None:
        from rendimiento import comparison_text
        lines.append(comparison_text(comparison))
    return '\n'.join(lines)


def _render_rank_table(frame,value,palette):
    card=palette['card'];ink=palette['ink'];muted=palette['muted']
    tk.Label(frame,text=value.title,background=card,foreground=ink,font=('Segoe UI',12,'bold'),
             wraplength=420,justify='left').pack(anchor='w',padx=12,pady=(9,6))
    grid=tk.Frame(frame,bg=palette['line'],padx=1,pady=1);grid.pack(fill='x',padx=12,pady=(0,8))
    for col,label in enumerate(('Indicador','Actual','Base','Variación')):
        grid.grid_columnconfigure(col,weight=1 if col==0 else 0)
        tk.Label(grid,text=label,bg=palette['bg'],fg=muted,font=('Segoe UI',9,'bold'),
                 anchor='w' if col==0 else 'e',padx=9,pady=5).grid(row=0,column=col,sticky='nsew')
    for index,(label,actual,base,variation,change) in enumerate(value.rows,1):
        bg=card if index%2 else palette['bg']
        for col,text in enumerate((label,actual,base,variation)):
            fg=ink
            if col==3:fg=muted if not change else palette['green'] if change>0 else palette['red']
            tk.Label(grid,text=text,bg=bg,fg=fg,font=('Segoe UI',10),
                     anchor='w' if col==0 else 'e',padx=9,pady=4).grid(row=index,column=col,sticky='nsew')
    if value.note:
        tk.Label(frame,text=value.note,bg=card,fg=muted,font=('Segoe UI',9),wraplength=420,
                 justify='left').pack(anchor='w',padx=12,pady=(0,8))


def bind_hover(widget,get_text,get_comparison=None):
    widget._rt_hover_getter=get_text
    widget._rt_hover_comparison_getter=get_comparison
    if getattr(widget,'_rt_hover_bound',False):return
    widget._rt_hover_bound=True
    root=widget._root()
    def hide(*_):
        job=getattr(root,'_rt_tip_job',None)
        if job:
            try:root.after_cancel(job)
            except tk.TclError:pass
        root._rt_tip_job=None
        root._rt_tip_owner=None;root._rt_tip_mode=None
        tip=getattr(root,'_rt_value_tip',None)
        if tip is not None:
            try:tip.destroy()
            except tk.TclError:pass
        root._rt_value_tip=None
    def show(value_getter=None,comparison_getter=None,position_getter=None):
        if getattr(root,'_rt_tip_owner',None) is not widget or not widget.winfo_exists():return
        root._rt_tip_job=None
        value=(value_getter or widget._rt_hover_getter)()
        if not value:return
        tip=tk.Toplevel(widget);tip.overrideredirect(True);tip.attributes('-topmost',True);root._rt_value_tip=tip
        palette=getattr(root,'_rt_palette',None)
        if palette is None:
            from temas import palette_for
            palette=palette_for('Claro')
        getter=comparison_getter or widget._rt_hover_comparison_getter
        comparison=getter() if getter is not None else None
        frame=tk.Frame(tip,background=palette['card'],relief='solid',borderwidth=1);frame.pack()
        if isinstance(value,RankTip):_render_rank_table(frame,value,palette)
        elif comparison is not None:
            from rendimiento import PerformanceBadge,growth_text,color_key
            if comparison.get('compact'):
                badge=tk.Label(frame,text=growth_text(comparison),font=('Segoe UI',14,'bold'),background=palette['card'],foreground=palette[color_key(comparison)])
            else:badge=PerformanceBadge(frame,comparison,palette)
            badge.pack(side='right',anchor='n',padx=(0,14),pady=12)
        if not isinstance(value,RankTip):
            label=tk.Label(frame,text=value,wraplength=min(440,max(240,widget.winfo_screenwidth()-220)) if comparison is not None else min(540,max(280,widget.winfo_screenwidth()-70)),padx=14,pady=12,font=('Segoe UI',12),justify='left',background=palette['card'],foreground=palette['ink']);label.pack(side='left')
        tip.update_idletasks();px,py=position_getter() if position_getter else (widget.winfo_pointerx(),widget.winfo_pointery());x=px+15 if px+tip.winfo_width()+25<widget.winfo_screenwidth() else px-tip.winfo_width()-15;y=py+18 if py+tip.winfo_height()+28<widget.winfo_screenheight() else py-tip.winfo_height()-15;tip.geometry(f'+{max(0,x)}+{max(0,y)}')
    def schedule(*_):
        hide();root._rt_tip_owner=widget;root._rt_tip_mode='mouse';root._rt_tip_job=root.after(500,show)
    def keyboard_tip(value_getter,comparison_getter,position_getter):
        hide();root._rt_tip_owner=widget;root._rt_tip_mode='keyboard'
        root._rt_tip_job=root.after(280,lambda:show(value_getter,comparison_getter,position_getter))
    def hide_keyboard():
        if getattr(root,'_rt_tip_owner',None) is widget and getattr(root,'_rt_tip_mode',None)=='keyboard':hide()
    widget._rt_keyboard_tip=keyboard_tip;widget._rt_hide_keyboard_tip=hide_keyboard
    def focus_tip(event):
        if event.widget is widget and not isinstance(widget,tk.Canvas):
            keyboard_tip(widget._rt_hover_getter,widget._rt_hover_comparison_getter,
                         lambda:(widget.winfo_rootx()+widget.winfo_width()//2,widget.winfo_rooty()+widget.winfo_height()//2))
    widget.bind('<FocusIn>',focus_tip,add='+');widget.bind('<FocusOut>',lambda e:hide_keyboard(),add='+')
    def on_leave(*_):
        if getattr(root,'_rt_tip_owner',None) is widget:hide()
    widget.bind('<Enter>',schedule,add='+');widget.bind('<Motion>',schedule,add='+')
    widget.bind('<Leave>',on_leave,add='+');widget.bind('<Button-1>',on_leave,add='+')
    widget.bind('<Destroy>',on_leave,add='+')

def bind_card(widget,get_details,keyboard=True,on_configure=None):
    def open_detail(_):
        title,text=get_details();show_detail(title,text,parent=widget.winfo_toplevel())
    help_text='\n\nToca para consultar el detalle.'+(' Clic derecho: configurar participación.' if on_configure else '')
    bind_hover(widget,lambda:get_details()[1]+help_text);widget.bind('<Button-1>',open_detail,add='+');widget.configure(cursor='hand2')
    if on_configure:
        def configure(event):
            widget.event_generate('<Leave>')
            on_configure()
            return 'break'
        widget.bind('<Button-3>',configure,add='+')
    if keyboard:
        widget._byot_summary_keyboard=True;widget.configure(takefocus=True)
        def paint(event):
            if 'highlightbackground' in widget.keys():widget.configure(highlightbackground='#65baff',highlightcolor='#65baff')
        def clear(event):
            if 'highlightbackground' in widget.keys():
                from temas import palette_for
                pal=getattr(widget._root(),'_rt_palette',None) or palette_for('Claro');widget.configure(highlightbackground=pal['line'],highlightcolor=pal['line'])
        widget.bind('<FocusIn>',paint,add='+');widget.bind('<FocusOut>',clear,add='+')
        widget.bind('<Return>',lambda e:(open_detail(e),'break')[-1])
    for child in widget.winfo_children():bind_card(child,get_details,False,on_configure)

FILTER_GOLD='#d7a51d'

def bind_bars(canvas,targets,metric='total',show_performance=False,show_growth=False,on_select=None,excel_comercial=False,note_for=None):
    def hit(event=None):
        if event is not None:x,y=event.x,event.y
        else:x,y=canvas.winfo_pointerx()-canvas.winfo_rootx(),canvas.winfo_pointery()-canvas.winfo_rooty()
        x,y=canvas.canvasx(x),canvas.canvasy(y)
        return next((r for a,b,c,d,r in targets if min(a,c)-5<=x<=max(a,c)+5 and min(b,d)-2<=y<=max(b,d)+2),None)
    from rendimiento import performance
    def comparison(row):return performance(row,metric) if show_performance and row is not None else None
    def hover_comparison():
        row=hit()
        if row is None:return None
        if show_performance:return comparison(row)
        if show_growth:return dict(performance(row,metric),compact=True)
        return None
    def tip():
        row=hit()
        if row is None:return ''
        notes=[note_for(row)] if note_for is not None else []
        if on_select:notes.append('Clic: filtrar o quitar selección.')
        return rank_table(row,excel_comercial=excel_comercial,note='\n'.join(s for s in notes if s))
    bind_hover(canvas,tip,hover_comparison)
    def handle(event):
        row=hit(event)
        if row and on_select:on_select(str(row['etiqueta']))
        elif row:show_detail('Detalle · '+str(row['etiqueta']),rank_details(row,comparison(row),excel_comercial=excel_comercial),parent=canvas.winfo_toplevel(),comparison=comparison(row))
    def choose_rank(row):
        if on_select:on_select(str(row['etiqueta']))
        else:show_detail('Detalle - '+str(row['etiqueta']),rank_details(row,comparison(row),excel_comercial=excel_comercial),parent=canvas.winfo_toplevel(),comparison=comparison(row))
    from keyboard_nav import bind_rank_keyboard
    def show_keyboard_rank(row,bounds):
        def value():
            note=note_for(row) if note_for is not None else ''
            return rank_table(row,excel_comercial=excel_comercial,note=(note+' | ' if note else '')+('Enter: filtrar o quitar selecci\u00f3n.' if on_select else 'Enter: consultar detalle.'))
        def position():
            a,b,c,d=bounds
            x=(a+c)/2-canvas.canvasx(0);y=(b+d)/2-canvas.canvasy(0)
            return (canvas.winfo_rootx()+int(max(0,min(canvas.winfo_width()-1,x))),
                    canvas.winfo_rooty()+int(max(0,min(canvas.winfo_height()-1,y))))
        canvas._rt_keyboard_tip(value,lambda:comparison(row),position)
    bind_rank_keyboard(canvas,targets,choose_rank,show_keyboard_rank,canvas._rt_hide_keyboard_tip)
    canvas._rank_click_handler=handle
    if not getattr(canvas,'_rank_click_bound',False):
        canvas._rank_click_bound=True
        canvas.bind('<Button-1>',lambda event:canvas._rank_click_handler(event),add='+')
