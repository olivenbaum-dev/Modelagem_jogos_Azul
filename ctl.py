""" Request controller.

Classes neste módulo:
    - :py:class:`Facade` handle gui requests.

.. codeauthor:: Carlo Oliveira <carlo@nce.ufrj.br>

Changelog
---------
.. versionadded::    26.11
   |br| Initial class implementation (30).

|   **Open Source Notification:** This file is part of open source program **Azul**
|   **Copyright © 2026  Carlo Oliveira** <carlo@nce.ufrj.br>,
|   **SPDX-License-Identifier:** `GNU General Public License v3.0 or later <https://is.gd/3Udt>`_.
|   `Labase <https://labase.github.io/>`_ - `NCE <https://portal.nce.ufrj.br>`_ - `UFRJ <https://ufrj.br/>`_.
"""
import unittest
from random import shuffle

PECAS = 20
CORES = 5
#EXPO = [1,2,3,4,5, 7, 9]
EXPO = {2: 5, 3: 7, 4: 9}

class Facade:
    """handle gui requests"""
    def __init__(self, azul_gui, jogadores=4):
        self.azul_gui = azul_gui
        self.fabrica = self.inicia_fabrica()
        self.expo = EXPO[jogadores]
        self.expositores = self.inicia_expositores()
        self.centro = []
        self.conjunto = []

    def inicia_fabrica(self):
        """ Embaralha os ladrilhos e adiciona na fábrica. """
        fabrica = [f"{peca}_{cor}" for peca in range(PECAS) for cor in range(CORES)]
        shuffle(fabrica)
        # fabrica = range(0,100)
        return fabrica

    def inicia_expositores(self):
        """ Posiciona cada ladrilhos nos expositores e embaralha os mesmos."""
        expo = [f"expo{self.fabrica.pop()}#{pos}_{expo}" for pos in range(4) for expo in range(self.expo)]
        shuffle(expo)
        return expo

    def escolhe_ladrilho_exposto(self, ladrilho, expositor):
        self.conjunto = [exposto for exposto in expositor if ladrilho in exposto]
        # precisa corrigir para detectar a cor do ladrilho
        pass

    def escolhe_linha_do_modelo(self, linha):
        pass

    def sortear_para_expositores(self, qtd_discos=5):
        """Retira 4 peças aleatórias da fábrica para cada disco expositor."""
        return [
            [int(self.fabrica.pop().split("_")[1]) for _ in range(4)]
            for _ in range(qtd_discos)
        ]

    """Outras funcionalidades do Facade:"""

from unittest import TestCase

class FacadeTestCase(TestCase):
    def setUp(self):
        self.fx = Facade
    def tearDown(self):
        pass
    def test_fabricantes(self):
        fb = self.fx.inicia_fabrica(None)
        self.assertIn('1_4',fb)

        self.assertEqual(len(fb), 100)
    def test_expositores(self):
        fbr = self.fx(None)
        fb = fbr.inicia_fabrica()
        xp = fbr.inicia_expositores()
        self.assertIn('1_1',[xpu[-3:]for xpu in xp])
        # self.assertIn('expo0#1_1',xp)

        self.assertEqual(len(xp), 20)

if __name__ == '__main__':
    unittest.main()