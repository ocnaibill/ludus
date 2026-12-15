"""Nós da árvore sintática abstrata (AST) da Ludus.

Cada nó guarda linha e coluna para que as fases seguintes possam
apontar erros no lugar certo. A análise semântica preenche os
campos 'tipo' (das expressões) e 'simbolo' (dos nomes usados).
"""

from dataclasses import dataclass, field
from typing import Optional


@dataclass
class No:
    linha: int
    coluna: int


# ---------------- Expressões ----------------
@dataclass
class Literal(No):
    valor: object
    tipo: Optional[str] = None


@dataclass
class Nome(No):
    nome: str
    tipo: Optional[str] = None
    simbolo: object = None


@dataclass
class Binaria(No):
    op: str
    esq: No
    dir: No
    tipo: Optional[str] = None


@dataclass
class Unaria(No):
    op: str
    expr: No
    tipo: Optional[str] = None


@dataclass
class TesteEstado(No):          # Heroi esta parado
    maquina: str
    estado: str
    tipo: Optional[str] = None


# ---------------- Comandos ----------------
@dataclass
class Bloco(No):
    comandos: list
    escopo: object = None


@dataclass
class DeclVar(No):
    nome: str
    tipo_decl: str
    inicial: Optional[No]
    simbolo: object = None


@dataclass
class Atribuicao(No):
    nome: str
    expr: No
    simbolo: object = None


@dataclass
class Se(No):
    cond: No
    entao: Bloco
    senao: Optional[No]


@dataclass
class Enquanto(No):
    cond: No
    corpo: Bloco


@dataclass
class Repita(No):
    vezes: No
    corpo: Bloco


@dataclass
class Escreva(No):
    exprs: list


@dataclass
class Disparar(No):
    maquina: str
    evento: str


# ---------------- Domínio: máquinas de estados ----------------
@dataclass
class DeclEvento(No):
    nomes: list   # lista de (nome, linha, coluna)


@dataclass
class Transicao(No):
    evento: str
    guarda: Optional[No]
    destino: str
    col_destino: int = 0


@dataclass
class Estado(No):
    nome: str
    final: bool
    entrada: Optional[Bloco] = None
    saida: Optional[Bloco] = None
    transicoes: list = field(default_factory=list)


@dataclass
class Maquina(No):
    nome: str
    inicial: str
    col_inicial: int
    estados: list


@dataclass
class Programa(No):
    declaracoes: list


# ---------------- Impressão da árvore ----------------
def rotulo(no, mostrar_tipos=True):
    t = getattr(no, "tipo", None) if mostrar_tipos else None
    sufixo = f"  : {t}" if t else ""
    if isinstance(no, Literal):
        v = f'"{no.valor}"' if isinstance(no.valor, str) else no.valor
        if isinstance(no.valor, bool):
            v = "verdadeiro" if no.valor else "falso"
        return f"Literal {v}{sufixo}"
    if isinstance(no, Nome):
        return f"Nome {no.nome}{sufixo}"
    if isinstance(no, Binaria):
        return f"Binaria '{no.op}'{sufixo}"
    if isinstance(no, Unaria):
        return f"Unaria '{no.op}'{sufixo}"
    if isinstance(no, TesteEstado):
        return f"TesteEstado {no.maquina} esta {no.estado}{sufixo}"
    if isinstance(no, DeclVar):
        return f"DeclVar {no.nome} : {no.tipo_decl}"
    if isinstance(no, Atribuicao):
        return f"Atribuicao {no.nome} ="
    if isinstance(no, Se):
        return "Se"
    if isinstance(no, Enquanto):
        return "Enquanto"
    if isinstance(no, Repita):
        return "Repita"
    if isinstance(no, Escreva):
        return "Escreva"
    if isinstance(no, Disparar):
        return f"Disparar {no.maquina}.{no.evento}"
    if isinstance(no, DeclEvento):
        return "DeclEvento " + ", ".join(n for n, _, _ in no.nomes)
    if isinstance(no, Transicao):
        return f"Transicao ao {no.evento} => {no.destino}"
    if isinstance(no, Estado):
        return ("Estado final " if no.final else "Estado ") + no.nome
    if isinstance(no, Maquina):
        return f"Maquina {no.nome} (inicial: {no.inicial})"
    if isinstance(no, Bloco):
        return "Bloco"
    if isinstance(no, Programa):
        return "Programa"
    return type(no).__name__


def filhos(no):
    """Devolve pares (rótulo da aresta, nó filho) para a impressão."""
    if isinstance(no, Programa):
        return [(None, d) for d in no.declaracoes]
    if isinstance(no, Binaria):
        return [(None, no.esq), (None, no.dir)]
    if isinstance(no, Unaria):
        return [(None, no.expr)]
    if isinstance(no, DeclVar):
        return [("valor", no.inicial)] if no.inicial else []
    if isinstance(no, Atribuicao):
        return [(None, no.expr)]
    if isinstance(no, Se):
        r = [("condicao", no.cond), ("entao", no.entao)]
        if no.senao:
            r.append(("senao", no.senao))
        return r
    if isinstance(no, Enquanto):
        return [("condicao", no.cond), ("corpo", no.corpo)]
    if isinstance(no, Repita):
        return [("vezes", no.vezes), ("corpo", no.corpo)]
    if isinstance(no, Escreva):
        return [(None, e) for e in no.exprs]
    if isinstance(no, Bloco):
        return [(None, c) for c in no.comandos]
    if isinstance(no, Maquina):
        return [(None, e) for e in no.estados]
    if isinstance(no, Estado):
        r = []
        if no.entrada:
            r.append(("entrada", no.entrada))
        if no.saida:
            r.append(("saida", no.saida))
        r += [(None, t) for t in no.transicoes]
        return r
    if isinstance(no, Transicao):
        return [("guarda", no.guarda)] if no.guarda else []
    return []


def imprimir_arvore(no, prefixo="", ultimo=True, aresta=None, raiz=True, mostrar_tipos=True):
    linhas = []
    texto = (f"[{aresta}] " if aresta else "") + rotulo(no, mostrar_tipos)
    if raiz:
        linhas.append(texto)
        novo_prefixo = ""
    else:
        linhas.append(prefixo + ("└── " if ultimo else "├── ") + texto)
        novo_prefixo = prefixo + ("    " if ultimo else "│   ")
    fs = filhos(no)
    for i, (a, f) in enumerate(fs):
        linhas.append(imprimir_arvore(f, novo_prefixo, i == len(fs) - 1, a, False, mostrar_tipos))
    return "\n".join(linhas)
