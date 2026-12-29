"""Series mensuales de varios años, sin sumar actual y base del mismo mes."""
import calendar,csv
from datetime import date,timedelta
import tkinter as tk
from tkinter import ttk,messagebox,filedialog

def available_years(db):
    years=set()
    for r in db.execute('SELECT inicio,fin,base_inicio,base_fin FROM reports WHERE activo=1'):
        for value in r:
            if value:years.add(int(value[:4]))
    from dias_cero import historical_zero_days
    first,last=db.execute('SELECT min(fecha),max(fecha) FROM consultas_sin_datos').fetchone()
    evidence_years={int(d[:4]) for d in (first,last) if d}
    bounds=years|evidence_years
    if bounds:
        a,b=historical_zero_days(db,f'{max(1,min(bounds)-1):04d}-01-01',f'{max(bounds):04d}-12-31')
    else:a,b=set(),set()
    years.update(d.year for d in a|b)
    return sorted(years,reverse=True)

def intervals(start,end,year,months=None):
    a=date.fromisoformat(start);b=date.fromisoformat(end)
    if a>b or a.year!=b.year:raise ValueError('Para comparar años, elige un periodo de referencia dentro de un solo año.')
    out=[]
    for month in range(a.month,b.month+1):
        if months is not None and (a.year,month) not in months:continue
        first=a.day if month==a.month else 1
        last=b.day if month==b.month else calendar.monthrange(a.year,month)[1]
        limit=calendar.monthrange(year,month)[1]
        if last==calendar.monthrange(a.year,month)[1]:last=limit
        if first>limit:continue
        out.append((date(year,month,first),date(year,month,min(last,limit))))
    return out

def year_rows(db,year,start,end,filters=None,months=None,use_base=True):
    from app import selected_reports
    from filtros import sql_filters
    rows=[]
    for a,b in intervals(start,end,year,months):
        from dias_cero import historical_zero_days
        from curva_anual import choose,candidates
        reps,covered=selected_reports(db,a.isoformat(),b.isoformat(),'Mes');base=False
        direct,paired=historical_zero_days(db,a.isoformat(),b.isoformat())
        # Prefer direct actual movements. A proven zero may fill a coverage hole,
        # but never replace movements or be added a second time.
        if not reps and use_base:
            pool=[x for x in candidates(db,a.isoformat(),b.isoformat()) if x['source']!='actual']
            chosen,_=choose(pool,a.isoformat(),b.isoformat(),'Mes')
            covered=set().union(*({date.fromisoformat(x['inicio'])+timedelta(days=i)
                                  for i in range((date.fromisoformat(x['fin'])-date.fromisoformat(x['inicio'])).days+1)}
                                  for x in chosen)) if chosen else set()
            reps=[{'id':x['id']} for x in chosen if x['source']=='base']
            base=bool(reps)
        covered|=direct|(paired if use_base else set())
        units=money=0 if covered else None
        if reps:
            args=[r['id'] for r in reps];where='v.report_id IN ('+','.join('?' for _ in args)+')'+sql_filters(filters,args)
            prefix='base_' if base else ''
            values=db.execute('SELECT COALESCE(SUM(v.'+prefix+'unidades),0),COALESCE(SUM(v.'+('base_centimos' if base else 'centimos')+'),0) FROM ventas v LEFT JOIN productos p ON p.sku=v.sku WHERE '+where,args).fetchone()
            units,money=values
        expected=(b-a).days+1
        rows.append(dict(year=year,month=a.month,start=a.isoformat(),end=b.isoformat(),units=units,sales=money/100 if money is not None else None,days=len(covered),expected=expected,source='Base de reportes posteriores' if base else 'Ventas del periodo' if reps else 'Cero verificado' if covered else 'Sin datos',complete=len(covered)==expected))
    return rows

def open_year_comparison(owner):
    previous=getattr(owner,'year_comparison',None)
    if previous is not None and previous.winfo_exists():previous.lift();return
    w=tk.Toplevel(owner.root);owner.year_comparison=w;w.title('Comparar varios años · ByotSales');w.geometry('1160x760');w.minsize(850,600)
    top=ttk.Frame(w,padding=10);top.pack(fill='x')
    ttk.Label(top,text='Años (separados por coma)').pack(side='left');years=available_years(owner.db)
    choice=tk.StringVar(value=', '.join(map(str,years[:3])));ttk.Entry(top,textvariable=choice,width=24).pack(side='left',padx=6)
    metric=tk.StringVar(value='Ventas (S/)');ttk.Combobox(top,textvariable=metric,values=['Ventas (S/)','Unidades'],state='readonly',width=14).pack(side='left',padx=4)
    use_base=tk.BooleanVar(value=True);ttk.Checkbutton(top,text='Usar base si no hay ventas de ese año',variable=use_base).pack(side='left',padx=6)
    notice=tk.StringVar();ttk.Label(w,textvariable=notice,wraplength=1100,padding=(10,0,10,6)).pack(fill='x')
    canvas=tk.Canvas(w,height=300,highlightthickness=0);canvas.pack(fill='both',expand=True,padx=10)
    frame=ttk.Frame(w);frame.pack(fill='both',expand=True,padx=10,pady=8)
    columns=('year','period','sales','units','coverage','source');tree=ttk.Treeview(frame,columns=columns,show='headings',height=9)
    for key,title,width in zip(columns,['Año','Periodo real','Ventas S/','Unidades','Cobertura','Fuente'],[65,210,120,100,100,260]):tree.heading(key,text=title);tree.column(key,width=width,anchor='w')
    scroll=ttk.Scrollbar(frame,orient='vertical',command=tree.yview);scroll.pack(side='right',fill='y');tree.pack(fill='both',expand=True);tree.configure(yscrollcommand=scroll.set)
    footer=ttk.Frame(w,padding=8);footer.pack(fill='x');data=[]
    def draw(_=None):
        from puntos import install_points,weekday_dates
        from temas import PALETTES
        colors=getattr(owner,'active_palette',PALETTES['Claro']);canvas.configure(bg=colors['card']);canvas.delete('all')
        width=max(780,canvas.winfo_width());height=max(220,canvas.winfo_height());left=72;right=width-25;bottom=height-40;top=52
        key='units' if metric.get()=='Unidades' else 'sales';values=[r[key] for r in data if r[key] is not None];lo=min([0]+values);hi=max([1]+values)
        x=lambda m:left+(m-1)*(right-left)/11;y=lambda n:bottom-(n-lo)*(bottom-top)/(hi-lo)
        for value in [lo,(hi+lo)/2,hi]:canvas.create_line(left,y(value),right,y(value),fill=colors['line']);canvas.create_text(left-8,y(value),text=f'{value:,.0f}',anchor='e',fill=colors['muted'])
        for m in range(1,13):canvas.create_text(x(m),bottom+18,text=['Ene','Feb','Mar','Abr','May','Jun','Jul','Ago','Sep','Oct','Nov','Dic'][m-1],fill=colors['muted'])
        palette=colors.get('series',[colors['accent'],colors['muted'],colors['green'],colors['red'],colors['yellow'],colors['ink'],colors['navy'],colors['muted']]);points=[]
        patterns=[(),(6,3),(2,3),(10,3,2,3),(8,3,2,3,2,3),(1,3),(12,4),(4,2,4,6)]
        for index,year in enumerate(sorted({r['year'] for r in data},reverse=True)):
            color=palette[index%len(palette)];dash=patterns[index%len(patterns)]
            cols=max(1,int((width-80)//120));lx=72+(index%cols)*120;ly=18+(index//cols)*22
            canvas.create_line(lx,ly+7,lx+26,ly+7,fill=color,width=3,dash=dash)
            canvas.create_text(lx+32,ly,text=str(year),fill=colors['ink'],anchor='nw',font=('Segoe UI',11,'bold'));prev=None
            for r in [r for r in data if r['year']==year]:
                value=r[key]
                if value is None:prev=None;continue
                px,py=x(r['month']),y(value)
                if prev and prev[2]==r['month']-1:canvas.create_line(prev[0],prev[1],px,py,fill=color,width=2,dash=dash)
                canvas.create_oval(px-4,py-4,px+4,py+4,fill=color,outline=color if r['complete'] else colors['yellow'],width=2)
                points.append(dict(x=px,y=py,text=weekday_dates(f"{r['start']} al {r['end']}")+f"\n{metric.get()}: {value:,.2f}\nCobertura: {r['days']}/{r['expected']} días\n{r['source']}"));prev=(px,py,r['month'])
        install_points(canvas,points,colors)
    w.refresh_appearance=draw
    def refresh():
        nonlocal data
        try:
            selected=sorted({int(v.strip()) for v in choice.get().split(',') if v.strip()},reverse=True)
            if not selected or len(selected)>8 or any(y<1900 or y>2100 for y in selected):raise ValueError('Elige de uno a ocho años entre 1900 y 2100.')
            start=owner.start.get().strip();end=owner.end.get().strip();filters={k:v.get() for k,v in owner.filters.items()}
            data=[r for year in selected for r in year_rows(owner.db,year,start,end,filters,owner.report_months(),use_base.get())]
        except (ValueError,TypeError) as e:messagebox.showerror('Comparar años',str(e),parent=w);return
        tree.delete(*tree.get_children())
        for r in data:tree.insert('','end',values=(r['year'],r['start']+' a '+r['end'],'—' if r['sales'] is None else f"{r['sales']:,.2f}",'—' if r['units'] is None else f"{r['units']:,.0f}",f"{r['days']}/{r['expected']}",r['source']))
        notice.set(f'Referencia: {start} al {end}. Se conservan meses, días límite y filtros del panel. Años guardados: '+', '.join(map(str,years))+'. Los huecos no son cero. Revisa la cobertura: los periodos incompletos pueden no ser comparables. Esta vista consulta el historial, no inicia descargas.')
        draw()
    def export():
        path=filedialog.asksaveasfilename(parent=w,defaultextension='.csv',initialfile='comparacion_anual_ByotSales.csv')
        if path:
            with open(path,'w',encoding='utf-8-sig',newline='') as out:
                writer=csv.writer(out);writer.writerow(['Año','Desde','Hasta','Ventas S/','Unidades','Días disponibles','Días esperados','Fuente']);writer.writerows([[r[k] for k in ('year','start','end','sales','units','days','expected','source')] for r in data])
    ttk.Button(top,text='Comparar',command=refresh).pack(side='right');ttk.Button(footer,text='Exportar comparación',command=export).pack(side='right')
    ttk.Label(footer,text='Toca los puntos para consultar fechas, importes y fuente. Cambia el periodo en el panel y pulsa Comparar.').pack(side='left')
    metric.trace_add('write',lambda *_:draw());canvas.bind('<Configure>',draw);refresh()
