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
#from operator import truediv --> NÃO UTILIZADO. DEPOIS EXCLUIR

from browser import document, html  # type: ignore[PyUnresolvedReferences]

class PorLadrilhos:
    def __init__(self, completo = False):
        ladrilhos = "column is-third is-flex is-flex-direction-column is-align-items-flex-end pr-5"
        ladrilhos_style = "border-right: 2px solid #ccc;"
        dentro = html.DIV(self.dentro(completo), Class="columns is-mobile")
        self.base = html.DIV(dentro, Class=ladrilhos, style=ladrilhos_style)

    def dentro(self, completo=False ):
        ass = "column is-third is-flex is-flex-direction-column-reverse is-align-items-flex-end pr-5"
        def ladrilhos():
            ld = html.DIV(Class="box p-0 m-1 has-background-white tile-slot")
            return html.DIV(ld, Class ="is-flex mb-2")
        def col(siz=5):
            # return html.DIV([ladrilhos() for _ in range(siz)], Class=ass) #, style=style)
            qtd = 5 if completo else (5 - siz + 1)
            return html.DIV([ladrilhos() for _ in range(qtd)], Class=ass) #, style=style)
        return [col(siz) for siz in range(5,0, -1)]
    def monta(self):
        return self.base


class Expositor:
    def __init__(self, qtd_discos=5):
        estilo_coluna = "column is-third is-flex is-flex-direction-column is-align-items-center pr-5"
        borda_direita = "border-right: 2px solid #ccc;"
        # Agora container_discos organiza as colunas lado a lado
        container_discos = html.DIV(self.dentro(qtd_discos), Class="is-flex is-justify-content-center")
        self.base = html.DIV(container_discos, Class=estilo_coluna, style=borda_direita)

    def dentro(self, qtd_discos):
        def ladrilho():
            return html.DIV(Class="box p-0 m-1 has-background-white tile-slot")

        def disco():
            linha_1 = html.DIV([ladrilho(), ladrilho()], Class="is-flex")
            linha_2 = html.DIV([ladrilho(), ladrilho()], Class="is-flex")
            estilo_disco = (
                "border-radius: 50%; "
                "border: 2px solid #8c6d3f; "
                "background-color: #c29b61; "
                "padding: 22px; "
                "margin: 6px;"
            )
            return html.DIV([linha_1, linha_2], Class="is-flex is-flex-direction-column is-align-items-center",
                            style=estilo_disco)

        def coluna(qtd_na_coluna):
            # Cria uma div vertical empilhando até 3 discos
            discos = [disco() for _ in range(qtd_na_coluna)]
            return html.DIV(discos, Class="is-flex is-flex-direction-column is-align-items-center")

        # Fatiamento em blocos de no máximo 3 discos
        colunas = []
        for i in range(0, qtd_discos, 3):
            qtd_atual = min(3, qtd_discos - i)
            colunas.append(coluna(qtd_atual))

        return colunas

    def monta(self):
        return self.base



class AzulGUI:
    document = document
    html = html

    def monta(self, completo = True):
        tabuleiro = self.document.body
        part = Expositor(qtd_discos=5).monta()
        part2 = PorLadrilhos().monta()
        part3 = PorLadrilhos(completo=True).monta()
        tabu_box = html.DIV([part, part2, part3], Class="columns is-mobile")#, style=style)
        tabu_box = html.DIV(tabu_box, Class="container", style="max-width: 850px;")
        tabuleiro <= tabu_box
        print("tabuleiro")


def azul(br):
    br().monta()

if __name__ == "__main__":
    azul(AzulGUI)

