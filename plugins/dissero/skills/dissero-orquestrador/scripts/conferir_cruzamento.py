#!/usr/bin/env python3
# -*- coding: utf-8 -*-
'conferir_cruzamento.py — o QUADRO DO RELATO: o que os documentos do cliente confirmam, contradizem ou não'































import json
import re
import sys
import unicodedata

NOME = "CRUZAMENTO_RELATO.md"
FORMULA = "não consta no material enviado"
SECOES = (
    ("documentos", "Documentos analisados"),
    ("linha", "Linha do tempo"),
    ("confirmam", "O que os documentos confirmam do relato"),
    ("contradizem", "O que os documentos contradizem"),
    ("sem_documento", "O que o relato afirma sem documento"),
    ("pedir", "Documentos a pedir ao cliente"),
    ("decidir", "Pontos que o advogado precisa decidir"),
)
FONTE_RX = re.compile(r"\(\s*Doc\.?\s*\d+|\bfls?\.\s*\d+|\bp\.\s*\d+|\bp[áa]gina\s+\d+|\[fonte:\s*[^\]]+\]", re.I)
DATA_RX = re.compile(r"\b\d{1,2}/\d{1,2}/\d{2,4}\b|\b\d{1,2}/\d{4}\b|\b(?:19|20)\d{2}\b")
NUMERO_RX = re.compile(r"\d")
RELATO_RX = re.compile(r"\brelat\w*|\bcliente\s+(?:diz|disse|afirm\w*|cont\w*|narr\w*|declar\w*)|"
                       r"\bsegundo o cliente\b|\bversao do cliente\b|\bnarrativa\b", re.I)


FONTE_RELATO_RX = re.compile(r"\[fonte:\s*[^\]]*\b(?:relat\w*|cliente|narrativa)\b[^\]]*\]", re.I)
ITEM_RX = re.compile(r"^(?:[-*•]|\d{1,3}[.)])\s+(\S.*)$")
PARA_RX = re.compile(r"\bpara\b|\bprova\b|\bdemonstra", re.I)

MODELO = "# Quadro do relato · <código do caso> · <dd/mm/aaaa>\n\n" + "\n\n".join(
    f"## {titulo}\n- {exemplo}" for (_c, titulo), exemplo in zip(SECOES, (
        "(Doc. 01) contrato de trabalho, assinado pelas duas partes",
        "| 03/02/2025 | admissão | (Doc. 01) |",
        "a admissão em 03/02/2025 (Doc. 01)",
        "o relato fala em horas extras duas a três vezes por semana; o holerite de março registra 4 horas no mês "
        "(Doc. 03, p. 2)",
        "que o gerente exigia permanência depois do expediente",
        "controles de ponto de 2025, para provar a jornada alegada",
        "se a ação inclui o pedido de horas extras com a prova que existe hoje",
    ))) + "\n"


def _norm(t):
    t = unicodedata.normalize("NFKD", t or "")
    return "".join(c for c in t if not unicodedata.combining(c)).casefold()


def _secoes(texto):
    """{código: corpo} das seções achadas pelo título (sem depender de acento nem de caixa)."""
    achadas = {}
    blocos = re.split(r"^##\s+", texto or "", flags=re.M)[1:]
    for b in blocos:
        titulo, _, corpo = b.partition("\n")
        for cod, t in SECOES:
            if _norm(titulo).strip().startswith(_norm(t)):
                achadas[cod] = corpo
    return achadas


def _itens(corpo):
    """Itens de lista ou linhas de tabela (sem cabeçalho nem separador)."""
    out, tabela = [], []
    for ln in (corpo or "").splitlines():
        s = ln.strip()
        m = ITEM_RX.match(s)
        if m:
            out.append(m.group(1).strip())
        elif s.startswith("|"):
            tabela.append(s)

    sep = next((i for i, s in enumerate(tabela) if re.match(r"^\|[\s:|-]+\|?$", s)), None)
    linhas = tabela[sep + 1:] if sep is not None else [s for s in tabela if not re.match(r"(?i)^\|\s*data\b", s)]
    out += [s for s in linhas if not re.match(r"^\|[\s:|-]+\|?$", s)]
    return out


def _so_formula(item):
    return _norm(item).strip(" .;:,!-") == _norm(FORMULA)


def conferir(texto):
    erros, avisos = [], []
    sec = _secoes(texto)
    for cod, titulo in SECOES:
        if cod not in sec:
            erros.append({"codigo": "secao_ausente", "secao": titulo})
            continue
        itens = _itens(sec[cod])
        if not itens and _norm(FORMULA) not in _norm(sec[cod]):
            erros.append({"codigo": "secao_vazia", "secao": titulo,
                          "detalhe": f"sem item e sem a fórmula «{FORMULA}»"})
            continue
        for it in itens:
            if _so_formula(it):
                continue
            fonte = FONTE_RX.search(it) if cod == "linha" else FONTE_RX.search(FONTE_RELATO_RX.sub("", it))
            if cod in ("confirmam", "contradizem", "linha") and not fonte:
                erros.append({"codigo": "item_sem_fonte", "secao": titulo, "item": it[:80],
                              **({"detalhe": "o relato não é fonte documental"} if FONTE_RELATO_RX.search(it) else {})})
            if cod == "linha" and not DATA_RX.search(it):
                erros.append({"codigo": "linha_do_tempo_sem_data", "secao": titulo, "item": it[:80]})
            if cod == "contradizem":
                if not RELATO_RX.search(it):
                    erros.append({"codigo": "contradicao_incompleta", "secao": titulo, "item": it[:80],
                                  "detalhe": "diga o que o relato afirma e o que o documento mostra"})
                if not NUMERO_RX.search(FONTE_RX.sub("", it)):
                    avisos.append({"codigo": "contradicao_sem_dado", "item": it[:80],
                                   "detalhe": "a diferença se diz com o número ou a data de cada lado"})
            if cod == "pedir" and not PARA_RX.search(it):
                avisos.append({"codigo": "pedido_sem_finalidade", "item": it[:80],
                               "detalhe": "diga que fato o documento provaria"})
    return {"ok": not erros, "erros": erros, "avisos": avisos}


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if argv[:1] == ["modelo"]:
        print(MODELO, end="")
        return 0
    if len(argv) != 2 or argv[0] != "conferir":
        print(json.dumps({"ok": False, "codigo": "USO_INVALIDO",
                          "uso": "conferir_cruzamento.py modelo | conferir <arquivo>"}, ensure_ascii=False))
        return 2
    try:
        with open(argv[1], encoding="utf-8") as fh:
            texto = fh.read()
    except OSError as e:
        print(json.dumps({"ok": False, "codigo": "ARQUIVO_ILEGIVEL", "erro": type(e).__name__}, ensure_ascii=False))
        return 2
    r = conferir(texto)
    print(json.dumps(r, ensure_ascii=False))
    return 0 if r["ok"] else 1


if __name__ == "__main__":
    for _fluxo_utf8 in (sys.stdout, sys.stderr):
        try:
            _fluxo_utf8.reconfigure(encoding="utf-8")
        except Exception:
            pass
    sys.exit(main())
