"""Testes da sessão interativa, dos exemplos extras e do mini jogo (sem terminal).

    python3 -m unittest testes.test_sessao
"""
import os
import sys
import unittest

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RAIZ)

from compilador import compilar, executar  # noqa: E402
from compilador.sessao import Sessao, ErroSessao  # noqa: E402
from jogo import Jogo  # noqa: E402

EXTRAS = ["inimigo.ludus", "porta.ludus", "arena.ludus"]


def ler(nome):
    with open(os.path.join(RAIZ, "exemplos", nome), encoding="utf-8") as f:
        return f.read()


class TestExemplosExtras(unittest.TestCase):
    def test_compilam_sem_erros_nem_avisos(self):
        for nome in EXTRAS:
            r = compilar(ler(nome))
            self.assertEqual(r.erros, [], nome)
            self.assertEqual(r.avisos, [], nome)

    def test_interpretador_e_vm_iguais(self):
        for nome in EXTRAS:
            fonte = ler(nome)
            self.assertEqual(executar(fonte, "interpretador"), executar(fonte, "vm"), nome)


class TestSessao(unittest.TestCase):
    def rodar(self, modo, comandos):
        linhas = []
        s = Sessao(ler("porta.ludus"), modo, saida=linhas.append)
        s.iniciar()
        for m, ev in comandos:
            s.disparar(m, ev)
        return s, linhas

    def test_eventos_depois_do_programa(self):
        for modo in ("interpretador", "vm"):
            s, linhas = self.rodar(modo, [("Porta", "fechar"), ("Porta", "forcar")])
            self.assertEqual(s.estado("Porta"), "fechada", modo)
            self.assertTrue(s.valor("temChave"), modo)
            self.assertTrue(s.em_estado_final("Chave"), modo)

    def test_mesma_saida_nos_dois_motores(self):
        cmds = [("Porta", "fechar"), ("Porta", "abrir"), ("Porta", "fechar")]
        self.assertEqual(self.rodar("interpretador", cmds)[1], self.rodar("vm", cmds)[1])

    def test_pedidos_invalidos(self):
        s = Sessao(ler("porta.ludus"), saida=lambda _: None)
        s.iniciar()
        with self.assertRaises(ErroSessao):
            s.disparar("Vilao", "abrir")
        with self.assertRaises(ErroSessao):
            s.disparar("Porta", "voar")


class TestJogo(unittest.TestCase):
    def test_parado_o_heroi_perde(self):
        for modo in ("interpretador", "vm"):
            j = Jogo(ler("arena.ludus"), modo, "tempo", 1.0)
            while not j.fim and j.tiques < 100:
                j.tique()
            self.assertIn("Heroi", j.fim, modo)

    def test_teclas_ligadas_aos_eventos(self):
        j = Jogo(ler("arena.ludus"), "interpretador", "tempo", 1.0)
        self.assertEqual(j.teclas["1"], ("Heroi", "atacar"))
        j.tecla("1")
        self.assertEqual(j.sessao.estado("Heroi"), "atacando")
        self.assertEqual(j.sessao.valor("vidaChefe"), 130)


if __name__ == "__main__":
    unittest.main()
