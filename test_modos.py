import unittest
from ctl import (
    ALFABETO_SALA,
    Facade,
    VERSAO_ESTADO,
    gerar_codigo_sala,
    limpar_nome_jogador,
    normalizar_codigo_sala,
    peer_id_da_sala,
    validar_codigo_sala,
)


class CodigoSalaTestCase(unittest.TestCase):
    def test_gerar_codigo_sala_formato_sem_ambiguos(self):
        for _ in range(30):
            codigo = gerar_codigo_sala()
            self.assertEqual(len(codigo), 6)
            self.assertTrue(validar_codigo_sala(codigo))
            for ch in codigo:
                self.assertIn(ch, ALFABETO_SALA)
                self.assertNotIn(ch, ("0", "O", "1", "I"))

    def test_normalizar_e_validar_codigo_sala(self):
        self.assertEqual(normalizar_codigo_sala(" ab-c 234 "), "ABC234")
        self.assertTrue(validar_codigo_sala("a7k-9m2"))
        self.assertFalse(validar_codigo_sala("ABC012"))  # contem 0 e 1
        self.assertFalse(validar_codigo_sala("ABCO1I"))  # contem O, 1, I
        self.assertFalse(validar_codigo_sala("ABC23"))   # curto demais
        self.assertFalse(validar_codigo_sala("ABC2345")) # longo demais
        self.assertEqual(peer_id_da_sala(" a7k-9m2 "), "azul-sala-A7K9M2")

    def test_limpar_nome_jogador(self):
        self.assertEqual(limpar_nome_jogador("  Ana   Clara  "), "Ana Clara")
        self.assertEqual(limpar_nome_jogador("", "Você"), "Você")
        self.assertEqual(len(limpar_nome_jogador("A" * 40)), 20)


class OnlineTurnosValidacaoTestCase(unittest.TestCase):
    def setUp(self):
        self.jogo = Facade(None, jogadores=2)
        self.jogo.configurar_partida(modo="online", nome_j1="Alice", nome_j2="Bruno")
        self.jogo.discos = [[0, 0, 1, 2], [3, 3, 4, 4], [], [], []]
        self.jogo.centro = [2]
        self.jogo.ficha_primeiro_no_centro = True

    def test_alternancia_de_turno_entre_dois_humanos(self):
        self.assertEqual(self.jogo.turno_atual, 0)

        # Jogada válida do jogador 0 (Alice)
        ok, status = self.jogo.executar_jogada_jogador(0, "disco", 0, 0, 1)
        self.assertTrue(ok)
        self.assertEqual(status, "proximo_turno")
        self.assertEqual(self.jogo.turno_atual, 1)
        self.assertEqual(self.jogo.humano.linhas_modelo[1], [0, 0])
        self.assertEqual(self.jogo.centro, [2, 1, 2])

        # Jogada válida do jogador 1 (Bruno) no centro
        ok2, status2 = self.jogo.executar_jogada_jogador(1, "centro", None, 2, 1)
        self.assertTrue(ok2)
        self.assertEqual(status2, "proximo_turno")
        self.assertEqual(self.jogo.turno_atual, 0)
        self.assertEqual(self.jogo.computador.linhas_modelo[1], [2, 2])
        self.assertIn("primeiro", self.jogo.computador.penalidades)
        self.assertIs(self.jogo.proximo_primeiro, self.jogo.computador)

    def test_jogada_fora_de_turno_recusada_sem_mudar_estado(self):
        discos_antes = [list(d) for d in self.jogo.discos]
        centro_antes = list(self.jogo.centro)

        # Turno atual é 0; jogador 1 tenta jogar
        ok, motivo = self.jogo.executar_jogada_jogador(1, "disco", 0, 0, 0)
        self.assertFalse(ok)
        self.assertIn("Não é a sua vez", motivo)
        self.assertEqual(self.jogo.turno_atual, 0)
        self.assertEqual(self.jogo.discos, discos_antes)
        self.assertEqual(self.jogo.centro, centro_antes)

    def test_jogada_invalida_recusada_sem_mudar_estado(self):
        # Cor 4 não está no disco 0
        ok, _ = self.jogo.executar_jogada_jogador(0, "disco", 0, 4, 0)
        self.assertFalse(ok)
        self.assertEqual(self.jogo.turno_atual, 0)
        self.assertEqual(self.jogo.discos[0], [0, 0, 1, 2])

        # Disco inexistente
        ok2, _ = self.jogo.executar_jogada_jogador(0, "disco", 9, 0, 0)
        self.assertFalse(ok2)

        # Linha inválida
        ok3, _ = self.jogo.executar_jogada_jogador(0, "disco", 0, 0, 5)
        self.assertFalse(ok3)

    def test_serializacao_e_restauracao_round_trip(self):
        self.jogo.executar_jogada_jogador(0, "disco", 0, 0, 1)
        self.jogo.humano.pontos = 12
        self.jogo.computador.parede[0][2] = True
        json_str = self.jogo.exportar_estado_json()

        copia = Facade(None, jogadores=2)
        copia.importar_estado_json(json_str)

        self.assertEqual(copia.modo, "online")
        self.assertEqual(copia.humano.nome, "Alice")
        self.assertEqual(copia.computador.nome, "Bruno")
        self.assertEqual(copia.humano.pontos, 12)
        self.assertEqual(copia.humano.linhas_modelo[1], [0, 0])
        self.assertTrue(copia.computador.parede[0][2])
        self.assertEqual(copia.turno_atual, 1)
        self.assertEqual(copia.discos, self.jogo.discos)
        self.assertEqual(copia.centro, self.jogo.centro)

        # Versão incompatível deve falhar
        estado = self.jogo.exportar_estado()
        estado["versao"] = VERSAO_ESTADO + 99
        with self.assertRaises(ValueError):
            copia.importar_estado(estado)

    def test_revanche_reinicia_estado_preservando_nomes_e_modo(self):
        self.jogo.executar_jogada_jogador(0, "disco", 0, 0, 1)
        self.jogo.humano.pontos = 25
        self.jogo.rodada = 4
        self.jogo.jogo_encerrado = True
        self.jogo.fase = "fim"
        self.jogo.vencedor = 0

        self.jogo.reiniciar_partida()

        self.assertEqual(self.jogo.modo, "online")
        self.assertEqual(self.jogo.humano.nome, "Alice")
        self.assertEqual(self.jogo.computador.nome, "Bruno")
        self.assertEqual(self.jogo.rodada, 1)
        self.assertEqual(self.jogo.humano.pontos, 0)
        self.assertEqual(self.jogo.computador.pontos, 0)
        self.assertFalse(self.jogo.jogo_encerrado)
        self.assertEqual(self.jogo.fase, "coleta")
        self.assertIsNone(self.jogo.vencedor)
        self.assertEqual(self.jogo.turno_atual, 0)
        self.assertEqual(len(self.jogo.discos), 5)
        self.assertTrue(all(len(d) == 4 for d in self.jogo.discos))

    def test_executar_jogada_rejeita_bool_e_nao_inteiros(self):
        discos_antes = [list(d) for d in self.jogo.discos]
        centro_antes = list(self.jogo.centro)

        casos_invalidos = [
            ("disco", True, 0, 0),
            ("disco", 0, True, 0),
            ("disco", 0, False, 0),
            ("disco", 0, 0, True),
            ("disco", 0, 0, False),
            ("disco", 1.5, 0, 0),
            ("disco", 0, 1.5, 0),
            ("disco", 0, 0, 1.5),
            ("disco", "0", 0, 0),
            ("disco", 0, "0", 0),
            ("disco", 0, 0, "0"),
        ]
        for origem, idx_disco, cor, idx_linha in casos_invalidos:
            ok, _ = self.jogo.executar_jogada_jogador(0, origem, idx_disco, cor, idx_linha)
            self.assertFalse(ok, f"Deveria rejeitar: {(origem, idx_disco, cor, idx_linha)}")

        self.assertEqual(self.jogo.turno_atual, 0)
        self.assertEqual(self.jogo.discos, discos_antes)
        self.assertEqual(self.jogo.centro, centro_antes)

    def test_importar_estado_malformado_levanta_value_error_e_preserva_estado(self):
        self.jogo.executar_jogada_jogador(0, "disco", 0, 0, 1)
        self.jogo.humano.pontos = 17
        snapshot_antes = self.jogo.exportar_estado()

        def estado_base():
            return self.jogo.exportar_estado()

        # Parede curta
        p1 = estado_base()
        p1["tabuleiros"][0]["parede"][0] = [False, True, False]

        # Cor 99 na linha de modelo
        p2 = estado_base()
        p2["tabuleiros"][0]["linhas_modelo"][0] = [99]

        # Disco com cor inválida (e bool como cor)
        p3 = estado_base()
        p3["discos"][1] = [0, 1, 2, 7]
        p4 = estado_base()
        p4["discos"][1] = [True]

        # fila_apuracao inválida
        p5 = estado_base()
        p5["fila_apuracao"] = [["acao_desconhecida", 0, 0]]
        p6 = estado_base()
        p6["fila_apuracao"] = [["assentar", 0, 9]]

        # Fase inválida
        p7 = estado_base()
        p7["fase"] = "invalida"

        # Parede com int em vez de bool
        p8 = estado_base()
        p8["tabuleiros"][1]["parede"][0][0] = 1

        for payload in (p1, p2, p3, p4, p5, p6, p7, p8):
            with self.assertRaises(ValueError):
                self.jogo.importar_estado(payload)
            self.assertEqual(self.jogo.exportar_estado(), snapshot_antes)

    def test_importar_e_exportar_disco_parcial_valido(self):
        estado = self.jogo.exportar_estado()
        estado["discos"] = [[0, 2], [4], [1, 3, 4], [], []]
        copia = Facade(None, jogadores=2)
        copia.importar_estado(estado)
        self.assertEqual(copia.exportar_estado()["discos"], [[0, 2], [4], [1, 3, 4], [], []])


if __name__ == "__main__":
    unittest.main()
