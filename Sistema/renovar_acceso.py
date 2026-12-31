"""Local credential renewal; no portal secrets are included in reports or logs."""
import tkinter as tk
from tkinter import ttk,messagebox

KINDS={'password','email','credentials','missing'}

class MissingOechsleAccount(ValueError): pass

def required_fields(kind,also_other=False):
    if kind not in KINDS:raise ValueError('Motivo de acceso no válido')
    if kind=='password':return ('email','password') if also_other else ('password',)
    if kind=='email':return ('email','password') if also_other else ('email',)
    return ('email','password')

def replacement(kind,existing,email,password,also_other=False):
    fields=required_fields(kind,also_other)
    existing=existing or {}
    user=email.strip() if 'email' in fields else existing.get('usuario','')
    key=password if 'password' in fields else existing.get('clave','')
    if not user or not key:raise ValueError('Completa los campos solicitados.')
    return user,key

def show_renewal(owner,kind,retry=None):
    if kind not in KINDS:return
    previous=getattr(owner,'credential_dialog',None)
    if previous is not None and previous.winfo_exists():previous.lift();return
    root=owner.root;module=owner.module
    w=tk.Toplevel(root);owner.credential_dialog=w
    w.title('Actualizar acceso a Oechsle');w.transient(root);w.resizable(False,False)
    box=ttk.Frame(w,padding=18);box.pack(fill='both',expand=True)
    title={'password':'Actualiza tu contraseña','email':'Actualiza tu correo','credentials':'Revisa tus credenciales','missing':'Configura tu acceso'}[kind]
    detail={'password':'Oechsle indicó que la contraseña es incorrecta o venció.',
            'email':'Oechsle indicó que no reconoce el correo o usuario.',
            'credentials':'Oechsle rechazó el acceso sin indicar cuál de los dos datos es incorrecto.',
            'missing':'Todavía no hay una cuenta guardada para esta marca.'}[kind]
    ttk.Label(box,text=title,font=('Segoe UI',16,'bold')).pack(anchor='w')
    ttk.Label(box,text=module.nombre+' · '+detail,wraplength=390).pack(fill='x',pady=(6,12))
    email=tk.StringVar(value=owner.account_user.get() if hasattr(owner,'account_user') else '')
    password=tk.StringVar()
    also=tk.BooleanVar(value=False)
    form=ttk.Frame(box);form.pack(fill='x')
    email_row=ttk.Frame(form);ttk.Label(email_row,text='Correo de Oechsle').pack(anchor='w')
    email_entry=ttk.Entry(email_row,textvariable=email,width=44);email_entry.pack(fill='x',pady=(3,8))
    password_row=ttk.Frame(form);ttk.Label(password_row,text='Nueva contraseña').pack(anchor='w')
    password_entry=ttk.Entry(password_row,textvariable=password,show='•',width=44);password_entry.pack(fill='x',pady=(3,8))
    def fields():
        for row in (email_row,password_row):row.pack_forget()
        names=required_fields(kind,also.get())
        if 'email' in names:email_row.pack(fill='x')
        if 'password' in names:password_row.pack(fill='x')
        else:password.set('')
        return names
    names=fields()
    if kind in ('password','email'):
        ttk.Checkbutton(box,text='Cambiar también '+('el correo' if kind=='password' else 'la contraseña'),variable=also,command=fields).pack(anchor='w',pady=(0,7))
    ttk.Label(box,text='Se guarda únicamente en el Administrador de credenciales de Windows. Los reportes anteriores se conservan.',wraplength=390).pack(fill='x',pady=(5,9))
    error=tk.StringVar();ttk.Label(box,textvariable=error,foreground='#a02e3c',wraplength=390).pack(fill='x')
    actions=ttk.Frame(box);actions.pack(fill='x',pady=(10,0))
    def close():
        password.set('')
        try:w.grab_release()
        except tk.TclError:pass
        if w.winfo_exists():w.destroy()
        owner.credential_dialog=None
    def save():
        if owner.module.id!=module.id or owner.connection_busy():
            error.set('Espera a que termine la operación en curso.');return
        from cuenta_windows import leer,guardar
        try:
            # Read the existing local credential only if one field must be retained.
            fields_needed=required_fields(kind,also.get())
            existing=leer(module.id,module.legacy and not module.carpeta) if len(fields_needed)==1 else None
            user,key=replacement(kind,existing,email.get(),password.get(),also.get())
            guardar(user,key,module.id)
        except ValueError:
            error.set('Completa los campos solicitados o elige cambiar ambos.');return
        except OSError:
            error.set('Windows no permitió guardar el acceso. No se modificaron los reportes.');return
        finally:
            if 'key' in locals():key=None
            if 'existing' in locals():existing=None
        if hasattr(owner,'account_user'):owner.account_user.set(user)
        if hasattr(owner,'account_password'):owner.account_password.set('')
        if hasattr(owner,'account_status'):owner.account_status.set('Cuenta guardada en Windows. Pendiente de validar al conectar.')
        owner.status.set('Credenciales actualizadas. '+('Reintentando conexión.' if retry else 'Pulsa Actualizar Oechsle.'))
        close()
        if retry:root.after_idle(retry)
    ttk.Button(actions,text='Cancelar',command=close).pack(side='right')
    ttk.Button(actions,text='Guardar y reintentar' if retry else 'Guardar',command=save).pack(side='right',padx=7)
    w.protocol('WM_DELETE_WINDOW',close);w.bind('<Escape>',lambda _:close())
    w.bind('<Return>',lambda _:save())
    w.update_idletasks()
    x=root.winfo_rootx()+max(0,(root.winfo_width()-w.winfo_reqwidth())//2)
    y=root.winfo_rooty()+max(0,(root.winfo_height()-w.winfo_reqheight())//2)
    w.geometry(f'+{x}+{y}');w.grab_set();w.lift()
    (email_entry if 'email' in names else password_entry).focus_set()
