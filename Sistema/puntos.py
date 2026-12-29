"""Fechas reales y selección de puntos de las curvas."""
from datetime import date,timedelta
import re

WEEKDAYS=('lunes','martes','miércoles','jueves','viernes','sábado','domingo')

def weekday_dates(text):
    """Use the real date's weekday, independently of Windows language settings."""
    def replace(match):
        raw=match.group()
        try:
            day=date.fromisoformat(raw) if raw[4:5]=='-' else date(*map(int,raw.split('/')[::-1]))
        except ValueError:return raw
        return WEEKDAYS[day.weekday()]+' '+day.strftime('%d/%m/%Y')
    return re.sub(r'\b(?:\d{4}-\d{2}-\d{2}|\d{2}/\d{2}/\d{4})\b',replace,str(text))

def period_dates(reports,base=False):
    pairs=[]
    for r in reports:
        start=r['base_inicio' if base else 'inicio'];end=r['base_fin' if base else 'fin']
        if not start or not end:continue
        pairs.append((date.fromisoformat(start),date.fromisoformat(end)))
    merged=[]
    for start,end in sorted(pairs):
        if merged and start<=merged[-1][1]+timedelta(days=1):merged[-1]=(merged[-1][0],max(merged[-1][1],end))
        else:merged.append((start,end))
    return ', '.join(a.strftime('%d/%m/%Y')+(' al '+b.strftime('%d/%m/%Y') if a!=b else '') for a,b in merged)

def point_text(row,field,units=False,price=False,prior_year=False):
    base=field.startswith('base_') or field=='precio_base'
    title=('Año anterior' if prior_year else 'Periodo base') if base else 'Periodo elegido'
    dates=row.get('fechas_base' if base else 'fechas_actuales')
    if not dates:
        dates='Fechas base no identificadas' if base else date.fromisoformat(row['inicio']).strftime('%d/%m/%Y')+(' al '+date.fromisoformat(row['fin']).strftime('%d/%m/%Y') if row['inicio']!=row['fin'] else '')
    value=row[field]
    amount=(f'{value:,.0f} unidades' if float(value).is_integer() else f'{value:,.2f} unidades') if units else f'S/ {value:,.2f}'+(' por unidad' if price else '')
    return f'{title}\n{weekday_dates(dates)}\n{amount}\nCobertura: {row["cobertura"]}'

def nearest_point(points,x,y,radius=15):
    found=min(points,key=lambda p:(p['x']-x)**2+(p['y']-y)**2,default=None)
    return found if found and (found['x']-x)**2+(found['y']-y)**2<=radius**2 else None

def detail_position(point,width,height,bw,bh,top=70):
    """Keep the detail below the chart controls and entirely within the canvas."""
    if bw>width-16 or bh>height-top-8:return None
    x=max(8,min(point['x']+12,width-bw-8))
    y=max(top,min(point['y']-bh-10,height-bh-8))
    return x,y

def install_points(canvas,points,colors,top=70):
    # Reemplaza los manejadores al redibujar, sin acumular eventos de curvas antiguas.
    def show(event):
        p=nearest_point(points,canvas.canvasx(event.x),canvas.canvasy(event.y))
        if p:show_point(p)
        else:canvas.delete('point_detail')
    def show_point(p,keyboard=False):
        canvas.delete('point_detail')
        canvas.create_oval(p['x']-6,p['y']-6,p['x']+6,p['y']+6,outline=colors['accent'],width=2,tags='point_detail')
        width=min(460,max(140,canvas.winfo_width()-28))
        text=canvas.create_text(0,0,text=p['text'],width=width-20,anchor='nw',fill=colors['ink'],font=('Segoe UI',11),tags='point_detail')
        a,b,c,d=canvas.bbox(text);bw=c-a+20;bh=d-b+16
        safe_top=top
        import tkinter as tk
        if isinstance(canvas,tk.Misc):
            for child in canvas.winfo_children():
                if child.winfo_ismapped():safe_top=max(safe_top,child.winfo_y()+child.winfo_height()+8)
        position=detail_position(p,canvas.winfo_width(),canvas.winfo_height(),bw,bh,safe_top)
        if position is None:
            canvas.delete(text)
            if keyboard:return
            from ventana_detalle import show_detail
            show_detail('Detalle del punto',p['text'],parent=canvas.winfo_toplevel())
            return
        x,y=position
        canvas.move(text,x+10,y+8)
        box=canvas.create_rectangle(x,y,x+bw,y+bh,fill=colors['card'],outline=colors['accent'],width=1,tags='point_detail');canvas.tag_lower(box,text)
    def expand(event):
        p=nearest_point(points,canvas.canvasx(event.x),canvas.canvasy(event.y))
        if p:
            from ventana_detalle import show_detail
            show_detail('Detalle del punto',p['text'],parent=canvas.winfo_toplevel())
    canvas.bind('<Double-Button-1>',expand)
    canvas.bind('<Button-1>',show)
    canvas.bind('<Motion>',lambda event:canvas.configure(cursor='hand2' if nearest_point(points,canvas.canvasx(event.x),canvas.canvasy(event.y)) else ''))
    canvas.bind('<Escape>',lambda event:canvas.delete('point_detail'))
    from keyboard_nav import bind_rank_keyboard
    canvas._kb_axis='x'
    targets=[]
    def choose(row):
        from ventana_detalle import show_detail
        show_detail('Detalle del punto',row['point']['text'],parent=canvas.winfo_toplevel())
    bind_rank_keyboard(canvas,targets,choose,lambda row,rect:show_point(row['point'],True),lambda:canvas.delete('point_detail'))
    def finish():
        if not canvas.winfo_exists() or canvas._kb_targets is not targets:return
        for i,p in enumerate(sorted(points,key=lambda p:(p['x'],p['y']))):
            x,y=p['x'],p['y']
            targets.append((x-9,y-9,x+9,y+9,{'etiqueta':p['text'],'point':p}))
        if canvas.focus_get() is canvas:canvas._kb_painter(True)
    canvas.after_idle(finish)
