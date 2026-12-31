"""Rankings de tamaño fijo, desplazamiento por píxel y seguimiento de selección."""
from time import monotonic
import tkinter as tk
from tkinter import ttk
from tkinter.font import Font

METRICS=('Unidades','Ventas (S/)','Precio promedio (S/)')
FIELDS={'Unidades':'unidades','Ventas (S/)':'total','Precio promedio (S/)':'precio_medio'}
BASE_FIELDS={'unidades':'base_unidades','total':'base','precio_medio':'precio_base'}
WEB_FIELDS={'Unidades':'unidades','Ventas (S/)':'soles','Precio promedio (S/)':'precio'}
SHORT={'Unidades':'unidades','Ventas (S/)':'S/','Precio promedio (S/)':'promedio S/'}

def number(value,field,sign=False):
    if value is None:return '—'
    spec='+,.0f' if sign and value and field=='unidades' and float(value).is_integer() else ',.0f' if field=='unidades' and float(value).is_integer() else '+,.2f' if sign and value else ',.2f'
    return format(value,spec)

def chart_limits(values,price=False):
    """One-third headroom; absolute totals retain zero, average price uses observed range."""
    from math import isfinite
    usable=[float(v) for v in values if v is not None and isfinite(v)]
    if not usable:return 0.,1.
    low,high=min(usable),max(usable)
    if not price:
        low=min(0.,low);high=max(0.,high)
        span=high-low
        return (low,high+span/3) if span else (0.,1.)
    if low==high:
        pad=max(abs(high)*.08,1.)
    else:
        pad=(high-low)/3
    return (max(0.,low-pad) if low>=0 else low-pad,high+pad)

def tick_label(value,span,price=False):
    if abs(value)>=1000000:return f'{value/1000000:.1f}M'
    if abs(value)>=1000:return f'{value/1000:.1f}k'
    if price:return f'{value:.2f}' if span<10 else f'{value:.1f}'
    return f'{value:.0f}' if span>=4 else f'{value:.1f}'

def wanted_offset(labels,selected,current,view,step,content,preferred=None,margin=6):
    """Keep all selected cells visible if possible; otherwise keep last/nearest."""
    maximum=max(0,content-view);current=max(0,min(maximum,current))
    marked=[i for i,label in enumerate(labels) if label in selected]
    if not marked or view<step:return current
    start,end=margin+min(marked)*step,margin+(max(marked)+1)*step
    if end-start>view:
        idx=labels.index(preferred) if preferred in selected and preferred in labels else min(marked,key=lambda i:abs(margin+(i+.5)*step-current-view/2))
        start,end=margin+idx*step,margin+(idx+1)*step
    if start<current:current=start
    elif end>current+view:current=end-view
    return max(0,min(maximum,current))


class FilterContextLabel(tk.Label):
    """A compact centered, non-focusable header with a complete hover detail."""
    def __init__(self,parent,show,hide):
        super().__init__(parent,text='',width=1,anchor='center',font=('Segoe UI',9,'bold'),
                         padx=4,pady=2,bd=0,takefocus=False)
        self._display=show
        self._hide=hide
        self._context=[]
        self._caption=''
        self._detail=''
        self._visible=False
        self._fit_signature=None
        self._font=Font(root=self,font=self.cget('font'))
        self.bind('<Configure>',lambda e:self._fit())
        from detalles import bind_hover
        bind_hover(self,lambda:self._detail)

    def _fit(self):
        if not self._visible:return
        width=self.winfo_width()-12
        signature=(width,self._caption)
        if self._fit_signature==signature:return
        self._fit_signature=signature
        text=self._caption
        if width>0 and self._font.measure(text)>width:
            # Keep all dimensions represented on narrow cards before truncating.
            from filtros import context_caption
            compact=[(name,values if len(values)==1 else [values[0]+' +'+str(len(values)-1)]) for name,values in self._context]
            text=context_caption(compact)
            if self._font.measure(text)>width:
                text=' · '.join(name+' '+str(len(values)) if len(values)>1 else values[0] for name,values in self._context)
            if self._font.measure(text)>width:
                suffix='…'
                lo,hi=0,len(text)
                while lo<hi:
                    middle=(lo+hi+1)//2
                    if self._font.measure(text[:middle]+suffix)<=width:lo=middle
                    else:hi=middle-1
                text=text[:lo].rstrip()+suffix
        if self.cget('text')!=text:self.configure(text=text)

    def set_context(self,context,palette):
        from filtros import context_caption,context_detail
        self._context=context
        self._caption=context_caption(context)
        self._detail=context_detail(context)
        if self.cget('bg')!=palette['selected'] or self.cget('fg')!=palette['ink']:
            self.configure(bg=palette['selected'],fg=palette['ink'])
        if not context:
            if self._visible:self._hide();self._visible=False
            if self.cget('text'):self.configure(text='')
            self._fit_signature=None
            return
        if not self._visible:
            self._visible=True;self._display()
        self._fit()

class ScrollRank:
    def __init__(self,parent,axis='y',height=275,interactive=True):
        self.axis=axis;self.interactive=interactive;self.active=False;self.on_activate=None
        self.border_bg='white';self.frame=tk.Frame(parent,bg='white',highlightthickness=2,highlightbackground='white',highlightcolor='white')
        self.frame.columnconfigure(0,weight=1);self.frame.rowconfigure(2,weight=1)
        self.header=tk.Frame(self.frame,bg='white');self.header.grid(row=1,column=0,columnspan=2,sticky='ew')
        self.context=FilterContextLabel(self.frame,lambda:self.context.grid(row=0,column=0,columnspan=2,sticky='ew'),lambda:self.context.grid_remove())
        self.title=tk.Label(self.header,background='white',font=('Segoe UI',11,'bold'),anchor='w',padx=12,pady=8)
        self.title.pack(side='left',fill='x',expand=True)
        self.canvas=tk.Canvas(self.frame,bg='white',height=height,width=220,highlightthickness=0)
        self.canvas.grid(row=2,column=0,sticky='nsew')
        self.canvas._byot_card=self;self.frame._byot_card=self
        self.scroll=ttk.Scrollbar(self.frame,orient='vertical' if axis=='y' else 'horizontal',command=self.scrollbar,style='Rank.Vertical.TScrollbar' if axis=='y' else 'Rank.Horizontal.TScrollbar')
        if interactive:
            self.scroll.grid(row=2,column=1,sticky='ns') if axis=='y' else self.scroll.grid(row=3,column=0,sticky='ew')
            self.canvas.configure(**{axis+'scrollcommand':self.scroll.set,axis+'scrollincrement':1})
        self.label_font=Font(root=self.canvas,family='Segoe UI',size=10)
        self.value_font=Font(root=self.canvas,family='Segoe UI',size=10,weight='bold')
        self.small_font=Font(root=self.canvas,family='Segoe UI',size=9)
        self.labels=[];self.selected=set();self.preferred=None;self.content=1;self.view=1;self.step=40;self.margin=6
        self.idle=None;self.anim=None;self.goal=None;self.dragging=False;self.signature=None
        if interactive:
            for widget in (self.frame,self.header,self.title,self.context,self.canvas,self.scroll):
                widget.bind('<MouseWheel>',self.wheel)
                widget.bind('<Button-4>',self.wheel);widget.bind('<Button-5>',self.wheel)
            for widget in (self.frame,self.header,self.title,self.context,self.canvas):
                widget.bind('<Button-1>',self.activation_click,add='+')
            self.scroll.bind('<ButtonPress-1>',self.drag_start,add='+');self.scroll.bind('<ButtonRelease-1>',self.drag_end,add='+')
        self.frame.bind('<Destroy>',lambda e:self.cancel() if e.widget is self.frame else None,add='+')
    def cancel_job(self,which):
        job=getattr(self,which,None)
        if job is not None:
            try:self.canvas.after_cancel(job)
            except tk.TclError:pass
            setattr(self,which,None)
    def cancel(self):
        self.cancel_job('idle');self.cancel_job('anim');self.goal=None
    def position(self):
        return max(0,(self.canvas.canvasy(0) if self.axis=='y' else self.canvas.canvasx(0)))
    def move(self,value):
        getattr(self.canvas,self.axis+'view_moveto')(max(0,min(self.content-self.view,value))/max(1,self.content))
    def animate(self,target,duration=280):
        target=max(0,min(self.content-self.view,target));start=self.position()
        self.cancel_job('anim');self.goal=None
        if abs(target-start)<1:return
        self.goal=target;began=monotonic()
        def tick():
            if not self.canvas.winfo_exists():return
            t=min(1,(monotonic()-began)/(duration/1000));eased=t*t*(3-2*t)
            self.move(start+(target-start)*eased)
            if t<1:self.anim=self.canvas.after(16,tick)
            else:self.anim=None;self.goal=None
        tick()
    def follow(self):
        self.idle=None
        if not self.dragging and self.interactive:
            target=wanted_offset(self.labels,self.selected,self.position(),self.view,self.step,self.content,self.preferred,self.margin) if self.selected else 0
            self.animate(target)
    def activation_click(self,event=None):
        # Consume the first click before the later bar-filter binding runs.
        if not self.active:
            self.activate()
            return 'break'
        return None
    def activate(self):
        if not self.interactive:return
        if self.on_activate:self.on_activate(self)
        else:self.set_active(True)
    def set_active(self,enabled):
        if not self.interactive or self.active==enabled:return
        self.active=enabled;self.dragging=False
        self.frame.configure(highlightbackground='#65baff' if enabled else self.border_bg,highlightcolor='#65baff' if enabled else self.border_bg)
        self.cancel()
        if not enabled:self.follow()
    def drag_start(self,event=None):
        self.activate();self.dragging=True;self.cancel()
    def drag_end(self,event=None):
        self.dragging=False
    def scrollbar(self,*args):
        self.cancel_job('anim');self.goal=None
        if args[0]=='scroll' and args[-1]=='units':
            self.animate(self.position()+int(args[1])*self.step,135)
        else:getattr(self.canvas,self.axis+'view')(*args)
    def wheel(self,event):
        if not self.active:
            callback=getattr(self,'outer_scroll',None)
            if callback:callback(event)
            return 'break'
        delta=getattr(event,'delta',0)
        steps=-1 if getattr(event,'num',None)==4 else 1 if getattr(event,'num',None)==5 else -delta/120
        if not steps:return 'break'
        current=self.goal if self.goal is not None else self.position()
        target=max(0,min(self.content-self.view,current+steps*self.step))
        # Active card keeps the wheel until scrolling elsewhere; reaching an edge
        # does not unexpectedly move the entire dashboard.
        if abs(target-current)>=1:self.animate(target,135)
        return 'break'
    def layout(self,labels,selected,step,content,other,preferred=None,margin=6):
        # Repaint without losing the existing scroll offset, and follow only changed layout/selection.
        if not self.interactive:
            self.labels=list(labels);self.selected=set(selected);self.view=max(1,self.canvas.winfo_width())
            self.content=self.view;return
        old=self.position();goal=self.goal;previous=self.signature
        self.labels=list(labels);self.selected=set(selected);self.preferred=preferred;self.step=step;self.margin=margin
        self.view=max(1,self.canvas.winfo_height() if self.axis=='y' else self.canvas.winfo_width())
        self.content=max(self.view,content)
        self.signature=(tuple(self.labels),frozenset(self.selected),step,self.view,preferred)
        self.cancel_job('anim');self.goal=None
        self.canvas.configure(scrollregion=(0,0,other,self.content) if self.axis=='y' else (0,0,self.content,other))
        self.move(old)
        if self.signature!=previous and not self.dragging:
            self.cancel_job('idle')
            target=(wanted_offset(self.labels,self.selected,self.position(),self.view,self.step,self.content,preferred,margin)
                    if self.selected else self.position() if self.active else 0)
            self.animate(target)
        elif goal is not None:self.animate(goal)
    def theme(self,palette,caption):
        self.border_bg=palette['card']
        self.frame.configure(bg=palette['card'],highlightbackground='#65baff' if self.active else self.border_bg,highlightcolor='#65baff' if self.active else self.border_bg);self.header.configure(bg=palette['card'])
        self.canvas.configure(bg=palette['card'])
        self.title.configure(text=caption,bg=palette['card'],fg=palette['navy'])
