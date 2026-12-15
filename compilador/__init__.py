"""Compilador da linguagem Ludus: liga as fases em sequência.

    fonte --(léxico)--> tokens --(sintático)--> AST --(semântico)--> AST anotada
          --(otimizador)--> AST otimizada --> interpretador  ou  bytecode --> VM

Cada fase só roda se a anterior terminou sem erros; dentro de uma
fase, todos os erros possíveis são coletados antes de parar.
"""

from dataclasses import dataclass, field

from .lexer import analisar_lexico
from .parser import analisar_sintatico
from .semantica import analisar_semantica
from .otimizador import otimizar
from .interpretador import interpretar
from .bytecode import gerar_bytecode
from .vm import VM
from .erros import ErroLudus


@dataclass
class Resultado:
    fonte: str
    tokens: list = None
    ast: object = None
    analisador: object = None
    dobras: list = None
    erros: list = field(default_factory=list)
    avisos: list = field(default_factory=list)
    fase_erro: str = None      # 'lexico', 'sintatico' ou 'semantico'


def compilar(fonte, otimizar_ast=True):
    r = Resultado(fonte)
    r.tokens, erros = analisar_lexico(fonte)
    if erros:
        r.erros, r.fase_erro = erros, "lexico"
        return r
    r.ast, erros = analisar_sintatico(r.tokens)
    if erros:
        r.erros, r.fase_erro = erros, "sintatico"
        return r
    r.analisador, erros, r.avisos = analisar_semantica(r.ast)
    if erros:
        r.erros, r.fase_erro = erros, "semantico"
        return r
    r.dobras = otimizar(r.ast) if otimizar_ast else []
    return r


def executar(fonte, modo="interpretador", rastrear=True):
    """Compila e executa; devolve a lista de linhas de saída (útil nos testes)."""
    r = compilar(fonte)
    if r.erros:
        raise r.erros[0]
    linhas = []
    if modo == "vm":
        codigo, maquinas, _, tipos = gerar_bytecode(r.ast)
        VM(codigo, maquinas, tipos, linhas.append, rastrear).executar()
    else:
        interpretar(r.ast, linhas.append, rastrear)
    return linhas
