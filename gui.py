""" Web GUI controller.

Classes neste módulo:
    - :py:class:`AzulGUI` handle browser DOM functions.

.. codeauthor:: Carlo Oliveira <carlo@nce.ufrj.br>

Changelog
---------
.. versionadded::    26.11
   |br| Initial class implementation (04).
   |br| Working version with Bottle, Bulma & Brython (11).
   |br| Brython basics of game board (17).

|   **Open Source Notification:** This file is part of open source program **Azul**
|   **Copyright © 2026  Carlo Oliveira** <carlo@nce.ufrj.br>,
|   **SPDX-License-Identifier:** `GNU General Public License v3.0 or later <https://is.gd/3Udt>`_.
|   `Labase <https://labase.github.io/>`_ - `NCE <https://portal.nce.ufrj.br>`_ - `UFRJ <https://ufrj.br/>`_.
"""

import math
from ctl import Facade
from browser import document, html  # type: ignore[PyUnresolvedReferences]


class PorLadrilhos:
    def __init__(self, completo=False):
        ladrilhos = "column is-third is-flex is-flex-direction-column is-align-items-flex-end pr-5"
        ladrilhos_style = "border-right: 2px solid #ccc;"
        dentro = html.DIV(self.dentro(completo), Class="columns is-mobile")
        self.base = html.DIV(dentro, Class=ladrilhos, style=ladrilhos_style)

    def dentro(self, completo=False):
        ass = "column is-third is-flex is-flex-direction-column-reverse is-align-items-flex-end pr-5"

        def ladrilhos(classe_cor):
            ld = html.DIV(Class=f"box p-0 m-1 tile-slot {classe_cor}")
            return html.DIV(ld, Class="is-flex mb-2")

        def col(idx_col, siz=5):
            qtd = 5 if completo else (5 - siz + 1)
            elementos = []
            for idx_linha in range(qtd):
                if completo:
                    cor_idx = (idx_col + idx_linha + 1) % 5
                    classe_cor = f"cor-{cor_idx}"
                else:
                    classe_cor = "has-background-white"
                elementos.append(ladrilhos(classe_cor))
            return html.DIV(elementos, Class=ass)

        return [col(idx_col, siz) for idx_col, siz in enumerate(range(5, 0, -1))]

    def monta(self):
        return self.base


class CentroMesa:
    """Representa a área circular central onde ficam os ladrilhos descartados."""
    def __init__(self, tamanho=180):
        estilo_centro = (
            "position: absolute; "
            "left: 50%; "
            "top: 50%; "
            "transform: translate(-50%, -50%); "
            f"width: {tamanho}px; "
            f"height: {tamanho}px; "
            "border-radius: 50%; "
            "border: 2px dashed #8c6d3f; "
            "background-color: #f5efe6; "
            "display: flex; "
            "flex-wrap: wrap; "
            "justify-content: center; "
            "align-items: center; "
            "padding: 10px;"
        )
        # Área preparada para receber os ladrilhos que sobrarem dos expositores
        self.base = html.DIV(id="centro-mesa", style=estilo_centro)

    def monta(self):
        return self.base


class Expositor:
    """Organiza os discos expositores em círculo ao redor do centro de mesa."""
    def __init__(self, qtd_discos=5, pecas_discos=None):
        estilo_coluna = "column is-third is-flex is-flex-direction-column is-align-items-center is-justify-content-center pr-5"
        borda_direita = "border-right: 2px solid #ccc;"

        tamanho_arena = 440
        raio = 175

        estilo_arena = (
            "position: relative; "
            f"width: {tamanho_arena}px; "
            f"height: {tamanho_arena}px;"
        )

        elementos = [CentroMesa().monta()] + self.dentro(
            qtd_discos, tamanho_arena, raio, pecas_discos
        )
        arena_circular = html.DIV(elementos, style=estilo_arena)
        self.base = html.DIV(arena_circular, Class=estilo_coluna, style=borda_direita)

    def dentro(self, qtd_discos, tamanho_arena, raio, pecas_discos=None):
        centro = tamanho_arena / 2

        def ladrilho(cor=None):
            classe_cor = f"cor-{cor}" if cor is not None else "has-background-white"
            return html.DIV(Class=f"box p-0 m-1 tile-slot {classe_cor}")

        def disco(x, y, cores_disco):
            linha_1 = html.DIV([ladrilho(cores_disco[0]), ladrilho(cores_disco[1])], Class="is-flex")
            linha_2 = html.DIV([ladrilho(cores_disco[2]), ladrilho(cores_disco[3])], Class="is-flex")
            estilo_disco = (
                "position: absolute; "
                f"left: {x:.1f}px; "
                f"top: {y:.1f}px; "
                "transform: translate(-50%, -50%); "
                "border-radius: 50%; "
                "border: 2px solid #8c6d3f; "
                "background-color: #c29b61; "
                "padding: 14px;"
            )
            return html.DIV(
                [linha_1, linha_2],
                Class="is-flex is-flex-direction-column is-align-items-center",
                style=estilo_disco,
            )

        discos = []
        for i in range(qtd_discos):
            angulo = (2 * math.pi * i / qtd_discos) - (math.pi / 2)
            x = centro + raio * math.cos(angulo)
            y = centro + raio * math.sin(angulo)
            cores_disco = pecas_discos[i] if pecas_discos else [None, None, None, None]
            discos.append(disco(x, y, cores_disco))

        return discos

    def monta(self):
        return self.base


class AzulGUI:
    document = document
    html = html

    def monta(self, completo=True):
        self.facade = Facade(self, jogadores=2)
        pecas_discos = self.facade.sortear_para_expositores(qtd_discos=5)

        tabuleiro = self.document.body
        part = Expositor(qtd_discos=5, pecas_discos=pecas_discos).monta()
        part2 = PorLadrilhos().monta()
        part3 = PorLadrilhos(completo=True).monta()
        tabu_box = html.DIV([part, part2, part3], Class="columns is-mobile")
        tabu_box = html.DIV(tabu_box, Class="container", style="max-width: 950px;")
        tabuleiro <= tabu_box


def azul(br):
    br().monta()


if __name__ == "__main__":
    azul(AzulGUI)

