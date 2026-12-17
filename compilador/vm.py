"""Máquina virtual de pilha que executa o bytecode da Ludus.

Estado da VM:
  pc        contador de programa (endereço da próxima instrução)
  pilha     pilha de operandos
  memoria   variáveis, indexadas pelo nome único (uid) dado pela semântica
  maquinas  estado atual de cada máquina de estados do programa

O laço 'rodar' busca a instrução em pc, decodifica e executa
(ciclo busca-decodifica-executa). Sub-rotinas (entrada, saida,
guardas) são executadas por uma chamada aninhada de 'rodar' que
termina na instrução RET.
"""

from .erros import ErroLudus
from .operacoes import binaria, formatar, ErroDivisaoZero

BIN = {"ADD": "+", "SUB": "-", "MUL": "*", "DIV": "/", "MOD": "%",
       "EQ": "==", "NE": "!=", "LT": "<", "LE": "<=", "GT": ">", "GE": ">="}

LIMITE_PASSOS = 5_000_000


class VM:
    def __init__(self, codigo, maquinas, tipos, saida=print, rastrear=True):
        self.codigo = codigo
        self.tabela = maquinas
        self.tipos = tipos
        self.saida = saida
        self.rastrear = rastrear
        self.pilha = []
        self.memoria = {}
        self.atual = {}
        self.passos = 0

    def log(self, texto):
        if self.rastrear:
            self.saida(texto)

    def executar(self):
        self.rodar(0)

    def chamar(self, endereco):
        """Executa uma sub-rotina (até RET) e devolve o controle."""
        if endereco is not None:
            self.rodar(endereco)

    def rodar(self, pc):
        codigo, pilha = self.codigo, self.pilha
        while True:
            ins = codigo[pc]
            pc += 1
            self.passos += 1
            if self.passos > LIMITE_PASSOS:
                raise ErroLudus("execucao", "limite de passos da VM excedido (laço infinito?)",
                                ins.linha, ins.coluna)
            op, a = ins.op, ins.args

            if op == "PUSH":
                pilha.append(a[0])
            elif op == "LOAD":
                pilha.append(self.memoria[a[0]])
            elif op == "STORE":
                v = pilha.pop()
                if self.tipos.get(a[0]) == "real":
                    v = float(v)
                self.memoria[a[0]] = v
            elif op in BIN:
                b = pilha.pop()
                x = pilha.pop()
                try:
                    pilha.append(binaria(BIN[op], x, b))
                except ErroDivisaoZero:
                    raise ErroLudus("execucao", "divisão por zero", ins.linha, ins.coluna)
            elif op == "NEG":
                pilha.append(-pilha.pop())
            elif op == "NOT":
                pilha.append(not pilha.pop())
            elif op == "JMP":
                pc = a[0]
            elif op == "JMPF":
                if not pilha.pop():
                    pc = a[0]
            elif op == "JMPF_KEEP":      # 'e': se o lado esquerdo é falso, o resultado já é falso
                if not pilha[-1]:
                    pc = a[0]
                else:
                    pilha.pop()
            elif op == "JMPT_KEEP":      # 'ou': se o lado esquerdo é verdadeiro, já é verdadeiro
                if pilha[-1]:
                    pc = a[0]
                else:
                    pilha.pop()
            elif op == "PRINT":
                n = a[0]
                vals = pilha[-n:]
                del pilha[-n:]
                self.saida("".join(formatar(v) for v in vals))
            elif op == "INIT":
                m = self.tabela[a[0]]
                self.atual[a[0]] = m["inicial"]
                self.log(f"  » {a[0]} iniciou no estado '{m['inicial']}'")
                self.chamar(m["estados"][m["inicial"]]["entrada"])
            elif op == "FIRE":
                self.disparar(a[0], a[1])
            elif op == "INSTATE":
                pilha.append(self.atual[a[0]] == a[1])
            elif op in ("RET", "HALT"):
                return
            else:
                raise RuntimeError(f"instrução desconhecida {op}")

    def disparar(self, nome, evento):
        """Entrega o evento à máquina; devolve True se houve troca de estado."""
        tabela = self.tabela[nome]
        atual = self.atual[nome]
        est = tabela["estados"][atual]
        for ev, guarda, destino in est["transicoes"]:
            if ev != evento:
                continue
            if guarda is not None:
                self.chamar(guarda)
                if not self.pilha.pop():
                    continue
            self.log(f"  » {nome}: {atual} --{evento}--> {destino}")
            self.chamar(est["saida"])
            self.atual[nome] = destino
            self.chamar(tabela["estados"][destino]["entrada"])
            return True
        self.log(f"  » {nome}: evento '{evento}' ignorado no estado '{atual}'")
        return False
