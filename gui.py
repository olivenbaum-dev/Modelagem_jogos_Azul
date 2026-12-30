""" Web GUI controller.

Classes neste módulo:
    - :py:class:`AzulGUI` handle browser DOM functions.
    - :py:class:`TrilhoPontuacao` renderiza a régua de pontuação de 0 a 100 com casas coloridas por jogador.
    - :py:class:`TrilhoPenalidades` renderiza a linha do chão (penalidades).
    - :py:class:`PorLadrilhos` renderiza a escada de modelo ou a parede 5x5.
    - :py:class:`TabuleiroIndividual` agrupa escada, parede e penalidades de um jogador.
    - :py:class:`CentroMesa` renderiza a área circular central de descarte.
    - :py:class:`Expositor` distribui os discos expositores ao redor do centro da mesa.
    - :py:class:`AzulGUI` gerencia os eventos do DOM e os temporizadores da partida.

.. codeauthor:: Carlo Oliveira <carlo@nce.ufrj.br>

Changelog
---------
.. versionadded::    26.11
   |br| Initial class implementation (04).
   |br| Working version with Bottle, Bulma & Brython (11).
   |br| Brython basics of game board (17).

.. versionadded::    26.12
   |br| Ciclo completo de rodadas, apuração animada, placar com divisão diagonal em empates e bônus finais.

|   **Open Source Notification:** This file is part of open source program **Azul**
|   **Copyright © 2026  Carlo Oliveira** <carlo@nce.ufrj.br>,
|   **SPDX-License-Identifier:** `GNU General Public License v3.0 or later <https://is.gd/3Udt>`_.
|   `Labase <https://labase.github.io/>`_ - `NCE <https://portal.nce.ufrj.br>`_ - `UFRJ <https://ufrj.br/>`_.

"""

import math
from ctl import Facade
from browser import document, html, timer, window  # type: ignore[PyUnresolvedReferences]

NOMES_CORES = ("Azul", "Amarelo", "Vermelho", "Preto", "Ciano")


def _tornar_acessivel(elemento, ao_ativar, rotulo=None, pressionado=None):
    """Configura role=button, tabindex=0, ARIA e ativação por clique, Enter ou Espaço."""
    elemento.attrs["role"] = "button"
    elemento.attrs["tabindex"] = "0"
    if rotulo:
        elemento.attrs["aria-label"] = rotulo
    if pressionado is not None:
        elemento.attrs["aria-pressed"] = "true" if pressionado else "false"
    elemento.bind("click", lambda ev: ao_ativar())

    def ao_teclar(ev):
        tecla = getattr(ev, "key", "")
        if tecla in ("Enter", " ", "Spacebar"):
            ev.preventDefault()
            ao_ativar()

    elemento.bind("keydown", ao_teclar)


class TrilhoPontuacao:
    """Representa o trilho de pontuação compacto (numerado de 0 a 100) com casas coloridas por jogador.

    Quando apenas um jogador detém determinada pontuação, a casa inteira assume sua cor.
    Em caso de empate, a casa é dividida diagonalmente em dois triângulos (azul e verde).

    :param linhas: Mantido por compatibilidade de assinatura.
    :type linhas: int
    :param colunas: Mantido por compatibilidade de assinatura.
    :type colunas: int
    :param pontos_humano: Pontuação atual do jogador humano.
    :type pontos_humano: int
    :param pontos_pc: Pontuação atual do computador.
    :type pontos_pc: int
    :param visivel: Define se a trilha está expandida ou recolhida.
    :type visivel: bool
    """

    def __init__(self, linhas=5, colunas=20, pontos_humano=0, pontos_pc=0, visivel=True):
        """Constrói o elemento HTML da régua de pontuação (0 a 100) e aplica as cores dos jogadores."""
        celulas = []
        for numero in range(101):
            tem_humano = pontos_humano == numero
            tem_pc = pontos_pc == numero

            if tem_humano and tem_pc:
                classe_estado = "is-tie"
                titulo = f"Empate: Você e Computador ({numero} pts)"
            elif tem_humano:
                classe_estado = "is-human"
                titulo = f"Você: {pontos_humano} pts"
            elif tem_pc:
                classe_estado = "is-pc"
                titulo = f"Computador: {pontos_pc} pts"
            elif numero % 5 == 0:
                classe_estado = "is-milestone"
                titulo = f"{numero} pts"
            else:
                classe_estado = ""
                titulo = f"{numero} pts"

            celulas.append(
                html.DIV(
                    str(numero),
                    id=f"ponto-{numero}",
                    title=titulo,
                    Class=f"track-cell {classe_estado}".strip(),
                )
            )

        grade = html.DIV(celulas, Class="azul-track-grid")
        classe_wrap = "azul-track-wrap" if visivel else "azul-track-wrap is-collapsed"
        self.base = html.DIV(grade, id="trilha-pontuacao", Class=classe_wrap)

    def monta(self):
        """Retorna o componente DOM do trilho de pontuação.

        :return: Elemento ``DIV`` contendo a régua completa.
        """
        return self.base


class TrilhoPenalidades:
    """Representa a linha do chão (trilha de penalidades) de um jogador.

    :param penalidades: Valores negativos de cada posição (padrão ``[-1, -1, -2, -2, -2, -3, -3]``).
    :type penalidades: list[int] | None
    :param pecas_penalidade: Lista de cores ou marcador ``'primeiro'`` acumulados no chão.
    :type pecas_penalidade: list[int | str] | None
    :param ao_clicar_chao: Callback acionado quando o jogador clica no chão para descartar peças.
    :type ao_clicar_chao: callable | None
    """

    def __init__(self, penalidades=None, pecas_penalidade=None, ao_clicar_chao=None):
        """Inicializa os sete espaços de penalidade com suas respectivas etiquetas."""
        if penalidades is None:
            penalidades = [-1, -1, -2, -2, -2, -3, -3]
        pecas_penalidade = pecas_penalidade or []
        classe_clicavel = " is-clickable" if ao_clicar_chao else ""

        colunas = []
        for idx, valor in enumerate(penalidades):
            etiqueta = html.DIV(str(valor), Class="piso-label")
            item = pecas_penalidade[idx] if idx < len(pecas_penalidade) else None

            if item == "primeiro":
                slot = html.DIV(
                    "1º",
                    Class=f"piso-slot is-primeiro{classe_clicavel}",
                )
            elif item is not None:
                slot = html.DIV(
                    Class=f"piso-slot tile-placed cor-{item}{classe_clicavel}",
                )
            else:
                slot = html.DIV(
                    Class=f"piso-slot{classe_clicavel}",
                )

            if ao_clicar_chao:
                _tornar_acessivel(
                    slot,
                    lambda: ao_clicar_chao(-1),
                    rotulo=f"Descartar no piso (penalidade {valor})",
                )

            colunas.append(html.DIV([etiqueta, slot], Class="piso-col"))

        rotulo = html.DIV("Piso", Class="section-label")
        linha_slots = html.DIV(colunas, Class="piso-slots")
        self.base = html.DIV([rotulo, linha_slots], Class="piso-wrap")

    def monta(self):
        """Retorna o componente DOM da trilha de penalidades.

        :return: Elemento ``DIV`` com os espaços de penalidade.
        """
        return self.base


class PorLadrilhos:
    """Renderiza tanto a escada triangular de linhas de modelo quanto a parede 5x5.

    :param completo: Se ``True``, renderiza a grade completa 5x5 da parede; se ``False``, a escada.
    :type completo: bool
    :param linhas_modelo: Estado atual das 5 linhas de modelo do jogador.
    :type linhas_modelo: list[list[int]] | None
    :param parede: Matriz booleana 5x5 indicando os azulejos já assentados na parede.
    :type parede: list[list[bool]] | None
    :param ao_clicar_linha: Callback invocado ao clicar em uma linha da escada.
    :type ao_clicar_linha: callable | None
    :param com_borda: Define se uma borda divisória vertical será exibida à direita.
    :type com_borda: bool
    """

    def __init__(self, completo=False, linhas_modelo=None, parede=None, ao_clicar_linha=None, com_borda=True):
        """Constrói a estrutura de colunas da escada ou da parede."""
        self.linhas_modelo = linhas_modelo or [[] for _ in range(5)]
        self.parede = parede or [[False] * 5 for _ in range(5)]
        self.ao_clicar_linha = ao_clicar_linha

        rotulo = html.DIV("Parede" if completo else "Linhas", Class="section-label")
        dentro = html.DIV(self.dentro(completo), Class="ladrilho-cols")
        classe_metade = "board-half with-divider" if com_borda else "board-half"
        self.base = html.DIV([rotulo, dentro], Class=classe_metade)

    def dentro(self, completo=False):
        """Gera as colunas internas de ladrilhos alinhadas da base para o topo.

        :param completo: Indica se deve gerar a parede (``True``) ou a escada (``False``).
        :type completo: bool
        :return: Lista de colunas DOM.
        :rtype: list
        """
        def ladrilhos(classe_cor, idx_linha_real, assentado=False, preenchido=False):
            if completo:
                estado = "parede-assentada" if assentado else "parede-fantasma"
                classes = f"board-slot {classe_cor} {estado}"
            else:
                estado = "tile-placed" if preenchido else "tile-empty"
                clicavel = " is-clickable" if self.ao_clicar_linha else ""
                classes = f"board-slot {classe_cor} {estado}{clicavel}".strip()

            ld = html.DIV(Class=classes)
            if not completo and self.ao_clicar_linha:
                _tornar_acessivel(
                    ld,
                    lambda linha=idx_linha_real: self.ao_clicar_linha(linha),
                    rotulo=f"Escolher linha {idx_linha_real + 1}",
                )
            return ld

        def col(idx_col, siz=5):
            qtd = 5 if completo else (5 - siz + 1)
            elementos = []
            for idx_linha in range(qtd):
                linha_real = 4 - idx_linha
                if completo:
                    cor_idx = (idx_col + idx_linha + 1) % 5
                    classe_cor = f"cor-{cor_idx}"
                    assentado = bool(self.parede[linha_real][idx_col])
                    preenchido = True
                else:
                    pecas_na_linha = self.linhas_modelo[linha_real]
                    pos_na_linha = 4 - idx_col
                    if 0 <= pos_na_linha < len(pecas_na_linha):
                        classe_cor = f"cor-{pecas_na_linha[pos_na_linha]}"
                        preenchido = True
                    else:
                        classe_cor = ""
                        preenchido = False
                    assentado = False
                elementos.append(ladrilhos(classe_cor, linha_real, assentado=assentado, preenchido=preenchido))
            classe_col = "ladrilho-col ladrilho-col-single" if (not completo and qtd == 1) else "ladrilho-col"
            return html.DIV(elementos, Class=classe_col)

        return [col(idx_col, siz) for idx_col, siz in enumerate(range(5, 0, -1))]

    def monta(self):
        """Retorna o componente DOM da escada ou da parede.

        :return: Elemento ``DIV`` montado.
        """
        return self.base


class TabuleiroIndividual:
    """Agrupa escada de modelo, parede e penalidades de um jogador específico.

    :param jogador: Instância do modelo :py:class:`ctl.TabuleiroJogador`.
    :type jogador: ctl.TabuleiroJogador
    :param interativo: Habilita cliques nas linhas e no chão quando ``True``.
    :type interativo: bool
    :param ao_clicar_linha: Callback invocado ao escolher uma linha de destino (0..4 ou -1).
    :type ao_clicar_linha: callable | None
    """

    def __init__(self, jogador, interativo=False, ao_clicar_linha=None):
        """Monta o cartão visual completo do tabuleiro de um participante."""
        cabecalho = html.DIV(f"Tabuleiro: {jogador.nome}", Class="board-title")
        escada = PorLadrilhos(
            linhas_modelo=jogador.linhas_modelo,
            ao_clicar_linha=ao_clicar_linha if interativo else None,
            com_borda=True,
        ).monta()
        parede = PorLadrilhos(completo=True, parede=jogador.parede, com_borda=False).monta()
        grade_dupla = html.DIV([escada, parede], Class="board-sections")
        penalidades = TrilhoPenalidades(
            pecas_penalidade=jogador.penalidades,
            ao_clicar_chao=ao_clicar_linha if interativo else None,
        ).monta()

        classe_card = "board-card is-active" if interativo else "board-card"
        self.base = html.DIV(
            [cabecalho, grade_dupla, penalidades],
            Class=classe_card,
        )

    def monta(self):
        """Retorna o componente DOM do tabuleiro individual.

        :return: Elemento ``DIV`` estilizado do jogador.
        """
        return self.base


class CentroMesa:
    """Representa a área circular central onde ficam os ladrilhos excedentes e o marcador ``1º``.

    :param tamanho: Mantido por compatibilidade de assinatura.
    :type tamanho: int
    """

    def __init__(self, tamanho=128):
        """Inicializa o contêiner circular centralizado na arena dos expositores."""
        self.base = html.DIV(id="centro-mesa", Class="centro-mesa")

    def monta(self):
        """Retorna o componente DOM do centro da mesa.

        :return: Elemento ``DIV`` do centro.
        """
        return self.base


class Expositor:
    """Organiza os discos expositores em círculo ao redor do centro de mesa.

    :param qtd_discos: Quantidade de discos expositores na mesa.
    :type qtd_discos: int
    :param pecas_discos: Lista de listas contendo as cores em cada disco.
    :type pecas_discos: list[list[int]] | None
    :param pecas_centro: Lista de cores acumuladas no centro da mesa.
    :type pecas_centro: list[int] | None
    :param ficha_primeiro: Indica se o marcador ``1º`` ainda está no centro da mesa.
    :type ficha_primeiro: bool
    :param selecao: Tupla ``(origem, idx_disco, cor)`` atualmente selecionada pelo usuário.
    :type selecao: tuple | None
    :param ao_clicar_peca: Callback invocado ao clicar em qualquer azulejo exposto.
    :type ao_clicar_peca: callable | None
    """

    def __init__(
        self,
        qtd_discos=5,
        pecas_discos=None,
        pecas_centro=None,
        ficha_primeiro=True,
        selecao=None,
        ao_clicar_peca=None,
    ):
        """Posiciona trigonometricamente os discos ao redor do centro da mesa."""
        self.ao_clicar_peca = ao_clicar_peca
        self.selecao = selecao

        centro = CentroMesa().monta()
        if ficha_primeiro:
            centro <= html.DIV("1º", Class="token-primeiro", title="Marcador de primeiro jogador")

        for cor in (pecas_centro or []):
            selecionado = self.selecao == ("centro", None, cor)
            classe_sel = " tile-selecionado" if selecionado else ""
            peca_centro = html.DIV(
                Class=f"tile-centro cor-{cor}{classe_sel}",
            )
            if self.ao_clicar_peca:
                _tornar_acessivel(
                    peca_centro,
                    lambda c=cor: self.ao_clicar_peca("centro", None, c),
                    rotulo=f"Pegar azulejo {NOMES_CORES[cor]} do centro da mesa",
                    pressionado=selecionado,
                )
            centro <= peca_centro

        elementos = [centro] + self.dentro(qtd_discos, 100, 34.0, pecas_discos)
        arena_circular = html.DIV(elementos, Class="arena-circular")
        self.base = html.DIV(arena_circular, Class="expositor-wrap")

    def dentro(self, qtd_discos, tamanho_arena, raio, pecas_discos=None):
        """Calcula as coordenadas polares e cria os elementos DOM de cada disco expositor.

        :param qtd_discos: Número de discos a distribuir.
        :type qtd_discos: int
        :param tamanho_arena: Escala percentual da arena circular (``100``).
        :type tamanho_arena: int
        :param raio: Raio percentual onde os centros dos discos são posicionados.
        :type raio: float
        :param pecas_discos: Peças presentes em cada disco.
        :type pecas_discos: list[list[int]] | None
        :return: Lista de elementos ``DIV`` representando os discos.
        :rtype: list
        """
        centro = tamanho_arena / 2

        def ladrilho(idx_disco, cor=None):
            if cor is None:
                return html.DIV(Class="tile-expositor tile-empty")

            selecionado = self.selecao == ("disco", idx_disco, cor)
            classe_sel = " tile-selecionado" if selecionado else ""
            peca_div = html.DIV(Class=f"tile-expositor cor-{cor}{classe_sel}")
            if self.ao_clicar_peca:
                _tornar_acessivel(
                    peca_div,
                    lambda d=idx_disco, c=cor: self.ao_clicar_peca("disco", d, c),
                    rotulo=f"Pegar azulejo {NOMES_CORES[cor]} do disco {idx_disco + 1}",
                    pressionado=selecionado,
                )
            return peca_div

        def disco(idx_disco, x_pct, y_pct, cores_disco):
            if not cores_disco:
                conteudo = []
            else:
                linha_1 = html.DIV(
                    [ladrilho(idx_disco, cores_disco[0]), ladrilho(idx_disco, cores_disco[1])],
                    Class="disco-row",
                )
                linha_2 = html.DIV(
                    [ladrilho(idx_disco, cores_disco[2]), ladrilho(idx_disco, cores_disco[3])],
                    Class="disco-row",
                )
                conteudo = [linha_1, linha_2]

            return html.DIV(
                conteudo,
                Class="disco-expositor",
                style=f"left: {x_pct:.2f}%; top: {y_pct:.2f}%;",
            )

        discos = []
        for i in range(qtd_discos):
            angulo = (2 * math.pi * i / qtd_discos) - (math.pi / 2)
            x_pct = centro + raio * math.cos(angulo)
            y_pct = centro + raio * math.sin(angulo)
            cores_disco = pecas_discos[i] if pecas_discos is not None else [None, None, None, None]
            discos.append(disco(i, x_pct, y_pct, cores_disco))

        return discos

    def monta(self):
        """Retorna o componente DOM da arena de expositores.

        :return: Elemento ``DIV`` contendo centro e discos.
        """
        return self.base


class AzulGUI:
    """Controlador principal da interface web em Brython."""

    document = document
    html = html

    def monta(self, completo=True, jogadores=2):
        """Inicia ou reinicia uma partida completa e renderiza o estado inicial na tela.

        :param completo: Flag de compatibilidade para montagem completa do tabuleiro.
        :type completo: bool
        :param jogadores: Quantidade de jogadores na partida (padrão ``2``).
        :type jogadores: int
        """
        self.jogadores = jogadores
        self.facade = Facade(self, jogadores=jogadores)
        self.facade.sortear_para_expositores()
        self.selecao = None
        self.aguardando_pc = False
        self.trilha_visivel = getattr(window, "innerWidth", 1024) > 640
        self.atualizar_tela()

    def alternar_trilha(self, ev=None):
        """Alterna a exibição da trilha de pontuação 0–100."""
        self.trilha_visivel = not self.trilha_visivel
        self.atualizar_tela()

    def selecionar_peca_expositor(self, origem, idx_disco, cor):
        """Registra o primeiro clique do usuário selecionando origem e cor dos azulejos.

        :param origem: ``'disco'`` ou ``'centro'``.
        :type origem: str
        :param idx_disco: Índice do disco expositor ou ``None``.
        :type idx_disco: int | None
        :param cor: Código numérico da cor escolhida.
        :type cor: int
        """
        if self.aguardando_pc or self.facade.jogo_encerrado:
            return
        self.selecao = (origem, idx_disco, cor)
        self.atualizar_tela()

    def escolher_linha_modelo(self, idx_linha):
        """Registra o segundo clique do usuário aplicando a jogada na linha ou no chão.

        :param idx_linha: Índice da linha de modelo (0..4) ou ``-1`` para a trilha de penalidades.
        :type idx_linha: int
        """
        if self.aguardando_pc or self.facade.jogo_encerrado or self.selecao is None:
            return
        origem, idx_disco, cor = self.selecao
        resultado = self.facade.executar_jogada_humano(origem, idx_disco, cor, idx_linha)
        if resultado == "fim_rodada":
            self.selecao = None
            self.aguardando_pc = True
            self.atualizar_tela()
            timer.set_timeout(self.avancar_apuracao_rodada, 3000)
        elif resultado:
            self.selecao = None
            self.aguardando_pc = True
            self.atualizar_tela()
            timer.set_timeout(self.finalizar_turno_computador, 2000)

    def finalizar_turno_computador(self):
        """Executa o turno do computador após atraso de 2 segundos e devolve a vez ou inicia a apuração."""
        status = self.facade.executar_turno_computador()
        if status == "fim_rodada":
            self.atualizar_tela()
            timer.set_timeout(self.avancar_apuracao_rodada, 3000)
        else:
            self.aguardando_pc = False
            self.atualizar_tela()

    def avancar_apuracao_rodada(self):
        """Avança passo a passo o assentamento na parede com intervalo de 3 segundos por azulejo."""
        status = self.facade.executar_proximo_passo_apuracao()
        if status == "continuar":
            self.atualizar_tela()
            timer.set_timeout(self.avancar_apuracao_rodada, 3000)
        elif status == "pc_inicia":
            self.aguardando_pc = True
            self.atualizar_tela()
            timer.set_timeout(self.finalizar_turno_computador, 2000)
        else:
            self.aguardando_pc = False
            self.atualizar_tela()

    def atualizar_tela(self):
        """Reconstrói o DOM completo da página refletindo o estado atual da partida."""
        tabuleiro = self.document.body
        tabuleiro.clear()

        marca = html.DIV(
            [
                html.SPAN("AZUL", Class="azul-title"),
                html.SPAN("Azulejos & Estratégia", Class="azul-subtitle"),
            ],
            Class="azul-brand",
        )

        btn_trilha = html.BUTTON(
            "Ocultar trilha" if self.trilha_visivel else "Trilha 0–100",
            Class="azul-btn",
            type="button",
        )
        btn_trilha.attrs["aria-expanded"] = "true" if self.trilha_visivel else "false"
        btn_trilha.attrs["aria-controls"] = "trilha-pontuacao"
        btn_trilha.bind("click", self.alternar_trilha)

        placar = html.DIV(
            [
                html.SPAN(
                    [
                        html.SPAN(Class="score-dot", style="background-color: var(--cor-humano);"),
                        f"Você: {self.facade.humano.pontos} pts",
                    ],
                    Class="score-pill",
                ),
                html.SPAN(
                    [
                        html.SPAN(Class="score-dot", style="background-color: var(--cor-pc);"),
                        f"Computador: {self.facade.computador.pontos} pts",
                    ],
                    Class="score-pill",
                ),
                btn_trilha,
            ],
            Class="azul-scoreboard",
        )

        cabecalho = html.HEADER([marca, placar], Class="azul-header")

        trilho = TrilhoPontuacao(
            pontos_humano=self.facade.humano.pontos,
            pontos_pc=self.facade.computador.pontos,
            visivel=self.trilha_visivel,
        ).monta()

        conteudo_status = [html.SPAN(self.facade.ultimo_log)]
        if self.facade.jogo_encerrado:
            btn_novo = html.BUTTON(
                "Nova Partida",
                Class="azul-btn",
                type="button",
                style="background-color: #eab308; border-color: #6e542e;",
            )
            btn_novo.bind("click", lambda ev: self.monta(jogadores=self.jogadores))
            conteudo_status.append(btn_novo)

        barra_status = html.DIV(conteudo_status, Class="azul-status-bar")

        expositores = Expositor(
            qtd_discos=len(self.facade.discos),
            pecas_discos=self.facade.discos,
            pecas_centro=self.facade.centro,
            ficha_primeiro=self.facade.ficha_primeiro_no_centro,
            selecao=self.selecao,
            ao_clicar_peca=self.selecionar_peca_expositor,
        ).monta()

        tab_humano = TabuleiroIndividual(
            self.facade.humano,
            interativo=not self.aguardando_pc and not self.facade.jogo_encerrado,
            ao_clicar_linha=self.escolher_linha_modelo,
        ).monta()
        tab_computador = TabuleiroIndividual(
            self.facade.computador,
            interativo=False,
        ).monta()

        area_jogo_principal = html.DIV(
            [tab_humano, expositores, tab_computador],
            Class="azul-board-grid",
        )
        area_app = html.MAIN(
            [cabecalho, trilho, barra_status, area_jogo_principal],
            Class="azul-app",
        )
        tabuleiro <= area_app


def azul(br):
    """Função de entrada chamada pelo Brython para instanciar e montar a interface.

    :param br: Classe construtora da GUI (ex.: :py:class:`AzulGUI`).
    :type br: type
    """
    br().monta()


if __name__ == "__main__":
    azul(AzulGUI)
