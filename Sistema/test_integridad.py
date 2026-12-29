"""Non-private regression tests for data, compression and aggregation."""
import base64,gzip,json,sqlite3,tempfile,unittest
from pathlib import Path
from app import initialize_sales_schema,install_query_indexes,aggregate
from clasificacion import migrate,Classifier,reclassify,import_reviewed_csv
from filtros import sql_filters
from panel import ranking_rows
from precio_ventas import precio_positivo,precios_positivos
from lectura_temporal import read_pass
from curva_anual import choose
from informe_interactivo import pack_payload,write_report,html_size_message

class IntegrityTests(unittest.TestCase):
    def setUp(self):
        self.db=sqlite3.connect(':memory:');self.db.row_factory=sqlite3.Row
        initialize_sales_schema(self.db);migrate(self.db);install_query_indexes(self.db)
        for i,day in enumerate(('2026-01-01','2026-01-02'),1):
            self.db.execute("INSERT INTO reports(id,hash,archivo,inicio,fin,base_inicio,base_fin,importado,conciliado) VALUES(?,?,?,?,?,?,?,?,1)",
                (i,'hash'+str(i),'ficticio',day,day,day.replace('2026','2025'),day.replace('2026','2025'),day))
        entries=[
           (1,'001','Polo MC Modelo A Negro M','Tienda A','POLO MC','A','M','NEGRO',2,3,2000,3000,'Revisar'),
           (2,'001','Polo MC Modelo A Negro M','Tienda A','POLO MC','A','M','NEGRO',-1,-1,-1000,-500,'Revisar'),
           (1,'002','Polo MC Modelo B Azul L','Tienda B','POLO MC','B','L','AZUL',1,2,900,2000,'Revisar'),
           (1,'003','Pantalon Modelo C 32','Tienda A','PANTALON','C','32','Sin clasificar',0,0,0,0,'Revisar')]
        self.db.executemany('INSERT INTO ventas VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)',entries)
        self.db.commit()
    def tearDown(self):self.db.close()
    def test_rankings_match_reference_per_dimension(self):
        groups=ranking_rows(self.db,[1,2],{},True)
        for key,rows in groups.items():
            self.assertEqual({r['etiqueta']:r for r in rows},
                             {r['etiqueta']:r for r in ranking_rows(self.db,[1,2],{},True,only={key})[key]})
            self.assertAlmostEqual(sum(r['total'] for r in rows),19)
            self.assertAlmostEqual(sum(r['unidades'] for r in rows),2)
    def test_combined_prices_match_old_algorithm(self):
        where='v.report_id IN (?,?)';args=[1,2]
        self.assertEqual(precios_positivos(self.db,where,args),(precio_positivo(self.db,where,args),precio_positivo(self.db,where,args,'base_')))
    def test_read_cache_does_not_share_mutable_rows(self):
        with read_pass(self.db):
            a=aggregate(self.db,'2026-01-01','2026-01-02','A\u00f1o')
            expected=a[0]['soles'];a[0]['soles']=-123
            b=aggregate(self.db,'2026-01-01','2026-01-02','A\u00f1o')
            self.assertEqual(b[0]['soles'],expected)
    def test_reclassify_repairs_every_matching_row(self):
        reclassify(self.db,skus=['001'])
        expected=tuple(self.db.execute('SELECT categoria,modelo,talla,color,revision FROM ventas WHERE sku=? LIMIT 1',('001',)).fetchone())
        original=tuple(self.db.execute('SELECT SUM(centimos),SUM(unidades) FROM ventas').fetchone())
        self.db.execute("UPDATE ventas SET modelo='ERROR' WHERE sku='001' AND report_id=2")
        self.assertGreater(reclassify(self.db,skus=['001']),0)
        self.assertTrue(all(tuple(r)==expected for r in self.db.execute("SELECT categoria,modelo,talla,color,revision FROM ventas WHERE sku='001'")))
        self.assertEqual(tuple(self.db.execute('SELECT SUM(centimos),SUM(unidades) FROM ventas').fetchone()),original)
    def test_reviewed_csv_only_changes_edited_field(self):
        row=dict(self.db.execute("SELECT sku,categoria,modelo,talla,color FROM ventas WHERE sku='001' LIMIT 1").fetchone())
        self.assertEqual(import_reviewed_csv(self.db,[row]),0)
        self.assertEqual(self.db.execute('SELECT COUNT(*) FROM catalogo').fetchone()[0],0)
        import_reviewed_csv(self.db,[dict(row,modelo='MODELO NUEVO')])
        m=self.db.execute("SELECT categoria,modelo,talla,color FROM catalogo WHERE sku='001'").fetchone()
        self.assertEqual(tuple(m),('','MODELO NUEVO','',''))
        self.assertTrue(all(r[0]=='MODELO NUEVO' for r in self.db.execute("SELECT modelo FROM ventas WHERE sku='001'")))
    def test_interval_scheduling_avoids_overlapping_dates(self):
        pool=[dict(id=1,source='base',inicio='2025-01-01',fin='2025-01-03'),
              dict(id=2,source='actual',inicio='2025-01-01',fin='2025-01-01'),
              dict(id=3,source='actual',inicio='2025-01-02',fin='2025-01-03')]
        rows,covered=choose(pool,'2025-01-01','2025-01-03','A\u00f1o')
        self.assertEqual(covered,3);self.assertEqual([x['id'] for x in rows],[2,3])
    def test_payload_roundtrip_and_script_escape(self):
        for data in ({'x':'</script>&'}, {'rows':[['SKU ficticio','descripci\u00f3n',i%3] for i in range(5000)]}):
            kind,payload=pack_payload(data)
            decoded=gzip.decompress(base64.b64decode(payload)).decode('utf8') if kind=='gzip-base64' else payload
            self.assertEqual(json.loads(decoded),data);self.assertNotIn('</script>',payload)
        with tempfile.TemporaryDirectory() as d:
            target=Path(d)/'report.html';write_report(target,{'rows':[['X']]*1000},'adaptable')
            self.assertLess(target.stat().st_size,10_000_000);self.assertIn('MB',html_size_message(target))
if __name__=='__main__':unittest.main()
