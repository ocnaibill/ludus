"""Operações em tempo de execução, compartilhadas pelo interpretador,
pela máquina virtual e pelo otimizador (dobra de constantes)."""


class ErroDivisaoZero(Exception):
    pass


def formatar(v):
    if isinstance(v, bool):
        return "verdadeiro" if v else "falso"
    if isinstance(v, float):
        return repr(round(v, 10))
    return str(v)


def _div_int(a, b):
    q = abs(a) // abs(b)
    return q if (a >= 0) == (b >= 0) else -q


def binaria(op, a, b):
    if op == "+":
        if isinstance(a, str) or isinstance(b, str):
            return formatar(a) + formatar(b)
        return a + b
    if op == "-":
        return a - b
    if op == "*":
        return a * b
    if op == "/":
        if b == 0:
            raise ErroDivisaoZero()
        if isinstance(a, int) and isinstance(b, int):
            return _div_int(a, b)
        return a / b
    if op == "%":
        if b == 0:
            raise ErroDivisaoZero()
        return a - b * _div_int(a, b)
    if op == "==":
        return a == b
    if op == "!=":
        return a != b
    if op == "<":
        return a < b
    if op == "<=":
        return a <= b
    if op == ">":
        return a > b
    if op == ">=":
        return a >= b
    if op == "e":
        return a and b
    if op == "ou":
        return a or b
    raise ValueError(op)


def unaria(op, v):
    return -v if op == "-" else (not v)


def valor_padrao(tipo):
    return {"inteiro": 0, "real": 0.0, "texto": "", "logico": False}[tipo]


def converter(tipo, v):
    """Variáveis reais guardam float mesmo quando recebem inteiro."""
    return float(v) if tipo == "real" else v
