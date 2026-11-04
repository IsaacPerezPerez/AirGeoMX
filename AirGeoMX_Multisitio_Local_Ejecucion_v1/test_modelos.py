"""Pruebas con datos sintéticos; nunca leen concentraciones de la semana real."""
import copy
import json
import math
from pathlib import Path
import unittest
from modelos import seleccionar, estimar, pesos_idw, vecino

REGLAS = json.loads((Path(__file__).parent/'protocolo/reglas_comparacion_v1.json').read_text())


class Modelos(unittest.TestCase):
    def setUp(self):
        self.xy={'T':(0.,0.),'A':(1.,0.),'B':(-1.,0.),'C':(0.,1.),
                 'D':(0.,-1.),'E':(2.,2.),'F':(-10.,0.)}
        self.valores={'A':0.,'B':.02,'C':.04,'D':.06,'E':.08,'F':.1}

    def test_seleccion_exacta_5(self):
        s=seleccionar('T',self.valores,self.xy,REGLAS)
        self.assertEqual([c for d,c in s['elegidos']],list('ABCDE'))

    def test_objetivo_excluido_aunque_lo_pasaran(self):
        v=dict(self.valores,T=999.)
        a=estimar('T',v,self.xy,REGLAS);b=estimar('T',self.valores,self.xy,REGLAS)
        self.assertEqual(a,b)
        self.assertNotIn('T',a['pesos_IDW'])

    def test_concentracion_y_nulo_objetivo_no_cambian_estimacion(self):
        expected=estimar('T',self.valores,self.xy,REGLAS)
        for value in [None,0.,-.99,999.,math.nan]:
            self.assertEqual(estimar('T',dict(self.valores,T=value),self.xy,REGLAS),expected)

    def test_magnitudes_donantes_no_cambian_seleccion(self):
        altered={c:1000.*(i+1) for i,c in enumerate(self.valores)}
        self.assertEqual(seleccionar('T',self.valores,self.xy,REGLAS),seleccionar('T',altered,self.xy,REGLAS))

    def test_pesos_analiticos(self):
        w=pesos_idw([(1.,'A'),(2.,'B'),(4.,'C')])
        for c,expected in [('A',16/21),('B',4/21),('C',1/21)]:
            self.assertAlmostEqual(w[c],expected,places=15)

    def test_pesos_suman_uno_y_positivos(self):
        w=estimar('T',self.valores,self.xy,REGLAS)['pesos_IDW']
        self.assertAlmostEqual(math.fsum(w.values()),1.,places=15)
        self.assertTrue(all(x>0 for x in w.values()))

    def test_estimacion_idw_analitica(self):
        # A-D a distancia 1, E a sqrt(8): pesos 8/33 y 1/33 respectivamente.
        r=estimar('T',self.valores,self.xy,REGLAS)
        expected=(8*(0+.02+.04+.06)+.08)/33
        self.assertAlmostEqual(r['estimacion_IDW'],expected,places=15)

    def test_nn_empate_alfabetico(self):
        r=estimar('T',self.valores,self.xy,REGLAS)
        self.assertEqual(r['vecino'],'A');self.assertEqual(r['estimacion_NN'],0.)

    def test_vecino_mas_cercano_no_primero_codigo(self):
        self.assertEqual(vecino([(10.,'A'),(2.,'Z'),(3.,'B')]),'Z')

    def test_empate_tolerancia_nn(self):
        self.assertEqual(vecino([(1.,'Z'),(1+.5e-6,'A'),(1+2e-6,'B')]),'A')

    def test_empate_anclado_no_transitivo(self):
        xy={'T':(0,0),'Z':(1,0),'A':(1+.9e-6,0),'B':(1+1.8e-6,0)}
        s=seleccionar('T',{'Z':1.,'A':2.,'B':3.},xy,REGLAS)
        self.assertEqual([c for d,c in s['elegidos']],['A','Z','B'])

    def test_empate_en_corte_no_expande_k(self):
        xy={'T':(0,0),'F':(1,0),'E':(-1,0),'D':(0,1),'C':(0,-1),'B':(.6,.8),'A':(-.6,-.8)}
        s=seleccionar('T',{c:1. for c in xy if c!='T'},xy,REGLAS)
        self.assertEqual([c for d,c in s['elegidos']],list('ABCDE'))

    def test_nulo_descartado_sin_convertir_cero(self):
        r=estimar('T',dict(self.valores,A=None),self.xy,REGLAS)
        self.assertNotIn('A',[c for d,c in r['elegidos']]);self.assertIn('F',[c for d,c in r['elegidos']])

    def test_cero_concentracion_valido(self):
        r=estimar('T',self.valores,self.xy,REGLAS)
        self.assertIn('A',r['pesos_IDW']);self.assertEqual(r['estimacion_NN'],0.)

    def test_no_modifica_entradas(self):
        values=copy.deepcopy(self.valores);xy=copy.deepcopy(self.xy)
        estimar('T',self.valores,self.xy,REGLAS)
        self.assertEqual(values,self.valores);self.assertEqual(xy,self.xy)

    def test_menos_de_5_abstencion_comun(self):
        r=estimar('T',{c:v for c,v in self.valores.items() if c in 'ABCD'},self.xy,REGLAS)
        self.assertEqual(r['clase'],'donantes_disponibles_menor_k')
        self.assertIsNone(r['estimacion_NN']);self.assertIsNone(r['estimacion_IDW'])
        self.assertIsNone(r['pesos_IDW'])

    def test_no_amplia_para_encerrar(self):
        xy={'T':(0,0),'A':(1,0),'B':(2,1),'C':(2,-1),'D':(3,1),'E':(3,-1),'F':(-10,0)}
        r=estimar('T',{c:1. for c in 'ABCDEF'},xy,REGLAS)
        self.assertEqual(r['clase'],'exterior');self.assertNotIn('F',[c for d,c in r['elegidos']])
        self.assertIsNone(r['estimacion_IDW'])

    def test_objetivo_en_borde_abstencion(self):
        xy={'T':(0,0),'A':(-1,0),'B':(1,0),'C':(-2,1),'D':(2,1),'E':(0,2)}
        r=estimar('T',{c:1. for c in 'ABCDE'},xy,REGLAS)
        self.assertEqual(r['clase'],'borde');self.assertIsNone(r['estimacion_NN'])

    def test_alineados_abstencion(self):
        xy={'T':(0,0),**{c:(i+1.,0.) for i,c in enumerate('ABCDE')}}
        r=estimar('T',{c:1. for c in 'ABCDE'},xy,REGLAS)
        self.assertEqual(r['clase'],'sin_geometria_suficiente')

    def test_cero_distancia_idw(self):
        w=pesos_idw([(0.,'A'),(.5e-6,'B'),(1.,'C')])
        self.assertEqual(w,{'A':.5,'B':.5,'C':0.})

    def test_cero_distancia_nn_prioridad(self):
        self.assertEqual(vecino([(0.,'Z'),(.5e-6,'B'),(1.2e-6,'A')]),'B')

    def test_cero_no_elude_geometria(self):
        xy={'T':(0,0),**{c:(0.,0.) for c in 'ABCDE'}}
        r=estimar('T',{c:1. for c in 'ABCDE'},xy,REGLAS)
        self.assertFalse(r['emitir']);self.assertIsNone(r['pesos_IDW'])

    def test_coincidentes_con_soporte_interior(self):
        xy={'T':(0,0),'A':(0,0),'B':(0,0),'C':(-2,-1),'D':(2,-1),'E':(0,2)}
        r=estimar('T',{c:float(i) for i,c in enumerate('ABCDE')},xy,REGLAS)
        self.assertTrue(r['emitir']);self.assertEqual(r['estimacion_IDW'],.5)
        self.assertEqual(r['vecino'],'A')

    def test_bool_nan_inf_no_donantes(self):
        for value in [True,False,math.nan,math.inf]:
            s=seleccionar('T',dict(self.valores,A=value),self.xy,REGLAS)
            self.assertNotIn('A',[c for d,c in s['elegidos']])

    def test_invariancia_a_escala_de_distancias(self):
        w1=pesos_idw([(1.,'A'),(2.,'B')]);w2=pesos_idw([(1000.,'A'),(2000.,'B')])
        self.assertEqual(w1,w2)

    def test_parametros_no_configurables(self):
        for k,p in [(3,2),(5,1),(5,3)]:
            with self.assertRaises(ValueError):estimar('T',self.valores,self.xy,REGLAS,k,p)

    def test_constante_reproducida(self):
        r=estimar('T',{c:.012 for c in self.valores},self.xy,REGLAS)
        self.assertAlmostEqual(r['estimacion_IDW'],.012,places=15)
        self.assertEqual(r['estimacion_NN'],.012)

    def test_idw_dentro_rango_donantes(self):
        r=estimar('T',self.valores,self.xy,REGLAS)
        selected=[self.valores[c] for d,c in r['elegidos']]
        self.assertLessEqual(min(selected),r['estimacion_IDW']);self.assertLessEqual(r['estimacion_IDW'],max(selected))


if __name__ == '__main__':
    unittest.main(verbosity=2)
