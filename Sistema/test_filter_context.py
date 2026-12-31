import unittest
from filtros import card_filter_context,context_caption,context_detail,chart_scopes

class FilterContextTests(unittest.TestCase):
    def test_unfiltered(self):
        self.assertEqual(card_filter_context({'linea':'Todas','tienda':()}),[])
    def test_drill(self):
        filters={'linea':('PANTALON DRILL',)}
        for key in ('modelo','tienda','color','talla',None):
            self.assertEqual(context_caption(card_filter_context(filters,key)),'PANTALON DRILL')
        self.assertFalse(card_filter_context(filters,'linea'))
    def test_multiple_and_advanced(self):
        f={'modelo':('BENTO','BOSEL'),'linea':'PANTALON DRILL','tienda':('SALAVERRY','SAN BORJA'),'temporada':'PV26'}
        for key in ('linea','modelo','tienda','color','talla'):
            actual=card_filter_context(f,key)
            expected={k for k,v in f.items() if k!=key}
            from filtros import FILTER_LABELS
            self.assertEqual({label for label,values in actual},{FILTER_LABELS[k] for k in expected})
        self.assertIn('BENTO, BOSEL',context_detail(card_filter_context(f)))
