"""Fase 4 (opção A): interpretador que percorre a AST (tree-walking).

As variáveis ficam em ambientes encadeados (um por bloco), o mesmo
desenho da tabela de símbolos: procurar um nome é subir pela cadeia
de ambientes. Cada máquina de estados tem, em tempo de execução, o
seu estado atual; 'disparar' procura a primeira transição do estado
atual para o evento cuja guarda seja verdadeira, executa a 'saida'
do estado antigo, troca de estado e executa a 'entrada' do novo.
"""

from . import arvore as A
from .erros import ErroLudus
from .operacoes import binaria, unaria, formatar, valor_padrao, converter, ErroDivisaoZero

LIMITE_ITERACOES = 100_000


class Ambiente:
    def __init__(self, pai=None):
        self.valores = {}
        self.pai = pai

    def definir(self, nome, valor):
        self.valores[nome] = valor

    def _achar(self, nome):
        a = self
        while a is not None:
            if nome in a.valores:
                return a
            a = a.pai
        raise KeyError(nome)  # não acontece: a semântica já garantiu

    def ler(self, nome):
        return self._achar(nome).valores[nome]

    def escrever(self, nome, valor):
        self._achar(nome).valores[nome] = valor


class MaquinaExec:
    def __init__(self, no):
        self.no = no
        self.estados = {e.nome: e for e in no.estados}
        self.atual = None


class Interpretador:
    def __init__(self, saida=print, rastrear=True):
        self.saida = saida
        self.rastrear = rastrear
        self.global_ = Ambiente()
        self.maquinas = {}

    def erro(self, msg, no):
        raise ErroLudus("execucao", msg, no.linha, no.coluna)

    def log(self, texto):
        if self.rastrear:
            self.saida(texto)

    # ---------- comandos ----------
    def executar(self, prog):
        for d in prog.declaracoes:
            self.exec(d, self.global_)

    def exec(self, no, amb):
        getattr(self, "x_" + type(no).__name__)(no, amb)

    def x_Bloco(self, no, amb):
        local = Ambiente(amb)
        for c in no.comandos:
            self.exec(c, local)

    def x_DeclVar(self, no, amb):
        v = self.avaliar(no.inicial, amb) if no.inicial else valor_padrao(no.tipo_decl)
        amb.definir(no.nome, converter(no.tipo_decl, v))

    def x_Atribuicao(self, no, amb):
        amb.escrever(no.nome, converter(no.simbolo.tipo, self.avaliar(no.expr, amb)))

    def x_Se(self, no, amb):
        if self.avaliar(no.cond, amb):
            self.exec(no.entao, amb)
        elif no.senao is not None:
            self.exec(no.senao, amb)

    def x_Enquanto(self, no, amb):
        n = 0
        while self.avaliar(no.cond, amb):
            n += 1
            if n > LIMITE_ITERACOES:
                self.erro(f"laço 'enquanto' passou de {LIMITE_ITERACOES} repetições (laço infinito?)", no)
            self.exec(no.corpo, amb)

    def x_Repita(self, no, amb):
        n = self.avaliar(no.vezes, amb)
        if n < 0:
            self.erro(f"'repita' recebeu quantidade negativa ({n})", no.vezes)
        for _ in range(n):
            self.exec(no.corpo, amb)

    def x_Escreva(self, no, amb):
        self.saida("".join(formatar(self.avaliar(e, amb)) for e in no.exprs))

    def x_DeclEvento(self, no, amb):
        pass  # eventos só existem em tempo de compilação

    # ---------- domínio ----------
    def x_Maquina(self, no, amb):
        m = MaquinaExec(no)
        self.maquinas[no.nome] = m
        m.atual = no.inicial
        self.log(f"  » {no.nome} iniciou no estado '{no.inicial}'")
        self.acao(m.estados[no.inicial].entrada)

    def acao(self, bloco):
        if bloco is not None:
            self.x_Bloco(bloco, self.global_)

    def x_Disparar(self, no, amb):
        self.disparar(no.maquina, no.evento)

    def disparar(self, maquina, evento):
        """Entrega o evento à máquina; devolve True se houve troca de estado."""
        m = self.maquinas[maquina]
        est = m.estados[m.atual]
        for t in est.transicoes:
            if t.evento == evento and (t.guarda is None or self.avaliar(t.guarda, self.global_)):
                self.log(f"  » {maquina}: {m.atual} --{evento}--> {t.destino}")
                self.acao(est.saida)
                m.atual = t.destino
                self.acao(m.estados[t.destino].entrada)
                return True
        self.log(f"  » {maquina}: evento '{evento}' ignorado no estado '{m.atual}'")
        return False

    # ---------- expressões ----------
    def avaliar(self, no, amb):
        if isinstance(no, A.Literal):
            return no.valor
        if isinstance(no, A.Nome):
            return amb.ler(no.nome)
        if isinstance(no, A.TesteEstado):
            return self.maquinas[no.maquina].atual == no.estado
        if isinstance(no, A.Unaria):
            return unaria(no.op, self.avaliar(no.expr, amb))
        if isinstance(no, A.Binaria):
            a = self.avaliar(no.esq, amb)
            # curto-circuito
            if no.op == "e" and not a:
                return False
            if no.op == "ou" and a:
                return True
            b = self.avaliar(no.dir, amb)
            try:
                return binaria(no.op, a, b)
            except ErroDivisaoZero:
                self.erro("divisão por zero", no)
        raise NotImplementedError(type(no))


def interpretar(prog, saida=print, rastrear=True):
    Interpretador(saida, rastrear).executar(prog)
