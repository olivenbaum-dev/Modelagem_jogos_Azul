""" Web GUI controller.

Classes neste módulo:
    - :py:class:`TrilhoPontuacao` renderiza a régua de pontuação de 0 a 100 com casas coloridas por jogador.
    - :py:class:`TrilhoPenalidades` renderiza a linha do chão (penalidades).
    - :py:class:`PorLadrilhos` renderiza a escada de modelo ou a parede 5x5.
    - :py:class:`TabuleiroIndividual` agrupa escada, parede e penalidades de um jogador.
    - :py:class:`ResumoAdversario` exibe resumo compacto (placar, penalidades e mini-parede) do adversário.
    - :py:class:`CentroMesa` renderiza a área circular central de descarte.
    - :py:class:`Expositor` distribui os discos expositores ao redor do centro da mesa.
    - :py:class:`AzulGUI` gerencia telas (início, espera, partida), eventos do DOM e sincronização P2P.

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

import json
import math
from urllib.parse import quote
from ctl import (
    Facade,
    gerar_codigo_sala,
    limpar_nome_jogador,
    normalizar_codigo_sala,
    peer_id_da_sala,
    validar_codigo_sala,
)
from browser import document, html, timer, window  # type: ignore[PyUnresolvedReferences]

NOMES_CORES = ("Azul", "Amarelo", "Vermelho", "Preto", "Ciano")
CHAVE_NOME = "azul_nome_jogador"
CHAVE_SESSAO_ONLINE = "azul_sessao_online"


def _nome_cor(cor):
    """Retorna o nome legível de uma cor válida ou um fallback seguro."""
    if isinstance(cor, int) and not isinstance(cor, bool) and 0 <= cor < len(NOMES_CORES):
        return NOMES_CORES[cor]
    return "Desconhecido"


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
    """Representa o trilho de pontuação compacto (numerado de 0 a 100) com casas coloridas por jogador."""

    def __init__(
        self,
        linhas=5,
        colunas=20,
        pontos_humano=0,
        pontos_pc=0,
        nome_humano="Você",
        nome_pc="Computador",
        visivel=True,
    ):
        """Constrói o elemento HTML da régua de pontuação (0 a 100) e aplica as cores dos jogadores."""
        celulas = []
        for numero in range(101):
            tem_humano = pontos_humano == numero
            tem_pc = pontos_pc == numero

            if tem_humano and tem_pc:
                classe_estado = "is-tie"
                titulo = f"Empate: {nome_humano} e {nome_pc} ({numero} pts)"
            elif tem_humano:
                classe_estado = "is-human"
                titulo = f"{nome_humano}: {pontos_humano} pts"
            elif tem_pc:
                classe_estado = "is-pc"
                titulo = f"{nome_pc}: {pontos_pc} pts"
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
        """Retorna o componente DOM do trilho de pontuação."""
        return self.base


class TrilhoPenalidades:
    """Representa a linha do chão (trilha de penalidades) de um jogador."""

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
        """Retorna o componente DOM da trilha de penalidades."""
        return self.base


class PorLadrilhos:
    """Renderiza tanto a escada triangular de linhas de modelo quanto a parede 5x5."""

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
        """Gera as colunas internas de ladrilhos alinhadas da base para o topo."""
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
        """Retorna o componente DOM da escada ou da parede."""
        return self.base


class TabuleiroIndividual:
    """Agrupa escada de modelo, parede e penalidades de um jogador específico."""

    def __init__(self, jogador, interativo=False, ao_clicar_linha=None, somente_leitura=False):
        """Monta o cartão visual completo do tabuleiro de um participante."""
        sufixo = " (somente leitura)" if somente_leitura else ""
        cabecalho = html.DIV(f"Tabuleiro: {jogador.nome}{sufixo}", Class="board-title")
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
        """Retorna o componente DOM do tabuleiro individual."""
        return self.base


class ResumoAdversario:
    """Exibe placar, penalidades e miniatura 5x5 da parede do adversário sem ocupar a tela."""

    def __init__(self, adversario, ver_adversario=False, ao_alternar=None):
        """Constrói o cartão compacto de resumo do adversário com botão de perspectiva."""
        penal_valores = [-1, -1, -2, -2, -2, -3, -3]
        qtd_penal = min(len(adversario.penalidades), len(penal_valores))
        perda = sum(abs(penal_valores[i]) for i in range(qtd_penal))
        tem_primeiro = " · 1º" if "primeiro" in adversario.penalidades else ""
        resumo_penal = f"{qtd_penal} no piso (-{perda} pts){tem_primeiro}" if qtd_penal else "Sem penalidades"

        info = html.DIV(
            [
                html.DIV(f"Adversário: {adversario.nome} ({adversario.pontos} pts)", Class="opponent-name"),
                html.DIV(resumo_penal, Class="opponent-stats"),
            ],
            Class="opponent-info",
        )

        celulas_mini = []
        for linha in range(5):
            for col in range(5):
                cor_idx = (col - linha) % 5
                preenchida = " is-filled" if adversario.parede[linha][col] else ""
                celulas_mini.append(html.DIV(Class=f"mini-wall-cell cor-{cor_idx}{preenchida}"))
        mini_parede = html.DIV(celulas_mini, Class="mini-wall", title=f"Parede de {adversario.nome}")

        texto_btn = "Voltar ao meu tabuleiro" if ver_adversario else "Ver tabuleiro do adversário"
        btn = html.BUTTON(texto_btn, Class="azul-btn", type="button")
        btn.attrs["aria-pressed"] = "true" if ver_adversario else "false"
        if ao_alternar:
            btn.bind("click", lambda ev: ao_alternar())

        self.base = html.DIV([info, mini_parede, btn], Class="opponent-summary")

    def monta(self):
        """Retorna o componente DOM do resumo do adversário."""
        return self.base


class CentroMesa:
    """Representa a área circular central onde ficam os ladrilhos excedentes e o marcador ``1º``."""

    def __init__(self, tamanho=128):
        """Inicializa o contêiner circular centralizado na arena dos expositores."""
        self.base = html.DIV(id="centro-mesa", Class="centro-mesa")

    def monta(self):
        """Retorna o componente DOM do centro da mesa."""
        return self.base


class Expositor:
    """Organiza os discos expositores em círculo ao redor do centro de mesa."""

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
                    rotulo=f"Pegar azulejo {_nome_cor(cor)} do centro da mesa",
                    pressionado=selecionado,
                )
            centro <= peca_centro

        elementos = [centro] + self.dentro(qtd_discos, 100, 34.0, pecas_discos)
        arena_circular = html.DIV(elementos, Class="arena-circular")
        self.base = html.DIV(arena_circular, Class="expositor-wrap")

    def dentro(self, qtd_discos, tamanho_arena, raio, pecas_discos=None):
        """Calcula as coordenadas polares e cria os elementos DOM de cada disco expositor."""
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
                    rotulo=f"Pegar azulejo {_nome_cor(cor)} do disco {idx_disco + 1}",
                    pressionado=selecionado,
                )
            return peca_div

        def disco(idx_disco, x_pct, y_pct, cores_disco):
            if not cores_disco:
                conteudo = []
            else:
                slots = (list(cores_disco) + [None, None, None, None])[:4]
                linha_1 = html.DIV(
                    [ladrilho(idx_disco, slots[0]), ladrilho(idx_disco, slots[1])],
                    Class="disco-row",
                )
                linha_2 = html.DIV(
                    [ladrilho(idx_disco, slots[2]), ladrilho(idx_disco, slots[3])],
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
        """Retorna o componente DOM da arena de expositores."""
        return self.base


class AzulGUI:
    """Controlador principal da interface web em Brython."""

    document = document
    html = html

    def monta(self, completo=True, jogadores=2):
        """Inicializa a aplicação na tela inicial, fluxo de convite (?sala=) ou retomada de sessão."""
        self.jogadores = jogadores
        self.facade = Facade(self, jogadores=jogadores)
        self.tela = "inicio"
        self.modo = "computador"
        self.papel_online = None  # "host" ou "guest"
        self.codigo_sala = ""
        self.codigo_input = ""
        self.erro_tela = ""
        self.aviso_partida = ""
        self.link_copiado = False
        self.mostrar_regras = False
        self.ver_adversario = False
        self.selecao = None
        self.aguardando_pc = False
        self.trilha_visivel = getattr(window, "innerWidth", 1024) > 640
        self.revanche_local = False
        self.revanche_remoto = False
        self.adversario_desconectado = False
        self.host_saiu = False
        self.sala_confirmada = False
        self.tentativas_id = 0
        self.timer_id = None

        self.nome_local = self._ler_nome_salvo()
        sessao = self._ler_sessao_online()

        codigo_url = self._obter_sala_da_url()
        if codigo_url is not None:
            if not validar_codigo_sala(codigo_url):
                self.erro_tela = (
                    "O código da sala no link é inválido. "
                    "Confira os 6 caracteres (sem 0, O, 1 ou I)."
                )
                self.atualizar_tela()
                return

            codigo_norm = normalizar_codigo_sala(codigo_url)
            self.codigo_sala = codigo_norm
            self.codigo_input = codigo_norm

            if sessao and sessao.get("codigo") == codigo_norm and sessao.get("role") == "guest":
                self._retomar_como_convidado(sessao)
                return

            if self._tem_nome_salvo():
                self.entrar_sala_online(codigo_norm)
            else:
                self.tela = "convite"
                self.atualizar_tela()
            return

        if sessao and sessao.get("estado") and not sessao["estado"].get("jogo_encerrado"):
            self.sessao_pendente = sessao
        else:
            self.sessao_pendente = None

        self.atualizar_tela()

    def _ler_nome_salvo(self):
        try:
            salvo = window.sessionStorage.getItem(CHAVE_NOME)
            return limpar_nome_jogador(salvo, "Você")
        except Exception:
            return "Você"

    def _tem_nome_salvo(self):
        try:
            salvo = window.sessionStorage.getItem(CHAVE_NOME)
            return bool(salvo and str(salvo).strip())
        except Exception:
            return False

    def _salvar_nome(self, nome):
        limpo = limpar_nome_jogador(nome, "Você")
        self.nome_local = limpo
        try:
            window.sessionStorage.setItem(CHAVE_NOME, limpo)
        except Exception:
            pass
        return limpo

    def _ler_sessao_online(self):
        try:
            bruto = window.sessionStorage.getItem(CHAVE_SESSAO_ONLINE)
            if bruto:
                return json.loads(bruto)
        except Exception:
            return None
        return None

    def _salvar_sessao_online(self):
        if self.modo != "online" or not self.codigo_sala or not self.papel_online:
            return
        try:
            dados = {
                "role": self.papel_online,
                "codigo": self.codigo_sala,
                "nome_local": self.nome_local,
                "estado": self.facade.exportar_estado(),
            }
            window.sessionStorage.setItem(CHAVE_SESSAO_ONLINE, json.dumps(dados))
        except Exception:
            pass

    def _limpar_sessao_online(self):
        self.sessao_pendente = None
        try:
            window.sessionStorage.removeItem(CHAVE_SESSAO_ONLINE)
        except Exception:
            pass

    def _obter_sala_da_url(self):
        try:
            busca = str(window.location.search or "")
            if not busca.startswith("?"):
                return None
            for parte in busca[1:].split("&"):
                if "=" in parte:
                    chave, valor = parte.split("=", 1)
                    if chave == "sala":
                        return valor
        except Exception:
            pass
        return None

    def _limpar_parametro_url(self):
        try:
            base = f"{window.location.pathname}"
            window.history.replaceState({}, "", base)
        except Exception:
            pass

    def _link_convite(self):
        try:
            origem = str(window.location.origin or "")
            caminho = str(window.location.pathname or "/")
            return f"{origem}{caminho}?sala={self.codigo_sala}"
        except Exception:
            return f"?sala={self.codigo_sala}"

    def _cancelar_timers(self):
        if self.timer_id is not None:
            try:
                timer.clear_timeout(self.timer_id)
            except Exception:
                pass
            self.timer_id = None

    def _p2p_disponivel(self):
        p2p = getattr(window, "AzulP2P", None)
        return p2p is not None and p2p.disponivel()

    def _enviar_p2p(self, payload):
        p2p = getattr(window, "AzulP2P", None)
        if p2p is not None:
            p2p.enviar(json.dumps(payload))

    def voltar_ao_inicio(self, encerrar_p2p=True):
        """Retorna à tela inicial limpando conexões e estado volátil da sala atual."""
        self._cancelar_timers()
        if encerrar_p2p:
            enviou_saida = False
            if self.modo == "online" and self.papel_online == "host":
                self._enviar_p2p({"tipo": "encerrar_sala", "motivo": "O anfitrião encerrou a sala."})
                enviou_saida = True
            elif self.modo == "online" and self.papel_online == "guest":
                self._enviar_p2p({"tipo": "sair"})
                enviou_saida = True
            p2p = getattr(window, "AzulP2P", None)
            if p2p is not None:
                p2p.encerrar(200 if enviou_saida else 0)
        self._limpar_sessao_online()
        self._limpar_parametro_url()
        self.tela = "inicio"
        self.modo = "computador"
        self.papel_online = None
        self.codigo_sala = ""
        self.erro_tela = ""
        self.aviso_partida = ""
        self.selecao = None
        self.aguardando_pc = False
        self.ver_adversario = False
        self.revanche_local = False
        self.revanche_remoto = False
        self.adversario_desconectado = False
        self.host_saiu = False
        self.sala_confirmada = False
        self.atualizar_tela()

    def iniciar_contra_computador(self):
        """Inicia uma partida local contra o computador."""
        self._cancelar_timers()
        self._limpar_sessao_online()
        self.modo = "computador"
        self.papel_online = None
        self.erro_tela = ""
        self.aviso_partida = ""
        self.ver_adversario = False
        self.selecao = None
        self.aguardando_pc = False
        self.revanche_local = False
        self.revanche_remoto = False
        self.adversario_desconectado = False
        self.host_saiu = False
        self.sala_confirmada = False
        self.facade = Facade(self, jogadores=self.jogadores)
        self.facade.configurar_partida(modo="computador", nome_j1=self.nome_local, nome_j2="Computador")
        self.facade.sortear_para_expositores()
        self.tela = "partida"
        self.atualizar_tela()

    def criar_sala_online(self):
        """Gera um código curto, registra o peer anfitrião e abre a sala de espera."""
        self._cancelar_timers()
        self.erro_tela = ""
        self.aviso_partida = ""
        self.ver_adversario = False
        self.selecao = None
        self.aguardando_pc = False
        self.revanche_local = False
        self.revanche_remoto = False
        self.adversario_desconectado = False
        self.host_saiu = False
        self.sala_confirmada = False
        self.link_copiado = False
        self._limpar_parametro_url()

        if not self._p2p_disponivel():
            self.erro_tela = "PeerJS não carregou. Verifique sua conexão e recarregue a página."
            self.atualizar_tela()
            return

        self.modo = "online"
        self.papel_online = "host"
        self.tentativas_id = 0

        self.facade = Facade(self, jogadores=self.jogadores)
        self.facade.configurar_partida(modo="online", nome_j1=self.nome_local, nome_j2="Convidado")
        self.facade.sortear_para_expositores()
        self._tentar_registrar_sala()

    def _tentar_registrar_sala(self, codigo_forcado=None, retomada=False):
        self.codigo_sala = codigo_forcado or gerar_codigo_sala()
        self.sala_confirmada = False
        peer_id = peer_id_da_sala(self.codigo_sala)
        self.tela = "espera"
        self.atualizar_tela()

        callbacks = {
            "onSalaCriada": lambda c: self._ao_criar_sala(c, retomada),
            "onIdIndisponivel": lambda: self._ao_id_indisponivel(retomada),
            "onConvidadoConectado": self._ao_convidado_conectado,
            "onConvidadoDesconectado": self._ao_convidado_desconectado,
            "onMensagem": self._ao_receber_mensagem_host,
            "onErro": self._ao_erro_p2p,
        }
        window.AzulP2P.criarSala(self.codigo_sala, peer_id, callbacks)

    def _garantir_timer_apuracao(self):
        if (
            self.modo == "online"
            and self.papel_online == "host"
            and self.tela == "partida"
            and self.facade.fase == "apuracao"
            and not self.facade.jogo_encerrado
            and self.timer_id is None
        ):
            self.timer_id = timer.set_timeout(self.avancar_apuracao_rodada, 2200)

    def _ao_criar_sala(self, codigo, retomada=False):
        self.codigo_sala = codigo
        self.sala_confirmada = True
        if retomada:
            self.tela = "partida"
            self.aviso_partida = f"Sala {codigo} reaberta. Aguardando adversário reconectar..."
            self._garantir_timer_apuracao()
        else:
            self.tela = "espera"
        self._salvar_sessao_online()
        self.atualizar_tela()

    def _ao_id_indisponivel(self, retomada=False):
        if retomada:
            self._ao_erro_p2p("sinalizacao", "Não foi possível reabrir o mesmo código de sala.")
            return
        self.tentativas_id += 1
        if self.tentativas_id >= 5:
            self._ao_erro_p2p("sinalizacao", "Não foi possível reservar um código de sala livre. Tente novamente.")
            return
        self._tentar_registrar_sala()

    def _ao_convidado_conectado(self):
        self.adversario_desconectado = False
        self.aviso_partida = ""
        self._enviar_p2p({"tipo": "estado", "estado": self.facade.exportar_estado(), "evento": None})
        self._garantir_timer_apuracao()
        self.atualizar_tela()

    def _ao_convidado_desconectado(self):
        if self.tela == "partida":
            self.adversario_desconectado = True
            self.revanche_local = False
            self.revanche_remoto = False
            if self.facade.jogo_encerrado:
                self.aviso_partida = f"{self.facade.computador.nome} saiu da sala."
            else:
                self.aviso_partida = f"{self.facade.computador.nome} desconectou. Aguardando reconexão..."
            self.atualizar_tela()

    def entrar_sala_online(self, codigo_bruto=None):
        """Valida o código informado e inicia conexão P2P como convidado."""
        alvo = codigo_bruto if codigo_bruto is not None else self.codigo_input
        if not validar_codigo_sala(alvo):
            self.erro_tela = (
                "Código inválido. Digite 6 letras/números válidos (sem 0, O, 1 ou I)."
            )
            self.atualizar_tela()
            return

        if not self._p2p_disponivel():
            self.erro_tela = "PeerJS não carregou. Verifique sua conexão e recarregue a página."
            self.atualizar_tela()
            return

        codigo_norm = normalizar_codigo_sala(alvo)
        codigo_url = self._obter_sala_da_url()
        if codigo_url is not None and normalizar_codigo_sala(codigo_url) != codigo_norm:
            self._limpar_parametro_url()

        self.codigo_sala = codigo_norm
        self.codigo_input = codigo_norm
        self.modo = "online"
        self.papel_online = "guest"
        self.erro_tela = ""
        self.aviso_partida = ""
        self.ver_adversario = False
        self.selecao = None
        self.aguardando_pc = False
        self.host_saiu = False
        self.adversario_desconectado = False
        self.revanche_local = False
        self.revanche_remoto = False
        self.sala_confirmada = False
        self.tela = "conectando"
        self.atualizar_tela()

        self._conectar_ao_anfitriao(retomada=False)

    def _conectar_ao_anfitriao(self, retomada=False):
        peer_id = peer_id_da_sala(self.codigo_sala)
        callbacks = {
            "onConectado": lambda: self._ao_conectar_convidado(retomada),
            "onDesconectado": self._ao_desconectar_convidado,
            "onMensagem": self._ao_receber_mensagem_convidado,
            "onErro": self._ao_erro_p2p,
        }
        window.AzulP2P.entrarSala(peer_id, callbacks)

    def _ao_conectar_convidado(self, retomada=False):
        self._enviar_p2p({
            "tipo": "hello",
            "nome": self.nome_local,
            "retomada": bool(retomada),
        })
        if retomada:
            self._enviar_p2p({"tipo": "pedir_estado"})

    def _ao_desconectar_convidado(self):
        if self.tela == "conectando":
            self._cancelar_timers()
            p2p = getattr(window, "AzulP2P", None)
            if p2p is not None:
                p2p.encerrar()
            self._limpar_sessao_online()
            self.erro_tela = "A conexão com o anfitrião foi encerrada antes de iniciar a partida. Tente novamente."
            self.tela = "convite" if self._obter_sala_da_url() else "inicio"
            self.atualizar_tela()
            return
        if self.tela == "partida":
            self.host_saiu = True
            self.revanche_local = False
            self.revanche_remoto = False
            self.aviso_partida = "Conexão com o anfitrião foi encerrada. A partida foi finalizada."
            self._limpar_sessao_online()
            self.atualizar_tela()

    def _ao_erro_p2p(self, categoria, mensagem):
        self._cancelar_timers()
        if self.tela in ("espera", "conectando", "convite", "inicio"):
            self.erro_tela = mensagem
            self.tela = "convite" if self._obter_sala_da_url() else "inicio"
            self.atualizar_tela()
        else:
            self.aviso_partida = mensagem
            self.atualizar_tela()

    def retomar_sessao_salva(self):
        """Tenta retomar uma partida online salva em sessionStorage após recarregamento."""
        sessao = getattr(self, "sessao_pendente", None)
        if not sessao:
            return
        self.nome_local = limpar_nome_jogador(sessao.get("nome_local"), "Você")
        self.codigo_sala = normalizar_codigo_sala(sessao.get("codigo"))
        self.modo = "online"
        self.papel_online = sessao.get("role")
        self.erro_tela = ""
        self.aviso_partida = ""
        try:
            self.facade = Facade(self, jogadores=self.jogadores)
            self.facade.importar_estado(sessao.get("estado"))
        except Exception:
            self._limpar_sessao_online()
            self.erro_tela = "Não foi possível restaurar a sessão anterior."
            self.atualizar_tela()
            return

        if self.papel_online == "host":
            self._tentar_registrar_sala(codigo_forcado=self.codigo_sala, retomada=True)
        else:
            self._retomar_como_convidado(sessao)

    def _retomar_como_convidado(self, sessao):
        self.nome_local = limpar_nome_jogador(sessao.get("nome_local"), "Você")
        self.codigo_sala = normalizar_codigo_sala(sessao.get("codigo"))
        self.modo = "online"
        self.papel_online = "guest"
        try:
            self.facade = Facade(self, jogadores=self.jogadores)
            self.facade.importar_estado(sessao.get("estado"))
        except Exception:
            self._limpar_sessao_online()
            self.erro_tela = "Sessão salva inválida. Entre novamente na sala."
            self.tela = "convite"
            self.atualizar_tela()
            return
        self.tela = "conectando"
        self.atualizar_tela()
        self._conectar_ao_anfitriao(retomada=True)

    def _parse_msg_json(self, json_str):
        try:
            dados = json.loads(str(json_str))
            if isinstance(dados, dict) and isinstance(dados.get("tipo"), str):
                return dados
        except Exception:
            pass
        return None

    def _ao_receber_mensagem_host(self, json_str):
        msg = self._parse_msg_json(json_str)
        if not msg:
            return
        tipo = msg["tipo"]

        if tipo == "hello":
            nome_conv = limpar_nome_jogador(msg.get("nome"), "Adversário")
            self.facade.computador.nome = nome_conv
            if self.tela == "espera":
                self.facade.ultimo_log = (
                    f"Rodada {self.facade.rodada} — {self.facade.humano.nome} começa! "
                    "Escolha um azulejo."
                )
                self.tela = "partida"
            self.adversario_desconectado = False
            self.aviso_partida = ""
            self._salvar_sessao_online()
            self._enviar_p2p({"tipo": "estado", "estado": self.facade.exportar_estado(), "evento": None})
            self._garantir_timer_apuracao()
            self.atualizar_tela()
            return

        if tipo == "pedir_estado":
            self.adversario_desconectado = False
            self.aviso_partida = ""
            self._enviar_p2p({"tipo": "estado", "estado": self.facade.exportar_estado(), "evento": None})
            self._garantir_timer_apuracao()
            self.atualizar_tela()
            return

        if tipo == "jogada":
            origem = msg.get("origem")
            idx_disco = msg.get("idx_disco")
            cor = msg.get("cor")
            idx_linha = msg.get("idx_linha")
            ok, resultado = self.facade.executar_jogada_jogador(1, origem, idx_disco, cor, idx_linha)
            if not ok:
                self._enviar_p2p({"tipo": "jogada_recusada", "motivo": resultado})
                return

            self.aviso_partida = ""
            self._salvar_sessao_online()
            self._enviar_p2p({"tipo": "estado", "estado": self.facade.exportar_estado(), "evento": resultado})
            self.atualizar_tela()
            if resultado == "fim_rodada":
                self._cancelar_timers()
                self.timer_id = timer.set_timeout(self.avancar_apuracao_rodada, 2200)
            return

        if tipo == "revanche_aceitar":
            if not self.facade.jogo_encerrado:
                return
            self.revanche_remoto = True
            if self.revanche_local:
                self._iniciar_revanche_online_host()
            else:
                self.atualizar_tela()
            return

        if tipo == "sair":
            self.adversario_desconectado = True
            self.revanche_local = False
            self.revanche_remoto = False
            self.aviso_partida = f"{self.facade.computador.nome} saiu da sala."
            self.atualizar_tela()

    def _ao_receber_mensagem_convidado(self, json_str):
        msg = self._parse_msg_json(json_str)
        if not msg:
            return
        tipo = msg["tipo"]

        if tipo == "erro":
            self.erro_tela = str(msg.get("mensagem") or "Erro na sala.")
            window.AzulP2P.encerrar()
            self._limpar_sessao_online()
            self.tela = "convite" if self._obter_sala_da_url() else "inicio"
            self.atualizar_tela()
            return

        if tipo in ("estado", "revanche_iniciada"):
            try:
                self.facade.importar_estado(msg.get("estado"))
            except Exception:
                return
            if tipo == "revanche_iniciada":
                self.revanche_local = False
                self.revanche_remoto = False
                self.ver_adversario = False
            self.selecao = None
            self.aviso_partida = ""
            self.host_saiu = False
            self.tela = "partida"
            self._salvar_sessao_online()
            self.atualizar_tela()
            return

        if tipo == "jogada_recusada":
            self.aviso_partida = str(msg.get("motivo") or "Jogada recusada pelo anfitrião.")
            self.selecao = None
            self.atualizar_tela()
            return

        if tipo == "revanche_proposta":
            self.revanche_remoto = True
            if self.revanche_local:
                self._enviar_p2p({"tipo": "revanche_aceitar"})
            self.atualizar_tela()
            return

        if tipo == "encerrar_sala":
            self.host_saiu = True
            self.revanche_local = False
            self.revanche_remoto = False
            self.aviso_partida = str(msg.get("motivo") or "O anfitrião encerrou a partida.")
            window.AzulP2P.encerrar()
            self._limpar_sessao_online()
            self.atualizar_tela()

    def _iniciar_revanche_online_host(self):
        self.revanche_local = False
        self.revanche_remoto = False
        self.ver_adversario = False
        self.selecao = None
        self.facade.reiniciar_partida()
        self._salvar_sessao_online()
        self._enviar_p2p({"tipo": "revanche_iniciada", "estado": self.facade.exportar_estado()})
        self.atualizar_tela()

    def solicitar_revanche(self):
        """Processa pedido de revanche no modo computador ou online."""
        if self.modo == "computador":
            self.iniciar_contra_computador()
            return

        if self.host_saiu:
            return

        self.revanche_local = True
        if self.papel_online == "host":
            if self.revanche_remoto:
                self._iniciar_revanche_online_host()
            else:
                self._enviar_p2p({"tipo": "revanche_proposta", "por": self.facade.humano.nome})
                self.atualizar_tela()
        else:
            self._enviar_p2p({"tipo": "revanche_aceitar"})
            self.atualizar_tela()

    def _indice_local(self):
        if self.modo == "online" and self.papel_online == "guest":
            return 1
        return 0

    def _minha_vez(self):
        if self.facade.jogo_encerrado or self.facade.fase != "coleta":
            return False
        if self.modo == "computador":
            return not self.aguardando_pc and self.facade.turno_atual == 0
        if self.host_saiu:
            return False
        return self.facade.turno_atual == self._indice_local()

    def alternar_trilha(self, ev=None):
        """Alterna a exibição da trilha de pontuação 0–100."""
        self.trilha_visivel = not self.trilha_visivel
        self.atualizar_tela()

    def alternar_perspectiva(self):
        """Alterna entre o tabuleiro local e o tabuleiro do adversário (somente leitura)."""
        self.ver_adversario = not self.ver_adversario
        self.atualizar_tela()

    def selecionar_peca_expositor(self, origem, idx_disco, cor):
        """Registra o primeiro clique do usuário selecionando origem e cor dos azulejos."""
        if not self._minha_vez():
            return
        self.selecao = (origem, idx_disco, cor)
        self.aviso_partida = ""
        self.atualizar_tela()

    def escolher_linha_modelo(self, idx_linha):
        """Registra o segundo clique do usuário aplicando ou enviando a jogada."""
        if not self._minha_vez() or self.ver_adversario or self.selecao is None:
            return
        origem, idx_disco, cor = self.selecao

        if self.modo == "computador":
            resultado = self.facade.executar_jogada_humano(origem, idx_disco, cor, idx_linha)
            if resultado == "fim_rodada":
                self.selecao = None
                self.aguardando_pc = True
                self.atualizar_tela()
                self.timer_id = timer.set_timeout(self.avancar_apuracao_rodada, 2500)
            elif resultado:
                self.selecao = None
                self.aguardando_pc = True
                self.atualizar_tela()
                self.timer_id = timer.set_timeout(self.finalizar_turno_computador, 1500)
            else:
                self.aviso_partida = "Essa linha não aceita essa cor. Escolha outra linha ou o piso."
                self.atualizar_tela()
            return

        if self.papel_online == "host":
            ok, resultado = self.facade.executar_jogada_jogador(0, origem, idx_disco, cor, idx_linha)
            if not ok:
                self.aviso_partida = resultado
                self.atualizar_tela()
                return
            self.selecao = None
            self.aviso_partida = ""
            self._salvar_sessao_online()
            self._enviar_p2p({"tipo": "estado", "estado": self.facade.exportar_estado(), "evento": resultado})
            self.atualizar_tela()
            if resultado == "fim_rodada":
                self._cancelar_timers()
                self.timer_id = timer.set_timeout(self.avancar_apuracao_rodada, 2200)
            return

        # Convidado envia intenção ao anfitrião
        self.selecao = None
        self._enviar_p2p({
            "tipo": "jogada",
            "origem": origem,
            "idx_disco": idx_disco,
            "cor": int(cor),
            "idx_linha": int(idx_linha),
        })
        self.atualizar_tela()

    def finalizar_turno_computador(self):
        """Executa o turno do computador e devolve a vez ou inicia a apuração."""
        self.timer_id = None
        if self.tela != "partida" or self.modo != "computador":
            return
        status = self.facade.executar_turno_computador()
        if status == "fim_rodada":
            self.atualizar_tela()
            self.timer_id = timer.set_timeout(self.avancar_apuracao_rodada, 2500)
        else:
            self.aguardando_pc = False
            self.atualizar_tela()

    def avancar_apuracao_rodada(self):
        """Avança passo a passo o assentamento na parede (e sincroniza online pelo anfitrião)."""
        self.timer_id = None
        if self.tela != "partida":
            return
        status = self.facade.executar_proximo_passo_apuracao()
        if self.modo == "online":
            self._salvar_sessao_online()
            self._enviar_p2p({"tipo": "estado", "estado": self.facade.exportar_estado(), "evento": status})

        if status == "continuar":
            self.atualizar_tela()
            self.timer_id = timer.set_timeout(self.avancar_apuracao_rodada, 2200)
        elif status == "pc_inicia" and self.modo == "computador":
            self.aguardando_pc = True
            self.atualizar_tela()
            self.timer_id = timer.set_timeout(self.finalizar_turno_computador, 1500)
        else:
            self.aguardando_pc = False
            self.atualizar_tela()

    def _montar_cabecalho_inicial(self, subtitulo="Azulejos & Estratégia", usar_logo_completa=False):
        if usar_logo_completa:
            return html.DIV(
                [
                    html.H1("AZUL", Class="sr-only"),
                    html.DIV(
                        html.IMG(
                            src="logo-azul.webp",
                            alt="Azul — Aqui a estratégia é provada ao limite",
                            Class="home-logo",
                        ),
                        Class="home-logo-wrap",
                    ),
                ],
                Class="home-header",
            )
        return html.DIV(
            [
                html.IMG(
                    src="brasao-azul.webp",
                    alt="Brasão do Azul",
                    Class="home-crest",
                ),
                html.H1("AZUL", Class="home-title"),
                html.DIV(subtitulo, Class="azul-subtitle"),
            ],
            Class="home-header",
        )

    def _renderizar_inicio(self):
        elementos = [self._montar_cabecalho_inicial(usar_logo_completa=True)]

        if self.erro_tela:
            elementos.append(html.DIV(self.erro_tela, Class="azul-alert", role="alert"))

        if getattr(self, "sessao_pendente", None):
            cod = self.sessao_pendente.get("codigo", "")
            btn_retomar = html.BUTTON("Retomar partida", Class="azul-btn is-primary", type="button")
            btn_retomar.bind("click", lambda ev: self.retomar_sessao_salva())
            btn_descartar = html.BUTTON("Descartar", Class="azul-btn", type="button")
            btn_descartar.bind("click", lambda ev: (self._limpar_sessao_online(), self.atualizar_tela()))
            elementos.append(
                html.DIV(
                    [
                        html.SPAN(f"Partida online em andamento encontrada (sala {cod})."),
                        html.DIV([btn_retomar, btn_descartar], style="display:flex; gap:0.4rem; flex-wrap:wrap;"),
                    ],
                    Class="azul-alert is-info",
                    role="status",
                    **{"aria-live": "polite"},
                )
            )

        inp_nome = html.INPUT(
            id="input-nome-jogador",
            Class="azul-input",
            type="text",
            maxlength="20",
            placeholder="Você",
            value=self.nome_local,
        )
        inp_nome.bind("input", lambda ev: self._salvar_nome(ev.target.value))
        campo_nome = html.DIV(
            [html.LABEL("Seu nome (opcional)", For="input-nome-jogador", Class="home-label"), inp_nome],
            Class="home-field",
        )
        elementos.append(campo_nome)

        btn_pc = html.BUTTON("Jogar contra o computador", Class="azul-btn is-primary", type="button")
        btn_pc.bind("click", lambda ev: (self._salvar_nome(inp_nome.value), self.iniciar_contra_computador()))

        btn_criar = html.BUTTON("Criar sala online", Class="azul-btn", type="button")
        btn_criar.bind("click", lambda ev: (self._salvar_nome(inp_nome.value), self.criar_sala_online()))

        elementos.append(html.DIV([btn_pc, btn_criar], Class="home-actions"))

        inp_codigo = html.INPUT(
            id="input-codigo-sala",
            Class="azul-input",
            type="text",
            maxlength="12",
            placeholder="Ex.: A7K9M2",
            value=self.codigo_input,
        )

        def ao_digitar_codigo(ev):
            self.codigo_input = ev.target.value

        inp_codigo.bind("input", ao_digitar_codigo)

        def ao_entrar_codigo(ev=None):
            self._salvar_nome(inp_nome.value)
            self.entrar_sala_online(inp_codigo.value)

        inp_codigo.bind("keydown", lambda ev: ao_entrar_codigo() if getattr(ev, "key", "") == "Enter" else None)

        btn_entrar = html.BUTTON("Entrar", Class="azul-btn is-gold", type="button")
        btn_entrar.bind("click", ao_entrar_codigo)

        bloco_entrar = html.DIV(
            [
                html.LABEL("Entrar numa sala", For="input-codigo-sala", Class="home-label"),
                html.DIV([inp_codigo, btn_entrar], Class="home-join-row"),
            ],
            Class="home-divider",
        )
        elementos.append(bloco_entrar)

        btn_regras = html.BUTTON(
            "Ocultar regras" if self.mostrar_regras else "Como jogar",
            Class="azul-btn",
            type="button",
        )
        btn_regras.attrs["aria-expanded"] = "true" if self.mostrar_regras else "false"
        btn_regras.bind("click", lambda ev: (setattr(self, "mostrar_regras", not self.mostrar_regras), self.atualizar_tela()))
        elementos.append(btn_regras)

        if self.mostrar_regras:
            regras = html.DIV(
                [
                    html.STRONG("Resumo rápido:"),
                    html.UL([
                        html.LI("Escolha uma cor de um disco (ou do centro) e coloque em uma linha de modelo."),
                        html.LI("Peças que sobrarem no disco vão para o centro; quem pegar do centro primeiro leva a ficha 1º (-1 pt) e começa a próxima rodada."),
                        html.LI("Ao esvaziar a mesa, linhas completas vão para a parede e somam pontos por adjacência."),
                        html.LI("A partida termina quando alguém completa uma linha horizontal na parede (+bônus finais)."),
                    ]),
                ],
                Class="home-rules",
            )
            elementos.append(regras)

        return html.MAIN(html.DIV(elementos, Class="home-card is-dark"), Class="home-shell")

    def _renderizar_convite(self):
        elementos = [self._montar_cabecalho_inicial(f"Convite para sala {self.codigo_sala}")]

        if self.erro_tela:
            elementos.append(html.DIV(self.erro_tela, Class="azul-alert", role="alert"))

        inp_nome = html.INPUT(
            id="input-nome-convite",
            Class="azul-input",
            type="text",
            maxlength="20",
            placeholder="Seu nome",
            value="" if self.nome_local == "Você" else self.nome_local,
        )
        campo_nome = html.DIV(
            [html.LABEL("Como deseja ser chamado na partida?", For="input-nome-convite", Class="home-label"), inp_nome],
            Class="home-field",
        )
        elementos.append(campo_nome)

        btn_entrar = html.BUTTON("Entrar na sala", Class="azul-btn is-primary", type="button")
        btn_entrar.bind(
            "click",
            lambda ev: (self._salvar_nome(inp_nome.value), self.entrar_sala_online(self.codigo_sala)),
        )
        btn_voltar = html.BUTTON("Voltar ao início", Class="azul-btn", type="button")
        btn_voltar.bind("click", lambda ev: self.voltar_ao_inicio())

        elementos.append(html.DIV([btn_entrar, btn_voltar], Class="home-actions"))
        return html.MAIN(html.DIV(elementos, Class="home-card is-dark"), Class="home-shell")

    def _renderizar_espera(self):
        btn_cancelar = html.BUTTON("Cancelar e voltar", Class="azul-btn", type="button")
        btn_cancelar.bind("click", lambda ev: self.voltar_ao_inicio())

        if not self.sala_confirmada:
            card = html.DIV(
                [
                    self._montar_cabecalho_inicial("Conectando ao servidor"),
                    html.DIV(
                        [
                            html.DIV(Class="azul-spinner", style="width:20px; height:20px; margin:0; border-width:3px;"),
                            html.SPAN("Criando sala..."),
                        ],
                        Class="lobby-status",
                        role="status",
                        **{"aria-live": "polite"},
                    ),
                    btn_cancelar,
                ],
                Class="home-card is-dark",
            )
            return html.MAIN(card, Class="home-shell")

        link = self._link_convite()
        texto_whats = quote(f"Vamos jogar Azul online! Entre na minha sala ({self.codigo_sala}): {link}")
        url_whats = f"https://wa.me/?text={texto_whats}"

        btn_copiar = html.BUTTON(
            "Link copiado!" if self.link_copiado else "Copiar link",
            Class="azul-btn is-primary",
            type="button",
        )

        def ao_copiar(ev):
            window.AzulP2P.copiarTexto(link)
            self.link_copiado = True
            self.atualizar_tela()

        btn_copiar.bind("click", ao_copiar)

        btn_whats = html.A(
            "Compartilhar no WhatsApp",
            href=url_whats,
            target="_blank",
            rel="noopener noreferrer",
            Class="azul-btn is-whatsapp",
        )

        card = html.DIV(
            [
                self._montar_cabecalho_inicial("Sala online criada"),
                html.DIV(
                    [
                        html.DIV("Código da sala", Class="section-label"),
                        html.DIV(self.codigo_sala, Class="lobby-code"),
                    ],
                    Class="lobby-code-box",
                ),
                html.DIV(link, Class="lobby-link-box"),
                html.DIV([btn_copiar, btn_whats], Class="lobby-actions"),
                html.DIV(
                    [
                        html.DIV(Class="azul-spinner", style="width:20px; height:20px; margin:0; border-width:3px;"),
                        html.SPAN("Aguardando adversário..."),
                    ],
                    Class="lobby-status",
                    role="status",
                    **{"aria-live": "polite"},
                ),
                btn_cancelar,
            ],
            Class="home-card is-dark",
        )
        return html.MAIN(card, Class="home-shell")

    def _renderizar_conectando(self):
        btn_cancelar = html.BUTTON("Cancelar", Class="azul-btn", type="button")
        btn_cancelar.bind("click", lambda ev: self.voltar_ao_inicio())
        card = html.DIV(
            [
                self._montar_cabecalho_inicial(f"Sala {self.codigo_sala}"),
                html.DIV(
                    [
                        html.DIV(Class="azul-spinner", style="width:28px; height:28px; margin:0;"),
                        html.SPAN(f"Conectando à sala {self.codigo_sala}..."),
                    ],
                    Class="lobby-status",
                    role="status",
                    **{"aria-live": "polite"},
                ),
                btn_cancelar,
            ],
            Class="home-card is-dark",
        )
        return html.MAIN(card, Class="home-shell")

    def _renderizar_partida(self):
        idx_local = self._indice_local()
        idx_adv = 1 - idx_local
        jogador_local = self.facade.obter_jogador(idx_local)
        jogador_adv = self.facade.obter_jogador(idx_adv)

        subtitulo = f"Sala {self.codigo_sala}" if self.modo == "online" else "vs Computador"
        marca = html.DIV(
            [
                html.IMG(src="brasao-azul.webp", alt="", Class="azul-brand-crest", **{"aria-hidden": "true"}),
                html.SPAN("AZUL", Class="azul-title"),
                html.SPAN(subtitulo, Class="azul-subtitle"),
            ],
            Class="azul-brand",
        )

        if self.facade.fase == "fim":
            texto_turno = "Fim"
            texto_turno_longo = "Partida encerrada"
            classe_turno = "turn-pill"
        elif self.facade.fase == "apuracao":
            texto_turno = "Apuração"
            texto_turno_longo = "Apuração da parede"
            classe_turno = "turn-pill"
        elif self._minha_vez():
            texto_turno = "Sua vez"
            texto_turno_longo = "Sua vez"
            classe_turno = "turn-pill"
        else:
            vez_de = self.facade.obter_jogador(self.facade.turno_atual).nome
            texto_turno = f"Vez: {vez_de}"
            texto_turno_longo = f"Vez de {vez_de}"
            classe_turno = "turn-pill is-opponent"

        btn_trilha = html.BUTTON(
            "Fechar trilha" if self.trilha_visivel else "Trilha 0–100",
            Class="azul-btn",
            type="button",
            title="Fechar trilha 0–100" if self.trilha_visivel else "Mostrar trilha 0–100",
        )
        btn_trilha.attrs["aria-expanded"] = "true" if self.trilha_visivel else "false"
        btn_trilha.attrs["aria-controls"] = "trilha-pontuacao"
        btn_trilha.bind("click", self.alternar_trilha)

        btn_adv_header = html.BUTTON(
            "Meu" if self.ver_adversario else "Adv.",
            Class="azul-btn mobile-adv-btn",
            type="button",
            title="Alternar visão do adversário",
        )
        btn_adv_header.attrs["aria-pressed"] = "true" if self.ver_adversario else "false"
        btn_adv_header.attrs["aria-label"] = (
            "Voltar ao meu tabuleiro" if self.ver_adversario else "Ver tabuleiro do adversário"
        )
        btn_adv_header.bind("click", lambda ev: self.alternar_perspectiva())

        btn_sair = html.BUTTON("Início", Class="azul-btn", type="button")
        btn_sair.bind("click", lambda ev: self.voltar_ao_inicio())

        acoes_placar = html.DIV(
            [
                btn_trilha,
                btn_adv_header,
                btn_sair,
            ],
            Class="scoreboard-actions",
        )

        placar = html.DIV(
            [
                html.SPAN(
                    [
                        html.SPAN(Class="score-dot", style="background-color: var(--cor-humano);"),
                        html.SPAN(f"{self.facade.humano.nome}:", Class="score-name"),
                        html.SPAN(f" {self.facade.humano.pontos}", Class="score-pts"),
                        html.SPAN(" pts", Class="score-pts-unit"),
                    ],
                    Class="score-pill",
                ),
                html.SPAN(
                    [
                        html.SPAN(Class="score-dot", style="background-color: var(--cor-pc);"),
                        html.SPAN(f"{self.facade.computador.nome}:", Class="score-name"),
                        html.SPAN(f" {self.facade.computador.pontos}", Class="score-pts"),
                        html.SPAN(" pts", Class="score-pts-unit"),
                    ],
                    Class="score-pill",
                ),
                html.SPAN(texto_turno, Class=f"{classe_turno} mobile-turn-pill"),
                acoes_placar,
            ],
            Class="azul-scoreboard",
        )
        cabecalho = html.HEADER([marca, placar], Class="azul-header")

        trilho = TrilhoPontuacao(
            pontos_humano=self.facade.humano.pontos,
            pontos_pc=self.facade.computador.pontos,
            nome_humano=self.facade.humano.nome,
            nome_pc=self.facade.computador.nome,
            visivel=self.trilha_visivel,
        ).monta()

        # Barra de status com turno explícito e quem começou a rodada
        quem_comecou = self.facade.obter_jogador(self.facade.quem_comecou_rodada).nome

        barra_status = html.DIV(
            [
                html.SPAN(texto_turno_longo, Class=classe_turno),
                html.SPAN(f"Rodada {self.facade.rodada} · Iniciada por {quem_comecou}", Class="round-meta"),
                html.SPAN(self.facade.ultimo_log),
            ],
            Class="azul-status-bar",
            role="status",
            **{"aria-live": "polite"},
        )

        elementos_app = [cabecalho, trilho, barra_status]

        if self.aviso_partida:
            itens_aviso = [html.SPAN(self.aviso_partida)]
            if self.host_saiu:
                btn_nova_sala = html.BUTTON("Criar sala nova", Class="azul-btn is-primary", type="button")
                btn_nova_sala.bind("click", lambda ev: (self._limpar_sessao_online(), self.criar_sala_online()))
                btn_voltar = html.BUTTON("Voltar ao início", Class="azul-btn", type="button")
                btn_voltar.bind("click", lambda ev: self.voltar_ao_inicio())
                itens_aviso.append(html.DIV([btn_nova_sala, btn_voltar], style="display:flex; gap:0.4rem; flex-wrap:wrap;"))
            elif self.adversario_desconectado:
                btn_encerrar = html.BUTTON("Encerrar partida", Class="azul-btn", type="button")
                btn_encerrar.bind("click", lambda ev: self.voltar_ao_inicio())
                itens_aviso.append(btn_encerrar)
            elementos_app.append(html.DIV(itens_aviso, Class="azul-alert", role="alert"))

        if self.facade.jogo_encerrado:
            if self.facade.vencedor == "empate":
                titulo_fim = "Empate técnico!"
            elif self.facade.vencedor == idx_local:
                titulo_fim = f"Você venceu, {jogador_local.nome}!"
            else:
                titulo_fim = f"{jogador_adv.nome} venceu a partida!"

            acoes_fim = []
            if not self.host_saiu and not self.adversario_desconectado:
                if self.modo == "computador":
                    btn_rev = html.BUTTON("Revanche", Class="azul-btn is-gold", type="button")
                    btn_rev.bind("click", lambda ev: self.solicitar_revanche())
                    acoes_fim.append(btn_rev)
                else:
                    if self.revanche_local and not self.revanche_remoto:
                        acoes_fim.append(
                            html.SPAN(f"Aguardando {jogador_adv.nome} aceitar a revanche...", Class="round-meta")
                        )
                    elif self.revanche_remoto and not self.revanche_local:
                        btn_aceitar = html.BUTTON(
                            f"Aceitar revanche de {jogador_adv.nome}",
                            Class="azul-btn is-gold",
                            type="button",
                        )
                        btn_aceitar.bind("click", lambda ev: self.solicitar_revanche())
                        acoes_fim.append(btn_aceitar)
                    else:
                        btn_rev = html.BUTTON("Revanche", Class="azul-btn is-gold", type="button")
                        btn_rev.bind("click", lambda ev: self.solicitar_revanche())
                        acoes_fim.append(btn_rev)

            btn_inicio = html.BUTTON("Voltar ao início", Class="azul-btn", type="button")
            btn_inicio.bind("click", lambda ev: self.voltar_ao_inicio())
            acoes_fim.append(btn_inicio)

            card_fim = html.DIV(
                [
                    html.DIV(titulo_fim, Class="endgame-title"),
                    html.DIV(
                        f"Placar final: {jogador_local.nome} {jogador_local.pontos} x {jogador_adv.pontos} {jogador_adv.nome}",
                        Class="round-meta",
                    ),
                    html.DIV(acoes_fim, Class="endgame-actions"),
                ],
                Class="endgame-card",
            )
            elementos_app.append(card_fim)

        expositores = Expositor(
            qtd_discos=len(self.facade.discos),
            pecas_discos=self.facade.discos,
            pecas_centro=self.facade.centro,
            ficha_primeiro=self.facade.ficha_primeiro_no_centro,
            selecao=self.selecao,
            ao_clicar_peca=self.selecionar_peca_expositor if self._minha_vez() else None,
        ).monta()

        resumo_adv = ResumoAdversario(
            jogador_adv,
            ver_adversario=self.ver_adversario,
            ao_alternar=self.alternar_perspectiva,
        ).monta()

        coluna_itens = [resumo_adv]
        if self.ver_adversario:
            btn_voltar_tab = html.BUTTON("Voltar ao meu tabuleiro", Class="azul-btn", type="button")
            btn_voltar_tab.bind("click", lambda ev: self.alternar_perspectiva())
            coluna_itens.append(
                html.DIV(
                    [
                        html.SPAN(f"Visualizando tabuleiro de {jogador_adv.nome} (somente leitura)"),
                        btn_voltar_tab,
                    ],
                    Class="perspective-banner",
                )
            )
            coluna_itens.append(
                TabuleiroIndividual(jogador_adv, interativo=False, somente_leitura=True).monta()
            )
        else:
            coluna_itens.append(
                TabuleiroIndividual(
                    jogador_local,
                    interativo=self._minha_vez(),
                    ao_clicar_linha=self.escolher_linha_modelo,
                ).monta()
            )

        coluna_tabuleiro = html.DIV(coluna_itens, Class="board-column")
        area_jogo_principal = html.DIV([expositores, coluna_tabuleiro], Class="azul-board-grid")
        elementos_app.append(area_jogo_principal)

        return html.MAIN(elementos_app, Class="azul-app")

    def atualizar_tela(self):
        """Reconstrói o DOM completo da página refletindo a tela e estado atuais."""
        raiz = self.document.body
        raiz.clear()

        if self.tela == "inicio":
            raiz <= self._renderizar_inicio()
        elif self.tela == "convite":
            raiz <= self._renderizar_convite()
        elif self.tela == "espera":
            raiz <= self._renderizar_espera()
        elif self.tela == "conectando":
            raiz <= self._renderizar_conectando()
        else:
            raiz <= self._renderizar_partida()


def azul(br):
    """Função de entrada chamada pelo Brython para instanciar e montar a interface."""
    br().monta()


if __name__ == "__main__":
    azul(AzulGUI)
