"""Detalles amplios y legibles que heredan la apariencia general de ByotSales."""
import tkinter as tk
from tkinter import ttk
from temas import palette_for

DEFAULT_SIZE=14
MIN_SIZE=12
MAX_SIZE=22

class RoundControl(tk.Canvas):
    """Control pequeño, con foco y atajos de teclado; no depende solo del color."""
    def __init__(self,parent,text,command,palette,label):
        super().__init__(parent,width=34,height=34,highlightthickness=0,takefocus=True,cursor='hand2')
        self.text=text;self.command=command;self.palette=palette;self.label=label
        self.bind('<Button-1>',lambda event:self.activate())
        self.bind('<Return>',lambda event:self.activate())
        self.bind('<space>',lambda event:self.activate())
        self.bind('<FocusIn>',lambda event:self.paint())
        self.bind('<FocusOut>',lambda event:self.paint())
        self.paint()
    def activate(self):
        self.command()
        return 'break'
    def paint(self,palette=None):
        if palette is not None:self.palette=palette
        p=self.palette;self.configure(background=p['card']);self.delete('all')
        focused=self.focus_get() is self
        self.create_oval(3,3,31,31,fill=p['selected'],outline=p['accent'] if focused else p['line'],width=2 if focused else 1)
        self.create_text(17,16,text=self.text,fill=p['ink'],font=('Segoe UI',15,'bold'))

class DetailWindow:
    def __init__(self,parent,title,text,comparison=None):
        self.root=parent._root()
        self.palette=getattr(self.root,'_rt_palette',palette_for('Claro'))
        self.size=getattr(self.root,'_rt_detail_font',DEFAULT_SIZE)
        self.window=tk.Toplevel(parent);w=self.window;w.withdraw();w.transient(parent.winfo_toplevel())
        w.resizable(True,True);w.minsize(460,300)
        self.heading=tk.Frame(w);self.heading.pack(fill='x',padx=22,pady=(18,12))
        self.comparison=None;self.badge=None
        self.title_label=tk.Label(self.heading,anchor='w',justify='left',font=('Segoe UI',18,'bold'))
        self.title_label.pack(side='left',fill='x',expand=True)
        self.heading.bind('<Configure>',lambda event:self.title_label.configure(wraplength=max(240,event.width-(144 if self.badge is not None else 12))))
        self.body_frame=tk.Frame(w);self.body_frame.pack(fill='both',expand=True,padx=22,pady=(0,12))
        self.text=tk.Text(self.body_frame,wrap='word',font=('Segoe UI',self.size),relief='flat',borderwidth=0,padx=2,pady=3,spacing1=3,spacing3=7,exportselection=False)
        scroll=ttk.Scrollbar(self.body_frame,orient='vertical',command=self.text.yview);scroll.pack(side='right',fill='y')
        self.text.configure(yscrollcommand=scroll.set);self.text.pack(side='left',fill='both',expand=True)
        self.footer=tk.Frame(w);self.footer.pack(side='bottom',before=self.body_frame,fill='x',padx=22,pady=(0,18))
        self.font_label=tk.Label(self.footer,text='Texto',font=('Segoe UI',11));self.font_label.pack(side='left',padx=(0,8))
        self.minus=RoundControl(self.footer,'−',lambda:self.resize(-1),self.palette,'Reducir texto')
        self.minus.pack(side='left',padx=(0,5))
        self.plus=RoundControl(self.footer,'+',lambda:self.resize(1),self.palette,'Ampliar texto')
        self.plus.pack(side='left')
        self.size_label=tk.Label(self.footer,font=('Segoe UI',10));self.size_label.pack(side='left',padx=9)
        self.copy_status=tk.StringVar(value='')
        self.copy_label=tk.Label(self.footer,textvariable=self.copy_status,font=('Segoe UI',10));self.copy_label.pack(side='left',padx=5)
        style=ttk.Style(w);style.configure('Detail.TButton',font=('Segoe UI',11),padding=(10,6))
        self.close_button=ttk.Button(self.footer,text='Cerrar',style='Detail.TButton',command=self.close);self.close_button.pack(side='right')
        self.copy_button=ttk.Button(self.footer,text='Copiar',style='Detail.TButton',command=self.copy);self.copy_button.pack(side='right',padx=(0,8))
        w.protocol('WM_DELETE_WINDOW',self.close);w.bind('<Escape>',lambda event:self.close())
        for key in ('<Control-plus>','<Control-equal>','<Control-KP_Add>'):w.bind(key,lambda event:self.resize(1))
        for key in ('<Control-minus>','<Control-KP_Subtract>'):w.bind(key,lambda event:self.resize(-1))
        self.set_content(title,text,comparison);self.apply_palette(self.palette)
        width=min(760,max(460,w.winfo_screenwidth()-80));height=min(560,max(320,w.winfo_screenheight()-100))
        parent.update_idletasks()
        x=max(0,min(parent.winfo_rootx()+(parent.winfo_width()-width)//2,w.winfo_screenwidth()-width))
        y=max(0,min(parent.winfo_rooty()+(parent.winfo_height()-height)//2,w.winfo_screenheight()-height))
        w.geometry(f'{width}x{height}+{x}+{y}');w.deiconify();self.close_button.focus_set()
        from detalles import bind_hover
        bind_hover(self.minus,lambda:'Reducir el tamaño del texto · Ctrl + −')
        bind_hover(self.plus,lambda:'Ampliar el tamaño del texto · Ctrl + +')
    def set_content(self,title,text,comparison=None):
        self.comparison=comparison
        if self.badge is not None:self.badge.destroy();self.badge=None
        if comparison is not None:
            from rendimiento import PerformanceBadge
            self.badge=PerformanceBadge(self.heading,comparison,self.palette)
            self.badge.pack(side='right',before=self.title_label,anchor='n',padx=(12,0))
        self.window.title(title);self.title_label.configure(text=title);self.content=text;self.copy_status.set('')
        self.text.configure(state='normal');self.text.delete('1.0','end');self.text.insert('1.0',text)
        # The original detail is kept verbatim; figures get a clearer hierarchy.
        first=text.split('\n\n',1)[0];lines=len(first.splitlines())
        self.text.tag_add('figures','1.0',f'{lines+1}.0')
        self.text.configure(state='disabled');self.text.yview_moveto(0)
    def resize(self,step):
        self.size=max(MIN_SIZE,min(MAX_SIZE,self.size+step));self.root._rt_detail_font=self.size
        self.text.configure(font=('Segoe UI',self.size))
        self.text.tag_configure('figures',font=('Segoe UI',self.size,'bold'))
        self.size_label.configure(text=f'{self.size} pt')
        return 'break'
    def apply_palette(self,palette):
        self.palette=palette;p=palette
        for widget in (self.window,self.heading,self.body_frame,self.footer):widget.configure(background=p['card'])
        for widget in (self.title_label,self.font_label,self.size_label,self.copy_label):widget.configure(background=p['card'],foreground=p['ink'])
        self.title_label.configure(foreground=p['navy'])
        if self.badge is not None:self.badge.paint(p)
        self.text.configure(background=p['card'],foreground=p['ink'],insertbackground=p['ink'],selectbackground=p['selected'],selectforeground=p['ink'])
        self.text.tag_configure('figures',foreground=p['navy'])
        self.minus.paint(p);self.plus.paint(p);self.resize(0)
    def copy(self):
        self.window.clipboard_clear();self.window.clipboard_append(self.content);self.copy_status.set('Copiado')
    def close(self):
        if getattr(self.root,'_rt_detail_window',None) is self:self.root._rt_detail_window=None
        self.window.destroy()

def show_detail(title,text,parent,comparison=None):
    root=parent._root();previous=getattr(root,'_rt_detail_window',None)
    if previous is not None and previous.window.winfo_exists():
        previous.set_content(title,text,comparison);previous.window.lift();previous.close_button.focus_set()
        return previous
    window=DetailWindow(parent,title,text,comparison);root._rt_detail_window=window
    return window
