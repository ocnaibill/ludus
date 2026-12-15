"""Fase 1: análise léxica (escrita à mão, sem gerador).

O analisador percorre o texto caractere a caractere, como um
autômato finito: o primeiro caractere decide o tipo de token
(dígito -> número, letra -> identificador ou palavra reservada,
aspas -> texto, demais -> operador ou símbolo). Espaços e
comentários são descartados. Um caractere inválido gera um erro
com linha e coluna, e a análise continua no caractere seguinte.
"""

from dataclasses import dataclass

from .erros import ErroLudus

PALAVRAS_RESERVADAS = {
    # construções gerais
    "var", "inteiro", "real", "texto", "logico",
    "se", "senao", "enquanto", "repita", "vezes", "escreva",
    "verdadeiro", "falso", "e", "ou", "nao",
    # construções do domínio
    "evento", "maquina", "inicial", "estado", "final",
    "entrada", "saida", "ao", "disparar", "esta",
}

# Operadores de dois caracteres são testados antes dos de um caractere
# (regra do "casamento mais longo").
OPERADORES_DUPLOS = {"==": "IGUAL", "!=": "DIFERENTE", "<=": "MENOR_IGUAL",
                     ">=": "MAIOR_IGUAL", "=>": "SETA"}
OPERADORES_SIMPLES = {"+": "MAIS", "-": "MENOS", "*": "VEZES_OP", "/": "DIVIDE",
                      "%": "RESTO", "=": "ATRIBUI", "<": "MENOR", ">": "MAIOR"}
SIMBOLOS = {";": "PONTO_VIRGULA", ":": "DOIS_PONTOS", ",": "VIRGULA", ".": "PONTO",
            "(": "ABRE_PAR", ")": "FECHA_PAR", "{": "ABRE_CHAVE", "}": "FECHA_CHAVE"}

ESCAPES = {"n": "\n", "t": "\t", '"': '"', "\\": "\\"}


@dataclass
class Token:
    tipo: str      # categoria: NUM_INT, IDENT, SE, MAIS, ...
    lexema: str    # texto exatamente como apareceu no fonte
    valor: object  # valor já convertido (int, float, str) quando faz sentido
    linha: int
    coluna: int

    def __str__(self):
        return f"{self.linha:>3}:{self.coluna:<3} {self.tipo:<14} {self.lexema}"


def eh_letra(c):
    return c == "_" or c.isalpha()


class Lexer:
    def __init__(self, fonte):
        self.fonte = fonte
        self.pos = 0
        self.linha = 1
        self.coluna = 1
        self.tokens = []
        self.erros = []

    # ---------- utilitários de leitura ----------
    def atual(self):
        return self.fonte[self.pos] if self.pos < len(self.fonte) else "\0"

    def proximo(self, k=1):
        p = self.pos + k
        return self.fonte[p] if p < len(self.fonte) else "\0"

    def avancar(self):
        c = self.atual()
        self.pos += 1
        if c == "\n":
            self.linha += 1
            self.coluna = 1
        else:
            self.coluna += 1
        return c

    def fim(self):
        return self.pos >= len(self.fonte)

    def erro(self, msg, linha, coluna):
        self.erros.append(ErroLudus("lexico", msg, linha, coluna))

    def emitir(self, tipo, lexema, valor, linha, coluna):
        self.tokens.append(Token(tipo, lexema, valor, linha, coluna))

    # ---------- laço principal ----------
    def analisar(self):
        while not self.fim():
            c = self.atual()
            linha, coluna = self.linha, self.coluna

            if c in " \t\r\n":
                self.avancar()
            elif c == "/" and self.proximo() == "/":
                self.comentario_linha()
            elif c == "/" and self.proximo() == "*":
                self.comentario_bloco(linha, coluna)
            elif c.isdigit():
                self.numero(linha, coluna)
            elif eh_letra(c):
                self.identificador(linha, coluna)
            elif c == '"':
                self.texto(linha, coluna)
            elif c + self.proximo() in OPERADORES_DUPLOS:
                op = self.avancar() + self.avancar()
                self.emitir(OPERADORES_DUPLOS[op], op, None, linha, coluna)
            elif c in OPERADORES_SIMPLES:
                self.emitir(OPERADORES_SIMPLES[c], self.avancar(), None, linha, coluna)
            elif c in SIMBOLOS:
                self.emitir(SIMBOLOS[c], self.avancar(), None, linha, coluna)
            else:
                self.avancar()
                if c == "!":
                    self.erro("caractere inválido '!' (para negar use 'nao'; para diferente use '!=')",
                              linha, coluna)
                else:
                    self.erro(f"caractere inválido '{c}'", linha, coluna)

        self.emitir("FIM", "<fim>", None, self.linha, self.coluna)
        return self.tokens

    # ---------- reconhecedores ----------
    def comentario_linha(self):
        while not self.fim() and self.atual() != "\n":
            self.avancar()

    def comentario_bloco(self, linha, coluna):
        self.avancar(); self.avancar()  # consome "/*"
        while not self.fim():
            if self.atual() == "*" and self.proximo() == "/":
                self.avancar(); self.avancar()
                return
            self.avancar()
        self.erro("comentário de bloco '/*' aberto e não fechado", linha, coluna)

    def numero(self, linha, coluna):
        inicio = self.pos
        while self.atual().isdigit():
            self.avancar()
        eh_real = False
        if self.atual() == "." and self.proximo().isdigit():
            eh_real = True
            self.avancar()
            while self.atual().isdigit():
                self.avancar()
        lexema = self.fonte[inicio:self.pos]
        if eh_letra(self.atual()):
            # algo como 12abc: número colado em letras
            while eh_letra(self.atual()) or self.atual().isdigit():
                self.avancar()
            self.erro(f"número mal formado '{self.fonte[inicio:self.pos]}'", linha, coluna)
            return
        if eh_real:
            self.emitir("NUM_REAL", lexema, float(lexema), linha, coluna)
        else:
            self.emitir("NUM_INT", lexema, int(lexema), linha, coluna)

    def identificador(self, linha, coluna):
        inicio = self.pos
        while eh_letra(self.atual()) or self.atual().isdigit():
            self.avancar()
        lexema = self.fonte[inicio:self.pos]
        if lexema in PALAVRAS_RESERVADAS:
            self.emitir(lexema.upper(), lexema, None, linha, coluna)
        else:
            self.emitir("IDENT", lexema, lexema, linha, coluna)

    def texto(self, linha, coluna):
        inicio = self.pos
        self.avancar()  # aspas de abertura
        valor = []
        while True:
            c = self.atual()
            if self.fim() or c == "\n":
                self.erro("texto não fechado: faltam as aspas finais", linha, coluna)
                return
            if c == '"':
                self.avancar()
                break
            if c == "\\":
                l2, c2 = self.linha, self.coluna
                self.avancar()
                esc = self.atual()
                if esc in ESCAPES:
                    valor.append(ESCAPES[esc])
                    self.avancar()
                else:
                    self.erro(f"sequência de escape inválida '\\{esc}'", l2, c2)
                    self.avancar()
                continue
            valor.append(self.avancar())
        self.emitir("TEXTO", self.fonte[inicio:self.pos], "".join(valor), linha, coluna)


def analisar_lexico(fonte):
    lx = Lexer(fonte)
    tokens = lx.analisar()
    return tokens, lx.erros
