"""Representação e formatação dos erros do compilador Ludus.

Todo erro guarda a fase em que ocorreu, a linha, a coluna e uma
mensagem que explica o que estava errado. O compilador acumula os
erros em listas para não parar no primeiro problema encontrado.
"""


class ErroLudus(Exception):
    FASES = {
        "lexico": "Erro léxico",
        "sintatico": "Erro sintático",
        "semantico": "Erro semântico",
        "execucao": "Erro de execução",
        "aviso": "Aviso",
    }

    def __init__(self, fase, mensagem, linha, coluna):
        super().__init__(mensagem)
        self.fase = fase
        self.mensagem = mensagem
        self.linha = linha
        self.coluna = coluna

    def __str__(self):
        return f"[{self.FASES[self.fase]}] linha {self.linha}, coluna {self.coluna}: {self.mensagem}"

    def formatar(self, fonte=None):
        """Devolve a mensagem e, se o código-fonte for dado, a linha com um ^ embaixo."""
        texto = str(self)
        if fonte is not None:
            linhas = fonte.splitlines()
            if 1 <= self.linha <= len(linhas):
                original = linhas[self.linha - 1]
                prefixo = f"   {self.linha:>3} | "
                texto += "\n" + prefixo + original
                texto += "\n" + " " * (len(prefixo) + self.coluna - 1) + "^"
        return texto
