import tkinter as tk
from tkinter import ttk,filedialog,messagebox
from catalogo_portable import write_backup,sample
def tutorial(parent):
 w=tk.Toplevel(parent);w.title('Tutorial · ficha de productos y respaldo');w.transient(parent)
 from ventana_area import fit_window
 fit_window(w,parent,670,490)
 body=ttk.Frame(w,padding=20);body.pack(fill='both',expand=True)
 ttk.Label(body,text='Organiza tus ventas por producto',font=('Segoe UI',17,'bold')).pack(anchor='w',pady=(0,10))
 text=tk.Text(body,wrap='word',height=18,font=('Segoe UI',10));text.pack(fill='both',expand=True)
 text.insert('end',"""1. SKU: el código exacto del artículo debe coincidir con el reporte de ventas. En reportes Oechsle observados, Cód. OECHSLE y SKU Papá tienen 7 dígitos. Ejemplo ficticio: 0000001 (artículo) y 0000002 (SKU Papá). Copia literalmente el código del reporte; no es el modelo ni el EAN. Para otras fuentes usa su código exacto.
2. Ficha: descripción, marca, línea (CAMISA MC), modelo (MODELO-01), temporada, SKU Papá, precio y costo en céntimos.
3. Catálogo por SKU: categoría, modelo, talla (M) y color (AZUL). Las correcciones existentes en tu marca tienen prioridad.
4. Reglas: corrigen textos repetidos, por ejemplo el patrón CAMISA MC asigna la categoría CAMISA MC. Define campo, patrón, valor, modo y prioridad.
5. Tipos: mapeo oficial de SKU → categoría / modelo. No es un archivo de ventas.

Los respaldos JSON y Excel (.xlsx) incluyen exclusivamente las fichas, clasificaciones y tipos; no contiene cuentas, contraseñas, ventas, reportes, logos ni preferencias. Se puede importar al crear una marca o después desde la sección Importar y revisar. La importación comprueba que las ventas y los reportes no cambien.

La plantilla Excel contiene cuatro hojas: Productos, Catálogo, Reglas y Tipos. Conserva los encabezados exactos. SKU / Cód. OECHSLE, SKU Papá e ID deben ser texto para mantener ceros a la izquierda; precio y costo se expresan en céntimos (S/ 12.50 = 1250). Prioridad es un entero de 0 a 1000 y Activo es 1 o 0. No introduzcas fórmulas, macros ni enlaces externos.\n\nPuedes exportar el respaldo de una marca existente o guardar una plantilla editable con ejemplos ficticios.""")
 text.configure(state='disabled')
 def example():
  target=filedialog.asksaveasfilename(parent=w,defaultextension='.xlsx',initialfile='Plantilla-ByotSales-catalogo.xlsx',filetypes=[('Excel editable','*.xlsx'),('JSON portable','*.json')])
  if target:
   try:write_backup(target,sample());messagebox.showinfo('Ejemplo listo','Abre la plantilla en Excel o en un editor de texto, según el formato elegido.',parent=w)
   except (OSError,ValueError) as e:messagebox.showerror('Ejemplo',str(e),parent=w)
 ttk.Button(body,text='Guardar ejemplo de catálogo',command=example).pack(side='left',pady=8)
 ttk.Button(body,text='Cerrar',command=w.destroy).pack(side='right',pady=8)
