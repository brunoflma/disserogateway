#!/usr/bin/env python3
'shell_seguro.py — a citação única de caminho (ou outro valor) nos comandos que o método IMPRIME.'
















































import re



FRASE_MARCADOR = ("Troque cada <marcador> pelo valor entre aspas simples; se o valor tiver apóstrofo, "
                  "escreva-o como '\\'' (no bash).")


RX_MARCADOR = re.compile(r"<(?=[^\W\d_]|\.\.\.|…)[^<>\n]*>")



_RX_DUPLA_INSEGURA = re.compile(r'[$`"]|\\\\|\\$|\\\n')


def citar(valor):
    """O valor como uma palavra do bash, literal (veja o cabeçalho do módulo)."""
    s = str(valor)
    if "'" not in s:
        return "'" + s + "'"
    if not _RX_DUPLA_INSEGURA.search(s):
        return '"' + s + '"'
    return "'" + s.replace("'", "'\\''") + "'"


_RX_APOSTROFO_PS = re.compile("(['‘’‚‛])")


def citar_powershell(valor):
    """O valor como uma palavra literal do PowerShell (veja o cabeçalho do módulo)."""
    return "'" + _RX_APOSTROFO_PS.sub(r"\1\1", str(valor)) + "'"


_RX_NU_SEGURO = re.compile(r"[A-Za-z0-9_./:@%+,=-]+")


def citar_partes(valor):
    'O valor com marcador dentro (`<pasta do caso>/CONSELHO_STATUS.json`) como UMA palavra do bash:'



    s = str(valor)
    if not RX_MARCADOR.search(s):
        return citar(s)
    out = []
    pos = 0
    for m in RX_MARCADOR.finditer(s):
        fixo = s[pos:m.start()]
        if fixo:
            out.append(fixo if _RX_NU_SEGURO.fullmatch(fixo) else citar(fixo))
        out.append(m.group(0))
        pos = m.end()
    fixo = s[pos:]
    if fixo:
        out.append(fixo if _RX_NU_SEGURO.fullmatch(fixo) else citar(fixo))
    return "".join(out)


def com_frase_marcador(texto):
    """O texto com `FRASE_MARCADOR` no fim quando ele tem marcador e ainda não traz a frase."""
    s = str(texto)
    if FRASE_MARCADOR in s or not RX_MARCADOR.search(s):
        return s
    return s.rstrip() + ("\n  " if "\n" in s.rstrip() else " ") + FRASE_MARCADOR


def codigo(comando):
    """O comando em código Markdown inline, com o delimitador que a crase do caminho não fecha."""
    s = str(comando)
    corridas = [len(m) for m in re.findall(r"`+", s)]
    if not corridas:
        return "`" + s + "`"
    cerca = "`" * (max(corridas) + 1)
    return cerca + " " + s + " " + cerca
