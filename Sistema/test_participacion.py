"""Public regression for card-local participation configuration."""
import json,tempfile,tkinter as tk,unittest
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch
from contextlib import ExitStack

import app
import modulos_rtmoda as registry
from detalles import bind_card
from panel import draw_summary
from participacion import split_cents
from visual import visual_class

class ParticipationTests(unittest.TestCase):
    def setUp(self):
        self.stack=ExitStack();self.addCleanup(self.stack.close)
        self.tmp=Path(self.stack.enter_context(tempfile.TemporaryDirectory()))
        self.a=registry.Modulo('sample-a','Fictitious A','A','a',portal_oechsle=True,porcentaje=100,automatico=True,proveedor_codigo='1234')
        self.b=registry.Modulo('sample-b','Fictitious B','B','b',portal_oechsle=True,porcentaje=42)
        for key,value in dict(INSTALL=self.tmp,REGISTRY=self.tmp/'marcas.json',MODULOS=[self.a,self.b],INDEX={self.a.id:self.a,self.b.id:self.b}).items():
            self.stack.enter_context(patch.object(registry,key,value))
        for key in ('MODULE','EXCEL_COMERCIAL','ROOT','DB'):
            self.stack.enter_context(patch.object(app,key,getattr(app,key)))
        app.activate_module(self.a);registry.save()

    def test_only_selected_brand_and_persistence(self):
        updated=registry.set_percentage(self.a.id,'73,5')
        self.assertEqual(updated,replace(self.a,porcentaje=73.5))
        self.assertEqual(registry.INDEX[self.b.id],self.b)
        registry.refresh()
        self.assertEqual(registry.INDEX[self.a.id],updated)
        self.assertEqual(registry.INDEX[self.b.id],self.b)
        app.activate_module(updated)
        self.assertEqual(split_cents(10001),(7351,2650))
        self.assertEqual(split_cents(-10001),(-7351,-2650))

    def test_validation_and_failed_save(self):
        before=registry.REGISTRY.read_bytes()
        for value in ('NaN','inf','-1','101','','bad'):
            with self.assertRaises(ValueError):registry.set_percentage(self.a.id,value)
        with patch.object(registry,'save',side_effect=OSError('fixture')):
            with self.assertRaises(OSError):registry.set_percentage(self.a.id,73)
        self.assertEqual(registry.INDEX[self.a.id],self.a)
        self.assertEqual(registry.REGISTRY.read_bytes(),before)
        self.assertEqual(registry.validate_percentage('0'),0)
        self.assertEqual(registry.validate_percentage('100'),100)

    def test_right_click_recalculates_and_cancel_preserves(self):
        root=tk.Tk();self.addCleanup(root.destroy);root.geometry('480x300')
        class Owner:
            configure_participation=visual_class(app.App).configure_participation
            module=self.a
            excel_comercial=False
            def connection_busy(self):return False
            def refresh(self):
                self.result=split_cents(10001)
                self.refreshes+=1
                return True
        o=Owner();o.root=root;o.refreshes=0
        card=tk.Frame(root);card.pack(fill='both',expand=True)
        title=tk.Frame(card);title.pack(fill='x')
        canvas=tk.Canvas(card);canvas.pack(fill='both',expand=True)
        bind_card(card,lambda:('Title','Details'),on_configure=o.configure_participation)
        root.update()
        with patch('tkinter.simpledialog.askstring',return_value=None):
            canvas.event_generate('<Button-3>',x=10,y=10);root.update()
        self.assertEqual(o.refreshes,0);self.assertEqual(o.module,self.a)
        with patch('tkinter.simpledialog.askstring',side_effect=['101','73,5']),patch('tkinter.messagebox.showerror') as error:
            canvas.event_generate('<Button-3>',x=10,y=10);root.update()
        self.assertEqual(error.call_count,1)
        self.assertEqual(o.refreshes,1);self.assertEqual(o.result,(7351,2650))
        self.assertEqual(app.MODULE.porcentaje,73.5)
        self.assertEqual(registry.INDEX[self.b.id],self.b)
        draw_summary(canvas,'share',dict(participacion_porcentaje=73.5,participacion_importe=73.51,resto_importe=26.50,participacion_por_unidad=7.35))
        self.assertIn('73.5%',canvas.itemcget(canvas.find_withtag('summary_title')[0],'text'))
        other=tk.Frame(root);bind_card(other,lambda:('Sales','Details'))
        self.assertFalse(other.bind('<Button-3>'))

if __name__=='__main__':unittest.main()
