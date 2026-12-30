"""Regression: rendering a model window must not require the main dashboard dates."""
import sqlite3, tkinter as tk, unittest, traceback
from app import App, initialize_sales_schema
from analisis_modelo import ModelWindow, METRICS
from filtro_visual import FilterVar
from temas import PALETTES
from visual import visual_class

class ModelWindowTests(unittest.TestCase):
    def test_model_charts_and_filters(self):
        db=sqlite3.connect(':memory:');self.addCleanup(db.close);db.row_factory=sqlite3.Row
        initialize_sales_schema(db)
        for i,day in enumerate(('2026-01-01','2026-01-02'),1):
            db.execute('INSERT INTO reports(id,hash,archivo,inicio,fin,base_inicio,base_fin,importado,conciliado) VALUES(?,?,?,?,?,?,?,?,1)',(i,'hash'+str(i),'fixture',day,day,day.replace('2026','2025'),day.replace('2026','2025'),day))
            db.execute('INSERT INTO ventas VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)',(i,str(i),'Polo modelo A','Tienda '+str(i),'POLO MC','A','M' if i==1 else 'L','NEGRO' if i==1 else 'AZUL',2,3,2000,3000,'Revisar'))
        db.commit()
        root=tk.Tk();self.addCleanup(root.destroy);root.withdraw();errors=[]
        root.report_callback_exception=lambda *args:errors.append(''.join(traceback.format_exception(*args)))
        class Owner:
            draw_trend=visual_class(App).draw_trend
            def report_months(self):return None
        owner=Owner();owner.root=root;owner.db=db;owner.start=tk.StringVar(root,value='2026-01-01');owner.end=tk.StringVar(root,value='2026-01-02');owner.filters={'modelo':FilterVar(root,value='A')};owner.rankings={};owner.active_palette=PALETTES['Oscuro'];owner.excel_comercial=False
        w=ModelWindow(owner);w.win.withdraw()
        def check():
            root.update_idletasks();self.assertFalse(errors,errors)
            for canvas in (w.trend,*w.canvases.values()):self.assertGreater(len(canvas.find_all()),0)
        check();self.assertTrue(w.tree.get_children());totals=(w.kpis['ventas'],w.kpis['unidades']);self.assertEqual(totals,(40,4))
        for metric in METRICS:
            w.metric.set(metric)
            for var in w.rank_metrics.values():var.set(metric)
            w.redraw();check()
        w.grain.set('Mes');w.refresh_model_curve();check()
        w.chart_filter('color','NEGRO');check();self.assertEqual(w.kpis['unidades'],2)
        w.clear_filters();check();self.assertEqual((w.kpis['ventas'],w.kpis['unidades']),totals)
        w.pages.select(w.moves_page);w.render_movements();root.update_idletasks();self.assertTrue(w.moves_tree.get_children());self.assertFalse(errors,errors)

if __name__=='__main__':unittest.main()
