"""Sessão de execução: roda um programa Ludus e continua viva depois dele,
aceitando eventos disparados de fora (pelo modo interativo do terminal ou
pelo mini jogo). Funciona tanto com o interpretador quanto com a VM.

    s = Sessao(fonte, modo="vm", saida=print)
    s.iniciar()                      # executa o programa até o fim
    s.disparar("Heroi", "pular")     # e depois continua recebendo eventos
    s.estado("Heroi"), s.valor("vida")
"""

from . import arvore as A
from . import compilar
from .bytecode import gerar_bytecode
from .interpretador import Interpretador
from .vm import VM


class ErroSessao(Exception):
    """Pedido inválido feito de fora do programa (máquina ou evento inexistente)."""


class Sessao:
    def __init__(self, fonte, modo="interpretador", saida=print, rastrear=True):
        self.fonte = fonte
        self.modo = modo
        self.resultado = compilar(fonte)
        if self.resultado.erros:
            raise self.resultado.erros[0]
        prog = self.resultado.ast
        global_ = self.resultado.analisador.global_

        # o que existe no programa, tirado da tabela de símbolos e da árvore
        self.eventos = [s.nome for s in global_.simbolos.values() if s.categoria == "evento"]
        self.variaveis = {s.nome: s for s in global_.simbolos.values() if s.categoria == "variavel"}
        self.maquinas = {}       # nome -> nó Maquina
        for d in prog.declaracoes:
            if isinstance(d, A.Maquina):
                self.maquinas[d.nome] = d

        if modo == "vm":
            codigo, tabela, _, tipos = gerar_bytecode(prog)
            self.motor = VM(codigo, tabela, tipos, saida, rastrear)
        else:
            self.motor = Interpretador(saida, rastrear)

    # ---------- execução ----------
    def iniciar(self):
        """Executa o programa inteiro (declarações, máquinas e o roteiro)."""
        if self.modo == "vm":
            self.motor.executar()
        else:
            self.motor.executar(self.resultado.ast)

    def disparar(self, maquina, evento):
        """Equivale a 'disparar maquina.evento;'. Devolve True se trocou de estado."""
        if maquina not in self.maquinas:
            raise ErroSessao(f"não existe a máquina '{maquina}'")
        if evento not in self.eventos:
            raise ErroSessao(f"o evento '{evento}' não foi declarado")
        return self.motor.disparar(maquina, evento)

    def disparar_para_todas(self, evento):
        """Entrega o evento a todas as máquinas que o tratam em algum estado."""
        if evento not in self.eventos:
            raise ErroSessao(f"o evento '{evento}' não foi declarado")
        alvos = self.maquinas_que_tratam(evento)
        for m in alvos:
            self.disparar(m, evento)
        return alvos

    # ---------- consultas ----------
    def estado(self, maquina):
        if self.modo == "vm":
            return self.motor.atual.get(maquina)
        m = self.motor.maquinas.get(maquina)
        return m.atual if m else None

    def em_estado_final(self, maquina):
        atual = self.estado(maquina)
        return any(e.nome == atual and e.final for e in self.maquinas[maquina].estados)

    def valor(self, nome):
        s = self.variaveis[nome]
        if self.modo == "vm":
            return self.motor.memoria.get(s.uid)
        return self.motor.global_.valores.get(nome)

    def eventos_da_maquina(self, maquina):
        """Eventos tratados pela máquina, na ordem em que aparecem no código."""
        vistos = []
        for e in self.maquinas[maquina].estados:
            for t in e.transicoes:
                if t.evento not in vistos:
                    vistos.append(t.evento)
        return vistos

    def eventos_do_estado_atual(self, maquina):
        atual = self.estado(maquina)
        for e in self.maquinas[maquina].estados:
            if e.nome == atual:
                return list(dict.fromkeys(t.evento for t in e.transicoes))
        return []

    def maquinas_que_tratam(self, evento):
        return [m for m in self.maquinas if evento in self.eventos_da_maquina(m)]
