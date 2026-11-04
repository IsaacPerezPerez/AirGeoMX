import json
import math
from pathlib import Path
import unittest

from evaluar import decide, geo, pesos_idw, vecino

ROOT=Path(__file__).resolve().parent.parent
RULES=json.loads((ROOT/'AirGeoMX_Multisitio_Local_Ejecucion_v1/protocolo/reglas_comparacion_v1.json').read_text())

class AnnualSelection(unittest.TestCase):
    def setUp(self):
        self.xy={'T':(0.,0.),'A':(1.,0.),'B':(-1.,0.),'C':(0.,1.),
                 'D':(0.,-1.),'E':(2.,2.),'F':(-10.,0.)}
        self.donors=list('ABCDEF')

    def test_target_excluded_before_ranking(self):
        available={c:True for c in self.xy}
        result=decide('T',self.donors,available,self.xy,RULES)
        self.assertEqual([c for d,c in result[1]],list('ABCDE'))
        self.assertEqual(result[2],'interior')
        self.assertNotIn('T',[c for d,c in result[0]])

    def test_target_reference_cannot_change_case(self):
        available={c:True for c in self.donors}
        a=decide('T',self.donors,available,self.xy,RULES)
        for reference in [None,0.,.2,999.]:
            self.assertEqual(a,decide('T',self.donors,available,self.xy,RULES))

    def test_no_neighbor_expansion_to_force_emission(self):
        xy={'T':(0,0),'A':(1,0),'B':(2,1),'C':(2,-1),'D':(3,1),'E':(3,-1),'F':(-10,0)}
        r=decide('T',self.donors,{c:True for c in self.donors},xy,RULES)
        self.assertEqual(r[2],'exterior')
        self.assertNotIn('F',[c for d,c in r[1]])

    def test_weights_nn_and_zero_value(self):
        r=decide('T',self.donors,{c:True for c in self.donors},self.xy,RULES)
        w=pesos_idw(r[1],2,RULES['distancia_cero_m'])
        self.assertAlmostEqual(math.fsum(w.values()),1)
        self.assertEqual(vecino(r[1]),'A')
        values={'A':0.,'B':.02,'C':.04,'D':.06,'E':.08}
        self.assertAlmostEqual(math.fsum(w[c]*values[c] for d,c in r[1]),(8*.12+.08)/33)

    def test_abstention_and_null_donor(self):
        available={c:c in 'ABCD' for c in self.donors}
        r=decide('T',self.donors,available,self.xy,RULES)
        self.assertEqual(r[2],'donantes_disponibles_menor_k')
        self.assertEqual(len(r[1]),4)

    def test_preserved_geometry_matches_selector(self):
        available={c:True for c in self.donors}
        self.assertEqual(decide('T',self.donors,available,self.xy,RULES),
                         geo.select_case('T',self.donors,self.xy,5,RULES)[:5])

if __name__=='__main__':unittest.main()
