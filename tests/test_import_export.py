import unittest
from decimal import Decimal
from construct_intelligence.import_export import import_cost_csv, export_cost_csv

class CSVTests(unittest.TestCase):
    def test_mapping_and_decimals(self):
        text='Code,CCY,Budget,Spent,PO\nX1,EGP,10.25,2,8'
        rows=import_cost_csv(text, {'project_id':'Code','currency':'CCY','approved_budget':'Budget','actual_cost':'Spent','committed_cost':'PO'})
        self.assertEqual(rows[0]['approved_budget'],Decimal('10.25'))
    def test_nonfinite_rejected(self):
        with self.assertRaises(ValueError): import_cost_csv('project_id,currency,approved_budget,actual_cost,committed_cost\nP,EGP,NaN,1,2')
    def test_negative_rejected(self):
        with self.assertRaises(ValueError): import_cost_csv('project_id,currency,approved_budget,actual_cost,committed_cost\nP,EGP,10,-1,2')
    def test_utf8_bom_header_supported(self):
        rows=import_cost_csv('\ufeffproject_id,currency,approved_budget,actual_cost,committed_cost\nP,EGP,10,1,2')
        self.assertEqual(rows[0]['project_id'],'P')
    def test_more_than_two_decimal_places_rejected(self):
        with self.assertRaises(ValueError): import_cost_csv('project_id,currency,approved_budget,actual_cost,committed_cost\nP,EGP,10.001,1,2')
    def test_formula_injection(self):
        csv=export_cost_csv([{'project_id':'  =1+1','currency':'EGP','approved_budget':'1','actual_cost':'0','committed_cost':'0'}])
        self.assertIn("'  =1+1",csv)
    def test_csv_quoting(self):
        csv=export_cost_csv([{'project_id':'P,1','currency':'EGP','approved_budget':'1','actual_cost':'0','committed_cost':'0'}])
        self.assertIn('"P,1"',csv)

    def test_duplicate_headers_rejected(self):
        with self.assertRaises(ValueError): import_cost_csv('project_id,currency,approved_budget,actual_cost,actual_cost\nP,EGP,10,1,2')
    def test_column_count_mismatch_rejected(self):
        with self.assertRaises(ValueError): import_cost_csv('project_id,currency,approved_budget,actual_cost,committed_cost\nP,EGP,10,1,2,EXTRA')
    def test_duplicate_mapping_rejected(self):
        mapping={'project_id':'A','currency':'A','approved_budget':'C','actual_cost':'D','committed_cost':'E'}
        with self.assertRaises(ValueError): import_cost_csv('A,C,D,E\nP,10,1,2',mapping)

if __name__=='__main__': unittest.main()
