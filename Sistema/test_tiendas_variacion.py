import unittest
from tiendas_grafico import variation_sort_key,measures
class StoreVariationTests(unittest.TestCase):
    def test_visual_order(self):
        vals=[1835.92,-1152.13,1561.57,-105.50,147.71,0,337.63,None,-759.66]
        rows=[{'etiqueta':str(i),'store_value':v} for i,v in enumerate(vals)]
        self.assertEqual([r['store_value'] for r in sorted(rows,key=variation_sort_key)],
                         [-1152.13,-759.66,-105.50,0,147.71,337.63,1561.57,1835.92,None])
    def test_metrics(self):
        rows=[dict(etiqueta=str(i),total=v,base=10,unidades=v,base_unidades=10,comparable=True) for i,v in enumerate([18,5,10,12,9])]
        for metric in ('Soles','Unidades'):
            self.assertEqual([float(r['store_value']) for r in measures(rows,'Variación · '+metric)],[-5,-1,0,2,8])
            self.assertEqual([float(r['store_value']) for r in measures(rows,'Participación · '+metric)],[18,12,10,9,5])
