"""Rendimiento de gráficos; misma base, métrica y rangos que el informe."""
import math
import tkinter as tk

def performance(row,metric='total'):
    current=row.get(metric)
    base=row.get({'total':'base','unidades':'base_unidades','precio_medio':'precio_base'}[metric])
    valid=(row.get('comparable',False) and row.get('current_known',True) and row.get('base_known',True)
           and isinstance(current,(int,float)) and isinstance(base,(int,float))
           and math.isfinite(current) and math.isfinite(base) and base>0)
    index=current/base if valid else None
    if index is not None and not math.isfinite(index):index=None
    return dict(index=index,metric=metric)

def color_key(data):
    index=data['index']
    if index is None:return 'muted'
    percent=round(index*100,2)
    return 'red' if percent<90 else 'yellow' if percent<100 else 'green' if percent<=110 else 'accent'

def performance_color(row,metric='total',palette=None):
    from panel import RED,YELLOW,GREEN,BLUE,MUTED
    colors=palette or dict(red=RED,yellow=YELLOW,green=GREEN,accent=BLUE,muted=MUTED)
    key=color_key(performance(row,metric))
    return '#888888' if key=='muted' else colors[key]

def growth_text(data):
    index=data['index']
    if index is None:return 'Sin comparación'
    return ('▲ ' if index>1 else '▼ ' if index<1 else '= ')+f'{(index-1)*100:+.2f}%'

def comparison_text(data):
    if data['index'] is None:return 'Rendimiento: sin comparación válida\nCrecimiento: no disponible'
    metric={'total':'ventas','unidades':'unidades','precio_medio':'precio por unidad'}[data['metric']]
    return f"Rendimiento de {metric}: {data['index']*100:.2f}% de la base\nCrecimiento: {(data['index']-1)*100:+.2f}%"

class PerformanceBadge(tk.Canvas):
    def __init__(self,parent,data,palette):
        super().__init__(parent,width=132,height=106,highlightthickness=0)
        self.data=data;self.paint(palette)
    def paint(self,palette):
        self.configure(background=palette['card']);self.delete('all')
        index=self.data['index'];color=palette[color_key(self.data)]
        self.create_text(66,10,text='Actual / base',fill=palette['muted'],font=('Segoe UI',9))
        self.create_oval(37,25,95,83,outline=palette['line'],width=4)
        if index is not None:
            fraction=max(0,min(1,index))
            if fraction>=1:self.create_oval(37,25,95,83,outline=color,width=4)
            elif fraction>0:self.create_arc(37,25,95,83,start=90,extent=-fraction*360,style='arc',outline=color,width=4)
        self.create_text(66,54,text='—' if index is None else f'{index*100:.1f}%',fill=color,font=('Segoe UI',10,'bold'))
        self.create_text(66,97,text=growth_text(self.data),fill=color,font=('Segoe UI',11,'bold'))
