#!/usr/bin/env python3
"""Mini jogo de terminal movido por um programa Ludus.

O jogo não sabe nada sobre heróis ou chefes: ele compila o arquivo .ludus,
executa o programa e liga cada evento a uma tecla. Tudo o que acontece na
tela (estados, variáveis, mensagens) vem do programa Ludus.

Uso:
  python3 jogo.py exemplos/arena.ludus
  python3 jogo.py exemplos/arena.ludus --vm              executa pela máquina virtual
  python3 jogo.py exemplos/inimigo.ludus --intervalo 2   um tique a cada 2 segundos

Se o programa declara o evento 'tempo' (ou o nome dado em --tique), o jogo o
dispara sozinho a cada tique para as máquinas que o tratam: é o relógio do
jogo. O jogo termina quando uma máquina movida pelo relógio chega a um
estado final.
"""

import argparse
import sys
import time

from compilador import compilar
from compilador.erros import ErroLudus
from compilador.operacoes import formatar
from compilador.sessao import Sessao, ErroSessao

TECLAS = "123456789abcdefghijklmnostuvwxyz"   # sem p, q e r, usadas pelo jogo
MAX_LOG = 200


class Jogo:
    """Lógica do jogo, separada da tela (pode ser testada sem terminal)."""

    def __init__(self, fonte, modo, tique, intervalo):
        self.fonte, self.modo, self.nome_tique, self.intervalo = fonte, modo, tique, intervalo
        self.reiniciar()

    def reiniciar(self):
        self.log = []
        self.sessao = Sessao(self.fonte, self.modo, saida=self._registrar)
        s = self.sessao
        self.tem_relogio = self.nome_tique in s.eventos
        self.movidas_pelo_relogio = s.maquinas_que_tratam(self.nome_tique) if self.tem_relogio else []
        self.teclas = {}            # tecla -> (maquina, evento)
        livres = iter(TECLAS)
        for m in s.maquinas:
            for ev in s.eventos_da_maquina(m):
                if ev != self.nome_tique:
                    tecla = next(livres, None)
                    if tecla:
                        self.teclas[tecla] = (m, ev)
        self.tiques = 0
        self.pausado = False
        self.fim = None
        self.maximos = {}           # maior valor já visto de cada variável numérica (para as barras)
        self.finais_vistos = set()
        try:
            s.iniciar()
        except ErroLudus as e:
            self._erro(e)
        self._conferir_fim()
        self._atualizar_maximos()

    def _registrar(self, linha):
        # o tique ignorado se repete o tempo todo: não polui o registro
        if f"evento '{self.nome_tique}' ignorado" in linha:
            return
        self.log.append(linha)
        del self.log[:-MAX_LOG]

    def _erro(self, e):
        self.log.append("!! " + e.formatar(self.fonte).splitlines()[0])
        self.pausado = True

    def _atualizar_maximos(self):
        for nome, simb in self.sessao.variaveis.items():
            v = self.sessao.valor(nome)
            if simb.tipo in ("inteiro", "real") and v is not None:
                self.maximos[nome] = max(self.maximos.get(nome, 0), v)

    def _conferir_fim(self):
        for m in self.sessao.maquinas:
            if self.sessao.em_estado_final(m) and m not in self.finais_vistos:
                self.finais_vistos.add(m)
                self.log.append(f"** {m} chegou ao estado final '{self.sessao.estado(m)}'")
                if m in self.movidas_pelo_relogio and self.fim is None:
                    self.fim = f"FIM DE JOGO: {m} chegou ao estado final '{self.sessao.estado(m)}'"

    def tecla(self, k):
        if k not in self.teclas or self.fim or self.pausado:
            return
        m, ev = self.teclas[k]
        self.log.append(f">> disparar {m}.{ev};")
        try:
            self.sessao.disparar(m, ev)
        except ErroLudus as e:
            self._erro(e)
        except ErroSessao as e:
            self.log.append(f"!! {e}")
        self._conferir_fim()
        self._atualizar_maximos()

    def tique(self):
        if not self.tem_relogio or self.fim or self.pausado:
            return
        self.tiques += 1
        try:
            for m in self.movidas_pelo_relogio:
                self.sessao.disparar(m, self.nome_tique)
        except ErroLudus as e:
            self._erro(e)
        self._conferir_fim()
        self._atualizar_maximos()


# ---------------------------------------------------------------- tela
def desenhar(tela, jogo, arquivo, curses):
    tela.erase()
    alt, larg = tela.getmaxyx()
    s = jogo.sessao
    cor = lambda n: curses.color_pair(n) if curses.has_colors() else 0
    linha = [0]

    def escrever(texto, atributo=0, x=0):
        if linha[0] >= alt - 1:
            return
        try:
            tela.addnstr(linha[0], x, texto, max(0, larg - x - 1), atributo)
        except curses.error:
            pass

    def proxima():
        linha[0] += 1

    motor = "máquina virtual" if jogo.modo == "vm" else "interpretador"
    relogio = (f"tique {jogo.tiques} a cada {jogo.intervalo:g} s" if jogo.tem_relogio
               else "sem relógio (declare o evento 'tempo')")
    escrever(f" LUDUS · mini jogo · {arquivo} · {motor} · {relogio} ".ljust(larg - 1),
             cor(1) | curses.A_BOLD)
    proxima(); proxima()

    escrever("MÁQUINAS", curses.A_BOLD | cor(2)); proxima()
    for m in s.maquinas:
        atual = s.estado(m)
        final = "  (final)" if s.em_estado_final(m) else ""
        escrever(f"  {m:<12}")
        escrever(f"[{atual}]{final}", curses.A_BOLD | cor(3 if not final else 5), x=16)
        aceita = ", ".join(s.eventos_do_estado_atual(m)) or "nada"
        escrever(f"aceita: {aceita}", cor(6), x=44)
        proxima()
    proxima()

    escrever("VARIÁVEIS", curses.A_BOLD | cor(2)); proxima()
    for nome, simb in s.variaveis.items():
        v = s.valor(nome)
        escrever(f"  {nome:<14}{formatar(v):>8}")
        maximo = jogo.maximos.get(nome)
        if simb.tipo in ("inteiro", "real") and maximo:
            cheio = max(0, min(30, round(30 * v / maximo)))
            escrever("█" * cheio + "·" * (30 - cheio), cor(4 if v > maximo / 3 else 5), x=28)
        proxima()
    proxima()

    escrever("CONTROLES", curses.A_BOLD | cor(2)); proxima()
    itens = [f"[{k}] {m}.{ev}" for k, (m, ev) in jogo.teclas.items()]
    itens += ["[espaço] pausar", "[r] reiniciar", "[q] sair"]
    atual_txt = " "
    for it in itens:
        if len(atual_txt) + len(it) + 3 > larg - 2:
            escrever(atual_txt); proxima(); atual_txt = " "
        atual_txt += " " + it + "  "
    escrever(atual_txt); proxima(); proxima()

    if jogo.fim:
        escrever(f" {jogo.fim}  ·  [r] jogar de novo  [q] sair ", curses.A_BOLD | cor(5) | curses.A_REVERSE)
        proxima(); proxima()
    elif jogo.pausado:
        escrever(" PAUSADO: [espaço] continua ", curses.A_BOLD | curses.A_REVERSE); proxima(); proxima()

    escrever("ACONTECIMENTOS", curses.A_BOLD | cor(2)); proxima()
    espaco = alt - linha[0] - 1
    for texto in jogo.log[-espaco:] if espaco > 0 else []:
        if texto.startswith("  »"):
            atributo = cor(6)
        elif texto.startswith(">>"):
            atributo = cor(3)
        elif texto.startswith(("!!", "**")):
            atributo = cor(5) | curses.A_BOLD
        else:
            atributo = 0
        escrever("  " + texto, atributo)
        proxima()
    tela.refresh()


def laco(tela, jogo, arquivo, curses):
    curses.curs_set(0)
    if curses.has_colors():
        curses.use_default_colors()
        for n, c in ((1, curses.COLOR_CYAN), (2, curses.COLOR_CYAN), (3, curses.COLOR_YELLOW),
                     (4, curses.COLOR_GREEN), (5, curses.COLOR_RED), (6, curses.COLOR_BLUE)):
            curses.init_pair(n, c if n != 1 else curses.COLOR_BLACK, -1 if n != 1 else c)
    tela.timeout(100)
    proximo = time.monotonic() + jogo.intervalo
    while True:
        desenhar(tela, jogo, arquivo, curses)
        k = tela.getch()
        if k != -1:
            ch = chr(k).lower() if 0 <= k < 256 else ""
            if ch == "q":
                return
            if ch == "r":
                jogo.reiniciar()
                proximo = time.monotonic() + jogo.intervalo
            elif ch == " ":
                if not jogo.fim:
                    jogo.pausado = not jogo.pausado
            else:
                jogo.tecla(ch)
        if time.monotonic() >= proximo:
            jogo.tique()
            proximo = time.monotonic() + jogo.intervalo


def main():
    ap = argparse.ArgumentParser(description="Mini jogo de terminal movido por um programa Ludus")
    ap.add_argument("arquivo")
    ap.add_argument("--vm", action="store_true", help="executa pela máquina virtual")
    ap.add_argument("--intervalo", type=float, default=1.5, help="segundos entre dois tiques (padrão 1.5)")
    ap.add_argument("--tique", default="tempo", help="nome do evento do relógio (padrão: tempo)")
    args = ap.parse_args()

    with open(args.arquivo, encoding="utf-8") as f:
        fonte = f.read()

    r = compilar(fonte)
    if r.erros:
        for e in r.erros:
            print(e.formatar(fonte))
        print(f"\n{len(r.erros)} erro(s): o jogo não pode começar.")
        return 1
    if not sys.stdout.isatty():
        print("O jogo precisa de um terminal interativo.")
        return 1
    try:
        import curses
    except ImportError:
        print("O módulo curses não está disponível. No Windows: pip install windows-curses")
        return 1

    jogo = Jogo(fonte, "vm" if args.vm else "interpretador", args.tique, args.intervalo)
    curses.wrapper(laco, jogo, args.arquivo, curses)
    print(jogo.fim or "Jogo encerrado.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
