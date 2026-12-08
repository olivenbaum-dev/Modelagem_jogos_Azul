import unittest
from ctl import Facade


class FacadeTestCase(unittest.TestCase):
    def setUp(self):
        # Cria uma instância padrão (4 jogadores = 9 expositores)
        self.facade = Facade(None)

    def test_inicia_fabrica(self):
        fabrica = self.facade.inicia_fabrica()
        # 20 peças x 5 cores = 100 ladrilhos no total
        self.assertEqual(len(fabrica), 100)
        self.assertIn("1_4", fabrica)

    def test_inicia_expositores_4_jogadores(self):
        # Para 4 jogadores: EXPO[4] = 9 expositores x 4 ladrilhos = 36 peças
        self.assertEqual(len(self.facade.expositores), 36)
        # Sobra da fábrica: 100 - 36 = 64 peças
        self.assertEqual(len(self.facade.fabrica), 64)

    def test_inicia_expositores_2_jogadores(self):
        # Para 2 jogadores: EXPO[2] = 5 expositores x 4 ladrilhos = 20 peças
        facade_2p = Facade(None, jogadores=2)
        self.assertEqual(len(facade_2p.expositores), 20)
        # Sobra da fábrica: 100 - 20 = 80 peças
        self.assertEqual(len(facade_2p.fabrica), 80)
        # Verifica se o formato da string termina com posição_expositor (ex: #0_0)
        posicoes = [item[-4:] for item in facade_2p.expositores]
        self.assertIn("#0_0", posicoes)


if __name__ == "__main__":
    unittest.main()