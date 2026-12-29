"""Declarative navigation tree. Brand data remains isolated; pages reuse its DB."""
from dataclasses import dataclass
import importlib.util
import tkinter as tk
from tkinter import ttk


@dataclass(frozen=True)
class PageSpec:
    id: str
    title: str
    frame: str
    notebook_tab: str = ''
    portal_only: bool = False


@dataclass(frozen=True)
class ModuleSpec:
    id: str
    title: str
    pages: tuple[PageSpec, ...]
    available: bool = True
    enabled: bool = False


# A future module is registered here with real page factories/routes.
# Nothing is exposed as usable if it has no implementation.
MODULES = (
    ModuleSpec('ventas', 'Ventas', (
        PageSpec('resumen', 'Panel visual', 'view', 'Panel visual'),
        PageSpec('variacion', 'Variación de ventas', 'view', 'Variación de ventas', True),
        PageSpec('detalle', 'Detalle por periodo', 'view', 'Detalle por periodo'),
        PageSpec('calidad', 'KPI y calidad', 'view', 'KPI y calidad'),
        PageSpec('rankings', 'Rankings completos', 'view', 'Rankings completos'),
        PageSpec('importar', 'Importar ventas', 'imports'),
        PageSpec('descargas', 'Descargas diarias', 'auto', portal_only=True),
    )),
    ModuleSpec('catalogo', 'Catálogo', (
        PageSpec('fichas', 'Catálogo', 'catalog'),
    )),
    ModuleSpec('inventario', 'Inventario', (), available=False),
)


def brand_tree(brand):
    """Resolve modules and supported pages against each brand's data source."""
    return tuple(ModuleSpec(m.id, m.title, tuple(
        p for p in m.pages if not p.portal_only or not brand.excel_comercial
    ), m.available, m.id in brand.modulos_activos) for m in MODULES)


class BrandNavigation:
    """Compact menu tree, with selected page shown as a breadcrumb."""
    def __init__(self, owner, parent, settings_parent):
        self.owner = owner
        self.tree = brand_tree(owner.module)
        self.menus = []
        self.current_module = None
        self.module_text = tk.StringVar(value='Ventas')
        self.page_text = tk.StringVar(value='Panel visual')
        self.visible_pages = tuple(p for m in self.tree if m.enabled and m.available for p in m.pages)
        # One native tab strip per active module; the internal content notebooks
        # switch views without exposing extra navigation.
        self.page_strip = ttk.Notebook(owner.frame, height=1, takefocus=True)
        owner.root._byot_page_strip=self.page_strip
        self.page_routes = {}
        self.active_page_id = None
        self.page_strip.bind('<<NotebookTabChanged>>', self.on_page_tab, add='+')
        add = ttk.Menubutton(parent, text='+ Módulo', style='Compact.TMenubutton')
        add.pack(side='left', padx=(0,3))
        self.add_menu = self.menu(add)
        add.configure(menu=self.add_menu)
        for module in self.tree:
            if module.enabled and module.available:
                self.add_menu.add_command(label=module.title+' (activo)', state='disabled')
            elif not module.available:
                self.add_menu.add_command(label=module.title+' (próximamente)', state='disabled')
            else:
                self.add_menu.add_command(label='Añadir '+module.title, command=lambda m=module:self.enable(m))
        settings = ttk.Menubutton(settings_parent, text='Configuración', style='Compact.TMenubutton')
        settings.pack(side='right', padx=(0,4))
        self.settings_menu = self.menu(settings)
        settings.configure(menu=self.settings_menu)
        from catalogo_tutorial import tutorial
        self.settings_menu.add_command(label='Editar marca',command=owner.edit_module)
        self.settings_menu.add_command(label='Importar respaldo',command=owner.import_portable_catalog)
        self.settings_menu.add_command(label='Exportar respaldo',command=owner.export_portable_catalog)
        self.settings_menu.add_command(label='Tutorial',command=lambda:tutorial(owner.root))
        self.settings_menu.add_separator()
        self.settings_menu.add_cascade(label='Apariencia',menu=owner.appearance_menus[0])
        self.settings_menu.add_separator()

        if importlib.util.find_spec('actualizaciones') is not None:
            from actualizaciones import install
            install(owner, self.settings_menu)
        owner.tabs.bind('<<NotebookTabChanged>>', self.sync, add='+')
        if hasattr(owner, 'pages'):
            owner.pages.bind('<<NotebookTabChanged>>', self.sync, add='+')
        self.sync()

    def enable(self, module):
        if not module.available or not module.pages or self.owner.connection_busy():
            return
        if not all(hasattr(self.owner, page.frame) for page in module.pages):
            raise RuntimeError('Módulo sin vistas implementadas')
        from modulos_rtmoda import enable_module
        enabled = enable_module(self.owner.module.id, module.id)
        self.owner.change_brand(enabled.id, force=True)

    def menu(self, parent):
        menu = tk.Menu(parent, tearoff=False)
        self.menus.append(menu)
        return menu

    def open(self, page):
        owner = self.owner
        frame = getattr(owner, page.frame)
        owner.tabs.select(frame)
        if page.notebook_tab and hasattr(owner, 'pages'):
            for tab in owner.pages.tabs():
                if owner.pages.tab(tab, 'text') == page.notebook_tab:
                    owner.pages.select(tab)
                    break
        self.sync()

    def on_page_tab(self, event=None):
        page = self.page_routes.get(self.page_strip.select())
        if page and page.id != self.active_page_id:
            self.open(page)

    def sync_tab_strip(self, module_id, pages, page):
        self.active_page_id = page.id
        if self.current_module != module_id:
            for child in self.page_strip.winfo_children():
                child.destroy()
            self.page_routes.clear()
            for item in pages:
                frame = ttk.Frame(self.page_strip, height=1)
                self.page_strip.add(frame, text=item.title)
                self.page_routes[str(frame)] = item
            self.current_module = module_id
        selected = next((tab for tab, item in self.page_routes.items() if item.id == page.id), None)
        if selected and self.page_strip.select() != selected:
            self.page_strip.select(selected)
        if len(pages)>1:
            if not self.page_strip.winfo_manager():
                self.page_strip.pack(fill='x', before=self.owner.tabs, padx=10, pady=(0,2))
        else:
            self.page_strip.pack_forget()

    def sync(self, event=None):
        owner = self.owner
        selected = owner.tabs.select()
        selected_page = owner.pages.tab(owner.pages.select(), 'text') if hasattr(owner, 'pages') and owner.pages.select() else ''
        for module in self.tree:
            if not (module.available and module.enabled):continue
            for page in module.pages:
                if str(getattr(owner, page.frame)) == selected and (not page.notebook_tab or page.notebook_tab == selected_page):
                    if page.frame=='catalog' and self.active_page_id!=page.id and hasattr(owner,'catalog_editor'):owner.catalog_editor.refresh_if_changed()
                    self.module_text.set(module.title)
                    self.page_text.set(page.title)
                    self.sync_tab_strip('brand', self.visible_pages, page)
                    return
