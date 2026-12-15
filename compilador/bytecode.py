"""Fase 4 (opção B): geração de bytecode para uma máquina virtual de pilha.

Cada nó da AST vira uma sequência de instruções. As expressões são
traduzidas em notação pós-fixa (operandos primeiro, operador depois),
o que combina com a pilha da VM: 'vida - 40' vira
    LOAD vida ; PUSH 40 ; SUB
Desvios (se/enquanto/repita) usam rótulos que são resolvidos para
endereços no final. Os blocos de entrada/saida e as guardas das
transições viram sub-rotinas terminadas em RET, chamadas pela
instrução FIRE quando um evento é disparado.

Instruções:
  PUSH v       empilha uma constante        LOAD x / STORE x  lê/grava variável
  ADD SUB MUL DIV MOD NEG NOT              aritmética e lógica
  EQ NE LT LE GT GE                        comparações
  JMP a        desvio incondicional        JMPF a   desvia se o topo for falso
  JMPF_KEEP a / JMPT_KEEP a                curto-circuito de 'e' / 'ou'
  PRINT n      escreve n valores           INIT m   inicia a máquina m
  FIRE m e     dispara o evento e em m     INSTATE m s  empilha (estado de m == s)
  RET          fim de sub-rotina           HALT     fim do programa
"""

from dataclasses import dataclass

from . import arvore as A
from .operacoes import valor_padrao

OPS = {"+": "ADD", "-": "SUB", "*": "MUL", "/": "DIV", "%": "MOD",
       "==": "EQ", "!=": "NE", "<": "LT", "<=": "LE", ">": "GT", ">=": "GE"}


@dataclass
class Instrucao:
    op: str
    args: tuple = ()
    linha: int = 0
    coluna: int = 0


class GeradorBytecode:
    def __init__(self):
        self.codigo = []
        self.rotulos = {}          # nome do rótulo -> endereço
        self.cont = 0
        self.subrotinas = []       # (rótulo, bloco ou expressão, tipo)
        self.maquinas = {}         # tabela das máquinas usada pela VM
        self.tipos = {}            # uid -> tipo (para converter inteiro em real)

    def novo_rotulo(self, base):
        self.cont += 1
        return f"{base}_{self.cont}"

    def marcar(self, rotulo):
        self.rotulos[rotulo] = len(self.codigo)

    def emitir(self, op, *args, no=None):
        self.codigo.append(Instrucao(op, args, getattr(no, "linha", 0), getattr(no, "coluna", 0)))

    # ---------- programa ----------
    def gerar(self, prog):
        for d in prog.declaracoes:
            self.cmd(d)
        self.emitir("HALT")
        # sub-rotinas (ações de estado e guardas) ficam depois do HALT
        i = 0
        while i < len(self.subrotinas):
            rot, alvo, tipo = self.subrotinas[i]
            self.marcar(rot)
            if tipo == "bloco":
                self.cmd(alvo)
            else:
                self.expr(alvo)
            self.emitir("RET")
            i += 1
        # resolve rótulos -> endereços
        for ins in self.codigo:
            if ins.op in ("JMP", "JMPF", "JMPF_KEEP", "JMPT_KEEP"):
                ins.args = (self.rotulos[ins.args[0]],)
        for m in self.maquinas.values():
            for est in m["estados"].values():
                for k in ("entrada", "saida"):
                    if est[k]:
                        est[k] = self.rotulos[est[k]]
                est["transicoes"] = [(ev, self.rotulos[g] if g else None, d)
                                     for ev, g, d in est["transicoes"]]
        return self.codigo, self.maquinas

    # ---------- comandos ----------
    def cmd(self, no):
        getattr(self, "c_" + type(no).__name__)(no)

    def c_Bloco(self, no):
        for c in no.comandos:
            self.cmd(c)

    def c_DeclVar(self, no):
        uid = no.simbolo.uid
        self.tipos[uid] = no.tipo_decl
        if no.inicial is not None:
            self.expr(no.inicial)
        else:
            self.emitir("PUSH", valor_padrao(no.tipo_decl), no=no)
        self.emitir("STORE", uid, no=no)

    def c_Atribuicao(self, no):
        self.expr(no.expr)
        self.emitir("STORE", no.simbolo.uid, no=no)

    def c_Se(self, no):
        senao, fim = self.novo_rotulo("senao"), self.novo_rotulo("fimse")
        self.expr(no.cond)
        self.emitir("JMPF", senao, no=no)
        self.cmd(no.entao)
        self.emitir("JMP", fim)
        self.marcar(senao)
        if no.senao is not None:
            self.cmd(no.senao)
        self.marcar(fim)

    def c_Enquanto(self, no):
        ini, fim = self.novo_rotulo("enquanto"), self.novo_rotulo("fimenquanto")
        self.marcar(ini)
        self.expr(no.cond)
        self.emitir("JMPF", fim, no=no)
        self.cmd(no.corpo)
        self.emitir("JMP", ini)
        self.marcar(fim)

    def c_Repita(self, no):
        # contador escondido: $rep_N = vezes; enquanto ($rep_N > 0) { corpo; $rep_N = $rep_N - 1 }
        cont = f"$rep{self.novo_rotulo('')}"
        ini, fim = self.novo_rotulo("repita"), self.novo_rotulo("fimrepita")
        self.expr(no.vezes)
        self.emitir("STORE", cont, no=no)
        self.marcar(ini)
        self.emitir("LOAD", cont)
        self.emitir("PUSH", 0)
        self.emitir("GT")
        self.emitir("JMPF", fim)
        self.cmd(no.corpo)
        self.emitir("LOAD", cont)
        self.emitir("PUSH", 1)
        self.emitir("SUB")
        self.emitir("STORE", cont)
        self.emitir("JMP", ini)
        self.marcar(fim)

    def c_Escreva(self, no):
        for e in no.exprs:
            self.expr(e)
        self.emitir("PRINT", len(no.exprs), no=no)

    def c_DeclEvento(self, no):
        pass

    def c_Disparar(self, no):
        self.emitir("FIRE", no.maquina, no.evento, no=no)

    def c_Maquina(self, no):
        tabela = {"inicial": no.inicial, "estados": {}}
        for est in no.estados:
            info = {"entrada": None, "saida": None, "transicoes": [], "final": est.final}
            for k in ("entrada", "saida"):
                bloco = getattr(est, k)
                if bloco is not None:
                    rot = f"{no.nome}.{est.nome}.{k}"
                    self.subrotinas.append((rot, bloco, "bloco"))
                    info[k] = rot
            for i, t in enumerate(est.transicoes):
                g = None
                if t.guarda is not None:
                    g = f"{no.nome}.{est.nome}.guarda{i + 1}"
                    self.subrotinas.append((g, t.guarda, "expr"))
                info["transicoes"].append((t.evento, g, t.destino))
            tabela["estados"][est.nome] = info
        self.maquinas[no.nome] = tabela
        self.emitir("INIT", no.nome, no=no)

    # ---------- expressões (pós-fixa) ----------
    def expr(self, no):
        if isinstance(no, A.Literal):
            self.emitir("PUSH", no.valor, no=no)
        elif isinstance(no, A.Nome):
            self.emitir("LOAD", no.simbolo.uid, no=no)
        elif isinstance(no, A.TesteEstado):
            self.emitir("INSTATE", no.maquina, no.estado, no=no)
        elif isinstance(no, A.Unaria):
            self.expr(no.expr)
            self.emitir("NEG" if no.op == "-" else "NOT", no=no)
        elif isinstance(no, A.Binaria):
            if no.op in ("e", "ou"):
                fim = self.novo_rotulo("curto")
                self.expr(no.esq)
                self.emitir("JMPF_KEEP" if no.op == "e" else "JMPT_KEEP", fim, no=no)
                self.expr(no.dir)
                self.marcar(fim)
            else:
                self.expr(no.esq)
                self.expr(no.dir)
                self.emitir(OPS[no.op], no=no)
        else:
            raise NotImplementedError(type(no))


def gerar_bytecode(prog):
    g = GeradorBytecode()
    codigo, maquinas = g.gerar(prog)
    return codigo, maquinas, g.rotulos, g.tipos


def _fmt_arg(a, op):
    if isinstance(a, bool):
        return "verdadeiro" if a else "falso"
    if isinstance(a, str) and op == "PUSH":
        return '"' + a.replace("\n", "\\n") + '"'
    return str(a)


def listar(codigo, rotulos):
    """Listagem legível do bytecode, com os rótulos de cada sub-rotina."""
    por_endereco = {}
    for nome, end in rotulos.items():
        por_endereco.setdefault(end, []).append(nome)
    linhas = []
    for i, ins in enumerate(codigo):
        for nome in por_endereco.get(i, []):
            if "." in nome:  # sub-rotinas de máquinas ganham destaque
                linhas.append(f"      <{nome}>:")
        args = " ".join(_fmt_arg(a, ins.op) for a in ins.args)
        origem = f"; linha {ins.linha}" if ins.linha else ""
        linhas.append(f"  {i:04d}  {ins.op:<10}{args:<28}{origem}")
    return "\n".join(linhas)
