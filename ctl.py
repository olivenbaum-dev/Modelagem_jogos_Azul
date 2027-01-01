""" Request controller.

Classes neste módulo:
    - :py:class:`TabuleiroJogador` guarda o estado individual de cada jogador.
    - :py:class:`Facade` interface única entre a GUI e as regras do jogo.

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

import json
from random import shuffle, choice

PECAS = 20
CORES = 5
EXPO = {2: 5, 3: 7, 4: 9}
VALORES_PENALIDADE = [-1, -1, -2, -2, -2, -3, -3]
VERSAO_ESTADO = 1
ALFABETO_SALA = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
TAMANHO_CODIGO_SALA = 6
NOMES_CORES = {
    0: "Azul",
    1: "Amarelo",
    2: "Vermelho",
    3: "Preto",
    4: "Branco",
}


def limpar_nome_jogador(nome, padrao="Você"):
    """Normaliza e limita o nome do jogador para exibição segura."""
    texto = " ".join(str(nome or "").split())
    if not texto:
        return padrao
    return texto[:20]


def normalizar_codigo_sala(codigo):
    """Remove espaços/hífens e converte o código da sala para maiúsculas."""
    texto = str(codigo or "").upper()
    return "".join(ch for ch in texto if ch not in (" ", "-", "_", "\t", "\n"))


def validar_codigo_sala(codigo):
    """Verifica se o código normalizado possui 6 caracteres válidos sem ambiguidade."""
    norm = normalizar_codigo_sala(codigo)
    if len(norm) != TAMANHO_CODIGO_SALA:
        return False
    return all(ch in ALFABETO_SALA for ch in norm)


def gerar_codigo_sala(tamanho=TAMANHO_CODIGO_SALA):
    """Gera um código curto de sala com caracteres legíveis (sem 0/O/1/I)."""
    return "".join(choice(ALFABETO_SALA) for _ in range(tamanho))


def peer_id_da_sala(codigo):
    """Retorna o ID namespaced usado no PeerJS para evitar colisões na sinalização pública."""
    return f"azul-sala-{normalizar_codigo_sala(codigo)}"


class TabuleiroJogador:
    """Representa o tabuleiro individual de um jogador (linhas de modelo, parede e penalidades)."""
    def __init__(self, nome):
        self.nome = nome
        self.linhas_modelo = [[] for _ in range(5)]
        self.parede = [[False] * 5 for _ in range(5)]
        self.penalidades = []
        self.descarte = []
        self.pontos = 0

    def coluna_da_cor(self, idx_linha, cor_alvo):
        """Retorna a coluna (0..4) correspondente à cor na linha da parede."""
        return (idx_linha + cor_alvo) % 5

    def linha_aceita_cor(self, idx_linha, cor_alvo):
        linha_atual = self.linhas_modelo[idx_linha]
        capacidade = idx_linha + 1
        if len(linha_atual) >= capacidade:
            return False
        if linha_atual and linha_atual[0] != cor_alvo:
            return False
        col_parede = self.coluna_da_cor(idx_linha, cor_alvo)
        if self.parede[idx_linha][col_parede]:
            return False
        return True

    def adicionar_pecas_na_linha(self, idx_linha, pecas):
        capacidade = idx_linha + 1
        vagas = capacidade - len(self.linhas_modelo[idx_linha])
        self.linhas_modelo[idx_linha].extend(pecas[:vagas])
        if len(pecas) > vagas:
            self.penalidades.extend(pecas[vagas:])

    def _pontuar_azulejo(self, linha, col):
        """Calcula os pontos de adjacência horizontal e vertical de um azulejo recém-assentado."""
        horiz = 1
        c = col - 1
        while c >= 0 and self.parede[linha][c]:
            horiz += 1
            c -= 1
        c = col + 1
        while c < 5 and self.parede[linha][c]:
            horiz += 1
            c += 1

        vert = 1
        r = linha - 1
        while r >= 0 and self.parede[r][col]:
            vert += 1
            r -= 1
        r = linha + 1
        while r < 5 and self.parede[r][col]:
            vert += 1
            r += 1

        if horiz > 1 and vert > 1:
            return horiz + vert
        return max(horiz, vert)

    def assentar_uma_linha(self, idx_linha):
        """Assenta 1 linha específica na parede, atualiza os pontos e retorna o ganho."""
        capacidade = idx_linha + 1
        linha = self.linhas_modelo[idx_linha]
        if len(linha) != capacidade:
            return 0, None
        cor = linha[0]
        col = self.coluna_da_cor(idx_linha, cor)
        self.parede[idx_linha][col] = True
        ganho = self._pontuar_azulejo(idx_linha, col)
        if capacidade > 1:
            self.descarte.extend(linha[1:])
        self.linhas_modelo[idx_linha] = []
        self.pontos += ganho
        return ganho, cor

    def aplicar_penalidades_rodada(self):
        """Desconta as penalidades da trilha do chão e limpa a trilha."""
        qtd_penalidades = min(len(self.penalidades), len(VALORES_PENALIDADE))
        perda = sum(abs(VALORES_PENALIDADE[i]) for i in range(qtd_penalidades))
        for item in self.penalidades:
            if item != "primeiro":
                self.descarte.append(item)
        self.penalidades = []
        self.pontos = max(0, self.pontos - perda)
        return perda

    def tem_linha_horizontal_completa(self):
        """Verifica condição de encerramento da partida (ao menos 1 linha cheia na parede)."""
        return any(all(linha) for linha in self.parede)

    def calcular_bonus_finais(self):
        """Calcula bônus de fim de jogo: +2 linha completa, +7 coluna completa, +10 cor completa."""
        linhas_comp = sum(1 for r in range(5) if all(self.parede[r]))
        colunas_comp = sum(1 for c in range(5) if all(self.parede[r][c] for r in range(5)))
        cores_comp = 0
        for cor in range(5):
            if all(self.parede[r][self.coluna_da_cor(r, cor)] for r in range(5)):
                cores_comp += 1
        bonus = linhas_comp * 2 + colunas_comp * 7 + cores_comp * 10
        self.pontos += bonus
        return {
            "linhas": linhas_comp,
            "colunas": colunas_comp,
            "cores": cores_comp,
            "bonus": bonus,
        }


class Facade:
    """handle gui requests"""
    def __init__(self, azul_gui, jogadores=2):
        self.azul_gui = azul_gui
        self.fabrica = self.inicia_fabrica()
        self.expo = EXPO[jogadores]
        self.expositores = self.inicia_expositores()
        self.centro = []
        self.conjunto = []
        self.discos = []
        self.ficha_primeiro_no_centro = True
        self.proximo_primeiro = None
        self.rodada = 1
        self.jogo_encerrado = False
        self.fila_apuracao = []
        self.modo = "computador"
        self.turno_atual = 0
        self.quem_comecou_rodada = 0
        self.fase = "coleta"
        self.vencedor = None

        self.humano = TabuleiroJogador("Você")
        self.computador = TabuleiroJogador("Computador")
        self.ultimo_log = "Rodada 1 — Sua vez: clique em um azulejo nos expositores ou no centro."

    def configurar_partida(self, modo="computador", nome_j1="Você", nome_j2=None):
        """Configura o modo de jogo ('computador' ou 'online') e os nomes dos participantes."""
        self.modo = modo if modo in ("computador", "online") else "computador"
        self.humano.nome = limpar_nome_jogador(nome_j1, "Você")
        padrao_j2 = "Computador" if self.modo == "computador" else "Adversário"
        self.computador.nome = limpar_nome_jogador(nome_j2, padrao_j2)
        self.ultimo_log = (
            f"Rodada {self.rodada} — Vez de {self.humano.nome}: "
            "clique em um azulejo nos expositores ou no centro."
        )

    def obter_jogador(self, indice):
        """Retorna o tabuleiro correspondente ao índice (0 = jogador 1, 1 = jogador 2)."""
        return self.humano if indice == 0 else self.computador

    def reiniciar_partida(self):
        """Reinicia o estado da partida preservando modo e nomes configurados."""
        nome_j1 = self.humano.nome
        nome_j2 = self.computador.nome
        modo = self.modo
        self.fabrica = self.inicia_fabrica()
        self.expositores = self.inicia_expositores()
        self.conjunto = []
        self.discos = []
        self.centro = []
        self.ficha_primeiro_no_centro = True
        self.proximo_primeiro = None
        self.rodada = 1
        self.jogo_encerrado = False
        self.fila_apuracao = []
        self.turno_atual = 0
        self.quem_comecou_rodada = 0
        self.fase = "coleta"
        self.vencedor = None
        self.humano = TabuleiroJogador(nome_j1)
        self.computador = TabuleiroJogador(nome_j2)
        self.modo = modo
        self.sortear_para_expositores()
        self.ultimo_log = (
            f"Rodada 1 — Vez de {self.humano.nome}: "
            "clique em um azulejo nos expositores ou no centro."
        )

    @property
    def linhas_modelo(self):
        return self.humano.linhas_modelo

    @property
    def penalidades(self):
        return self.humano.penalidades

    def inicia_fabrica(self):
        """ Embaralha os ladrilhos e adiciona na fábrica. """
        fabrica = [f"{peca}_{cor}" for peca in range(PECAS) for cor in range(CORES)]
        shuffle(fabrica)
        return fabrica

    def inicia_expositores(self):
        """ Posiciona cada ladrilhos nos expositores e embaralha os mesmos."""
        expo = [f"expo{self.fabrica.pop()}#{pos}_{expo}" for pos in range(4) for expo in range(self.expo)]
        shuffle(expo)
        return expo

    def escolhe_ladrilho_exposto(self, ladrilho, expositor):
        self.conjunto = [exposto for exposto in expositor if ladrilho in exposto]
        pass

    def escolhe_linha_do_modelo(self, linha):
        pass

    def _puxar_peca_fabrica(self):
        """Retira 1 peça da fábrica; se acabar, reembaralha os descartes dos jogadores."""
        if not self.fabrica:
            reaproveitadas = []
            for jogador in (self.humano, self.computador):
                for idx, cor in enumerate(jogador.descarte):
                    reaproveitadas.append(f"re{idx}_{cor}")
                jogador.descarte = []
            if reaproveitadas:
                shuffle(reaproveitadas)
                self.fabrica = reaproveitadas
        if not self.fabrica:
            return None
        return int(self.fabrica.pop().split("_")[1])

    def sortear_para_expositores(self):
        """Retira 4 peças aleatórias da fábrica para cada disco expositor e reinicia o centro."""
        self.centro = []
        self.ficha_primeiro_no_centro = True
        novos_discos = []
        for _ in range(self.expo):
            disco = []
            for _ in range(4):
                peca = self._puxar_peca_fabrica()
                if peca is not None:
                    disco.append(peca)
            novos_discos.append(disco)
        self.discos = novos_discos
        return self.discos

    def mesa_vazia(self):
        """Verifica se todos os discos expositores e o centro da mesa estão vazios."""
        return not self.centro and all(len(disco) == 0 for disco in self.discos)

    def preparar_apuracao_rodada(self):
        """Monta a fila passo a passo (peça por peça) para animar a ida à parede."""
        fila = []
        for jogador in (self.humano, self.computador):
            for idx_linha in range(5):
                if len(jogador.linhas_modelo[idx_linha]) == idx_linha + 1:
                    fila.append(("assentar", jogador, idx_linha))
            if jogador.penalidades:
                fila.append(("penalidade", jogador, None))
        fila.append(("concluir_rodada", None, None))
        self.fila_apuracao = fila
        self.fase = "apuracao"
        self.ultimo_log = f"Fim da coleta da Rodada {self.rodada}! Iniciando contagem da parede..."

    def executar_proximo_passo_apuracao(self):
        """Executa 1 passo da apuração e retorna 'continuar', 'pc_inicia', 'humano_inicia' ou 'fim_jogo'."""
        if not self.fila_apuracao:
            return self._finalizar_rodada_e_avancar()

        acao, jogador, idx_linha = self.fila_apuracao.pop(0)

        if acao == "assentar":
            ganho, cor = jogador.assentar_uma_linha(idx_linha)
            nome_cor = NOMES_CORES[cor] if cor is not None else ""
            self.ultimo_log = (
                f"{jogador.nome} assentou {nome_cor} na linha {idx_linha + 1} da parede (+{ganho} pt{'s' if ganho != 1 else ''})."
            )
            return "continuar"

        if acao == "penalidade":
            perda = jogador.aplicar_penalidades_rodada()
            self.ultimo_log = f"{jogador.nome} descontou -{perda} pt{'s' if perda != 1 else ''} de penalidades."
            return "continuar"

        return self._finalizar_rodada_e_avancar()

    def _finalizar_rodada_e_avancar(self):
        """Verifica se alguém completou linha horizontal; caso contrário, inicia a próxima rodada."""
        if self.humano.tem_linha_horizontal_completa() or self.computador.tem_linha_horizontal_completa():
            self.jogo_encerrado = True
            self.fase = "fim"
            bh = self.humano.calcular_bonus_finais()
            bpc = self.computador.calcular_bonus_finais()
            if self.humano.pontos > self.computador.pontos:
                self.vencedor = 0
                vencedor_txt = f"{self.humano.nome} venceu a partida!"
            elif self.computador.pontos > self.humano.pontos:
                self.vencedor = 1
                vencedor_txt = f"{self.computador.nome} venceu a partida!"
            else:
                self.vencedor = "empate"
                vencedor_txt = "Empate técnico!"
            self.ultimo_log = (
                f"FIM DE JOGO! {vencedor_txt} "
                f"Placar final — {self.humano.nome}: {self.humano.pontos} pts (bônus +{bh['bonus']}) | "
                f"{self.computador.nome}: {self.computador.pontos} pts (bônus +{bpc['bonus']})."
            )
            return "fim_jogo"

        self.rodada += 1
        quem_comeca = self.proximo_primeiro or self.humano
        self.proximo_primeiro = None
        self.quem_comecou_rodada = 1 if quem_comeca is self.computador else 0
        self.turno_atual = self.quem_comecou_rodada
        self.fase = "coleta"
        self.sortear_para_expositores()

        if quem_comeca is self.computador:
            if self.modo == "online":
                self.ultimo_log = f"Rodada {self.rodada} — {self.computador.nome} pegou o 1º e abre a rodada!"
            else:
                self.ultimo_log = f"Rodada {self.rodada} — {self.computador.nome} pegou o 1º e abre a rodada..."
            return "pc_inicia"

        self.ultimo_log = f"Rodada {self.rodada} — {self.humano.nome} começa! Escolha um azulejo."
        return "humano_inicia"

    def _aplicar_jogada_disco(self, jogador, idx_disco, cor_alvo, idx_linha):
        """Executa a coleta em um disco (idx_linha == -1 envia direto para penalidades)."""
        pecas_disco = [int(c) for c in self.discos[idx_disco]]
        if not pecas_disco or cor_alvo not in pecas_disco:
            return False
        if idx_linha != -1 and not jogador.linha_aceita_cor(idx_linha, cor_alvo):
            return False

        selecionados = [c for c in pecas_disco if c == cor_alvo]
        excedentes_centro = [c for c in pecas_disco if c != cor_alvo]

        self.discos[idx_disco] = []
        self.centro.extend(excedentes_centro)
        if idx_linha == -1:
            jogador.penalidades.extend(selecionados)
        else:
            jogador.adicionar_pecas_na_linha(idx_linha, selecionados)
        return len(selecionados)

    def _aplicar_jogada_centro(self, jogador, cor_alvo, idx_linha):
        """Executa a coleta no centro (idx_linha == -1 envia direto para penalidades)."""
        pecas_centro = [int(c) for c in self.centro]
        if not pecas_centro or cor_alvo not in pecas_centro:
            return False
        if idx_linha != -1 and not jogador.linha_aceita_cor(idx_linha, cor_alvo):
            return False

        selecionados = [c for c in pecas_centro if c == cor_alvo]
        restantes_centro = [c for c in pecas_centro if c != cor_alvo]

        if self.ficha_primeiro_no_centro:
            self.ficha_primeiro_no_centro = False
            self.proximo_primeiro = jogador
            jogador.penalidades.append("primeiro")

        self.centro = restantes_centro
        if idx_linha == -1:
            jogador.penalidades.extend(selecionados)
        else:
            jogador.adicionar_pecas_na_linha(idx_linha, selecionados)
        return len(selecionados)

    def executar_jogada_jogador(self, indice_jogador, origem, idx_disco, cor_escolhida, idx_linha):
        """Valida e executa uma jogada para o jogador 0 ou 1, controlando turno e fase."""
        if self.jogo_encerrado or self.fase != "coleta":
            return False, "A partida não está aceitando jogadas neste momento."
        if indice_jogador not in (0, 1):
            return False, "Jogador inválido."
        if self.turno_atual != indice_jogador:
            atual = self.obter_jogador(self.turno_atual)
            return False, f"Não é a sua vez. Aguarde a jogada de {atual.nome}."
        if origem not in ("disco", "centro"):
            return False, "Origem de peças inválida."

        if (
            isinstance(cor_escolhida, bool)
            or not isinstance(cor_escolhida, int)
            or isinstance(idx_linha, bool)
            or not isinstance(idx_linha, int)
        ):
            return False, "Cor ou linha de destino inválida."

        cor_alvo = cor_escolhida
        linha_alvo = idx_linha

        if cor_alvo < 0 or cor_alvo >= CORES:
            return False, "Cor de azulejo inválida."
        if linha_alvo not in (-1, 0, 1, 2, 3, 4):
            return False, "Linha de destino inválida."

        jogador = self.obter_jogador(indice_jogador)
        if origem == "disco":
            if isinstance(idx_disco, bool) or not isinstance(idx_disco, int):
                return False, "Disco expositor inválido."
            disco_alvo = idx_disco
            if disco_alvo < 0 or disco_alvo >= len(self.discos):
                return False, "Disco expositor inexistente."
            qtd = self._aplicar_jogada_disco(jogador, disco_alvo, cor_alvo, linha_alvo)
            local_txt = f"do disco {disco_alvo + 1}"
        else:
            qtd = self._aplicar_jogada_centro(jogador, cor_alvo, linha_alvo)
            local_txt = "do centro da mesa"

        if not qtd:
            return False, "Jogada inválida para a cor ou linha escolhida."

        if self.mesa_vazia():
            self.preparar_apuracao_rodada()
            return True, "fim_rodada"

        self.turno_atual = 1 - indice_jogador
        proximo = self.obter_jogador(self.turno_atual)
        destino_txt = "penalidades" if linha_alvo == -1 else f"linha {linha_alvo + 1}"
        self.ultimo_log = (
            f"{jogador.nome} pegou {qtd}x {NOMES_CORES[cor_alvo]} {local_txt} ({destino_txt}). "
            f"Vez de {proximo.nome}."
        )
        return True, "proximo_turno"

    def executar_jogada_humano(self, origem, idx_disco, cor_escolhida, idx_linha):
        """Executa a jogada do humano; retorna 'fim_rodada', True (vez do PC) ou False."""
        if self.jogo_encerrado:
            return False
        cor_alvo = int(cor_escolhida)
        if origem == "disco":
            qtd_humano = self._aplicar_jogada_disco(self.humano, idx_disco, cor_alvo, idx_linha)
            local_txt = f"do disco {idx_disco + 1}"
        else:
            qtd_humano = self._aplicar_jogada_centro(self.humano, cor_alvo, idx_linha)
            local_txt = "do centro da mesa"

        if not qtd_humano:
            return False

        if self.mesa_vazia():
            self.preparar_apuracao_rodada()
            return "fim_rodada"

        self.turno_atual = 1
        destino_txt = "penalidades" if idx_linha == -1 else f"linha {idx_linha + 1}"
        self.ultimo_log = (
            f"{self.humano.nome} pegou {qtd_humano}x {NOMES_CORES[cor_alvo]} {local_txt} ({destino_txt}). "
            f"{self.computador.nome} pensando..."
        )
        return True

    def executar_turno_computador(self):
        """Executa a jogada do computador; retorna 'fim_rodada' se esvaziou a mesa."""
        msg_pc = self.jogar_turno_computador()
        if self.mesa_vazia():
            self.preparar_apuracao_rodada()
            return "fim_rodada"
        self.turno_atual = 0
        self.ultimo_log = f"{msg_pc} Vez de {self.humano.nome}!"
        return "turno_humano"

    def exportar_estado(self):
        """Serializa o estado completo e versionado da partida em um dicionário JSON-compatível."""
        def serializar_tab(tab):
            return {
                "nome": tab.nome,
                "linhas_modelo": [list(linha) for linha in tab.linhas_modelo],
                "parede": [list(linha) for linha in tab.parede],
                "penalidades": list(tab.penalidades),
                "descarte": list(tab.descarte),
                "pontos": int(tab.pontos),
            }

        proximo_idx = None
        if self.proximo_primeiro is self.humano:
            proximo_idx = 0
        elif self.proximo_primeiro is self.computador:
            proximo_idx = 1

        fila_serializada = []
        for acao, jog, idx_linha in self.fila_apuracao:
            idx_jog = None
            if jog is self.humano:
                idx_jog = 0
            elif jog is self.computador:
                idx_jog = 1
            fila_serializada.append([acao, idx_jog, idx_linha])

        return {
            "versao": VERSAO_ESTADO,
            "modo": self.modo,
            "rodada": int(self.rodada),
            "discos": [list(d) for d in self.discos],
            "centro": list(self.centro),
            "ficha_primeiro_no_centro": bool(self.ficha_primeiro_no_centro),
            "proximo_primeiro": proximo_idx,
            "turno_atual": int(self.turno_atual),
            "quem_comecou_rodada": int(self.quem_comecou_rodada),
            "fase": self.fase,
            "jogo_encerrado": bool(self.jogo_encerrado),
            "vencedor": self.vencedor,
            "ultimo_log": str(self.ultimo_log),
            "fabrica": list(self.fabrica),
            "fila_apuracao": fila_serializada,
            "tabuleiros": [
                serializar_tab(self.humano),
                serializar_tab(self.computador),
            ],
        }

    def importar_estado(self, dados):
        """Restaura o estado da partida de forma atômica após validação rigorosa."""
        if not isinstance(dados, dict):
            raise ValueError("Estado inválido: esperado um objeto.")
        if dados.get("versao") != VERSAO_ESTADO:
            raise ValueError("Versão de estado incompatível.")

        def eh_int_estrito(valor):
            return isinstance(valor, int) and not isinstance(valor, bool)

        def validar_cor(valor, contexto):
            if not eh_int_estrito(valor) or valor < 0 or valor >= CORES:
                raise ValueError(f"Cor inválida em {contexto}.")
            return valor

        modo = dados.get("modo")
        if modo not in ("computador", "online"):
            raise ValueError("Modo de partida inválido.")

        rodada = dados.get("rodada")
        if not eh_int_estrito(rodada) or rodada < 1 or rodada > 100:
            raise ValueError("Número de rodada inválido.")

        tabs = dados.get("tabuleiros")
        if not isinstance(tabs, list) or len(tabs) != 2:
            raise ValueError("Tabuleiros inválidos no estado.")

        def restaurar_tab(tab_dict, padrao_nome):
            if not isinstance(tab_dict, dict):
                raise ValueError("Tabuleiro inválido: esperado um objeto.")

            nome_bruto = tab_dict.get("nome")
            if nome_bruto is not None and not isinstance(nome_bruto, str):
                raise ValueError("Nome de jogador inválido.")
            tab = TabuleiroJogador(limpar_nome_jogador(nome_bruto, padrao_nome))

            linhas = tab_dict.get("linhas_modelo")
            if not isinstance(linhas, list) or len(linhas) != 5:
                raise ValueError("Linhas de modelo inválidas.")
            linhas_validadas = []
            for idx_linha, linha in enumerate(linhas):
                if not isinstance(linha, list) or len(linha) > idx_linha + 1:
                    raise ValueError(f"Linha de modelo {idx_linha + 1} inválida.")
                linhas_validadas.append([validar_cor(c, f"linha {idx_linha + 1}") for c in linha])
            tab.linhas_modelo = linhas_validadas

            parede = tab_dict.get("parede")
            if not isinstance(parede, list) or len(parede) != 5:
                raise ValueError("Parede inválida.")
            parede_validada = []
            for linha in parede:
                if not isinstance(linha, list) or len(linha) != 5:
                    raise ValueError("Dimensão de linha da parede inválida.")
                if not all(isinstance(cell, bool) for cell in linha):
                    raise ValueError("Célula da parede deve ser booleana.")
                parede_validada.append(list(linha))
            tab.parede = parede_validada

            penal_bruto = tab_dict.get("penalidades", [])
            if not isinstance(penal_bruto, list) or len(penal_bruto) > 100:
                raise ValueError("Lista de penalidades inválida.")
            penal_validada = []
            for item in penal_bruto:
                if item == "primeiro":
                    penal_validada.append("primeiro")
                else:
                    penal_validada.append(validar_cor(item, "penalidades"))
            tab.penalidades = penal_validada

            descarte_bruto = tab_dict.get("descarte", [])
            if not isinstance(descarte_bruto, list) or len(descarte_bruto) > 200:
                raise ValueError("Lista de descarte inválida.")
            tab.descarte = [validar_cor(c, "descarte") for c in descarte_bruto]

            pontos = tab_dict.get("pontos", 0)
            if not eh_int_estrito(pontos) or pontos < 0 or pontos > 1000:
                raise ValueError("Pontuação inválida.")
            tab.pontos = pontos
            return tab

        humano_novo = restaurar_tab(tabs[0], "Jogador 1")
        computador_novo = restaurar_tab(tabs[1], "Jogador 2")

        discos_brutos = dados.get("discos")
        if not isinstance(discos_brutos, list) or len(discos_brutos) != self.expo:
            raise ValueError("Quantidade de discos expositores inválida.")
        discos_novos = []
        for idx_disco, disco in enumerate(discos_brutos):
            if not isinstance(disco, list) or len(disco) > 4:
                raise ValueError(f"Disco expositor {idx_disco + 1} inválido.")
            discos_novos.append([validar_cor(c, f"disco {idx_disco + 1}") for c in disco])

        centro_bruto = dados.get("centro", [])
        if not isinstance(centro_bruto, list) or len(centro_bruto) > 100:
            raise ValueError("Centro da mesa inválido.")
        centro_novo = [validar_cor(c, "centro") for c in centro_bruto]

        ficha_primeiro = dados.get("ficha_primeiro_no_centro", False)
        if not isinstance(ficha_primeiro, bool):
            raise ValueError("Indicador de ficha primeiro inválido.")

        proximo_idx = dados.get("proximo_primeiro")
        if proximo_idx is None:
            proximo_novo = None
        elif eh_int_estrito(proximo_idx) and proximo_idx in (0, 1):
            proximo_novo = humano_novo if proximo_idx == 0 else computador_novo
        else:
            raise ValueError("Próximo primeiro jogador inválido.")

        turno_atual = dados.get("turno_atual")
        if not eh_int_estrito(turno_atual) or turno_atual not in (0, 1):
            raise ValueError("Turno atual inválido.")

        quem_comecou = dados.get("quem_comecou_rodada")
        if not eh_int_estrito(quem_comecou) or quem_comecou not in (0, 1):
            raise ValueError("Indicador de quem começou a rodada inválido.")

        fase = dados.get("fase")
        if fase not in ("coleta", "apuracao", "fim"):
            raise ValueError("Fase da partida inválida.")

        jogo_encerrado = dados.get("jogo_encerrado", False)
        if not isinstance(jogo_encerrado, bool):
            raise ValueError("Indicador de jogo encerrado inválido.")

        vencedor = dados.get("vencedor")
        if vencedor is not None:
            if eh_int_estrito(vencedor):
                if vencedor not in (0, 1):
                    raise ValueError("Índice de vencedor inválido.")
            elif isinstance(vencedor, str):
                if len(vencedor) > 32:
                    raise ValueError("Texto de vencedor inválido.")
            else:
                raise ValueError("Tipo de vencedor inválido.")

        ultimo_log = dados.get("ultimo_log", "")
        if not isinstance(ultimo_log, str) or len(ultimo_log) > 500:
            raise ValueError("Registro de último evento inválido.")

        fabrica_bruta = dados.get("fabrica", [])
        if not isinstance(fabrica_bruta, list) or len(fabrica_bruta) > 200:
            raise ValueError("Fábrica inválida.")
        fabrica_nova = []
        for peca in fabrica_bruta:
            if not isinstance(peca, str) or len(peca) > 20:
                raise ValueError("Item da fábrica inválido.")
            fabrica_nova.append(peca)

        fila_bruta = dados.get("fila_apuracao", [])
        if not isinstance(fila_bruta, list) or len(fila_bruta) > 200:
            raise ValueError("Fila de apuração inválida.")
        fila_nova = []
        for item in fila_bruta:
            if not isinstance(item, (list, tuple)) or len(item) != 3:
                raise ValueError("Item da fila de apuração inválido.")
            acao, idx_jog, idx_linha = item
            if acao == "assentar":
                if not eh_int_estrito(idx_jog) or idx_jog not in (0, 1):
                    raise ValueError("Jogador inválido na fila de apuração.")
                if not eh_int_estrito(idx_linha) or idx_linha < 0 or idx_linha >= 5:
                    raise ValueError("Linha inválida na fila de apuração.")
                jog = humano_novo if idx_jog == 0 else computador_novo
            elif acao == "penalidade":
                if not eh_int_estrito(idx_jog) or idx_jog not in (0, 1) or idx_linha is not None:
                    raise ValueError("Item de penalidade inválido na fila de apuração.")
                jog = humano_novo if idx_jog == 0 else computador_novo
            elif acao == "concluir_rodada":
                if idx_jog is not None or idx_linha is not None:
                    raise ValueError("Item de conclusão inválido na fila de apuração.")
                jog = None
            else:
                raise ValueError("Ação desconhecida na fila de apuração.")
            fila_nova.append((acao, jog, idx_linha))

        # Atribuição atômica após todas as validações passarem
        self.modo = modo
        self.humano = humano_novo
        self.computador = computador_novo
        self.rodada = rodada
        self.discos = discos_novos
        self.centro = centro_novo
        self.ficha_primeiro_no_centro = ficha_primeiro
        self.proximo_primeiro = proximo_novo
        self.turno_atual = turno_atual
        self.quem_comecou_rodada = quem_comecou
        self.fase = fase
        self.jogo_encerrado = jogo_encerrado
        self.vencedor = vencedor
        self.ultimo_log = ultimo_log
        self.fabrica = fabrica_nova
        self.fila_apuracao = fila_nova
        return True

    def exportar_estado_json(self):
        """Retorna o estado serializado como string JSON."""
        return json.dumps(self.exportar_estado(), ensure_ascii=False)

    def importar_estado_json(self, texto):
        """Carrega e restaura o estado a partir de uma string JSON."""
        dados = json.loads(texto)
        return self.importar_estado(dados)

    def jogar_turno_computador(self):
        """IA: escolhe entre os discos ativos e o centro da mesa e preenche a melhor linha."""
        fontes = [("disco", idx, pecas) for idx, pecas in enumerate(self.discos) if pecas]
        if self.centro:
            fontes.append(("centro", None, self.centro))

        if not fontes:
            return "Fim da coleta!"

        origem, idx_disco, pecas_fonte = choice(fontes)
        cor_pc = int(choice(pecas_fonte))
        qtd_pc = sum(1 for c in pecas_fonte if int(c) == cor_pc)

        linhas_validas = [
            i for i in range(5) if self.computador.linha_aceita_cor(i, cor_pc)
        ]

        if linhas_validas:
            melhor_linha = min(
                linhas_validas,
                key=lambda i: abs((i + 1 - len(self.computador.linhas_modelo[i])) - qtd_pc),
            )
            if origem == "disco":
                self._aplicar_jogada_disco(self.computador, idx_disco, cor_pc, melhor_linha)
                return f"Computador pegou {qtd_pc}x {NOMES_CORES[cor_pc]} do disco {idx_disco + 1} para a linha {melhor_linha + 1}."
            else:
                self._aplicar_jogada_centro(self.computador, cor_pc, melhor_linha)
                return f"Computador pegou {qtd_pc}x {NOMES_CORES[cor_pc]} do centro para a linha {melhor_linha + 1}."

        if origem == "disco":
            self._aplicar_jogada_disco(self.computador, idx_disco, cor_pc, -1)
        else:
            self._aplicar_jogada_centro(self.computador, cor_pc, -1)
        return f"Computador pegou {qtd_pc}x {NOMES_CORES[cor_pc]} e enviou para as penalidades."


