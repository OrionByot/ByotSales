"""Conserva la sección visible al cambiar filtros o geometría."""
class DashboardAnchor:
    def __init__(self,canvas,board):
        self.canvas=canvas
        self.board=board
        self.anchor=None
        self.pending=None
        self.release_job=None
        board.bind('<Configure>',self.queue,add='+')

    def remember(self):
        if not self.canvas.winfo_ismapped():return
        if self.release_job is not None:
            self.board.after_cancel(self.release_job)
            self.release_job=None
        if self.anchor is not None:
            self.queue()
            return
        y=max(0,self.canvas.canvasy(0))
        visible=[w for w in self.board.grid_slaves() if w.winfo_y()<=y<w.winfo_y()+w.winfo_height()]
        widget=max(visible,key=lambda w:w.winfo_y(),default=None)
        self.anchor=(widget,y-widget.winfo_y() if widget is not None else 0,y)
        self.queue()

    def forget(self):
        self.anchor=None
        if self.release_job is not None:
            self.board.after_cancel(self.release_job)
            self.release_job=None

    def _release(self):
        self.release_job=None
        self.anchor=None

    def queue(self,event=None):
        if self.pending is None:self.pending=self.board.after_idle(self._settle)

    def _settle(self):
        self.pending=self.board.after_idle(self._apply)

    def _apply(self):
        self.pending=None
        bounds=self.canvas.bbox('all')
        if not bounds:return
        top=self.canvas.canvasy(0)
        if self.anchor is not None:
            widget,offset,top=self.anchor
            if widget is not None and widget.winfo_exists():top=widget.winfo_y()+min(offset,max(0,widget.winfo_height()-1))
            # Geometry can arrive in several idle passes (wrapped labels, chart sizes).
            # Keep the same anchor until those passes settle or the user scrolls.
            if self.release_job is not None:self.board.after_cancel(self.release_job)
            self.release_job=self.board.after(120,self._release)
        self.canvas.configure(scrollregion=bounds)
        height=max(1,bounds[3]-bounds[1])
        top=max(0,min(top-bounds[1],height-self.canvas.winfo_height()))
        self.canvas.yview_moveto(top/height)


def capture_tree(tree):
    if not tree.winfo_ismapped():return None
    rows=tree.get_children()
    if not rows:return None
    index=min(len(rows)-1,round(tree.yview()[0]*len(rows)))
    return tree.set(rows[index],tree['columns'][0]),index


def restore_tree(tree,anchor):
    if anchor is None:return
    key,index=anchor
    rows=tree.get_children()
    if not rows:return
    first=tree['columns'][0]
    index=next((i for i,row in enumerate(rows) if tree.set(row,first)==key),min(index,len(rows)-1))
    tree.yview_moveto(index/len(rows))
