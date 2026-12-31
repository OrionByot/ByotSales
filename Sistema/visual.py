import tkinter as tk
from tkinter import ttk,messagebox
from datetime import date,timedelta

NAVY='#17315b';BLUE='#2563a6';INK='#26364e';MUTED='#718097';BG='#f3f5f9'
LINE='#edf0f5';BASE='#626877';BAR_SECONDARY='#a6bcd8'

def visual_class(base):
 class VisualApp(base):
    def toggle_price_mode(self):
        from modo_precio import MODES
        self.price_mode='sin_ceros' if self.price_mode=='neto' else 'neto'
        self.price_mode_label.set(MODES[self.price_mode])
        self.refresh()
        for window in getattr(self,'model_windows',[]):
            panel=getattr(getattr(window,'win',window),'price_panel',None)
            if panel:panel.sync_price_mode(self.price_mode)

    def toggle_price_igv(self):
        self.price_with_igv=not self.price_with_igv
        self.igv_label.set('Con IGV ✓' if self.price_with_igv else 'Con IGV')
        if not getattr(self,'kpis',None):self.refresh()
        else:self.repaint_price_igv()
        for window in getattr(self,'model_windows',[]):
            panel=getattr(getattr(window,'win',window),'price_panel',None)
            if panel:panel.refresh()

    def repaint_price_igv(self):
        from modo_precio import igv_view,apply_series
        enabled=self.price_with_igv
        def groups(data):
            return {key:[igv_view(row,enabled) for row in rows] for key,rows in data.items()}
        old=self.kpis.get('precio_medio')
        self.kpis=igv_view(self.kpis,enabled)
        self.results=[igv_view(row,enabled) for row in self.results]
        self.trend_results=[igv_view(row,enabled) for row in self.trend_results]
        self.rankings=groups(self.rankings)
        self.chart_context=groups(self.chart_context)
        detail=getattr(self,'_detail_original',[])
        self.detail_results=apply_series(detail,self.price_mode,enabled)
        amount=self.kpis.get('precio_medio')
        self.cards['price'].set('-' if amount is None else f'S/ {amount:,.2f}')
        for i,(title,value,detail_text) in enumerate(self.kpi_rows):
            if not title.startswith('Precio venta por unidad'):continue
            row=self.price_kpi_row()
            self.kpi_rows[i]=row
            ids=self.kpi_details.get_children()
            if i<len(ids):self.kpi_details.item(ids[i],values=row)
            break
        note=self.panel_note.get().removesuffix(' · Precio promedio con IGV (simulado).')
        if self.is_custom_comparison():
            fm=lambda x:'—' if x is None else f'S/ {x:,.2f}'
            note=note.replace('Venta por unidad: '+fm(old)+'.','Venta por unidad: '+fm(amount)+'.')
        self.panel_note.set(note+(' · Precio promedio con IGV (simulado).' if enabled else ''))
        self.draw()

    def price_kpi_row(self):
        title='Precio venta por unidad (S/)'+(' · Con IGV' if self.price_with_igv else '')
        detail=('Ventas netas / unidades netas.' if self.price_mode=='neto' else
                'Importe / unidades de combinaciones SKU y tienda donde ambos son positivos.')
        if self.price_with_igv:detail+=' Para la vista con IGV, multiplica el promedio original por 1,18.'
        amount=self.kpis.get('precio_medio')
        return title,'No disponible' if amount is None else f'{amount:,.2f}',detail

    def build_view(self):
        from modo_precio import MODES
        self.price_mode='neto';self.price_mode_label=tk.StringVar(value=MODES[self.price_mode])
        self.price_with_igv=False;self.igv_label=tk.StringVar(value='Con IGV')
        last=date.today()-timedelta(days=1)
        self.start=tk.StringVar(value=last.replace(day=1).isoformat());self.end=tk.StringVar(value=last.isoformat());self.grain=tk.StringVar(value='Año');self.curve_grain=tk.StringVar(value='Automático');self.trend_results=[]
        self.base_start=tk.StringVar();self.base_end=tk.StringVar();self.comparison_mode=tk.StringVar(value='Año anterior');self.syncing_base=False;self.advanced_periods=False
        toolbar=ttk.Frame(self.view);toolbar.pack(fill='x',pady=(0,5));self.controls_container=toolbar
        controls=ttk.Frame(toolbar);self.update_actions=ttk.Frame(toolbar)
        from escala_visual import wrap_toolbar
        wrap_toolbar(toolbar,controls,self.update_actions,wrapped_anchor='e')
        from selector_fecha import date_field
        for idx,(label,var) in enumerate(zip(('Desde','Hasta'),(self.start,self.end))):
            ttk.Label(controls,text=label).pack(side='left',padx=(0 if idx==0 else 8,5))
            date_field(controls,var).pack(side='left')
        self.consult_button=tk.Button(controls,text='Consultar',width=10,borderwidth=0,highlightthickness=0,command=self.refresh,bg=NAVY,fg='white',activebackground=BLUE,activeforeground='white',font=('Segoe UI',10,'bold'),relief='flat',padx=9,pady=5,cursor='hand2')
        self.consult_button.pack(side='left',padx=(9,4))
        self.range_button=ttk.Menubutton(controls,text='Periodo',style='Compact.TMenubutton')
        self.range_button.pack(side='left')
        self.range_menu=tk.Menu(self.range_button,tearoff=False);self.range_button.configure(menu=self.range_menu)
        self.range_menu.add_command(label='Elegir meses',command=self.choose_months)
        self.personalized_enabled=tk.BooleanVar(value=False)
        self.range_menu.add_checkbutton(label='Comparación personalizada',variable=self.personalized_enabled,command=self.toggle_advanced_periods)
        self.base_period_box=ttk.Frame(controls)
        ttk.Label(self.base_period_box,text='/',font=('Segoe UI',18,'bold')).pack(side='left',padx=(8,8))
        for idx,(label,var) in enumerate(zip(('Base desde','Hasta'),(self.base_start,self.base_end))):
            ttk.Label(self.base_period_box,text=label).pack(side='left',padx=(0 if idx==0 else 8,5))
            date_field(self.base_period_box,var).pack(side='left',pady=1)
        self.historical_offset=1;self.base_year_choice=tk.StringVar(value='Año anterior')
        self.base_year_box=ttk.Combobox(controls,textvariable=self.base_year_choice,values=(),state='readonly',width=17)
        self.base_year_box.pack(side='left',before=self.consult_button,padx=(7,0))
        self.base_year_box.bind('<<ComboboxSelected>>',self.change_historical_base)
        self.sync_base_dates();self.refresh_base_year_choices()
        for var in (self.start,self.end):var.trace_add('write',lambda *_:(self.sync_base_dates(),self.refresh_base_year_choices()))
        for var in (self.base_start,self.base_end):var.trace_add('write',self.base_edited)
        if not self.excel_comercial:
            from carga_rapida import open_quick_import
            self.manual_import_button=ttk.Button(self.update_actions,text='Subir ZIP / Excel',style='Compact.TButton',command=lambda:open_quick_import(self))
            self.manual_import_button.pack(side='left',padx=(0,8))
        self.update_button=tk.Button(self.update_actions,text='Actualizar Oechsle',width=19,borderwidth=0,highlightthickness=0,command=self.update_action,bg=NAVY,fg='white',activebackground=BLUE,activeforeground='white',font=('Segoe UI',10,'bold'),relief='flat',padx=9,pady=5,cursor='hand2')
        self.update_button.pack(side='left')
        self.report_workspace=ttk.Frame(self.view)
        from panel_filtros import FilterSidebar
        self.filter_sidebar=FilterSidebar(self,self.report_workspace);self.filters_panel=self.filter_sidebar.frame;self.show_extra=False
        def escape_clear_selection():
            for field in self.filter_boxes.values():field.close_inline();field.stop_marquee()
            for box in (getattr(self,'store_view_box',None),*getattr(self,'chart_switches',{}).values()):
                popup=getattr(box,'_byot_metric_popup',None)
                if popup is not None and popup.winfo_exists():popup.destroy();box._byot_metric_popup=None
            self.deactivate_rank_scroll()
            if any(var.get()!='Todas' for var in self.filters.values()):self.filter_sidebar.clear()
        self.root._byot_clear_selections=escape_clear_selection
        self.update_options=tk.Button(self.update_actions,text='▾',width=2,padx=3,pady=5,
                                      font=('Segoe UI',10,'bold'),relief='flat',borderwidth=0,
                                      highlightthickness=0,cursor='hand2',command=self.open_update_options)
        self.update_options.pack(side='left',fill='y',padx=(1,0))
        self.update_menu=tk.Menu(self.update_options,tearoff=False)
        from detalles import bind_hover
        bind_hover(self.update_options,lambda:'Opciones de actualización, programación y vista en vivo.')
        self.update_menu.add_command(label=self.selection_caption.get(),state='disabled')
        self.update_menu.add_separator()
        self.update_menu.add_command(label='Descargar',state='disabled')
        for mode in ('Solo meses','Solo días','Meses primero y días después'):
            self.update_menu.add_radiobutton(label=mode,value=mode,variable=self.download_mode)
        self.update_menu.add_separator()
        self.update_menu.add_checkbutton(label='Revisar también todos los días guardados',variable=self.recheck_all)
        self.update_menu.add_separator()
        self.update_menu.add_command(label='Programar descarga',command=lambda:self.tabs.select(self.auto))
        self.update_menu.add_command(label='Ver en vivo',command=self.open_live_view)
        self.update_menu.add_command(label='Detener actualización',command=self.stop_current_update)
        self.update_menu.configure(postcommand=self.prepare_update_options)
        self.update_options.bind('<Return>',lambda e:(self.open_update_options(),'break')[1])
        self.update_running_menu=tk.Menu(self.update_button,tearoff=False)
        self.update_running_menu.add_command(label='Detener actualización',command=self.stop_current_update)

        self.summary=tk.StringVar();self.status=tk.StringVar(value='')
        self.progress_text=tk.StringVar(value='')
        self.status_preview=tk.StringVar(value='')
        self.progress_frame=progress=ttk.Frame(self.frame)
        self.dismiss_progress=ttk.Button(progress,text='×',width=2,style='Compact.TButton',command=lambda:self.status.set(''))
        self.live_progress_button=ttk.Button(progress,text='Ver en vivo',style='Compact.TButton',command=self.open_live_view)
        self.status_details_button=ttk.Button(progress,text='ⓘ',width=2,style='Compact.TButton',command=self.open_status_details)
        self.status_label=ttk.Label(progress,textvariable=self.status_preview,font=('Segoe UI',9),anchor='w')
        self.status_label.bind('<Button-1>',lambda e:self.open_status_details())
        self.progress_indicator=ttk.Frame(progress)
        self.progress_label=ttk.Label(self.progress_indicator,textvariable=self.progress_text,font=('Segoe UI',8),anchor='w')
        self.progress_value=0.0
        self.progress_bar=tk.Canvas(self.progress_indicator,height=7,borderwidth=0,highlightthickness=0,takefocus=False)
        self.progress_fill=self.progress_bar.create_rectangle(0,0,0,0,width=0)
        self.progress_bar.bind('<Configure>',self.paint_progress)
        self.progress_bar.bind('<Map>',self.paint_progress)
        from detalles import bind_hover
        for w in (self.status_label,self.status_details_button,self.progress_label):
            bind_hover(w,self.status_description)
        self.status_rows=(self.status_header,(toolbar,controls,self.update_actions))
        self._status_job=None;self._status_layout=None
        for w in {*self.status_header,self.status_slot,toolbar,controls,self.update_actions,self.view}:
            w.bind('<Configure>',self.queue_status_layout,add='+')
        self.view.bind('<Map>',self.queue_status_layout,add='+')
        self.view.bind('<Unmap>',self.queue_status_layout,add='+')
        self.report_workspace.pack(fill='both',expand=True)
        pages=ttk.Notebook(self.report_workspace,style="Header.TNotebook");pages.pack(side='left',fill='both',expand=True);self.pages=pages
        self.status.trace_add('write',self.sync_progress)
        overview=ttk.Frame(pages);detail=ttk.Frame(pages);quality=ttk.Frame(pages);ranking=ttk.Frame(pages);self.ranking_tab=ranking
        pages.add(overview,text='Panel visual');pages.add(detail,text='Detalle por periodo');pages.add(quality,text='KPI y calidad');pages.add(ranking,text='Rankings completos')
        if not self.excel_comercial:
            from variacion_anual import DeltaPanel
            variance=ttk.Frame(pages)
            pages.insert(1,variance,text='Variación de ventas')
            self.delta_view=DeltaPanel(variance,self)
            pages.bind('<<NotebookTabChanged>>',lambda e:self.draw_variance(),add='+')
        self.kpi_details=ttk.Treeview(quality,columns=('indicador','valor','definicion'),show='headings',height=9)
        for col,title,width in [('indicador','Indicador',240),('valor','Valor',160),('definicion','Cálculo y alcance',650)]:self.kpi_details.heading(col,text=title);self.kpi_details.column(col,width=width)
        self.kpi_details.pack(fill='both',expand=True)
        ttk.Button(quality,text='Exportar KPI y definiciones',command=self.export_kpis).pack(anchor='e',pady=5)
        # Module/page selector is the single navigation route. The hidden notebook
        # only switches views internally; contextual actions occupy their own row.
        tools=ttk.Frame(self.view);tools.pack(fill='x',before=self.report_workspace,pady=(0,4));actions=ttk.Frame(tools);actions.pack(anchor='e')
        ttk.Style().configure('UpperAction.TButton',font=('Segoe UI',9),padding=(6,2))
        from temas import palette_for
        self.active_palette=palette_for(self.theme_choice.get(),self.vision_choice.get())
        self.chart_metrics={key:'Ventas (S/)' for key in ('tienda','linea','modelo','color','talla','tendencia')};self.chart_metrics['talla']='Unidades';self.chart_switches={};self.chart_vars={}
        self._last_chart_selection={};self.rank_scrollers={};self._active_rank=None
        ttk.Style().configure('Chart.TButton',font=('Segoe UI',10),padding=(5,3))
        from analisis_modelo import open_model_analysis
        action_buttons=[]
        if not self.excel_comercial:action_buttons.append(ttk.Button(actions,text='Analizar modelo',style='UpperAction.TButton',command=lambda:open_model_analysis(self)))
        action_buttons.append(ttk.Button(actions,text='Exportar HTML',style='UpperAction.TButton',command=self.export_interactive))
        self.filters_button=ttk.Button(actions,text='Filtros y opciones ▾',style='UpperAction.TButton',command=self.toggle_filters);action_buttons.append(self.filters_button)
        for i,button in enumerate(action_buttons):button.grid(row=0,column=i,padx=(3,0),pady=0)
        # Preserve the two calculation options, but remove their prominent buttons.
        look_menu=self.appearance_menus[0];prices_menu=tk.Menu(look_menu,tearoff=False)
        look_menu.add_cascade(label='Cálculo de precios',menu=prices_menu)
        prices_menu.add_command(label='Cálculo anterior (neto)',command=lambda:self.price_mode!='neto' and self.toggle_price_mode())
        prices_menu.add_command(label='Cálculo nuevo (sin ceros)',command=lambda:self.price_mode!='sin_ceros' and self.toggle_price_mode())
        prices_menu.add_separator()
        prices_menu.add_command(label='Simular precio con IGV',command=self.toggle_price_igv)
        def sync_prices_menu():
            prices_menu.entryconfigure(0,label=('✓ ' if self.price_mode=='neto' else '')+'Cálculo anterior (neto)')
            prices_menu.entryconfigure(1,label=('✓ ' if self.price_mode=='sin_ceros' else '')+'Cálculo nuevo (sin ceros)')
            prices_menu.entryconfigure(3,label=('✓ ' if self.price_with_igv else '')+'Simular precio con IGV')
        prices_menu.configure(postcommand=sync_prices_menu);self.appearance_menus=(*self.appearance_menus,prices_menu)
        self.filter_sidebar.update_caption()
        legend=ttk.Frame(overview);legend.pack(fill='x',padx=6,pady=(1,6))
        from panel import RED,YELLOW,GREEN
        self.legend_labels=[]
        for text,color in [('Respecto al año anterior: ',MUTED),('▼ <90%',RED),('− 90% a <100%',YELLOW),('= 100% a 110%',GREEN),('▲ >110%',BLUE),('— Sin comparación','#888888')]:
            label=ttk.Label(legend,text=text,foreground=color,font=('Segoe UI',10,'bold'));label.pack(side='left',padx=(0,13));self.legend_labels.append(label)
        # Wrap actions responsively without overlaying the content or reserving a
        # second navigation strip. The page selector above is the sole route.
        shortcut_state=[None]
        def layout_shortcuts(event=None):
            if not actions.winfo_exists():return
            width=tools.winfo_width()
            if width<100:return
            sizes=[button.winfo_reqwidth()+3 for button in action_buttons]
            rows=[];row=[];used=0
            for i,size in enumerate(sizes):
                if row and used+size>width-15:
                    rows.append(row);row=[];used=0
                row.append(i);used+=size
            if row:rows.append(row)
            plan=tuple(tuple(row) for row in rows)
            if shortcut_state[0]==plan:return
            shortcut_state[0]=plan
            for r,row in enumerate(rows):
                for col,i in enumerate(row):action_buttons[i].grid_configure(row=r,column=col)
        tools.bind('<Configure>',layout_shortcuts,add='+');tools.after_idle(layout_shortcuts)
        body=ttk.Frame(overview);body.pack(fill='both',expand=True)
        self.dashboard_scroll=tk.Canvas(body,bg=BG,highlightthickness=0);bar=ttk.Scrollbar(body,orient='vertical',command=self.dashboard_scroll.yview);bar.pack(side='right',fill='y');self.dashboard_scroll.pack(side='left',fill='both',expand=True);self.dashboard_scroll.configure(yscrollcommand=bar.set)
        board=ttk.Frame(self.dashboard_scroll);board_id=self.dashboard_scroll.create_window((0,0),window=board,anchor='nw')
        from ancla_visual import DashboardAnchor
        self.dashboard_anchor=DashboardAnchor(self.dashboard_scroll,board)
        bar.configure(command=lambda *args:(self.deactivate_rank_scroll(),self.dashboard_anchor.forget(),self.dashboard_scroll.yview(*args)))
        self.dashboard_scroll.bind('<Configure>',lambda e:self.dashboard_scroll.itemconfigure(board_id,width=e.width))
        for col in range(3):board.columnconfigure(col,weight=1,uniform='dashboard-columns')
        cards=ttk.Frame(board);cards.grid(row=0,column=0,columnspan=3,sticky='ew',padx=6,pady=(0,6));self.cards={};self.comparison_canvases={};self.card_widgets={};self.summary_context={}
        from grafico_scroll import FilterContextLabel
        self.share_remainder=tk.StringVar(value='Importe restante: —');self.cards['price']=tk.StringVar(value='—')
        for idx,key in enumerate(('sales','units','price' if self.excel_comercial else 'share','coverage')):
            card=tk.Frame(cards,bg='white',highlightbackground='#dce3ec',highlightthickness=1)
            card.grid(row=0,column=idx,sticky='nsew',padx=(0,10 if idx<3 else 0));cards.columnconfigure(idx,weight=1,uniform='resumen')
            self.card_widgets[key]=card;tk.Frame(card,bg=BLUE,height=3).pack(fill='x')
            self.cards[key]=tk.StringVar(value='—')
            canvas=tk.Canvas(card,bg='white',height=166,highlightthickness=0);canvas.pack(fill='both',expand=True)
            self.comparison_canvases[key]=canvas;canvas.bind('<Configure>',lambda e,key=key:self.draw_comparison_card(key))
            badge=FilterContextLabel(card,lambda key=key,canvas=canvas:self.summary_context[key].pack(fill='x',before=canvas),lambda key=key:self.summary_context[key].pack_forget())
            self.summary_context[key]=badge
        def fit_cards(event):
            columns=2 if event.width<1000 else 4
            if getattr(self,'_summary_columns',None)==columns:return
            self._summary_columns=columns
            for col in range(4):cards.columnconfigure(col,weight=1 if col<columns else 0,uniform='resumen' if col<columns else '')
            for idx,card in enumerate(self.card_widgets.values()):card.grid_configure(row=idx//columns,column=idx%columns,padx=(0,10 if idx%columns<columns-1 else 0),pady=(0,6 if columns==2 else 0))
        cards.bind('<Configure>',fit_cards)
        from detalles import bind_card,kpi_details
        for key,card in self.card_widgets.items():
            bind_card(card,lambda key=key:self.kpi_popup(key),on_configure=self.configure_participation if key=='share' else None)
            bind_hover_badge=self.summary_context[key]
            from detalles import bind_hover
            bind_hover(bind_hover_badge,lambda key=key:self.summary_context[key]._detail)
        self.panel_note=tk.StringVar();note=ttk.Label(board,textvariable=self.panel_note,foreground=MUTED,font=('Segoe UI',10),wraplength=1100);note.grid(row=1,column=0,columnspan=3,sticky='ew',padx=6,pady=(0,5));note.bind('<Configure>',lambda e:note.configure(wraplength=max(250,self.dashboard_scroll.winfo_width()-25)))
        from detalles import bind_hover
        bind_hover(note,lambda:kpi_details(getattr(self,'kpis',{}),'price')[1]+('' if self.excel_comercial else '\n\n'+kpi_details(getattr(self,'kpis',{}),'income')[1]))
        self.live_reset=tk.Button(body,text='Limpiar',command=self.filter_sidebar.clear,bg='#f2ca5d',fg='#322400',activebackground='#ffde83',activeforeground='#322400',relief='flat',bd=0,padx=12,pady=6,font=('Segoe UI',10,'bold'),cursor='hand2')
        from grafico_scroll import ScrollRank
        stores=ScrollRank(board,'x',height=157,interactive=False);stores.frame.grid(row=2,column=0,columnspan=3,sticky='ew',padx=6,pady=(0,8))
        self.stores_canvas=stores.canvas;self.rank_scrollers['tienda']=stores
        self.store_view=tk.StringVar(value='Participación · Soles')
        modes=tuple(f'{kind} · {metric}' for kind in ('Participación','Variación') for metric in ('Soles','Unidades','Precio promedio'))
        self.store_view_box=ttk.Combobox(stores.header,textvariable=self.store_view,values=modes,state='readonly',width=31)
        self.store_view_box.pack(side='right',padx=10,pady=5)
        self.store_view_box.bind('<<ComboboxSelected>>',lambda e:self.store_metric_changed())
        from keyboard_nav import bind_metric_selector
        bind_metric_selector(self.store_view_box,stores.canvas)
        trend_card=tk.Frame(board,bg='white');trend_card.grid(row=4,column=0,columnspan=2,sticky='nsew',padx=6,pady=(0,8))
        self.canvas=tk.Canvas(trend_card,bg='white',height=315,highlightthickness=0);self.canvas.pack(fill='both',expand=True)
        self.trend_context=FilterContextLabel(trend_card,lambda:self.trend_context.pack(fill='x',before=self.canvas),lambda:self.trend_context.pack_forget())
        self.create_graph_switch(self.canvas,'tendencia')
        from escala_visual import install_scale
        self.curve_scale=install_scale(self.canvas,self.curve_grain,self.refresh_curve)
        trend_metric=self.chart_switches['tendencia']
        trend_scale=next(w for w in self.curve_scale.winfo_children() if isinstance(w,ttk.Combobox))
        bind_metric_selector(trend_metric,self.canvas)
        bind_metric_selector(trend_scale,self.canvas)
        trend_metric.bind('<Down>',lambda e:(trend_scale.focus_set(),'break')[-1])
        trend_scale.bind('<Up>',lambda e:(trend_metric.focus_set(),'break')[-1])

        self.rank_canvases={}
        for key,title,row,col in [('linea','Ventas por línea',3,0),('modelo','Modelos',3,1),('color','Colores',3,2),('talla','Tallas vendidas',4,2)]:
            scroll=ScrollRank(board,'y',height=270);scroll.frame.grid(row=row,column=col,sticky='nsew',padx=6,pady=(0,8))
            self.rank_scrollers[key]=scroll;c=scroll.canvas;self.rank_canvases[key]=(c,title)
            self.create_graph_switch(scroll.header,key,fixed=True)
            bind_metric_selector(self.chart_switches[key],c)
            c.bind('<Configure>',lambda e:self.request_dashboard_draw())
        def scroll_dashboard(event):
            self.deactivate_rank_scroll();self.dashboard_anchor.forget()
            n=-1 if getattr(event,'num',None)==4 else 1 if getattr(event,'num',None)==5 else -int(getattr(event,'delta',0)/120)
            self.dashboard_scroll.yview_scroll(n,'units')
            return 'break'
        for rank in self.rank_scrollers.values():
            rank.outer_scroll=scroll_dashboard
            if rank.interactive:rank.on_activate=self.activate_rank_scroll
        internal={w for rank in self.rank_scrollers.values() if rank.interactive for w in (rank.frame,rank.header,rank.title,rank.context,rank.canvas,rank.scroll)}
        def bind_dashboard_scroll(widget):
            if widget not in internal and widget.winfo_class() not in ('TCombobox','TEntry','Entry','Text','TScrollbar'):
                widget.bind('<MouseWheel>',scroll_dashboard,add='+')
                widget.bind('<Button-4>',scroll_dashboard,add='+');widget.bind('<Button-5>',scroll_dashboard,add='+')
            for child in widget.winfo_children():bind_dashboard_scroll(child)
        bind_dashboard_scroll(overview)
        self.canvas.bind('<Configure>',lambda e:self.request_dashboard_draw());self.stores_canvas.bind('<Configure>',lambda e:self.request_dashboard_draw())
        detailtools=ttk.Frame(detail,padding=(5,4));detailtools.pack(fill='x')
        ttk.Label(detailtools,text='Desglose').pack(side='left');self.detail_grain=tk.StringVar(value='Día')
        detail_scale=ttk.Combobox(detailtools,textvariable=self.detail_grain,values=['Día','Semana','Mes','Trimestre','Año'],state='readonly',width=10);detail_scale.pack(side='left',padx=6);detail_scale.bind('<<ComboboxSelected>>',lambda e:self.refresh_detail_table())
        self.detail_summary=tk.StringVar();ttk.Label(detailtools,textvariable=self.detail_summary,font=('Segoe UI',9),wraplength=900).pack(side='left')
        ttk.Button(detailtools,text='Exportar detalle para Excel',style='Compact.TButton',command=self.export).pack(side='right')
        detailbody=ttk.Frame(detail);detailbody.pack(fill='both',expand=True)
        self.grid=ttk.Treeview(detailbody,columns=('periodo','unidades','soles','cobertura','estado','importar'),show='headings',height=6)
        for col,label,width in [('periodo','Periodo',155),('unidades','Unidades',85),('soles','Ventas netas (S/)',130),('cobertura','Cobertura',220),('estado','Estado',225),('importar','Reporte manual',120)]:self.grid.heading(col,text=label);self.grid.column(col,width=width,anchor='w' if col in ('periodo','cobertura','estado','importar') else 'e')
        if self.excel_comercial:self.grid.configure(displaycolumns=('periodo','unidades','soles','cobertura','estado'))
        ttk.Style().configure('Upload.TButton',padding=(4,0),font=('Segoe UI',9))
        self.grid.pack(side='left',fill='both',expand=True);scroll=ttk.Scrollbar(detailbody,orient='vertical',command=self.grid.yview);scroll.pack(side='right',fill='y');self.import_buttons={}
        def sync_scroll(a,b):scroll.set(a,b);self.request_import_buttons()
        self.grid.configure(yscrollcommand=sync_scroll);self.grid.bind('<Configure>',lambda e:self.request_import_buttons());self.grid.bind('<MouseWheel>',lambda e:self.request_import_buttons(),add='+')
        bind_hover(self.grid,self.period_hover)
        self.grid.bind('<Map>',lambda e:self.request_import_buttons());pages.bind('<<NotebookTabChanged>>',lambda e:self.request_import_buttons())
        ranktools=ttk.Frame(ranking,padding=7);ranktools.pack(fill='x');ttk.Label(ranktools,text='Listado').pack(side='left')
        self.ranking_groups={'Tiendas':'tienda','Líneas':'linea','Modelos':'modelo','Colores':'color','Tallas':'talla','Familias / estilos':'familia'};self.ranking_group=tk.StringVar(value='Tiendas')
        group=ttk.Combobox(ranktools,textvariable=self.ranking_group,values=list(self.ranking_groups),state='readonly',width=22);group.pack(side='left',padx=7);group.bind('<<ComboboxSelected>>',lambda e:self.update_ranking_table())
        ttk.Label(ranktools,text='Métrica').pack(side='left',padx=(10,4));self.table_metric=tk.StringVar(value='Ventas (S/)')
        table_metric=ttk.Combobox(ranktools,textvariable=self.table_metric,values=['Ventas (S/)','Unidades'],state='readonly',width=14);table_metric.pack(side='left');table_metric.bind('<<ComboboxSelected>>',lambda e:self.update_ranking_table())
        ttk.Button(ranktools,text='Exportar ranking',command=self.export_ranking).pack(side='right')
        self.rank_tree=ttk.Treeview(ranking,columns=('nombre','actual','base','indice','variacion','parte','calidad'),show='headings')
        self.rank_sort=None
        for col,title,width in [('nombre','Tienda',220),('actual','Ventas S/',130),('base','Año anterior S/',135),('indice','Respecto base',115),('variacion','Variación',105),('parte','Participación',110),('calidad','Clasificación',155)]:
            self.rank_tree.heading(col,text=title,command=lambda col=col:self.sort_ranking_table(col))
            self.rank_tree.column(col,width=width,anchor='w' if col in ('nombre','calidad') else 'e')
        rankbar=ttk.Scrollbar(ranking,orient='vertical',command=self.rank_tree.yview);rankbar.pack(side='right',fill='y');self.rank_tree.pack(fill='both',expand=True);self.rank_tree.configure(yscrollcommand=rankbar.set)
        from panel import index_color
        for n,index in [('rojo',.8),('amarillo',.95),('verde',1.05),('azul',1.2),('neutral',None)]:self.rank_tree.tag_configure(n,foreground=index_color(index))

    def status_description(self):
        return '\n'.join(x for x in (self.status.get(),self.progress_text.get() if getattr(self,'updating',False) else '') if x)

    def open_status_details(self):
        if not self.status_description():return
        window=getattr(self,'status_window',None)
        if window is not None and window.winfo_exists():window.lift();return
        window=tk.Toplevel(self.root);self.status_window=window
        window.title('Estado de la actualización');window.transient(self.root)
        ttk.Label(window,textvariable=self.status,wraplength=520,padding=12).pack(fill='x')
        if getattr(self,'updating',False):
            ttk.Label(window,textvariable=self.progress_text,padding=(12,0,12,8)).pack(anchor='w')
            ttk.Button(window,text='Ver en vivo',command=self.open_live_view).pack(side='left',padx=12,pady=(0,10))
        def close():
            if not getattr(self,'updating',False):self.status.set('')
            window.destroy()
        ttk.Button(window,text='Cerrar',command=close).pack(side='right',padx=12,pady=(0,10))
        window.protocol('WM_DELETE_WINDOW',close)

    def sync_progress(self,*_):
        self.queue_status_layout()

    def queue_status_layout(self,*_):
        if self._status_job is None:self._status_job=self.progress_frame.after_idle(self.layout_status)

    def _status_gap(self,row,left,right):
        if not row.winfo_ismapped():return None
        top=row.winfo_rooty()
        if abs(left.winfo_rooty()-right.winfo_rooty())>=max(1,min(left.winfo_height(),right.winfo_height())):
            # Una fila ya estaba partida por el ancho: usa el hueco anterior al grupo derecho.
            x=row.winfo_rootx()+7;y=right.winfo_rooty();h=right.winfo_height()
        else:
            x=left.winfo_rootx()+left.winfo_width()+9;y=top;h=row.winfo_height()
        width=right.winfo_rootx()-x-8
        return x-self.frame.winfo_rootx(),y-self.frame.winfo_rooty(),width,h

    def layout_status(self):
        self._status_job=None
        active=bool(getattr(self,'updating',False))
        status=self.status.get().strip()
        if not active and not status:
            self.progress_frame.place_forget()
            self._status_layout=None
            return
        from tkinter.font import Font
        slot=self.status_slot
        # Primero usa el encabezado marcado. Si no cabe, usa el hueco de la fila de fechas.
        candidates=[spot for row in self.status_rows if (spot:=self._status_gap(*row))]
        large=next((spot for spot in candidates if spot[2]>=365 and spot[3]>=29),None)
        if large is None and not active:
            large=next((spot for spot in candidates if spot[2]>=185 and spot[3]>=22),None)
        compact=large is None
        if compact:
            x=slot.winfo_rootx()-self.frame.winfo_rootx()
            y=slot.master.winfo_rooty()-self.frame.winfo_rooty()
            geometry=(x,y,max(1,slot.winfo_width()-4),slot.master.winfo_height())
        else:geometry=large
        x,y,width,height=geometry
        state=(geometry,compact,active)
        if self._status_layout!=state:
            self._status_layout=state
            self.progress_frame.place(x=x,y=y,width=width,height=height,bordermode="ignore")
            self.progress_frame.lift()
            for w in (self.status_details_button,self.dismiss_progress,self.live_progress_button,self.status_label,self.progress_indicator):
                w.place_forget()
            if compact:
                self.status_details_button.place(relx=.5,rely=.5,anchor='center')
            elif active:
                button=self.live_progress_button
                bw=button.winfo_reqwidth()
                button.place(relx=1,rely=.5,anchor='e')
                avail=max(30,width-bw-10)
                self.status_label.place(x=0,y=0,width=avail,height=max(15,height//2))
                self.progress_indicator.place(x=0,rely=1,anchor='sw',width=avail,height=max(13,height//2))
                self.progress_label.place(x=0,rely=.5,anchor='w',relwidth=.69)
                self.progress_bar.place(relx=1,rely=.5,anchor='e',relwidth=.28,height=7)
            else:
                self.dismiss_progress.place(relx=1,rely=.5,anchor='e')
                avail=max(30,width-self.dismiss_progress.winfo_reqwidth()-8)
                self.status_label.place(x=0,rely=.5,anchor='w',width=avail)
        if not compact:
            label_width=width-(self.live_progress_button.winfo_reqwidth()+10 if active else self.dismiss_progress.winfo_reqwidth()+8)
            f=Font(root=self.root,font=self.status_label.cget('font'))
            line=' '.join(status.split()) or 'Actualizando…'
            if f.measure(line)>label_width-3:
                l,r=0,len(line)
                while l<r:
                    m=(l+r+1)//2
                    if f.measure(line[:m]+'…')<=label_width-3:l=m
                    else:r=m-1
                line=line[:l].rstrip()+'…'
            if self.status_preview.get()!=line:self.status_preview.set(line)

    def is_custom_comparison(self):
        return hasattr(self,'comparison_mode') and self.comparison_mode.get()=='Comparación personalizada'

    def refresh_base_year_choices(self):
        if not hasattr(self,'base_year_box'):return
        try:
            a=date.fromisoformat(self.start.get());b=date.fromisoformat(self.end.get())
        except ValueError:return
        self.base_year_labels={('Contra '+str(a.year-i) if a.year==b.year else f'Contra hace {i} año'+('s' if i!=1 else '')):i for i in range(1,6) if a.year>i}
        values=list(self.base_year_labels)
        if not values:return
        self.base_year_box.configure(values=values,state='disabled' if self.is_custom_comparison() else 'readonly')
        self.base_year_choice.set('Personalizada' if self.is_custom_comparison() else next((k for k,v in self.base_year_labels.items() if v==self.historical_offset),values[0]))

    def change_historical_base(self,event=None):
        if self.is_custom_comparison():return
        self.historical_offset=self.base_year_labels.get(self.base_year_choice.get(),1)
        self.base_year_box.after_idle(self.base_year_box.selection_clear)
        self.sync_base_dates();self.refresh()

    def active_history_offset(self):
        return 1 if self.is_custom_comparison() else getattr(self,'historical_offset',1)

    def historical_base_label(self):
        offset=self.active_history_offset()
        try:
            a=date.fromisoformat(self.start.get());b=date.fromisoformat(self.end.get())
            if a.year==b.year:return str(a.year-offset)
        except ValueError:pass
        return 'hace '+str(offset)+' año'+('s' if offset!=1 else '')

    def toggle_advanced_periods(self):
        self.remember_filter_view()
        self.advanced_periods=bool(self.personalized_enabled.get())
        self.range_menu.entryconfigure(0,state='disabled' if self.advanced_periods else 'normal')
        if self.advanced_periods:
            self.sync_base_dates()
            self.comparison_mode.set('Comparación personalizada');self.refresh_base_year_choices()
            self.base_year_box.pack_forget()
            self.base_period_box.pack(side='left',before=self.consult_button)
            self.refresh()
        else:
            self.base_period_box.pack_forget()
            self.base_year_box.pack(side='left',before=self.consult_button,padx=(7,0))
            self.comparison_mode.set('Año anterior');self.sync_base_dates();self.refresh_base_year_choices()
            self.refresh()

    def comparison_ranges(self):
        from comparar_periodos import validate_periods
        return validate_periods(dict(inicio=self.start.get().strip(),fin=self.end.get().strip(),base_inicio=self.base_start.get().strip(),base_fin=self.base_end.get().strip()))

    def sync_base_dates(self):
        if not hasattr(self,'comparison_mode') or self.is_custom_comparison():return
        import calendar
        self.syncing_base=True
        try:
            for source,target in [(self.start,self.base_start),(self.end,self.base_end)]:
                try:
                    d=date.fromisoformat(source.get());target.set(d.replace(year=d.year-self.active_history_offset(),day=min(d.day,calendar.monthrange(d.year-self.active_history_offset(),d.month)[1])).isoformat())
                except ValueError:pass
        finally:self.syncing_base=False

    def base_edited(self,*_):
        if not self.syncing_base:self.comparison_mode.set('Comparación personalizada');self.refresh_base_year_choices()

    def paint_progress(self,event=None):
        bar=self.progress_bar
        palette=getattr(self,'active_palette',{'line':LINE,'accent':BLUE})
        width=bar.winfo_width();height=bar.winfo_height()
        fill=min(width,max(1,round(width*self.progress_value/100))) if self.progress_value>0 else 0
        bar.configure(background=palette['line'])
        bar.itemconfigure(self.progress_fill,fill=palette['accent'],state='normal' if fill else 'hidden')
        bar.coords(self.progress_fill,0,0,fill,height)

    def set_progress(self,value,label):
        self.progress_value=max(0.0,min(100.0,float(value)))
        self.progress_text.set(label)
        self.paint_progress()

    def refresh_progress(self,finished=False,interrupted=False):
        if not hasattr(self,'progress_bar'):return
        from progreso import progress_values
        value,label=progress_values(getattr(self,'update_summary',None),finished,interrupted)
        self.set_progress(value,label)

    def configure_participation(self):
        from tkinter import simpledialog
        from modulos_rtmoda import validate_percentage,set_percentage
        from app import activate_module
        if self.excel_comercial:return
        if self.connection_busy():
            messagebox.showinfo('Tu ingreso','Termina la operación en curso antes de cambiar la participación.',parent=self.root)
            return
        initial=f'{self.module.porcentaje:g}'
        while True:
            value=simpledialog.askstring('Configurar participación',
                f'{self.module.nombre}\n\nPorcentaje de las ventas netas que te corresponde (0 a 100).\nAcepta para guardar solo esta marca.',initialvalue=initial,parent=self.root)
            if value is None:return
            try:percentage=validate_percentage(value)
            except ValueError as error:
                messagebox.showerror('Participación',str(error),parent=self.root);initial=value;continue
            break
        if percentage==self.module.porcentaje:return
        if self.connection_busy():
            messagebox.showinfo('Tu ingreso','Hay una operación en curso. Intenta de nuevo cuando termine.',parent=self.root)
            return
        try:module=set_percentage(self.module.id,percentage)
        except (OSError,ValueError) as error:
            messagebox.showerror('Participación',f'No se guardó el cambio.\n{error}',parent=self.root);return
        self.module=module;activate_module(module)
        try:
            if not self.refresh():
                messagebox.showinfo('Participación','Porcentaje guardado. Pulsa Consultar para actualizar el panel.',parent=self.root)
        except Exception as error:
            messagebox.showerror('Participación',f'Porcentaje guardado. No se pudo actualizar la vista.\n{error}',parent=self.root)
        finally:
            for window in list(getattr(self,'model_windows',[])):
                if window.win.winfo_exists():window.invalidate_data()

    def kpi_popup(self,key):
        from detalles import kpi_details
        title,text=kpi_details(getattr(self,'kpis',{}),key)
        filters=' · '.join(k+': '+(' + '.join(v.get()) if isinstance(v.get(),(tuple,list)) else v.get()) for k,v in self.filters.items() if v.get()!='Todas') or 'Todos los productos y tiendas'
        extra=('\nBase: '+self.base_start.get()+' al '+self.base_end.get()) if self.is_custom_comparison() else ''
        return title,text+'\n\nPeriodo: '+self.start.get()+' al '+self.end.get()+extra+'\nFiltros: '+filters

    def period_hover(self):
        item=self.grid.identify_row(self.grid.winfo_pointery()-self.grid.winfo_rooty())
        items=self.grid.get_children()
        if item not in items:return ''
        row=getattr(self,'detail_results',self.results)[items.index(item)]
        money=lambda n:'—' if n is None else f'S/ {n:,.2f}'
        return row['periodo']+'\nFechas: '+(row.get('fechas_actuales') or 'Sin archivo disponible')+'\nVentas: '+money(row['soles'])+'\nUnidades: '+('—' if row['unidades'] is None else f"{row['unidades']:,.0f}")+'\nVentas base: '+money(row['base_soles'])+'\nUnidades base: '+('—' if row.get('base_unidades') is None else f"{row['base_unidades']:,.0f}")+('\nPrecio promedio con IGV actual: ' if self.price_with_igv else '\nPrecio promedio actual: ')+money(row.get('precio_medio'))+('\nPrecio promedio con IGV base: ' if self.price_with_igv else '\nPrecio promedio base: ')+money(row.get('precio_base'))+'\nCobertura: '+row['cobertura']+'\nFechas base: '+(row.get('fechas_base') or 'Sin datos')+'\nCobertura base: '+(row.get('base_cobertura') or 'Consultar periodo base')

    def apply_theme(self,save=True):
        global NAVY,BLUE,INK,MUTED,BG,LINE,BASE,BAR_SECONDARY
        import panel
        from temas import PALETTES,save_theme,palette_for,save_vision
        from app import ROOT
        name=self.theme_choice.get();vision=self.vision_choice.get() if hasattr(self,'vision_choice') else 'Estándar';palette=palette_for(name,vision);old=getattr(self,'active_palette',PALETTES['Claro'])
        self.active_palette=palette;self.root._rt_palette=palette;BASE=palette['base'];BAR_SECONDARY=palette['bar_secondary']
        NAVY=palette['navy'];BLUE=palette['accent'];INK=palette['ink'];MUTED=palette['muted'];BG=palette['bg'];LINE=palette['line']
        panel.NAVY=NAVY;panel.BLUE=BLUE;panel.INK=INK;panel.MUTED=MUTED;panel.RING=LINE
        panel.RED=palette['red'];panel.YELLOW=palette['yellow'];panel.GREEN=palette['green']
        for label,color in zip(self.legend_labels,[MUTED,panel.RED,panel.YELLOW,panel.GREEN,BLUE]):label.configure(foreground=color)
        style=ttk.Style(self.root)
        style.configure('Horizontal.TProgressbar',background=palette['accent'],troughcolor=palette['line'],bordercolor=palette['line'])
        for kind in ('TFrame','TLabel','TLabelframe','TCheckbutton','TRadiobutton'):style.configure(kind,background=BG,foreground=INK)
        style.configure('TLabel',font=('Segoe UI',10));style.configure('Compact.TButton',font=('Segoe UI',10),padding=(7,4));style.configure('Chart.TButton',font=('Segoe UI',10),padding=(5,3));style.configure('Treeview',rowheight=29,font=('Segoe UI',10));style.configure('Title.TLabel',foreground=NAVY);style.configure('TLabelframe.Label',background=BG,foreground=INK)
        for kind in ('TButton','Compact.TButton','Chart.TButton','Upload.TButton','FilterMulti.TButton','UpperAction.TButton'):
            style.configure(kind,background=palette['card'],foreground=INK,bordercolor=LINE)
            style.map(kind,background=[('active',palette['selected'])],foreground=[('disabled',MUTED)])
        for kind in ('TEntry','TCombobox','TSpinbox'):
            style.configure(kind,fieldbackground=palette['card'],foreground=INK,background=BG,insertcolor=INK,arrowcolor=INK)
            style.map(kind,fieldbackground=[('readonly',palette['card']),('disabled',BG)],foreground=[('readonly',INK),('disabled',MUTED)])
        for orient in ('Vertical','Horizontal'):
            barstyle='Rank.'+orient+'.TScrollbar'
            style.configure(barstyle,background=palette['line'],troughcolor=palette['card'],bordercolor=palette['card'],lightcolor=palette['line'],darkcolor=palette['line'],arrowcolor=palette['muted'],arrowsize=12)
            style.map(barstyle,background=[('active',palette['muted'])])
        style.configure('TNotebook',background=BG,bordercolor=LINE);style.configure('TNotebook.Tab',background=BG,foreground=MUTED)
        style.map('TNotebook.Tab',background=[('selected',palette['card'])],foreground=[('selected',INK)])
        style.configure('Treeview',background=palette['card'],fieldbackground=palette['card'],foreground=INK,bordercolor=LINE)
        style.map('Treeview',background=[('selected',palette['selected'])],foreground=[('selected',INK)])
        # Clam inherits a light active background unless it is mapped explicitly.
        style.configure('Treeview.Heading',background=BG,foreground=INK,
                        bordercolor=LINE,lightcolor=LINE,darkcolor=LINE)
        style.map('Treeview.Heading',
                  background=[('pressed',palette['selected']),('active',palette['card'])],
                  foreground=[('pressed',INK),('active',INK)])
        def recolor(widget):
            if isinstance(widget,tk.Canvas):widget.configure(background=BG if widget is self.dashboard_scroll else palette['card'])
            elif isinstance(widget,tk.Toplevel):widget.configure(background=BG)
            elif isinstance(widget,tk.Frame):widget.configure(background=BLUE if widget.cget('height')==3 else palette['card'],highlightbackground=LINE)
            elif isinstance(widget,tk.Label):
                fg=widget.cget('foreground');widget.configure(background=palette['card'],foreground=MUTED if fg==old['muted'] else NAVY)
            elif isinstance(widget,tk.Text):widget.configure(background=palette['card'],foreground=INK,insertbackground=INK,selectbackground=palette['selected'])
            for child in widget.winfo_children():recolor(child)
        self.root.configure(background=BG);recolor(self.root);self.paint_progress()
        if hasattr(self,'brand_logo'):self.brand_logo.apply_palette(palette)
        for menu in (self.update_menu,self.update_running_menu,self.range_menu,*self.appearance_menus):
            menu.configure(bg=palette['card'],fg=palette['ink'],activebackground=palette['selected'],activeforeground=palette['ink'],disabledforeground=palette['muted'],selectcolor=palette['accent'],font=('Segoe UI',11))
        style.configure('BrandTitle.TLabel',background=BG,foreground=NAVY)
        for kind in ('Section.TButton','Compact.TMenubutton'):
            style.configure(kind,background=palette['card'],foreground=INK,bordercolor=LINE,padding=(7,4),arrowcolor=INK)
            style.map(kind,background=[('selected',palette['selected']),('active',palette['selected'])],foreground=[('selected',NAVY),('active',INK)])
        action_ink='#111827' if name=='Oscuro' else '#ffffff'
        for button in (self.consult_button,self.update_button,self.update_options):
            button.configure(bg=palette['accent'],fg=action_ink,activebackground=palette['accent'],activeforeground=action_ink,
                             highlightbackground=BG,highlightcolor=INK)
        for tag,index in [('rojo',.8),('amarillo',.95),('verde',1.05),('azul',1.2),('neutral',None)]:self.rank_tree.tag_configure(tag,foreground=panel.index_color(index))
        self.update_rankings_view()
        for model in list(getattr(self,'model_windows',[])):
            if model.win.winfo_exists():model.redraw()
        yearly=getattr(self,'year_comparison',None)
        if yearly is not None and yearly.winfo_exists() and hasattr(yearly,'refresh_appearance'):yearly.refresh_appearance()
        self.draw()
        detail=getattr(self.root,'_rt_detail_window',None)
        if detail is not None and detail.window.winfo_exists():detail.apply_palette(palette)
        if save:
            save_theme(ROOT,name)
            if hasattr(self,'vision_choice'):save_vision(ROOT,vision)

    def create_graph_switch(self,parent,key,fixed=False):
        from grafico_scroll import METRICS
        var=tk.StringVar(value=self.chart_metrics[key]);self.chart_vars[key]=var
        box=ttk.Combobox(parent,textvariable=var,values=METRICS,state='readonly',width=21)
        if fixed:box.pack(side='right',padx=(4,9),pady=5)
        else:box.place(relx=1,x=-10,y=6,anchor='ne')
        box.bind('<<ComboboxSelected>>',lambda e:self.toggle_chart_metric(key));self.chart_switches[key]=box

    def toggle_chart_metric(self,key):
        self.chart_metrics[key]=self.chart_vars[key].get()
        if key=='tendencia':self.draw_trend()
        elif key in self.rank_canvases:
            canvas,title=self.rank_canvases[key];self.draw_bars(canvas,title,self.chart_rows(key),key)

    def store_metric_changed(self):
        metric=self.store_view.get().split(' · ',1)[1]
        self.chart_metrics['tienda']={'Soles':'Ventas (S/)','Unidades':'Unidades','Precio promedio':'Precio promedio (S/)'}[metric]
        self.deactivate_rank_scroll();self.draw_stores()

    def activate_rank_scroll(self,card):
        old=self._active_rank
        if old is card:return
        if old is not None:old.set_active(False)
        self._active_rank=card;card.set_active(True)

    def deactivate_rank_scroll(self):
        old=getattr(self,'_active_rank',None)
        if old is not None:
            self._active_rank=None;old.set_active(False)

    def refresh(self):
        from lectura_temporal import read_pass
        with read_pass(self.db):
            value=self._refresh_visual()
        if value:
            revision=(self.db.total_changes,self.db.execute('PRAGMA data_version').fetchone()[0])
            previous=getattr(self,'_model_data_revision',revision);self._model_data_revision=revision
            if revision!=previous:
                for model in list(getattr(self,'model_windows',[])):
                    if model.win.winfo_exists():model.invalidate_data()
        return value

    def _refresh_visual(self):
        custom=self.is_custom_comparison()
        if custom:
            try:ranges=self.comparison_ranges()
            except (ValueError,TypeError) as e:messagebox.showerror('Revisar periodos',str(e),parent=self.root);return
        # Base refresh requests a paint before the new KPI and rankings exist.
        self._refreshing_base_visual=True
        try:
            if not super().refresh():return
        finally:self._refreshing_base_visual=False
        self.refresh_detail_table()
        self.custom_panel=None
        if custom:
            from comparacion_panel import integrated_data
            from app import ROOT
            self.custom_panel=integrated_data(self.db,ROOT,ranges,self.grain.get(),{k:v.get() for k,v in self.filters.items()})
            self.results=self.custom_panel['results']
        known=[r for r in getattr(self,'results',[]) if r['soles'] is not None]
        sales=sum(r['soles'] for r in known);units=sum(r['unidades'] for r in known)
        covered=sum(int(r['cobertura'].split('/')[0]) for r in known)
        self.cards['sales'].set(f'S/ {sales:,.2f}' if known else 'Sin datos');self.cards['units'].set(f'{units:,.0f}' if known else '—')
        self.cards['coverage'].set(f'{covered} '+('día' if covered==1 else 'días') if known else '—')
        from calidad import sales_kpis
        self.kpis=self.custom_panel['kpis'] if custom else sales_kpis(self.db,self.results,self.grain.get(),{key:var.get() for key,var in self.filters.items()},self.report_months())
        self.history_snapshot=None
        if not custom and self.active_history_offset()>1:
            from comparacion_historica import historical_snapshot,apply_historical_kpis
            from curva_anual import rows_with_history
            offset=self.active_history_offset();scope={key:var.get() for key,var in self.filters.items()};a=self.start.get();b=self.end.get();months=self.report_months()
            self.history_snapshot=historical_snapshot(self.db,self.results,a,b,self.grain.get(),scope,months,offset)
            self.kpis=apply_historical_kpis(self.kpis,self.history_snapshot,offset);self.kpis['base_label']=self.historical_base_label()
            self.results=list(rows_with_history(self.db,self.results,a,b,self.grain.get(),scope,months,offset))
        from modo_precio import apply_kpis,apply_series
        self.kpis=apply_kpis(self.kpis,self.price_mode,self.price_with_igv);self.results=apply_series(self.results,self.price_mode,self.price_with_igv)
        k=self.kpis
        self.cards['price'].set(f"S/ {k['precio_medio']:,.2f}" if k['precio_medio'] is not None else '-')
        fmt=lambda v:'No disponible' if v is None else f'{v:,.2f}'
        if custom:
            self.cards['sales'].set('Sin datos' if k['ventas'] is None else f"S/ {k['ventas']:,.2f}");self.cards['units'].set('—' if k['unidades'] is None else f"{k['unidades']:,.0f}");self.cards['coverage'].set(f"{k['dias']}/{k['dias_solicitados']} días")
        if not self.excel_comercial:self.cards['share'].set('-' if k['participacion_importe'] is None else f"S/ {k['participacion_importe']:,.2f}")
        self.share_remainder.set('Importe restante: '+('—' if k['resto_importe'] is None else f"S/ {k['resto_importe']:,.2f}"))
        pct=lambda v:'No disponible' if v is None else f'{v:+.2%}'
        self.kpi_rows=[
            ('Ventas netas (S/)',fmt(k['ventas']),'Suma de los importes reportados por Oechsle en las versiones vigentes. Incluye ajustes negativos; el archivo no especifica el tratamiento del IGV.'),
            ('Unidades netas',fmt(k['unidades']),'Unidades reportadas por Oechsle; se conservan devoluciones y ajustes.'),
            (f'Te corresponde: {self.module.porcentaje:g}% (S/)',fmt(k['participacion_importe']),'Ventas del periodo y filtros × participación, redondeadas una vez a céntimos. No es utilidad ni liquidación final; no descuenta costos ni otros ajustes.'),
            ('Importe restante (S/)',fmt(k['resto_importe']),'Diferencia entre las ventas del periodo y la participación configurada. Ambos importes suman exactamente las ventas reportadas.'),
            ('Ventas del periodo base (S/)',fmt(k['ventas_base']),'Ventas del periodo base seleccionado; consulta sus fechas y cobertura.'),
            ('Unidades del periodo base',fmt(k['unidades_base']),'Unidades del periodo base seleccionado.'),
            ('Ventas respecto al periodo base',pct(k['indice_ventas']),'Actual / base × 100. El 100% significa igualar el periodo base; 120% equivale a +20% de variación.'),
            ('Unidades respecto al periodo base',pct(k['indice_unidades']),'Actual / base × 100. Sin porcentaje cuando la base no es positiva o las fechas no son comparables.'),
            self.price_kpi_row(),
            (f'Tu ingreso por unidad · {self.module.porcentaje:g}% (S/)',fmt(k['participacion_por_unidad']),'Participación total / unidades netas. No equivale a utilidad.' if self.price_mode=='neto' else 'participación del precio ponderado con la misma base sin ceros. No equivale a utilidad.'),
            ('Variación de ventas',pct(k['crecimiento_ventas']),k['motivo_base']),
            ('Variación de unidades',pct(k['crecimiento_unidades']),'Compara los mismos reportes y fechas base identificadas; base positiva requerida.'),
            ('SKU con movimiento',str(k['sku']) if k['sku'] is not None else 'No disponible','SKU distintos con unidades o importes no nulos en los datos seleccionados.'),
            ('Tiendas con movimiento',str(k['tiendas']) if k['tiendas'] is not None else 'No disponible','Tiendas distintas con unidades o importes no nulos.'),
            ('Cobertura',f"{k['dias']}/{k['dias_solicitados']} días",'Completa' if k['cobertura_completa'] else 'Periodo parcial: no equivale al total de la semana, mes o trimestre.'),
            ('Detalle diario',f"{k['dias_diarios']}/{k['dias_solicitados']} días",f"Resúmenes mensuales en uso: {k['resumenes_mensuales']}. Meses con diferencias pendientes de conciliación: {k['meses_por_conciliar']}. Los resúmenes no se suman a sus días."),
            ('Conciliación con Oechsle',f"{k['conciliados']}/{k['reportes']} reportes",'Reportes confrontados con los cuatro totales del portal. Una importación manual sin controles queda pendiente.'),
            ('Margen, rotación y reposición','Pendientes','Requieren costos confiables e inventarios fechados. No se calculan con costos cero o simbólicos.'),
        ]
        if self.excel_comercial:
            self.kpi_rows=[row for row in self.kpi_rows if not any(x in row[0] for x in ('Te corresponde','restante','Tu ingreso','Oechsle'))]
            self.kpi_rows[:2]=[('Ventas netas (S/)',fmt(k['ventas']),'Importes del Excel comercial compatible, netos de notas de crédito.'),('Unidades netas',fmt(k['unidades']),'Unidades vendidas netas de devoluciones, según el Excel comercial.')]
        self.kpi_details.delete(*self.kpi_details.get_children())
        if custom:
            self.kpi_rows.extend([('Periodo base',ranges['base_inicio']+' al '+ranges['base_fin'],k['motivo_base']),('Venta por día disponible · comparar',fmt(k['venta_por_dia']),'Ventas / días con datos del periodo a comparar.'),('Venta por día disponible · base',fmt(k['base_venta_por_dia']),'Ventas / días con datos del periodo base.')])
        for row in self.kpi_rows:self.kpi_details.insert('','end',values=row)
        if not getattr(self,'updating',False):self.status.set('')
        price='—' if k['precio_medio'] is None else f"S/ {k['precio_medio']:,.2f}"
        share_price='—' if k['participacion_por_unidad'] is None else f"S/ {k['participacion_por_unidad']:,.2f}"
        months=self.report_months();scope=(self.selection_caption.get()+' · ') if months else ''
        self.panel_note.set(scope+('Comparación sobre los mismos días disponibles. ' if k['base_comparable'] else 'Comparación no disponible: '+k['motivo_base']+'. ')+f"Cobertura {k['dias']}/{k['dias_solicitados']} días · {k['sku'] or 0} SKU · {k['tiendas'] or 0} tiendas.")
        if k['dias']<k['dias_solicitados']:
            self.panel_note.set(self.panel_note.get()+' · Cobertura incompleta: faltan días de venta verificados; no equivale a cero ventas.')
        if k['resumenes_mensuales']:
            self.panel_note.set(self.panel_note.get()+f" · Resumen mensual disponible; detalle diario {k['dias_diarios']}/{k['dias_solicitados']}."+(' Hay diferencias entre el resumen y los días: se conserva el consolidado, por conciliar.' if k['meses_por_conciliar'] else ''))
        if custom:
            extra='' if self.excel_comercial else f' Tu ingreso por unidad (participación): {share_price}.'
            self.panel_note.set(self.custom_panel['note']+f' Venta por día: {fmt(k["venta_por_dia"])}; base: {fmt(k["base_venta_por_dia"])}. Venta por unidad: {price}.'+extra)
        if self.price_with_igv:self.panel_note.set(self.panel_note.get()+' · Precio promedio con IGV (simulado).')
        self.legend_labels[0].configure(text='Respecto al periodo base: ' if custom else 'Respecto a '+self.historical_base_label()+': ')
        self.legend_labels[-1].configure(text='Gris oscuro: actual / claro: base' if custom else '- Sin comparación')
        self.filter_sidebar.update_caption()
        self.refresh_rankings()
        self.refresh_curve(draw=False)
        self.request_import_buttons()
        self.draw()
        return True

    def refresh_detail_table(self):
        if not hasattr(self,'detail_grain'):return
        from app import aggregate,iso
        from calidad import sales_kpis
        try:
            a=iso(self.start.get());b=iso(self.end.get())
            filters={k:v.get() for k,v in self.filters.items()};months=self.report_months();grain=self.detail_grain.get()
            rows=aggregate(self.db,a,b,grain,filters,months);k=sales_kpis(self.db,rows,grain,filters,months)
            if self.is_custom_comparison():
                from comparacion_panel import integrated_data
                from app import ROOT
                panel=integrated_data(self.db,ROOT,self.comparison_ranges(),grain,filters,rank_keys=())
                labels={r['inicio']:r['periodo'] for r in rows}
                rows=[dict(r,periodo=labels.get(r['inicio'],'Solo base: '+str(r.get('base_inicio') or ''))) for r in panel['results']]
                k=panel['kpis']
            elif self.active_history_offset()>1:
                from curva_anual import rows_with_history
                rows=list(rows_with_history(self.db,rows,a,b,grain,filters,months,self.active_history_offset()))

        except (ValueError,TypeError):return
        from modo_precio import apply_series
        self._detail_original=rows
        rows=apply_series(rows,self.price_mode,self.price_with_igv)
        from ancla_visual import capture_tree,restore_tree
        detail_anchor=capture_tree(self.grid)
        self.detail_results=rows;self.grid.delete(*self.grid.get_children())
        for r in rows:self.grid.insert('','end',values=(r['periodo'],'—' if r['unidades'] is None else f"{r['unidades']:,.0f}",'—' if r['soles'] is None else f"{r['soles']:,.2f}",r['cobertura']))
        money=lambda v:'—' if v is None else f'S/ {v:,.2f}'
        extra='' if self.excel_comercial else f" · Tu participación: {money(k['participacion_importe'])}"
        self.detail_summary.set(f"Detalle: {money(k['ventas'])}{extra} · Cobertura {k['dias']}/{k['dias_solicitados']} días")
        self.update_period_states();restore_tree(self.grid,detail_anchor);self.request_import_buttons()

    def refresh_rankings(self):
        from modo_precio import apply_rankings
        from filtros import chart_scopes
        filters={key:var.get() for key,var in self.filters.items()}
        self.chart_context={}
        scopes=chart_scopes(filters,('tienda','linea','modelo','color','talla'))
        if self.is_custom_comparison() and getattr(self,'custom_panel',None):
            from comparacion_panel import integrated_data
            from app import ROOT
            ranges=self.comparison_ranges()
            self.rankings=apply_rankings(self.custom_panel['rankings'],self.price_mode,self.price_with_igv)
            for scope,keys in scopes:
                data=integrated_data(self.db,ROOT,ranges,self.grain.get(),scope,rank_keys=keys)
                self.chart_context.update(apply_rankings({key:data['rankings'].get(key,[]) for key in keys},self.price_mode,self.price_with_igv))
            self.update_ranking_table();return
        ids=set()
        from app import selected_reports
        for r in getattr(self,'results',[]):
            reps,_=selected_reports(self.db,r['inicio'],r['fin'],self.grain.get(),self.report_months());ids.update(v['id'] for v in reps)
        from panel import ranking_rows
        comparison=self.kpis['base_comparable']
        if getattr(self,'history_snapshot',None) is not None:
            from comparacion_historica import historical_snapshot,merge_historical
            self.rankings=apply_rankings(merge_historical(ranking_rows(self.db,ids,filters,False),self.history_snapshot,comparison),self.price_mode,self.price_with_igv)
            for scope,keys in scopes:
                hist=historical_snapshot(self.db,self.results,self.start.get(),self.end.get(),self.grain.get(),scope,self.report_months(),self.active_history_offset(),only=keys,include_totals=False) if comparison else {'ranks':{}}
                ctx=merge_historical(ranking_rows(self.db,ids,scope,False,only=keys),hist,comparison)
                self.chart_context.update(apply_rankings(ctx,self.price_mode,self.price_with_igv))
            self.update_ranking_table();return
        self.rankings=apply_rankings(ranking_rows(self.db,ids,filters,comparison),self.price_mode,self.price_with_igv)
        for scope,keys in scopes:
            self.chart_context.update(apply_rankings(ranking_rows(self.db,ids,scope,comparison,only=keys),self.price_mode,self.price_with_igv))
        self.update_ranking_table()

    def update_period_states(self):
        if not hasattr(self,'grid'):return
        from estados import display_states
        rows=getattr(self,'detail_results',getattr(self,'results',[]))
        for item,status in zip(self.grid.get_children(),display_states(self.db,rows)):self.grid.set(item,'estado',status)

    def sorted_ranking(self,key,for_table=False):
        from panel import ordered_rows
        metric=self.table_metric.get() if for_table else self.chart_metrics[key]
        return ordered_rows(getattr(self,'rankings',{}).get(key,[]),metric=='Unidades')

    def update_rankings_view(self):
        self.update_ranking_table();self.draw()

    def refresh_curve(self,draw=True):
        from escala_visual import curve_rows,resolve_grain
        from app import ROOT
        try:
            start=self.start.get().strip();end=self.end.get().strip()
            scope={k:v.get() for k,v in self.filters.items()}
            choice=self.curve_grain.get();scale=resolve_grain(start,end,choice)
            if self.is_custom_comparison():
                from comparacion_panel import integrated_data
                self.trend_results=integrated_data(self.db,ROOT,self.comparison_ranges(),scale,scope,rank_keys=())['results']
            else:
                self.trend_results=curve_rows(self.db,start,end,choice,scope,self.report_months(),annual_history=not self.excel_comercial)
                if self.active_history_offset()>1:
                    from curva_anual import rows_with_history
                    self.trend_results=list(rows_with_history(self.db,self.trend_results,start,end,scale,scope,self.report_months(),self.active_history_offset()))
            from modo_precio import apply_series
            self.trend_results=apply_series(self.trend_results,self.price_mode,self.price_with_igv)
            self.curve_caption='Automático · '+scale if choice=='Automático' else scale
        except (ValueError,TypeError) as error:
            if draw:messagebox.showerror('Revisar escala del gráfico',str(error),parent=self.root)
            return
        if draw:self.draw_trend()

    def active_card_context(self,dimension=None):
        from filtros import card_filter_context
        return card_filter_context({key:var.get() for key,var in self.filters.items()},dimension)

    def draw_comparison_card(self,key):
        from panel import draw_summary
        canvas=getattr(self,'comparison_canvases',{}).get(key)
        if canvas is not None:draw_summary(canvas,key,getattr(self,'kpis',{}))

    def draw_comparisons(self):
        if hasattr(self,'summary_context'):
            context=self.active_card_context()
            for badge in self.summary_context.values():badge.set_context(context,self.active_palette)
        for key in getattr(self,'comparison_canvases',{}):self.draw_comparison_card(key)

    def draw_variance(self):
        view=getattr(self,'delta_view',None)
        if view is not None and self.pages.select()==str(view.frame):
            view.request_render()

    def chart_filter(self,key,label):
        from filtros import filter_values
        if key=='tienda':self.deactivate_rank_scroll()
        variable=self.filters[key];selected=filter_values(variable.get())
        if self.filter_boxes[key].multiple:
            variable.set([x for x in selected if x!=label] if label in selected else selected+[label])
        else:variable.set('Todas' if selected==[label] else label)
        if label in variable.selected:self._last_chart_selection[key]=label
        elif self._last_chart_selection.get(key)==label:self._last_chart_selection.pop(key,None)
        self.filter_sidebar.changed(key)

    def remember_filter_view(self):
        if hasattr(self,'dashboard_anchor'):self.dashboard_anchor.remember()
        view=getattr(self,'delta_view',None)
        if view is not None and self.pages.select()==str(view.frame):
            view.remember_view()

    def chart_selected(self,key,label):
        from filtros import filter_values
        return label in filter_values(self.filters[key].get())

    def chart_source(self,key):
        return getattr(self,'chart_context',{}).get(key,getattr(self,'rankings',{}).get(key,[]))

    def chart_rows(self,key,limit=None):
        from grafico_scroll import FIELDS
        field=FIELDS[self.chart_metrics[key]]
        return sorted(self.chart_source(key),key=lambda r:(r.get(field) is None,-(r.get(field) or 0),str(r['etiqueta'])))

    def chart_frame(self,canvas,key,row,bounds):
        if self.chart_selected(key,str(row['etiqueta'])):
            from detalles import FILTER_GOLD
            canvas.create_rectangle(*bounds,outline=FILTER_GOLD,width=2,tags=('selection_frame',))

    def show_filter_reset(self,button):
        if any(v.selected for v in self.filters.values()):
            button.place(x=12,rely=1,y=-14,anchor='sw')
            button.lift()
        else:button.place_forget()

    def request_dashboard_draw(self):
        if getattr(self,'_dashboard_draw_job',None) is None:
            self._dashboard_draw_job=self.canvas.after_idle(self._flush_dashboard_draw)

    def _flush_dashboard_draw(self):
        self._dashboard_draw_job=None
        self.draw()

    def draw(self):
        if getattr(self,'_refreshing_base_visual',False):return
        if hasattr(self,'live_reset'):self.show_filter_reset(self.live_reset)
        self.draw_variance()
        if not hasattr(self,'rankings'):return
        self.draw_comparisons();self.draw_stores()
        self.draw_trend()
        for key,(canvas,title) in self.rank_canvases.items():self.draw_bars(canvas,title,self.chart_rows(key),key)

    def draw_stores(self):
        from detalles import bind_bars
        from rendimiento import performance_color
        from grafico_scroll import FIELDS,BASE_FIELDS,SHORT,number
        card=self.rank_scrollers['tienda'];c=card.canvas;c._kb_axis='x';c.delete('all')
        field=FIELDS[self.chart_metrics['tienda']];base=BASE_FIELDS[field]
        variation=self.store_view.get().startswith('Variación');custom=self.is_custom_comparison()
        rows=self.chart_rows('tienda')
        if variation:
            rows=[dict(r,store_value=(r[field]-r[base]) if r.get(field) is not None and r.get(base) is not None and r.get('comparable') and r.get('current_known',True) and r.get('base_known',True) else None) for r in rows]
            from tiendas_grafico import variation_sort_key
            rows.sort(key=variation_sort_key)
        title='Tiendas · '+('Variación · ' if variation else '')+SHORT[self.chart_metrics['tienda']]
        if self.price_with_igv and field=='precio_medio':title+=' con IGV'
        card.theme(self.active_palette,f'{len(rows)} '+('tienda' if len(rows)==1 else 'tiendas'))
        card.context.set_context(self.active_card_context('tienda'),self.active_palette)
        w=max(220,c.winfo_width());h=max(150,c.winfo_height())
        step=(w-12)/max(1,len(rows));content=w
        card.layout([str(r['etiqueta']) for r in rows],self.filters['tienda'].selected,step,content,h,self._last_chart_selection.get('tienda'))
        targets=[]
        bind_bars(c,targets,metric=field,show_performance=True,on_select=lambda label:self.chart_filter('tienda',label),excel_comercial=self.excel_comercial,
                  note_for=(lambda row:'Variación: '+number(row.get('store_value'),field,True)) if variation else None)
        if not rows:
            c.create_text(w/2,h/2,text='Sin datos para los filtros elegidos',fill=MUTED);return
        values=[r.get('store_value') if variation else r.get(field) for r in rows]
        if custom and not variation:values += [r.get(base) for r in rows if r.get('base_known',True)]
        from grafico_scroll import chart_limits
        known=[v for v in values if v is not None];lo,hi=chart_limits(known);span=hi-lo or 1
        top=16;bottom=max(top+20,h-53);y=lambda v:bottom-(v-lo)/span*(bottom-top)
        zero=y(0);c.create_line(6,zero,content-6,zero,fill=LINE)
        for i,r in enumerate(rows):
            x=6+step*(i+.5);name=str(r['etiqueta'])
            targets.append((x-step/2+2,4,x+step/2-2,h-3,r))
            self.chart_frame(c,'tienda',r,(x-step/2+3,3,x+step/2-3,h-3))
            value=r.get('store_value') if variation else r.get(field) if r.get('current_known',True) else None
            color=(self.active_palette['red'] if value<0 else self.active_palette['green'] if value>0 else MUTED) if variation and value is not None else performance_color(r,field)
            if custom and not variation and color=='#888888':color='#707070'
            offset=min(16,step*.22)
            pairs=[(value,color,-offset if custom and not variation else 0)]
            if custom and not variation:pairs.append((r.get(base) if r.get('base_known',True) else None,'#bcbcbc',offset))
            for val,pal,offset in pairs:
                cx=x+offset
                if val is None:
                    c.create_text(cx,zero-10,text='—',fill=MUTED,font=card.small_font);continue
                bw=max(2,min(13,step*.28)) if len(pairs)>1 else max(3,min(35,step*.54))
                yy=y(val);c.create_rectangle(cx-bw/2,min(zero,yy),cx+bw/2,max(zero,yy)+(1 if val==0 else 0),fill=pal,outline='')
                label=number(val,field,variation);font=card.small_font if len(pairs)>1 or step<80 else card.value_font
                available=max(20,step/(2 if len(pairs)>1 else 1)-5)
                if font.measure(label)>available:
                    label=(f'{val/1000:+.1f}k' if variation else f'{val/1000:.1f}k') if abs(val)>=1000 else (f'{val:+.0f}' if variation and val else f'{val:.0f}')
                c.create_text(cx,yy-9 if val>=0 else yy+9,text=label,fill=INK,font=font)
            c.create_text(x,bottom+15,text=name,width=max(22,step-5),anchor='n',fill=MUTED,font=card.small_font)

    def draw_trend(self):
        if hasattr(self,'trend_context'):self.trend_context.set_context(self.active_card_context(),self.active_palette)
        c=self.canvas;c.delete('all');w=max(c.winfo_width(),430);h=max(c.winfo_height(),95);rows=getattr(self,'trend_results',getattr(self,'results',[]))
        custom=getattr(self,'is_custom_comparison',lambda:False)()
        annual=any(r.get('historico_anual') for r in rows)
        prior_year=annual or self.kpis['base_anio_anterior']
        base_name=self.historical_base_label() if not custom else 'Periodo base'
        from puntos import install_points,point_text
        from rendimiento import performance_color,performance,comparison_text
        legend_y=78 if w<700 else 48
        colors={'accent':BLUE,'ink':INK,'card':c.cget('background')};points=[];install_points(c,points,colors,top=max(70,legend_y+14))
        units=self.chart_metrics['tendencia']=='Unidades';actual='unidades' if units else 'soles';base='base_unidades' if units else 'base_soles'
        price=self.chart_metrics['tendencia']=='Precio promedio (S/)'
        if price:actual='precio_medio';base='precio_base'
        c.create_text(16,16,text='Evolución · periodo elegido y '+base_name+' · '+(('promedio con IGV S/ por unidad' if self.price_with_igv else 'promedio S/ por unidad') if price else ('unidades' if units else 'S/')),anchor='nw',width=max(210,w-145),fill=NAVY,font=('Segoe UI',11,'bold'))
        c.create_line(18,legend_y,42,legend_y,fill=BLUE,width=3);c.create_text(48,legend_y,text='● Periodo elegido',anchor='w',fill=MUTED,font=('Segoe UI',9))
        c.create_line(180,legend_y,204,legend_y,fill=BASE,width=2,dash=(4,3));c.create_text(210,legend_y,text='◆ '+base_name,anchor='w',fill=MUTED,font=('Segoe UI',9))
        if any(r.get('zero_status')=='provisional' for r in rows):
            c.create_text(16,legend_y+15,text='○ Sin registro verificado (provisional)',anchor='w',fill=MUTED,font=('Segoe UI',8))
        curves=([(base,BASE)] if (annual or self.kpis['base_comparable'] or custom) else [])+[(actual,BLUE)]
        known=[r[field] for r in rows for field,_ in curves if r.get(field) is not None]
        if not known:c.create_text(w/2,h/2,text='Añade reportes diarios para ver la evolución',fill=MUTED,font=('Segoe UI',10));return
        from grafico_scroll import chart_limits,tick_label
        lo,hi=chart_limits(known,price=price);span=hi-lo or 1;left=68;right=w-22;top=legend_y+26;bottom=max(top+20,h-30)
        y=lambda v:bottom-(v-lo)/span*(bottom-top)
        tick_count=4 if bottom-top>=100 else 2
        for i in range(tick_count+1):
            value=lo+span*i/tick_count
            c.create_line(left,y(value),right,y(value),fill=LINE);c.create_text(left-7,y(value),text=tick_label(value,span,price),anchor='e',fill=MUTED,font=('Segoe UI',9))
        for field,color in curves:
            previous=None
            for i,r in enumerate(rows):
                x=left+(right-left)*(i/(len(rows)-1) if len(rows)>1 else .5);value=r.get(field)
                if value is None:previous=None;continue
                yy=y(value)
                provisional=field==actual and r.get('zero_status')=='provisional'
                if previous:c.create_line(previous[0],previous[1],x,yy,fill=color,width=3 if field==actual else 2,dash=(3,5) if provisional or previous[2] or field==base else ())
                if field==base:c.create_polygon(x,yy-4,x+4,yy,x,yy+4,x-4,yy,fill=color,outline='')
                else:
                    comparison=dict(total=r.get('soles'),base=r.get('base_soles'),unidades=r.get('unidades'),base_unidades=r.get('base_unidades'),precio_medio=r.get('precio_medio'),precio_base=r.get('precio_base'),comparable=self.kpis['base_comparable'] and not annual)
                    metric='precio_medio' if price else ('unidades' if units else 'total')
                    c.create_oval(x-4,yy-4,x+4,yy+4,fill=colors['card'] if provisional else performance_color(comparison,metric),outline=MUTED if provisional else '',width=2 if provisional else 1)
                previous=(x,yy,provisional)
                detail=point_text(r,field,units,price,prior_year)
                if field==base:detail=base_name+'\n'+detail.split('\n',1)[1]
                if field==actual and not annual:detail+='\n'+comparison_text(performance(comparison,metric))
                if (custom or annual) and field==base:detail=detail.rsplit('Cobertura:',1)[0]+'Cobertura: '+r.get('base_cobertura','Sin datos')
                points.append({'x':x,'y':yy,'text':detail})
        for i,r in enumerate(rows):
            if len(rows)<9 or i%max(1,len(rows)//6)==0:
                x=left+(right-left)*(i/(len(rows)-1) if len(rows)>1 else .5);c.create_text(x,h-13,text=r['periodo'],fill=MUTED,font=('Segoe UI',9))

    def draw_bars(self,c,title,rows,key):
        from detalles import bind_bars
        from rendimiento import performance_color
        from grafico_scroll import FIELDS,BASE_FIELDS,SHORT,number
        card=self.rank_scrollers[key];c._kb_axis='y';c.delete('all')
        field=FIELDS[self.chart_metrics[key]];base=BASE_FIELDS[field];custom=self.is_custom_comparison()
        group={'linea':'l\u00edneas','modelo':'modelos','color':'colores','talla':'tallas'}.get(key,title)
        caption=f'{len(rows)} {group} \u00b7 '+SHORT[self.chart_metrics[key]]
        if self.price_with_igv and field=='precio_medio':caption+=' con IGV'
        card.theme(self.active_palette,caption)
        card.context.set_context(self.active_card_context(key),self.active_palette)
        w=max(c.winfo_width(),180);h=max(c.winfo_height(),1);step=max(36,card.value_font.metrics('linespace')+16) if not custom else 49
        card.layout([str(r['etiqueta']) for r in rows],self.filters[key].selected,step,len(rows)*step+12,w,self._last_chart_selection.get(key))
        targets=[];bind_bars(c,targets,metric=field,show_growth=True,on_select=lambda label:self.chart_filter(key,label),excel_comercial=self.excel_comercial)
        if not rows:
            c.create_text(w/2,max(24,h/2),text='Sin datos para los filtros elegidos',fill=MUTED,font=card.label_font);return
        vals=[r.get(field) for r in rows if r.get(field) is not None]
        if custom:vals += [r.get(base) for r in rows if r.get(base) is not None]
        lo=min([0]+vals);hi=max([0]+vals);span=hi-lo or 1
        labels=[str(r['etiqueta']) for r in rows]
        value_width=max([card.value_font.measure(number(v,field)) for v in vals]+[45])+14
        left=max(55,min(int(w*.42),max(card.label_font.measure(x) for x in labels)+23))
        right=max(left+12,w-value_width-8);pos=lambda v:left+(right-left)*(v-lo)/span
        for i,r in enumerate(rows):
            y=6+i*step;mid=y+step/2;label=labels[i];text=label
            targets.append((8,y+2,w-5,y+step-2,r));self.chart_frame(c,key,r,(5,y+2,w-5,y+step-2))
            while text and card.label_font.measure(text)>left-18:text=text[:-1]
            if text!=label:
                while text and card.label_font.measure(text+'…')>left-18:text=text[:-1]
                text+='…'
            c.create_text(10,mid,text=text,anchor='w',fill=INK,font=card.label_font)
            color=performance_color(r,field)
            if custom and color=='#888888':color='#707070'
            pairs=[(r.get(field) if r.get('current_known',True) else None,color,-8 if custom else 0)]
            if custom:pairs.append((r.get(base) if r.get('base_known',True) else None,'#bcbcbc',9))
            for v,color,dy in pairs:
                yy=mid+dy
                if v is not None:c.create_rectangle(pos(0),yy-(5 if custom else 7),pos(v),yy+(5 if custom else 7),fill=color,outline='')
                c.create_text(w-10,yy,text=number(v,field),anchor='e',fill=INK,font=card.small_font if custom else card.value_font)

    def sort_ranking_table(self,column):
        old=self.rank_sort
        desc=not old[1] if old is not None and old[0]==column else column not in ('nombre','calidad')
        self.rank_sort=(column,desc)
        self.update_ranking_table()
        self.rank_tree.yview_moveto(0)

    def update_ranking_table(self):
        if not hasattr(self,'rank_tree'):return
        from panel import row_comparison
        key=self.ranking_groups[self.ranking_group.get()];units=self.table_metric.get()=='Unidades'
        rows=self.sorted_ranking(key,for_table=True)
        headers={'nombre':self.ranking_group.get(),'actual':'Unidades' if units else 'Ventas S/',
                 'base':('Año anterior' if self.kpis['base_anio_anterior'] else 'Periodo base')+(' (u)' if units else ' S/'),
                 'indice':'Respecto base','variacion':'Variación','parte':'Participación','calidad':'Clasificación'}
        column,desc=self.rank_sort or ('actual',True)
        for col,label in headers.items():
            self.rank_tree.heading(col,text=label+((' ▼' if desc else ' ▲') if col==column else ''))
        total=sum(r['unidades' if units else 'total'] for r in rows)
        items=[]
        for row in rows:
            current,base,index=row_comparison(row,units);share=current/total if total>0 else None
            quality=('Por revisar' if row['pendientes'] else 'Catálogo revisado') if key in ('modelo','color','talla') else ('Reporte Oechsle' if key=='tienda' else 'Ficha / clasificación')
            from grafico_scroll import number
            num=lambda value:number(value,'unidades' if units else 'total')
            values=(row['etiqueta'],num(current),num(base),'—' if index is None else f'{index*100:.2f} %','—' if index is None else f'{(index-1)*100:+.2f} %','—' if share is None else f'{share*100:.2f} %',quality)
            tag='neutral' if index is None else ('rojo' if round(index*100,2)<90 else 'amarillo' if round(index*100,2)<100 else 'verde' if round(index*100,2)<=110 else 'azul')
            raw=(row['etiqueta'],current,base,None if index is None else index*100,None if index is None else (index-1)*100,None if share is None else share*100,quality)
            items.append((raw,values,tag))
        def word(value):
            from unicodedata import normalize,combining
            return ''.join(c for c in normalize('NFD',str(value).casefold()) if not combining(c))
        idx=tuple(headers).index(column)
        def sort_key(item):
            value=item[0][idx]
            return word(value) if column in ('nombre','calidad') else value
        items.sort(key=lambda item:word(item[0][0]))
        known=[item for item in items if item[0][idx] is not None]
        missing=[item for item in items if item[0][idx] is None]
        known.sort(key=sort_key,reverse=desc)
        from ancla_visual import capture_tree,restore_tree
        anchor=capture_tree(self.rank_tree)
        self.rank_tree.delete(*self.rank_tree.get_children())
        self.rank_table_rows=[]
        for raw,values,tag in known+missing:
            self.rank_tree.insert('','end',values=values,tags=(tag,))
            self.rank_table_rows.append(raw)
        restore_tree(self.rank_tree,anchor)

    def export_ranking(self):
        from tkinter import filedialog
        import csv
        target=filedialog.asksaveasfilename(defaultextension='.csv',initialfile='ranking_ByotSales.csv')
        if not target:return
        with open(target,'w',encoding='utf-8-sig',newline='') as f:
            writer=csv.writer(f);writer.writerow(['Desde',self.start.get(),'Hasta',self.end.get()]);writer.writerow(['Grupo',self.ranking_group.get(),'Métrica',self.table_metric.get()]);writer.writerow(['Base',self.historical_base_label() if not self.is_custom_comparison() else self.base_start.get()+' al '+self.base_end.get()])
            months=self.report_months();writer.writerow(['Meses incluidos',', '.join(f'{y}-{m:02d}' for y,m in sorted(months)) if months else 'Todos dentro del rango'])
            writer.writerow(['Nombre','Actual','Base','Respecto_base_%','Variación_%','Participación_%','Clasificación'])
            safe=lambda v:"'"+v if isinstance(v,str) and (v.lstrip().startswith(('=','+','-','@')) or v.startswith(('\t','\r','\n'))) else v
            writer.writerows(tuple(safe(v) for v in row) for row in self.rank_table_rows)

    def request_import_buttons(self):
        if getattr(self,'_import_buttons_job',None) is None:
            self._import_buttons_job=self.grid.after_idle(self._flush_import_buttons)

    def _flush_import_buttons(self):
        self._import_buttons_job=None
        if self.grid.winfo_ismapped():self.place_import_buttons()

    def place_import_buttons(self):
        if self.excel_comercial or not hasattr(self,'import_buttons'):return
        for button in self.import_buttons.values():button.destroy()
        self.import_buttons={}
        rows=getattr(self,'detail_results',getattr(self,'results',[]))
        for index,iid in enumerate(self.grid.get_children()):
            box=self.grid.bbox(iid,'importar')
            if not box or index>=len(rows):continue
            row=rows[index]
            if not row.get('inicio'):continue
            x,y,w,h=box
            button=ttk.Button(self.grid,text='Subir ZIP' if row['inicio']==row['fin'] else 'Subir un día',style='Upload.TButton',command=lambda row=dict(row):self.open_daily_import(row))
            button.place(x=x+3,y=y+1,width=max(25,w-6),height=max(20,h-2));self.import_buttons[iid]=button

    def open_daily_import(self,row):
        from pathlib import Path
        from tkinter import filedialog
        from app import ROOT,import_report,iso
        from archivos import store_daily_zip,write_manual_period
        window=tk.Toplevel(self.root);window.title('Subir ZIP del reporte diario');window.transient(self.root)
        body=ttk.Frame(window,padding=18);body.pack(fill='both',expand=True)
        ttk.Label(body,text='Subir reporte de un día',font=('Segoe UI',14,'bold')).pack(anchor='w',pady=(0,10))
        ttk.Label(body,text='Comprueba que el ZIP corresponda a un único día. La fecha del nombre del archivo es la descarga, no la fecha de venta.',wraplength=620).pack(anchor='w')
        dates=ttk.Frame(body);dates.pack(fill='x',pady=12)
        fixed=row['inicio']==row['fin'];day=tk.StringVar(value=row['inicio'] if fixed else '');base=tk.StringVar(value='')
        ttk.Label(dates,text='Día de venta (AAAA-MM-DD)').grid(row=0,column=0,sticky='w')
        ttk.Entry(dates,textvariable=day,width=18,state='readonly' if fixed else 'normal').grid(row=1,column=0,sticky='w',padx=(0,18))
        ttk.Label(dates,text='Fecha del periodo base (opcional)').grid(row=0,column=1,sticky='w')
        ttk.Entry(dates,textvariable=base,width=18).grid(row=1,column=1,sticky='w')
        def previous_year():
            try:
                current=date.fromisoformat(day.get())
                try:value=current.replace(year=current.year-1)
                except ValueError:value=current.replace(year=current.year-1,day=28)
                base.set(value.isoformat())
            except ValueError:messagebox.showerror('Fecha','Indica primero un día válido.',parent=window)
        ttk.Button(dates,text='Mismo día del año anterior',command=previous_year).grid(row=1,column=2,padx=10)
        ttk.Label(body,text='Indica la fecha base solo si coincide con la seleccionada en Oechsle. Si no la sabes, déjala vacía.',wraplength=620,foreground=MUTED).pack(anchor='w')
        file=tk.StringVar();file_row=ttk.Frame(body);file_row.pack(fill='x',pady=12)
        ttk.Entry(file_row,textvariable=file,state='readonly',width=62).pack(side='left',fill='x',expand=True)
        def choose():
            selected=filedialog.askopenfilename(parent=window,title='Seleccionar ZIP de Oechsle',filetypes=[('Reporte ZIP','*.zip')],initialdir=str(Path.home()/'Downloads'))
            if selected:file.set(selected)
        ttk.Button(file_row,text='Elegir ZIP…',command=choose).pack(side='left',padx=(8,0))
        ttk.Label(body,text='El original se conservará en «reportes crudos». La conciliación con los totales del portal quedará pendiente hasta volver a comprobarlo.',wraplength=620,foreground=MUTED).pack(anchor='w')
        def upload():
            try:
                selected=iso(day.get().strip());base_day=iso(base.get().strip()) if base.get().strip() else ''
                if not row['inicio']<=selected<=row['fin']:raise ValueError('El día debe estar dentro del periodo de esta fila.')
                if date.fromisoformat(selected)>=date.today():raise ValueError('Selecciona un día terminado, hasta ayer.')
                if not file.get():raise ValueError('Elige primero el archivo ZIP.')
                saved=store_daily_zip(ROOT,file.get(),selected,base_day)
                result=import_report(self.db,saved,selected,selected,base_day,base_day)
                write_manual_period(saved,selected,base_day)
                from estados import set_state
                set_state(self.db,selected,selected,'Guardado · carga manual')
                self.refresh();window.destroy()
                current=self.db.execute('SELECT conciliado FROM reports WHERE activo=1 AND inicio=? AND fin=?',(selected,selected)).fetchone()
                text=('Reporte del '+selected+' importado. ' if result else 'El ZIP del '+selected+' ya estaba guardado; no se duplicó. ')
                text+=('La conciliación con Oechsle está pendiente.' if current and not current['conciliado'] else 'Se conserva la versión validada.')
                self.status.set(text);messagebox.showinfo('ZIP guardado',text,parent=self.root)
            except Exception as e:messagebox.showerror('Revisar ZIP',str(e),parent=window)
        ttk.Button(body,text='Importar ZIP de este día',command=upload).pack(anchor='e',pady=(14,0))

    def toggle_filters(self):
        self.filter_sidebar.toggle()

    def report_months(self):
        if self.is_custom_comparison():return None
        selection=getattr(self,'month_selection',None)
        if selection and (self.start.get(),self.end.get())==(selection['desde'],selection['hasta']):return selection['meses']
        self.month_selection=None
        if hasattr(self,'selection_caption'):self.selection_caption.set('Rango libre: usa Desde y Hasta')
        return None

    def choose_months(self):
        from periodos import MONTHS,month_bounds
        selection=getattr(self,'month_selection',None)
        window=tk.Toplevel(self.root);window.title('Elegir meses del reporte');window.transient(self.root)
        year=tk.StringVar(value=str(next(iter(selection['meses']))[0] if selection else date.today().year))
        header=ttk.Frame(window,padding=12);header.pack(fill='x')
        ttk.Label(header,text='Año').pack(side='left');ttk.Spinbox(header,from_=2000,to=2100,textvariable=year,width=8).pack(side='left',padx=8)
        choices=[tk.BooleanVar(value=(selection is None or (int(year.get()),m) in selection['meses'])) for m in range(1,13)]
        grid=ttk.Frame(window,padding=12);grid.pack()
        for i,name in enumerate(MONTHS):ttk.Checkbutton(grid,text=name,variable=choices[i]).grid(row=i//3,column=i%3,sticky='w',padx=12,pady=5)
        row=ttk.Frame(window,padding=12);row.pack(fill='x')
        ttk.Button(row,text='Todo el año',command=lambda:[v.set(True) for v in choices]).pack(side='left')
        ttk.Button(row,text='Limpiar',command=lambda:[v.set(False) for v in choices]).pack(side='left',padx=6)
        def apply():
            try:
                chosen={i+1 for i,var in enumerate(choices) if var.get()};y=int(year.get());a,b=month_bounds(y,chosen)
                self.start.set(a);self.end.set(b);self.month_selection={'desde':a,'hasta':b,'meses':{(y,m) for m in chosen}}
                self.selection_caption.set(str(y)+' · '+('Todo el año' if len(chosen)==12 else ', '.join(MONTHS[m-1] for m in sorted(chosen))))
                self.refresh();window.destroy()
            except (ValueError,TypeError) as e:messagebox.showerror('Elegir periodo',str(e),parent=window)
        ttk.Button(row,text='Aplicar',command=apply).pack(side='right')

    def prepare_update_options(self):
        self.update_menu.entryconfigure(0,label=self.selection_caption.get())
        self.update_menu.entryconfigure('Detener actualización',state='normal' if getattr(self,'updating',False) and not getattr(self,'update_cancelled',False) else 'disabled')

    def open_update_options(self):
        arrow=self.update_options
        try:self.update_menu.tk_popup(arrow.winfo_rootx(),arrow.winfo_rooty()+arrow.winfo_height())
        finally:self.update_menu.grab_release()

    def update_action(self):
        if not getattr(self,'updating',False):
            self.update_reports();return
        if getattr(self,'update_cancelled',False):return
        try:
            self.update_running_menu.tk_popup(self.update_button.winfo_rootx(),self.update_button.winfo_rooty()+self.update_button.winfo_height())
        finally:self.update_running_menu.grab_release()

    def stop_current_update(self):
        # A menu left open when a job finishes must not stop a later connection.
        if getattr(self,'updating',False) and not getattr(self,'update_cancelled',False):self.stop_update()

    def update_reports(self,scheduled=False):
        if self.connection_busy():return
        from periodos import plan_update
        today=date.today()
        custom=not scheduled and self.is_custom_comparison()
        mode='Solo días' if scheduled else (self.download_mode.get() if hasattr(self,'download_mode') else ('Meses primero y días después' if getattr(self,'quick_monthly',None) is not None and self.quick_monthly.get() else 'Solo días'))
        try:
            a=(today-timedelta(days=7)).isoformat() if scheduled else self.start.get().strip()
            b=(today-timedelta(days=1)).isoformat() if scheduled else self.end.get().strip()
            if custom:
                from comparacion_panel import combined_plan
                chosen_ranges=self.comparison_ranges();plan,monthly=combined_plan(self.db,chosen_ranges,mode,today,self.recheck_all.get())
            else:plan=plan_update(self.db,a,b,today, None if scheduled else self.report_months(),False if scheduled else self.recheck_all.get())
        except (ValueError,TypeError) as e:messagebox.showerror('Revisar periodo',str(e),parent=self.root);return
        missing=plan['pendientes']
        historic=False
        from resumenes import monthly_plan
        if not custom:monthly=monthly_plan(self.db,plan,today,False if scheduled else self.recheck_all.get()) if mode!='Solo días' else []
        if mode=='Solo meses' and not custom:
            # Un intervalo de un solo día se consulta como día; nunca se etiqueta como mes entero.
            from periodos import month_only_days
            missing=month_only_days(plan['dias'],missing)
            plan['sin_datos']=set(month_only_days(plan['dias'],plan['sin_datos']))
        if not scheduled and not custom and not self.excel_comercial:
            from curva_anual import independent_history,historical_downloads
            from escala_visual import resolve_grain
            offset=self.active_history_offset();historic_request=offset>1
            if historic_request or (independent_history(a,b,today) and date.fromisoformat(a).year==today.year and date.fromisoformat(b)>=today):
                detail='Solo días' if resolve_grain(a,b,self.curve_grain.get()) in ('Día','Semana') else mode
                hist_days,hist_months,hist_unavailable=historical_downloads(self.db,a,b,self.report_months(),detail,today,years=offset)
                historic=bool(hist_days or hist_months)
                missing=sorted(set(missing)|set(hist_days))
                monthly=hist_months+monthly
                plan['sin_datos']|=hist_unavailable
        if not missing and not monthly:
            self.refresh()
            if plan['sin_datos']:
                text=f"Periodo consultado. Oechsle no ofrece datos descargables para {len(plan['sin_datos'])} días; los días con evidencia de cero se muestran como cero verificado. Activa la revisión de todos los días guardados para volver a consultarlos."
                self.status.set(text);messagebox.showwarning('Periodo con días sin datos',text,parent=self.root);return
            self.status.set('Reporte listo · el periodo seleccionado ya está guardado')
            self.set_progress(100,'Reporte listo · sin consultas pendientes')
            messagebox.showinfo('Reporte listo','El nivel de detalle elegido ya está guardado y validado. Activa «Revisar también todos los días guardados» si quieres volver a consultarlo en Oechsle.',parent=self.root);return
        try:access=self.account()
        except Exception as e:
            from renovar_acceso import MissingOechsleAccount
            if isinstance(e,MissingOechsleAccount):self.request_credential_renewal('missing',lambda:self.update_reports(scheduled=scheduled))
            else:self.status.set(str(e))
            return
        # Fija el tamaño elegido por el usuario antes de cambiar mensajes o botones.
        if self.root.state()=='normal':self.root.geometry(self.root.geometry())
        self.open_collector()
        if not self.collector or self.collector.poll() is not None:return
        import json
        from pathlib import Path
        from archivos import raw_reports_folder
        from app import ROOT
        folder=str(raw_reports_folder(ROOT))
        try:
            self.collector.stdin.write(json.dumps({'dias':missing,'periodos':monthly,'verificar':sorted(plan['guardados']&set(missing)),'carpeta':folder,'acceso':access,'comparar_periodos':custom or historic})+'\n');self.collector.stdin.flush()
        except (OSError,BrokenPipeError):self.status.set('No se pudo iniciar la conexión. Vuelve a abrir Oechsle.');return
        self._credential_retry=lambda:self.update_reports(scheduled=scheduled)
        self.update_summary={'esperados':set(missing),'validados':set(),'cambios':set(),'desde':plan['desde'],'hasta':plan['hasta'],'guardados':len(plan['guardados']-set(missing)),'sin_datos':set(plan['sin_datos'])-set(missing)}
        self.update_summary.update(meses_esperados={(r['inicio'],r['fin']) for r in monthly},meses_validados=set(),meses_cambios=set())
        if custom:self.update_summary['comparacion']=chosen_ranges
        elif historic and self.active_history_offset()>1:
            from curva_anual import prior_bounds
            bounds=prior_bounds(a,b,self.active_history_offset())
            if bounds:self.update_summary['comparacion']=dict(inicio=a,fin=b,base_inicio=bounds[0],base_fin=bounds[1])
        self.update_summary['errores']=set();self.refresh_progress()
        from estados import set_state,stop_states
        stop_states(self.db)
        for r in monthly:set_state(self.db,r['inicio'],r['fin'],'Pendiente')
        for day in missing:set_state(self.db,day,day,'Pendiente de verificación' if day in plan['guardados'] else 'Pendiente')
        self.update_cancelled=False
        self.updating=True;self.update_button.configure(state='normal',text='Actualizando…')
        window=getattr(self,'live_window',None)
        if window is not None and window.winfo_exists():self.send_live_view(True)
        self.refresh()
        self.status.set(f'Primero {len(monthly)} resúmenes mensuales; después {len(missing)} días de detalle en segundo plano.' if monthly else f'Actualización automática de {len(missing)} días: acceso, descarga, validación e indicadores.')
        if historic:self.status.set(f'Histórico del año anterior: {len(hist_days)} días y {len(hist_months)} resúmenes pendientes. '+self.status.get())
        self.watch_update()

    def open_live_view(self):
        window=getattr(self,'live_window',None)
        if window is not None and window.winfo_exists():window.lift();return
        if not self.collector or self.collector.poll() is not None:
            messagebox.showinfo('Ver en vivo','Pulsa Actualizar Oechsle para iniciar el proceso. Podrás verlo aquí mientras trabaja.',parent=self.root);return
        window=tk.Toplevel(self.root);self.live_window=window
        window.title('ByotSales · Actualización en vivo')
        ttk.Label(window,textvariable=self.status,wraplength=1000).pack(fill='x',padx=12,pady=10)
        self.live_label=ttk.Label(window,text='Conectando… La vista aparece después de iniciar sesión.');self.live_label.pack(padx=12,pady=10)
        ttk.Button(window,text='Ocultar vista',command=self.close_live_view).pack(pady=(0,10))
        window.protocol('WM_DELETE_WINDOW',self.close_live_view)
        self.send_live_view(True)

    def send_live_view(self,enabled):
        import json
        try:
            collector=getattr(self,'collector',None)
            if collector and collector.poll() is None:
                collector.stdin.write(json.dumps({'vista':enabled})+'\n');collector.stdin.flush()
        except (OSError,ValueError):pass

    def close_live_view(self):
        self.send_live_view(False)
        window=getattr(self,'live_window',None)
        if window is not None and window.winfo_exists():window.destroy()
        self.live_window=None;self.live_photo=None

    def show_live_frame(self,png):
        window=getattr(self,'live_window',None)
        if window is None or not window.winfo_exists():return
        import math
        photo=tk.PhotoImage(data=png)
        scale=max(1,math.ceil(photo.width()/max(600,self.root.winfo_screenwidth()-100)),math.ceil(photo.height()/max(400,self.root.winfo_screenheight()-180)))
        if scale>1:photo=photo.subsample(scale,scale)
        self.live_photo=photo;self.live_label.configure(image=photo,text='')

    def watch_update(self):
        if not self.updating:return
        if self.collector and self.collector.poll() is None:
            self.root.after(3000,self.watch_update)
        else:
            self.updating=False;self.update_running_menu.unpost();self.update_button.configure(state='normal',text='Actualizar Oechsle')
            self.status.set('La conexión se cerró. Las versiones guardadas se conservan; vuelve a actualizar para reintentar.')
            self.finish_update_notice(interrupted=True)

    def finish_update_notice(self,interrupted=False):
        summary=getattr(self,'update_summary',None)
        if summary is None:return
        self.refresh_progress(finished=True,interrupted=interrupted)
        self.update_summary=None
        self.send_live_view(False)
        pending=summary['esperados']-summary['validados']
        monthly_pending=summary.get('meses_esperados',set())-summary.get('meses_validados',set())
        unavailable=summary.get('sin_datos',set())
        from estados import stop_states
        stop_states(self.db);self.update_period_states()
        if interrupted or getattr(self,'update_cancelled',False) or pending or unavailable or monthly_pending:
            text=f"Se validaron {len(summary['validados'])} de {len(summary['esperados'])} días."
            if summary.get('meses_esperados'):text+=f" Resúmenes mensuales listos: {len(summary.get('meses_validados',set()))}/{len(summary['meses_esperados'])}."
            if unavailable:text+=f" Sin datos descargables en Oechsle: {len(unavailable)} días; los días con evidencia de cero se muestran como cero verificado."
            retry=pending-unavailable
            if retry:text+=f" Días pendientes: {len(retry)}. Pulsa Actualizar Oechsle para reintentarlos."
            elif unavailable:text+=' Puedes volver a consultar esos días activando la revisión de todos los días guardados.'
            elif monthly_pending:text+=' Hay resúmenes mensuales pendientes; los datos diarios guardados se conservan.'
            else:text+=' La actualización se interrumpió; vuelve a comprobarla.'
            self.status.set(text)
            messagebox.showwarning('Actualización pendiente',text,parent=self.root)
            return
        through=date.fromisoformat(summary['hasta']).strftime('%d/%m/%Y')
        since=date.fromisoformat(summary.get('desde') or min(summary['esperados'],default=summary['hasta'])).strftime('%d/%m/%Y')
        text=f'Datos y gráficos del {since} al {through} actualizados.\nDías verificados en esta actualización: {len(summary["validados"])}.'
        if summary.get('comparacion'):
            r=summary['comparacion'];text=f"Periodo a comparar: {r['inicio']} al {r['fin']}.\nPeriodo base: {r['base_inicio']} al {r['base_fin']}.\nConsultas diarias verificadas: {len(summary['validados'])}."
        if summary.get('guardados'):text+=f'\nOtros días ya guardados: {summary["guardados"]}.'
        if summary.get('ceros_verificados'):text+=f'\nDías sin ventas confirmados: {len(summary["ceros_verificados"])}.'
        if summary.get('meses_esperados'):text+=f"\nResúmenes mensuales validados: {len(summary.get('meses_validados',set()))}."
        text+=f'\nDías con cambios incorporados: {len(summary["cambios"])}. Resúmenes con cambios: {len(summary.get("meses_cambios",set()))}.' if summary['cambios'] or summary.get('meses_cambios') else '\nTodo ya estaba actualizado; no hubo cambios.'
        self.status.set('Reporte listo · actualizado hasta el '+through)
        messagebox.showinfo('Reporte listo',text,parent=self.root)

    def receive(self,line):
        job=getattr(self,'comparison_job',None)
        if job is not None:return job.receive(line)
        text=super().receive(line)
        if text is None:return
        import json
        try:
            event=json.loads(line);self.status.set(text)
            summary=getattr(self,'update_summary',None)
            result=getattr(self,'last_import_result',None)
            if summary is not None and event.get('estado')=='Error' and event.get('periodo'):
                task=event['periodo'];summary.setdefault('errores',set()).add((task['inicio'],task['fin']))
            if summary is not None and event.get('estado')=='Sin datos' and event.get('periodo',{}).get('tipo')=='Mensual':
                task=event['periodo'];summary.setdefault('meses_sin_datos',set()).add((task['inicio'],task['fin']))
            if summary is not None and event.get('archivo') and not result:
                summary.setdefault('errores',set()).add((event['fecha'],event.get('hasta',event['fecha'])))
            if event.get('fase')=='diaria' and summary and summary.get('meses_esperados') and summary['meses_esperados']==summary.get('meses_validados',set()):self.status.set('Resumen mensual listo · completando el detalle diario en segundo plano. Puedes consultar los gráficos.')
            if summary is not None and event.get('archivo') and result:
                if result.get('mensual'):
                    summary.setdefault('meses_validados',set()).add((result['fecha'],result['hasta']))
                    if result['cambio']:summary.setdefault('meses_cambios',set()).add((result['fecha'],result['hasta']))
                else:
                    summary['validados'].add(result['fecha'])
                    if result['cambio']:summary['cambios'].add(result['fecha'])
            self.update_period_states()
            if summary is not None and event.get('sin_datos') and getattr(self,'last_unavailable_result',None)==event['sin_datos']:
                day=event['sin_datos']
                from dias_cero import verified_zero_days
                if verified_zero_days(self.db,day,day):
                    summary['validados'].add(day)
                    summary.setdefault('ceros_verificados',set()).add(day)
                    summary.setdefault('sin_datos',set()).discard(day)
                else:summary.setdefault('sin_datos',set()).add(day)
            self.refresh_progress()
            if event.get('fin'):
                self.updating=False;self.update_running_menu.unpost();self.update_button.configure(state='normal',text='Actualizar Oechsle')
                self.finish_update_notice()
        except Exception:pass

    def export_kpis(self):
        from tkinter import filedialog
        import csv
        target=filedialog.asksaveasfilename(defaultextension='.csv',initialfile='kpi_ByotSales.csv')
        if target:
            with open(target,'w',encoding='utf-8-sig',newline='') as f:
                writer=csv.writer(f);writer.writerow(['Desde',self.start.get(),'Hasta',self.end.get()])
                months=self.report_months();writer.writerow(['Meses incluidos',', '.join(f'{y}-{m:02d}' for y,m in sorted(months)) if months else 'Todos dentro del rango'])
                writer.writerow(['Indicador','Valor','Definición']);writer.writerows(self.kpi_rows)

    def export_pareto(self):
        from exportar_pareto import export_pareto
        export_pareto(self)

    def export_interactive(self,layout="adaptable"):
        from tkinter import filedialog
        label={'movil':'Móvil','escritorio':'Escritorio','adaptable':'Adaptable'}[layout]
        brand=self.module.nombre
        if self.is_custom_comparison():
            from reporte_comparacion import write_comparison
            from informe_interactivo import html_size_message
            try:self.comparison_ranges()
            except (ValueError,TypeError) as e:messagebox.showerror('Revisar periodos',str(e),parent=self.root);return
            if not self.refresh():return
            target=filedialog.asksaveasfilename(parent=self.root,title='Guardar comparación interactiva',defaultextension='.html',initialfile=f'Comparacion_{brand.split()[0]}_{label}.html',filetypes=[('Documento interactivo','*.html')])
            if target:
                try:write_comparison(target,dict(self.custom_panel,results=self.trend_results,kpis=self.kpis,rankings=self.rankings),{k:v.get() for k,v in self.filters.items()},layout=layout,brand=brand,palette=self.active_palette,source_excel=self.excel_comercial)
                except (OSError,ValueError,TypeError) as e:messagebox.showerror('No se pudo guardar',str(e),parent=self.root);return
                messagebox.showinfo('Reporte interactivo listo','Comparación guardada con ambos periodos, indicadores, curvas y rankings. Funciona sin internet.\n\n'+html_size_message(target),parent=self.root)
            return
        from informe_interactivo import report_data,write_report,html_size_message
        try:
            from escala_visual import curve_rows,resolve_grain
            start=self.start.get().strip();end=self.end.get().strip();scope={k:v.get() for k,v in self.filters.items()}
            from filtros import filter_values
            active_scope={k:v for k,v in scope.items() if filter_values(v)}
            selected_months=self.report_months()
            complete=True
            if active_scope or selected_months:
                complete=messagebox.askyesnocancel('Alcance del HTML','¿Incluir todos los productos, tiendas y meses del intervalo elegido (y sus referencias históricas)?\n\nSí: permite quitar los filtros y explorar todo el intervalo en el HTML.\nNo: incluye únicamente la selección actual, útil si vas a compartir información limitada.\nCancelar: no exporta.',parent=self.root)
                if complete is None:return
            export_scope={} if complete else scope
            export_months=None if complete else selected_months
            data=report_data(self.db,start,end,self.grain.get(),export_scope,export_months,history_years=5)
            data['base_offset']=self.active_history_offset()
            if complete:
                data['filtros_iniciales']=active_scope
                data['meses_iniciales']=sorted(f'{y}-{m:02d}' for y,m in selected_months) if selected_months else []
            data['filas']=curve_rows(self.db,start,end,self.curve_grain.get(),export_scope,export_months)
            if data.get('historico_anual'):
                data['curva']=curve_rows(self.db,start,end,self.curve_grain.get(),export_scope,export_months,annual_history=True)
            from modo_precio import apply_kpis
            data['modo_precio']=self.price_mode;data['precio_con_igv']=self.price_with_igv
            data['kpis']=apply_kpis(data['kpis'],self.price_mode)
            data['escala']=resolve_grain(start,end,self.curve_grain.get())
            from temas import palette_for
            def export_palette(theme):
                result=palette_for(theme,self.vision_choice.get())
                return result
            data.update(brand=brand,source_excel=self.excel_comercial,participacion=self.module.porcentaje,layout=layout,grain_summary=self.grain.get(),
                        detail_grain=self.detail_grain.get(),
                        metric='soles',
                        chart_metrics={k:__import__('grafico_scroll').WEB_FIELDS[v] for k,v in self.chart_metrics.items()},
                        store_mode=self.store_view.get(),theme=self.theme_choice.get(),
                        palettes={'light':export_palette(self.theme_choice.get() if self.theme_choice.get()!='Oscuro' else 'Claro'),'dark':export_palette('Oscuro')})
        except (ValueError,TypeError) as error:messagebox.showerror('Revisar periodo',str(error),parent=self.root);return
        target=filedialog.asksaveasfilename(parent=self.root,title='Guardar reporte interactivo',defaultextension='.html',initialfile=f"Reporte_{brand.split()[0]}_{label}_{data['desde']}_{data['hasta']}.html",filetypes=[('Documento interactivo','*.html')])
        if not target:return
        try:write_report(target,data,layout=layout)
        except (OSError,ValueError) as error:messagebox.showerror('No se pudo guardar',str(error),parent=self.root);return
        messagebox.showinfo('Reporte interactivo listo',html_size_message(target)+'\n\nDocumento guardado. Ábrelo con doble clic en tu navegador. Funciona sin internet y puedes compartir el archivo HTML.\n\nEs una copia del alcance elegido y sus referencias históricas. Si compartes el HTML, compartes todos los datos incluidos, no solo los que se ven con los filtros activos. Para ver ventas nuevas, vuelve a exportarlo.',parent=self.root)
 return VisualApp
