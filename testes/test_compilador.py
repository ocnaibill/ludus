"""Testes automatizados do compilador Ludus (unittest).

Rodar a partir da pasta 'ludus':   python -m unittest -v testes.test_compilador
"""

import glob
import os
import re
import sys
import unittest

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RAIZ)

from compilador import compilar, executar                        # noqa: E402
from compilador.lexer import analisar_lexico                     # noqa: E402
from compilador.parser import analisar_sintatico                 # noqa: E402
from compilador import arvore as A                               # noqa: E402
from compilador.erros import ErroLudus                           # noqa: E402

PASTA = os.path.dirname(os.path.abspath(__file__))
VALIDOS = sorted(glob.glob(os.path.join(PASTA, "validos", "*.ludus")))
INVALIDOS = sorted(glob.glob(os.path.join(PASTA, "invalidos", "*.ludus")))


def ler(caminho):
    with open(caminho, encoding="utf-8") as f:
        return f.read()


def esperado(fonte):
    """Lê o cabeçalho '// ESPERADO: <fase> <quantidade>' dos programas inválidos."""
    m = re.search(r"//\s*ESPERADO:\s*(\w+)\s+(\d+)", fonte)
    return m.group(1), int(m.group(2))


def checar_valido(caminho):
    """Compila e executa pelos dois caminhos; devolve (ok, detalhe)."""
    fonte = ler(caminho)
    r = compilar(fonte)
    if r.erros:
        return False, f"erro inesperado: {r.erros[0]}"
    saida_interp = executar(fonte, "interpretador")
    saida_vm = executar(fonte, "vm")
    if saida_interp != saida_vm:
        return False, "interpretador e VM produziram saídas diferentes"
    arq_saida = caminho.replace(".ludus", ".saida")
    if os.path.exists(arq_saida):
        if ler(arq_saida).splitlines() != saida_interp:
            return False, "saída diferente da esperada (.saida)"
    return True, f"{len(saida_interp)} linhas de saída; interpretador == VM == .saida"


def checar_invalido(caminho):
    fonte = ler(caminho)
    fase, qtd = esperado(fonte)
    if fase == "execucao":
        r = compilar(fonte)
        if r.erros:
            return False, f"deveria compilar, mas falhou: {r.erros[0]}"
        for modo in ("interpretador", "vm"):
            try:
                executar(fonte, modo)
                return False, f"{modo}: deveria falhar em execução"
            except ErroLudus as e:
                if e.fase != "execucao":
                    return False, str(e)
        return True, "erro de execução detectado (interpretador e VM)"
    r = compilar(fonte)
    if r.fase_erro != fase:
        return False, f"esperado erro {fase}, obtido {r.fase_erro}"
    if len(r.erros) != qtd:
        return False, f"esperados {qtd} erros, obtidos {len(r.erros)}"
    for e in r.erros:
        if not (e.linha >= 1 and e.coluna >= 1):
            return False, "erro sem linha/coluna"
    return True, f"{qtd} erro(s) {fase}(s) com linha e coluna"


class TestProgramas(unittest.TestCase):
    def test_validos(self):
        self.assertGreaterEqual(len(VALIDOS), 5)
        for c in VALIDOS:
            with self.subTest(programa=os.path.basename(c)):
                ok, msg = checar_valido(c)
                self.assertTrue(ok, msg)

    def test_invalidos(self):
        self.assertGreaterEqual(len(INVALIDOS), 5)
        fases = set()
        for c in INVALIDOS:
            with self.subTest(programa=os.path.basename(c)):
                ok, msg = checar_invalido(c)
                self.assertTrue(ok, msg)
                fases.add(esperado(ler(c))[0])
        self.assertTrue({"lexico", "sintatico", "semantico"} <= fases)


class TestFases(unittest.TestCase):
    def test_tokens(self):
        toks, erros = analisar_lexico('var x: real = 2.5; // comentário\nx = x >= 1;')
        self.assertEqual(erros, [])
        tipos = [t.tipo for t in toks]
        self.assertEqual(tipos, ["VAR", "IDENT", "DOIS_PONTOS", "REAL", "ATRIBUI", "NUM_REAL",
                                 "PONTO_VIRGULA", "IDENT", "ATRIBUI", "IDENT", "MAIOR_IGUAL",
                                 "NUM_INT", "PONTO_VIRGULA", "FIM"])
        self.assertEqual((toks[7].linha, toks[7].coluna), (2, 1))

    def test_erro_lexico_linha_coluna(self):
        _, erros = analisar_lexico("var a: inteiro = 1;\n  a = $;")
        self.assertEqual((erros[0].linha, erros[0].coluna), (2, 7))

    def test_precedencia(self):
        toks, _ = analisar_lexico("var a: inteiro = 1 + 2 * 3;")
        prog, erros = analisar_sintatico(toks)
        self.assertEqual(erros, [])
        expr = prog.declaracoes[0].inicial
        self.assertIsInstance(expr, A.Binaria)
        self.assertEqual(expr.op, "+")          # '+' fica na raiz: '*' foi agrupado antes
        self.assertEqual(expr.dir.op, "*")

    def test_associatividade_esquerda(self):
        self.assertEqual(executar("escreva(20 - 5 - 3);", rastrear=False), ["12"])

    def test_dobra_de_constantes(self):
        r = compilar("var a: real = 2.0 * 5.0 + 1;")
        self.assertEqual(len(r.dobras), 2)
        self.assertIsInstance(r.ast.declaracoes[0].inicial, A.Literal)
        self.assertEqual(r.ast.declaracoes[0].inicial.valor, 11.0)

    def test_escopo_sombreamento(self):
        prog = "var x: inteiro = 1; { var x: inteiro = 2; escreva(x); } escreva(x);"
        self.assertEqual(executar(prog, "interpretador"), ["2", "1"])
        self.assertEqual(executar(prog, "vm"), ["2", "1"])

    def test_curto_circuito(self):
        prog = "var d: inteiro = 0; se (d != 0 e 10 / d > 1) { escreva(1); } senao { escreva(0); }"
        self.assertEqual(executar(prog, "vm"), ["0"])
        self.assertEqual(executar(prog, "interpretador"), ["0"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
