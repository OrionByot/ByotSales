from pathlib import Path
import tkinter as tk
class MarcaLogo(tk.Canvas):
 def __init__(self,parent,module):
  super().__init__(parent,width=44,height=36,highlightthickness=0,borderwidth=0)
  self.module=module;self.palette={'bg':'#f3f5f9','ink':'#17315b'};self.photo=None
  p=module.root/module.logo if module.logo else Path(__file__).with_name('ByotSales.png')
  if p and p.is_file():
   try:
    photo=tk.PhotoImage(master=self,file=str(p));self.photo=photo.subsample(max(1,(max(photo.width(),photo.height())+39)//40))
   except tk.TclError:pass
  if self.photo is None:
   try:self.photo=tk.PhotoImage(master=self,file=str(Path(__file__).with_name('ByotSales.png'))).subsample(2)
   except tk.TclError:pass
  self.bind('<Configure>',lambda e:self.paint());self.paint()
 def apply_palette(self,p):self.palette=p;self.paint()
 def paint(self):
  self.delete('all');self.configure(background=self.palette['bg'])
  w=max(44,self.winfo_width());h=max(36,self.winfo_height())
  if self.photo:self.create_image(w/2,h/2,image=self.photo)
  else:self.create_text(w/2,h/2,text=self.module.nombre[:2].upper(),fill=self.palette['ink'],font=('Segoe UI',12,'bold'))
