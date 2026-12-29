import tkinter as tk
from tkinter import ttk,filedialog,messagebox
from modulos_rtmoda import create
def dialog(root,old=None,welcome=False):
 w=tk.Toplevel(root);w.title('Configurar marca o módulo');w.withdraw();w.resizable(True,True);result=[]
 if root.winfo_viewable():w.transient(root)
 from ventana_area import fit_window
 footer=ttk.Frame(w,padding=(24,8,24,16));footer.pack(side='bottom',fill='x')
 viewport=ttk.Frame(w);viewport.pack(fill='both',expand=True)
 viewport.rowconfigure(0,weight=1);viewport.columnconfigure(0,weight=1)
 canvas=tk.Canvas(viewport,highlightthickness=0,background=ttk.Style(w).lookup('TFrame','background'));canvas.grid(row=0,column=0,sticky='nsew')
 scroll=ttk.Scrollbar(viewport,orient='vertical',command=canvas.yview);scroll.grid(row=0,column=1,sticky='ns')
 canvas.configure(yscrollcommand=scroll.set)
 body=ttk.Frame(canvas,padding=24);body_id=canvas.create_window(0,0,window=body,anchor='nw')
 def resize_body(event=None):
  canvas.configure(scrollregion=canvas.bbox('all'))
 def resize_canvas(event):
  canvas.itemconfigure(body_id,width=event.width);resize_body()
 def wheel(event):
  if canvas.yview()!=(0.0,1.0):canvas.yview_scroll(-int(event.delta/120),'units');return 'break'
 body.bind('<Configure>',resize_body);canvas.bind('<Configure>',resize_canvas);w.bind('<MouseWheel>',wheel,add='+')
 ttk.Label(body,text='Crea tu primera marca' if welcome else ('Editar marca o módulo' if old else 'Añadir marca o módulo'),font=('Segoe UI',18,'bold')).pack(anchor='w')
 ttk.Label(body,text='Cada marca tiene sus ventas, archivos y cuenta independientes.',wraplength=535).pack(anchor='w',pady=(5,12))
 name=tk.StringVar(value=old.nombre if old else '')
 source=tk.StringVar(value='oechsle' if old and old.portal_oechsle else 'excel')
 logo=tk.StringVar();logo_hint=tk.StringVar(value='ByotSales por defecto');logo_photo=[None];pct=tk.StringVar(value=str(old.porcentaje) if old else '100')
 mode=tk.StringVar(value='automatico' if old and old.automatico else 'manual')
 username=tk.StringVar();password=tk.StringVar();supplier_code=tk.StringVar(value=old.proveedor_codigo if old else '')
 schedule=tk.BooleanVar(value=bool(old and old.hora_programada));hour=tk.StringVar(value=old.hora_programada if old and old.hora_programada else '08:00')
 ttk.Label(body,text='Nombre de marca').pack(anchor='w');entry=ttk.Entry(body,textvariable=name);entry.pack(fill='x',pady=(0,8))
 row=ttk.Frame(body);row.pack(fill='x',pady=(0,8))
 ttk.Label(row,text='Participación (%)').pack(side='left');ttk.Entry(row,textvariable=pct,width=8).pack(side='left',padx=8)
 def choose_logo():
  selected=filedialog.askopenfilename(parent=w,filetypes=[('Logos','*.png *.jpg *.jpeg *.ico *.svg *.gif')])
  if not selected:return
  try:
   from logo_archivo import validate_logo
   from pathlib import Path
   p=validate_logo(selected);logo.set(selected);logo_hint.set(p.name[:24])
   from logo_archivo import thumbnail
   import tempfile,math
   with tempfile.TemporaryDirectory() as folder:
    preview=Path(folder)/'preview.png'
    if thumbnail(p,preview):
     original=tk.PhotoImage(master=w,file=str(preview))
     logo_photo[0]=original.subsample(max(1,math.ceil(max(original.width(),original.height())/42)))
     preview_label.configure(image=logo_photo[0]);logo_hint.set(p.name[:18])
    else:
     preview_label.configure(image='');logo_hint.set('Vista previa no disponible')
  except (OSError,ValueError,tk.TclError) as error:messagebox.showerror('Logo',str(error),parent=w)
 ttk.Button(row,text='Elegir logo',command=choose_logo).pack(side='left',padx=10)
 preview_label=ttk.Label(row);preview_label.pack(side='left')
 try:
  from pathlib import Path
  default_photo=tk.PhotoImage(master=w,file=str(Path(__file__).with_name('ByotSales.png'))).subsample(2)
  logo_photo[0]=default_photo;preview_label.configure(image=default_photo)
 except tk.TclError:pass
 ttk.Label(row,textvariable=logo_hint,wraplength=160).pack(side='left')
 catalog_hint=tk.StringVar(value='Sin respaldo (opcional)');catalog=[None]
 catalog_row=ttk.Frame(body);catalog_row.pack(fill='x',pady=(0,8))
 def choose_catalog():
  target=filedialog.askopenfilename(parent=w,filetypes=[('Catálogo ByotSales','*.json *.xlsx'),('Excel','*.xlsx'),('JSON','*.json')])
  if not target:return
  try:
   from catalogo_portable import read_backup,counts
   catalog[0]=read_backup(target);n=counts(catalog[0]);catalog_hint.set(str(n['productos'])+' fichas · '+str(n['reglas'])+' reglas')
  except (ValueError,OSError) as error:messagebox.showerror('Catálogo',str(error),parent=w)
 ttk.Button(catalog_row,text='Importar respaldo de catálogo',command=choose_catalog).pack(side='left')
 from catalogo_tutorial import tutorial
 ttk.Button(catalog_row,text='Tutorial',command=lambda:tutorial(w)).pack(side='left',padx=8)
 ttk.Label(catalog_row,textvariable=catalog_hint).pack(side='left')
 source_box=ttk.LabelFrame(body,text='Fuente de ventas',padding=10);source_box.pack(fill='x',pady=(0,8))
 for label,value in [('Excel comercial compatible','excel'),('Oechsle (reporte comparativo)','oechsle')]:
  button=ttk.Radiobutton(source_box,text=label,variable=source,value=value);button.pack(anchor='w')
  if old:button.state(['disabled'])
 modes=ttk.LabelFrame(body,text='¿Cómo actualizarás las ventas?',padding=10);modes.pack(fill='x',pady=(0,8))
 ttk.Radiobutton(modes,text='Manual · subir archivos desde mi equipo',variable=mode,value='manual').pack(anchor='w')
 auto_button=ttk.Radiobutton(modes,text='Automática · descargar desde Oechsle con mi cuenta',variable=mode,value='automatico');auto_button.pack(anchor='w')
 description=tk.StringVar();ttk.Label(modes,textvariable=description,wraplength=510).pack(anchor='w',pady=(5,0))
 credentials=ttk.LabelFrame(body,text='Cuenta de descarga · segura y local',padding=10)
 ttk.Label(credentials,text='Correo electrónico').grid(row=0,column=0,sticky='w')
 ttk.Entry(credentials,textvariable=username,width=30).grid(row=1,column=0,padx=(0,10),sticky='ew')
 ttk.Label(credentials,text='Contraseña').grid(row=0,column=1,sticky='w')
 ttk.Entry(credentials,textvariable=password,show='•',width=27).grid(row=1,column=1,sticky='ew')
 ttk.Label(credentials,text='Guardada únicamente en el Administrador de credenciales de Windows.',wraplength=515).grid(row=2,column=0,columnspan=2,sticky='w',pady=(5,0))
 ttk.Label(credentials,text='Código del proveedor (si hay más de uno)').grid(row=3,column=0,sticky='w',pady=(5,0))
 ttk.Entry(credentials,textvariable=supplier_code,width=27).grid(row=3,column=1,sticky='ew',pady=(5,0))
 sched=ttk.Frame(credentials);sched.grid(row=4,column=0,columnspan=2,sticky='w',pady=(5,0))
 ttk.Checkbutton(sched,text='Programar descarga diaria mientras esté abierto',variable=schedule).pack(side='left')
 hour_entry=ttk.Entry(sched,textvariable=hour,width=7);hour_entry.pack(side='left',padx=7)
 def sync(*_):
  compatible=source.get()=='oechsle'
  auto_button.state(['!disabled' if compatible else 'disabled'])
  if not compatible and mode.get()=='automatico':mode.set('manual')
  active=compatible and mode.get()=='automatico'
  if active:
   credentials.pack(fill='x',pady=(0,8))
   description.set('Descarga con un clic. La carga manual seguirá disponible.')
  else:
   credentials.pack_forget()
   description.set('Puedes activar la descarga automática desde la configuración más tarde.' if compatible else 'No hay un conector automático para este tipo de Excel.')
  hour_entry.state(['!disabled' if schedule.get() else 'disabled'])
 def accept():
  try:
   if logo.get():
    from logo_archivo import validate_logo
    validate_logo(logo.get())
   automatic=mode.get()=='automatico'
   if automatic and bool(username.get().strip())!=bool(password.get()):raise ValueError('Completa el correo y la contraseña.')
   credential=(username.get(),password.get()) if automatic and username.get().strip() else None
   result.append(create(name.get(),source.get(),logo.get(),pct.get(),old,automatic=automatic,credential=credential,hora=hour.get().strip() if automatic and schedule.get() else '',proveedor_codigo=supplier_code.get() if automatic else '',catalog_backup=catalog[0]))
   password.set('');w.destroy()
  except (OSError,ValueError,RuntimeError,tk.TclError) as err:messagebox.showerror('Marca',str(err),parent=w)
 actions=footer
 ttk.Button(actions,text='Guardar' if old else 'Crear marca',command=accept).pack(side='right')
 ttk.Button(actions,text='Cancelar',command=w.destroy).pack(side='right',padx=8)
 for v in (mode,source,schedule):v.trace_add('write',sync)
 sync();w.update_idletasks()
 fit_window(w,root,max(650,body.winfo_reqwidth()+28),body.winfo_reqheight()+footer.winfo_reqheight()+16,(540,350))
 w.deiconify();w.grab_set();entry.focus_set();root.wait_window(w);return result[0] if result else None
