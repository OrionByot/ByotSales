"""Panel de atribución: diferencia neta y compensaciones por dimensión."""
from decimal import Decimal, ROUND_HALF_UP
import tkinter as tk
from tkinter import ttk

GROUPS={'tienda':'Tiendas','linea':'Líneas','modelo':'Modelos','color':'Colores'}
ZERO=Decimal('0')

def number(value,units=False):
    n=Decimal(str(value))
    return n.quantize(Decimal('0.000001') if units else Decimal('0.01'),rounding=ROUND_HALF_UP)

def attribution(rows, actual, previous, units=False):
    key,prior=('unidades','base_unidades') if units else ('total','base')
    if actual is None or previous is None:return None
    result=[]
    for row in rows:
        a,b=row.get(key),row.get(prior)
        if a is None or b is None:return None
        a,b=number(a,units),number(b,units)
        if a or b:result.append(dict(name=str(row.get('etiqueta') or 'Sin clasificar'),actual=a,base=b,delta=a-b))
    total_a,total_b=number(actual,units),number(previous,units)
    check=lambda v:abs(v)<= (Decimal('0.00001') if units else ZERO)
    if not check(sum((r['actual'] for r in result),ZERO)-total_a) or not check(sum((r['base'] for r in result),ZERO)-total_b):return None
    result.sort(key=lambda r:(0 if r['delta']<0 else 1 if r['delta']>0 else 2,-abs(r['delta']),r['name'].casefold(),r['name']))
    negative=-sum((r['delta'] for r in result if r['delta']<0),ZERO)
    positive=sum((r['delta'] for r in result if r['delta']>0),ZERO)
    net=total_a-total_b
    for r in result:
        d=r['delta'];r['share']=(-d/negative if d<0 and negative else (d/positive if d>0 and positive else None))
        r['net_share']=d/net if net else None
    return dict(rows=result,negative=negative,positive=positive,net=net,actual=total_a,base=total_b,priorities=concentration(result))

def concentration(rows,threshold=Decimal('0.8')):
    """Smallest set reaching 80% of losses/gains separately, never of net."""
    output={}
    for side,sign in [('losses',-1),('gains',1)]:
        ranked=sorted((r for r in rows if r['delta']*sign>0),key=lambda r:(-abs(r['delta']),r['name'].casefold(),r['name']))
        total=sum((abs(r['delta']) for r in ranked),ZERO)
        running=ZERO;priority=[];details=[]
        for r in ranked:
            before=running;running+=abs(r['delta'])
            item=dict(r,cumulative=running/total if total else ZERO)
            details.append(item)
            if total and before/total<threshold:priority.append(item)
        output[side]=dict(rows=details,priority=priority,count=len(priority),total_count=len(ranked),total=total,share=(sum((abs(r['delta']) for r in priority),ZERO)/total if total else None))
    return output


def fmt(value,units=False,signed=False):
    if value is None:return '—'
    sign=('-' if value<0 else '+' if value and signed else '')
    v=abs(value)
    if units:return sign+f'{v:,.6f}'.rstrip('0').rstrip('.')+' u.'
    return sign+'S/ '+f'{v:,.2f}'

def percent(v):
    return f'{v:.1%}' if v is not None else '—'

class DeltaPanel:
    def __init__(self,parent,app):
        self.app=app
        self.frame=parent
        self.units_by_chart={key:False for key in GROUPS}
        self.note=tk.StringVar(master=parent)
        self._pending=None
        self._region_job=None
        self._view_y=None
        self.snapshot={};self._keyboard_cards={};self._keyboard_metrics={}
        controls=ttk.Frame(parent,padding=(14,7));controls.pack(fill='x')
        self.note_label=ttk.Label(controls,textvariable=self.note,wraplength=1000)
        controls.columnconfigure(0,weight=1)
        self.note_label.grid(row=0,column=0,sticky='ew',padx=(0,10))
        self.note_label.bind('<Configure>',lambda e:self.note_label.configure(wraplength=max(160,e.width-4)))
        ttk.Button(controls,text='Filtros y opciones ▾',style='Compact.TButton',command=app.toggle_filters).grid(row=0,column=1,sticky='e')
        host=ttk.Frame(parent);host.pack(fill='both',expand=True,padx=12,pady=(4,8))
        self.live_reset=tk.Button(host,text='Limpiar',command=app.filter_sidebar.clear,bg='#f2ca5d',fg='#322400',activebackground='#ffde83',activeforeground='#322400',relief='flat',bd=0,padx=12,pady=6,font=('Segoe UI',10,'bold'),cursor='hand2')
        self.scroll=tk.Canvas(host,highlightthickness=0,yscrollincrement=1)
        bar=ttk.Scrollbar(host,orient='vertical',command=self._manual_scroll)
        self.scroll.configure(yscrollcommand=bar.set)
        bar.pack(side='right',fill='y');self.scroll.pack(side='left',fill='both',expand=True)
        self.body=ttk.Frame(self.scroll)
        self.body_id=self.scroll.create_window((0,0),window=self.body,anchor='nw')
        self.body.bind('<Configure>',self._queue_region)
        self.scroll.bind('<Configure>',self._resize)
        self.hint=ttk.Label(parent,text='Rojo: caída · Verde: aumento · Toca una barra para ver cuánto aportó.',padding=(14,4))
        self.hint.pack(fill='x')
        self._bind_wheel(parent)

    def _resize(self,event):
        self.scroll.itemconfigure(self.body_id,width=event.width)
        self.request_render()

    def remember_view(self):
        if self._view_y is None:self._view_y=max(0,self.scroll.canvasy(0))

    def request_render(self):
        if self._pending is None:self._pending=self.frame.after_idle(self._scheduled)

    def _queue_region(self,event=None):
        # Replacing the cards produces transient heights, including an empty board.
        # Do not shrink the scroll area or consume the anchor until layout settles.
        if self._region_job is not None:self.frame.after_cancel(self._region_job)
        self._region_job=self.frame.after(35,self._sync_region)

    def _sync_region(self):
        self._region_job=None
        if self._pending is not None:
            self._queue_region()
            return
        top=self._view_y if self._view_y is not None else self.scroll.canvasy(0)
        self._view_y=None
        height=max(1,self.body.winfo_reqheight())
        self.scroll.configure(scrollregion=(0,0,max(1,self.scroll.winfo_width()),height))
        max_top=max(0,height-self.scroll.winfo_height())
        self.scroll.yview_moveto(max(0,min(top,max_top))/height)

    def _manual_scroll(self,*args):
        self.scroll.yview(*args)
        if self._view_y is not None:self._view_y=max(0,self.scroll.canvasy(0))

    def _scheduled(self):
        self._pending=None
        if self.app.pages.select()==str(self.frame):self.render()

    def _bind_wheel(self,widget):
        # Los eventos de las etiquetas y tarjetas no llegan al lienzo que las contiene.
        if isinstance(widget,(ttk.Combobox,ttk.Scrollbar,tk.Scrollbar)):
            return
        if not getattr(widget,'_delta_wheel_bound',False):
            widget.bind('<MouseWheel>',self._wheel,add='+')
            widget._delta_wheel_bound=True
        for child in widget.winfo_children():
            self._bind_wheel(child)

    def _wheel(self,event):
        if self.app.pages.select()!=str(self.frame):
            return
        if event.delta:
            steps=max(1,round(abs(event.delta)*48/120))
            self._manual_scroll('scroll',-steps if event.delta>0 else steps,'units')
        return 'break'

    def _detail(self,row,units,key):
        from detalles import RankTip,rank_table
        original=next((item for item in self.app.chart_source(key) if item['etiqueta']==row['name']),None)
        amount=lambda value,signed=False:fmt(value,units,signed)
        delta=row['delta']
        direction='de todas las caídas' if delta<0 else 'de todos los aumentos'
        text=f"Diferencia: {amount(delta,True)}"
        if delta:
            text+='\n'+percent(row['share'])+' '+direction+' de este grupo.'
        if row['net_share'] is not None:
            text+=f"\n{percent(row['net_share'])} de la variación neta. Puede superar el 100 % si hubo compensaciones."
        text+='\nClic: filtrar o quitar selección.'
        return rank_table(original,excel_comercial=self.app.excel_comercial,note=text) if original else RankTip(row['name'],(),text)

    def _hover_rows(self,canvas,targets,units,key):
        from detalles import bind_hover
        from keyboard_nav import bind_rank_keyboard,move_to_card
        from types import SimpleNamespace
        def hovered():
            x=canvas.winfo_pointerx()-canvas.winfo_rootx()
            y=canvas.winfo_pointery()-canvas.winfo_rooty()
            row=next((r for left,top,right,bottom,r in targets if left<=x<=right and top<=y<=bottom),None)
            return self._detail(row,units,key) if row else ''
        bind_hover(canvas,hovered)
        canvas._delta_focus=('chart',key);canvas._kb_axis='x' if key=='tienda' else 'y'
        self._keyboard_cards[key]=canvas
        if canvas.master is not None:canvas.master._byot_card=SimpleNamespace(canvas=canvas)
        def show(row,rect):
            x1,y1,x2,y2=rect
            canvas._rt_keyboard_tip(lambda:self._detail(row,units,key),None,
                lambda:(canvas.winfo_rootx()+round((x1+x2)/2),canvas.winfo_rooty()+round((y1+y2)/2)))
        bind_rank_keyboard(canvas,targets,lambda row:self.app.chart_filter(key,row['name']),show,canvas._rt_hide_keyboard_tip)
        metric=self._keyboard_metrics.get(key)
        if metric is not None:
            metric._byot_card_selector=True;canvas._byot_metric_selector=metric
            def metric_move(event):
                if event.keysym=='Down':
                    canvas.focus_force()
                    def enter():
                        if canvas.focus_get() is canvas:canvas._kb_engaged=True;canvas._kb_painter(True)
                    canvas.after_idle(enter)
                else:move_to_card(canvas,event.keysym)
                return 'break'
            for direction in ('Up','Down','Left','Right'):metric.bind('<KeyPress-'+direction+'>',metric_move)

    def toggle_chart_metric(self,key):
        self.units_by_chart[key]=not self.units_by_chart[key]
        self.request_render()

    def _metric_button(self,frame,key,units):
        button=ttk.Button(frame,text='Ver soles' if units else 'Ver unidades',width=13,
                          style='Compact.TButton',command=lambda:self.toggle_chart_metric(key))
        button._delta_focus=('metric',key);self._keyboard_metrics[key]=button
        return button

    def _restore_keyboard(self,state):
        if state is None or self.app.pages.select()!=str(self.frame):return
        kind,key,label,engaged=state
        target=(self._keyboard_metrics if kind=='metric' else self._keyboard_cards).get(key)
        if target is None or not target.winfo_exists():return
        if kind=='chart':
            target._kb_restore_pending=(label,engaged)
            target._kb_label=label;target._kb_engaged=engaged
        target.focus_force()
        if kind=='chart':
            def restore():
                if target.winfo_exists() and target.focus_get() is target:
                    target._kb_label=label;target._kb_engaged=engaged;target._kb_painter(True)
            target.after_idle(restore)

    def render(self):
        from temas import palette_for
        a=self.app;a.show_filter_reset(self.live_reset);k=getattr(a,'kpis',{})
        pal=getattr(a,'active_palette',None) or palette_for(a.theme_choice.get(),a.vision_choice.get())
        self.scroll.configure(background=pal['bg']);self.hint.configure(text='Rojo: caída · Verde: aumento · Prioridad: elementos que acumulan al menos 80% de cada cambio. Pulsa una barra para filtrar.')
        refs=(k,a.rankings if hasattr(a,'rankings') else None,getattr(a,'chart_context',None))
        signature=(tuple(id(r) for r in refs),tuple(self.units_by_chart.items()),self.scroll.winfo_width(),tuple(pal.items()))
        if getattr(self,'_render_signature',None)==signature:return
        self._render_signature=signature;self._render_refs=refs
        focus=self.frame.focus_get();info=getattr(focus,'_delta_focus',None)
        restore=(info[0],info[1],getattr(focus,'_kb_label',None),getattr(focus,'_kb_engaged',False)) if info and getattr(a.root,'_byot_keyboard_active',False) else None
        self.remember_view()
        self._queue_region()
        self._keyboard_cards={};self._keyboard_metrics={}
        for child in self.body.winfo_children():child.destroy()
        self.snapshot={}
        if not (k.get('base_anio_anterior') or k.get('base_historica') or a.is_custom_comparison()) or not k.get('base_comparable'):
            self.note.set('Sin comparación válida. '+(k.get('motivo_base') or 'Selecciona un periodo con datos comparables.'))
            self._cards(pal,False,None,None,None,None,2)
            self._bind_wheel(self.body);self._restore_keyboard(restore)
            return
        actual,previous=k.get('ventas'),k.get('ventas_base')
        if actual is None or previous is None:
            self.note.set('No hay datos para calcular la variación.');return
        net=number(actual)-number(previous)
        self.note.set(f"Comparación contra {k.get('base_label','año anterior')} · {k['dias']}/{k['dias_solicitados']} días con datos.")
        width=self.scroll.winfo_width()
        cols=3 if width>=1080 else 1
        for i in range(3):self.body.columnconfigure(i,weight=1 if i<cols else 0,uniform='variance' if i<cols else '')
        store=attribution(getattr(a,'rankings',{}).get('tienda',()),actual,previous)
        drops=[r for r in store['rows'] if r['delta']<0] if store else []
        lead=min(drops,key=lambda r:r['delta']) if drops else None
        self._cards(pal,False,net,number(actual),number(previous),lead,4 if width>=880 else 2,cols)
        if store:
            self.note.set(self.note.get()+f"  |  Entre tiendas: {fmt(-store['negative'],signed=True)} en caídas y {fmt(store['positive'],signed=True)} en aumentos.")
        for i,key in enumerate(GROUPS):
            units=self.units_by_chart[key]
            view_actual,view_base=(k.get('unidades'),k.get('unidades_base')) if units else (actual,previous)
            data=attribution(getattr(a,'rankings',{}).get(key,()),view_actual,view_base,units)
            if key in a.chart_context:
                entries=a.chart_source(key);cur,prev=('unidades','base_unidades') if units else ('total','base')
                data=attribution(entries,sum(r[cur] for r in entries),sum(r[prev] for r in entries),units)
            self.snapshot[key]=data
            titles={'tienda':'Variación por tienda','linea':'Variación por línea','modelo':'Variación por modelo','color':'Variación por color'}
            frame=ttk.LabelFrame(self.body,text=titles[key]+(' · Unidades' if units else ' · Soles'),padding=(8,5))
            wide=key=='tienda'
            frame.grid(row=(1 if wide else 2+(i-1)//cols),column=0 if wide else (i-1)%cols,
                       columnspan=cols if wide else 1,sticky='nsew',padx=5,pady=5)
            if data is None:
                self._metric_button(frame,key,units).pack(anchor='e')
                self._empty_chart(frame,'El desglose no cuadra con el total; no se estima.',215 if wide else 229,pal)
            else:
                self._priority_summary(frame,key,data,units,pal,cols)
                if wide:self._stores(frame,data,units,pal)
                else:self._chart(frame,key,data,units,pal,cols)
        self._bind_wheel(self.body)
        self._queue_region();self._restore_keyboard(restore)

    def _priority_summary(self,frame,key,data,units,pal,cols):
        info=data['priorities'];box=ttk.Frame(frame);box.pack(fill='x',pady=(1,4))
        width=max(240,self.scroll.winfo_width()//(1 if key=='tienda' else cols)-80)
        for side,title,color in [('losses','Atención prioritaria',pal['red']),('gains','Compensaciones',pal['green'])]:
            g=info[side]
            names=', '.join(r['name'] for r in g['priority'][:3])
            if g['count']>3:names+=f" y {g['count']-3} más"
            label=f"{title}: {g['count']} de {g['total_count']} explican {percent(g['share'])}" if g['count'] else title+': sin cambios'
            ttk.Label(box,text=label,foreground=color,font=('Segoe UI',10,'bold'),wraplength=width).pack(anchor='w')
            if names:ttk.Label(box,text=names,wraplength=width).pack(anchor='w',pady=(0,3))
        if data['negative']:
            ttk.Label(box,text=f"Los aumentos compensan {percent(data['positive']/data['negative'])} de las caídas.",wraplength=width).pack(anchor='w')
        def show():
            from ventana_detalle import DetailWindow
            lines=[]
            for side,title in [('losses','CAÍDAS — donde prestar atención'),('gains','AUMENTOS — qué sostiene el resultado')]:
                g=info[side]
                lines.append(title+': '+fmt(-g['total'] if side=='losses' else g['total'],units,True))
                marked={r['name'] for r in g['priority']}
                for r in g['rows']:
                    lines.append(f"{'Prioridad · ' if r['name'] in marked else ''}{r['name']} | {fmt(r['delta'],units,True)} | Aporte: {percent(r['share'])} | Acumulado: {percent(r['cumulative'])}")
                lines.append('')
            lines.append('La concentración mide contribución a los cambios, no demuestra la causa comercial. Cada dimensión explica el mismo resultado desde un ángulo diferente; no se suman entre sí.')
            DetailWindow(self.app.root,'Prioridades por '+GROUPS[key].lower(),'\n'.join(lines))
        ttk.Button(box,text='Ver desglose completo',style='Compact.TButton',command=show).pack(anchor='e',pady=(2,0))

    def _cards(self,pal,units,net,actual,previous,lead,columns,span=1):
        panel=ttk.Frame(self.body)
        panel.grid(row=0,column=0,columnspan=span,sticky='ew',padx=5,pady=(0,6))
        for col in range(columns):panel.columnconfigure(col,weight=1,uniform='kpi')
        difference=pal['red'] if net is not None and net<0 else pal['green'] if net else pal['ink']
        records=(
            ('Diferencia neta',fmt(net,units,True),'Actual menos '+self.app.kpis.get('base_label','año anterior'),difference),
            ('Periodo actual',fmt(actual,units),'Solo ventas registradas',pal['accent']),
            (self.app.kpis.get('base_label','Año anterior'),fmt(previous,units),'Mismos días comparables',pal['accent']),
            ('Mayor caída por tienda',lead['name'] if lead else '—',
              fmt(lead['delta'],units,True)+' · '+percent(lead['share'])+' de las caídas' if lead else 'Sin caída identificada',
              pal['red'] if lead else pal['accent']))
        for i,(name,value,caption,color) in enumerate(records):
            card=tk.Frame(panel,bg=pal['card'],highlightbackground=pal['line'],highlightthickness=1)
            card.grid(row=i//columns,column=i%columns,sticky='nsew',padx=(0,8),pady=(0,7))
            tk.Frame(card,bg=color,height=3).pack(fill='x')
            tk.Label(card,text=name,bg=pal['card'],fg=pal['muted'],font=('Segoe UI',10)).pack(anchor='w',padx=10,pady=(7,1))
            size=13 if i==3 else 16
            label=tk.Label(card,text=value,bg=pal['card'],fg=color,font=('Segoe UI',size,'bold'),justify='left')
            label.pack(anchor='w',padx=10)
            card.bind('<Configure>',lambda e,l=label:l.configure(wraplength=max(130,e.width-22)))
            tk.Label(card,text=caption,bg=pal['card'],fg=pal['muted'],font=('Segoe UI',9),wraplength=205,justify='left').pack(anchor='w',padx=10,pady=(2,8))
            from detalles import bind_card
            card._delta_focus=('summary',i);self._keyboard_cards[i]=card
            bind_card(card,lambda name=name,value=value,caption=caption:(name,value+'\\n'+caption))


    def _empty_chart(self,frame,text,height,pal):
        c=tk.Canvas(frame,height=height,bg=pal['card'],highlightthickness=0)
        c.pack(fill='x')
        c.create_text(14,18,text=text,anchor='nw',fill=pal['muted'],font=('Segoe UI',9))

    def _stores(self,frame,g,units,pal):
        hdr=ttk.Frame(frame);hdr.pack(fill='x',pady=(0,5))
        self._metric_button(hdr,'tienda',units).pack(side='right')
        ttk.Label(hdr,text='Bajo cero: caída · Sobre cero: aumento.').pack(side='left')
        downs=sorted((r for r in g['rows'] if r['delta']<0),key=lambda r:r['delta'])
        ups=sorted((r for r in g['rows'] if r['delta']>0),key=lambda r:-r['delta'])
        rows=downs[:6]+ups[:6]
        rows+=self._extra_selected('tienda',rows,g)
        if not rows:
            self._empty_chart(frame,'No hay cambios con este filtro.',215,pal);return
        chart=tk.Canvas(frame,bg=pal['card'],height=215,highlightthickness=0)
        chart.pack(fill='x')
        targets=[];self._hover_rows(chart,targets,units,'tienda')
        def draw(event):
            targets.clear();chart.delete('all')
            w=max(300,event.width);step=(w-20)/len(rows)
            hi=max(max((r['delta'] for r in ups),default=ZERO),ZERO);lo=min(min((r['delta'] for r in downs),default=ZERO),ZERO)
            size=float(hi-lo) or 1
            pos=lambda value:149-float(value-lo)*120/size
            zero=pos(ZERO)
            chart.create_line(8,zero,w-8,zero,fill=pal['line'])
            for i,r in enumerate(rows):
                d=r['delta'];xx=10+step*(i+.5);yy=pos(d);bw=min(step*.56,45);tag=f'store_{i}'
                color=pal['red'] if d<0 else pal['green']
                self.app.chart_frame(chart,'tienda',{'etiqueta':r['name']},(10+step*i+2,8,10+step*(i+1)-2,210))
                targets.append((10+step*i,8,10+step*(i+1),210,dict(r,etiqueta=r['name'])))
                chart.create_rectangle(xx-bw/2,min(yy,zero),xx+bw/2,max(yy,zero),fill=color,outline='',tags=tag)
                chart.create_text(xx,yy+12 if d<0 else yy-12,text=fmt(d,units,True),fill=color,font=('Segoe UI',8,'bold'),width=step-1,tags=tag)
                chart.create_text(xx,173,text=r['name'],fill=pal['ink'],font=('Segoe UI',8),anchor='n',width=max(20,step-4),tags=tag)
                chart.tag_bind(tag,'<Button-1>',lambda e,r=r:self.app.chart_filter('tienda',r['name']))
                chart.tag_bind(tag,'<Enter>',lambda e:chart.configure(cursor='hand2'))
                chart.tag_bind(tag,'<Leave>',lambda e:chart.configure(cursor=''))
            if chart.focus_get() is chart:chart._kb_painter(True)
        chart.bind('<Configure>',draw)

    def _extra_selected(self,key,shown,group):
        visible={r['name'] for r in shown}
        return [r for r in group['rows'] if r['name'] not in visible and self.app.chart_selected(key,r['name'])]

    def _chart(self,frame,key,g,units,pal,cols):
        amount=lambda v,signed=False:fmt(v,units,signed)
        summary=f"Caídas: {amount(-g['negative'],True)}  ·  Aumentos: {amount(g['positive'],True)}  ·  Neto: {amount(g['net'],True)}"
        ttk.Label(frame,text=summary,wraplength=max(245,self.scroll.winfo_width()//cols-32)).pack(anchor='w',pady=(2,4))
        self._metric_button(frame,key,units).pack(anchor='e',pady=(0,4))
        downs=sorted((r for r in g['rows'] if r['delta']<0),key=lambda r:(r['delta'],r['name']))
        ups=sorted((r for r in g['rows'] if r['delta']>0),key=lambda r:(-r['delta'],r['name']))
        rows=downs[:4]+ups[:4]
        rows+=self._extra_selected(key,rows,g)
        if not rows:
            self._empty_chart(frame,'No hay cambios con este filtro.',229,pal);return
        max_abs=max(abs(r['delta']) for r in rows) or 1
        height=26*max(8,len(rows))+21
        can=tk.Canvas(frame,bg=pal['card'],height=height,highlightthickness=0)
        can.pack(fill='x')
        targets=[];self._hover_rows(can,targets,units,key)
        def draw(e):
            targets.clear()
            w=max(300,e.width);x0=int(w*.50);dx=max(20,int(w*.19))
            can.delete('all')
            can.create_line(x0,7,x0,height-7,fill=pal['line'])
            for i,r in enumerate(rows):
                delta=r['delta'];y=18+i*26
                far=x0+float(delta/max_abs)*dx
                tag='change_'+str(i)
                color=pal['red'] if delta<0 else pal['green']
                self.app.chart_frame(can,key,{'etiqueta':r['name']},(4,y-11,w-4,y+11))
                targets.append((0,y-13,w,y+13,dict(r,etiqueta=r['name'])))
                label=r['name'];size=max(11,int(w*.25/7))
                label=label if len(label)<=size else label[:size-1]+'…'
                can.create_text(9,y,text=label,fill=pal['ink'],anchor='w',font=('Segoe UI',9),tags=(tag,))
                can.create_rectangle(min(far,x0),y-6,max(far,x0),y+6,outline='',fill=color,tags=(tag,))
                can.create_text(w-8,y,text=amount(delta,True),fill=color,anchor='e',font=('Segoe UI',9,'bold'),tags=(tag,))
                can.tag_bind(tag,'<Button-1>',lambda e,r=r:self.app.chart_filter(key,r['name']))
                can.tag_bind(tag,'<Enter>',lambda e:can.configure(cursor='hand2'))
                can.tag_bind(tag,'<Leave>',lambda e:can.configure(cursor=''))
            if can.focus_get() is can:can._kb_painter(True)
        can.bind('<Configure>',draw)
