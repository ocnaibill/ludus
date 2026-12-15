"""Otimização: dobra de constantes (constant folding).

Depois da análise semântica, toda subexpressão formada apenas por
literais é calculada em tempo de compilação e trocada por um único
literal. Ex.: 'custo = 2.0 * 5.0;' vira 'custo = 10.0;'. Divisões
por zero não são dobradas (o erro já foi apontado pela semântica).
"""

from . import arvore as A
from .operacoes import binaria, unaria, ErroDivisaoZero


class Otimizador:
    def __init__(self):
        self.dobras = []   # registro do que foi otimizado, para mostrar na demonstração

    def otimizar(self, no):
        if isinstance(no, list):
            return [self.otimizar(x) for x in no]
        if isinstance(no, A.Binaria):
            no.esq = self.otimizar(no.esq)
            no.dir = self.otimizar(no.dir)
            if isinstance(no.esq, A.Literal) and isinstance(no.dir, A.Literal):
                try:
                    v = binaria(no.op, no.esq.valor, no.dir.valor)
                except ErroDivisaoZero:
                    return no
                if no.tipo == "real":
                    v = float(v)
                self.dobras.append((no.linha, no.coluna,
                                    f"{_txt(no.esq.valor)} {no.op} {_txt(no.dir.valor)}", _txt(v)))
                return A.Literal(no.linha, no.coluna, v, no.tipo)
            return no
        if isinstance(no, A.Unaria):
            no.expr = self.otimizar(no.expr)
            if isinstance(no.expr, A.Literal):
                v = unaria(no.op, no.expr.valor)
                self.dobras.append((no.linha, no.coluna, f"{no.op} {_txt(no.expr.valor)}", _txt(v)))
                return A.Literal(no.linha, no.coluna, v, no.tipo)
            return no
        if isinstance(no, A.No):
            for nome, valor in list(vars(no).items()):
                if isinstance(valor, (A.No, list)) and nome not in ("simbolo", "escopo"):
                    setattr(no, nome, self.otimizar(valor))
            return no
        return no


def _txt(v):
    if isinstance(v, bool):
        return "verdadeiro" if v else "falso"
    if isinstance(v, str):
        return f'"{v}"'
    return repr(v)


def otimizar(prog):
    o = Otimizador()
    o.otimizar(prog)
    return o.dobras
