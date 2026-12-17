#!/usr/bin/env python3
"""Linha de comando do compilador Ludus.

Uso:
  python ludus.py programa.ludus                  todas as fases + execução (interpretador)
  python ludus.py programa.ludus --vm             execução pela máquina virtual (bytecode)
  python ludus.py programa.ludus --fase lexico    só até a fase pedida
  python ludus.py programa.ludus --pausa          espera ENTER entre as fases (apresentação)
  python ludus.py programa.ludus --vm --apenas execucao   mostra só a fase pedida
  python ludus.py programa.ludus --interativo     roda o programa e depois aceita eventos digitados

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
from compilador.sessao import Sessao, ErroSessao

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


AJUDA_INTERATIVO = """Comandos:
  Maquina.evento      dispara o evento numa máquina   (ex.: Heroi.pular)
  evento              dispara para todas as máquinas que tratam o evento
  estados             mostra o estado atual de cada máquina
  valores             mostra as variáveis globais
  eventos             mostra os eventos que cada máquina aceita agora
  ajuda               mostra esta lista
  sair                encerra (Ctrl+D também)"""


def mostrar_estados(s):
    for m in s.maquinas:
        fim = cor("  (estado final)", "33") if s.em_estado_final(m) else ""
        print(f"  {m:<14} {cor(s.estado(m), '1;36')}{fim}")


def mostrar_valores(s):
    from compilador.operacoes import formatar
    for nome, simb in s.variaveis.items():
        print(f"  {nome:<16} {simb.tipo:<8} {formatar(s.valor(nome))}")


def mostrar_eventos(s):
    for m in s.maquinas:
        agora = s.eventos_do_estado_atual(m)
        texto = ", ".join(agora) if agora else "nenhum (estado sem transições)"
        print(f"  {m:<14} no estado '{s.estado(m)}' aceita: {texto}")


def modo_interativo(fonte, arquivo, vm):
    """Compila em silêncio, executa o programa e depois lê eventos do teclado."""
    try:
        s = Sessao(fonte, "vm" if vm else "interpretador")
    except ErroLudus:
        r = compilar(fonte)
        mostrar_erros(r.erros, fonte)
        return 1
    motor = "máquina virtual" if vm else "interpretador"
    print(cor(f"Ludus interativo: {arquivo} ({motor})", "1;36"))
    print(cor("Compilado sem erros. Executando o programa:\n", "32"))
    try:
        s.iniciar()
    except ErroLudus as e:
        print(cor(e.formatar(fonte), "31"))
        return 1
    print(cor("\nO programa terminou; as máquinas continuam vivas.", "32"))
    mostrar_estados(s)
    finais = {m for m in s.maquinas if s.em_estado_final(m)}
    print(cor("\nDigite eventos (ex.: Maquina.evento) ou 'ajuda'.", "2"))
    while True:
        try:
            linha = input(cor("ludus> ", "1;35")).strip()
        except (EOFError, KeyboardInterrupt):
            print()
            break
        linha = linha.removeprefix("disparar").strip().rstrip(";").strip()
        if not linha:
            continue
        if linha in ("sair", "fim", "exit", "quit"):
            break
        try:
            if linha == "ajuda":
                print(AJUDA_INTERATIVO)
            elif linha == "estados":
                mostrar_estados(s)
            elif linha == "valores":
                mostrar_valores(s)
            elif linha == "eventos":
                mostrar_eventos(s)
            elif "." in linha:
                maquina, _, evento = linha.partition(".")
                s.disparar(maquina.strip(), evento.strip())
            else:
                alvos = s.disparar_para_todas(linha)
                if not alvos:
                    print(cor(f"  nenhuma máquina trata o evento '{linha}'", "33"))
        except ErroSessao as e:
            print(cor(f"  {e}. Digite 'ajuda' para ver os comandos.", "33"))
        except ErroLudus as e:
            print(cor(e.formatar(fonte), "31"))
        for m in s.maquinas:
            if s.em_estado_final(m) and m not in finais:
                finais.add(m)
                print(cor(f"  {m} chegou ao estado final '{s.estado(m)}' e não sai mais dele.", "33"))
    print(cor("Sessão encerrada.", "2"))
    return 0


def main():
    ap = argparse.ArgumentParser(description="Compilador da linguagem Ludus (máquinas de estados de jogos)")
    ap.add_argument("arquivo")
    ap.add_argument("--fase", default="tudo", choices=ORDEM + ["tudo"])
    ap.add_argument("--vm", action="store_true", help="executa via bytecode + máquina virtual")
    ap.add_argument("--pausa", action="store_true", help="pausa entre as fases")
    ap.add_argument("--sem-otimizacao", action="store_true", help="desliga a dobra de constantes")
    ap.add_argument("--apenas", choices=ORDEM, help="mostra só esta fase (as anteriores rodam em silêncio)")
    ap.add_argument("--interativo", action="store_true",
                    help="executa o programa e depois aceita eventos digitados no terminal")
    args = ap.parse_args()
    global APENAS
    if args.apenas:
        APENAS = args.apenas
        args.fase = args.apenas

    with open(args.arquivo, encoding="utf-8") as f:
        fonte = f.read()

    if args.interativo:
        return modo_interativo(fonte, args.arquivo, args.vm)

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
