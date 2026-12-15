"""Fase 3: análise semântica.

Percorre a AST mantendo uma pilha de escopos (tabela de símbolos
encadeada). Para cada expressão calcula o tipo e confere as regras
da linguagem e do domínio. Os erros são acumulados, de modo que um
único programa pode mostrar vários problemas de uma vez.

Erros semânticos verificados:
  S01 nome não declarado              S07 divisão por zero com constante
  S02 nome já declarado no escopo     S08 'disparar' dentro de entrada/saida
  S03 tipos incompatíveis             S09 estado final com transições
  S04 transição p/ estado inexistente S10 categoria errada (ex.: evento usado como valor)
  S05 evento não declarado            S11 estado repetido / entrada ou saída repetida
  S06 estado inicial inexistente
Avisos: estado inalcançável, transição que nunca será usada,
estado sem saída que não foi marcado como final.
"""

from dataclasses import dataclass, field

from . import arvore as A
from .erros import ErroLudus

NUMERICOS = {"inteiro", "real"}


@dataclass
class Simbolo:
    nome: str
    categoria: str       # variavel, evento, maquina, estado
    tipo: str            # inteiro, real, texto, logico ou '-'
    escopo: "Escopo"
    linha: int
    coluna: int
    uid: str = ""        # nome único usado pelo interpretador/VM
    info: str = ""
    eventos_tratados: set = field(default_factory=set)   # só para máquinas


@dataclass
class Escopo:
    nome: str
    pai: "Escopo" = None
    nivel: int = 0
    id: int = 0
    simbolos: dict = field(default_factory=dict)

    def buscar_local(self, nome):
        return self.simbolos.get(nome)

    def buscar(self, nome):
        e = self
        while e is not None:
            if nome in e.simbolos:
                return e.simbolos[nome]
            e = e.pai
        return None


def tipo_resultado(op, te, td):
    """Regras de tipos dos operadores binários. Devolve None se inválido."""
    if op in ("+",) and (te == "texto" or td == "texto"):
        return "texto"
    if op in ("+", "-", "*", "/"):
        if te in NUMERICOS and td in NUMERICOS:
            return "inteiro" if te == td == "inteiro" else "real"
        return None
    if op == "%":
        return "inteiro" if te == td == "inteiro" else None
    if op in ("<", "<=", ">", ">="):
        return "logico" if te in NUMERICOS and td in NUMERICOS else None
    if op in ("==", "!="):
        if te == td or (te in NUMERICOS and td in NUMERICOS):
            return "logico"
        return None
    if op in ("e", "ou"):
        return "logico" if te == td == "logico" else None
    return None


def compativel_atribuicao(destino, origem):
    return destino == origem or (destino == "real" and origem == "inteiro")


def valor_constante(expr):
    """Avalia uma expressão formada só por literais; devolve None se não for constante."""
    if isinstance(expr, A.Literal):
        return expr.valor
    if isinstance(expr, A.Unaria):
        v = valor_constante(expr.expr)
        if v is None:
            return None
        if expr.op == "-" and isinstance(v, (int, float)) and not isinstance(v, bool):
            return -v
        if expr.op == "nao" and isinstance(v, bool):
            return not v
        return None
    if isinstance(expr, A.Binaria) and expr.op in ("+", "-", "*"):
        a, b = valor_constante(expr.esq), valor_constante(expr.dir)
        if isinstance(a, (int, float)) and isinstance(b, (int, float)) \
                and not isinstance(a, bool) and not isinstance(b, bool):
            return {"+": a + b, "-": a - b, "*": a * b}[expr.op]
    return None


class AnalisadorSemantico:
    def __init__(self):
        self.erros = []
        self.avisos = []
        self.escopos = []          # todos os escopos criados (para imprimir a tabela)
        self.global_ = self.novo_escopo("global", None)
        self.atual = self.global_
        self.dentro_de_acao = 0    # >0 quando dentro de entrada/saida/guarda
        self.contador_blocos = 0

    # ---------- utilitários ----------
    def novo_escopo(self, nome, pai):
        e = Escopo(nome, pai, 0 if pai is None else pai.nivel + 1, len(self.escopos))
        self.escopos.append(e)
        return e

    def erro(self, codigo, msg, linha, coluna):
        self.erros.append(ErroLudus("semantico", f"{msg} [{codigo}]", linha, coluna))

    def aviso(self, msg, linha, coluna):
        self.avisos.append(ErroLudus("aviso", msg, linha, coluna))

    def declarar(self, escopo, nome, categoria, tipo, linha, coluna, info=""):
        existente = escopo.buscar_local(nome)
        if existente:
            self.erro("S02", f"'{nome}' já foi declarado neste escopo ({escopo.nome}) como "
                      f"{existente.categoria} na linha {existente.linha}", linha, coluna)
            return None
        uid = nome if escopo is self.global_ else f"{nome}@{escopo.id}"
        s = Simbolo(nome, categoria, tipo, escopo, linha, coluna, uid, info)
        escopo.simbolos[nome] = s
        return s

    # ---------- programa ----------
    def analisar(self, prog):
        for d in prog.declaracoes:
            self.visitar(d)
        return self.erros, self.avisos

    def visitar(self, no):
        metodo = getattr(self, "v_" + type(no).__name__)
        return metodo(no)

    # ---------- comandos gerais ----------
    def v_Bloco(self, no, nome_escopo=None):
        self.contador_blocos += 1
        nome = nome_escopo or f"bloco#{self.contador_blocos} (linha {no.linha})"
        anterior = self.atual
        # blocos de ações de estado enxergam o escopo global
        self.atual = self.novo_escopo(nome, anterior)
        no.escopo = self.atual
        for c in no.comandos:
            self.visitar(c)
        self.atual = anterior

    def v_DeclVar(self, no):
        if no.inicial is not None:
            t = self.expr(no.inicial)
            if t and not compativel_atribuicao(no.tipo_decl, t):
                self.erro("S03", f"tipos incompatíveis: a variável '{no.nome}' é {no.tipo_decl}, "
                          f"mas recebe um valor {t}", no.inicial.linha, no.inicial.coluna)
        # declara DEPOIS de checar o valor: 'var x: inteiro = x;' é erro de nome não declarado
        no.simbolo = self.declarar(self.atual, no.nome, "variavel", no.tipo_decl,
                                   no.linha, no.coluna)

    def v_Atribuicao(self, no):
        s = self.atual.buscar(no.nome)
        t = self.expr(no.expr)
        if s is None:
            self.erro("S01", f"variável '{no.nome}' não foi declarada", no.linha, no.coluna)
            return
        if s.categoria != "variavel":
            self.erro("S10", f"não é possível atribuir a '{no.nome}', que é um(a) {s.categoria}",
                      no.linha, no.coluna)
            return
        no.simbolo = s
        if t and not compativel_atribuicao(s.tipo, t):
            self.erro("S03", f"tipos incompatíveis: '{no.nome}' é {s.tipo}, mas recebe um valor {t}",
                      no.expr.linha, no.expr.coluna)

    def condicao(self, expr, onde):
        t = self.expr(expr)
        if t and t != "logico":
            self.erro("S03", f"a condição {onde} deve ser do tipo logico, mas é {t}",
                      expr.linha, expr.coluna)

    def v_Se(self, no):
        self.condicao(no.cond, "do 'se'")
        self.v_Bloco(no.entao)
        if no.senao is not None:
            self.visitar(no.senao)

    def v_Enquanto(self, no):
        self.condicao(no.cond, "do 'enquanto'")
        self.v_Bloco(no.corpo)

    def v_Repita(self, no):
        t = self.expr(no.vezes)
        if t and t != "inteiro":
            self.erro("S03", f"a quantidade de repetições deve ser inteiro, mas é {t}",
                      no.vezes.linha, no.vezes.coluna)
        self.v_Bloco(no.corpo)

    def v_Escreva(self, no):
        for e in no.exprs:
            self.expr(e)

    # ---------- domínio ----------
    def v_DeclEvento(self, no):
        for nome, l, c in no.nomes:
            self.declarar(self.global_, nome, "evento", "-", l, c)

    def v_Disparar(self, no):
        lm, cm = no.pos_maquina
        le, ce = no.pos_evento
        if self.dentro_de_acao:
            self.erro("S08", "'disparar' não é permitido dentro de entrada/saida de um estado "
                      "(evita reações em cadeia infinitas)", no.linha, no.coluna)
        m = self.global_.buscar(no.maquina)
        if m is None:
            self.erro("S01", f"máquina '{no.maquina}' não foi declarada", lm, cm)
        elif m.categoria != "maquina":
            self.erro("S10", f"'{no.maquina}' é {m.categoria}, não uma máquina", lm, cm)
        e = self.global_.buscar(no.evento)
        if e is None:
            self.erro("S05", f"evento '{no.evento}' não foi declarado", le, ce)
        elif e.categoria != "evento":
            self.erro("S10", f"'{no.evento}' é {e.categoria}, não um evento", le, ce)
        elif m is not None and m.categoria == "maquina" and no.evento not in m.eventos_tratados:
            self.aviso(f"a máquina '{no.maquina}' não trata o evento '{no.evento}' em nenhum estado; "
                       "o disparo será ignorado", le, ce)

    def v_Maquina(self, no):
        sm = self.declarar(self.global_, no.nome, "maquina", "-", no.linha, no.coluna,
                           info=f"inicial: {no.inicial}")
        escopo_m = self.novo_escopo(f"maquina {no.nome}", self.global_)
        no.escopo = escopo_m

        # 1a passada: declara todos os estados (permite transição para estado declarado depois)
        for est in no.estados:
            if escopo_m.buscar_local(est.nome):
                self.erro("S11", f"estado '{est.nome}' repetido na máquina '{no.nome}'",
                          est.linha, est.coluna)
                continue
            self.declarar(escopo_m, est.nome, "estado", "-", est.linha, est.coluna,
                          info="final" if est.final else "")

        if escopo_m.buscar_local(no.inicial) is None:
            self.erro("S06", f"estado inicial '{no.inicial}' não existe na máquina '{no.nome}'",
                      getattr(no, "linha_inicial", no.linha), no.col_inicial)

        tratados = {t.evento for est in no.estados for t in est.transicoes}
        if sm:
            sm.eventos_tratados = tratados
        grafo = {e.nome: set() for e in no.estados}
        # 2a passada: confere ações e transições
        for est in no.estados:
            self.dentro_de_acao += 1
            if est.entrada:
                self.v_Bloco(est.entrada, f"{no.nome}.{est.nome}.entrada")
            if est.saida:
                self.v_Bloco(est.saida, f"{no.nome}.{est.nome}.saida")
            self.dentro_de_acao -= 1

            if est.final and est.transicoes:
                t0 = est.transicoes[0]
                self.erro("S09", f"o estado final '{est.nome}' não pode ter transições",
                          t0.linha, t0.coluna)

            sem_guarda = set()
            for t in est.transicoes:
                ev = self.global_.buscar(t.evento)
                if ev is None:
                    self.erro("S05", f"evento '{t.evento}' não foi declarado", t.linha, t.col_evento)
                elif ev.categoria != "evento":
                    self.erro("S10", f"'{t.evento}' é {ev.categoria}, não um evento",
                              t.linha, t.col_evento)
                if t.guarda is not None:
                    self.dentro_de_acao += 1
                    self.condicao(t.guarda, "da transição (guarda)")
                    self.dentro_de_acao -= 1
                destino = escopo_m.buscar_local(t.destino)
                if destino is None:
                    self.erro("S04", f"transição para o estado '{t.destino}', que não existe na "
                              f"máquina '{no.nome}'", getattr(t, "linha_destino", t.linha), t.col_destino)
                else:
                    grafo[est.nome].add(t.destino)
                if t.evento in sem_guarda:
                    self.aviso(f"transição 'ao {t.evento}' nunca será usada: já existe uma transição "
                               f"sem guarda para esse evento no estado '{est.nome}'", t.linha, t.coluna)
                if t.guarda is None:
                    sem_guarda.add(t.evento)

            if not est.final and not est.transicoes:
                self.aviso(f"o estado '{est.nome}' não tem transições e não foi marcado como final",
                           est.linha, est.coluna)

        # estados inalcançáveis: busca em largura a partir do inicial
        if no.inicial in grafo:
            vistos, fila = {no.inicial}, [no.inicial]
            while fila:
                for prox in grafo[fila.pop(0)]:
                    if prox not in vistos:
                        vistos.add(prox)
                        fila.append(prox)
            for est in no.estados:
                if est.nome not in vistos:
                    self.aviso(f"o estado '{est.nome}' nunca é alcançado a partir de '{no.inicial}'",
                               est.linha, est.coluna)

    # ---------- expressões: devolvem o tipo (ou None se houve erro) ----------
    def expr(self, no):
        t = self._expr(no)
        no.tipo = t
        return t

    def _expr(self, no):
        if isinstance(no, A.Literal):
            v = no.valor
            if isinstance(v, bool):
                return "logico"
            if isinstance(v, int):
                return "inteiro"
            if isinstance(v, float):
                return "real"
            return "texto"

        if isinstance(no, A.Nome):
            s = self.atual.buscar(no.nome)
            if s is None:
                self.erro("S01", f"variável '{no.nome}' não foi declarada", no.linha, no.coluna)
                return None
            if s.categoria != "variavel":
                self.erro("S10", f"'{no.nome}' é um(a) {s.categoria} e não pode ser usado como valor",
                          no.linha, no.coluna)
                return None
            no.simbolo = s
            return s.tipo

        if isinstance(no, A.TesteEstado):
            m = self.global_.buscar(no.maquina)
            if m is None or m.categoria != "maquina":
                self.erro("S01", f"máquina '{no.maquina}' não foi declarada", no.linha, no.coluna)
                return "logico"
            escopo_m = next(e for e in self.escopos if e.nome == f"maquina {no.maquina}")
            if escopo_m.buscar_local(no.estado) is None:
                l, c = no.pos_estado
                self.erro("S04", f"a máquina '{no.maquina}' não tem o estado '{no.estado}'", l, c)
            return "logico"

        if isinstance(no, A.Unaria):
            t = self.expr(no.expr)
            if t is None:
                return None
            if no.op == "-" and t in NUMERICOS:
                return t
            if no.op == "nao" and t == "logico":
                return "logico"
            self.erro("S03", f"operador '{no.op}' não se aplica ao tipo {t}", no.linha, no.coluna)
            return None

        if isinstance(no, A.Binaria):
            te, td = self.expr(no.esq), self.expr(no.dir)
            if te is None or td is None:
                return None
            if no.op in ("/", "%") and valor_constante(no.dir) == 0 \
                    and not isinstance(valor_constante(no.dir), bool):
                self.erro("S07", "divisão por zero: o divisor é a constante 0",
                          no.dir.linha, no.dir.coluna)
            r = tipo_resultado(no.op, te, td)
            if r is None:
                self.erro("S03", f"tipos incompatíveis no operador '{no.op}': {te} {no.op} {td}",
                          no.linha, no.coluna)
            return r
        raise NotImplementedError(type(no))


def analisar_semantica(prog):
    a = AnalisadorSemantico()
    erros, avisos = a.analisar(prog)
    return a, erros, avisos


def imprimir_tabela(analisador):
    """Monta a tabela de símbolos em texto, um escopo após o outro."""
    linhas = []
    cab = f"{'Nome':<16}{'Categoria':<11}{'Tipo':<9}{'Nome único':<18}{'Decl.':<8}{'Info'}"
    for esc in analisador.escopos:
        if not esc.simbolos:
            continue
        pai = esc.pai.nome if esc.pai else "-"
        linhas.append(f"Escopo: {esc.nome}   (nível {esc.nivel}, pai: {pai})")
        linhas.append("  " + cab)
        linhas.append("  " + "-" * (len(cab) + 6))
        for s in esc.simbolos.values():
            linhas.append(f"  {s.nome:<16}{s.categoria:<11}{s.tipo:<9}{s.uid:<18}"
                          f"{str(s.linha) + ':' + str(s.coluna):<8}{s.info}")
        linhas.append("")
    return "\n".join(linhas).rstrip()
