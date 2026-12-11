#!/usr/bin/env python3
# -*- coding: utf-8 -*-
'_rodar_hook.py — roda um gate grande como MÓDULO importado, e não pelo caminho do arquivo.'













import os
import sys

GATES = ("gate_sigilo", "gate_licenca", "gate_entrega")


def _rodar():
    nome = sys.argv[1] if len(sys.argv) > 1 else ""
    if nome not in GATES:
        sys.stderr.write(f"_rodar_hook: gate desconhecido: {nome!r}\n")
        return 1
    sys.argv = [os.path.join(os.path.dirname(os.path.abspath(__file__)), nome + ".py")] + sys.argv[2:]
    import importlib
    return importlib.import_module(nome).main()


if __name__ == "__main__":
    sys.exit(_rodar())
