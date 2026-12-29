"""Keyboard focus navigation for desktop controls, without hijacking text editing."""
import tkinter as tk
from tkinter import ttk
from temas import palette_for

BUTTONS={'Button','TButton','TCheckbutton','TRadiobutton','Checkbutton','Radiobutton','TMenubutton','Menubutton'}
EDITORS={'Entry','TEntry','TCombobox','TSpinbox','Spinbox','Text','Treeview','Listbox','TNotebook'}
TAG='ByotKeyboardNavigation'
EXIT_TAG='ByotKeyboardExit'

def eligible(w):
    try:
        if not w.winfo_viewable():return False
        cls=w.winfo_class()
        if cls not in BUTTONS|EDITORS and not getattr(w,'_byot_rank_keyboard',False) and not getattr(w,'_byot_summary_keyboard',False):return False
        if 'disabled' in w.state() if isinstance(w,ttk.Widget) else str(w.cget('state'))=='disabled' if 'state' in w.keys() else False:return False
        if 'takefocus' in w.keys() and str(w.cget('takefocus')) in ('0','false','False'):return False
        return True
    except tk.TclError:return False

def controls(parent):
    for child in parent.winfo_children():
        if isinstance(child,tk.Toplevel):continue
        if eligible(child) and not getattr(child,'_byot_card_selector',False):yield child
        if child.winfo_viewable():yield from controls(child)

def bounds(w):
    card=getattr(w,'_byot_card',None)
    if card is not None:w=card.frame
    x,y=w.winfo_rootx(),w.winfo_rooty()
    return x,y,x+w.winfo_width(),y+w.winfo_height()

def centre(w):
    a,b,c,d=bounds(w)
    return (a+c)/2,(b+d)/2

def nearest_control(current,choices,direction,anchor=None):
    a,b,c,d=bounds(current)
    vertical=direction in ('Up','Down')
    sign=1 if direction in ('Down','Right') else -1
    cross_start,cross_end=(a,c) if vertical else (b,d)
    anchor=(cross_start+cross_end)/2 if anchor is None else anchor
    forward_start,forward_end=(b,d) if vertical else (a,c)
    ranked=[]
    for candidate in choices:
        if candidate is current:continue
        e,f,g,h=bounds(candidate)
        lo,hi=(f,h) if vertical else (e,g)
        left,right=(e,g) if vertical else (f,h)
        forward=(lo-forward_end) if sign>0 else (forward_start-hi)
        if forward < -3:continue
        overlap=min(cross_end,right)-max(cross_start,left)
        cross=max(0,left-anchor,anchor-right)
        centre_gap=abs((left+right)/2-anchor)
        ranked.append((0 if overlap>1 else 1,max(0,forward),cross,centre_gap,candidate))
    if ranked:
        return min(ranked,key=lambda r:r[:4])[4]
    return None

def reveal_widget(widget):
    parent=widget.master
    while parent is not None:
        if isinstance(parent,tk.Canvas):
            try:
                region=list(map(float,str(parent.cget('scrollregion')).split()))
                if len(region)==4 and region[3]>region[1]:
                    top=parent.canvasy(0);y=widget.winfo_rooty()-parent.winfo_rooty()+top
                    bottom=y+widget.winfo_height()
                    if y<top or bottom>top+parent.winfo_height():
                        wanted=y-8 if y<top else bottom-parent.winfo_height()+8
                        parent.yview_moveto(max(0,wanted-region[1])/max(1,region[3]-region[1]))
            except (ValueError,tk.TclError):pass
        parent=getattr(parent,'master',None)

def move_to_card(widget,direction):
    choices=list(controls(widget.winfo_toplevel()))
    cards=[w for w in choices if getattr(w,'_byot_rank_keyboard',False) or getattr(w,'_byot_summary_keyboard',False)]
    root=widget._root()
    previous=getattr(root,'_byot_card_path',None)
    opposite={'Up':'Down','Down':'Up','Left':'Right','Right':'Left'}
    vertical=direction in ('Up','Down')
    anchor=None
    if previous and previous[1] is widget:
        old,_,old_direction,old_anchor=previous
        if direction==opposite[old_direction] and old in cards:
            target=old
            root._byot_card_path=(widget,target,direction,old_anchor)
            target.focus_set();reveal_widget(target);return True
        if vertical==(old_direction in ('Up','Down')):anchor=old_anchor
    if anchor is None:anchor=centre(widget)[0 if vertical else 1]
    target=nearest_control(widget,cards,direction,anchor) or nearest_control(widget,choices,direction,anchor)
    if target is not None:
        root._byot_card_path=(widget,target,direction,anchor)
        target.focus_set();reveal_widget(target);return True
    return False


def pointer_control(root):
    try:
        x,y=root.winfo_pointerxy()
        w=root.winfo_containing(x,y)
        while w is not None:
            if eligible(w):return w
            card=getattr(w,'_byot_card',None)
            if card is not None and eligible(card.canvas):return card.canvas
            w=getattr(w,'master',None)
    except tk.TclError:pass
    return None

def page_at(notebook,x,y):
    try:
        if notebook.identify(x,y):return notebook.index('@%d,%d'%(x,y))
    except tk.TclError:pass
    return None

def paint_page(notebook,index):
    # ttk does not expose tab bounding boxes: locate the actual theme tab.
    try:
        ranges=[]
        for y in (8,12,16,20,24,28,32):
            xs=[x for x in range(0,notebook.winfo_width(),3) if page_at(notebook,x,y)==index]
            if xs:ranges.append((min(xs),max(xs),y))
        if not ranges:return
        x1=min(r[0] for r in ranges);x2=max(r[1] for r in ranges)
        y=min(r[2] for r in ranges)
        bar=getattr(notebook,'_byot_tab_mark',None)
        if bar is None:
            bar=tk.Frame(notebook,height=3,bd=0,takefocus=False)
            notebook._byot_tab_mark=bar
        pal=getattr(notebook._root(),'_rt_palette',None) or palette_for('Claro')
        bar.configure(bg=pal['accent']);bar.place(x=x1+3,y=max(0,y-4),width=max(3,x2-x1-3),height=3);bar.lift()
    except tk.TclError:pass

def install(root):
    if getattr(root,'_byot_key_nav',False):return
    root._byot_key_nav=True;root._byot_keyboard_active=False;root._byot_editing=None;root._byot_card_path=None
    def palette():return getattr(root,'_rt_palette',None) or palette_for('Claro')
    saved={}
    def focus_in(event):
        w=event.widget
        tags=w.bindtags()
        if EXIT_TAG not in tags:w.bindtags((EXIT_TAG,*tags))
        if not eligible(w):return
        tags=w.bindtags()
        if TAG not in tags:w.bindtags((EXIT_TAG,tags[1],TAG,*tags[2:]))
        pal=palette()
        if w.winfo_class()=='TNotebook' and root._byot_keyboard_active:
            try:
                w._byot_tab_index=w.index(w.select())
                paint_page(w,w._byot_tab_index)
            except tk.TclError:pass
        if isinstance(w,ttk.Widget):
            try:
                style=ttk.Style(w);name=w.cget('style') or w.winfo_class()
                for option in ('bordercolor','focuscolor','lightcolor','darkcolor'):
                    values=style.map(name,option)
                    style.map(name,**{option:[('focus',pal['accent'])]+[x for x in values if 'focus' not in x[:-1]]})
            except tk.TclError:pass
        elif isinstance(w,tk.Button) and not w.bind('<FocusIn>'):
            try:
                saved[w]=(w.cget('background'),w.cget('foreground'))
                w.configure(background=pal['selected'],foreground=pal['ink'])
            except tk.TclError:pass
    def focus_out(event):
        w=event.widget
        if root._byot_editing is w:root._byot_editing=None
        if getattr(w,'_byot_tab_mark',None) is not None:w._byot_tab_mark.place_forget()
        if w in saved:
            bg,fg=saved.pop(w)
            try:w.configure(background=bg,foreground=fg)
            except tk.TclError:pass
    def arrow(event):
        w=event.widget;cls=w.winfo_class()
        if cls=='TNotebook' and root._byot_keyboard_active:
            tabs=w.tabs()
            if event.keysym in ('Left','Right') and tabs:
                i=getattr(w,'_byot_tab_index',w.index(w.select()))
                step=1 if event.keysym=='Right' else -1
                for j in range(i+step,len(tabs) if step>0 else -1,step):
                    if w.tab(j,'state')=='normal':
                        w._byot_tab_index=j;paint_page(w,j);break
                return 'break'
            if event.keysym in ('Up','Down'):
                target=nearest_control(w,list(controls(w.winfo_toplevel())),event.keysym)
                if target is not None:target.focus_set();reveal_widget(target)
                return 'break'
        editor=cls in ('Entry','TEntry','TCombobox','TSpinbox','Spinbox','Text')
        if editor and (not root._byot_keyboard_active or root._byot_editing is w or w.winfo_toplevel() is not root):return
        if cls not in BUTTONS and not editor and not getattr(w,'_byot_rank_keyboard',False) and not getattr(w,'_byot_summary_keyboard',False):return
        if getattr(w,'_byot_summary_keyboard',False):
            if move_to_card(w,event.keysym):return 'break'
            return
        if getattr(w,'_byot_rank_keyboard',False):
            if not getattr(w,'_kb_engaged',False) and move_to_card(w,event.keysym):return 'break'
            return
        root._byot_card_path=None
        target=nearest_control(w,list(controls(w.winfo_toplevel())),event.keysym)
        if target is not None:target.focus_set();reveal_widget(target);return 'break'
        if editor:return 'break'
    def activate(event):
        w=event.widget
        if root._byot_keyboard_active and w.winfo_class()=='TNotebook':
            try:w.select(getattr(w,'_byot_tab_index',w.index(w.select())));paint_page(w,w._byot_tab_index)
            except (tk.TclError,AttributeError):pass
            return 'break'
        if root._byot_keyboard_active and w.winfo_toplevel() is root and w.winfo_class() in ('Entry','TEntry','TCombobox','TSpinbox','Spinbox','Text'):
            if root._byot_editing is w:root._byot_editing=None;return 'break'
            root._byot_editing=w
            if w.winfo_class()=='TCombobox':
                try:w.tk.call('ttk::combobox::Post',str(w))
                except tk.TclError:pass
            return 'break'
        if w.winfo_class() in ('TMenubutton','Menubutton') and root._byot_keyboard_active:
            try:
                menu=w.nametowidget(w.cget('menu'))
                menu.tk_popup(w.winfo_rootx(),w.winfo_rooty()+w.winfo_height())
                menu.activate(0)
            except (KeyError,tk.TclError):pass
            return 'break'
        if w.winfo_class() in BUTTONS and callable(getattr(w,'invoke',None)):
            w.invoke();return 'break'
    def enter_navigation(event):
        if event.state&1 or root._byot_keyboard_active:return
        if event.widget.winfo_toplevel() is not root:return
        target=pointer_control(root)
        if target is not None and target.winfo_toplevel() is not root:target=None
        if target is None:
            cards=[w for w in controls(root) if getattr(w,'_byot_summary_keyboard',False) or getattr(w,'_byot_rank_keyboard',False)]
            target=min(cards,key=lambda w:(w.winfo_rooty(),w.winfo_rootx())) if cards else None
        if target is not None:
            root._byot_keyboard_active=True;root._byot_card_path=None
            target.focus_set();reveal_widget(target)
            if target.winfo_class()=='TNotebook':
                x,y=root.winfo_pointerxy()
                i=page_at(target,x-target.winfo_rootx(),y-target.winfo_rooty())
                if i is not None:
                    def focus_tab():
                        if target.focus_get() is target:
                            target._byot_tab_index=i;paint_page(target,i)
                    target.after_idle(focus_tab)
            return 'break'
    def cycle_page(event,step):
        if event.widget.winfo_toplevel() is not root:return
        strip=getattr(root,'_byot_page_strip',None)
        if strip is None or not strip.winfo_exists() or not strip.winfo_viewable():return
        tabs=[t for t in strip.tabs() if strip.tab(t,'state')=='normal']
        if not tabs:return 'break'
        current=strip.select()
        i=tabs.index(current) if current in tabs else 0
        strip.select(tabs[(i+step)%len(tabs)])
        if root._byot_keyboard_active:
            strip.focus_set()
            strip._byot_tab_index=strip.index(strip.select())
            strip.after_idle(lambda:paint_page(strip,strip._byot_tab_index))
        return 'break'
    def mouse_mode(event):
        root._byot_keyboard_active=False;root._byot_editing=None;root._byot_card_path=None
    def guard_edit(event):
        w=event.widget
        if root._byot_keyboard_active and w.winfo_toplevel() is root and w.winfo_class() in ('Entry','TEntry','TCombobox','TSpinbox','Spinbox','Text') and root._byot_editing is not w:
            if event.keysym not in ('Tab','ISO_Left_Tab','Escape','Shift_L','Shift_R','Control_L','Control_R','Alt_L','Alt_R'):return 'break'
    def end_edit(event):
        if not root._byot_keyboard_active:return
        w=event.widget
        if w.winfo_toplevel() is not root and not w.winfo_toplevel().overrideredirect():return
        root._byot_keyboard_active=False;root._byot_editing=None;root._byot_card_path=None
        for card in controls(root):
            if getattr(card,'_byot_rank_keyboard',False):
                card._kb_engaged=False
                card.delete('byot_kb_focus','byot_kb_border')
                if getattr(card,'_kb_hide_tip',None):card._kb_hide_tip()
            if getattr(card,'_byot_tab_mark',None) is not None:card._byot_tab_mark.place_forget()
        root.focus_force()
        clear=getattr(root,'_byot_clear_selections',None)
        if clear is not None:clear()
        return 'break'
    root.bind('<Tab>',enter_navigation,add='+');root.bind('<Button-1>',mouse_mode,add='+')
    root.bind_all('<FocusIn>',focus_in,add='+');root.bind_all('<FocusOut>',focus_out,add='+')
    for key in ('Left','Right','Up','Down'):root.bind_class(TAG,'<KeyPress-'+key+'>',arrow)
    root.bind_class(TAG,'<Return>',activate)
    root.bind_class(TAG,'<Tab>',enter_navigation)
    root.bind_class(TAG,'<KeyPress>',guard_edit);root.bind_class(EXIT_TAG,'<Escape>',end_edit);root.bind('<Escape>',end_edit,add='+')
    for key,step in (('<Control-Tab>',1),('<Control-Shift-Tab>',-1),('<Control-ISO_Left_Tab>',-1)):
        root.bind_class(EXIT_TAG,key,lambda e,d=step:cycle_page(e,d))
        root.bind(key,lambda e,d=step:cycle_page(e,d),add='+')


def bind_metric_selector(box,canvas):
    box._byot_card_selector=True;box._byot_card_canvas=canvas;canvas._byot_metric_selector=box
    def to_bars():
        canvas.focus_force()
        def enter():
            if canvas.focus_get() is not canvas:return
            canvas._kb_engaged=True
            if hasattr(canvas,'_kb_painter'):canvas._kb_painter(True)
        canvas.after_idle(enter);return 'break'
    def leave(direction):
        if direction=='Down':return to_bars()
        if direction=='Up':canvas.focus_force();move_to_card(canvas,'Up');return 'break'
        canvas.focus_force();move_to_card(canvas,direction);return 'break'
    def open_choices(event=None):
        values=list(box['values'])
        if not values:return 'break'
        root=box._root();pal=getattr(root,'_rt_palette',None) or palette_for('Claro')
        popup=getattr(box,'_byot_metric_popup',None)
        if popup is not None and popup.winfo_exists():return 'break'
        pop=tk.Toplevel(box);box._byot_metric_popup=pop;pop.overrideredirect(True);pop.transient(box.winfo_toplevel())
        frame=tk.Frame(pop,bg=pal['card'],highlightthickness=1,highlightbackground=pal['accent']);frame.pack(fill='both',expand=True)
        listbox=tk.Listbox(frame,exportselection=False,selectmode='browse',height=min(7,len(values)),font=('Segoe UI',10),bg=pal['card'],fg=pal['ink'],selectbackground=pal['accent'],selectforeground='#ffffff',relief='flat',bd=0,highlightthickness=0)
        listbox.pack(fill='both',expand=True,padx=7,pady=6)
        for v in values:listbox.insert('end',v)
        i=values.index(box.get()) if box.get() in values else 0
        listbox.selection_set(i);listbox.activate(i);listbox.see(i)
        pop.update_idletasks();width=max(box.winfo_width(),pop.winfo_reqwidth())
        x=box.winfo_rootx();y=box.winfo_rooty()+box.winfo_height()
        if y+pop.winfo_reqheight()>root.winfo_rooty()+root.winfo_height():y=box.winfo_rooty()-pop.winfo_reqheight()
        pop.geometry(f'{width}x{pop.winfo_reqheight()}{x:+d}{y:+d}')
        def close(commit=False):
            if not pop.winfo_exists():return 'break'
            selection=listbox.curselection()
            value=values[selection[0]] if selection else None
            pop.destroy();box._byot_metric_popup=None
            if commit and value is not None:box.set(value);box.event_generate('<<ComboboxSelected>>')
            box.focus_force();return 'break'
        listbox.bind('<Return>',lambda e:close(True));listbox.bind('<Escape>',lambda e:close())
        listbox.bind('<Left>',lambda e:close());listbox.bind('<Right>',lambda e:close())
        listbox.bind('<Double-1>',lambda e:close(True));pop.bind('<FocusOut>',lambda e:pop.after_idle(lambda:close() if pop.winfo_exists() and pop.focus_get() not in (pop,listbox) else None))
        listbox.focus_force()
        return 'break'
    for key in ('Up','Down','Left','Right'):box.bind('<KeyPress-'+key+'>',lambda e,k=key:leave(k))
    box.bind('<Return>',open_choices);box.bind('<space>',open_choices);box.bind('<Escape>',lambda e:(canvas.focus_force(),'break')[-1])


def bind_rank_keyboard(canvas,targets,choose,show_tip=None,hide_tip=None):
    canvas._byot_rank_keyboard=True;canvas.configure(takefocus=True)
    canvas._kb_targets=targets;canvas._kb_choose=choose;canvas._kb_show_tip=show_tip;canvas._kb_hide_tip=hide_tip
    def paint(reveal=False):
        canvas.delete('byot_kb_focus','byot_kb_border')
        if canvas.focus_get()!=canvas:return
        pal=getattr(canvas._root(),'_rt_palette',None) or palette_for('Claro')
        x=canvas.canvasx(1);y=canvas.canvasy(1)
        card=getattr(canvas,'_byot_card',None)
        if card is not None:card.frame.configure(highlightbackground='#65baff',highlightcolor='#65baff')
        else:canvas.create_rectangle(x,y,x+canvas.winfo_width()-3,y+canvas.winfo_height()-3,outline='#65baff',width=2,tags='byot_kb_border')
        if not getattr(canvas,'_kb_engaged',False):return
        rows=canvas._kb_targets
        if not rows:return
        labels=[str(t[4]['etiqueta']) for t in rows]
        label=getattr(canvas,'_kb_label',None)
        i=labels.index(label) if label in labels else 0
        a,b,c,d,row=rows[i];canvas._kb_label=labels[i]
        pal=getattr(canvas._root(),'_rt_palette',None) or palette_for('Claro')
        canvas.create_rectangle(a+3,b+3,max(a+4,c-3),max(b+4,d-3),outline='#65baff',width=2,dash=(4,2),tags='byot_kb_focus')
        if reveal:
            try:
                region=list(map(float,str(canvas.cget('scrollregion')).split()))
                if len(region)==4:
                    top=canvas.canvasy(0);left=canvas.canvasx(0)
                    if b<top or d>top+canvas.winfo_height():
                        canvas.yview_moveto(max(0,min(region[3],b-5))/max(1,region[3]-region[1]))
                    if a<left or c>left+canvas.winfo_width():
                        canvas.xview_moveto(max(0,min(region[2],a-5))/max(1,region[2]-region[0]))
            except (ValueError,tk.TclError):pass
        if canvas._kb_show_tip is not None:canvas._kb_show_tip(row,(a,b,c,d))
    def focus_in(event):
        restored=getattr(canvas,'_kb_restore_pending',None)
        canvas._kb_restore_pending=None
        if restored:canvas._kb_label,canvas._kb_engaged=restored
        else:canvas._kb_engaged=False
        pal=getattr(canvas._root(),'_rt_palette',None) or palette_for('Claro')
        canvas.delete('byot_kb_border')
        a=canvas.canvasx(1);b=canvas.canvasy(1)
        card=getattr(canvas,'_byot_card',None)
        if card is not None:card.frame.configure(highlightbackground='#65baff',highlightcolor='#65baff')
        else:canvas.create_rectangle(a,b,a+canvas.winfo_width()-3,b+canvas.winfo_height()-3,outline='#65baff',width=2,tags='byot_kb_border')
        if restored and canvas._kb_engaged:canvas.after_idle(lambda:paint(True) if canvas.winfo_exists() else None)
    def focus_out(event):
        if canvas._kb_hide_tip is not None:canvas._kb_hide_tip()
        canvas._kb_engaged=False;canvas.delete('byot_kb_focus','byot_kb_border')
        card=getattr(canvas,'_byot_card',None)
        if card is not None:
            color='#65baff' if card.active else card.border_bg
            card.frame.configure(highlightbackground=color,highlightcolor=color)
    def move(event):
        if not getattr(canvas,'_kb_engaged',False):
            if move_to_card(canvas,event.keysym):return 'break'
            return
        rows=canvas._kb_targets
        if not rows:return 'break'
        if len(rows)>1:
            xspan=abs((rows[-1][0]+rows[-1][2])-(rows[0][0]+rows[0][2]))
            yspan=abs((rows[-1][1]+rows[-1][3])-(rows[0][1]+rows[0][3]))
            axis=getattr(canvas,'_kb_axis','x' if xspan>yspan else 'y')
        else:axis=getattr(canvas,'_kb_axis','y')
        allowed=('Left','Right') if axis=='x' else ('Up','Down')
        label=getattr(canvas,'_kb_label',None)
        first=str(rows[0][4]['etiqueta'])
        selector=getattr(canvas,'_byot_metric_selector',None)
        if event.keysym=='Up' and selector is not None and (axis=='x' or label==first):
            canvas._kb_engaged=False;canvas.delete('byot_kb_focus')
            if canvas._kb_hide_tip:canvas._kb_hide_tip()
            selector.focus_force();return 'break'
        if event.keysym not in allowed:
            if canvas._kb_hide_tip is not None:canvas._kb_hide_tip()
            canvas._kb_engaged=False;canvas.delete('byot_kb_focus')
            if not move_to_card(canvas,event.keysym):paint()
            return 'break'
        labels=[str(t[4]['etiqueta']) for t in rows]
        i=labels.index(canvas._kb_label) if getattr(canvas,'_kb_label',None) in labels else 0
        delta=1 if event.keysym in ('Down','Right') else -1
        canvas._kb_label=labels[max(0,min(len(labels)-1,i+delta))]
        paint(True);return 'break'
    def enter(event):
        rows=canvas._kb_targets
        if not rows:
            selector=getattr(canvas,'_byot_metric_selector',None)
            if selector is not None:selector.focus_force()
            return 'break'
        if not getattr(canvas,'_kb_engaged',False):
            canvas._kb_engaged=True;paint(True);return 'break'
        labels=[str(t[4]['etiqueta']) for t in rows]
        i=labels.index(canvas._kb_label) if getattr(canvas,'_kb_label',None) in labels else 0
        canvas._kb_choose(rows[i][4]);return 'break'
    def exit_rank(event):
        if canvas._kb_hide_tip is not None:canvas._kb_hide_tip()
        canvas._kb_engaged=False;canvas.delete('byot_kb_focus');return 'break'
    canvas._kb_painter=paint
    if not getattr(canvas,'_kb_rank_bound',False):
        canvas._kb_rank_bound=True;canvas._kb_engaged=False
        canvas.bind('<FocusIn>',focus_in,add='+');canvas.bind('<FocusOut>',focus_out,add='+')
        for key in ('Left','Right','Up','Down'):canvas.bind('<KeyPress-'+key+'>',move,add='+')
        canvas.bind('<Return>',enter,add='+');canvas.bind('<space>',enter,add='+');canvas.bind('<Escape>',exit_rank,add='+')
    if canvas.focus_get()==canvas:canvas.after_idle(lambda:paint(True) if canvas.winfo_exists() else None)
