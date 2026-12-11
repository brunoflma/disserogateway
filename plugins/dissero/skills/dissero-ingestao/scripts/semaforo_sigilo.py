#!/usr/bin/env python3
# -*- coding: utf-8 -*-
'semaforo_sigilo.py — o SEMÁFORO de dados sensíveis de um documento, lido no computador (3.6.0, F80).'




























import json
import os
import re
import sys
import unicodedata

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
try:
    import pseudonimizar_local as _pl
except Exception:
    _pl = None

CORES = ("verde", "amarelo", "vermelho")
_PESO = {c: i for i, c in enumerate(CORES)}
SEM_LEITURA = "sem_leitura"

MIN_ALFANUM_POR_PAGINA = 200


def _sem_acento(t):
    return "".join(c for c in unicodedata.normalize("NFKD", t) if not unicodedata.combining(c))


def _rx(*partes):
    return re.compile("|".join(partes), re.I)




VERMELHO = (
    ("saude", "dado de saúde", _rx(

        r"\bcid(?!e)[\s:.-]*(?:10|11)?[\s:.-]*[a-z]\s?\d{2}(?:\.\d{1,2})?\b",
        r"\blaudos? (?:medicos?|periciais? medicos?|psiquiatric|psicologic)", r"\batestados? medicos?\b",
        r"\bprontuarios?\b", r"\brelatorios? medicos?\b", r"\bpericias? medicas?\b",
        r"\bdiagnostic[oa]s? (?:de|medic)", r"\binternac(?:ao|oes) (?:hospitalar|psiquiatric|compulsori)",
        r"\bhiv\b|\bsoropositiv|\baids\b", r"\bneoplasia\b|\bcancer\b|\boncolog|\btumor|\bquimioterap",
        r"\btranstorno (?:mental|depressiv|bipolar|de ansiedade|do espectro)", r"\bdepressao\b|\bdepressiv",
        r"\besquizofren", r"\bdependencia quimica\b", r"\bpsiquiatr\w+", r"\bgestante\b|\bgravidez\b",
        r"\bpessoa com deficiencia\b", r"\bauxilio[- ]doenca\b|\bbeneficio por incapacidade\b",
        r"\baposentadoria por invalidez\b|\binvalidez\b|\bincapacidade laboral\b",
        r"\bdoencas?\b|\benfermidades?\b", r"\bcirurgi", r"\bmedicamentos?\b|\bmedicac(?:ao|oes)\b",
        r"\bplanos? de saude\b", r"\btratamento medico\b", r"\buti\b")),
    ("crianca_adolescente", "criança ou adolescente", _rx(

        r"\b(?:a|as|da|das|na|nas|pela|pelas|uma)\s+criancas?\b", r"\b(?:o|a|os|as|do|da|dos|das)\s+adolescentes?\b",
        r"\bmenor (?:impubere|pubere|de idade|de \d{1,2} anos)", r"\binfante\b",
        r"\blei (?:n[o.º]*\s*)?8\.?069\b", r"\bestatuto da crianca")),
    ("segredo_de_justica", "segredo de justiça", _rx(
        r"\bsegredo de justica\b", r"\btramita em segredo\b", r"\bsigilo (?:processual|absoluto|judicial)\b",
        r"\bart(?:igo|\.)?\s*189\b[^.\n]{0,40}\bcpc\b")),
    ("violencia_domestica", "violência doméstica", _rx(
        r"\blei (?:n[o.º]*\s*)?11\.?340\b", r"\bmaria da penha\b", r"\bmedidas? protetivas?\b",
        r"\bviolencia domestica\b")),
    ("vida_sexual", "vida sexual, orientação sexual ou crime sexual", _rx(
        r"\borientacao sexual\b", r"\bvida sexual\b", r"\bidentidade de genero\b", r"\bhomossexual", r"\btransexual",
        r"\bestupro\b", r"\bdignidade sexual\b", r"\babuso sexual\b", r"\bassedio sexual\b")),
    ("conviccoes", "religião, origem racial ou étnica, ou opinião política", _rx(
        r"\bconvicc(?:ao|oes) religios", r"\breligiao\b", r"\borigem (?:racial|etnica)\b", r"\binjuria racial\b",
        r"\bracismo\b", r"\bopiniao politica\b", r"\bfiliac(?:ao|oes) partidaria", r"\bfiliado ao partido\b")),
    ("sindical", "filiação sindical", _rx(r"\bfiliac(?:ao|oes) sindica", r"\bsindicalizad")),
    ("genetico_biometrico", "dado genético ou biométrico", _rx(
        r"\bexame de dna\b", r"\bdados? geneticos?\b", r"\bbiometri\w+", r"\breconhecimento facial\b",
        r"\bimpress(?:ao|oes) digita")),
)


def _amarelo():
    """As categorias do amarelo: os detectores da pseudonimização (uma fonte só), quando a cópia os tem."""
    cats = []
    if _pl is not None:
        for nome, rot, attr in (("nome_rotulado", "nome de parte ou testemunha", "ROTULADO_RX"),
                                ("nome_qualificado", "nome de pessoa qualificada", "QUALIFICADO_RX"),
                                ("cpf", "CPF", "CPF_RX"), ("cnpj", "CNPJ", "CNPJ_RX"), ("rg", "RG", "RG_RX"),
                                ("pis", "PIS", "PIS_RX"), ("email", "e-mail", "EMAIL_RX"),
                                ("telefone", "telefone", "TELEFONE_RX"), ("cep", "CEP", "CEP_RX"),
                                ("endereco", "endereço", "ENDERECO_RX"), ("conta", "conta bancária", "CONTA_RX"),
                                ("nascimento", "data de nascimento", "DATA_NASC_RX")):
            rx = getattr(_pl, attr, None)
            if rx is not None:
                cats.append((nome, rot, rx))
    else:
        cats = [("cpf", "CPF", re.compile(r"(?<!\d)\d{3}\.?\d{3}\.?\d{3}-?\d{2}(?!\d)")),
                ("email", "e-mail", re.compile(r"\b[\w.%+-]+@[\w-]+(?:\.[\w-]+)*\.[a-z]{2,}\b", re.I))]
    return cats


AMARELO = _amarelo()


_PAGINA_RX = re.compile(r"^\s*(?:-{2,}|={2,}|#+)\s*p[aá]gina\s+(\d+)\b.*$", re.I | re.M)


def _paginas(texto):
    """[(número, trecho)]: pelas marcas de página, ou pela quebra de página (\\f), ou o texto inteiro como página 1."""
    marcas = list(_PAGINA_RX.finditer(texto))
    if marcas:
        out = []
        if texto[:marcas[0].start()].strip():
            out.append((1, texto[:marcas[0].start()]))
        for i, m in enumerate(marcas):
            fim = marcas[i + 1].start() if i + 1 < len(marcas) else len(texto)
            out.append((int(m.group(1)), texto[m.end():fim]))
        return out
    if "\f" in texto:
        return [(i + 1, p) for i, p in enumerate(texto.split("\f"))]
    return [(1, texto)]


_ECA_RX = re.compile(r"\bECA\b")


def avaliar_texto(texto):
    """{"cor", "categorias": [{"categoria", "rotulo", "cor", "ocorrencias", "paginas"}]}. Nunca devolve o trecho."""
    achados = {}
    for num, trecho in _paginas(texto or ""):
        plano = _sem_acento(trecho).lower()
        for nome, rot, rx in VERMELHO:
            n = len(rx.findall(plano))
            if nome == "crianca_adolescente":
                n += len(_ECA_RX.findall(trecho))
            if n:
                a = achados.setdefault(nome, {"categoria": nome, "rotulo": rot, "cor": "vermelho", "ocorrencias": 0,
                                              "paginas": []})
                a["ocorrencias"] += n
                a["paginas"].append(num)
        for nome, rot, rx in AMARELO:
            n = len(rx.findall(trecho))
            if n:
                a = achados.setdefault(nome, {"categoria": nome, "rotulo": rot, "cor": "amarelo", "ocorrencias": 0,
                                              "paginas": []})
                a["ocorrencias"] += n
                a["paginas"].append(num)
    cats = sorted(achados.values(), key=lambda a: (-_PESO[a["cor"]], -a["ocorrencias"], a["categoria"]))
    for a in cats:
        a["paginas"] = sorted(set(a["paginas"]))[:12]
    cor = max((a["cor"] for a in cats), key=_PESO.get, default="verde")
    paginas = _paginas(texto or "")
    alfanum = sum(c.isalnum() for c in (texto or ""))


    if cor == "verde" and (alfanum == 0 or (len(paginas) > 1 and alfanum < MIN_ALFANUM_POR_PAGINA * len(paginas))):
        cor = SEM_LEITURA
    return {"cor": cor, "categorias": cats}


def recomendacao(cor, categorias):
    """A frase ao advogado, em português de advogado, sem trecho do documento e sem nome de ferramenta."""
    if cor == "vermelho":
        rot = ", ".join(dict.fromkeys(a["rotulo"] for a in categorias if a["cor"] == "vermelho"))
        return (f"A leitura feita no seu computador encontrou {rot} neste documento. Recomendo anonimizar e tratar o "
                "documento como sigiloso (leitura só no computador). A decisão é sua, e a leitura automática não "
                "substitui a sua conferência.")
    if cor == SEM_LEITURA:
        return ("Este documento não tem texto que a leitura automática alcance (parece escaneado). Não consigo dizer se "
                "ele traz dado sensível: decida pelo que você sabe do documento, e trate como sigiloso na dúvida.")
    if cor == "amarelo":
        rot = ", ".join(dict.fromkeys(a["rotulo"] for a in categorias))
        return (f"A leitura feita no seu computador encontrou dados pessoais comuns ({rot}). A anonimização troca "
                "esses dados por marcadores antes da leitura.")
    return ("As regras automáticas, aplicadas no seu computador, não acharam dado pessoal neste texto. Isso não quer "
            "dizer que não haja: nome sem qualificação, manuscrito e imagem a regra não vê.")


def avaliar_arquivo(caminho):
    with open(caminho, encoding="utf-8", errors="replace") as fh:
        r = avaliar_texto(fh.read())
    r["recomendacao"] = recomendacao(r["cor"], r["categorias"])
    return r


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if not argv or any(a.startswith("-") for a in argv):
        print(json.dumps({"ok": False, "codigo": "USO_INVALIDO", "uso": "semaforo_sigilo.py <texto> [...]"},
                         ensure_ascii=False))
        return 2
    resultados = []
    for i, c in enumerate(argv, 1):
        try:
            r = avaliar_arquivo(c)
        except OSError as e:
            print(json.dumps({"ok": False, "codigo": "ARQUIVO_ILEGIVEL", "erro": type(e).__name__},
                             ensure_ascii=False))
            return 1
        r["documento"] = i
        resultados.append(r)
    cores = [r["cor"] for r in resultados]
    cor = max((c for c in cores if c in _PESO), key=_PESO.get, default="verde")
    if cor == "verde" and SEM_LEITURA in cores:
        cor = SEM_LEITURA
    print(json.dumps({"ok": True, "cor": cor, "documentos": resultados,
                      "aviso": "sugestão por leitura automática; quem decide anonimizar e o sigilo é o advogado"},
                     ensure_ascii=False))
    return 0


if __name__ == "__main__":
    for _fluxo_utf8 in (sys.stdout, sys.stderr):
        try:
            _fluxo_utf8.reconfigure(encoding="utf-8")
        except Exception:
            pass
    sys.exit(main())
