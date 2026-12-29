"""Selector de fechas sin dependencias externas."""
import calendar
from datetime import date
import tkinter as tk
from tkinter import ttk

MESES=('Enero','Febrero','Marzo','Abril','Mayo','Junio','Julio','Agosto','Septiembre','Octubre','Noviembre','Diciembre')

def date_field(parent,variable,width=12):
    frame=ttk.Frame(parent)
    ttk.Entry(frame,textvariable=variable,width=width).pack(side='left')
    ttk.Button(frame,text='▦',width=3,style='Compact.TButton',command=lambda:open_calendar(frame,variable)).pack(side='left',padx=(2,0))
    return frame

def open_calendar(parent,variable):
    owner=parent._root()
    previous=getattr(owner,'_rt_calendar',None)
    same=previous is not None and getattr(owner,'_rt_calendar_field',None) is parent
    if previous is not None:
        try:
            if previous.winfo_exists():previous.destroy()
        except tk.TclError:pass
    owner._rt_calendar=None;owner._rt_calendar_field=None
    if same:return
    try:initial=date.fromisoformat(variable.get())
    except ValueError:initial=date.today()
    win=tk.Toplevel(parent);win.title('Elegir fecha');win.resizable(False,False);win.transient(parent.winfo_toplevel())
    owner._rt_calendar=win;owner._rt_calendar_field=parent
    def clear(event):
        if event.widget is win and getattr(owner,'_rt_calendar',None) is win:owner._rt_calendar=None;owner._rt_calendar_field=None
    win.bind('<Destroy>',clear)
    win.geometry(f'+{parent.winfo_rootx()}+{parent.winfo_rooty()+parent.winfo_height()}')
    year=tk.IntVar(value=initial.year);month=tk.StringVar(value=MESES[initial.month-1])
    head=ttk.Frame(win,padding=6);head.pack(fill='x');days=ttk.Frame(win,padding=6);days.pack()
    def choose(value):variable.set(value.isoformat());win.destroy()
    def draw(*_):
        try:y=year.get();m=MESES.index(month.get())+1;weeks=calendar.monthcalendar(y,m)
        except (ValueError,tk.TclError):return
        if not 1<=y<=9999:return
        for child in days.winfo_children():child.destroy()
        for col,label in enumerate(('Lun','Mar','Mié','Jue','Vie','Sáb','Dom')):ttk.Label(days,text=label,anchor='center',width=4).grid(row=0,column=col)
        for row,week in enumerate(weeks,1):
            for col,day in enumerate(week):
                if day:ttk.Button(days,text=str(day),width=4,command=lambda d=day:choose(date(y,m,d))).grid(row=row,column=col,padx=1,pady=1)
    def move(step):
        value=year.get()*12+MESES.index(month.get())+step;y,m=divmod(value,12)
        if 1<=y<=9999:year.set(y);month.set(MESES[m]);draw()
    ttk.Button(head,text='‹',width=3,command=lambda:move(-1)).pack(side='left')
    box=ttk.Combobox(head,textvariable=month,values=MESES,state='readonly',width=12);box.pack(side='left');box.bind('<<ComboboxSelected>>',draw)
    spin=ttk.Spinbox(head,from_=1,to=9999,textvariable=year,width=6,command=draw);spin.pack(side='left',padx=4);spin.bind('<Return>',draw);spin.bind('<FocusOut>',draw)
    ttk.Button(head,text='›',width=3,command=lambda:move(1)).pack(side='left')
    ttk.Button(win,text='Hoy',command=lambda:choose(date.today())).pack(pady=(0,6))
    win.bind('<Escape>',lambda e:win.destroy());draw()
