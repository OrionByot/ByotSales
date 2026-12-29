"""La escala de una curva no decide los totales ni los reportes de un informe."""
from datetime import date

CHOICES=('Automático','Día','Semana','Mes','Trimestre','Año')
SUMMARY_GRAIN='Año'

def resolve_grain(start,end,choice='Automático'):
    first=date.fromisoformat(start);last=date.fromisoformat(end)
    if first>last:raise ValueError('Desde debe ser anterior o igual a Hasta.')
    if choice not in CHOICES:raise ValueError('Escala de gráfico desconocida.')
    if choice!='Automático':return choice
    days=(last-first).days+1
    if days<=31:return 'Día'
    if days<=366:return 'Mes'
    return 'Año'

def curve_rows(db,start,end,choice='Automático',filters=None,months=None,annual_history=False):
    from app import aggregate
    grain=resolve_grain(start,end,choice)
    rows=aggregate(db,start,end,grain,filters,months)
    if annual_history:
        from curva_anual import independent_history,rows_with_history
        if independent_history(start,end):
            return list(rows_with_history(db,rows,start,end,grain,filters,months))
    return rows

def install_scale(parent,variable,command):
    from tkinter import ttk
    bar=ttk.Frame(parent)
    ttk.Label(bar,text='Ver por',font=('Segoe UI',10)).pack(side='left',padx=(0,6))
    box=ttk.Combobox(bar,textvariable=variable,values=CHOICES,state='readonly',width=12,font=('Segoe UI',10))
    box.pack(side='left');box.bind('<<ComboboxSelected>>',lambda event:command())
    bar.place(relx=1,x=-12,y=37,anchor='ne')
    return bar

def wrap_toolbar(parent,left,right,wrapped_anchor='w'):
    """Dos grupos que se reorganizan sin ocultar botones en ventanas estrechas."""
    parent.columnconfigure(0,weight=1)
    left.grid(row=0,column=0,sticky='w');right.grid(row=0,column=1,sticky='e')
    state=[None]
    def fit(event):
        narrow=parent.winfo_width()<left.winfo_reqwidth()+right.winfo_reqwidth()+18
        if state[0]==narrow:return
        state[0]=narrow
        right.grid_configure(row=1 if narrow else 0,column=0 if narrow else 1,sticky=wrapped_anchor if narrow else 'e',pady=(4,0) if narrow else 0)
    parent.bind('<Configure>',fit)
    left.bind('<Configure>',fit,add='+')
    right.bind('<Configure>',fit,add='+')
