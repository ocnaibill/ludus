#!/usr/bin/env python3
"""Roda todos os testes e mostra um resumo legível (usado na apresentação).

Uso:  python rodar_testes.py
"""

import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from testes.test_compilador import VALIDOS, INVALIDOS, checar_valido, checar_invalido  # noqa: E402


def secao(titulo):
    print("\n" + titulo)
    print("-" * len(titulo))


def main():
    falhas = 0
    secao(f"Programas VÁLIDOS ({len(VALIDOS)})")
    for c in VALIDOS:
        ok, msg = checar_valido(c)
        falhas += not ok
        print(f"  [{'OK' if ok else 'FALHOU'}] {os.path.basename(c):<36} {msg}")

    secao(f"Programas INVÁLIDOS ({len(INVALIDOS)})")
    for c in INVALIDOS:
        ok, msg = checar_invalido(c)
        falhas += not ok
        print(f"  [{'OK' if ok else 'FALHOU'}] {os.path.basename(c):<36} {msg}")

    secao("Testes de unidade das fases")
    suite = unittest.defaultTestLoader.loadTestsFromName("testes.test_compilador.TestFases")
    res = unittest.TextTestRunner(verbosity=1, stream=sys.stdout).run(suite)
    falhas += len(res.failures) + len(res.errors)

    print("\n" + ("TODOS OS TESTES PASSARAM" if falhas == 0 else f"{falhas} FALHA(S)"))
    return 0 if falhas == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
