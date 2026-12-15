"""Fase 2: análise sintática (descendente recursiva, escrita à mão).

Cada regra da gramática (gramatica.ebnf) vira um método. A
precedência dos operadores vem da hierarquia de métodos: quanto
mais "fundo" o método, maior a precedência (ou < e < igualdade <
relacional < aditiva < multiplicativa < unária < primária).

Recuperação de erros em "modo pânico": ao achar um erro, o parser
o registra e descarta tokens até um ponto seguro (';', '}' ou o
início de um comando), continuando a análise para encontrar outros
erros na mesma execução.
"""

from . import arvore as A
from .erros import ErroLudus

INICIO_COMANDO = {"VAR", "SE", "ENQUANTO", "REPITA", "ESCREVA", "DISPARAR",
                  "EVENTO", "MAQUINA", "ESTADO", "FINAL", "AO", "ENTRADA", "SAIDA"}

NOMES_LEGIVEIS = {
    "PONTO_VIRGULA": "';'", "DOIS_PONTOS": "':'", "VIRGULA": "','", "PONTO": "'.'",
    "ABRE_PAR": "'('", "FECHA_PAR": "')'", "ABRE_CHAVE": "'{'", "FECHA_CHAVE": "'}'",
    "SETA": "'=>'", "ATRIBUI": "'='", "IDENT": "um identificador", "FIM": "fim do arquivo",
}


class ErroSintatico(Exception):
    pass


def legivel(tipo):
    return NOMES_LEGIVEIS.get(tipo, f"'{tipo.lower()}'")


def descrever(tok):
    if tok.tipo == "FIM":
        return "o fim do arquivo"
    return f"'{tok.lexema}'"


class Parser:
    def __init__(self, tokens):
        self.tokens = tokens
        self.pos = 0
        self.erros = []

    # ---------- utilitários ----------
    def atual(self):
        return self.tokens[self.pos]

    def olhar(self, k=1):
        return self.tokens[min(self.pos + k, len(self.tokens) - 1)]

    def verifica(self, *tipos):
        return self.atual().tipo in tipos

    def avancar(self):
        tok = self.atual()
        if tok.tipo != "FIM":
            self.pos += 1
        return tok

    def consumir(self, tipo, contexto=""):
        if self.verifica(tipo):
            return self.avancar()
        tok = self.atual()
        extra = f" {contexto}" if contexto else ""
        # Se falta ';', aponta logo depois do token anterior (mais intuitivo).
        if tipo == "PONTO_VIRGULA" and self.pos > 0:
            ant = self.tokens[self.pos - 1]
            self.falhar(f"esperado ';'{extra} depois de '{ant.lexema}'", ant.linha,
                        ant.coluna + len(ant.lexema))
        self.falhar(f"esperado {legivel(tipo)}{extra}, mas foi encontrado {descrever(tok)}",
                    tok.linha, tok.coluna)

    def falhar(self, msg, linha, coluna):
        self.erros.append(ErroLudus("sintatico", msg, linha, coluna))
        raise ErroSintatico()

    def sincronizar(self, inicio_cmd):
        """Modo pânico: pula tokens até um ponto seguro (';', '}' ou início de comando).

        'inicio_cmd' é a posição onde começou o comando que falhou; ela
        garante que a análise sempre avance, evitando laços infinitos.
        """
        profundidade = 0   # chaves abertas dentro do trecho descartado
        while not self.verifica("FIM"):
            if self.verifica("ABRE_CHAVE"):
                profundidade += 1
            elif self.verifica("FECHA_CHAVE"):
                if profundidade == 0:
                    break
                profundidade -= 1
                self.avancar()
                if profundidade == 0:
                    return   # descartou um bloco inteiro do comando com erro
                continue
            elif profundidade == 0:
                if self.verifica("PONTO_VIRGULA"):
                    self.avancar()
                    return
                if self.verifica(*INICIO_COMANDO) and self.pos != inicio_cmd:
                    return
            self.avancar()
        if self.pos == inicio_cmd and not self.verifica("FIM"):
            self.avancar()  # nenhum progresso: descarta o token problemático

    # ---------- programa ----------
    def programa(self):
        decls = []
        while not self.verifica("FIM"):
            inicio = self.pos
            try:
                if self.verifica("EVENTO"):
                    decls.append(self.decl_evento())
                elif self.verifica("MAQUINA"):
                    decls.append(self.decl_maquina())
                else:
                    decls.append(self.comando())
            except ErroSintatico:
                self.sincronizar(inicio)
        return A.Programa(1, 1, decls)

    # ---------- construções gerais ----------
    def comando(self):
        tok = self.atual()
        t = tok.tipo
        if t == "VAR":
            return self.decl_var()
        if t == "IDENT":
            return self.atribuicao()
        if t == "SE":
            return self.cmd_se()
        if t == "ENQUANTO":
            return self.cmd_enquanto()
        if t == "REPITA":
            return self.cmd_repita()
        if t == "ESCREVA":
            return self.cmd_escreva()
        if t == "DISPARAR":
            return self.cmd_disparar()
        if t == "ABRE_CHAVE":
            return self.bloco()
        if t in ("EVENTO", "MAQUINA"):
            self.falhar(f"'{tok.lexema}' só pode ser declarado no nível principal do programa",
                        tok.linha, tok.coluna)
        self.falhar(f"comando inesperado começando por {descrever(tok)}", tok.linha, tok.coluna)

    def bloco(self):
        abre = self.consumir("ABRE_CHAVE", "para abrir o bloco")
        cmds = []
        while not self.verifica("FECHA_CHAVE", "FIM"):
            inicio = self.pos
            try:
                cmds.append(self.comando())
            except ErroSintatico:
                self.sincronizar(inicio)
        if self.verifica("FIM"):
            self.falhar(f"bloco aberto na linha {abre.linha}, coluna {abre.coluna} não foi fechado com '}}'",
                        abre.linha, abre.coluna)
        self.consumir("FECHA_CHAVE")
        return A.Bloco(abre.linha, abre.coluna, cmds)

    def decl_var(self):
        kw = self.avancar()
        nome = self.consumir("IDENT", "como nome da variável")
        self.consumir("DOIS_PONTOS", "antes do tipo")
        if not self.verifica("INTEIRO", "REAL", "TEXTO", "LOGICO"):
            tok = self.atual()
            self.falhar(f"tipo inválido {descrever(tok)}: use inteiro, real, texto ou logico",
                        tok.linha, tok.coluna)
        tipo = self.avancar().lexema
        inicial = None
        if self.verifica("ATRIBUI"):
            self.avancar()
            inicial = self.expressao()
        self.consumir("PONTO_VIRGULA")
        return A.DeclVar(kw.linha, kw.coluna, nome.lexema, tipo, inicial)

    def atribuicao(self):
        nome = self.avancar()
        if not self.verifica("ATRIBUI"):
            tok = self.atual()
            self.falhar(f"esperado '=' depois de '{nome.lexema}' (atribuição), mas foi encontrado {descrever(tok)}",
                        tok.linha, tok.coluna)
        self.avancar()
        expr = self.expressao()
        self.consumir("PONTO_VIRGULA")
        return A.Atribuicao(nome.linha, nome.coluna, nome.lexema, expr)

    def cmd_se(self):
        kw = self.avancar()
        self.consumir("ABRE_PAR", "depois de 'se'")
        cond = self.expressao()
        self.consumir("FECHA_PAR", "para fechar a condição")
        entao = self.bloco()
        senao = None
        if self.verifica("SENAO"):
            self.avancar()
            senao = self.cmd_se() if self.verifica("SE") else self.bloco()
        return A.Se(kw.linha, kw.coluna, cond, entao, senao)

    def cmd_enquanto(self):
        kw = self.avancar()
        self.consumir("ABRE_PAR", "depois de 'enquanto'")
        cond = self.expressao()
        self.consumir("FECHA_PAR", "para fechar a condição")
        return A.Enquanto(kw.linha, kw.coluna, cond, self.bloco())

    def cmd_repita(self):
        kw = self.avancar()
        vezes = self.expressao()
        self.consumir("VEZES", "depois da quantidade de repetições")
        return A.Repita(kw.linha, kw.coluna, vezes, self.bloco())

    def cmd_escreva(self):
        kw = self.avancar()
        self.consumir("ABRE_PAR", "depois de 'escreva'")
        exprs = [self.expressao()]
        while self.verifica("VIRGULA"):
            self.avancar()
            exprs.append(self.expressao())
        self.consumir("FECHA_PAR", "para fechar 'escreva'")
        self.consumir("PONTO_VIRGULA")
        return A.Escreva(kw.linha, kw.coluna, exprs)

    # ---------- construções do domínio ----------
    def cmd_disparar(self):
        kw = self.avancar()
        maq = self.consumir("IDENT", "com o nome da máquina")
        self.consumir("PONTO", "entre máquina e evento (ex.: Heroi.pular)")
        evt = self.consumir("IDENT", "com o nome do evento")
        self.consumir("PONTO_VIRGULA")
        d = A.Disparar(kw.linha, kw.coluna, maq.lexema, evt.lexema)
        d.pos_maquina = (maq.linha, maq.coluna)
        d.pos_evento = (evt.linha, evt.coluna)
        return d

    def decl_evento(self):
        kw = self.avancar()
        nomes = []
        tok = self.consumir("IDENT", "como nome do evento")
        nomes.append((tok.lexema, tok.linha, tok.coluna))
        while self.verifica("VIRGULA"):
            self.avancar()
            tok = self.consumir("IDENT", "como nome do evento")
            nomes.append((tok.lexema, tok.linha, tok.coluna))
        self.consumir("PONTO_VIRGULA")
        return A.DeclEvento(kw.linha, kw.coluna, nomes)

    def decl_maquina(self):
        kw = self.avancar()
        nome = self.consumir("IDENT", "como nome da máquina")
        self.consumir("INICIAL", "depois do nome da máquina")
        ini = self.consumir("IDENT", "como estado inicial")
        abre = self.consumir("ABRE_CHAVE", "para abrir a máquina")
        estados = []
        while not self.verifica("FECHA_CHAVE", "FIM"):
            inicio = self.pos
            try:
                estados.append(self.decl_estado())
            except ErroSintatico:
                self.sincronizar(inicio)
        if self.verifica("FIM"):
            self.falhar(f"máquina '{nome.lexema}' aberta na linha {abre.linha} não foi fechada com '}}'",
                        abre.linha, abre.coluna)
        self.consumir("FECHA_CHAVE")
        m = A.Maquina(kw.linha, kw.coluna, nome.lexema, ini.lexema, ini.coluna, estados)
        m.linha_inicial = ini.linha
        return m

    def decl_estado(self):
        tok = self.atual()
        final = False
        if self.verifica("FINAL"):
            self.avancar()
            final = True
        if not self.verifica("ESTADO"):
            t = self.atual()
            self.falhar(f"esperado 'estado' dentro da máquina, mas foi encontrado {descrever(t)}",
                        t.linha, t.coluna)
        self.avancar()
        nome = self.consumir("IDENT", "como nome do estado")
        self.consumir("ABRE_CHAVE", "para abrir o estado")
        est = A.Estado(tok.linha, tok.coluna, nome.lexema, final)
        while not self.verifica("FECHA_CHAVE", "FIM"):
            inicio = self.pos
            try:
                self.membro_estado(est)
            except ErroSintatico:
                self.sincronizar(inicio)
        self.consumir("FECHA_CHAVE", "para fechar o estado")
        return est

    def membro_estado(self, est):
        tok = self.atual()
        if self.verifica("ENTRADA"):
            self.avancar()
            est.entrada = self.bloco()
        elif self.verifica("SAIDA"):
            self.avancar()
            est.saida = self.bloco()
        elif self.verifica("AO"):
            self.avancar()
            evt = self.consumir("IDENT", "com o nome do evento")
            guarda = None
            if self.verifica("SE"):
                self.avancar()
                guarda = self.expressao()
            self.consumir("SETA", "antes do estado de destino")
            dest = self.consumir("IDENT", "como estado de destino")
            self.consumir("PONTO_VIRGULA")
            t = A.Transicao(tok.linha, tok.coluna, evt.lexema, guarda, dest.lexema, dest.coluna)
            t.linha_destino = dest.linha
            t.col_evento = evt.coluna
            est.transicoes.append(t)
        else:
            self.falhar(f"dentro de um estado espera-se 'entrada', 'saida' ou 'ao', mas foi encontrado {descrever(tok)}",
                        tok.linha, tok.coluna)

    # ---------- expressões (precedência crescente) ----------
    def expressao(self):
        return self.expr_ou()

    def _binaria_esq(self, proximo, ops):
        esq = proximo()
        while self.verifica(*ops):
            op = self.avancar()
            dir_ = proximo()
            esq = A.Binaria(op.linha, op.coluna, op.lexema, esq, dir_)
        return esq

    def expr_ou(self):
        return self._binaria_esq(self.expr_e, ("OU",))

    def expr_e(self):
        return self._binaria_esq(self.expr_igualdade, ("E",))

    def expr_igualdade(self):
        return self._binaria_esq(self.expr_relacional, ("IGUAL", "DIFERENTE"))

    def expr_relacional(self):
        esq = self.expr_aditiva()
        if self.verifica("MENOR", "MENOR_IGUAL", "MAIOR", "MAIOR_IGUAL"):
            op = self.avancar()
            esq = A.Binaria(op.linha, op.coluna, op.lexema, esq, self.expr_aditiva())
            if self.verifica("MENOR", "MENOR_IGUAL", "MAIOR", "MAIOR_IGUAL"):
                t = self.atual()
                self.falhar("comparações não podem ser encadeadas (ex.: a < b < c); use 'e'",
                            t.linha, t.coluna)
        return esq

    def expr_aditiva(self):
        return self._binaria_esq(self.expr_mult, ("MAIS", "MENOS"))

    def expr_mult(self):
        return self._binaria_esq(self.expr_unaria, ("VEZES_OP", "DIVIDE", "RESTO"))

    def expr_unaria(self):
        if self.verifica("NAO", "MENOS"):
            op = self.avancar()
            return A.Unaria(op.linha, op.coluna, op.lexema, self.expr_unaria())
        return self.primaria()

    def primaria(self):
        tok = self.atual()
        t = tok.tipo
        if t == "NUM_INT":
            self.avancar()
            return A.Literal(tok.linha, tok.coluna, tok.valor)
        if t == "NUM_REAL":
            self.avancar()
            return A.Literal(tok.linha, tok.coluna, tok.valor)
        if t == "TEXTO":
            self.avancar()
            return A.Literal(tok.linha, tok.coluna, tok.valor)
        if t in ("VERDADEIRO", "FALSO"):
            self.avancar()
            return A.Literal(tok.linha, tok.coluna, t == "VERDADEIRO")
        if t == "IDENT":
            self.avancar()
            if self.verifica("ESTA"):
                self.avancar()
                est = self.consumir("IDENT", "com o nome do estado")
                te = A.TesteEstado(tok.linha, tok.coluna, tok.lexema, est.lexema)
                te.pos_estado = (est.linha, est.coluna)
                return te
            return A.Nome(tok.linha, tok.coluna, tok.lexema)
        if t == "ABRE_PAR":
            self.avancar()
            e = self.expressao()
            self.consumir("FECHA_PAR", "para fechar a expressão")
            return e
        self.falhar(f"expressão esperada, mas foi encontrado {descrever(tok)}", tok.linha, tok.coluna)


def analisar_sintatico(tokens):
    p = Parser(tokens)
    prog = p.programa()
    return prog, p.erros
