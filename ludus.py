#!/usr/bin/env python3
"""Linha de comando do compilador Ludus.

Uso:
  python ludus.py programa.ludus                  todas as fases + execução (interpretador)
  python ludus.py programa.ludus --vm             execução pela máquina virtual (bytecode)
  python ludus.py programa.ludus --fase lexico    só até a fase pedida
  python ludus.py programa.ludus --pausa          espera ENTER entre as fases (apresentação)
  python ludus.py programa.ludus --vm --apenas execucao   mostra só a fase pedida

Fases: lexico, sintatico, semantico, otimizacao, bytecode, execucao, tudo
"""

import argparse
import os
import sys

from compilador import compilar
from compilador.otimizador import otimizar
from compilador.arvore import imprimir_arvore
from compilador.semantica import imprimir_tabela
from compilador.interpretador import interpretar
from compilador.bytecode import gerar_bytecode, listar
from compilador.vm import VM
from compilador.erros import ErroLudus

ORDEM = ["lexico", "sintatico", "semantico", "otimizacao", "bytecode", "execucao"]

USAR_COR = sys.stdout.isatty() and os.environ.get("NO_COLOR") is None
SAIDA_REAL = sys.stdout
SILENCIO = open(os.devnull, "w", encoding="utf-8")
APENAS = None   # quando definido, só essa fase é impressa (as outras rodam em silêncio)


def cor(texto, codigo):
    return f"\033[{codigo}m{texto}\033[0m" if USAR_COR else texto


def titulo(n, texto, pausa):
    if APENAS and ORDEM[n - 1] != APENAS:
        sys.stdout = SILENCIO
        return
    sys.stdout = SAIDA_REAL
    if pausa:
        input(cor(f"\n[ENTER] para a fase {n}: {texto} ", "2"))
    barra = "═" * 64
    print("\n" + cor(barra, "36"))
    print(cor(f"  FASE {n}: {texto}", "1;36"))
    print(cor(barra, "36"))


def mostrar_erros(erros, fonte):
    sys.stdout = SAIDA_REAL
    for e in erros:
        print(cor(e.formatar(fonte), "31" if e.fase != "aviso" else "33"))
    print(cor(f"\n{len(erros)} erro(s) encontrado(s). Compilação interrompida.", "1;31"))


def main():
    ap = argparse.ArgumentParser(description="Compilador da linguagem Ludus (máquinas de estados de jogos)")
    ap.add_argument("arquivo")
    ap.add_argument("--fase", default="tudo", choices=ORDEM + ["tudo"])
    ap.add_argument("--vm", action="store_true", help="executa via bytecode + máquina virtual")
    ap.add_argument("--pausa", action="store_true", help="pausa entre as fases")
    ap.add_argument("--sem-otimizacao", action="store_true", help="desliga a dobra de constantes")
    ap.add_argument("--apenas", choices=ORDEM, help="mostra só esta fase (as anteriores rodam em silêncio)")
    args = ap.parse_args()
    global APENAS
    if args.apenas:
        APENAS = args.apenas
        args.fase = args.apenas

    with open(args.arquivo, encoding="utf-8") as f:
        fonte = f.read()

    ate = len(ORDEM) if args.fase == "tudo" else ORDEM.index(args.fase) + 1
    print(cor(f"Compilando {args.arquivo}", "1"))

    # a otimização é aplicada só depois da fase 3, para a árvore aparecer como saiu do parser
    r = compilar(fonte, otimizar_ast=False)

    # ---------- Fase 1 ----------
    titulo(1, "ANÁLISE LÉXICA  (código-fonte -> tokens)", args.pausa)
    if r.fase_erro == "lexico":
        mostrar_erros(r.erros, fonte)
        return 1
    print(f"{'lin:col':<8}{'TIPO':<15}LEXEMA")
    for t in r.tokens:
        print(str(t))
    print(cor(f"\n{len(r.tokens)} tokens reconhecidos, nenhum erro léxico.", "32"))
    if ate == 1:
        return 0

    # ---------- Fase 2 ----------
    titulo(2, "ANÁLISE SINTÁTICA  (tokens -> árvore sintática abstrata)", args.pausa)
    if r.fase_erro == "sintatico":
        mostrar_erros(r.erros, fonte)
        return 1
    print(imprimir_arvore(r.ast, mostrar_tipos=False))
    print(cor("\nÁrvore construída, nenhum erro sintático.", "32"))
    if ate == 2:
        return 0

    # ---------- Fase 3 ----------
    titulo(3, "ANÁLISE SEMÂNTICA  (tabela de símbolos, escopos e tipos)", args.pausa)
    if r.fase_erro == "semantico":
        mostrar_erros(r.erros, fonte)
        return 1
    print(imprimir_tabela(r.analisador))
    if r.avisos:
        print()
        for a in r.avisos:
            print(cor(a.formatar(fonte), "33"))
    print(cor("\nTipos e regras do domínio conferidos, nenhum erro semântico.", "32"))
    if ate == 3:
        return 0

    # ---------- Fase 4 ----------
    titulo(4, "OTIMIZAÇÃO  (dobra de constantes)", args.pausa)
    r.dobras = [] if args.sem_otimizacao else otimizar(r.ast)
    if not r.dobras:
        print("Nenhuma expressão constante para dobrar.")
    for lin, col, antes, depois in r.dobras:
        print(f"  linha {lin:>3}, coluna {col:<3}  {antes:<24} =>  {depois}")
    if ate == 4:
        return 0

    codigo = None
    if args.vm or args.fase in ("bytecode", "tudo"):
        titulo(5, "GERAÇÃO DE BYTECODE  (AST -> instruções da VM de pilha)", args.pausa)
        codigo, maquinas, rotulos, tipos = gerar_bytecode(r.ast)
        print(listar(codigo, rotulos))
        print(cor(f"\n{len(codigo)} instruções geradas.", "32"))
        if ate == 5:
            return 0

    # ---------- Execução ----------
    modo = "MÁQUINA VIRTUAL" if args.vm else "INTERPRETADOR (percorre a AST)"
    titulo(6, f"EXECUÇÃO  ({modo})", args.pausa)
    try:
        if args.vm:
            VM(codigo, maquinas, tipos).executar()
        else:
            interpretar(r.ast)
    except ErroLudus as e:
        sys.stdout = SAIDA_REAL
        print(cor(e.formatar(fonte), "31"))
        return 1
    print(cor("\nPrograma executado com sucesso.", "32"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
