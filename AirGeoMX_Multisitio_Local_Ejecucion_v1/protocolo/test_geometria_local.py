"""Pruebas de selección y soporte; no se calculan concentraciones estimadas."""
import json
import math
from pathlib import Path
import unittest
from reproducir_geometria import numeric, rank_donors, select_case, support, project, load_masks

BASE = Path(__file__).resolve().parent
RULES = json.loads((BASE/'reglas_comparacion_v1.json').read_text())


class GeometriaLocal(unittest.TestCase):
    def test_interior(self):
        self.assertEqual(support((0,0),[(-2,-1),(2,-1),(0,2)],.01,.0001)[0],'interior')

    def test_borde_y_tolerancia(self):
        points = [(0,0),(10,0),(0,10)]
        for y in [0,.005,-.005]:
            self.assertEqual(support((1,y),points,.01,.0001)[0],'borde')
        self.assertEqual(support((1,.02),points,.01,.0001)[0],'interior')
        self.assertEqual(support((1,-.02),points,.01,.0001)[0],'exterior')

    def test_colineales(self):
        self.assertEqual(support((0,0),[(0,0),(1,1),(2,2)],.01,.0001)[0],'sin_geometria_suficiente')

    def test_coordenadas_repetidas(self):
        self.assertEqual(support((0,0),[(1,1),(1,1),(2,2)],.01,.0001)[0],'sin_geometria_suficiente')

    def test_area_degenerada(self):
        self.assertEqual(support((0,0),[(0,0),(.001,0),(0,.001)],.01,.0001)[0],'sin_geometria_suficiente')

    def test_orden_y_exclusion_objetivo(self):
        xy={'T':(0,0),'A':(3,0),'B':(1,0),'C':(2,0)}
        self.assertEqual([c for d,c in rank_donors('T',list(xy),xy,1e-6)],['B','C','A'])

    def test_empate_exacto_lexicografico(self):
        xy={'T':(0,0),'B':(-1,0),'A':(1,0)}
        self.assertEqual([c for d,c in rank_donors('T',['B','A'],xy,1e-6)],['A','B'])

    def test_empate_tolerancia_anclado(self):
        xy={'T':(0,0),'Z':(1,0),'A':(1+.9e-6,0),'B':(1+1.8e-6,0)}
        self.assertEqual([c for d,c in rank_donors('T',['Z','A','B'],xy,1e-6)],['A','Z','B'])

    def test_faltan_k_no_reduccion(self):
        xy={'T':(0,0),'A':(-2,-1),'B':(2,-1),'C':(0,2)}
        selected=select_case('T',['A','B','C'],xy,5,RULES)
        self.assertEqual(len(selected[1]),3)
        self.assertEqual(selected[2],'donantes_disponibles_menor_k')

    def test_no_agrega_lejano_para_encerrar(self):
        xy={'T':(0,0),'A':(1,0),'B':(2,1),'C':(2,-1),'D':(-10,0)}
        result=select_case('T',['A','B','C','D'],xy,3,RULES)
        self.assertEqual([c for d,c in result[1]],['A','B','C'])
        self.assertEqual(result[2],'exterior')
        self.assertEqual(support(xy['T'],[xy[c] for c in ['A','B','C','D']],.01,.0001)[0],'interior')

    def test_empate_en_corte_no_agrega(self):
        xy={'T':(0,0),'D':(1,0),'C':(-1,0),'B':(0,1),'A':(0,-1)}
        result=select_case('T',['D','C','B','A'],xy,3,RULES)
        self.assertEqual([c for d,c in result[1]],['A','B','C'])

    def test_cero_es_disponible_nulo_no(self):
        self.assertTrue(numeric(0.0))
        for value in [None,False,True,'0',math.nan,math.inf]:
            self.assertFalse(numeric(value))

    def test_dos_donantes_insuficientes(self):
        self.assertEqual(support((0,0),[(1,0),(0,1)],.01,.0001)[0],'sin_geometria_suficiente')

    def test_seleccion_no_depende_de_referencia(self):
        # El selector no acepta valores ni la máscara de referencia; ambos estados dan el mismo gate.
        xy={'T':(0,0),'A':(-2,-1),'B':(2,-1),'C':(0,2)}
        first=select_case('T',['A','B','C'],xy,3,RULES)
        for reference_available in [False, True]:
            result=select_case('T',['A','B','C'],xy,3,RULES)
            self.assertEqual(result,first)
            self.assertTrue(result[2]=='interior')
            self.assertEqual((result[2]=='interior') and reference_available,reference_available)

    def test_conjuntos_anidados_muestra(self):
        masks,keys,coords=load_masks(BASE,RULES);xy=project(coords,RULES['proyeccion'])
        for target in RULES['objetivos']:
            for key in keys:
                available=[c for c in RULES['estaciones'] if c!=target and masks[c][key]]
                result3=select_case(target,available,xy,3,RULES)
                result5=select_case(target,available,xy,5,RULES)
                self.assertEqual(result3[1],result5[1][:3])
                if result3[2]=='interior' and len(available)>=5:
                    self.assertEqual(result5[2],'interior')


if __name__ == '__main__':
    unittest.main(verbosity=2)
