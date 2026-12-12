#!/usr/bin/env python3
# -*- coding: utf-8 -*-
'verificacao_citacoes.py — a verificação ADVERSARIAL e independente das citações da peça.'

















































import argparse
import datetime
import glob
import hashlib
import json
import os
import re
import sys
import unicodedata
from urllib.parse import urlparse

AQUI = os.path.dirname(os.path.abspath(__file__))
if AQUI not in sys.path:
    sys.path.insert(0, AQUI)



try:
    from escolha_do_metodo import _sha_texto as _sha_texto_irmao
except Exception:
    _sha_texto_irmao = None




try:
    import aval_subagentes as _aval
except Exception:
    _aval = None



try:
    import vocabulario_interno as _vocab
except Exception:
    _vocab = None



try:
    import falas_do_advogado as _falas
except Exception:
    _falas = None



from shell_seguro import citar as _q, codigo as _codigo, FRASE_MARCADOR




ARQUIVO = "VERIFICACAO_CITACOES.json"
SCHEMA = "dsr.verificacao_citacoes.v1"
TIPO_AGENTE = "dissero:verificador"
USO = "verificacao_de_citacoes"
CONSUMO = "VERIFICACAO_DE_CITACOES.jsonl"
MARCA = "[Dissero · verificador · {doc} · {k}/{n}]"
RX_MARCA = re.compile(r"\A\s*\[Dissero · verificador · ([0-9a-f]{16}) · (\d+)/(\d+)\]")



RECURSO_PAPEL = "dissero-orquestrador/references/acervo/papeis/" + "verificador" + ".md"
LIMITE_PADRAO = 30
POR_LOTE = 5
POR_LOTE_DISPOSITIVOS = 10
PARALELO = 3
MAX_RODADAS = 2
MAX_VERIFICADORES_POR_SESSAO = 16
VEREDITOS = ("CONFIRMADO", "PARCIAL", "NAO_CONFIRMADO", "INDISPONIVEL")


VEREDITO_RECUSADO = "RECUSADO"
MOTIVO_INDISPONIVEL = "fonte_indisponivel"



MOTIVO_FORA_DO_RECORTE = "fora_do_recorte"



MOTIVO_TRECHO_NAO_CONFIRMADO = "trecho_nao_confirmado"
MOTIVOS_NAO_CONFIRMADO = ("nao_encontrado", "fonte_contraria", MOTIVO_FORA_DO_RECORTE, MOTIVO_TRECHO_NAO_CONFIRMADO)
MOTIVOS_INDISPONIVEL = (MOTIVO_INDISPONIVEL, MOTIVO_FORA_DO_RECORTE)


MOTIVO_CANDIDATOS = "candidatos_multiplos"
MOTIVO_SO_EMENTA = "inteiro_teor_nao_verificado"
MOTIVOS_PARCIAL = ("", MOTIVO_CANDIDATOS, MOTIVO_SO_EMENTA)



ESTADO_TRECHO_VERIFICADO = "trecho_verificado"
ESTADO_IDENTIDADE_CONFERIDA = "identidade_conferida"
ESTADO_TEOR_FORA_DO_LOTE = "inteiro_teor_indisponivel_no_lote"
ESTADO_TRECHO_NAO_CONFIRMADO = "trecho_nao_confirmado"
ESTADO_IDENTIDADE_AMBIGUA = "identidade_ambigua"
ESTADO_FONTE_INDISPONIVEL = "fonte_indisponivel"
ESTADO_SEM_RESULTADO = "sem_resultado"
ESTADOS_CONFERENCIA = {
    ESTADO_TRECHO_VERIFICADO: ("CONFIRMADO", ("",)),
    ESTADO_IDENTIDADE_CONFERIDA: ("CONFIRMADO", ("",)),
    ESTADO_TEOR_FORA_DO_LOTE: ("PARCIAL", (MOTIVO_SO_EMENTA,)),
    ESTADO_TRECHO_NAO_CONFIRMADO: ("NAO_CONFIRMADO", (MOTIVO_TRECHO_NAO_CONFIRMADO,)),
    ESTADO_IDENTIDADE_AMBIGUA: ("PARCIAL", (MOTIVO_CANDIDATOS,)),
    ESTADO_FONTE_INDISPONIVEL: ("INDISPONIVEL", (MOTIVO_INDISPONIVEL,)),
    ESTADO_SEM_RESULTADO: ("INDISPONIVEL", (MOTIVO_FORA_DO_RECORTE,)),
}
ROTULO_ESTADO = {
    ESTADO_TRECHO_VERIFICADO: "trecho verificado no inteiro teor oficial",
    ESTADO_IDENTIDADE_CONFERIDA: "julgado conferido no inteiro teor oficial (sem trecho a conferir)",
    ESTADO_TEOR_FORA_DO_LOTE: "julgado localizado; inteiro teor indisponível neste lote",
    ESTADO_TRECHO_NAO_CONFIRMADO: "inteiro teor lido; trecho não confirmado",
    ESTADO_IDENTIDADE_AMBIGUA: "identidade ambígua (mais de um julgado casa com a citação)",
    ESTADO_FONTE_INDISPONIVEL: "fonte oficial indisponível (bloqueio ou erro temporário)",
    ESTADO_SEM_RESULTADO: "sem resultado na busca (não prova que o julgado não exista)",
}



TIPOS_EVIDENCIA = ("original_pdf", "acervo_integras", "espelho", "indice", "edicao_oficial", "texto_compilado")
EVIDENCIA_ORIGINAL = frozenset(("original_pdf", "acervo_integras"))






EVIDENCIA_POR_TIPO = {
    "julgado": frozenset(("original_pdf", "acervo_integras", "espelho", "indice", "edicao_oficial")),
    "sumula": frozenset(("edicao_oficial", "original_pdf", "indice")),
    "tema": frozenset(("edicao_oficial", "original_pdf", "acervo_integras", "indice", "espelho")),
    "dispositivo": frozenset(("texto_compilado", "edicao_oficial")),
}

SITUACOES_VIGENCIA = ("vigente", "cancelada", "revogada")
SITUACOES_FORA_DE_VIGOR = ("cancelada", "revogada")

APLICABILIDADE = "pendente"
TRECHO_MINIMO = 20
TIPOS = ("julgado", "sumula", "tema", "dispositivo")
FONTES = os.path.join(AQUI, "fontes_oficiais.json")
PECA_STATE = "PECA_STATE.json"
NOME_LEDGER = "PROVENIENCIA.jsonl"
ENV_LEDGER = "DSR_PROV_LEDGER"

FRASE_SEM_PLANO = "as citações desta minuta não passaram pela verificação independente na fonte oficial"
FRASE_TEXTO_MUDOU = ("o texto da peça mudou depois da verificação independente das citações: "
                     "as citações precisam ser verificadas de novo")
FRASE_RODADAS = ("a peça já passou por {n} rodadas de verificação independente das citações e a redação "
                 "mudou de novo em citação que teria de ser verificada outra vez: leve ao advogado {quais} "
                 "antes de redigir outra vez")
QUAIS_NAO_CONFIRMADAS = "as citações que não se confirmaram"
QUAIS_NOVAS = "as citações novas ou alteradas desta redação"
FRASE_TEXTO_ILEGIVEL = ("o texto da redação não pôde ser lido, e não há como conferir que as citações verificadas "
                        "são as da peça")
FRASE_SEM_PROVA = ("{n} sem registro de que o verificador independente foi de fato aberto para esta peça, e a "
                   "peça não é de risco baixo: a verificação precisa ser refeita por um verificador independente")
FRASE_AMBIGUA = ("{n} por um verificador aberto ao mesmo tempo que o de outra peça, sem como saber qual dos "
                 "dois foi aberto para esta, e a peça não é de risco baixo: verifique de novo os lotes desta "
                 "peça sem abrir, ao mesmo tempo, verificador de outra peça")

PROVENIENCIA_SEM_PROVA = ("nao_conferida", "ambigua")



_RX_ORGAO_LEGISLATIVO = re.compile(r"Planalto|Normas\.leg|C[âa]mara dos Deputados|Senado Federal", re.I)


class Recusa(Exception):
    """Recusa nomeada: a mensagem diz o que falta, em português."""





def _sha_texto_local(texto):


    t = re.sub(r"(?<!\d)(\d{2})-(\d{2})-(\d{4})(?!\d)", r"\1/\2/\3", str(texto or ""))
    linhas = [" ".join(l.split()) for l in t.splitlines()]
    return hashlib.sha256("\n".join(l for l in linhas if l).encode("utf-8")).hexdigest()


def sha_texto(texto):
    """sha256 hex do texto normalizado — a mesma impressão da escolha do método."""
    if _sha_texto_irmao is not None:
        return _sha_texto_irmao(texto)
    return _sha_texto_local(texto)


def _agora():
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _s(x):
    return isinstance(x, str) and bool(x.strip())






_RX_PENDENCIA = re.compile(r"==\[.*?\]==", re.S)

_TRIB_SIGLA = r"STF|STJ|TST|TSE|STM|TNU|TJDFT|TRF\s?-?\s?\d|TRT\s?-?\s?\d{1,2}|TJ-?[A-Z]{2}"

_RX_TRIB = re.compile(r"\b(" + _TRIB_SIGLA + r")\b")
_TRIB_EXTENSO = (
    (re.compile(r"supremo\s+tribunal\s+federal", re.I), "STF"),
    (re.compile(r"superior\s+tribunal\s+de\s+justi[çc]a", re.I), "STJ"),
    (re.compile(r"tribunal\s+superior\s+do\s+trabalho", re.I), "TST"),
    (re.compile(r"tribunal\s+superior\s+eleitoral", re.I), "TSE"),
    (re.compile(r"superior\s+tribunal\s+militar", re.I), "STM"),
    (re.compile(r"turma\s+nacional\s+de\s+uniformiza[çc][ãa]o", re.I), "TNU"),
)




_SIGLAS_CLASSE = (r"AgInt|AgRg|Ag-AIRR|Ag-RR|Emb-ED-RR|Emb-RR|ED-AIRR|ED-RR|EDcl|EAREsp|EREsp|AREsp|REsp|RMS|RHC|ARE|RE|ADI|"
                  r"ADC|ADO|ADPF|HC|MS|E-ED-RR|E-RR|AIRR|RRAg|RR|ROT|RO|IRDR|IAC|IRR|Rcl|AI|Ap|ApCiv|ApCrim|AC|"
                  r"AgI|EDiv|CC|PUIL")
_EXTENSO_CLASSE = (
    (r"Apela[çc][ãa]o(?:\s+C[íi]vel|\s+Criminal)?", "Ap"),
    (r"Agravo\s+de\s+Instrumento", "AI"),
    (r"Agravo\s+Interno", "AgInt"),
    (r"Agravo\s+Regimental", "AgRg"),
    (r"Agravo\s+em\s+Recurso\s+Especial", "AREsp"),
    (r"Agravo\s+em\s+Recurso\s+Extraordin[áa]rio", "ARE"),
    (r"Recurso\s+Especial", "REsp"),
    (r"Recurso\s+Extraordin[áa]rio", "RE"),
    (r"Recurso\s+Ordin[áa]rio(?:\s+Trabalhista)?", "RO"),
    (r"Recurso\s+de\s+Revista", "RR"),
    (r"Recurso\s+em\s+Mandado\s+de\s+Seguran[çc]a", "RMS"),
    (r"Recurso\s+em\s+Habeas\s+Corpus", "RHC"),
    (r"Embargos\s+de\s+Declara[çc][ãa]o", "EDcl"),
    (r"Embargos\s+de\s+Diverg[êe]ncia", "EDiv"),
    (r"Habeas\s+Corpus", "HC"),
    (r"Mandado\s+de\s+Seguran[çc]a", "MS"),
    (r"Reclama[çc][ãa]o", "Rcl"),
)


_CLASSE_UM = (r"(?:(?:" + _SIGLAS_CLASSE + r")(?!\w)(?!-(?!\s*\d))|(?i:"
              + "|".join(p for p, _ in _EXTENSO_CLASSE) + r"))")
_UFS = (r"AC|AL|AP|AM|BA|CE|DF|ES|GO|MA|MT|MS|MG|PA|PB|PR|PE|PI|RJ|RN|RS|RO|RR|SC|SP|SE|TO")
_RX_JULGADO = re.compile(


    r"(?<![\w-])(?:(?P<pref>TST)\s?-\s?)?(?P<classe>" + _CLASSE_UM + r"(?:\s+[nN][oOaA][sS]?\s+" + _CLASSE_UM
    + r")*)"


    r"(?:\s+repetitivo)?\s*(?:[:\-–]\s*)?(?P<nro>n\.?\s*[º°o]\.?\s*|N\.?\s*[º°]\.?\s*|[nN]\.?\s*(?=\d))?"
    r"(?P<num>\d[\d.\-]*\d)"


    r"(?:\s*/\s*(?P<uf>[A-Z]{2})\b|\s+(?:[-–]\s+)?(?P<uf2>" + _UFS + r")"
    r"(?=\s+\d{4}/|\s*\(\d{4}/|\s*[,;)]|\s*\.{3}|\s*\n|\s*$))?")

_RX_CNJ = re.compile(r"(?<![\d.])(\d{7}-?\d{2}\.?\d{4}\.?\d\.?\d{2}\.?\d{4})(?![\d])")
_RX_CNJ_FORMATADO = re.compile(r"\d{1,7}-\d{2}\.\d{4}\.\d\.\d{2}\.\d{4}")

_RX_CNJ_SOLTO = re.compile(r"(?<![\d.\-])(?:\d{1,7}-\d{2}\.\d{4}\.\d\.\d{2}\.\d{4}|\d{20})(?![\d])")



_UF_DO_TR = ("AC", "AL", "AP", "AM", "BA", "CE", "DF", "ES", "GO", "MA", "MT", "MS", "MG", "PA", "PB", "PR",
             "PE", "PI", "RJ", "RN", "RS", "RO", "RR", "SC", "SE", "SP", "TO")
_SUPERIOR_DO_SEGMENTO = {"1": "STF", "3": "STJ", "5": "TST", "6": "TSE", "7": "STM"}



_SEGMENTOS_DO_SUPERIOR = {"TST": {"5"}, "TSE": {"6"}, "STM": {"7"}}


def tribunal_do_cnj(numero):
    'O tribunal que o número CNJ indica, pelo segmento (J) e pelo tribunal (TR): «8.26» → TJSP,'



    d = _num_processo(numero)
    if len(d) != 20:
        return None
    j, tr = d[13], d[14:16]
    if tr == "00":
        return _SUPERIOR_DO_SEGMENTO.get(j)
    n = int(tr)
    if j == "4" and 1 <= n <= 6:
        return f"TRF{n}"
    if j == "5" and 1 <= n <= 24:
        return f"TRT{n}"
    if j in ("6", "8", "9") and 1 <= n <= len(_UF_DO_TR):
        uf = _UF_DO_TR[n - 1]
        if j == "8":
            return "TJDFT" if uf == "DF" else "TJ" + uf
        if j == "6":
            return "TRE" + uf
        return "TJM" + uf if uf in ("MG", "RS", "SP") else None
    return None


_RX_PROPRIO_PROCESSO = re.compile(
    r"(?:\ba[çc][ãa]o|\bfeito|\b(?:presentes|destes|nestes)\s+autos)\s*(?:n\.?\s*[º°o]?\.?\s*)?$", re.I)
_RX_NOS_AUTOS = re.compile(r"\bautos\s+(?:d[oa]s?\s+)?(?:processo\s+)?(?:n\.?\s*[º°o]?\.?\s*)?$", re.I)
_RX_TRATA_SE = re.compile(r"\btrata-se\s+d[oa]s?\s+(?:presente\s+)?$", re.I)


_PARTES = (r"apelante|apelad[oa]|agravante|agravad[oa]|recorrente|recorrid[oa]|embargante|embargad[oa]|"
           r"impetrante|impetrad[oa]|autor[a]?|r[ée]u|r[ée]|requerente|requerid[oa]|exequente|executad[oa]|"
           r"reclamante|reclamad[oa]|paciente|suscitante|suscitad[oa]|interessad[oa]")
_RX_LINHA_DE_PARTE = re.compile(
    r"\b(?:" + "|".join(x[0].upper() + x[1:] + "s?" for x in _PARTES.split("|"))
    + "|" + "|".join(x.upper() + "S?" for x in _PARTES.split("|"))
    + r")(?:\s*\([^)]{0,6}\))?\s*:")


_RX_MARCA_LISTA = re.compile(r"\s*(?:[-–—•●▪*]|\d{1,3}[.)]|[a-zA-Z]\))\s")




_RX_CABECALHO_ANTES = re.compile(
    r"[^a-zà-ÿ(;]*(?:(?:Processo|Autos|Proc\.)(?:\s+de\s+origem)?\s*(?:n\.?\s*[º°o]?\.?\s*|nº\s*)?)?")

_RX_CABECALHO_DEPOIS = re.compile(r"\s*(?:[-–—,.:]\s*)?(?:$|[^a-zà-ÿ();]*$)")

_TRIB_DA_CLASSE = {
    "REsp": "STJ", "AREsp": "STJ", "EREsp": "STJ", "EAREsp": "STJ", "RMS": "STJ", "PUIL": "STJ",
    "RE": "STF", "ARE": "STF", "ADI": "STF", "ADC": "STF", "ADO": "STF", "ADPF": "STF",
    "RR": "TST", "AIRR": "TST", "E-RR": "TST", "E-ED-RR": "TST", "IRR": "TST", "Ag-RR": "TST",
    "Ag-AIRR": "TST", "ED-RR": "TST", "ED-AIRR": "TST", "RRAg": "TST", "Emb-ED-RR": "TST", "Emb-RR": "TST",
}



_CLASSES_STJ_POR_TURMA = ("HC", "RHC", "AgRg", "AgInt", "EDcl", "RMS", "MS", "CC", "Rcl")

_RX_RELATOR = re.compile(
    r"\bRel(?:\.|ator|atora)\s*(?:p/\s*(?:o\s+)?ac[óo]rd[ãa]o\s*)?[:,]?\s*(?:(?:a|o)\s+)?"
    r"(?:Min(?:\.|istr[oa])|Des(?:\.|embargador[a]?)|Ju[ií]z[a]?(?:\s+Convocad[oa])?|Cons(?:\.|elheir[oa]))?\s*"
    r"(?P<nome>[A-ZÁÉÍÓÚÂÊÔÃÕÇ][\wÀ-ÿ'\-]+(?:\s+(?:d[aeo]s?\s+|e\s+)?[A-ZÁÉÍÓÚÂÊÔÃÕÇ][\wÀ-ÿ'\-]+){0,5})")
_RX_ORGAO = re.compile(
    r"\b((?:Primeira|Segunda|Terceira|Quarta|Quinta|Sexta|S[ée]tima|Oitava|Nona|D[ée]cima(?:\s+\w+)?|"
    r"\d{1,2}\s*[ªa])\s+(?:Turma|Se[çc][ãa]o|C[âa]mara)(?:\s+(?:de\s+Direito\s+\w+|C[íi]vel|Criminal|"
    r"Recursal|Especializada|Extraordin[áa]ria)){0,2}|Corte\s+Especial|Tribunal\s+Pleno|Plen[áa]rio|"
    r"[ÓO]rg[ãa]o\s+Especial|SB?DI-?[12I]{1,2})")
_DATA = r"(\d{1,2}[/-]\d{1,2}[/-]\d{2,4})"

_RX_DATA_JULG = re.compile(r"(?:\bj\.|\bjulg\.|(?<!\bem\s)\bjulgad[oa]\s+em|\bjulgamento\s+em|"
                           r"\bdata\s+d[eo]\s+julgamento)"
                           r"\s*:?\s*" + _DATA, re.I)
_RX_DATA_PUB = re.compile(r"\b(?:DJe|DJEN|DEJT|DJ|publicad[oa]\s+em|publ\.)\s*(?:de\s*)?[:,]?\s*" + _DATA)



_NUM_SUM = r"\d{1,3}(?:\.\d{3})+|\d{1,4}"

_NAO_CONTAGEM = (r"(?!\s*(?:julgados?|ac[óo]rd[ãa]os?|precedentes?|decis[õo]es|casos?|processos?|recursos?|"
                 r"dias|anos|meses|semanas|horas|vezes|parcelas|sal[áa]rios|pontos|itens|outr[oa]s)\b)")

_TRIB_COLADO = r"(?:\s*/\s*(?:STF|STJ|TST|TSE|STM|TNU)\b)?"
_LISTA_NUM = (r"(?:" + _NUM_SUM + r")(?!\d)(?:-[A-Z]\b)?" + _TRIB_COLADO
              + r"(?:\s*(?:,|e)\s*(?:n\.?\s*[º°o]?\.?\s*)?(?:"
              + _NUM_SUM + r")(?!\d)(?:-[A-Z]\b)?" + _TRIB_COLADO + _NAO_CONTAGEM + r")*")

_N_ROT = r"(?:n\.?\s*[º°o]?s?\.?\s*|nºs?\s*)"
_RX_SUMULA = re.compile(
    r"\b(?P<rot>S[úu]mulas?)\s+(?P<vinc>Vinculantes?\s+)?" + _N_ROT + r"?"
    r"(?P<lista>" + _LISTA_NUM + r")", re.I)


_RX_ENUNCIADO = re.compile(
    r"\b(?:[Ee]nunciados?|[Vv]erbetes?)\s+" + _N_ROT + r"?(?P<lista>" + _LISTA_NUM + r")\s+d[ao]s?\s+"
    r"S[úu]mula(?P<vinc>\s+Vinculante)?", re.I)
_RX_VERBETE_SUMULAR = re.compile(
    r"\b[Vv]erbetes?\s+sumular(?:es)?(?P<vinc>\s+vinculantes?)?\s+" + _N_ROT + r"?(?P<lista>" + _LISTA_NUM + r")",
    re.I)
_RX_OJ = re.compile(
    r"\b(?:OJ|Orienta[çc][ãa]o\s+Jurisprudencial)\s+(?:Transit[óo]ria\s+)?(?:n\.?\s*[º°o]?\.?\s*)?(\d{1,4})"
    r"(?:\s*,?\s*d[ao]\s+(SB?DI[-\s]?[12I]{1,2}|SDC|Tribunal\s+Pleno))?", re.I)
_RX_OJ_HIFEN = re.compile(r"\bOJ\s*-\s*(SB?DI[-\s]?[12I]{1,2}|SDC)\s*-\s*(\d{1,4})\b", re.I)


_RX_TEMA = re.compile(
    r"\bTemas?\s+(?P<qual>(?:de\s+Repercuss[ãa]o\s+Geral|Repetitivos?)\s+)?" + _N_ROT + r"?"
    r"(?P<lista>" + _LISTA_NUM + r")\b", re.I)





_RX_TRIB_LOGO_DEPOIS = re.compile(
    r"\s*,?\s*(?:(?i:d[aoe]s?\s+(?:repercuss[ãa]o\s+geral|recursos?\s+(?:especiais\s+|extraordin[áa]rios\s+)?"
    r"repetitivos?|IRR|IRDR))\s*,?\s*)?(?:(?i:d[oa]\s+(?:(?:Pleno|Plen[áa]rio)\s+d[oa]\s+)?|no\s+|pelo\s+)|/\s*|-\s*|"
    r"\(\s*)(?:" + _TRIB_SIGLA + r"|(?i:supremo\s+tribunal\s+federal|superior\s+tribunal\s+de\s+justi[çc]a|"
    r"tribunal\s+superior\s+do\s+trabalho|tribunal\s+superior\s+eleitoral|superior\s+tribunal\s+militar|"
    r"turma\s+nacional\s+de\s+uniformiza[çc][ãa]o))\b")

_CLASSES_CONTROLE = ("ADI", "ADC", "ADO", "ADPF")

_RX_CONTROLE_LISTA = re.compile(r"\b(?P<sig>ADI|ADC|ADO|ADPF)s\s+" + _N_ROT + r"?(?P<lista>" + _LISTA_NUM + r")")


class _MatchDeLista:
    """Um número da lista no plural com a cara do match de `_RX_JULGADO` (o que `_referencia` lê)."""

    def __init__(self, m, sigla, numero):
        self._m, self._g = m, {"num": numero, "classe": sigla, "uf": None, "uf2": None, "nro": None,
                               "pref": None}

    def group(self, nome=0):
        return self._g.get(nome) if isinstance(nome, str) else self._m.group(nome)

    def start(self, *a):
        return self._m.start(*a)

    def end(self, *a):
        return self._m.end(*a)


def _numeros_da_lista(lista):
    """«69, 1.046 e 1.199» → ["69", "1046", "1199"]; «10-A» → «10-A»."""
    limpa = re.sub(r"n\.?\s*[º°o]?\.?\s*(?=\d)", " ", lista)
    return [n.replace(".", "") + (f"-{l}" if l else "")
            for n, l in re.findall(r"(" + _NUM_SUM + r")(?!\d)(?:-([A-Z])\b)?", limpa)]



_NUM_ART = r"\d{1,4}(?:\.\d{3})?(?:\s*\.?\s*[º°]|\s*o(?![a-z]))?(?:-[A-Z]\b)?"
_RX_NUM_ART = re.compile(r"(\d{1,4}(?:\.\d{3})?)(?:\s*\.?\s*[º°]|\s*o(?![a-z]))?(?:-([A-Z])\b)?", re.I)


_COMPL = (r"(?:§\s*\d+\s*[º°o]?|§§\s*\d+\s*[º°o]?(?:\s*(?:,|e)\s*\d+\s*[º°o]?)*|caput|"
          r"par[áa]grafo\s+[úu]nico|inc(?:isos?|s?\.)?\s*[IVXLC]+\b|[IVXLC]+\b|"
          r"al[íi]neas?\s*[\"“'‘]?[a-z][\"”'’]?|[a-z]\)|[\"“'‘][a-z][\"”'’]|[a-z](?=\s*(?:,|e\s|d[aeo]s?\s)))")


_COMPL_PRE = (r"(?:§\s*\d+\s*[º°o]?|§§\s*\d+\s*[º°o]?(?:\s*(?:,|e)\s*\d+\s*[º°o]?)*|caput|"
              r"par[áa]grafo\s+[úu]nico|inc(?:isos?|s?\.)?\s*[IVXLC]+\b|[IVXLC]+\b|"
              r"al[íi]neas?\s*[\"“'‘]?[a-z][\"”'’]?(?:\s*(?:,|e)\s*[\"“'‘]?[a-z][\"”'’]?(?!\w))*|"
              r"[a-z]\)|[\"“'‘][a-z][\"”'’])")




_ART_ANTES_DO_COMPL = r"(?:(?:[oa]s?|pel[oa]s?|n[oa]s?)\s+(?=§|caput|par[áa]grafo|inc|al[íi]nea|[IVXLC]+\b))?"
_SEP_PRE = r"(?:\s*,\s*" + _ART_ANTES_DO_COMPL + r"|\s+e\s+" + _ART_ANTES_DO_COMPL + r"|\s+d[oa]\s+)"
_SEP_COMPL = r"(?:\s*,\s*|\s+e\s+)"
_N_LEI = r"\s*(?:n\.?\s*[º°o]?\.?\s*|nº\s*)?"
_LEIS = (

    (r"(?:(?i:c[óo]digo\s+de\s+processo\s+civil)|CPC)\s*(?:/\s*(?:19)?73|de\s+1973)", "CPC/1973"),
    (r"(?:(?i:c[óo]digo\s+civil)|CC)\s*(?:/\s*(?:19)?16|(?:de\s+)?1916)", "CC/1916"),
    (r"(?i:lei\s+complementar)" + _N_LEI + r"(\d{1,3}(?:\.\d{3})?|\d{1,4})(?:\s*/\s*\d{2,4})?", "LC"),
    (r"LC" + _N_LEI + r"(\d{1,3}(?:\.\d{3})?|\d{1,4})(?:\s*/\s*\d{2,4})?", "LC"),
    (r"(?i:decreto-lei)" + _N_LEI + r"(\d{1,2}\.\d{3}|\d{1,5})(?:\s*/\s*\d{2,4})?", "DL"),
    (r"DL" + _N_LEI + r"(\d{1,2}\.\d{3}|\d{1,5})(?:\s*/\s*\d{2,4})?", "DL"),
    (r"(?i:decreto)" + _N_LEI + r"(\d{1,2}\.\d{3}|\d{1,5})(?:\s*/\s*\d{2,4})?", "DEC"),
    (r"(?i:lei(?:\s+federal|\s+ordin[áa]ria)?)" + _N_LEI + r"(\d{1,2}\.\d{3}|\d{1,5})(?:\s*/\s*\d{2,4})?", "LEI"),
    (r"(?i:constitui[çc][ãa]o\s+(?:federal|da\s+rep[úu]blica(?:\s+federativa\s+do\s+brasil)?))(?:\s+de\s+1988)?", "CF"),
    (r"Constitui[çc][ãa]o(?!\s+(?i:estadual|do\s+estado|paulista|mineira|fluminense|ga[úu]cha))(?:\s+de\s+1988)?", "CF"),
    (r"Carta\s+(?:Magna|Pol[íi]tica|Constitucional)|Lei\s+Maior", "CF"),
    (r"(?i:(?:novo\s+)?c[óo]digo\s+de\s+processo\s+civil(?:\s+de\s+2015)?)", "CPC"),
    (r"(?i:c[óo]digo\s+de\s+processo\s+penal)", "CPP"),
    (r"(?i:c[óo]digo\s+de\s+defesa\s+do\s+consumidor)", "CDC"),
    (r"(?i:c[óo]digo\s+tribut[áa]rio\s+nacional)", "CTN"),
    (r"(?i:(?:novo\s+)?c[óo]digo\s+civil(?:\s+de\s+2002)?)", "CC"),
    (r"(?i:c[óo]digo\s+penal)", "CP"),
    (r"(?i:consolida[çc][ãa]o\s+das\s+leis\s+do\s+trabalho)", "CLT"),
    (r"Estatuto\s+da\s+Crian[çc]a\s+e\s+do\s+Adolescente", "ECA"),


    (r"Lei\s+(?:de\s+Drogas|Antidrogas)", "Lei 11343"),
    (r"Lei\s+de\s+Execu[çc][ãa]o\s+Penal|LEP", "Lei 7210"),
    (r"(?:CRFB|CF)(?:\s*/\s*(?:19)?88)?", "CF"),
    (r"(?:novo\s+)?CPC(?:\s*/\s*(?:20)?15|\s+de\s+2015)?", "CPC"),
    (r"CPP", "CPP"), (r"CDC", "CDC"), (r"CTN", "CTN"), (r"CLT", "CLT"), (r"ECA", "ECA"),
    (r"(?:novo\s+)?CC(?:\s*/\s*(?:20)?02|\s+(?:de\s+)?2002)?", "CC"), (r"CP", "CP"), (r"LINDB", "LINDB"),
    (r"LGPD", "LGPD"), (r"ADCT", "ADCT"), (r"EOAB", "EOAB"), (r"LEF", "LEF"),
)
_ALT_LEIS = "|".join("(" + p + r")(?![\w/])" for p, _ in _LEIS)
_RX_LEI = re.compile(r"(?:" + _ALT_LEIS + r")")

_RX_LEI_SOLTA = re.compile(r"(?<![\w/-])(?:" + _ALT_LEIS + r")")
_ART_NUMS = (r"(?P<art>arts?\.|artigos?)\s*(?P<nums>" + _NUM_ART + r"(?:\s*(?:,|e|a)\s*" + _NUM_ART + r")*)"
             r"(?P<seg>\s+e\s+(?:seguintes|ss\.?))?"
             r"(?P<comp>(?:" + _SEP_COMPL + _COMPL + r")*)")
_RX_DISP = re.compile(
    r"(?P<pre>(?<!\w)(?:" + _COMPL_PRE + r"(?:" + _SEP_PRE + _COMPL_PRE + r")*)\s*,?\s*d[oa]s?\s+)?"
    r"(?<![\w.])" + _ART_NUMS +
    r"\s*,?\s*(?:todos\s+|ambos\s+)?d[aoe]s?\s+(?P<mesmo>mesm[oa]\s+)?", re.I)

_RX_ART_DEPOIS_DA_LEI = re.compile(
    r"\s*,?\s*(?:(?:em\s+seus?|n[oa]s?|pel[oa]s?|segundo\s+o|conforme\s+o|consoante\s+o)\s+)?(?<![\w.])"
    + _ART_NUMS, re.I)

_RX_MESMO_DIPLOMA = re.compile(r"(?:diploma(?:\s+legal)?|c[óo]digo|estatuto|texto\s+legal)\b", re.I)

_RX_ART_SOLTO = re.compile(r"(?<![\w.])" + _ART_NUMS, re.I)
_RX_COMPL_ANTES_DO_ART = re.compile(r"(?<!\w)(" + _COMPL_PRE + r"(?:" + _SEP_PRE + _COMPL_PRE + r")*)\s*,?\s*d[oa]s?\s+\Z")

_RX_REFERENTE_DEPOIS = re.compile(r"\s*,?\s*(?:todos\s+|ambos\s+)?d[ao]s?\s+\S", re.I)



_RX_LEI_QUE_ALTERA = re.compile(
    r"(?:reda[çc][ãa]o\s+(?:dada|conferida|atribu[íi]da)\s+pel[ao]|(?:com|n[ao])\s+(?:a\s+)?(?:nova\s+|atual\s+)?"
    r"reda[çc][ãa]o\s+d[ao]|(?:alterad|inclu[íi]d|acrescid|acrescentad|introduzid|inserid|revogad|"
    r"modificad)[oa]s?\s+pel[ao]s?|ap[óo]s\s+a|antes\s+d[ao])\s*$", re.I)




_RX_LEI_DE_TEMPO = re.compile(
    r"(?:desde\s+a|a\s+partir\s+da|(?:posterior|anterior)(?:es)?\s+[àa]|"
    r"(?:com|ap[óo]s|desde|antes\s+d)\s*o\s+advento\s+da)\s*$", re.I)


def _lei_de_redacao_antes(trecho):
    """True quando o trecho termina na forma da lei que deu a redação ou marca o tempo do dispositivo."""
    return bool(_RX_LEI_QUE_ALTERA.search(trecho) or _RX_LEI_DE_TEMPO.search(trecho))

_RX_ASPAS = re.compile(r"“([^”]{%d,})”|\"([^\"]{%d,})\"|«([^»]{%d,})»" % ((TRECHO_MINIMO,) * 3))
_RX_FIM_FRASE = re.compile(r"[.!?…][\"”»')\]]*\s+(?=[A-ZÁÉÍÓÚÂÊÔÃÕÀÇ\"“«(])")
_ABREVIACOES = {"art", "arts", "n", "nº", "no", "rel", "min", "des", "inc", "al", "p", "pp", "fls", "fl",
                "cf", "v", "dr", "dra", "sr", "sra", "exmo", "exma", "ilmo", "ilma", "ss", "ed", "dje", "dj",
                "res", "proc", "rec", "cív", "civ", "ap", "emb", "ag", "agr", "publ", "sec", "vol", "ex",
                "obs", "op", "cit", "julg", "rcl", "resp", "min", "cons", "c", "pág", "pag", "loc", "nos"}


def _abreviacao(par, pos):
    m = re.search(r"([\wºª]+)$", par[:pos])
    if not m:
        return False
    w = m.group(1).lower()
    return w in _ABREVIACOES or (len(w) == 1 and not w.isdigit())


def _limites_frase(par, ini, fim):
    a = 0
    for m in _RX_FIM_FRASE.finditer(par, 0, ini):
        if m.end() <= ini and not _abreviacao(par, m.start()):
            a = m.end()
    b = len(par)
    for m in _RX_FIM_FRASE.finditer(par, fim):
        if not _abreviacao(par, m.start()):
            b = m.start() + 1
            break
    return a, b


def _paragrafos(texto):
    '[(texto normalizado, é citação em bloco?)] — blocos separados por linha em branco; título'

    texto = _RX_PENDENCIA.sub(" ", str(texto or ""))
    out = []
    for bloco in re.split(r"\n\s*\n", texto):
        linhas = [l for l in bloco.splitlines() if l.strip()]
        if not linhas:
            continue
        atual = []
        for l in linhas:
            if l.lstrip().startswith("#"):
                if atual:
                    out.append(atual)
                    atual = []
                out.append([l])
            else:
                atual.append(l)
        if atual:
            out.append(atual)
    res = []
    for linhas in out:
        citacao_bloco = all(l.lstrip().startswith(">") for l in linhas)
        limpas = [re.sub(r"^\s*>\s?", "", l) for l in linhas] if citacao_bloco else linhas


        res.append((" ".join(re.sub(r"\*+", "", " ".join(limpas)).split()), citacao_bloco))
    return res


def _tribunal_em(trecho):
    m = _RX_TRIB.search(trecho or "")
    if m:
        return re.sub(r"[\s-]", "", m.group(1)).upper()
    for rx, sigla in _TRIB_EXTENSO:
        if rx.search(trecho or ""):
            return sigla
    return None


def _ultimo_tribunal_em(trecho):
    ms = list(_RX_TRIB.finditer(trecho or ""))
    if ms:
        return re.sub(r"[\s-]", "", ms[-1].group(1)).upper()
    return _tribunal_em(trecho)




_RX_APLICACAO = re.compile(
    r"\b(?:aplic\w*|segu\w*|observ\w*|invoc\w*|adot\w*|cit\w*|mencion\w*|incid\w*|[óo]bice|fundament\w*|"
    r"contrari\w*|afast\w*|distingu\w*|super\w*|em\s+conjunto|[àa]\s+luz|com\s+base|nos\s+termos|conforme|"
    r"consoante|na\s+linha|por\s+for[çc]a)\b", re.I)


def _tribunal_sujeito(antes):
    'O tribunal citado ANTES da súmula ou do tema, na mesma frase, que é o autor dele: o último tribunal'



    t = antes or ""
    melhor = None
    for m in _RX_TRIB.finditer(t):
        melhor = (m.end(), re.sub(r"[\s-]", "", m.group(1)).upper())
    for rx, sigla in _TRIB_EXTENSO:
        for m in rx.finditer(t):
            if melhor is None or m.end() > melhor[0]:
                melhor = (m.end(), sigla)
    if melhor is None:
        return None
    meio = t[melhor[0]:]


    if len(re.findall(r"[^\W\d_]+", meio)) > 6 or _RX_APLICACAO.search(meio):
        return None
    return melhor[1]


def _sigla_da_classe(classe):
    """«AgInt no Recurso Especial» → «AgInt no REsp» (nome por extenso vira sigla, para a chave)."""
    partes = re.split(r"\s+[nN][oOaA][sS]?\s+", classe.strip())
    siglas = []
    for p in partes:
        p = " ".join(p.split())
        for padrao, sigla in _EXTENSO_CLASSE:
            if re.fullmatch(padrao, p, re.I):
                p = sigla
                break
        siglas.append(p)
    return " no ".join(siglas)


def _digitos(x):
    return re.sub(r"\D", "", str(x or ""))


def _norm_data(d):
    return d.replace("-", "/") if d else d


def _num_processo(txt):
    'Os dígitos do número do julgado; o número no padrão do CNJ sai com os 20 dígitos, com os zeros à'

    t = str(txt or "").strip()
    d = _digitos(t)
    if len(d) == 20:
        return d
    if _RX_CNJ_FORMATADO.fullmatch(t) or (
            14 <= len(d) < 20 and re.fullmatch(r"\d{2}(?:19|20)\d{2}[1-9]\d{6}", d[-13:])):
        return d.zfill(20)
    return d


def _indicador_de_julgado(frase):
    'Relator (com nome, não o «RELATOR» do endereçamento), órgão julgador ou data de julgamento ou de'

    return bool(_RX_RELATOR.search(frase) or _RX_ORGAO.search(frase) or _RX_DATA_JULG.search(frase)
                or _RX_DATA_PUB.search(frase))


def _compl_canonico(compl):
    """«inciso LV», «inc. LV» e «LV» → «lv»; «§ 2º» → «§2»; «III, “a”» e «III, alínea a» → «iii,a»."""
    s = (compl or "").lower()
    s = re.sub(r"par[áa]grafo\s+[úu]nico", "pu", s)
    s = re.sub(r"\b(?:incisos?|incs?\.?)\s*(?=[ivxlc])", "", s)
    s = re.sub(r"\bal[íi]neas?\s*", "", s)
    s = re.sub(r"(\d)\s*\.?\s*[º°o]", r"\1", s)
    s = re.sub(r"\s+e\s+", ",", s)
    s = re.sub(r"[\s.\"“”'‘’)]", "", s)
    return re.sub(r",+", ",", s).strip(",")


def _orgao_oj(orgao):
    """«SDI-1», «SBDI-1» e «SBDI-I» → «SBDI-1» (a mesma subseção)."""
    o = re.sub(r"[\s-]", "", (orgao or "").upper())
    m = re.fullmatch(r"SB?DI(1|2|I|II)", o)
    if m:
        return "SBDI-" + {"1": "1", "I": "1", "2": "2", "II": "2"}[m.group(1)]
    return " ".join((orgao or "").upper().split()) or None


def _transcricao(par, ini, fim, frase_ini, frase_fim, outros=()):
    'Trecho entre aspas atribuído à citação: o primeiro, na mesma frase, depois da citação; senão'


    outros = [(a, b) for a, b in outros if (a, b) != (ini, fim)]
    for m in _RX_ASPAS.finditer(par, fim, frase_fim + 1):
        if any(fim <= a < m.start() for a, _ in outros):
            break
        return (m.group(1) or m.group(2) or m.group(3)).strip()



    antes = [m for m in _RX_ASPAS.finditer(par, max(frase_ini - 400, 0), ini) if m.end() >= ini - 40
             and (m.start() >= frase_ini or re.fullmatch(r"[\s.,;:]*\([^()]*", par[m.end():ini]))]
    if antes:
        m = antes[-1]
        entre = any(m.end() <= a < ini for a, _ in outros)
        de_outra = any(a >= frase_ini and b <= m.start() for a, b in outros)
        if not entre and not de_outra:
            return (m.group(1) or m.group(2) or m.group(3)).strip()
    return ""


def _achados_indice(achados):
    '{chave curta: {"official_url", "syllabus_literal"}} a partir de achados.json (caminho, dict'

    if achados is None:
        return {}
    d = achados
    if isinstance(achados, str):
        try:
            with open(achados, encoding="utf-8") as fh:
                d = json.load(fh)
        except Exception:
            return {}
    lista = d.get("achados") if isinstance(d, dict) else d
    if not isinstance(lista, list):
        return {}
    idx = {}
    for a in lista:
        if not isinstance(a, dict):
            continue
        dado = {k: a.get(k) for k in ("official_url", "syllabus_literal") if _s(a.get(k))}
        if not dado:
            continue
        cit = a.get("citation") if isinstance(a.get("citation"), dict) else {}
        num = _num_processo(cit.get("case_number"))
        if len(num) >= 4:
            idx.setdefault("num:" + num, dado)
        for campo in (cit.get("identifier"), a.get("reference")):
            if not _s(campo):
                continue
            ms = _RX_SUMULA.search(campo)
            if ms:
                n = _digitos(re.split(r"\s*(?:,|e)\s*", ms.group("lista"))[0])
                idx.setdefault("sumula:" + n, dado)
            mt = _RX_TEMA.search(campo)
            if mt:
                idx.setdefault("tema:" + _digitos(_numeros_da_lista(mt.group("lista"))[0]), dado)
    return idx


def _milhar(n):
    """«1046» → «1.046», como o número se escreve na peça."""
    n = str(n or "")
    m = re.fullmatch(r"(\d+)(-[A-Z])?", n)
    if not m or len(m.group(1)) < 4:
        return n
    return "{:,}".format(int(m.group(1))).replace(",", ".") + (m.group(2) or "")


def _rotulo(c):
    r = c.get("referencia") or {}
    tipo = c.get("tipo")
    if tipo == "julgado":
        base = " ".join(x for x in (r.get("classe"), r.get("numero")) if x) or r.get("texto", "")
        return base + (f" ({r['tribunal']})" if r.get("tribunal") else "")
    if tipo == "sumula":
        nome = r.get("classe") or "Súmula"
        return f"{nome} {_milhar(r.get('numero'))}" + (f" do {r['tribunal']}" if r.get("tribunal") else "")
    if tipo == "tema":
        return f"Tema {_milhar(r.get('numero'))}" + (f" do {r['tribunal']}" if r.get("tribunal") else "")
    return " ".join((r.get("texto") or "").split()) or f"art. {r.get('artigo', '')} {r.get('lei', '')}"





_CODIGO_DA_LEI = {
    "Lei 5172": "CTN", "Lei 10406": "CC", "Lei 13105": "CPC", "Lei 8078": "CDC", "Lei 8069": "ECA",
    "Lei 5869": "CPC/1973", "Lei 3071": "CC/1916",
    "DL 5452": "CLT", "Lei 5452": "CLT", "DL 2848": "CP", "Lei 2848": "CP", "DL 3689": "CPP", "Lei 3689": "CPP",
}


def _lei_canonica(m_lei):
    """(nome canônico, texto como está): «Lei nº 8.078/1990» → «Lei 8078»; «CPC/2015» → «CPC»."""
    grupo = 1
    for padrao, sigla in _LEIS:
        g = m_lei.group(grupo)
        grupo += 1 + re.compile(padrao).groups
        if g is None:
            continue
        if sigla in ("LC", "DL", "DEC", "LEI"):
            mn = re.match(r"\D*(\d[\d.]*)", g)
            n = _digitos(mn.group(1)) if mn else ""
            if not n:
                return None, None
            nome = ("Lei" if sigla == "LEI" else sigla) + " " + n
            return _CODIGO_DA_LEI.get(nome, nome), g
        return sigla, g
    return None, None




_RX_VERBO_DE_JULGAMENTO = re.compile(
    r"\b(?:(?:des|im)?provid[oa]s?|(?:deu|negou|deram|negaram|d[áa]|nega|dar|negar)\s+(?:parcial\s+)?"
    r"provimento|reformou|reformaram|manteve|mantiveram|julgou|julgaram|decidiu|decidiram|reconheceu|"
    r"reconheceram|assentou|assentaram|firmou|firmaram|"


    r"entendeu|entenderam|concluiu|conclu[íi]ram|afastou|afastaram|acolheu|acolheram|acolhid[oa]s?|"
    r"rejeitou|rejeitaram|rejeitad[oa]s?|fixou|fixaram|prevaleceu|consignou|consignaram|conheceu|"
    r"conheceram|julgad[oa]s?)\b", re.I)

_RX_REGISTRO_STJ = re.compile(r"\s*\(\d{4}/\d{5,8}-\d\)")


def _cabecalho_posicional(par, ini, fim, formal=True, cabeca=False):
    'O número em (ini, fim) está na posição de cabeçalho do próprio processo: o parágrafo só traz,'



    em_caixa_alta = not re.search(r"[a-zà-ÿ]", re.sub(r"\bn\.?\s*[º°o]s?\.?", "", par[ini:fim]))
    depois = par[fim:]
    mr = _RX_REGISTRO_STJ.match(depois)
    if mr:
        depois = depois[mr.end():]
    return bool(formal and (em_caixa_alta or cabeca) and not _RX_MARCA_LISTA.match(par)
                and _RX_CABECALHO_ANTES.fullmatch(par[:ini]) and _RX_CABECALHO_DEPOIS.match(depois))


def _sinal_de_proprio(par, ini, fim, formal=True, cabeca=False, em_bloco=False):
    'Sinal FORTE de que o número em (ini, fim) é o do próprio processo, que vale mesmo com relator,'







    a, b = _limites_frase(par, ini, fim)
    antes = par[max(a, ini - 60):ini]
    if _RX_PROPRIO_PROCESSO.search(antes) or _RX_TRATA_SE.search(antes):
        return True
    if (re.search(r"\bdistribu[íi]d[oa]s?\b", par[fim:b], re.I)
            and not _RX_VERBO_DE_JULGAMENTO.search(par[a:b])):
        return True
    if em_bloco:
        return False
    for m in _RX_LINHA_DE_PARTE.finditer(par, max(0, ini - 120), min(len(par), fim + 200)):
        if fim <= m.start() or m.end() <= ini:

            if par.count("(", 0, m.start()) <= par.count(")", 0, m.start()):
                return True




    return _cabecalho_posicional(par, ini, fim, formal, cabeca)


def _proprio_processo(par, ini, fim, num, proprios=(), formal=True, em_bloco=False):
    'O número CNJ em (ini, fim) é o do PRÓPRIO processo, não um precedente? Com sinal forte'




    if num in proprios or _sinal_de_proprio(par, ini, fim, formal, em_bloco=em_bloco):
        return True
    a, b = _limites_frase(par, ini, fim)
    if _indicador_de_julgado(par[a:b]):
        return False
    return bool(_RX_NOS_AUTOS.search(par[max(a, ini - 60):ini]))


def _chave_propria(classe, num):
    """O número sem CNJ do próprio recurso, pela classe de base: «AgInt no AREsp» e «AREsp» são o mesmo."""
    return classe.split(" no ")[-1] + ":" + num


def _numeros_proprios(pars):
    'Os números (20 dígitos) que a peça dá como do próprio processo, com sinal forte, em qualquer'





    out = set()
    cabeca = True
    for par, em_bloco in pars:
        no_topo = cabeca
        if em_bloco or re.search(r"[a-zà-ÿ]", par):
            cabeca = False
        if em_bloco:


            continue
        julg = []
        for m in _RX_JULGADO.finditer(par):
            num = _num_processo(m.group("num"))
            if len(num) == 20:
                julg.append((m.start(), m.end()))
                classe = " ".join(m.group("classe").split())
                formal = bool(m.group("nro")) or _sigla_da_classe(classe) != classe
                if _sinal_de_proprio(par, m.start(), m.end(), formal, no_topo):
                    out.add(num)
            elif no_topo and len(num) >= 3:
                classe = " ".join(m.group("classe").split())
                formal = bool(m.group("nro")) or _sigla_da_classe(classe) != classe
                if _cabecalho_posicional(par, m.start(), m.end(), formal, cabeca=True):
                    out.add(_chave_propria(_sigla_da_classe(classe), num))
        for m in _RX_CNJ_SOLTO.finditer(par):
            if any(x <= m.start() < y for x, y in julg):
                continue
            if _sinal_de_proprio(par, m.start(), m.end(), cabeca=no_topo):
                out.add(_num_processo(m.group(0)))
    return out


def _artigos(nums):
    """«1º-A e 1º» → ["1-A", "1"]; «1.060» → ["1060"]."""
    return [n.replace(".", "") + (f"-{l.upper()}" if l else "") for n, l in _RX_NUM_ART.findall(nums)]


def _nivel_compl(tok):
    'O nível do complemento na hierarquia do artigo: 1 parágrafo (ou caput), 2 inciso, 3 alínea; None'


    t = tok.strip()
    if re.fullmatch(r"(?i:§\s*\d+\s*[º°o]?|caput|par[áa]grafo\s+[úu]nico)", t):
        return 1
    if re.fullmatch(r"(?i:inc(?:isos?|s?\.)?\s*)?[IVXLC]+", t):
        return 2
    if re.fullmatch(r"(?i:al[íi]neas?\s*)?[\"“'‘]?[a-z][\"”'’]?|[a-z]\)", t):
        return 3
    return None


def _ramos_do_compl(comp):
    '«XI, LV e LVI» → [«XI», «LV», «LVI»]; «§ 2º, I e II» → [«§ 2º, I», «§ 2º, II»]; «III, a e c» →'



    toks = [t for t in re.split(_SEP_COMPL, comp or "") if t.strip()]
    if len(toks) < 2:
        return [comp]
    niveis = [_nivel_compl(t) for t in toks]
    if any(n is None for n in niveis):
        return [comp]

    ramos, atual = [], []
    for t, n in zip(toks, niveis):
        if any(nn == n for _tt, nn in atual) or (atual and n < atual[-1][1]):
            ramos.append(atual)
            atual = [x for x in atual if x[1] < n]
        atual.append((t.strip(), n))
    ramos.append(atual)
    if len(ramos) < 2:
        return [comp]

    return [re.sub(r"(?i)\b(inc)isos\b", r"\1iso", re.sub(r"(?i)\b(al[íi]nea)s\b", r"\1", ", ".join(t for t, _n in r)))
            for r in ramos]


def _sem_artigos(s):
    """«caput e o § 1º» → «caput e § 1º»; «alínea a e pela alínea c» → «alínea a e alínea c»."""
    return re.sub(r"(,|\s+e)\s+(?:[oa]s?|pel[oa]s?|n[oa]s?)\s+(?=§|caput|par[áa]grafo|inc|al[íi]nea|[IVXLC]+\b)",
                  r"\1 ", s or "")


def _hierarquia_pre(pre_n):
    """«alínea c do inciso III» → «inciso III, alínea c» (a ordem do artigo)."""
    partes = [x.strip(" ,") for x in re.split(r"\s+d[oa]\s+", pre_n) if x.strip(" ,")]
    return ", ".join(reversed(partes)) if len(partes) > 1 else pre_n


def _compl_sob(base, novo):
    'O complemento `novo` sob o ramo de `base` acima do nível dele: base «§ 2º, I», novo «II» → «§ 2º, II»;'

    toks_n = [t for t in re.split(_SEP_COMPL, novo) if t.strip()]
    nn = _nivel_compl(toks_n[0]) if toks_n else None
    if nn is None:
        return novo.strip(" ,")
    manter = []
    for t in (t for t in re.split(_SEP_COMPL, base or "") if t.strip()):
        n = _nivel_compl(t)
        if n is None or n >= nn:
            break
        manter.append(t.strip())
    return ", ".join(manter + [novo.strip(" ,")])





_LISTA_COMPL = _COMPL_PRE + r"(?:" + _SEP_PRE + _COMPL_PRE + r")*"
_RX_COMPL_REMOTO = re.compile(
    r"\(\s*(?P<cp>" + _LISTA_COMPL + r")\s*\)"
    r"|(?<!\w)(?P<seu>(?:[Ss]eus?|[Ss]uas?)\s+)?(?P<c>" + _LISTA_COMPL + r")"
    r"(?(seu)|\s*,?\s*d[oa]s?\s+(?P<ref>(?i:mesm[oa]|referid[oa]|citad[oa])\s+(?i:artigo|dispositivo))\b)")
_RX_ROTULO_COMPL = re.compile(r"§|(?i:inc(?:isos?|s?\.)|al[íi]neas?|caput|par[áa]grafo)")


def _complementos_remotos(par, disp):
    'Os itens de dispositivo dos complementos longe do artigo (`_RX_COMPL_REMOTO`), com a lei e o artigo do'


    out = []
    for mr in _RX_COMPL_REMOTO.finditer(par):
        grupo = "cp" if mr.group("cp") else "c"
        a = mr.start(grupo)
        if any(i <= a < f for i, f, _ in disp + out):
            continue
        cru = mr.group(grupo)
        if not _RX_ROTULO_COMPL.search(cru):
            continue
        limite = _limites_frase(par, mr.start(), mr.end())[0] if grupo == "cp" else 0
        ancoras = [d for d in disp if d[1] <= mr.start() and d[0] >= limite]
        if not ancoras:
            continue
        anc = max(ancoras, key=lambda d: d[1])[2]
        novo = _hierarquia_pre(re.sub(r"\s*,?\s*d[oa]s?$", "", _sem_artigos(cru)).strip(" ,"))
        compl = _compl_sob(anc["compl"], novo)
        trecho = " ".join(par[mr.start():mr.end()].split()).strip("() ")
        for rm in _ramos_do_compl(compl):
            out.append((mr.start(), mr.end(), {"tipo": "dispositivo", "_m": None, "artigo": anc["artigo"],
                                               "lei": anc["lei"], "lei_txt": anc["lei_txt"], "compl": rm,
                                               "texto": f"{trecho} (art. {anc['artigo']}, {anc['lei_txt']})"}))
    return out





_RX_PAR_SOLTO = re.compile(r"(?<![\w§])(?P<c>§§\s*\d+\s*[º°o]?(?:\s*(?:,|e)\s*\d+\s*[º°o]?)*|§\s*\d+\s*[º°o]?)(?!\w)")
_RX_OUTRO_DOCUMENTO = re.compile(
    r"(?i:\b(?:regulamento|regimento|resolu[çc][ãa]o|decreto|portaria|contrato|estatuto|edital|cl[áa]usula|"
    r"instru[çc][ãa]o|conven[çc][ãa]o|acordo|provimento|s[úu]mula|enunciado|ementa|norma\s+coletiva|"
    r"lei\s+(?:municipal|estadual|complementar|org[âa]nica)|medida\s+provis[óo]ria)\b)")


def _paragrafos_soltos(par, disp):
    'Os itens de dispositivo do parágrafo solto (`_RX_PAR_SOLTO`), ligados ao artigo quando ele se determina'




    out = []
    aspas = [(m.start(), m.end()) for m in _RX_ASPAS.finditer(par)]
    for mp in _RX_PAR_SOLTO.finditer(par):
        a_c = mp.start("c")
        if any(i <= a_c < f for i, f, _ in disp + out):
            continue
        if any(qa <= a_c < qb for qa, qb in aspas):
            continue
        if _RX_REFERENTE_DEPOIS.match(par, mp.end()):
            continue
        a_fr, b_fr = _limites_frase(par, mp.start(), mp.end())
        antes = [d for d in disp if a_fr <= d[0] and d[1] <= mp.start()]
        depois = [d for d in disp if d[0] >= mp.end() and d[0] < b_fr]
        if antes:
            ancoras = antes
        elif depois:
            continue
        elif a_fr > 0:
            a_ant = _limites_frase(par, max(a_fr - 2, 0), max(a_fr - 1, 0))[0]
            ancoras = [d for d in disp if a_ant <= d[0] and d[1] <= a_fr]
        else:
            ancoras = []
        if len({(d[2]["lei"], d[2]["artigo"]) for d in ancoras}) != 1:
            continue


        ini_dono = max(d[1] for d in ancoras) if antes else a_fr
        if _RX_OUTRO_DOCUMENTO.search(par, ini_dono, a_c):
            continue
        anc = max(ancoras, key=lambda d: d[1])[2]
        cru = " ".join(mp.group("c").split())
        compl = _compl_sob(anc["compl"], cru)
        for rm in _ramos_do_compl(compl):
            out.append((a_c, mp.end(), {"tipo": "dispositivo", "_m": None, "artigo": anc["artigo"],
                                        "lei": anc["lei"], "lei_txt": anc["lei_txt"], "compl": rm,
                                        "texto": f"{cru} (art. {anc['artigo']}, {anc['lei_txt']})"}))
    return out


def _item_dispositivo(par, ini, fim, m, lei, lei_txt, pre=""):
    nums = _artigos(m.group("nums"))
    comp = re.sub(r"^(?:\s*,\s*|\s+e\s+)", "", m.group("comp") or "")
    pre_n = _sem_artigos((pre or "").strip(" ,"))
    pre_n = re.sub(r"\s*,?\s*d[oa]s?$", "", pre_n).strip(" ,")
    partes_pre = [x.strip(" ,") for x in re.split(r"\s+d[oa]\s+", pre_n) if x.strip(" ,")]
    if len(partes_pre) > 1:



        def _misto(seg):
            return len({n for n in (_nivel_compl(t) for t in re.split(_SEP_COMPL, seg) if t.strip())
                        if n is not None}) > 1
        pre_n = partes_pre[-1] if any(_misto(s) for s in partes_pre[:-1]) else ", ".join(reversed(partes_pre))
    compl = " ".join(x for x in (pre_n, comp.strip(" ,")) if x)
    compl = re.sub(r"\s*,?\s*d[oa]s?$", "", compl).strip(" ,")
    intervalo = re.search(r"\d\s*a\s*\d", m.group("nums"))
    texto = par[ini:fim]


    if len(nums) == 1 and not intervalo and not ((pre or "").strip(" ,") and comp.strip(" ,")) and compl:
        ramos = _ramos_do_compl(compl)
        if len(ramos) > 1:


            out = []
            for rm in ramos:
                t = texto.replace(compl, rm, 1) if compl in texto else texto
                out.append((ini, fim, {"tipo": "dispositivo", "_m": m, "artigo": nums[0], "lei": lei,
                                       "lei_txt": lei_txt, "compl": rm, "texto": t}))
            return out
    return [(ini, fim, {"tipo": "dispositivo", "_m": m, "artigo": n, "lei": lei, "lei_txt": lei_txt,
                        "compl": compl if len(nums) == 1 and not intervalo else "",
                        "texto": texto}) for n in nums]


def _achados_em(par, proprios=(), em_bloco=False, temas_conhecidos=()):
    '[(ini, fim, citação parcial)] de um parágrafo, na ordem. `proprios`: os números que a peça já deu'


    out = []
    ocupado = []

    def livre(a, b):
        return all(b <= x or a >= y for x, y in ocupado)

    for m in _RX_CONTROLE_LISTA.finditer(par):
        sigla = m.group("sig")
        for n in _numeros_da_lista(m.group("lista")):
            mm = _MatchDeLista(m, sigla, n)
            out.append((m.start(), m.end(), {"tipo": "julgado", "_m": mm, "classe": sigla, "base": sigla,
                                              "pref": None, "classe_txt": sigla}))
        ocupado.append((m.start(), m.end()))
    for m in _RX_JULGADO.finditer(par):
        if not livre(m.start(), m.end()):
            continue
        classe = _sigla_da_classe(m.group("classe"))
        num = _num_processo(m.group("num"))
        base = classe.split(" no ")[-1]


        if len(num) < (1 if base in _CLASSES_CONTROLE else 3):
            continue


        if base == "CC" and re.fullmatch(r"(?:18|19|20)\d{2}", num) and not (
                m.group("uf") or m.group("uf2") or _indicador_de_julgado(par[m.end():m.end() + 120])):
            continue
        formal = bool(m.group("nro")) or classe != " ".join(m.group("classe").split())
        if len(num) == 20 and _proprio_processo(par, m.start(), m.end(), num, proprios, formal, em_bloco):
            continue
        if len(num) < 20 and _chave_propria(classe, num) in proprios:
            continue
        out.append((m.start(), m.end(), {"tipo": "julgado", "_m": m, "classe": classe, "base": base,
                                          "pref": m.group("pref"),
                                          "classe_txt": " ".join(m.group("classe").split())}))
        ocupado.append((m.start(), m.end()))
    for m in _RX_CNJ.finditer(par):
        if not livre(m.start(), m.end()):
            continue
        a, b = _limites_frase(par, m.start(), m.end())
        if (not _indicador_de_julgado(par[a:b])
                or _proprio_processo(par, m.start(), m.end(), _num_processo(m.group(1)), proprios,
                                     em_bloco=em_bloco)):
            continue
        out.append((m.start(), m.end(), {"tipo": "julgado", "_m": m, "classe": None, "base": "cnj"}))
        ocupado.append((m.start(), m.end()))
    for rx in (_RX_SUMULA, _RX_ENUNCIADO, _RX_VERBETE_SUMULAR):
        for m in rx.finditer(par):
            if not livre(m.start(), m.end()):
                continue
            vinc = bool(m.group("vinc"))
            for n in _numeros_da_lista(m.group("lista")):
                out.append((m.start(), m.end(), {"tipo": "sumula", "_m": m, "vinc": vinc, "numero": n}))
            ocupado.append((m.start(), m.end()))
    for m in _RX_OJ.finditer(par):
        out.append((m.start(), m.end(), {"tipo": "sumula", "_m": m, "oj": True, "numero": m.group(1),
                                          "orgao": _orgao_oj(m.group(2))}))
        ocupado.append((m.start(), m.end()))
    for m in _RX_OJ_HIFEN.finditer(par):

        if livre(m.start(), m.end()):
            out.append((m.start(), m.end(), {"tipo": "sumula", "_m": m, "oj": True, "numero": m.group(2),
                                              "orgao": _orgao_oj(m.group(1))}))
            ocupado.append((m.start(), m.end()))
    julgados = [(x[1], x[2]) for x in out if x[2]["tipo"] == "julgado"]
    for m in _RX_TEMA.finditer(par):




        a_frase, _ = _limites_frase(par, m.start(), m.end())
        perto = par[m.end():m.end() + 80]
        antes = par[a_frase:m.start()]
        qual = m.group("qual") or ""

        rg = (re.search(r"repercuss", qual + perto, re.I)
              or re.search(r"repercuss[ãa]o\s+geral\b[^.;()]{0,40}\Z", par[max(a_frase, m.start() - 80):m.start()],
                           re.I))
        rep = re.search(r"repetitiv", qual + perto, re.I)



        ml_dep = _RX_TRIB_LOGO_DEPOIS.match(par, m.end())
        trib = (_tribunal_em(ml_dep.group(0)) if ml_dep else None) or (_tribunal_em(m.group("lista"))
                or ("STF" if rg else None) or _tribunal_sujeito(antes))
        if not trib:

            for j_fim, j in julgados:
                if j_fim <= m.start() and re.fullmatch(r"[\s(,\-–]*", par[j_fim:m.start()]):
                    trib = _TRIB_DA_CLASSE.get(j["base"])
        nums = _numeros_da_lista(m.group("lista"))


        if not (trib or rg or rep or (nums and all(_digitos(n) in temas_conhecidos for n in nums))):
            continue
        for n in nums:
            out.append((m.start(), m.end(), {"tipo": "tema", "_m": m, "numero": n, "trib": trib}))
        ocupado.append((m.start(), m.end()))
    disp = []
    for m in _RX_DISP.finditer(par):
        resto = par[m.end():]
        ml = _RX_LEI.match(resto)
        if ml:
            lei, lei_txt = _lei_canonica(ml)
            fim = m.end() + ml.end()
        elif m.group("mesmo") and _RX_MESMO_DIPLOMA.match(resto) and disp:

            md = _RX_MESMO_DIPLOMA.match(resto)
            lei, lei_txt = disp[-1][2]["lei"], disp[-1][2]["lei_txt"]
            fim = m.end() + md.end()
        else:
            continue
        if not lei:
            continue
        disp.extend(_item_dispositivo(par, m.start(), fim, m, lei, lei_txt, m.group("pre")))



    for ml in _RX_LEI_SOLTA.finditer(par):
        ma = _RX_ART_DEPOIS_DA_LEI.match(par, ml.end())
        if not ma:
            continue
        if any(i <= ml.start() < f or i <= ma.start("art") < f for i, f, _ in disp):
            continue
        lei, lei_txt = _lei_canonica(ml)
        if lei:
            disp.extend(_item_dispositivo(par, ml.start(), ma.end(), ma, lei, lei_txt))





    for ma in _RX_ART_SOLTO.finditer(par):
        if any(i <= ma.start("art") < f for i, f, _ in disp):
            continue
        if _RX_REFERENTE_DEPOIS.match(par, ma.end()):
            continue
        lei = lei_txt = None
        nums = _artigos(ma.group("nums"))


        mesmo = [d for d in disp if d[0] < ma.start() and len(nums) == 1 and d[2]["artigo"] == nums[0]]
        if mesmo:
            lei, lei_txt = mesmo[-1][2]["lei"], mesmo[-1][2]["lei_txt"]
        else:



            a_fr, _b = _limites_frase(par, ma.start(), ma.end())
            a_ant = _limites_frase(par, max(a_fr - 2, 0), max(a_fr - 1, 0))[0] if a_fr > 0 else a_fr
            for ml in _RX_LEI_SOLTA.finditer(par, a_ant, ma.start()):
                if _RX_LEI_QUE_ALTERA.search(par[max(0, ml.start() - 40):ml.start()]):
                    continue
                if ml.start() < a_fr and not re.fullmatch(r"\s*(?:[OoAa]s?\s+)?", par[a_ant:ml.start()]):
                    continue
                lei, lei_txt = _lei_canonica(ml)
        if lei:

            mp = _RX_COMPL_ANTES_DO_ART.search(par, 0, ma.start())
            if mp and any(i <= mp.start(1) < f for i, f, _ in disp):
                mp = None


            ini_it = mp.start(1) if mp else ma.start()
            itens = _item_dispositivo(par, ini_it, ma.end(), ma, lei, lei_txt, mp.group(1) if mp else "")
            for _i, _f, it in itens:
                it["texto"] = f"{par[mp.start(1) if mp else ma.start():ma.end()].strip(' ,')} ({lei_txt})"
                if mesmo and not it["compl"]:
                    it["compl"] = mesmo[-1][2]["compl"]
                    it["texto"] = mesmo[-1][2]["texto"]
            disp.extend(itens)
    disp.extend(_complementos_remotos(par, disp))
    disp.extend(_paragrafos_soltos(par, disp))
    out.extend(disp)
    out.sort(key=lambda x: (x[0], x[1]))
    return out


_RX_MIN = re.compile(r"\bRel(?:\.|ator|atora)\s*(?:p/\s*(?:o\s+)?ac[óo]rd[ãa]o\s*)?[:,]?\s*(?:(?:a|o)\s+)?"
                     r"Min(?:\.|istr[oa])")
_RX_SUBSECAO_TST = re.compile(r"\bSB?DI-?[12I]{1,2}\b|Subse[çc][ãa]o\s+I+\s+Especializada|"
                              r"Se[çc][ãa]o\s+(?:Especializada\s+em\s+)?Diss[íi]dios", re.I)
_RX_TURMA_STJ = re.compile(r"\b(?:Terceira|Quarta|Quinta|Sexta|[3-6]\s*[ªa])\s+Turma\b")
_RX_ORGAO_STJ = re.compile(r"\bCorte\s+Especial\b|\b(?:Primeira|Segunda|Terceira|[1-3]\s*[ªa])\s+Se[çc][ãa]o\b")


def _tribunal_do_orgao(depois, base):
    'O tribunal que o órgão e o relator da referência só deixam ser um: a SBDI-1 (ou a SDI) é do TST; com'



    t = depois or ""
    if _RX_SUBSECAO_TST.search(t):
        return "TST"
    if not _RX_MIN.search(t):
        return None
    if _RX_ORGAO_STJ.search(t):
        return "STJ"
    if base in _CLASSES_STJ_POR_TURMA and _RX_TURMA_STJ.search(t):
        return "STJ"
    return None


def _referencia(par, item, ini, fim, prox_ini, prev_fim, frase):
    a, b = frase
    tipo = item["tipo"]
    m = item["_m"]
    r = {"texto": par[ini:fim].strip()}
    if tipo == "julgado":
        fim_janela = min(x for x in (prox_ini, b, fim + 300) if x is not None)
        depois = par[fim:max(fim_janela, fim)]
        antes = par[max(prev_fim or 0, a, ini - 60):ini]





        janela = _ultimo_tribunal_em(antes) or _tribunal_em(depois)
        num_cnj = m.group("num") if item["classe"] else m.group(1)
        do_cnj = tribunal_do_cnj(num_cnj)
        d_cnj = _num_processo(num_cnj)
        sup = janela if (janela and len(d_cnj) == 20
                         and d_cnj[13] in _SEGMENTOS_DO_SUPERIOR.get(janela, ())) else None
        trib = (_TRIB_DA_CLASSE.get(item["base"]) or ("TST" if item.get("pref") else None)
                or sup or do_cnj or janela

                or ("STJ" if item["classe"] and _RX_REGISTRO_STJ.match(par[fim:]) else None)
                or _tribunal_do_orgao(depois, item["base"]))
        if item["classe"]:
            r["classe"] = item["classe_txt"]
            uf = m.group("uf") or m.group("uf2")
            r["numero"] = m.group("num") + (f"/{uf}" if uf else "")
        else:
            r["numero"] = m.group(1)
        if trib:
            r["tribunal"] = trib
        mr = _RX_RELATOR.search(depois)
        if mr:
            r["relator"] = mr.group("nome").strip()
        mo = _RX_ORGAO.search(depois)
        if mo:
            r["orgao"] = " ".join(mo.group(1).split())
        mj = _RX_DATA_JULG.search(depois)
        if mj:
            r["data_julgamento"] = _norm_data(mj.group(1))
        mp = _RX_DATA_PUB.search(depois)
        if mp:
            r["data_publicacao"] = _norm_data(mp.group(1))
        num = _num_processo(r["numero"].split("/")[0])


        cnj = len(num) == 20
        chave = ("julgado:cnj:" + num) if (cnj or not item["classe"]) else f"julgado:{item['classe'].lower()}:{num}"
        return r, chave, num
    if tipo == "sumula":
        if item.get("oj"):
            r["classe"] = "OJ"
            r["numero"] = item["numero"]
            r["tribunal"] = "TST"
            if item.get("orgao"):
                r["orgao"] = item["orgao"]
            return r, f"oj:{item['numero']}:{(item.get('orgao') or '').replace(' ', '')}", item["numero"]
        perto = par[m.end():m.end() + 40]


        antes = par[max(prev_fim or 0, a):ini]
        trib = "STF" if item["vinc"] else (_tribunal_em(perto) or _tribunal_em(m.group("lista"))
                                           or _tribunal_sujeito(antes))
        r["classe"] = "Súmula Vinculante" if item["vinc"] else "Súmula"
        r["numero"] = item["numero"]
        if trib:
            r["tribunal"] = trib
        return r, f"sumula:{'sv' if item['vinc'] else 's'}:{item['numero']}:{trib or '?'}", item["numero"]
    if tipo == "tema":
        r["numero"] = item["numero"]
        if item.get("trib"):
            r["tribunal"] = item["trib"]
        return r, f"tema:{item['numero']}:{item.get('trib') or '?'}", item["numero"]
    r["lei"] = item["lei"]
    r["artigo"] = item["artigo"]
    r["texto"] = " ".join(item["texto"].split())
    if item["compl"]:
        r["complemento"] = item["compl"]
    compl = _compl_canonico(item["compl"])
    return r, f"dispositivo:{item['lei'].lower().replace(' ', '')}:{item['artigo'].lower()}:{compl}", item["artigo"]





_RX_RITO_ANTES = re.compile(
    r"(?i:\b(?:sob|segundo|conforme|n[oa]s?|pel[oa]s?|de\s+acordo\s+com)\s+(?:[oa]s?\s+)?"
    r"(?:rito|sistem[áa]tica|regime|procedimento|moldes)\s+"
    r"(?:d[oa]s?\s+(?:recursos?\s+)?(?:especiais\s+|extraordin[áa]rios\s+)?repetitivos?\s*,?\s*)?"
    r"(?:(?:previst|disciplinad|regulad|estabelecid)[oa]s?\s+n[oa]s?\s+|d[oa]s?\s+))\Z")




_RX_FRASE_DE_JULGADO = re.compile(
    r"(?i:\bjulgad|\bjulgament|\bjulgou\b|repetitiv|\btemas?\b|ac[óo]rd[ãa]o|precedente|\bassentou\b|\bfirmou\b|"
    r"\bfixou\b|\btese\b)")
_RX_FRASE_APLICA = re.compile(
    r"(?i:\brequer\w*|\bpede\b|\bpedem\b|\bpostul\w+|\bpleite\w+|\baplica-se\b|\baplicam-se\b|\bincide\b|"
    r"\bincidem\b|\bdeve\s+ser\b|\bdevem\s+ser\b|\bimp[õo]e-se\b|\bfixa-se\b)")
CONTEXTO_HISTORICO = "citado como rito do julgado; não aplicado como vigente"


def _contexto_historico(par, ini, item, frase):
    'O contexto da ocorrência do dispositivo citado como rito do julgado (`_RX_RITO_ANTES` logo antes dele,'

    if item.get("tipo") != "dispositivo" or not _RX_RITO_ANTES.search(par[max(0, ini - 90):ini]):
        return None
    texto_frase = par[frase[0]:frase[1]]
    if _RX_FRASE_DE_JULGADO.search(texto_frase) and not _RX_FRASE_APLICA.search(texto_frase):
        return CONTEXTO_HISTORICO
    return None


def extrair(texto, achados=None):
    'As citações da peça, deduplicadas: mesma referência em vários parágrafos é UMA citação com'


    return _extrair(texto, achados)[0]




_RX_PARENTESE_DO_ENUNCIADO = re.compile(r"(?:\s+d[aoe]s?\s+[^()\d\"“«]{0,40}?)?\s*\(\s*[^()\"“«]{0,30}\Z")


def _subordinados(par, itens):
    '{índice do julgado: índice da súmula ou do tema} para o julgado que está no parêntese logo depois'

    out = {}
    for j in range(1, len(itens)):
        ini_j, _f, it = itens[j]
        if it["tipo"] != "julgado":
            continue
        k = j - 1
        if itens[k][2]["tipo"] not in ("tema", "sumula"):
            continue
        if itens[k][1] <= ini_j and _RX_PARENTESE_DO_ENUNCIADO.match(par[itens[k][1]:ini_j]):
            out[j] = k
    return out


def _filtrar_transcricao(par, em_bloco, itens, apos_dois_pontos):
    '(itens que valem, trechos cobertos). Citação de DENTRO de uma transcrição atribuída a outra citação'





    cobertos = [(a, b) for a, b, _ in itens]
    aspas = [(m.start(), m.end()) for m in _RX_ASPAS.finditer(par)]

    def dentro(a, b):
        return any(qa <= a and b <= qb for qa, qb in aspas)

    fora = [x for x in itens if not dentro(x[0], x[1])]
    descartados = []
    if fora and len(fora) < len(itens):

        descartados = [x + (next(qa for qa, qb in aspas if qa <= x[0] and x[1] <= qb),)
                       for x in itens if dentro(x[0], x[1])]
        itens = fora
    if fora:
        cobertos.extend(aspas)
    if em_bloco and apos_dois_pontos:
        itens = [x for x in itens if x[2]["tipo"] == "julgado"]
        cobertos.append((0, len(par)))
    elif em_bloco and itens and itens[-1][2]["tipo"] == "julgado":

        corte = par.rfind("(", 0, itens[-1][0])
        if corte >= TRECHO_MINIMO and re.fullmatch(r"[^()]*\)[\s.]*", par[itens[-1][1]:]):
            itens = [x for x in itens if x[2]["tipo"] == "julgado" or x[1] > corte]
            cobertos.append((0, corte))
    return itens, cobertos, descartados


def _itens_da_peca(pars, proprios, temas_conhecidos):
    '[(itens que valem, trechos cobertos, itens tirados de dentro das aspas)] por parágrafo'

    out = []
    anterior_com_dois_pontos = False
    for par, em_bloco in pars:
        itens = _achados_em(par, proprios, em_bloco, temas_conhecidos)
        apos = em_bloco and anterior_com_dois_pontos
        itens, cobertos, descartados = _filtrar_transcricao(par, em_bloco, itens, apos)
        out.append((itens, cobertos, descartados))
        if not em_bloco:
            anterior_com_dois_pontos = bool(itens) and par.rstrip().endswith(":")
    return out


def _extrair(texto, achados=None):
    '(citações, trechos que parecem citação e não foram reconhecidos): `extrair` e a rede de'

    idx = _achados_indice(achados)
    pars = _paragrafos(texto)
    proprios = _numeros_proprios(pars)


    temas = set()
    for par, em_bloco in pars:
        for _a, _b, it in _achados_em(par, proprios, em_bloco):
            if it["tipo"] == "tema":
                temas.add(_digitos(it["numero"]))
    por_par = _itens_da_peca(pars, proprios, temas)
    por_chave = {}
    ordem = []
    for i, (par, em_bloco) in enumerate(pars):
        itens = por_par[i][0]
        spans = [(x[0], x[1]) for x in itens]
        subs = _subordinados(par, itens)
        prev_fim = None
        for j, (ini, fim, item) in enumerate(itens):
            prox_ini = itens[j + 1][0] if j + 1 < len(itens) and itens[j + 1][0] >= fim else None
            frase = _limites_frase(par, ini, fim)
            ref, chave, num = _referencia(par, item, ini, fim, prox_ini, prev_fim, frase)
            prev_fim = fim
            if j in subs:

                transc = ""
            else:
                meus = {(itens[x][0], itens[x][1]) for x, k in subs.items() if k == j}
                transc = _transcricao(par, ini, fim, frase[0], frase[1], [s for s in spans if s not in meus])
            if not transc and em_bloco and item["tipo"] != "dispositivo" and j not in subs:

                corte = par.rfind("(", 0, ini)
                antes = par[:corte if corte > 0 else ini].strip(" \"“”«»")
                if len(antes) >= TRECHO_MINIMO:
                    transc = antes




            subs_spans = {(itens[x][0], itens[x][1]) for x in subs}
            ultima = j not in subs and not any(a >= fim for a, _ in spans
                                               if (a, _) != (ini, fim) and (a, _) not in subs_spans)



            def _transcreve(k):
                return not por_par[k][0] or (pars[k][1] and not em_bloco)
            if (not transc and item["tipo"] != "dispositivo" and ultima and par.rstrip().endswith(":")
                    and i + 1 < len(pars) and _transcreve(i + 1)):
                seg, bloco = pars[i + 1]
                partes = [seg.strip(" \"“”«»")]
                k = i + 2
                while (bloco and k < len(pars) and pars[k][1]
                       and _transcreve(k)):
                    partes.append(pars[k][0].strip(" \"“”«»"))
                    k += 1
                cand = "\n".join(x for x in partes if x)
                if (bloco or seg[:1] in "\"“«") and len(partes[0]) >= TRECHO_MINIMO:
                    transc = cand
            oc = {"paragrafo": par, "frase": par[frase[0]:frase[1]].strip()}
            ctx = _contexto_historico(par, ini, item, frase)
            if ctx:
                oc["contexto"] = ctx


            viz = [_vizinhanca_do_julgado(pars, por_par, i)] if item["tipo"] == "julgado" else []
            if chave not in por_chave:
                c = {"tipo": item["tipo"], "chave": chave, "referencia": ref, "transcricao": transc,
                     "ocorrencias": [oc], "_num": num, "_viz": viz}
                por_chave[chave] = c
                ordem.append(chave)
            else:
                c = por_chave[chave]
                for k, v in ref.items():
                    c["referencia"].setdefault(k, v)
                if not c["transcricao"] and transc:
                    c["transcricao"] = transc
                if oc not in c["ocorrencias"]:
                    c["ocorrencias"].append(oc)
                c.setdefault("_viz", []).extend(viz)



    for chave in list(ordem):
        if chave.endswith(":?") and chave.startswith(("sumula:", "tema:")):
            prefixo = chave[:-1]
        elif chave.startswith("oj:") and chave.endswith(":"):
            prefixo = chave
        else:
            continue
        irmas = [k for k in ordem if k != chave and k.startswith(prefixo)]
        if len(irmas) == 1:
            alvo = por_chave[irmas[0]]
            for oc in por_chave[chave]["ocorrencias"]:
                if oc not in alvo["ocorrencias"]:
                    alvo["ocorrencias"].append(oc)
            if not alvo["transcricao"]:
                alvo["transcricao"] = por_chave[chave]["transcricao"]
            ordem.remove(chave)
            del por_chave[chave]
    out = []
    for n, chave in enumerate(ordem, 1):
        c = por_chave[chave]
        num = c.pop("_num")
        viz = c.pop("_viz", None) or []
        ach = None
        if c["tipo"] == "julgado":
            ach = idx.get("num:" + _digitos(num))
        elif c["tipo"] in ("sumula", "tema"):
            ach = idx.get(f"{c['tipo']}:{_digitos(num)}")
        res = {"id": f"C{n:02d}", "tipo": c["tipo"], "chave": chave, "referencia": c["referencia"],
               "transcricao": c["transcricao"], "ocorrencias": c["ocorrencias"]}
        if c["tipo"] == "julgado" and viz:
            res["vizinhanca"] = {"alem_da_tese": any(x["alem_da_tese"] for x in viz),
                                 "bloco": any(x["bloco"] for x in viz),
                                 "aspas": [a for x in viz for a in x["aspas"]]}
        if ach:
            res["achado"] = ach
        out.append(res)
    leis = {(c["referencia"].get("lei") or "") for c in out if c["tipo"] == "dispositivo"}
    return out, _nao_reconhecidas(pars, por_par, proprios, leis) + _de_dentro_das_aspas(pars, por_par, por_chave)


def _de_dentro_das_aspas(pars, por_par, por_chave):
    '[{"trecho", "frase"}] das citações tiradas de dentro das aspas (`_filtrar_transcricao`) que não'




    out = []
    vistos = set()
    for (par, em_bloco), (itens, _cob, descartados) in zip(pars, por_par):
        if em_bloco:

            continue
        for ini, fim, item, qa in descartados:
            frase = _limites_frase(par, ini, fim)
            if any(frase[0] <= a and b <= qa for a, b, _it in itens):


                continue
            ref, chave, _num = _referencia(par, item, ini, fim, None, None, frase)
            if chave in por_chave:
                continue
            if chave.endswith(":?") and any(k.startswith(chave[:-1]) for k in por_chave):
                continue
            trecho = " ".join(str(ref.get("texto") or par[ini:fim]).split())[:80].rstrip(" ,.")
            f = " ".join(par[frase[0]:frase[1]].split())
            if (trecho, f) in vistos:
                continue
            vistos.add((trecho, f))
            out.append({"trecho": trecho, "frase": f})
    return out





_RX_PARECE_CITACAO = re.compile(
    r"(?P<art>(?i:\barts?\.\s*\d|\bartigos?\s+\d))"
    r"|(?P<sum>(?i:\bs[úu]mulas?\s+(?:vinculantes?\s+)?(?:n\.?\s*[º°o]?s?\.?\s*)?\d))"
    r"|(?P<enun>(?i:\b(?:enunciado|verbete)s?\s+(?:sumular(?:es)?\s+)?(?:n\.?\s*[º°o]?\.?\s*)?\d))"
    r"|(?P<tema>\b(?:Temas?|TEMAS?)\s+(?:(?i:de\s+repercuss[ãa]o\s+geral|repetitivos?)\s+)?"
    r"(?:n\.?\s*[º°o]?s?\.?\s*)?\d)"
    r"|(?P<oj>(?i:\b(?:OJ|orienta[çc][ãa]o\s+jurisprudencial)\s*-?\s*(?:transit[óo]ria\s+)?"
    r"(?:n\.?\s*[º°o]?\.?\s*)?(?:SB?DI[-\s]?[12I]{1,2}\s*-\s*|SDC\s*-\s*)?\d))"
    r"|(?P<classe>(?<![\w-])(?P<sig>" + _SIGLAS_CLASSE + r")(?!\w)\s*[-:]?\s*(?:n\.?\s*[º°o]?\.?\s*)?"
    r"(?P<n>\d[\d.\-/]*\d|\d))"
    r"|(?P<lei>(?i:\b(?:lei(?:\s+complementar)?|decreto-lei|decreto|LC)\s*(?:n\.?\s*[º°o]?\.?\s*|nº\s*)?\d))"



    r"|(?P<compl>(?<!\w)(?:(?i:incisos?)\s+[IVXLC]+(?!\w)|§§?\s*\d|(?i:al[íi]neas?)\s+[\"“'‘]?[a-z][\"”'’]?(?!\w)"
    r"|(?i:caput)(?!\w)))")

_RX_REFERENCIA_SOLTA = re.compile(r"\s*,?\s*d[aoe]s?\s+(?:(?:[A-ZÀ-Ý][\wÀ-ÿ.\-]*|d[aeo]s?|n\.?\s*[º°o]|nº|"
                                  r"[\d][\d./]*)\s*){1,6}")
FRASE_NAO_RECONHECIDA = ("trecho que parece citação e não foi verificado: «{t}», na frase «{f}»; confira a "
                         "citação na fonte oficial antes do protocolo")
MAX_AVISOS_NAO_RECONHECIDAS = 12


def _leis_de_redacao(pars, por_par, leis):
    '({(índice do parágrafo, início da lei)}, {lei canônica}): a lei citada só como a que deu a redação'




    pos, nomes = set(), set()
    for n_par, ((par, _bloco), (itens, _cob, _desc)) in enumerate(zip(pars, por_par)):
        achadas = list(_RX_LEI_SOLTA.finditer(par))
        for ml in achadas:
            if not _lei_de_redacao_antes(par[max(0, ml.start() - 50):ml.start()]):
                continue
            lei = _lei_canonica(ml)[0]
            if not lei:
                continue
            a, b = _limites_frase(par, ml.start(), ml.end())
            com_disp = any(it["tipo"] == "dispositivo" and a <= ini < b for ini, _f, it in itens)
            sujeito = any(a <= ms.start() < ml.start() and _lei_canonica(ms)[0] in leis
                          and not _lei_de_redacao_antes(par[max(0, ms.start() - 50):ms.start()])
                          for ms in achadas)
            if com_disp or sujeito:
                pos.add((n_par, ml.start()))
                nomes.add(lei)
    return pos, nomes


def _nao_reconhecidas(pars, por_par, proprios, leis):
    '[{"trecho", "frase"}] do que parece citação (`_RX_PARECE_CITACAO`) fora de toda citação extraída e'



    out = []
    vistos = set()






    redacao, leis_red = _leis_de_redacao(pars, por_par, leis)
    for n_par, ((par, _bloco), (_itens, cobertos, _desc)) in enumerate(zip(pars, por_par)):
        for m in _RX_PARECE_CITACAO.finditer(par):
            if any(a <= m.start() < b for a, b in cobertos):
                continue
            if (n_par, m.start()) in redacao:
                continue
            if m.group("classe"):
                num = _num_processo(m.group("n"))
                base = m.group("sig")
                if (num in proprios or _chave_propria(base, num) in proprios
                        or len(num) < (1 if base in _CLASSES_CONTROLE else 3)
                        or (base == "CC" and re.fullmatch(r"(?:18|19|20)\d{2}", num))):
                    continue
            if m.group("lei"):
                ml = _RX_LEI_SOLTA.match(par, m.start())
                lei = _lei_canonica(ml)[0] if ml else None
                if lei and (lei in leis or (lei in leis_red and _lei_de_redacao_antes(
                        par[max(0, m.start() - 50):m.start()]))):
                    continue
            a, b = _limites_frase(par, m.start(), m.end())
            frase = " ".join(par[a:b].split())
            fim = m.end()
            ml = _RX_LEI_SOLTA.match(par, m.start()) if m.group("lei") else None
            ma = _RX_ART_SOLTO.match(par, m.start()) if m.group("art") else None
            if ml:
                fim = ml.end()
            elif ma:

                mr = _RX_REFERENCIA_SOLTA.match(par, ma.end())
                fim = mr.end() if mr else ma.end()
            else:
                mr = re.match(r"[\d.\-/]*(?:\s*/\s*[A-Z]{2}\b)?", par[fim:])
                fim += mr.end() if mr else 0
            trecho = " ".join(par[m.start():fim].split())[:80].rstrip(" ,.")
            if (trecho, frase) in vistos:
                continue
            vistos.add((trecho, frase))
            out.append({"trecho": trecho, "frase": frase})
    return out


def nao_reconhecidas(texto):
    """Os trechos de `texto` que parecem citação e não viraram citação extraída (`_nao_reconhecidas`)."""
    return _extrair(texto)[1]


def _frases_nao_reconhecidas(itens):
    """As pendências, em frase de advogado, dos trechos que parecem citação e não foram verificados."""
    itens = [x for x in itens or [] if isinstance(x, dict) and _s(x.get("trecho"))]
    out = []
    for x in itens[:MAX_AVISOS_NAO_RECONHECIDAS]:
        f = " ".join(str(x.get("frase") or "").split())
        out.append(FRASE_NAO_RECONHECIDA.format(t=x["trecho"], f=_cortar(f, 220)))
    if len(itens) > MAX_AVISOS_NAO_RECONHECIDAS:
        n = len(itens) - MAX_AVISOS_NAO_RECONHECIDAS
        out.append(f"mais {n} trechos que parecem citação não foram verificados; confira-os na fonte oficial "
                   "antes do protocolo" if n > 1 else "mais 1 trecho que parece citação não foi verificado; "
                   "confira-o na fonte oficial antes do protocolo")
    return out





def _caminho_plano(pasta):
    return os.path.join(pasta, ARQUIVO)


def _ler_plano(pasta):
    """(plano | None, erro | None). Arquivo ausente: (None, None)."""
    p = _caminho_plano(pasta)
    if not os.path.isfile(p):
        return None, None
    try:
        with open(p, encoding="utf-8") as fh:
            d = json.load(fh)
    except Exception as e:
        return None, f"o registro da verificação das citações ({p}) está ilegível: {e}"
    if not isinstance(d, dict) or d.get("schema") != SCHEMA:
        return None, f"o registro da verificação das citações ({p}) não é do formato esperado"
    return d, None


def _gravar_plano(pasta, plano):
    p = _caminho_plano(pasta)
    with open(p + ".parcial", "w", encoding="utf-8", newline="\n") as fh:
        json.dump(plano, fh, ensure_ascii=False, indent=2)
        fh.write("\n")
    os.replace(p + ".parcial", p)
    return p


def _norm(s):
    return " ".join(str(s or "").split())


def _assinatura(c):
    'O que o verificador julgou: cada ocorrência inteira (o parágrafo E a frase, porque o pedido'


    occ = sorted((_norm(o.get("paragrafo")), _norm(o.get("frase")))
                 for o in c.get("ocorrencias") or [] if isinstance(o, dict))
    return occ, _norm(c.get("transcricao"))


def _priorizar(cits, limite):
    '(verificar, excedentes): julgado, súmula e tema antes de dispositivo; entre dispositivos, os'

    prec = [c for c in cits if c["tipo"] != "dispositivo"]
    disp = sorted((c for c in cits if c["tipo"] == "dispositivo"), key=lambda c: -len(c["ocorrencias"]))
    ordem = prec + disp
    return ordem[:limite], ordem[limite:]


def _lotes(cits):
    lotes = []
    grupos = {}
    ordem_trib = []
    for c in cits:
        if c["tipo"] == "dispositivo":
            continue
        t = (c.get("referencia") or {}).get("tribunal") or ""
        if t not in grupos:
            grupos[t] = []
            ordem_trib.append(t)
        grupos[t].append(c["id"])
    for t in ordem_trib:
        ids = grupos[t]
        for i in range(0, len(ids), POR_LOTE):
            lotes.append({"tipo": "precedentes", "tribunal": t or None, "ids": ids[i:i + POR_LOTE]})
    disp = [c["id"] for c in cits if c["tipo"] == "dispositivo"]
    for i in range(0, len(disp), POR_LOTE_DISPOSITIVOS):
        lotes.append({"tipo": "dispositivos", "tribunal": None, "ids": disp[i:i + POR_LOTE_DISPOSITIVOS]})
    tipo_de = {c["id"]: c["tipo"] for c in cits}
    for k, l in enumerate(lotes, 1):
        l["k"] = k
        l["modelo"] = _modelo_do_lote(tipo_de.get(i) for i in l["ids"])
    return lotes






MODELO_LEVE, MODELO_FORTE = "sonnet", "opus"
_TIPOS_DO_LEVE = frozenset(("dispositivo", "sumula"))


def _modelo_do_lote(tipos):
    tipos = [t for t in tipos]
    return MODELO_LEVE if tipos and all(t in _TIPOS_DO_LEVE for t in tipos) else MODELO_FORTE


def modelo_do_lote(plano, lote):
    'O modelo do lote, sempre recalculado pelos tipos das citações do plano (o plano gravado antes do campo'


    tipo_de = {c.get("id"): c.get("tipo") for c in plano.get("citacoes") or [] if isinstance(c, dict)}
    calculado = _modelo_do_lote(tipo_de.get(i) for i in lote.get("ids") or [])
    return MODELO_FORTE if MODELO_FORTE in (calculado, lote.get("modelo")) else calculado


def _rodadas_gastas(plano):
    'Quantas rodadas de verificação já se gastaram até este plano, inclusive: as gastas antes dele'

    if not isinstance(plano, dict):
        return 0
    antes = plano.get("rodadas_gastas_antes")
    if not isinstance(antes, int) or isinstance(antes, bool):
        antes = max(int(plano.get("rodada") or 1) - 1, 0)
    return antes + (1 if plano.get("devolucoes") else 0)


def planejar(pasta, texto, arquivo_texto, achados=None, limite=LIMITE_PADRAO, agora=None):
    'Extrai, prioriza, monta os lotes e grava ARQUIVO na pasta da peça. Mesma redação já'



    if not os.path.isdir(pasta or ""):
        raise Recusa(f"a pasta da peça não existe: {pasta}")
    try:
        limite = int(limite)
    except (TypeError, ValueError):
        raise Recusa("o limite de citações tem de ser um número inteiro")
    if limite < 1:
        raise Recusa("o limite de citações tem de ser ao menos 1")
    agora = agora or _agora()
    sha = sha_texto(texto)
    cits, nao_rec = _extrair(texto, achados)
    anterior, erro = _ler_plano(pasta)
    if erro:
        raise Recusa(erro + "; confira o arquivo antes de planejar de novo")
    if anterior is not None and anterior.get("redacao_sha") == sha:
        anterior["gravado"] = True
        return anterior
    if not cits:
        return {"schema": SCHEMA, "estado": "sem_citacoes", "redacao_sha": sha, "citacoes": [], "lotes": [],
                "nao_reconhecidas": nao_rec, "gravado": False}
    rodada = 1
    historico = []
    carregados = {}
    if anterior is not None:
        historico = list(anterior.get("rodadas_anteriores") or [])
        vered_ant = {i: v for i, v in (anterior.get("vereditos") or {}).items() if isinstance(v, dict)}
        agentes_ant = sorted({str(x.get("agente_id")) for x in (anterior.get("devolucoes") or {}).values()
                              if isinstance(x, dict) and _s(x.get("agente_id"))}
                             | {str(v.get("agente_id")) for v in vered_ant.values() if _s(v.get("agente_id"))})
        historico.append({"rodada": anterior.get("rodada"), "redacao_sha": anterior.get("redacao_sha"),
                          "planejado_em": anterior.get("planejado_em"),
                          "vereditos": {i: v.get("veredito") for i, v in vered_ant.items()},
                          "agentes": agentes_ant})
        velhas = {c["chave"]: c for c in anterior.get("citacoes") or [] if isinstance(c, dict) and c.get("chave")}
        for c in cits:
            v = velhas.get(c["chave"])
            if not v:
                continue
            ve = vered_ant.get(v.get("id"))
            if (isinstance(ve, dict) and ve.get("veredito") == "CONFIRMADO" and not _s(ve.get("integridade"))
                    and _assinatura(v) == _assinatura(c)):
                novo = dict(ve)
                novo["id"] = c["id"]
                novo["carregado_da_rodada"] = ve.get("carregado_da_rodada") or anterior.get("rodada") or 1
                carregados[c["id"]] = novo
    pendentes = [c for c in cits if c["id"] not in carregados]
    verificar, excedentes = _priorizar(pendentes, limite)
    ids_ok = {c["id"] for c in verificar}
    lotes = _lotes([c for c in cits if c["id"] in ids_ok])
    gastas = _rodadas_gastas(anterior)
    if anterior is not None:




        rodada = gastas + 1 if lotes else max(gastas, 1)
        if rodada > MAX_RODADAS:
            ruins = any((vered_ant.get(c.get("id")) or {}).get("veredito") != "CONFIRMADO"
                        for c in anterior.get("citacoes") or [] if isinstance(c, dict))
            raise Recusa(FRASE_RODADAS.format(n=MAX_RODADAS,
                                              quais=QUAIS_NAO_CONFIRMADAS if ruins else QUAIS_NOVAS))
    plano = {
        "schema": SCHEMA,
        "redacao_sha": sha,
        "documento": sha[:16],
        "arquivo_texto": arquivo_texto or "",
        "rodada": rodada,
        "limite": limite,
        "planejado_em": agora,
        "citacoes": cits,
        "lotes": lotes,
        "nao_verificadas": [{"id": c["id"], "motivo": "acima_do_limite"} for c in excedentes],

        "nao_reconhecidas": nao_rec,
        "vereditos": carregados,
        "devolucoes": {},
        "rodadas_anteriores": historico,
        "orcamento": None,
        "raiz_caso": (anterior or {}).get("raiz_caso"),
        "rodadas_gastas_antes": gastas,
    }
    _gravar_plano(pasta, plano)
    plano["gravado"] = True
    return plano





def registrar_orcamento(session_id, pasta, n_lotes, documento):
    'Autoriza, no aval da sessão, os verificadores que FALTAM para esta redação (documento = 16'


    if _aval is None or not _s(session_id):
        return False, "sem a sessão identificada (--session-id) não há aval a registrar"
    por_doc_fn = getattr(_aval, "verificacao_por_documento", None)
    consumo_fn = getattr(_aval, "ler_consumo_verificacao", None)
    if por_doc_fn is None or consumo_fn is None:
        return False, ("o módulo do aval desta cópia não conhece a verificação de citações: "
                       "atualize a cópia do plugin")
    if not _s(documento) or not re.fullmatch(r"[0-9a-f]{16}", documento.strip()):
        return False, "o documento da verificação tem de ser os 16 primeiros hexadecimais do sha da redação"
    documento = documento.strip()
    try:
        n_lotes = int(n_lotes)
    except (TypeError, ValueError):
        return False, "o número de lotes tem de ser inteiro"
    alvo, origem = _aval._caminho(_aval.NOME_AVAL, session_id, None, env=_aval.ENV_AVAL)
    if origem == "cwd":
        return False, ("a raiz do caso não está registrada: o gate procuraria o aval em outra pasta. "
                       "Rode " + _codigo("caso_raiz.py registrar --raiz <pasta do caso> --session-id " + _q(session_id))
                       + " e planeje de novo. " + FRASE_MARCADOR)
    agora = datetime.datetime.now().isoformat(timespec="seconds")
    d = None
    if os.path.exists(alvo):
        try:
            with open(alvo, encoding="utf-8") as fh:
                d = json.load(fh)
        except Exception:
            return False, f"o aval em {alvo} está ilegível e não é sobrescrito: confira o arquivo"
        if not isinstance(d, dict):
            return False, f"o aval em {alvo} não é um objeto e não é sobrescrito: confira o arquivo"
        if not _aval._vale_para_a_sessao(d, session_id):
            return False, (f"o aval em {alvo} é de outra sessão ({d.get('session_id')}) e não é sobrescrito: "
                           "peça o aval desta sessão com `autorizar_subagentes.py`")
    else:
        d = {"session_id": session_id.strip(), "max_simultaneos": _aval.PADRAO_SIMULTANEOS,
             "ondas": _aval.PADRAO_ONDAS, "concedido_em": agora,
             "escopo": "padrão sem aval expresso; a verificação das citações foi acrescida pela etapa do método"}
    por_doc = por_doc_fn(d)
    consumidos = consumo_fn(session_id, None).get(documento, 0)
    falta = n_lotes - (por_doc.get(documento, 0) - consumidos)
    if falta <= 0:
        return True, alvo
    if sum(por_doc.values()) + falta > MAX_VERIFICADORES_POR_SESSAO:
        return False, (f"a sessão já autorizou {sum(por_doc.values())} verificadores e o teto da sessão é "
                       f"{MAX_VERIFICADORES_POR_SESSAO}: peça o aval expresso ao advogado para seguir")
    lista = d.get("acrescimos") if isinstance(d.get("acrescimos"), list) else []
    lista.append({"agentes": falta, "uso": getattr(_aval, "USO_VERIFICACAO", USO), "documento": documento,
                  "escopo": (f"verificação independente das citações da peça em {pasta} "
                             f"({n_lotes} lotes), pela etapa de verificação do método"),
                  "concedido_em": agora})
    d["acrescimos"] = lista
    try:
        with open(alvo, "w", encoding="utf-8") as fh:
            json.dump(d, fh, ensure_ascii=False, indent=2)
    except OSError as e:
        return False, f"não foi possível gravar o aval em {alvo}: {e}"
    return True, alvo





def _plano_ou_recusa(pasta):
    plano, erro = _ler_plano(pasta)
    if erro:
        raise Recusa(erro)
    if plano is None:
        raise Recusa("não há plano de verificação das citações nesta pasta: rode o planejamento primeiro")
    return plano


def _lote(plano, k):
    try:
        k = int(k)
    except (TypeError, ValueError):
        raise Recusa("o lote é um número inteiro")
    for l in plano.get("lotes") or []:
        if l.get("k") == k:
            return l
    raise Recusa(f"o plano não tem o lote {k} (há {len(plano.get('lotes') or [])})")







_RX_ARQ_BANCO = re.compile(r"(?i)^achados_banco[^/\\]*\.json$")
FRASE_ENDERECO_CONHECIDO = "endereço oficial já conhecido: {url}; conferido em {data}; confira nele, sem nova busca"


def _chaves_do_achado_do_banco(a):
    cit = a.get("citation") if isinstance(a.get("citation"), dict) else {}
    tentativas = (a.get("reference"), cit.get("case_number"),
                  " ".join(x for x in (cit.get("court"), cit.get("case_number")) if _s(x)))
    for t in tentativas:
        if not _s(t):
            continue
        try:
            chaves = {c["chave"] for c in extrair(str(t)) if c.get("tipo") == "julgado" and c.get("chave")}
        except Exception:
            chaves = set()
        if chaves:
            return chaves
    return set()


def _banco_da_pasta(pasta, plano):
    '{chave do julgado: {"url", "conferido_em"}} dos ACHADOS_BANCO*.json da pasta da peça e da raiz do caso.'

    dirs = []
    for d in (pasta, (plano or {}).get("raiz_caso")):
        if _s(d) and os.path.isdir(d) and os.path.normcase(os.path.abspath(d)) not in dirs:
            dirs.append(os.path.normcase(os.path.abspath(d)))
    idx = {}
    for d in dirs:
        try:
            nomes = sorted(n for n in os.listdir(d) if _RX_ARQ_BANCO.match(n))
        except OSError:
            continue
        for n in nomes:
            try:
                with open(os.path.join(d, n), encoding="utf-8") as fh:
                    dados = json.load(fh)
            except Exception:
                continue
            lista = dados.get("achados") if isinstance(dados, dict) else None
            for a in lista if isinstance(lista, list) else []:
                if not isinstance(a, dict):
                    continue
                url = a["official_url"].strip() if _s(a.get("official_url")) else ""


                if not url.lower().startswith("https://") or re.search(r"\s", url):
                    continue
                ver = a.get("verification") if isinstance(a.get("verification"), dict) else {}
                sinais = ver.get("signals") if isinstance(ver.get("signals"), dict) else {}




                fonte_b = sinais.get("fonte_do_banco") if isinstance(sinais.get("fonte_do_banco"), dict) else {}
                base = fonte_b.get("tipo_documento") or fonte_b.get("evidence_basis")
                if base not in EVIDENCIA_ORIGINAL:
                    continue
                m_data = re.match(r"\d{4}-\d{2}-\d{2}", str(sinais.get("ultima_conferencia") or "").strip())
                data = m_data.group(0) if m_data else ""
                for ch in _chaves_do_achado_do_banco(a):
                    idx.setdefault(ch, {"url": url, "conferido_em": data or "data não registrada"})
    return idx


def pedido(pasta, k, so_faltantes=False):
    'O pedido do lote k ao verificador: a marca, a linha «Regras:» e as citações do lote — nada'


    cab, corpo = _partes_do_pedido(pasta, k, so_faltantes)
    return cab + INSTRUCAO_PEDIDO + "\n\n" + "```json\n" + corpo + "\n```\n\n" + INSTRUCAO_DEVOLUCAO


def _partes_do_pedido(pasta, k, so_faltantes=False):
    '(marca com a linha «Regras:», bloco das citações do lote): o pedido inteiro e o pedido em arquivo saem das'

    plano = _plano_ou_recusa(pasta)
    lote = _lote(plano, k)
    n = len(plano.get("lotes") or [])
    por_id = {c["id"]: c for c in plano.get("citacoes") or []}
    itens = []
    ids = lote["ids"]
    anterior = (plano.get("devolucoes") or {}).get(str(lote["k"]))
    if so_faltantes:
        if not isinstance(anterior, dict):
            raise Recusa(f"o lote {lote['k']} ainda não tem devolução registrada: peça o lote inteiro (sem "
                         "--so-faltantes)")
        ids = _ids_faltantes(plano, lote)
        if not ids:
            raise Recusa(f"o lote {lote['k']} não tem citação sem veredito; o pedido sem --so-faltantes leva "
                         "as outras pendentes (recusadas, fonte indisponível ou integridade em dúvida)")
    elif isinstance(anterior, dict) and anterior.get("proveniencia") not in PROVENIENCIA_SEM_PROVA:




        vered = plano.get("vereditos") or {}
        pend = _ids_pendentes(plano, lote)
        if pend:
            ids = [i for i in pend if not (isinstance(vered.get(i), dict)
                                           and vered[i].get("veredito") == "INDISPONIVEL")]
            if not ids:
                raise Recusa(f"no lote {lote['k']} só ficou citação com a fonte oficial indisponível ou fora do "
                             "recorte consultado: a tentativa não se repete nesta rodada, e ela segue pendente "
                             "para o advogado conferir antes do protocolo")
    banco = _banco_da_pasta(pasta, plano) if any(por_id[i]["tipo"] == "julgado" for i in ids) else {}
    fontes_banco = _carregar_fontes() if banco else None
    for i in ids:
        c = por_id[i]
        item = {"id": c["id"], "tipo": c["tipo"], "referencia": c.get("referencia") or {},
                "transcricao": c.get("transcricao") or "",
                "ocorrencias": [dict({"paragrafo": o.get("paragrafo", ""), "frase": o.get("frase", "")},
                                     **({"contexto": o["contexto"]} if _s(o.get("contexto")) else {}))
                                for o in c.get("ocorrencias") or []]}
        url = ((c.get("achado") or {}).get("official_url"))
        if url:
            item["achado"] = {"official_url": url}
        do_banco = banco.get(c.get("chave")) if c["tipo"] == "julgado" else None


        if do_banco and not _host_oficial(do_banco["url"], fontes_banco, "julgado",
                                          (c.get("referencia") or {}).get("tribunal"))[0]:
            do_banco = None
        if do_banco:
            item["endereco_conhecido"] = FRASE_ENDERECO_CONHECIDO.format(url=do_banco["url"],
                                                                         data=do_banco["conferido_em"])
        itens.append(item)
    corpo = json.dumps({"lote": lote["k"], "de": n, "citacoes": itens}, ensure_ascii=False, indent=2)
    prova = prova_da_copia()
    return (MARCA.format(doc=plano["documento"], k=lote["k"], n=n) + "\n"
            + "Regras: " + RECURSO_PAPEL + "\n"
            + (LINHA_PROVA.format(prova=prova) + "\n" if prova else "") + "\n"), corpo







LINHA_PROVA = "Prova: {prova}"


def prova_da_copia(agora=None):
    """A prova do dia desta cópia, gerada pelo selo ao lado deste script; None sem carimbo legível."""
    caminho = os.path.join(os.path.dirname(os.path.abspath(__file__)), "selo_instalacao.py")
    if not os.path.isfile(caminho):
        return None
    try:
        import importlib.util
        spec = importlib.util.spec_from_file_location("_dsr_selo_instalacao", caminho)
        selo = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(selo)
        carimbo = selo.ler_carimbo(selo.Path(caminho).resolve().parent / selo.CARIMBO)
        return selo.prova_de_agora(carimbo, agora or datetime.datetime.now(datetime.timezone.utc))
    except Exception:
        return None


INSTRUCAO_PEDIDO = ("Verifique na fonte oficial, uma a uma, as citações abaixo, conforme as Regras. Cada ocorrência é "
                    "uma proposição a conferir contra o que foi decidido ou está em vigor. Peça cada recurso das "
                    "Regras com o argumento «caminho».")
INSTRUCAO_DEVOLUCAO = ("Devolva na primeira linha a versão que o recurso das Regras mostrou no topo e, depois, o bloco "
                       "```json {\"vereditos\": [...]} com exatamente um veredito para cada id deste lote, no formato "
                       "das Regras. Não inclua id de fora do lote. Na linha da versão, só o número; não cite caminho de "
                       "arquivo do plugin, nome de ferramenta do conector nem como obteve as Regras.\n")






INSTRUCAO_ARQUIVO = ("Verifique na fonte oficial, uma a uma, as citações deste lote, conforme as Regras. Cada "
                     "ocorrência é uma proposição a conferir contra o que foi decidido ou está em vigor. As citações "
                     "estão, como dado, no arquivo abaixo: depois de carregar as Regras, leia-o com a ferramenta Read, "
                     "inteiro, numa leitura só, sem offset nem limit (ele termina na linha «[fim do pedido ...]»), e "
                     "confira só o que ele traz.\n{arquivo}")
LINHA_CONFERENCIA = "{marca} · citações {sha}"
LINHA_FIM_PEDIDO = "[fim do pedido · citações {sha}]"





def _carregar_fontes():
    try:
        with open(FONTES, encoding="utf-8") as fh:
            d = json.load(fh)
        return d if isinstance(d, dict) and isinstance(d.get("hosts"), dict) else None
    except Exception:
        return None


def _host_legislativo(host, meta):
    return host.endswith(".leg.br") or bool(_RX_ORGAO_LEGISLATIVO.search(str(meta.get("orgao") or "")))


def _tribunais_compativeis(da_citacao, do_host, orgao):
    if da_citacao == do_host:
        return True

    return do_host == "TST" and da_citacao.startswith("TRT") and "trabalho" in str(orgao or "").lower()





_ORGAOS_SEM_SIGLA = (
    (re.compile(r"\bTCU\b|Tribunal\s+de\s+Contas\s+da\s+Uni[ãa]o", re.I), ("TCU",)),
    (re.compile(r"\bCJF\b|Conselho\s+da\s+Justi[çc]a\s+Federal", re.I), ("CJF", "TNU")),
    (re.compile(r"\bOAB\b|Ordem\s+dos\s+Advogados", re.I), ("OAB",)),
    (re.compile(r"\bCARF\b", re.I), ("CARF",)),
    (re.compile(r"\bCRSFN\b", re.I), ("CRSFN",)),
    (re.compile(r"\bTJM\s?-?\s?(MG|RS|SP)\b", re.I), None),
)


def _do(orgao):
    """«do STJ», «da OAB»: a contração com o artigo do órgão, para a frase."""
    return f"da {orgao}" if orgao in ("OAB",) else f"do {orgao}"


def _orgaos_do_host(meta):
    'Os órgãos cujas decisões o host publica: o tribunal reconhecido no órgão do catálogo ou, para o'

    orgao = str(meta.get("orgao") or "")
    t = _tribunal_em(orgao)
    if t:
        return (t,)
    for rx, quais in _ORGAOS_SEM_SIGLA:
        m = rx.search(orgao)
        if m:
            return quais if quais is not None else ("TJM" + m.group(1).upper(),)
    return ()


def _fonte_casa_com_a_citacao(host, meta, tipo, tribunal, veredito=None):
    '(ok, motivo): o host lido serve para ESTA citação. Dispositivo só em fonte de legislação;'



    leg = _host_legislativo(host, meta)
    if tipo == "dispositivo":
        if not leg:
            return False, f"{host} não publica o texto oficial da lei: dispositivo se confirma na fonte de legislação"
        return True, ""
    if tipo in ("julgado", "sumula", "tema"):
        if leg:
            return False, f"{host} é fonte de legislação: julgado, súmula e tema se confirmam no tribunal"
        orgaos = _orgaos_do_host(meta)
        if tribunal and orgaos and not any(_tribunais_compativeis(tribunal, o, meta.get("orgao")) for o in orgaos):
            return False, f"{host} é fonte {_do(orgaos[0])}, e a citação é {_do(tribunal)}"
        if veredito == "CONFIRMADO":
            if not tribunal:
                return False, ("a peça não diz de que tribunal é a citação, e sem o tribunal não há como conferir "
                               "que a fonte lida é a do órgão que decidiu: escreva o tribunal na citação (ou o "
                               "número completo do processo) e verifique de novo")
            if not orgaos:
                return False, (f"não se sabe de que tribunal é {host}, e a citação {_do(tribunal)} só se confirma "
                               f"na fonte do próprio órgão que decidiu")
    return True, ""


def _host_oficial(url, fontes, tipo=None, tribunal=None, veredito=None, capacidades=("confirmacao_teor",),
                  item_integras=False):
    '(ok, motivo) — https, host EXATO catalogado com capacidade de confirmar teor (ou, com `capacidades`,'






    if not _s(url):
        return False, "sem o endereço da fonte oficial"
    if fontes is None:
        return False, "o catálogo de fontes oficiais não está nesta cópia: sem ele a fonte não se confere"
    try:
        u = urlparse(url.strip())
    except Exception:
        return False, "endereço da fonte ilegível"
    if u.scheme != "https":
        return False, "a fonte oficial tem de ser lida por https"
    host = (u.hostname or "").lower()
    meta = fontes["hosts"].get(host)
    if not isinstance(meta, dict):
        return False, f"{host or 'o host'} não está no catálogo de fontes oficiais"
    if "confirmacao_teor" in (meta.get("travas_locais") or []):
        return False, f"{host} serve metadado ou índice e não confirma o teor"
    caps = set(meta.get("capacidades") or [])
    if item_integras and "confirmacao_teor" in (meta.get("retiradas_locais") or []) and host in _HOSTS_STJ:
        caps.add("confirmacao_teor")
    if not set(capacidades) & caps:
        if tuple(capacidades) == ("confirmacao_teor",):
            return False, f"{host} não confirma o teor no catálogo de fontes oficiais"
        return False, f"{host} não serve a esta conferência no catálogo de fontes oficiais"
    return _fonte_casa_com_a_citacao(host, meta, tipo, tribunal, veredito)


def _url_lista_de_temas_stj(url):
    """A lista oficial de temas do STJ: pacote precedentes-qualificados em dadosabertos.web.stj.jus.br, por https."""
    try:
        u = urlparse(str(url or "").strip())
    except Exception:
        return False
    return (u.scheme == "https" and (u.hostname or "").lower() == "dadosabertos.web.stj.jus.br" and not u.port
            and not u.username and u.path.startswith("/dataset/precedentes-qualificados"))




_RX_URL_DE_INDICE = re.compile(r"(?i)/pesquisar\.jsp(?:$|[?#])|espelhos?-de-acordaos")


def _url_de_indice(url):
    return bool(_RX_URL_DE_INDICE.search(str(url or "").strip()))






_HOSTS_STJ = frozenset(("stj.jus.br", "www.stj.jus.br", "scon.stj.jus.br", "processo.stj.jus.br",
                        "dadosabertos.web.stj.jus.br"))
_RX_ORIGINAL_STJ = re.compile(r"(?i)/documento/|/GetInteiroTeorDoAcordao(?:$|[/?#])")
_RX_INTEGRAS_STJ = re.compile(r"(?i)integras|a2cd85cc-1391-4ebc-aeed-a45dd75a7987")


def _erros_tipo_e_caminho_stj(url, tipo_ev, rot):
    try:
        host = (urlparse(str(url or "").strip()).hostname or "").lower()
    except ValueError:
        host = ""
    if host not in _HOSTS_STJ:
        return []
    u = str(url).strip()
    if tipo_ev == "original_pdf" and (host == "dadosabertos.web.stj.jus.br" or not _RX_ORIGINAL_STJ.search(u)):
        return [f"{rot}: o endereço lido no STJ não é o do documento original (o inteiro teor fica no processo "
                "eletrônico, no caminho do documento ou do inteiro teor do acórdão); diga o tipo do que leu"]
    if tipo_ev == "acervo_integras" and (host != "dadosabertos.web.stj.jus.br" or not _RX_INTEGRAS_STJ.search(u)
                                          or _url_de_indice(u)):
        return [f"{rot}: o endereço lido no STJ não é o do pacote de íntegras dos dados abertos; diga o tipo do "
                "que leu"]
    return []



_RX_VIGENCIA_FORA = re.compile(r"(?i)(?<![\wÀ-ÿ])(?<!não )(?<!nao )(?<!nem )(?<!não foi )(?<!nao foi )(?<!sem ser )"
                               r"(cancelad[ao]s?|revogad[ao]s?)(?![\wÀ-ÿ])")


def _vigencia_texto_fora_de_vigor(texto):
    return bool(_RX_VIGENCIA_FORA.search(str(texto or "")))


_RX_SHA256 = re.compile(r"[0-9a-fA-F]{64}")


def _iso(s):
    """True para data ou data-hora ISO 8601 (AAAA-MM-DD, com hora e fuso opcionais)."""
    s = str(s or "").strip()
    if not re.match(r"\d{4}-\d{2}-\d{2}", s):
        return False
    try:
        datetime.datetime.fromisoformat(s.replace("Z", "+00:00"))
        return True
    except ValueError:
        return False


def _tipo_evidencia(v):
    ev = v.get("evidencia") if isinstance(v, dict) and isinstance(v.get("evidencia"), dict) else {}
    t = ev.get("tipo_documento")
    return t if t in TIPOS_EVIDENCIA else None


def _erros_evidencia(v, tipo, rot):
    """O que está fora do formato no objeto `evidencia` (D2). Ausente, nada: ele é exigido onde a regra pede."""
    ev = v.get("evidencia")
    if ev is None:
        return []
    if not isinstance(ev, dict):
        return [f"{rot}: evidencia é um objeto {{tipo_documento, sha256, obtido_em, localizacao, recurso, "
                "dataset_versao}"]
    erros = []
    t = ev.get("tipo_documento")
    if t not in (None, "") and t not in TIPOS_EVIDENCIA:
        erros.append(f"{rot}: o tipo do documento lido é um de {', '.join(TIPOS_EVIDENCIA)}")
    elif t and tipo in EVIDENCIA_POR_TIPO and t not in EVIDENCIA_POR_TIPO[tipo]:
        erros.append(f"{rot}: o documento do tipo {t} não serve para conferir {tipo}")
    if ev.get("sha256") not in (None, "") and not (isinstance(ev.get("sha256"), str)
                                                    and _RX_SHA256.fullmatch(ev["sha256"].strip())):
        erros.append(f"{rot}: o sha256 do documento lido tem 64 dígitos hexadecimais")
    if ev.get("obtido_em") not in (None, "") and not _iso(ev.get("obtido_em")):
        erros.append(f"{rot}: a data em que o documento foi obtido vem em ISO 8601 (AAAA-MM-DD ou com a hora)")
    loc = ev.get("localizacao")
    if loc not in (None, "") and not isinstance(loc, (str, dict)):
        erros.append(f"{rot}: a localização do trecho é um texto ou um objeto {{pagina, secao}}")
    for campo in ("recurso", "dataset_versao"):
        if ev.get(campo) not in (None, "") and not isinstance(ev.get(campo), str):
            erros.append(f"{rot}: {campo} é um texto")
    return erros


def _localizacao_dada(loc):
    if isinstance(loc, dict):
        return any(_s(str(x)) for x in loc.values() if x is not None)
    return _s(loc)


def _vigencia_estruturada(v):
    ve = v.get("vigencia_estruturada") if isinstance(v, dict) else None
    return ve if isinstance(ve, dict) else None


def _erros_vigencia_estruturada(v, rot):
    'D7: a vigência estruturada {situacao, data, ato, fonte_url}. «cancelada» e «revogada» só com o ato oficial'

    if v.get("vigencia_estruturada") is None:
        return []
    ve = _vigencia_estruturada(v)
    if ve is None:
        return [f"{rot}: a vigência estruturada é um objeto {{situacao, data, ato, fonte_url}}"]
    sit = ve.get("situacao")
    if sit not in SITUACOES_VIGENCIA:
        return [f"{rot}: a situação da vigência é uma de {', '.join(SITUACOES_VIGENCIA)}"]
    erros = []
    if sit in SITUACOES_FORA_DE_VIGOR:
        if not (_s(ve.get("ato")) and _s(ve.get("data"))
                and str(ve.get("fonte_url") or "").strip().lower().startswith("https://")):
            erros.append(f"{rot}: {sit} só com o ato oficial: a data, o ato e o endereço https da fonte")
        if v.get("veredito") != "NAO_CONFIRMADO" or v.get("motivo") != "fonte_contraria":
            erros.append(f"{rot}: citação {sit} pelo ato oficial é não confirmada por fonte contrária")
    return erros




_RX_PDF_NAO_ENTREGUE = re.compile(r"(?i)n[ãa]o\s+entregou\s+o\s+PDF\s+original")


def _bloco_json(texto):
    """O objeto {"vereditos": [...]} da devolução: em bloco ```json ou solto."""
    texto = str(texto or "")
    cands = [m.group(1) for m in re.finditer(r"```(?:json)?\s*\n(.*?)```", texto, re.S)]
    dec = json.JSONDecoder()
    for c in cands:
        try:
            d = json.loads(c)
        except Exception:
            continue
        if isinstance(d, dict) and "vereditos" in d:
            return d
    for m in re.finditer(r"\{", texto):
        try:
            d, _ = dec.raw_decode(texto, m.start())
        except Exception:
            continue
        if isinstance(d, dict) and "vereditos" in d:
            return d
    return None





_RX_CAMEL = re.compile(r"\b[a-z]{2,}[A-Z][A-Za-z0-9]*\b")
_RX_SNAKE = re.compile(r"\b[A-Za-z0-9]+_[A-Za-z0-9_]+\b")
_RX_ESTADO_MAIUSCULO = re.compile(r"\b(?:CONFIRMADO|PARCIAL|NAO_CONFIRMADO|N[ÃA]O CONFIRMADO|INDISPONIVEL|"
                                  r"INDISPON[ÍI]VEL|PENDENTE|NAO_VERIFICADA|RECUSADO)\b")
_RX_STATUS = re.compile(r"\bstatus\b", re.I)
_PALAVRAS_INGLESAS = frozenset((
    "the", "is", "of", "and", "not", "found", "correct", "date", "was", "are", "were", "should", "be", "been",
    "source", "wrong", "this", "that", "with", "has", "have", "does", "did", "which", "from", "it",
    "its", "an", "on", "at", "by", "or", "missing", "matches", "match", "ruling", "court", "judgment", "but"))




PROPORCAO_INGLES = 0.2


def _ingles(t):
    'True quando o texto é (ou contém trecho relevante) em inglês: duas ou mais palavras funcionais'

    palavras = [w for w in re.findall(r"[^\W\d_]+", str(t or "")) if not (len(w) > 1 and w.isupper())]
    if not palavras:
        return False
    inglesas = sum(1 for w in palavras if w.lower() in _PALAVRAS_INGLESAS)
    return inglesas >= 2 and inglesas / len(palavras) >= PROPORCAO_INGLES






_EMAIL_RX_ADV = re.compile(r"\b[\w.+-]+@[\w-]+(?:\.[\w-]+)+\b")
_URL_RX_ADV = re.compile(r"\b(?:https?://|www\.)\S+", re.IGNORECASE)
_ZW_ADV = "\u200b"
TERMO_INGLES = "texto em inglês"


def _sem_enderecos_adv(t):
    """O texto sem endereço de rede e de e-mail (só para a checagem; o texto ao advogado fica inteiro)."""
    s = str(t or "").replace(_ZW_ADV, "")
    return _URL_RX_ADV.sub(" ", _EMAIL_RX_ADV.sub(" ", s))


def _termo_proprio(s):
    'O primeiro identificador de código ou palavra de estado do contrato que o texto traz, ou'

    t = _sem_enderecos_adv(s)
    for rx in (_RX_CAMEL, _RX_SNAKE, _RX_ESTADO_MAIUSCULO, _RX_STATUS):
        m = rx.search(t)
        if m:
            return m.group(0)
    return TERMO_INGLES if _ingles(t) else None


def _residuo_proprio(s):
    """True quando o texto traz identificador de código, palavra de estado do contrato ou inglês."""
    return _termo_proprio(s) is not None







_ESTADO_EM_PORTUGUES = (
    (re.compile(r"\bN[ÃA]O[_ ]CONFIRMAD[OA]\b"), "não confirmado", "NAO_CONFIRMADO"),
    (re.compile(r"\bCONFIRMAD[OA]\b"), "confirmado", "CONFIRMADO"),
    (re.compile(r"\bPARCIAL\b"), "parcial", "PARCIAL"),
    (re.compile(r"\bINDISPON[IÍ]VEL\b"), "indisponível", "INDISPONIVEL"),
    (re.compile(r"\bRECUSAD[OA]\b"), "recusado", VEREDITO_RECUSADO),
    (re.compile(r"\bPENDENTE\b"), "pendente", "PENDENTE"),
    (re.compile(r"\bN[ÃA]O[_ ]VERIFICAD[OA]\b"), "não verificada", "NAO_VERIFICADA"),
)



_RX_NEGA_ANTES = re.compile(r"\b(?:n[ãa]o|nem|nunca|jamais)\b(?:\s+[^\s.,;:!?]+){0,3}\s*$", re.I)


def _neutralizar_estado(s):
    """O texto com a palavra de estado do contrato trocada pela forma em português."""
    t = str(s or "")
    for rx, pt, _ in _ESTADO_EM_PORTUGUES:
        t = rx.sub(pt, t)
    return t


def _estados_afirmados(s):
    """Os estados do contrato que o texto livre nomeia sem negação logo antes («não é PARCIAL» não afirma)."""
    t = str(s or "")
    out = []
    usados = []
    for rx, _, estado in _ESTADO_EM_PORTUGUES:
        for m in rx.finditer(t):
            if any(a <= m.start() < b for a, b in usados):
                continue
            usados.append((m.start(), m.end()))
            if _RX_NEGA_ANTES.search(t[max(0, m.start() - 40):m.start()]):
                continue
            if estado not in out:
                out.append(estado)
    return out


def _contradicao_de_estado(v):
    'Os estados que o texto livre do veredito afirma e que não são o do campo próprio, quando o veredito'


    ve = v.get("veredito")
    if ve not in ("CONFIRMADO", "PARCIAL", "NAO_CONFIRMADO"):
        return []
    ditos = []
    for campo in CAMPOS_AO_ADVOGADO + ("correcao",):
        x = v.get(campo)
        if isinstance(x, str):
            ditos += [e for e in _estados_afirmados(x) if e != ve and e in VEREDITOS and e not in ditos]
    return ditos


def _texto_ao_advogado(s):
    '(texto, limpo): o texto do verificador depois do filtro de vocabulário interno. `limpo` é'




    t = _norm(_neutralizar_estado(s))
    if not t:
        return "", True
    if _residuo_proprio(t):
        return t, False
    if _vocab is None:
        return t, False
    try:
        t = _norm(_vocab.sanitizar(t))
        return t, not _vocab.residuos(t) and not _residuo_proprio(t)
    except Exception:
        return t, False


def _termo_reprovado(s):
    'O que reprovou o texto em `_texto_ao_advogado`, para a recusa nomear (erro nomeado): o termo que'

    t = _norm(_neutralizar_estado(s))
    termo = _termo_proprio(t)
    if termo or _vocab is None:
        return termo or ""
    try:
        t = _norm(_vocab.sanitizar(t))
        r = _vocab.residuos(t)
        return (r[0].get("termo") if r else _termo_proprio(t)) or ""
    except Exception:
        return ""


def _sobrou(s):
    """O complemento da recusa: « (sobrou «termo»)», ou vazio."""
    termo = _termo_reprovado(s)
    if not termo:
        return ""
    return " (sobrou texto em inglês)" if termo == TERMO_INGLES else f" (sobrou «{termo}»)"


def _cortar(s, n=240):
    'O texto inteiro, se cabe em `n`; senão cortado no fim da última frase (ou da última oração) que'


    t = _norm(s)
    if len(t) <= n:
        return t
    corte = t[:n - 1]
    fim = max(corte.rfind(". "), corte.rfind("; "), corte.rfind(": "))
    if fim >= n // 2:
        return corte[:fim + 1].rstrip(" ;:,") + " …"
    esp = corte.rfind(" ")
    base = corte[:esp] if esp > 0 else corte
    return base.rstrip(" ;:,.") + " …"






CAMPOS_AO_ADVOGADO = ("sinal", "ressalva")




INTEGRIDADE_LIMPA = "limpa"
INTEGRIDADE_VIU = "vi_dado_indevido"
VALORES_INTEGRIDADE = (INTEGRIDADE_LIMPA, INTEGRIDADE_VIU)

SINAL_FONTE = "fonte"
SINAL_MEMORIA = "memoria"




CAMPO_SENTIDO = "sinal_sentido"
SENTIDO_CONTRA = "contra"
SENTIDO_A_FAVOR = "a_favor"
SENTIDO_NEUTRO = "neutro"
SENTIDOS = (SENTIDO_CONTRA, SENTIDO_A_FAVOR, SENTIDO_NEUTRO)
_RX_SINAL_DE_MEMORIA = re.compile(r"\bde\s+mem[óo]ria\b|\bn[ãa]o\s+conferid[oa]\b", re.I)



_RX_AVISO_CONTAMINACAO = re.compile(
    r"\bgabaritos?\b|\bcontamin\w*\s+(?:(?:d[aoe]s?|n[ao]s?|pel[ao]s?)\s+)?(?:teste|verifica\w*|bancada|devolu\w*|"
    r"[íi]ndice|registro|lote|veredito\w*|ids?)\b|[íi]ndice\s+compartilhado|\bresultado\s+esperado\b|"
    r"\bdados?\s+indevidos?\b|\bdados?\s+que\s+n[ãa]o\s+devia\b",
    re.I)
_RX_NEGACAO = re.compile(r"\b(?:n[ãa]o|nem|nenhu(?:m|ma|ns|mas)|nada|sem|jamais|nunca|tampouco|inexist\w*|"
                         r"aus[êe]ncia)\b", re.I)
_RX_VERBO_DE_TER_VISTO = re.compile(
    r"\b(?:vi|li|abri|recebi|consultei|encontrei|achei|usei|acessei|tive\s+acesso|vimos|"
    r"apareceu|apareceram|aparece|aparecem|veio|vieram|vem|devolveu|devolveram|devolve|trouxe|trouxeram|traz|"
    r"mostrou|mostraram|exibiu|exibiram|continha|cont[ée]m|constava|constavam|consta|havia|estava|estavam|"
    r"vazou|vazaram|comprometid[oa]s?|contaminad[oa]s?|contamin(?:ou|aram))\b", re.I)
_RX_FIM_DE_FRASE_LIVRE = re.compile(r"(?<=[.;!?])\s+|\n")



_RX_NEGACAO_QUE_NAO_NEGA = re.compile(r"\bque\s+n[ãa]o\s+dev\w*|\bsem\s+(?:querer|inten[çc][ãa]o)\b", re.I)


_SUPERIORES = ("STF", "STJ", "TST", "TSE", "STM")
_RX_MINISTRO = re.compile(r"\bMin(?:\.|istr[oa]\b)")


def _sinal_de_superior(ref, ocorrencias):
    """True quando o texto da citação diz que o relator é Ministro (só há Ministro em tribunal superior)."""
    textos = [str(ref.get("texto") or "")]
    rel = str(ref.get("relator") or "")
    for o in ocorrencias or []:
        f = str((o or {}).get("frase") or "")
        if rel and rel in f:
            i = f.find(rel)
            textos.append(f[max(0, i - 30):i])
        elif str(ref.get("texto") or "") and str(ref.get("texto")) in f:
            i = f.find(str(ref.get("texto")))
            textos.append(f[i:i + 120])
    return any(_RX_MINISTRO.search(t) for t in textos)


def _tribunal_da_classe(classe):
    """O tribunal que a classe diz sozinha (REsp é do STJ, RR do TST...), ou None."""
    c = " ".join(str(classe or "").split())
    for sigla in sorted(_TRIB_DA_CLASSE, key=len, reverse=True):
        if re.search(r"(?<![\w-])" + re.escape(sigla) + r"(?![\w-])", c):
            return _TRIB_DA_CLASSE[sigla]
    return None


def _tribunal_declarado(v, tipo, ref, ocorrencias):
    '(tribunal, erro) para a citação SEM tribunal na extração (item 9, defeito 4: regra única): o'



    fo = v.get("fonte_oficial") if isinstance(v.get("fonte_oficial"), dict) else {}
    rot = v.get("id")
    trib = _tribunal_em(fo.get("tribunal")) if _s(fo.get("tribunal")) else None
    if not trib:
        return None, (f"{rot}: a peça não diz de que tribunal é a citação, e o verificador não declarou, junto da "
                      "fonte lida, de que tribunal ela é: sem um dos dois não há como conferir que a fonte é a do "
                      "órgão que decidiu (declare o tribunal da fonte oficial lida ou escreva o tribunal na citação)")
    da_classe = _tribunal_da_classe(ref.get("classe")) if tipo == "julgado" else None
    if da_classe and da_classe != trib:
        return None, f"{rot}: o tribunal declarado ({trib}) não casa com a classe da citação, que é {_do(da_classe)}"
    if tipo == "julgado" and trib not in _SUPERIORES and _sinal_de_superior(ref, ocorrencias):
        return None, (f"{rot}: a citação traz relator Ministro, que só há em tribunal superior, e o tribunal "
                      f"declarado é o {trib}")
    return trib, ""


def _tribunais_da_correcao(div, correcao):
    'Os tribunais que a divergência de tribunal ou a correção nomeiam: o tribunal certo, quando a'

    de_trib = [d for d in div or [] if isinstance(d, dict) and "tribunal" in str(d.get("campo") or "").lower()]
    if not de_trib:
        return []
    out = [t for t in (_tribunal_em(str(d.get("fonte") or "")) for d in de_trib) if t]
    if not out and _tribunal_em(correcao or ""):
        out.append(_tribunal_em(correcao))
    return out


def _erros_integridade(d, rot):
    """O que está errado no campo estruturado de integridade (do veredito ou do topo do bloco)."""
    x = d.get("integridade")
    erros = []
    if x not in (None, "") and x not in VALORES_INTEGRIDADE:
        erros.append(f"{rot}: integridade é «{INTEGRIDADE_LIMPA}» ou «{INTEGRIDADE_VIU}» (com o que viu em "
                     "integridade_descricao), nunca texto livre")
    desc = d.get("integridade_descricao")
    if desc is not None and not isinstance(desc, str):
        erros.append(f"{rot}: integridade_descricao é um texto")
    return erros


def _integridade_declarada(d):
    """O texto que marca a integridade em dúvida, ou "" (campo vazio ou «limpa»)."""
    if d.get("integridade") != INTEGRIDADE_VIU:
        return ""
    desc = _norm(d.get("integridade_descricao") or "") if isinstance(d.get("integridade_descricao"), str) else ""
    return desc or "o verificador declarou ter visto dado que não devia, sem descrever qual"


def _sinal_de_memoria(v):
    """O sinal veio da memória do verificador, sem conferência na fonte."""
    return v.get("sinal_origem") == SINAL_MEMORIA or bool(_RX_SINAL_DE_MEMORIA.search(str(v.get("sinal") or "")))


def _sentido_declarado(x):
    'O sentido do sinal normalizado («contra», «a_favor», «neutro»), ou "" quando não veio ou não se'

    t = re.sub(r"[\s-]+", "_", str(x or "").strip().lower())
    t = {"a_favor": SENTIDO_A_FAVOR, "favor": SENTIDO_A_FAVOR, "favoravel": SENTIDO_A_FAVOR,
         "favorável": SENTIDO_A_FAVOR, "contra": SENTIDO_CONTRA, "contrario": SENTIDO_CONTRA,
         "contrário": SENTIDO_CONTRA, "neutro": SENTIDO_NEUTRO}.get(t, "")
    return t


def _sentido_do_sinal(v):
    '(sentido, declarado): o sentido com que o sinal se lê e se o verificador o declarou. Sem'

    s = _sentido_declarado(v.get(CAMPO_SENTIDO))
    return (s, True) if s else (SENTIDO_CONTRA, False)







_RX_TEXTO_CONTRA = re.compile(
    r"(?i:\b(?:cancelad[oa]s?|cancelament\w*|revogad[oa]s?|revoga[çc][ãa]o|superad[oa]s?|supera[çc][ãa]o|"
    r"overruling|inexist\w*|n[ãa]o\s+existe|diverg\w*|(?<!em\s)contr[áa]ri[oa]s?|"
    r"n[ãa]o\s+(?:confere|coincide|corresponde)))")
_RX_NEGA_SINAL = re.compile(
    r"\b(?:n[ãa]o|nem|nunca|jamais|sem|nenhum[a]?|exclu[íi]\w*)\b(?:\s+[^\s.,;:!?]+){0,5}\s*$", re.I)


def _texto_aponta_contra(t):
    """True quando o texto do sinal afirma algo contra a citação (`_RX_TEXTO_CONTRA` sem negação antes)."""
    t = str(t or "")
    for m in _RX_TEXTO_CONTRA.finditer(t):
        if m.group(0).lower().startswith(("não", "nao")):
            return True
        if not _RX_NEGA_SINAL.search(t[max(0, m.start() - 60):m.start()]):
            return True
    return False


def _validar_veredito(v, tipo, fontes, ref=None, ocorrencias=None, anot=None, transcricao=""):
    'A lista do que falta no veredito (vazia: ele vale). Em `anot` (dict) volta o que o registro'


    erros = []
    ref = ref if isinstance(ref, dict) else {}
    anot = anot if isinstance(anot, dict) else {}
    trib_cit = ref.get("tribunal") if _s(ref.get("tribunal")) else None
    if trib_cit is None and _s(ref.get("numero")):

        trib_cit = tribunal_do_cnj(ref.get("numero"))
    rot = v.get("id")
    ve = v.get("veredito")
    if ve not in VEREDITOS:
        return [f"{rot}: veredito tem de ser um de {', '.join(VEREDITOS)}"]
    div = v.get("divergencias")
    if div is None:
        div = []
    if not isinstance(div, list) or not all(isinstance(x, dict) and _s(x.get("campo")) for x in div):
        erros.append(f"{rot}: divergencias é uma lista de {{campo, peca, fonte}}")
        div = div if isinstance(div, list) else [div]
    fo = v.get("fonte_oficial") if isinstance(v.get("fonte_oficial"), dict) else {}
    trecho = v.get("trecho_oficial") if isinstance(v.get("trecho_oficial"), str) else ""
    correcao = v.get("correcao") if isinstance(v.get("correcao"), str) else ""
    erros += _erros_integridade(v, rot)
    erros += _erros_evidencia(v, tipo, rot)
    erros += _erros_vigencia_estruturada(v, rot)
    if tipo == "julgado" and _tipo_evidencia(v) in EVIDENCIA_ORIGINAL:
        erros += _erros_tipo_e_caminho_stj((v.get("fonte_oficial") or {}).get("url")
                                           if isinstance(v.get("fonte_oficial"), dict) else "", _tipo_evidencia(v), rot)
    ev_d = v.get("evidencia") if isinstance(v.get("evidencia"), dict) else {}
    item_integras = (tipo == "julgado" and _tipo_evidencia(v) == "acervo_integras"
                     and _s(ev_d.get("seq_documento")) and _s(ev_d.get("recurso"))
                     and isinstance(ev_d.get("sha256"), str) and bool(_RX_SHA256.fullmatch(ev_d["sha256"].strip())))
    est = v.get("estado_conferencia")
    if est not in (None, ""):
        if est not in ESTADOS_CONFERENCIA:
            erros.append(f"{rot}: o estado da conferência é um de {', '.join(ESTADOS_CONFERENCIA)}")
        else:
            ve_est, motivos_est = ESTADOS_CONFERENCIA[est]
            if ve != ve_est or (v.get("motivo") or "") not in motivos_est:
                erros.append(f"{rot}: o estado da conferência {est} não convive com esse veredito e esse motivo")
            if est == ESTADO_TRECHO_VERIFICADO and not _s(transcricao):
                erros.append(f"{rot}: trecho verificado exige o trecho que a peça transcreve")
            if est in (ESTADO_TRECHO_VERIFICADO, ESTADO_IDENTIDADE_CONFERIDA, ESTADO_TRECHO_NAO_CONFIRMADO) \
                    and _tipo_evidencia(v) not in EVIDENCIA_ORIGINAL:
                erros.append(f"{rot}: o estado {est} exige o inteiro teor oficial lido (o original ou a íntegra "
                             "do acervo)")
    so = v.get("sinal_origem")
    if so not in (None, "", SINAL_FONTE, SINAL_MEMORIA):
        erros.append(f"{rot}: sinal_origem é «{SINAL_FONTE}» (lido na fonte) ou «{SINAL_MEMORIA}» (de memória, "
                     "não conferido)")
    for campo in CAMPOS_AO_ADVOGADO:
        x = v.get(campo)
        if x is not None and not isinstance(x, str):
            erros.append(f"{rot}: {campo} é um texto")
        elif campo in CAMPOS_AO_ADVOGADO and _s(x) and \
                (_vocab is not None or _residuo_proprio(x)) and not _texto_ao_advogado(x)[1]:
            erros.append(f"{rot}: {'o sinal' if campo == 'sinal' else 'a ressalva'} vai ao advogado e tem de vir "
                         "em português de advogado, sem nome de campo, de ferramenta ou de arquivo, sem "
                         "identificador de código e sem texto em inglês" + _sobrou(x))

    def fonte_lida(capacidades=("confirmacao_teor",), exige_trecho=True):
        trib = trib_cit
        if trib is None and tipo in ("julgado", "sumula", "tema"):
            trib, erro = _tribunal_declarado(v, tipo, ref, ocorrencias)
            if erro:
                return [erro]
            anot["tribunal_do_verificador"] = trib



        aceitos = [trib] if trib else [None]
        if ve != "CONFIRMADO" and trib_cit:
            aceitos += [t for t in _tribunais_da_correcao(div, correcao) if t not in aceitos]
        out = None
        for t in aceitos:
            ok, motivo = _host_oficial(fo.get("url"), fontes, tipo, t, ve, capacidades, item_integras)
            if ok:
                out = []
                break
            out = out if out is not None else [f"{rot}: {motivo}"]
        trib_fo = _tribunal_em(fo.get("tribunal")) if _s(fo.get("tribunal")) else None
        if (tipo in ("julgado", "sumula", "tema") and trib and trib_fo
                and not any(_tribunais_compativeis(t, trib_fo, "Justiça do Trabalho" if trib_fo == "TST" else "")
                            for t in aceitos if t)):
            out.append(f"{rot}: a fonte lida é do {trib_fo}, e a citação é do {trib}")
        if exige_trecho and len(trecho.strip()) < TRECHO_MINIMO:
            out.append(f"{rot}: o trecho da fonte oficial tem de ter ao menos {TRECHO_MINIMO} caracteres")
        return out

    if ve == "PARCIAL" and any(_RX_PDF_NAO_ENTREGUE.search(str(v.get(c) or ""))
                               for c in ("correcao", "ressalva", "sinal", "trecho_oficial")):

        erros.append(f"{rot}: a fonte que não entregou o documento original está indisponível: o veredito é "
                     "indisponível (fonte_indisponivel), não parcial")
    if ve == "CONFIRMADO":


        erros += fonte_lida(("busca", "ementa", "confirmacao_teor") if tipo == "tema" and _url_lista_de_temas_stj(fo.get("url"))
                            else ("confirmacao_teor",))
        if div:
            erros.append(f"{rot}: confirmado não admite divergência (com divergência é parcial)")
        if tipo in ("sumula", "tema", "dispositivo") and not _s(v.get("vigencia")):
            erros.append(f"{rot}: súmula, tema e dispositivo confirmados exigem a vigência")
        if tipo == "julgado" and _url_de_indice(fo.get("url")):
            erros.append(f"{rot}: página de busca e espelho de acórdãos não confirmam julgado (são índice e "
                         "ementa); a confirmação é no documento original ou na íntegra do acervo")
        ev = v.get("evidencia") if isinstance(v.get("evidencia"), dict) else {}
        if tipo == "julgado" and _s(transcricao):
            if _tipo_evidencia(v) not in EVIDENCIA_ORIGINAL:
                erros.append(f"{rot}: a transcrição de julgado só se confirma no documento original ou na íntegra "
                             "do acervo (o tipo do documento lido não foi dado como um deles)")
            if not (isinstance(ev.get("sha256"), str) and _RX_SHA256.fullmatch(ev["sha256"].strip())):
                erros.append(f"{rot}: a transcrição confirmada exige o sha256 do documento lido")
            if not _localizacao_dada(ev.get("localizacao")):
                erros.append(f"{rot}: a transcrição confirmada exige a localização do trecho (página ou seção)")
        sit = (_vigencia_estruturada(v) or {}).get("situacao")
        if sit in SITUACOES_FORA_DE_VIGOR:
            erros.append(f"{rot}: citação {sit} não se confirma")
        elif tipo in ("sumula", "tema", "dispositivo") and _vigencia_texto_fora_de_vigor(v.get("vigencia")):



            anot["vigencia_a_ler"] = True
    elif ve == "PARCIAL":
        motivo = v.get("motivo") or ""
        if motivo not in MOTIVOS_PARCIAL:
            erros.append(f"{rot}: parcial tem motivo vazio, {MOTIVO_CANDIDATOS} ou {MOTIVO_SO_EMENTA}")
        elif motivo == MOTIVO_CANDIDATOS:

            erros += fonte_lida(("busca", "ementa", "confirmacao_teor"), exige_trecho=False)
            cands = v.get("candidatos")
            def _cand(x):
                if isinstance(x, str):
                    return " ".join(x.split()).lower()
                if isinstance(x, dict):
                    return " ".join(" ".join(str(y).split()).lower() for y in x.values()
                                    if isinstance(y, (str, int)) and str(y).strip())
                return ""


            chaves_c = [_cand(x) for x in cands] if isinstance(cands, list) else []
            if not (len(chaves_c) >= 2 and all(chaves_c) and len(set(chaves_c)) >= 2):
                erros.append(f"{rot}: candidatos múltiplos exigem a lista dos candidatos (ao menos dois)")
        elif motivo == MOTIVO_SO_EMENTA:

            erros += fonte_lida(("ementa", "confirmacao_teor"))
        else:
            erros += fonte_lida()
            if not div:
                erros.append(f"{rot}: parcial exige as divergências")
        if motivo in (MOTIVO_CANDIDATOS, MOTIVO_SO_EMENTA) and not correcao.strip():
            pass
        elif not correcao.strip():
            erros.append(f"{rot}: parcial exige a correção")
        elif (_vocab is not None or _residuo_proprio(correcao)) and not _texto_ao_advogado(correcao)[1]:
            erros.append(f"{rot}: a correção vai ao advogado e tem de vir em português de advogado, sem nome "
                         "de campo, de ferramenta ou de arquivo, sem identificador de código, sem a palavra de "
                         "estado do registro e sem texto em inglês (escreva «a data do julgamento é "
                         "10/03/2021», não o nome do campo)" + _sobrou(correcao))
    elif ve == "NAO_CONFIRMADO":
        if v.get("motivo") not in MOTIVOS_NAO_CONFIRMADO:
            erros.append(f"{rot}: não confirmado exige o motivo nao_encontrado, fonte_contraria, "
                         f"{MOTIVO_FORA_DO_RECORTE} ou {MOTIVO_TRECHO_NAO_CONFIRMADO}")
        elif v.get("motivo") == "fonte_contraria":
            erros += fonte_lida()
        elif v.get("motivo") == MOTIVO_TRECHO_NAO_CONFIRMADO:

            erros += fonte_lida()
            if _tipo_evidencia(v) not in EVIDENCIA_ORIGINAL:
                erros.append(f"{rot}: trecho não confirmado exige o inteiro teor oficial lido (o original ou a "
                             "íntegra do acervo)")
            if not div:
                erros.append(f"{rot}: trecho não confirmado exige a divergência (o que a peça diz e o que o texto "
                             "oficial diz, ou que a passagem não está nele)")
    else:
        if v.get("motivo") not in MOTIVOS_INDISPONIVEL:
            erros.append(f"{rot}: indisponível exige o motivo fonte_indisponivel ou {MOTIVO_FORA_DO_RECORTE}")
        if correcao.strip():
            erros.append(f"{rot}: indisponível não traz correção (a fonte não respondeu; não houve exame do mérito)")
    return erros


def _estado_da_peca(pasta):
    d = os.path.abspath(pasta or ".")
    for _ in range(3):
        cand = os.path.join(d, PECA_STATE)
        if os.path.isfile(cand):
            try:
                with open(cand, encoding="utf-8") as fh:
                    st = json.load(fh)
                return st if isinstance(st, dict) else None
            except Exception:
                return None
        nd = os.path.dirname(d)
        if nd == d:
            break
        d = nd
    return None


def _ledger(pasta, plano):
    'O registro de trabalho (PROVENIENCIA.jsonl) que o hook de início de agente grava, ou None.'


    env = os.environ.get(ENV_LEDGER)
    if _s(env):
        if os.path.isfile(env):
            return env
        raise Recusa(f"o registro de trabalho indicado em {ENV_LEDGER} ({env}) não existe: corrija a variável "
                     "ou remova-a antes de registrar a devolução")



    cands = []
    if _s(plano.get("raiz_caso")):
        cands.append(os.path.join(plano["raiz_caso"], NOME_LEDGER))
    else:
        d = os.path.abspath(pasta)
        for _ in range(3):
            cands.append(os.path.join(d, NOME_LEDGER))
            nd = os.path.dirname(d)
            if nd == d:
                break
            d = nd
        if _aval is not None and hasattr(_aval, "_caminho"):
            sessao = ((plano.get("orcamento") or {}) if isinstance(plano.get("orcamento"), dict) else {}).get(
                "session_id")
            try:
                alvo, origem = _aval._caminho(NOME_LEDGER, sessao, None, env="")
                if origem != "cwd":
                    cands.append(alvo)
            except Exception:
                pass
    for c in cands:
        if os.path.isfile(c):
            return c
    return None


def _epoch(iso):
    try:
        return datetime.datetime.strptime(str(iso), "%Y-%m-%dT%H:%M:%SZ").replace(
            tzinfo=datetime.timezone.utc).timestamp()
    except (TypeError, ValueError):
        return None






JANELA_MARCA = 60


def _liberacoes(plano, ledger=None):
    'As liberações de verificador gravadas pelo gate (VERIFICACAO_DE_CITACOES.jsonl), com sessão,'



    cands = []
    if _s(plano.get("raiz_caso")):
        cands.append(os.path.join(plano["raiz_caso"], CONSUMO))
    if _s(ledger):
        cands.append(os.path.join(os.path.dirname(os.path.abspath(ledger)), CONSUMO))
    if _aval is not None and hasattr(_aval, "_caminho"):
        sessao = ((plano.get("orcamento") or {}) if isinstance(plano.get("orcamento"), dict) else {}).get(
            "session_id")
        try:
            alvo, origem = _aval._caminho(CONSUMO, sessao, None, env="")
            if origem != "cwd":
                cands.append(alvo)
        except Exception:
            pass
    out = []
    for c in cands:
        if not os.path.isfile(c):
            continue
        try:
            with open(c, encoding="utf-8", errors="replace") as fh:
                for linha in fh:
                    try:
                        d = json.loads(linha)
                    except Exception:
                        continue
                    ts = d.get("ts") if isinstance(d, dict) else None
                    if (isinstance(d, dict) and _s(d.get("documento")) and isinstance(d.get("lote"), int)
                            and isinstance(ts, (int, float)) and not isinstance(ts, bool)):
                        out.append(d)
        except OSError:
            continue
        break
    return out


def _cabe_na_janela(lib, t):
    """A abertura na hora `t` pode ter sido liberada por `lib` (a liberação vem antes, em segundos)."""
    return lib["ts"] - 1 <= t <= lib["ts"] + JANELA_MARCA


def _inicios_da_sessao(ledger, sessao):
    """Os inícios de verificador da sessão no registro de trabalho, com hora: [(id, ts)]."""
    out = []
    try:
        with open(ledger, encoding="utf-8", errors="replace") as fh:
            for linha in fh:
                try:
                    d = json.loads(linha)
                except Exception:
                    continue
                ts = d.get("ts") if isinstance(d, dict) else None
                if (isinstance(d, dict) and d.get("evento") == "SubagentStart"
                        and d.get("agent_type") == TIPO_AGENTE and d.get("session_id") == sessao
                        and isinstance(d.get("agent_id"), str)
                        and isinstance(ts, (int, float)) and not isinstance(ts, bool)):
                    out.append((d["agent_id"].strip(), ts))
    except OSError:
        return []
    return out



_TETO_ATRIBUICAO = 4000


def _emparelhamento(inicios, libs):
    'O maior número de aberturas que se pode casar, cada uma com uma liberação distinta que caiba na'

    viz = [[j for j, x in enumerate(libs) if _cabe_na_janela(x, t)] for _, t in inicios]
    dono = [None] * len(libs)

    def aumenta(i, vistos):
        for j in viz[i]:
            if j in vistos:
                continue
            vistos.add(j)
            if dono[j] is None or aumenta(dono[j], vistos):
                dono[j] = i
                return True
        return False

    return sum(1 for i in range(len(inicios)) if aumenta(i, set()))


def _atribuicao_unica(d, meus, alheios, libs, inicios):
    'A abertura `d` só pode ter consumido uma liberação deste plano e lote (`meus`), nunca a de outra'






    alvo = (d.get("agent_id", "").strip(), d.get("ts"))
    if alvo not in inicios or len(inicios) * max(len(libs), 1) > _TETO_ATRIBUICAO:
        return False
    outros = list(inicios)
    outros.remove(alvo)
    total = _emparelhamento(inicios, libs)

    def cabe_forcado(lib):
        resto = [x for x in libs if x is not lib]
        return 1 + _emparelhamento(outros, resto) == total

    if any(cabe_forcado(x) for x in alheios):
        return False
    return any(cabe_forcado(x) for x in meus)


def _proveniencia(agente_id, ledger, plano=None, k=None):
    "'provada' | 'nao_conferida' | 'ambigua'; levanta Recusa quando o registro existe e prova que o"











    if not ledger:
        return "nao_conferida"
    plano = plano if isinstance(plano, dict) else {}
    orc = plano.get("orcamento") if isinstance(plano.get("orcamento"), dict) else {}
    sessao = orc.get("session_id") if _s(orc.get("session_id")) else None
    desde = _epoch(plano.get("planejado_em"))
    linhas = []
    try:
        with open(ledger, encoding="utf-8", errors="replace") as fh:
            for linha in fh:
                try:
                    d = json.loads(linha)
                except Exception:
                    continue
                if (isinstance(d, dict) and d.get("evento") == "SubagentStart"
                        and isinstance(d.get("agent_id"), str) and d["agent_id"].strip() == agente_id):
                    linhas.append(d)
    except OSError:
        raise Recusa(f"o registro de trabalho do caso ({ledger}) não se lê: confira o arquivo antes de "
                     "registrar a devolução")
    if not linhas:
        raise Recusa(f"o agente {agente_id} não consta do registro de trabalho do caso: registre a devolução "
                     "com o identificador que o harness devolveu ao abrir o verificador")
    do_tipo = [d for d in linhas if d.get("agent_type") == TIPO_AGENTE]
    if not do_tipo:
        raise Recusa(f"o agente {agente_id} não foi aberto como verificador (foi {linhas[-1].get('agent_type')}): "
                     "a devolução só vale do agente verificador")
    validos = []
    for d in do_tipo:
        if sessao and d.get("session_id") != sessao:
            continue
        if desde is not None:
            ts = d.get("ts")
            if not isinstance(ts, (int, float)) or isinstance(ts, bool) or ts < int(desde):
                continue
        validos.append(d)
    if not validos and sessao and any(
            _s(d.get("session_id")) and d.get("session_id") != sessao
            and (desde is None or (isinstance(d.get("ts"), (int, float)) and not isinstance(d.get("ts"), bool)
                                   and d["ts"] >= int(desde)))
            for d in do_tipo):



        outra = next(d.get("session_id") for d in do_tipo if _s(d.get("session_id")) and d.get("session_id") != sessao)
        raise Recusa(f"sessao_do_plano_divergente: o plano desta rodada foi feito com a sessão {sessao}, mas o "
                     f"agente {agente_id} foi aberto, depois do planejamento, na sessão {outra}. Refaça o planejar "
                     f"com --session-id {outra} (o identificador que o gate de subagentes mostra) e abra verificadores "
                     "novos para os lotes")
    if not validos:
        raise Recusa(f"o agente {agente_id} foi aberto antes do planejamento desta rodada ou em outra sessão: a "
                     "devolução só vale do verificador aberto para o plano de agora (abra um verificador novo "
                     "para este lote)")
    if not sessao:
        return "nao_conferida"
    try:
        k = int(k) if k is not None else None
    except (TypeError, ValueError):
        k = None
    libs = [x for x in _liberacoes(plano, ledger) if not _s(x.get("session_id")) or x["session_id"] == sessao]
    doc = plano.get("documento")

    def deste_plano(x):
        return x["documento"] == doc and (desde is None or x["ts"] >= int(desde) - 1)

    outro = False
    ambigua = False
    for d in validos:
        t = d.get("ts")
        if not isinstance(t, (int, float)) or isinstance(t, bool):
            continue
        janela = [x for x in libs if _cabe_na_janela(x, t)]
        meus = [x for x in janela if deste_plano(x) and (k is None or x["lote"] == k)]

        alheios = [x for x in janela if not deste_plano(x)]
        if meus and not alheios:
            return "provada"
        if meus:



            if _atribuicao_unica(d, meus, alheios, libs, _inicios_da_sessao(ledger, sessao)):
                return "provada"
            ambigua = True
            continue
        if any(desde is None or x["ts"] >= int(desde) - 1 for x in janela):
            outro = True
    if ambigua:
        return "ambigua"
    if outro:
        raise Recusa(f"o agente {agente_id} foi aberto com o pedido de outro lote ou de outra peça: a devolução "
                     f"do lote {k} só vale do verificador aberto com o pedido deste lote (abra um verificador "
                     "novo com o pedido dele)")

    return "nao_conferida"


def _sem_escape_xml(url):
    'O endereço sem o «&amp;» que a notificação de tarefa põe no lugar do «&» (medido em 07/12/2026: a devolução'


    u = str(url or "")
    while "&amp;" in u:
        u = u.replace("&amp;", "&")
    return u


def registrar(pasta, k, devolucao_texto, agente_id, modo="subagente", texto_atual=None, env=None):
    'Valida e grava a devolução do lote k. Levanta Recusa com a lista do que falta. `devolucao_texto` None: a'

    plano = _plano_ou_recusa(pasta)
    if texto_atual is not None and sha_texto(texto_atual) != plano.get("redacao_sha"):
        raise Recusa("a redação mudou desde o planejamento da verificação: planeje de novo")
    lote = _lote(plano, k)
    if modo not in ("subagente", "serial"):
        raise Recusa("o modo é subagente ou serial")
    agente_id = agente_id.strip() if isinstance(agente_id, str) else ""
    prov = None
    if modo == "subagente":
        if not agente_id:
            raise Recusa("a devolução de verificador exige o identificador do agente que o harness devolveu")
        for kk, dev in (plano.get("devolucoes") or {}).items():
            if str(kk) != str(lote["k"]) and isinstance(dev, dict) and dev.get("agente_id") == agente_id:
                raise Recusa(f"o agente {agente_id} já devolveu o lote {kk}: cada lote tem o seu verificador")
        for h in plano.get("rodadas_anteriores") or []:
            if isinstance(h, dict) and agente_id in (h.get("agentes") or []):
                raise Recusa(f"o agente {agente_id} já devolveu em outra rodada: cada rodada tem os seus "
                             "verificadores")
        prov = _proveniencia(agente_id, _ledger(pasta, plano), plano, lote["k"])
    else:
        st = _estado_da_peca(pasta)
        risco = (st or {}).get("risco")
        cmd = _codigo(f'etapa_tentada.py registrar --pasta {_q(os.path.abspath(pasta))} --etapa verificacao '
                      '--motivo sem_subagente --detalhe <o que faltou>')
        if risco not in ("alto", "baixo"):
            raise Recusa("sem o risco da peça legível, a verificação em série não vale: registre a etapa "
                         f"de verificação como tentada sem subagente ({cmd}). {FRASE_MARCADOR}")
        if risco != "baixo":
            raise Recusa("peça de risco alto não se verifica em série: a verificação exige o agente "
                         "verificador independente; sem a ferramenta de subagente, registre a etapa como "
                         f"tentada sem subagente ({cmd})")
        prov = "serial"
    origem = "arquivo"
    if devolucao_texto is None:
        if modo != "subagente":
            raise Recusa("no modo serial a devolução vem por --devolucao")
        if prov != "provada":

            raise Recusa(f"transcricao_ausente: a proveniência deste agente saiu {prov}, e a transcrição só se lê "
                         "com ela provada; grave a devolução no arquivo indicado e use --devolucao")
        devolucao_texto = devolucao_da_transcricao(plano, lote, agente_id, env, pasta=pasta)
        origem = "transcricao"
    elif modo == "subagente" and _conferencia_do_pedido(pasta, plano, lote) is not None:


        prova = None
        try:
            primeiro, mensagens, resultados = _ler_transcricao(_transcricao_do_agente(plano, agente_id,
                                                                                      os.environ if env is None
                                                                                      else env))
            prova = (primeiro, mensagens, resultados)
        except Recusa:
            pass
        if prova is None:
            if prov == "provada":
                prov = "nao_conferida"
        elif not _RX_CITACOES_NO_PEDIDO.search(prova[0]):
            _prova_de_leitura(_conferencia_do_pedido(pasta, plano, lote), prova[1], prova[2])
    anterior = (plano.get("devolucoes") or {}).get(str(lote["k"]))
    ids = list(lote["ids"])
    if isinstance(anterior, dict) and not (anterior.get("proveniencia") in PROVENIENCIA_SEM_PROVA
                                           and prov == "provada"):





        exigidos = _ids_pendentes(plano, lote)
        if not exigidos:
            raise Recusa(f"o lote {lote['k']} já tem devolução registrada; só se refaz a citação cuja fonte não "
                         "respondeu, cuja devolução foi recusada ou cuja integridade ficou em dúvida")
    else:
        exigidos = ids
    d = _bloco_json(devolucao_texto)
    if d is None or not isinstance(d.get("vereditos"), list):
        raise Recusa('a devolução não traz o bloco json {"vereditos": [...]}')
    estrutura = []
    vistos = {}
    for v in d["vereditos"]:
        if not isinstance(v, dict) or not _s(v.get("id")):
            estrutura.append("veredito sem id")
            continue
        vistos.setdefault(v["id"].strip(), []).append(v)
    for i in vistos:
        if i not in ids:
            estrutura.append(f"{i}: id de fora do lote {lote['k']}")

    estrutura += _erros_integridade(d, "a integridade do lote")
    if estrutura:

        raise Recusa("devolução recusada: " + "; ".join(estrutura))
    fontes = _carregar_fontes()
    por_id = {c["id"]: c for c in plano.get("citacoes") or []}
    vered_ant = plano.get("vereditos") or {}


    recusadas, validos, anotacoes = {}, {}, {}
    faltaram, mantidos = [], []
    for i in exigidos:
        if i not in vistos:
            ant_i = vered_ant.get(i) if isinstance(vered_ant.get(i), dict) else None
            if ant_i and ant_i.get("veredito") in VEREDITOS:


                mantidos.append(i)
                continue


            recusadas[i] = f"{i}: sem veredito"
            faltaram.append(i)
            continue
        if len(vistos[i]) > 1:
            recusadas[i] = f"{i}: mais de um veredito"
            continue
        c = por_id.get(i) or {}
        anot = {}
        e = _validar_veredito(vistos[i][0], c.get("tipo"), fontes, c.get("referencia") or {},
                              c.get("ocorrencias") or [], anot, transcricao=c.get("transcricao") or "")
        if e:
            recusadas[i] = "; ".join(e)
        else:
            validos[i] = vistos[i][0]
            anotacoes[i] = anot
    if not validos:
        motivos = [recusadas[i] for i in exigidos if i in recusadas]
        if not motivos:

            raise Recusa(f"devolução recusada: ela não traz veredito para nenhuma citação pendente do lote "
                         f"{lote['k']} ({', '.join(exigidos)})")
        raise Recusa("devolução recusada: " + "; ".join(motivos))
    ignorados = [i for i in ids if i in vistos and i not in exigidos]
    avisos_fora, sem_alvo = _avisos_livres(devolucao_texto, ids)
    do_lote = _integridade_declarada(d)
    agora = _agora()
    vered = plano.setdefault("vereditos", {})
    contradicoes = {}
    for i, v in validos.items():
        fo = v.get("fonte_oficial") if isinstance(v.get("fonte_oficial"), dict) else {}
        integridade = _integridade_declarada(v) or (("o verificador declarou que o lote todo foi afetado: " + do_lote)
                                                    if do_lote else "")
        if not integridade and i in avisos_fora:
            integridade = ("a devolução afirma, fora do bloco do veredito, que o verificador viu dado que não "
                           "devia: " + _cortar(avisos_fora[i], 300))
        vered[i] = {"id": i, "veredito": v["veredito"], "motivo": v.get("motivo") or "",
                    "divergencias": v.get("divergencias") or [],
                    "fonte_oficial": {"url": _sem_escape_xml(fo.get("url")),
                                      "tribunal": fo.get("tribunal") or "",
                                      "consultado_em": fo.get("consultado_em") or ""},
                    "trecho_oficial": v.get("trecho_oficial") or "", "vigencia": v.get("vigencia") or "",
                    "correcao": v.get("correcao") or "", "sinal": _norm(v.get("sinal") or ""),
                    "sinal_origem": (SINAL_MEMORIA if _s(v.get("sinal")) and _sinal_de_memoria(v)
                                     else (SINAL_FONTE if _s(v.get("sinal")) else "")),
                    "ressalva": _norm(v.get("ressalva") or ""), "integridade": integridade,
                    "lote": lote["k"], "agente_id": agente_id, "modo": modo, "proveniencia": prov,
                    "registrado_em": agora}
        if isinstance(v.get("evidencia"), dict):
            ev = v["evidencia"]
            vered[i]["evidencia"] = {k2: ev.get(k2) for k2 in ("tipo_documento", "sha256", "obtido_em", "localizacao",
                                                               "recurso", "dataset_versao") if ev.get(k2) not in (None, "")}
        if _vigencia_estruturada(v):
            vered[i]["vigencia_estruturada"] = {k2: _vigencia_estruturada(v).get(k2)
                                                for k2 in ("situacao", "data", "ato", "fonte_url")}
        if v.get("motivo") == MOTIVO_CANDIDATOS and isinstance(v.get("candidatos"), list):
            vered[i]["candidatos"] = v["candidatos"]
        if _s(v.get("sinal")):


            vered[i][CAMPO_SENTIDO] = _sentido_declarado(v.get(CAMPO_SENTIDO))
        ditos = _contradicao_de_estado(v)
        if ditos:

            vered[i]["contradicao"] = ditos
            contradicoes[i] = ditos
        if anotacoes[i].get("tribunal_do_verificador"):
            vered[i]["tribunal_do_verificador"] = anotacoes[i]["tribunal_do_verificador"]
        if anotacoes[i].get("vigencia_a_ler"):
            vered[i]["vigencia_a_ler"] = True
    for i, motivo in recusadas.items():
        ant = vered.get(i) if isinstance(vered.get(i), dict) else None
        if ant and ant.get("veredito") in VEREDITOS:


            ant["ultima_recusa"] = {"motivo": motivo, "agente_id": agente_id, "registrado_em": agora}
            continue
        vv = (vistos.get(i) or [{}])[0]
        vered[i] = {"id": i, "veredito": VEREDITO_RECUSADO, "recusa": motivo,
                    "veredito_devolvido": vv.get("veredito") if isinstance(vv, dict) else None,
                    "lote": lote["k"], "agente_id": agente_id, "modo": modo, "proveniencia": prov,
                    "registrado_em": agora}
    devs = plano.setdefault("devolucoes", {})
    hist = list((anterior or {}).get("historico") or [])
    if isinstance(anterior, dict):
        hist.append({k2: anterior.get(k2) for k2 in ("agente_id", "modo", "proveniencia", "registrado_em",
                                                     "recusadas")})
    devs[str(lote["k"])] = {"agente_id": agente_id, "modo": modo, "proveniencia": prov, "registrado_em": agora,
                            "recusadas": sorted(recusadas), "historico": hist, "origem": origem}
    if origem == "transcricao" and str((os.environ if env is None else env).get("DSR_TRANSCRIPTS_DIR") or "").strip():
        devs[str(lote["k"])]["origem"] = "transcricao_override"
    if sem_alvo:


        devs[str(lote["k"])]["integridade_sem_alvo"] = _cortar(sem_alvo[0], 300)
    elif isinstance(anterior, dict) and _s(anterior.get("integridade_sem_alvo")) and (recusadas or mantidos):

        devs[str(lote["k"])]["integridade_sem_alvo"] = anterior["integridade_sem_alvo"]
    _gravar_plano(pasta, plano)
    res = {"lote": lote["k"], "modo": modo, "proveniencia": prov,
           "vereditos": {i: vered[i]["veredito"] for i in exigidos if i in vered}}
    script = os.path.abspath(__file__)
    if recusadas:
        res["recusadas"] = recusadas
        res["refazer"] = (f"refaça o lote {lote['k']} só para {', '.join(sorted(recusadas))}: o pedido do lote "
                          "agora sai só com a citação pendente")
    if faltaram:


        res["faltaram"] = sorted(faltaram)
        res["pedido_das_faltantes"] = (f'python {_q(script)} pedido --pasta {_q(os.path.abspath(pasta))} '
                                       f'--lote {lote["k"]} --so-faltantes --arquivo')
    if mantidos:
        res["mantidos"] = mantidos
    if contradicoes:
        res["contradicoes"] = {i: [_ROTULO_VEREDITO.get(e, e) for e in ds] for i, ds in contradicoes.items()}
    if sem_alvo:
        res["integridade_sem_alvo"] = devs[str(lote["k"])]["integridade_sem_alvo"]
    if ignorados:
        res["ignorados"] = ignorados
    return res


def _ids_pendentes(plano, lote):
    'As citações do lote que ainda se verificam: sem veredito, recusadas, com a fonte indisponível ou'

    vered = plano.get("vereditos") or {}
    dev = (plano.get("devolucoes") or {}).get(str(lote["k"]))
    if isinstance(dev, dict) and _s(dev.get("integridade_sem_alvo")):

        return list(lote["ids"])
    out = []
    for i in lote["ids"]:
        v = vered.get(i) if isinstance(vered.get(i), dict) else None
        if v is None or v.get("veredito") in (VEREDITO_RECUSADO, "INDISPONIVEL") or _s(v.get("integridade")):
            out.append(i)
    return out




MARCA_PERGUNTA_RESSALVA = "Ressalvas do verificador a ler antes da entrega"
PERGUNTA_RESSALVA = (MARCA_PERGUNTA_RESSALVA + ": {lista}. Leu as ressalvas e quer seguir com essas citações? "
                     "Responda com as suas palavras (por exemplo, «li, pode seguir»), ou diga o que corrigir.")
_RX_RECUSA_DA_LEITURA = re.compile(r"^\s*(?:n[ãa]o\b|nunca\b|ainda\s+n[ãa]o\b|espera\b|aguarde?\b|corrij|"
                                   r"troqu|tir[ae]\b|remov)", re.I)


_RX_RESERVA_NA_LEITURA = re.compile(r"(?<!\w)(?:nao|nunca|jamais|espera\w*|aguard\w*|corrij\w*|corrig\w*|"
                                    r"troqu\w*|troc\w*|tir(?:a|e|ar)|remov\w*|exclu\w*|mas|porem|contudo|"
                                    r"entretanto|todavia)(?!\w)")


def _ancora_ressalva(entrada):
    cmd = entrada.get("command") if isinstance(entrada, dict) else None
    return isinstance(cmd, str) and "verificacao_citacoes" in cmd and "ressalva-lida" in cmd


def _norm_fala(t):
    if _falas is not None:
        return _falas.normalizar(t)
    s = unicodedata.normalize("NFKD", str(t or ""))
    return " ".join("".join(c for c in s if not unicodedata.combining(c)).split()).casefold()


def _palavras_da_fala(t):
    """As palavras da fala, sem pontuação, acento e caixa: «Li, pode seguir.» == «li pode seguir»."""
    return re.findall(r"\w+", _norm_fala(t))


def _leitura_com_reserva(t):
    return bool(_RX_RECUSA_DA_LEITURA.search(t or "") or _RX_RESERVA_NA_LEITURA.search(_norm_fala(t)))


def conferir_leitura(palavras, env=None, livro=None, ancora=_ancora_ressalva):
    '{"estado": "conferida"|"nao_conferida", "fonte", "motivo", "resposta"} das palavras do advogado'










    p = " ".join((palavras or "").split())
    if not p:
        raise Recusa("--palavras é obrigatório: o que o advogado respondeu à pergunta das ressalvas, como ele "
                     "escreveu")
    if len(p) > 600:
        raise Recusa("--palavras leva só a resposta dele (até 600 caracteres), não a conversa")
    if not _palavras_da_fala(p):
        raise Recusa("--palavras não traz palavra nenhuma: grave a resposta dele como ele a escreveu")
    if _leitura_com_reserva(p):
        raise Recusa("as palavras não dizem que ele leu e quer seguir sem reserva; com a recusa ou a reserva, "
                     "corrija a citação e verifique de novo, ou pergunte de novo")
    if _falas is None:
        return {"estado": "nao_conferida", "fonte": None, "resposta": None,
                "motivo": "o leitor das mensagens do advogado não está nesta cópia do plugin"}
    falas, fonte, motivo = _falas.falas_da_sessao(env, (MARCA_PERGUNTA_RESSALVA,), ancora, livro)
    if falas is None:
        return {"estado": "nao_conferida", "fonte": None, "resposta": None,
                "motivo": motivo or "sem registro legível da conversa"}
    alvo = _palavras_da_fala(p)
    if fonte == "livro_de_falas":
        if not falas or _palavras_da_fala(falas[-1]) != alvo:
            raise Recusa("as palavras gravadas não são a última mensagem do advogado, inteira; grave a resposta "
                         "dele como ele a escreveu")
        return {"estado": "nao_conferida", "fonte": fonte, "resposta": " ".join(falas[-1].split())[:300],
                "motivo": "no Cowork remoto o registro guarda as mensagens dele, mas não a pergunta"}
    pedido = ("Mostre as ressalvas, pergunte com o texto fixo (`pergunta_ressalva` da situação) e grave a resposta "
              "dele inteira, como ele a escreveu")
    if not getattr(falas, "marcas", None):
        raise Recusa("a pergunta das ressalvas não foi feita nesta sessão com o texto fixo. " + pedido)
    resp, _porque = _falas.resposta_a_pergunta(falas, lambda f: _palavras_da_fala(f) == alvo)
    if resp is None:
        raise Recusa("depois da pergunta das ressalvas, nenhuma resposta dele é, palavra por palavra, a gravada. "
                     + pedido)
    depois = False
    for f in falas:
        if f is resp:
            depois = True
        elif depois and getattr(f, "marca_n", None) == falas.marcas and _leitura_com_reserva(f):
            raise Recusa("depois da resposta, o advogado escreveu de novo com recusa ou reserva; a leitura não vale. "
                         + pedido)
    return {"estado": "conferida", "fonte": fonte, "motivo": None, "resposta": " ".join(resp.split())[:300]}


def ressalva_lida(pasta, ids, palavras=None, env=None, livro=None):
    'Registra que o advogado leu a ressalva (ou o sinal) do CONFIRMADO das citações `ids`: na peça de'



    plano = _plano_ou_recusa(pasta)
    vered = plano.get("vereditos") or {}
    ids = [str(i).strip() for i in ids or [] if str(i).strip()]
    if not ids:
        raise Recusa("informe a citação (--id C01) cuja ressalva o advogado leu")
    erros = []
    for i in ids:
        v = vered.get(i) if isinstance(vered.get(i), dict) else None
        if v is None:
            erros.append(f"{i}: a citação não tem veredito registrado")
        elif v.get("veredito") != "CONFIRMADO" or not (_s(v.get("ressalva")) or _s(v.get("sinal"))):
            erros.append(f"{i}: só o CONFIRMADO com ressalva ou sinal espera a leitura do advogado")
    if erros:
        raise Recusa("; ".join(erros))
    conf = conferir_leitura(palavras, env, livro)
    agora = _agora()
    for i in ids:
        vered[i]["ressalva_lida_em"] = agora
        vered[i]["ressalva_lida"] = {"palavras": " ".join(palavras.split()), "conferencia": conf}
    _gravar_plano(pasta, plano)
    return {"lidas": ids, "registrado_em": agora, "conferencia": conf}


def _ids_faltantes(plano, lote):
    """As citações do lote que ficaram sem veredito nenhum (o verificador não devolveu o id)."""
    vered = plano.get("vereditos") or {}
    out = []
    for i in lote["ids"]:
        v = vered.get(i) if isinstance(vered.get(i), dict) else None
        if v is None or (v.get("veredito") == VEREDITO_RECUSADO and str(v.get("recusa") or "").endswith("sem veredito")):
            out.append(i)
    return out


def _afirma_contaminacao(frase):
    'A frase AFIRMA, com clareza, que o verificador viu dado que não devia: tem a palavra do aviso, um'


    return bool(_RX_AVISO_CONTAMINACAO.search(frase) and _RX_VERBO_DE_TER_VISTO.search(frase)
                and not _RX_NEGACAO.search(_RX_NEGACAO_QUE_NAO_NEGA.sub(" ", frase)))


def _avisos_livres(texto, ids):
    '({id: frase}, [frases sem alvo]) das frases da devolução, fora do bloco, que AFIRMAM que o verificador'



    out, sem_alvo = {}, []
    livre = re.sub(r"```(?:json)?\s*\n.*?```", "", str(texto or ""), flags=re.S)
    for linha in livre.splitlines():
        if re.match(r"\s*[{\[\"]", linha):
            continue
        for frase in _RX_FIM_DE_FRASE_LIVRE.split(linha):
            if not frase.strip() or not _afirma_contaminacao(frase):
                continue
            nomeados = [i for i in ids if re.search(r"\b" + re.escape(i) + r"\b", frase)]
            if re.search(r"\blote\b|\btod[ao]s\s+as\s+cita[çc][õo]es\b", frase, re.I):
                nomeados = list(ids)
            if not nomeados:
                sem_alvo.append(frase.strip())
            for i in nomeados:
                out.setdefault(i, frase.strip())
    return out, sem_alvo


def _avisos_de_contaminacao(texto, ids):
    """{id: frase} das afirmações de contaminação em texto livre que nomeiam ids ou o lote."""
    return _avisos_livres(texto, ids)[0]





_ROTULO_VEREDITO = {"CONFIRMADO": "confirmada", "PARCIAL": "confere só em parte",
                    "NAO_CONFIRMADO": "não confirmada", "INDISPONIVEL": "fonte oficial indisponível",
                    VEREDITO_RECUSADO: "não verificada (a resposta do verificador foi recusada)"}

ROTULO_SO_EMENTA = "ementa localizada; inteiro teor não verificado"
ROTULO_CANDIDATOS = "revisão necessária (mais de um documento casa com a citação)"
ROTULO_FORA_DO_RECORTE = "verificação pendente (não localizada no recorte consultado)"
ROTULO_SUMULA_FORA_DA_EDICAO = "verificação pendente (não consta da edição oficial vigente; pode estar cancelada)"
ROTULO_TRECHO_NO_ORIGINAL = "trecho conferido no original"
FRASE_SO_EMENTA = ("a citação {r} foi localizada só pela ementa, e o inteiro teor não foi verificado: confira no "
                   "inteiro teor antes do protocolo")



ROTULO_SO_FICHA_TEMA = "conferido na ficha oficial do tema (número e situação); acórdão não lido"
FRASE_SO_FICHA_TEMA = ("a citação {r} foi conferida só na ficha oficial do tema, e o acórdão não foi lido: confira "
                       "no inteiro teor antes do protocolo")






ROTULO_TESE_NA_FICHA = "tese firmada conferida na ficha oficial do tema; acórdão não lido"
FRASE_TESE_NA_FICHA = ("a citação {r} foi conferida na ficha oficial do tema, que traz o número, a situação e a tese "
                       "firmada; a peça cita dele só a tese, e o acórdão não foi lido: se a peça passar a atribuir "
                       "ao acórdão trecho, ementa ou fundamento do voto, confira no inteiro teor antes do protocolo")



_RX_ALEM_DA_TESE = re.compile(
    r"(?i)\bementa\b|\bvotos?\b|\bvotou\b|\bratio\b|\braz(?:ão|ões|ao|oes)\s+de\s+decidir|\bfundament|"
    r"\brelator(?:a)?\b|\bconsign(?:ou|ado|ada)\b|\bassent(?:ou|ado|ada)\b|\bobter\s+dictum\b|"
    r"\binteiro\s+teor\b|\bacórdão\s+(?:diz|afirma|afirmou|registra|registrou|destaca|destacou)\b|"
    r"\bnas\s+palavras\b|\btrecho\b|\btranscri")

_RX_ASPA_QUALQUER = re.compile(r"“([^”]*)”|\"([^\"]*)\"|«([^»]*)»")


def _vizinhanca_do_julgado(pars, por_par, i):
    '{"alem_da_tese", "bloco", "aspas"} em volta do julgado citado no parágrafo `i`: o parágrafo inteiro (não'






    par, em_bloco = pars[i]
    textos = [par]
    bloco = bool(em_bloco)
    if i > 0 and not pars[i - 1][1] and not por_par[i - 1][0]:
        textos.append(pars[i - 1][0])
    if i + 1 < len(pars):
        seg, seg_bloco = pars[i + 1]
        if seg_bloco or par.rstrip().endswith(":"):
            bloco = True
        if not seg_bloco and (not por_par[i + 1][0] or par.rstrip().endswith(":")):
            textos.append(seg)
    aspas = []
    alem = False
    for t in textos:
        aspas += [_norm(m.group(1) or m.group(2) or m.group(3) or "") for m in _RX_ASPA_QUALQUER.finditer(t)]
        fora = _RX_ASPA_QUALQUER.sub(" ", t)
        if _RX_ALEM_DA_TESE.search(fora) or any(ch in fora for ch in "\"“”«»"):
            alem = True
    return {"alem_da_tese": alem, "bloco": bloco, "aspas": aspas}


def _tema_conferido(v):
    """O tema CONFIRMADO sem motivo, divergência, sinal, estado de conferência nem dúvida de integridade."""
    return (isinstance(v, dict) and v.get("veredito") == "CONFIRMADO" and not _s(v.get("motivo"))
            and not v.get("divergencias") and v.get("sinal") in (None, "")
            and v.get("estado_conferencia") in (None, "")
            and v.get("integridade") in (None, "", INTEGRIDADE_LIMPA))


def _so_ficha_tema(v, tipo):
    """True quando o julgado foi conferido só na ficha oficial do tema (evidência edicao_oficial)."""
    return tipo == "julgado" and _tipo_evidencia(v) == "edicao_oficial"


def _so_tese_na_ficha(v, c, temas_conferidos=()):
    'True só no caso que a decisão do titular de 08/12/2026 libera: o julgado CONFIRMADO na ficha oficial do'






    if not (isinstance(v, dict) and isinstance(c, dict)) or not _so_ficha_tema(v, c.get("tipo")):
        return False
    if v.get("veredito") != "CONFIRMADO" or _s(v.get("motivo")) or v.get("divergencias"):
        return False
    for campo in ("ressalva", "sinal", "estado_conferencia"):
        if v.get(campo) not in (None, ""):
            return False
    if v.get("integridade") not in (None, "", INTEGRIDADE_LIMPA):
        return False
    if "transcricao" not in c or not isinstance(c.get("transcricao"), str) or c["transcricao"].strip():
        return False
    frases = [str((o or {}).get("frase") or (o or {}).get("paragrafo") or "")
              for o in (c.get("ocorrencias") or []) if isinstance(o, dict)]
    if not frases or not all(f.strip() for f in frases):
        return False
    if any(_RX_ALEM_DA_TESE.search(f) for f in frases):
        return False
    viz = c.get("vizinhanca")
    if (not isinstance(viz, dict) or viz.get("alem_da_tese") is not False or viz.get("bloco") is not False
            or not isinstance(viz.get("aspas"), list)):
        return False
    for a in viz["aspas"]:
        a_n = _norm(a).strip(" .,;:")
        if not a_n or not any(isinstance(t, str) and a_n in t for t in temas_conferidos):
            return False
    return True


def _rotulo_frase_sem_teor(v, tipo):
    """O rótulo e a frase do julgado cujo inteiro teor não foi lido: a ficha do tema ou a ementa."""
    if _so_ficha_tema(v, tipo):
        return ROTULO_SO_FICHA_TEMA, FRASE_SO_FICHA_TEMA
    return ROTULO_SO_EMENTA, FRASE_SO_EMENTA
FRASE_CANDIDATOS = ("revisão necessária: mais de um documento da fonte oficial casa com a citação {r}{c}; o "
                    "advogado escolhe o certo antes do protocolo")
FRASE_FORA_DO_RECORTE = ("a citação {r} não foi localizada no recorte consultado da fonte oficial: confira antes do "
                         "protocolo")
FRASE_SUMULA_FORA_DA_EDICAO = ("verificação pendente da citação {r}: não consta da edição oficial vigente, pode estar "
                               "cancelada; confira antes do protocolo")
FRASE_FORA_DE_VIGOR = "a citação {r} foi {sit} em {data}{ato}: ela precisa sair da peça ou ser trocada"
FRASE_RECUSADA = ("a citação {r} ainda não teve a verificação independente concluída: a resposta do verificador "
                  "para ela não passou na conferência e a verificação dela precisa ser refeita")
FRASE_INTEGRIDADE = ("a verificação da citação {r} está com a integridade em dúvida (o verificador declarou ter "
                     "visto dado que não devia) e precisa ser refeita antes da entrega")
FRASE_INTEGRIDADE_AVISO = ("a verificação da citação {r} está com a integridade em dúvida (o verificador declarou "
                           "ter visto dado que não devia): confira-a antes do protocolo")


FRASE_RESSALVA = "a citação {r} foi confirmada com uma ressalva do verificador, a conferir antes do protocolo: {x}"
FRASE_RESSALVA_POR_VEREDITO = {
    "CONFIRMADO": FRASE_RESSALVA,
    "PARCIAL": ("a citação {r} confere só em parte com a fonte oficial, e o verificador deixou uma ressalva, a "
                "conferir antes do protocolo: {x}"),
    "NAO_CONFIRMADO": "o verificador deixou uma ressalva sobre a citação {r}, que não se confirmou: {x}",
    "INDISPONIVEL": ("a citação {r} não pôde ser conferida (a fonte oficial não respondeu), e o verificador deixou "
                     "uma ressalva, a conferir antes do protocolo: {x}"),
}


FRASE_LEITURA_NAO_CONFERIDA = ("a leitura da ressalva da citação {r} foi registrada, mas não foi conferida nas "
                               "mensagens do advogado nesta conversa: confirme com ele antes do protocolo")
FRASE_RESSALVA_A_LER = ("a citação {r} foi confirmada com uma ressalva do verificador que o advogado precisa ler "
                        "antes da entrega: {x}")
FRASE_SINAL_NO_CONFIRMADO = "a citação {r} foi confirmada, mas o verificador apontou um sinal contra ela{m}: {x}"
FRASE_SINAL_NO_CONFIRMADO_A_LER = ("a citação {r} foi confirmada, mas o verificador apontou um sinal contra ela{m}, "
                                   "que o advogado precisa ler antes da entrega: {x}")
MARCA_DE_MEMORIA = " (de memória, não conferido na fonte)"
FRASE_LACUNA = ("a citação {r} foi confirmada sem que o verificador declarasse a vigência (a superação do julgado "
                "não foi conferida): confira antes do protocolo")


FRASE_INDISPONIVEL = "a fonte oficial da citação {r} não respondeu: confira antes do protocolo"
FRASE_INDISPONIVEL_N = "a fonte oficial não respondeu para {n} citações ({lista}): confira-as antes do protocolo"
FRASE_SEM_VEREDITO = "a citação {r} ainda não teve a verificação independente concluída"
FRASE_SEM_VEREDITO_N = "{n} citações ainda não tiveram a verificação independente concluída ({lista})"
FRASE_RECUSADA_N = ("{n} citações ainda não tiveram a verificação independente concluída: a resposta do verificador "
                    "para elas não passou na conferência e a verificação delas precisa ser refeita ({lista})")
FRASE_INTEGRIDADE_N = ("a verificação de {n} citações está com a integridade em dúvida (o verificador declarou ter "
                       "visto dado que não devia) e precisa ser refeita antes da entrega ({lista})")
FRASE_INTEGRIDADE_AVISO_N = ("a verificação de {n} citações está com a integridade em dúvida (o verificador declarou "
                             "ter visto dado que não devia): confira-as antes do protocolo ({lista})")
FRASE_LACUNA_N = ("{n} citações foram confirmadas sem que o verificador declarasse a vigência (a superação do "
                  "julgado não foi conferida): confira-as antes do protocolo ({lista})")
FRASE_SEM_ALVO = ("a resposta do verificador das citações {lista} afirma que ele viu dado que não devia, sem dizer "
                  "de qual citação: a verificação delas precisa ser refeita antes da entrega")
FRASE_SEM_ALVO_AVISO = ("a resposta do verificador das citações {lista} afirma que ele viu dado que não devia, sem "
                        "dizer de qual citação: confira-as antes do protocolo")


FRASE_INDISPONIVEL_INDICIO = ("a fonte oficial da citação {r} não respondeu; o indício que o verificador encontrou "
                              "não aponta contra ela, mas a conferência não se concluiu: confira antes do protocolo")
FRASE_INDISPONIVEL_INDICIO_N = ("a fonte oficial não respondeu para {n} citações ({lista}); o indício que o "
                                "verificador encontrou não aponta contra elas, mas a conferência não se concluiu: "
                                "confira-as antes do protocolo")
FRASE_SINAL_NEUTRO_NO_CONFIRMADO = ("a citação {r} foi confirmada, e o verificador anotou um indício que não aponta "
                                    "contra ela{m}: {x}")
FRASE_SENTIDO_NAO_DECLARADO = ("o verificador não declarou se o sinal sobre a citação {r} é contra ou a favor dela: "
                               "o sinal foi tratado como contrário")
FRASE_SENTIDO_NAO_DECLARADO_N = ("o verificador não declarou se o sinal é contra ou a favor de {n} citações ({lista}): "
                                 "o sinal foi tratado como contrário")
FRASE_SENTIDO_CONFLITANTE = ("o verificador declarou o sinal sobre a citação {r} como não contrário, mas o texto "
                             "dele aponta contra a citação: o sinal foi tratado como contrário")
FRASE_SENTIDO_CONFLITANTE_N = ("o verificador declarou o sinal sobre {n} citações ({lista}) como não contrário, mas "
                               "o texto dele aponta contra elas: o sinal foi tratado como contrário")
MARCA_DE_MEMORIA_CURTA = " (de memória, não conferido)"
_RX_PREFIXO_MEMORIA = re.compile(r"^\s*de\s+mem[óo]ria\s*,?\s*(?:e\s+)?n[ãa]o\s+conferid[oa](?:\s+na\s+fonte)?\s*[:.;-]\s*",
                                 re.I)


FRASE_CONTRADICAO = ("o texto do verificador sobre a citação {r} fala em outro resultado ({ditos}) que não o "
                     "registrado ({ve}): confira a citação na fonte antes do protocolo")


def _agregar(rs, um, varios):
    """Uma frase para a lista de rótulos: a de um com uma citação, a agregada com mais."""
    if not rs:
        return []
    if len(rs) == 1:
        return [um.format(r=rs[0])]
    return [varios.format(n=len(rs), lista="; ".join(rs))]


def _correcao_ao_advogado(v):
    'A correção do verificador como pode chegar ao advogado: passada pelo filtro do vocabulário'

    corr, limpo = _texto_ao_advogado(v.get("correcao"))
    return corr if limpo else ""


def _ao_advogado(v, campo):
    """O texto do campo como pode chegar ao advogado (filtro do vocabulário interno), ou vazio."""
    t, limpo = _texto_ao_advogado(v.get(campo))
    return t if limpo else ""


FRASE_TEOR_FORA_DO_LOTE = ("o julgado {r} foi localizado na fonte oficial (metadados, ementa ou resumo do desfecho), "
                           "mas o inteiro teor não está disponível neste lote: a citação segue pendente de "
                           "conferência; isso não indica que o julgado não exista; confira no inteiro teor antes "
                           "do protocolo")
FRASE_TRECHO_NAO_CONFIRMADO = ("o inteiro teor oficial do julgado {r} foi lido e não sustenta o trecho citado{d}: "
                               "corrija a transcrição ou retire-a antes do protocolo")
FRASE_SEM_RESULTADO = ("a busca na fonte oficial não trouxe resultado para o julgado {r}{c}: isso não prova que ele "
                       "não exista; confira a referência antes do protocolo")


def _divergencias_ao_advogado(v, n=3):
    partes = []
    for d in (v.get("divergencias") or [])[:n]:
        if not isinstance(d, dict):
            continue
        peca, fonte = _ao_advogado(d, "peca"), _ao_advogado(d, "fonte")
        if peca and fonte:
            partes.append(f"a peça diz «{_cortar(peca, 120)}», o texto oficial diz «{_cortar(fonte, 120)}»")
        elif peca:
            partes.append(f"a passagem «{_cortar(peca, 160)}» não está no texto oficial")
    return "; ".join(partes)


def _frase_do_veredito(r, v, tipo=None):
    ve = v.get("veredito")
    est = v.get("estado_conferencia")
    if est == ESTADO_TEOR_FORA_DO_LOTE and ve == "PARCIAL":
        return FRASE_TEOR_FORA_DO_LOTE.format(r=r)
    if est == ESTADO_TRECHO_NAO_CONFIRMADO or (ve == "NAO_CONFIRMADO" and v.get("motivo") == MOTIVO_TRECHO_NAO_CONFIRMADO):
        d = _divergencias_ao_advogado(v)
        return FRASE_TRECHO_NAO_CONFIRMADO.format(r=r, d=f" ({d})" if d else "")
    if est == ESTADO_SEM_RESULTADO and ve == "INDISPONIVEL":
        cob = _ao_advogado(v, "ressalva")
        return FRASE_SEM_RESULTADO.format(r=r, c=f" ({_cortar(cob, 200)})" if cob else "")
    sinal = _ao_advogado(v, "sinal")
    memoria = bool(sinal) and _sinal_de_memoria(v)
    if memoria:

        sinal = _RX_PREFIXO_MEMORIA.sub("", sinal, count=1) or sinal
    if memoria:
        com_sinal = f"; o verificador aponta, de memória, não conferido na fonte: {_cortar(sinal)}"
    else:
        com_sinal = f"; sinal encontrado pelo verificador: {_cortar(sinal)}" if sinal else ""
    if ve == "INDISPONIVEL" and memoria:



        return (f"a fonte oficial da citação {r} não respondeu; o verificador aponta um sinal contra ela, de "
                f"memória, não conferido na fonte ({_cortar(sinal)}): confira esse ponto primeiro, antes do "
                "protocolo")
    if v.get("motivo") == MOTIVO_FORA_DO_RECORTE and ve in ("NAO_CONFIRMADO", "INDISPONIVEL"):

        fr = FRASE_SUMULA_FORA_DA_EDICAO if tipo == "sumula" else FRASE_FORA_DO_RECORTE
        return fr.format(r=r) + com_sinal
    if ve == "NAO_CONFIRMADO":
        vig = _vigencia_estruturada(v) or {}
        if v.get("motivo") == "fonte_contraria" and vig.get("situacao") in SITUACOES_FORA_DE_VIGOR:
            ato = _ao_advogado(vig, "ato")
            data = _ao_advogado(vig, "data")
            return FRASE_FORA_DE_VIGOR.format(r=r, sit=vig["situacao"], data=data or "data informada na fonte",
                                              ato=f" ({_cortar(ato, 160)})" if ato else "") + com_sinal
        if v.get("motivo") == "fonte_contraria":
            return f"a fonte oficial contradiz a citação {r}: ela precisa sair da peça ou ser trocada" + com_sinal

        return (f"a citação {r} não foi encontrada na fonte oficial consultada: confira a referência antes do "
                "protocolo" + com_sinal)
    if ve == "PARCIAL" and v.get("motivo") == MOTIVO_CANDIDATOS:
        cands = [_texto_ao_advogado(x if isinstance(x, str) else
                                    " ".join(str(y) for y in x.values() if isinstance(y, (str, int))))
                 for x in (v.get("candidatos") or [])]
        lista = "; ".join(_cortar(t, 80) for t, limpo in cands if limpo and t)
        return FRASE_CANDIDATOS.format(r=r, c=f" ({lista})" if lista else "") + com_sinal
    if ve == "PARCIAL" and v.get("motivo") == MOTIVO_SO_EMENTA:
        return _rotulo_frase_sem_teor(v, tipo)[1].format(r=r) + com_sinal
    if ve == "PARCIAL":
        corr = _correcao_ao_advogado(v)
        return (f"a citação {r} confere só em parte com a fonte oficial e precisa ser corrigida antes do "
                f"protocolo" + (f" ({_cortar(corr)})" if corr else "") + com_sinal)
    if ve == "INDISPONIVEL":
        if sinal:

            return (f"a fonte oficial da citação {r} não respondeu, mas antes disso o verificador encontrou um "
                    f"sinal forte contra ela ({_cortar(sinal)}): confira antes do protocolo")
        return f"a fonte oficial da citação {r} não respondeu: confira antes do protocolo"
    if ve == VEREDITO_RECUSADO:
        return FRASE_RECUSADA.format(r=r)
    return None






CHAVE_REFAZER = "pedidos_a_refazer"


def _pedidos_a_refazer(pasta, plano, fora=()):
    """[{lote, ids, comando}] dos lotes com devolução registrada uma vez só e citação recusada ou sem veredito."""
    vered = plano.get("vereditos") or {}
    devs = plano.get("devolucoes") or {}
    script = os.path.abspath(__file__)
    out = []
    for lote in plano.get("lotes") or []:
        dev = devs.get(str(lote.get("k")))
        if not isinstance(dev, dict) or dev.get("historico"):
            continue
        ids = [i for i in lote.get("ids") or [] if i not in fora and (
            not isinstance(vered.get(i), dict) or vered[i].get("veredito") == VEREDITO_RECUSADO)]
        if not ids:
            continue
        out.append({"lote": lote["k"], "ids": ids,
                    "comando": f'python {_q(script)} pedido --pasta {_q(os.path.abspath(pasta))} --lote {lote["k"]} '
                               "--arquivo"})
    return out


def situacao(pasta, texto=None):
    """{"estado", "bloqueios", "pendencias", "tabela", "rodada"} da verificação das citações."""
    base = {"estado": None, "bloqueios": [], "pendencias": [], "tabela": [], "rodada": 0, "avisos": []}
    cits_texto, nao_rec = _extrair(texto) if texto is not None else (None, None)


    if nao_rec is not None:
        base["avisos"] = _frases_nao_reconhecidas(nao_rec)
    if cits_texto is not None and not cits_texto:
        base["estado"] = "sem_citacoes"
        base["pendencias"] = list(base["avisos"])
        return base
    plano, erro = _ler_plano(pasta)
    if plano is None:
        base["estado"] = "sem_plano"
        frase = FRASE_SEM_PLANO if not erro else FRASE_SEM_PLANO + " (o registro dela está ilegível)"
        base["bloqueios"] = [frase]
        base["pendencias"] = [frase] + base["avisos"]
        return base
    if nao_rec is None:
        base["avisos"] = _frases_nao_reconhecidas(plano.get("nao_reconhecidas"))
    base["rodada"] = int(plano.get("rodada") or 1)
    if texto is not None and sha_texto(texto) != plano.get("redacao_sha"):
        base["estado"] = "texto_mudou"
        base["bloqueios"] = [FRASE_TEXTO_MUDOU]
        base["pendencias"] = [FRASE_TEXTO_MUDOU] + base["avisos"]
        return base
    cits = plano.get("citacoes") or []
    if not cits:
        base["estado"] = "sem_citacoes"
        base["pendencias"] = list(base["avisos"])
        return base
    vered = plano.get("vereditos") or {}
    fora = {x.get("id") for x in plano.get("nao_verificadas") or [] if isinstance(x, dict)}
    risco_baixo = (_estado_da_peca(pasta) or {}).get("risco") == "baixo"


    temas_conferidos = [_norm(c.get("transcricao")) for c in cits
                        if isinstance(c, dict) and c.get("tipo") == "tema" and c.get("id") not in fora
                        and _s(c.get("transcricao")) and _tema_conferido(vered.get(c.get("id")))]
    frases = []
    sem_prova = []
    ambiguas = []
    integridade = []
    indisponiveis = []
    indisp_indicio = []
    sem_sentido = []
    sentido_conflito = []
    sem_veredito = []
    recusadas = []
    lacunas = []
    a_ler = []
    falta = False
    ruim = False
    for c in cits:
        r = _rotulo(c)
        v = vered.get(c["id"]) if isinstance(vered.get(c["id"]), dict) else None
        if c["id"] in fora:
            base["tabela"].append({"citacao": r, "veredito": "NAO_VERIFICADA",
                                   "situacao": "não verificada (além do limite)", "fonte": "", "mudanca": "",
                                   "aplicabilidade": APLICABILIDADE})
            continue
        if v is None:
            falta = True
            sem_veredito.append(r)
            base["tabela"].append({"citacao": r, "veredito": "PENDENTE", "situacao": "sem veredito",
                                   "fonte": "", "mudanca": "", "aplicabilidade": APLICABILIDADE})
            continue
        linha = {"citacao": r, "veredito": v.get("veredito"),
                 "situacao": _ROTULO_VEREDITO.get(v.get("veredito"), ""),
                 "fonte": (v.get("fonte_oficial") or {}).get("url", ""),
                 "mudanca": _correcao_ao_advogado(v),


                 "aplicabilidade": APLICABILIDADE}
        base["tabela"].append(linha)
        motivo_v = v.get("motivo") or ""
        vig_e = _vigencia_estruturada(v) or {}
        if motivo_v == MOTIVO_FORA_DO_RECORTE and v.get("veredito") in ("NAO_CONFIRMADO", "INDISPONIVEL"):
            linha["situacao"] = ROTULO_SUMULA_FORA_DA_EDICAO if c.get("tipo") == "sumula" else ROTULO_FORA_DO_RECORTE
        elif v.get("veredito") == "PARCIAL" and motivo_v == MOTIVO_CANDIDATOS:
            linha["situacao"] = ROTULO_CANDIDATOS
        elif v.get("veredito") == "PARCIAL" and motivo_v == MOTIVO_SO_EMENTA:
            linha["situacao"] = _rotulo_frase_sem_teor(v, c.get("tipo"))[0]
        elif vig_e.get("situacao") in SITUACOES_FORA_DE_VIGOR and v.get("veredito") == "NAO_CONFIRMADO":
            linha["situacao"] = f"{vig_e['situacao']} em {_ao_advogado(vig_e, 'data') or 'data informada na fonte'}"
            linha["ato_oficial"] = {"ato": _ao_advogado(vig_e, "ato"), "fonte": str(vig_e.get("fonte_url") or "")}
        if v.get("estado_conferencia") in ROTULO_ESTADO:
            linha["situacao"] = ROTULO_ESTADO[v["estado_conferencia"]]
        if v.get("veredito") == "CONFIRMADO" and c.get("tipo") == "julgado":
            if _tipo_evidencia(v) in EVIDENCIA_ORIGINAL:
                if _s(c.get("transcricao")):
                    linha["prova"] = ROTULO_TRECHO_NO_ORIGINAL
                ev_l = v.get("evidencia") if isinstance(v.get("evidencia"), dict) else {}
                if _tipo_evidencia(v) == "acervo_integras" and _s(ev_l.get("seq_documento")):

                    linha["fonte_verificavel"] = {
                        "endereco": (v.get("fonte_oficial") or {}).get("url", ""),
                        "documento": str(ev_l.get("seq_documento")),
                        "arquivo": str(ev_l.get("arquivo") or ""),
                        "edicao": str(ev_l.get("dataset_versao") or ""),
                        "sha256": str(ev_l.get("sha256") or ""),
                        "localizacao": ev_l.get("localizacao") or "",
                    }
            elif _so_tese_na_ficha(v, c, temas_conferidos):



                linha["situacao"] = ROTULO_TESE_NA_FICHA
                base["avisos"].append(FRASE_TESE_NA_FICHA.format(r=r))
            else:




                rot_st, fr_st = _rotulo_frase_sem_teor(v, "julgado")
                linha["situacao"] = rot_st
                if risco_baixo:
                    base["avisos"].append(fr_st.format(r=r))
                else:
                    ruim = True
                    frases.append(fr_st.format(r=r))
        if v.get("veredito") == VEREDITO_RECUSADO:

            falta = True
            linha["motivo_recusa"] = v.get("recusa") or ""
            if str(v.get("recusa") or "").endswith("sem veredito"):
                sem_veredito.append(r)
            else:
                recusadas.append(r)
            continue


        if v.get("tribunal_do_verificador"):
            linha["tribunal"] = f"{v['tribunal_do_verificador']} (declarado pelo verificador; a peça não o diz)"
        sinal = _ao_advogado(v, "sinal")
        memoria = bool(sinal) and _sinal_de_memoria(v)
        sentido, declarado = _sentido_do_sinal(v)
        conflito = bool(sinal) and sentido != SENTIDO_CONTRA and _texto_aponta_contra(sinal)
        if conflito:

            sentido_declarado = sentido
            sentido = SENTIDO_CONTRA
            sentido_conflito.append(r)
        contra = bool(sinal) and sentido == SENTIDO_CONTRA
        if sinal and not declarado:
            sem_sentido.append(r)
        if sinal:
            linha["sinal"] = _cortar(sinal, 120)
            rot_sentido = {SENTIDO_CONTRA: "contra a citação", SENTIDO_A_FAVOR: "a favor da citação",
                           SENTIDO_NEUTRO: "neutro"}
            linha["sinal_sentido"] = (rot_sentido[sentido]
                                      + ("" if declarado else " (sentido não declarado; tratado como contrário)")
                                      + (f" (declarado {rot_sentido[sentido_declarado]}, mas o texto aponta contra; "
                                         "tratado como contrário)" if conflito else ""))
            if memoria:
                linha["sinal_origem"] = "de memória, não conferido na fonte"
        ressalva = _ao_advogado(v, "ressalva")
        if v.get("vigencia_a_ler") and v.get("veredito") == "CONFIRMADO":
            vig = " ".join(str(v.get("vigencia") or "").split())
            ressalva = "; ".join(x for x in (ressalva, f"a vigência registrada fala em cancelamento ou revogação: {vig}") if x)
        confirmado = v.get("veredito") == "CONFIRMADO"
        lida = _s(v.get("ressalva_lida_em"))
        ditos = [d for d in (v.get("contradicao") or []) if d in _ROTULO_VEREDITO]
        contradicao = (FRASE_CONTRADICAO.format(r=r, ditos=", ".join(_ROTULO_VEREDITO[d] for d in ditos),
                                                ve=_ROTULO_VEREDITO.get(v.get("veredito"), ""))
                       if ditos else "")
        if contradicao:
            linha["contradicao"] = "o texto do verificador fala em outro resultado"
        if ressalva:
            linha["ressalva"] = _cortar(ressalva, 120)
        if confirmado and contradicao and not lida:

            ruim = True
            a_ler.append({"id": c["id"], "citacao": r})
            linha["ressalva_lida"] = "não"
            frases.append(contradicao)
            if ressalva:
                frases.append(FRASE_RESSALVA_A_LER.format(r=r, x=_cortar(ressalva)))
            if contra:
                m = MARCA_DE_MEMORIA if memoria else ""
                frases.append(FRASE_SINAL_NO_CONFIRMADO_A_LER.format(r=r, m=m, x=_cortar(sinal)))
        elif confirmado and (ressalva or contra or contradicao):


            m = MARCA_DE_MEMORIA if memoria else ""
            if not risco_baixo and not lida:
                ruim = True
                a_ler.append({"id": c["id"], "citacao": r})
                linha["ressalva_lida"] = "não"
                if ressalva:
                    frases.append(FRASE_RESSALVA_A_LER.format(r=r, x=_cortar(ressalva)))
                if contra:
                    frases.append(FRASE_SINAL_NO_CONFIRMADO_A_LER.format(r=r, m=m, x=_cortar(sinal)))
            else:
                if contradicao:
                    base["avisos"].append(contradicao)
                if lida:
                    conf = (v.get("ressalva_lida") or {}).get("conferencia") or {}
                    if conf.get("estado") == "conferida":
                        linha["ressalva_lida"] = "sim"
                    else:


                        linha["ressalva_lida"] = "sim, não conferida nas mensagens dele"
                        base["avisos"].append(FRASE_LEITURA_NAO_CONFERIDA.format(r=r))
                if ressalva:
                    base["avisos"].append(FRASE_RESSALVA.format(r=r, x=_cortar(ressalva)))
                if contra:
                    base["avisos"].append(FRASE_SINAL_NO_CONFIRMADO.format(r=r, m=m, x=_cortar(sinal)))
                elif sinal and sentido == SENTIDO_NEUTRO:
                    base["avisos"].append(FRASE_SINAL_NEUTRO_NO_CONFIRMADO.format(r=r, m=m, x=_cortar(sinal)))
        elif confirmado and sinal and sentido == SENTIDO_NEUTRO:

            m = MARCA_DE_MEMORIA if memoria else ""
            base["avisos"].append(FRASE_SINAL_NEUTRO_NO_CONFIRMADO.format(r=r, m=m, x=_cortar(sinal)))
        else:
            if ressalva:
                fr = FRASE_RESSALVA_POR_VEREDITO.get(v.get("veredito"), FRASE_RESSALVA)
                base["avisos"].append(fr.format(r=r, x=_cortar(ressalva)))
            if contradicao:
                base["avisos"].append(contradicao)
        if confirmado and c.get("tipo") == "julgado" and not _s(v.get("vigencia")):
            linha["lacuna"] = "vigência não declarada pelo verificador (superação não conferida)"
            lacunas.append(r)
        if _s(v.get("integridade")):
            linha["integridade"] = "em dúvida"
            linha["situacao"] = (linha["situacao"] + " (integridade em dúvida)").strip()
            integridade.append(r)
        if v.get("proveniencia") == "nao_conferida":
            sem_prova.append(r)
        elif v.get("proveniencia") == "ambigua":
            ambiguas.append(r)
        fora_rec = motivo_v == MOTIVO_FORA_DO_RECORTE
        if v.get("veredito") == "INDISPONIVEL" and not sinal and not fora_rec:
            ruim = True
            indisponiveis.append(r)
            continue
        if v.get("veredito") == "PARCIAL" and motivo_v == MOTIVO_SO_EMENTA and risco_baixo:

            base["avisos"].append(_frase_do_veredito(r, v, c.get("tipo")))
            continue
        if v.get("veredito") == "INDISPONIVEL" and not contra and not fora_rec:


            ruim = True
            indisp_indicio.append(r + (MARCA_DE_MEMORIA_CURTA if memoria else ""))
            continue
        f = _frase_do_veredito(r, v, c.get("tipo"))
        if f:
            ruim = True
            frases.append(f)

    frases = (_agregar(sem_veredito, FRASE_SEM_VEREDITO, FRASE_SEM_VEREDITO_N)
              + _agregar(recusadas, FRASE_RECUSADA, FRASE_RECUSADA_N)
              + frases + _agregar(indisponiveis, FRASE_INDISPONIVEL, FRASE_INDISPONIVEL_N)
              + _agregar(indisp_indicio, FRASE_INDISPONIVEL_INDICIO, FRASE_INDISPONIVEL_INDICIO_N))
    base["avisos"] += _agregar(lacunas, FRASE_LACUNA, FRASE_LACUNA_N)
    base["avisos"] += _agregar(sem_sentido, FRASE_SENTIDO_NAO_DECLARADO, FRASE_SENTIDO_NAO_DECLARADO_N)
    base["avisos"] += _agregar(sentido_conflito, FRASE_SENTIDO_CONFLITANTE, FRASE_SENTIDO_CONFLITANTE_N)

    por_id = {c["id"]: c for c in cits}
    for k_dev, dev in sorted((plano.get("devolucoes") or {}).items(), key=lambda x: str(x[0])):
        if not (isinstance(dev, dict) and _s(dev.get("integridade_sem_alvo"))):
            continue
        lote = next((l for l in plano.get("lotes") or [] if str(l.get("k")) == str(k_dev)), None)
        rs = [_rotulo(por_id[i]) for i in (lote or {}).get("ids") or [] if i in por_id and i not in fora]
        if not rs:
            continue
        if not risco_baixo:
            frases.append(FRASE_SEM_ALVO.format(lista="; ".join(rs)))
            ruim = True
        else:
            base["avisos"].append(FRASE_SEM_ALVO_AVISO.format(lista="; ".join(rs)))
    if fora:
        n = len(fora)
        frases.append(f"{n} citações além do limite não passaram pela verificação independente" if n > 1
                      else "1 citação além do limite não passou pela verificação independente")
        ruim = True
    if sem_prova and not risco_baixo:




        n = len(sem_prova)
        quem = (f"{n} citações foram dadas como conferidas" if n > 1
                else f"a citação {sem_prova[0]} foi dada como conferida")
        frases.append(FRASE_SEM_PROVA.format(n=quem))
        ruim = True
    if ambiguas and not risco_baixo:

        n = len(ambiguas)
        quem = (f"{n} citações foram dadas como conferidas" if n > 1
                else f"a citação {ambiguas[0]} foi dada como conferida")
        frases.append(FRASE_AMBIGUA.format(n=quem))
        ruim = True
    if integridade:


        if not risco_baixo:
            frases += _agregar(integridade, FRASE_INTEGRIDADE, FRASE_INTEGRIDADE_N)
            ruim = True
        else:
            base["avisos"] += _agregar(integridade, FRASE_INTEGRIDADE_AVISO, FRASE_INTEGRIDADE_AVISO_N)
    if a_ler:
        base["ressalvas_a_ler"] = a_ler
    refazer = _pedidos_a_refazer(pasta, plano, fora)
    if refazer:
        base[CHAVE_REFAZER] = refazer
    base["bloqueios"] = list(frases)
    base["pendencias"] = list(frases) + base["avisos"]
    base["estado"] = "incompleta" if falta else ("bloqueia" if ruim else "ok")
    return base


FRASE_ACRESCIDA = ("a citação {r} está na peça entregue e não foi confirmada pela verificação independente "
                   "na fonte oficial: entrou depois da verificação ou não se confirmou")
FRASE_ALTERADA = ("a citação {r} está na peça entregue com texto diferente do que a verificação independente "
                  "confirmou (a frase, o parágrafo ou a transcrição dela mudou depois da verificação): ela "
                  "precisa ser verificada de novo")

_ASPAS_DUPLAS = dict.fromkeys(map(ord, "“”„‟«»″"), '"')
_ASPAS_DUPLAS.update(dict.fromkeys(map(ord, "‘’‚‛′"), "'"))
_ASPAS_DUPLAS.update(dict.fromkeys(map(ord, "–—‒―"), "-"))


def _forma(s):
    'O texto sem a forma: sem marca de markdown (título, bloco, ênfase, realce), sem a marca de'


    t = _RX_PENDENCIA.sub(" ", str(s or ""))
    t = re.sub(r"\[[^\[\]]{0,600}?\bA CONFERIR\b[^\[\]]{0,600}?\]", " ", t, flags=re.I)
    t = re.sub(r"(?m)^\s*(?:#+|>+)\s?", "", t)
    t = t.replace("==", "").replace("…", "...").translate(_ASPAS_DUPLAS)


    t = _RX_MARCA_DIALETO.sub(" ", t)
    t = re.sub(r"[*_`~|]", "", t)
    return re.sub(r"\s+", "", t).casefold()


_RX_MARCA_DIALETO = re.compile(r":::[ \t]*(?:[a-z]+\b)?|(?:(?<=\s)|^)(?:--|>>)(?=\s)", re.M)


def _de_bloco(paragrafo):
    'O parágrafo da redação é um bloco do dialeto («::: pedidos ...», «::: tabela ...»)? O .docx dá'

    return str(paragrafo or "").lstrip().startswith(":::")


def _mesma_citacao(entregue, verificada, texto_entregue):
    'A citação da peça entregue é a que a verificação confirmou: a mesma regra do carregamento da'




    occ_v = [(_forma(o.get("paragrafo")), _forma(o.get("frase")), _de_bloco(o.get("paragrafo")))
             for o in verificada.get("ocorrencias") or [] if isinstance(o, dict)]
    if not occ_v:
        return False
    for o in entregue.get("ocorrencias") or []:
        p_e = _forma(o.get("paragrafo"))

        if not (p_e and any(p_v and f_v and p_e in p_v and (f_v in p_e or (bloco and p_e in f_v))
                            for p_v, f_v, bloco in occ_v)):
            return False
    tr = _forma(verificada.get("transcricao"))
    return not tr or tr in texto_entregue


def citacoes_sem_confirmacao(pasta, texto, paragrafo_por_linha=True):
    'As citações de `texto` (o da peça ENTREGUE, não o da redação) sem CONFIRMADO no plano da pasta,'






    if texto is None:
        raise Recusa("o texto da peça entregue não se lê")
    cits = extrair(re.sub(r"\n+", "\n\n", texto) if paragrafo_por_linha else texto)
    if not cits:
        return []
    plano, _erro = _ler_plano(pasta)
    confirmadas = {}
    if plano is not None:
        vered = plano.get("vereditos") or {}
        for c in plano.get("citacoes") or []:
            v = vered.get(c.get("id")) if isinstance(c, dict) else None
            if isinstance(v, dict) and v.get("veredito") == "CONFIRMADO":
                confirmadas.setdefault(c.get("chave"), []).append(c)
    t_forma = _forma(texto)
    out = []
    for c in cits:
        vs = confirmadas.get(c["chave"])
        if not vs:
            out.append(FRASE_ACRESCIDA.format(r=_rotulo(c)))
        elif not any(_mesma_citacao(c, v, t_forma) for v in vs):
            out.append(FRASE_ALTERADA.format(r=_rotulo(c)))
    return out


def pendencia_para_minuta(pasta, texto):
    """As pendências da verificação para a lista da minuta, em frase de advogado."""
    s = situacao(pasta, texto)
    if s["estado"] in ("ok", "sem_citacoes"):

        return list(s.get("avisos") or [])
    if s["estado"] == "sem_plano":
        return [FRASE_SEM_PLANO] + list(s.get("avisos") or [])
    return list(s["pendencias"])





def _ler_arquivo(p):
    with open(p, encoding="utf-8") as fh:
        return fh.read()




try:
    from escolha_do_metodo import texto_do_document_xml as _texto_do_document_xml_irmao
except Exception:
    _texto_do_document_xml_irmao = None


def _texto_do_document_xml(xml):
    if _texto_do_document_xml_irmao is not None:
        return _texto_do_document_xml_irmao(xml)
    import html
    return chr(10).join(html.unescape("".join(re.findall(r"<w:t[^>]*>([^<]*)</w:t>", p)))
                     for p in re.findall(r"<w:p[ >].*?</w:p>", xml or "", re.S))


def _partes(caminhos):
    if isinstance(caminhos, (list, tuple)):
        itens = [str(x) for x in caminhos if x is not None]
    elif isinstance(caminhos, str):
        itens = caminhos.split(";")
    else:
        return []
    return [x.strip() for x in itens if x and x.strip()]


def _resolver(caminho, base):
    c = os.path.expanduser(caminho)
    return c if os.path.isabs(c) else os.path.join(os.path.abspath(base or "."), c)


def ler_redacao(caminhos, base):
    'A LEITURA CANÔNICA da redação: a única forma de transformar o artefato da redação em texto'











    partes = _partes(caminhos)
    if not partes:
        return None
    textos = []
    for x in partes:
        alvo = _resolver(x, base)
        if not os.path.isfile(alvo):
            return None
        ext = os.path.splitext(alvo)[1].lower()
        try:
            if ext == ".docx":
                import zipfile
                with zipfile.ZipFile(alvo) as z:
                    doc = _texto_do_document_xml(z.read("word/document.xml").decode("utf-8"))

                    nomes = set(z.namelist())
                    notas = [_texto_do_document_xml(z.read(n).decode("utf-8"))
                             for n in ("word/footnotes.xml", "word/endnotes.xml") if n in nomes]
                textos.append((chr(10) * 2).join([doc] + [t for t in notas if t.strip()]))
            elif ext in (".md", ".txt"):
                with open(alvo, encoding="utf-8") as fh:
                    textos.append(fh.read())
            else:
                return None
        except Exception:
            return None
    return (chr(10) * 2).join(textos)


def _artefato_registrado(pasta):
    """O artefato da fase redação no PECA_STATE.json da pasta; Recusa quando não se lê."""
    state = os.path.join(os.path.abspath(pasta), PECA_STATE)
    try:
        with open(state, encoding="utf-8") as fh:
            st = json.load(fh)
    except Exception:
        raise Recusa("sem --texto, a redação vem do PECA_STATE.json da pasta, que não se lê aqui")
    red = ((st.get("fases") or {}).get("redacao") or {}) if isinstance(st, dict) else {}
    art = red.get("artefato") if isinstance(red, dict) else None
    if not _s(art):
        raise Recusa("o PECA_STATE.json da pasta não registra o arquivo da redação")
    return art


def texto_da_redacao(pasta, artefato=None):
    'O texto da redação como a fase de verificação o lê: o artefato registrado na fase redação do'



    if artefato is None:
        artefato = _artefato_registrado(pasta)
    else:
        for x in _partes(artefato):
            alvo = _resolver(x, pasta)
            if not os.path.isfile(alvo):
                raise FileNotFoundError(f"arquivo da redação não encontrado: {alvo}")
    t = ler_redacao(artefato, pasta)
    if t is None:
        raise Recusa("o texto da redação não se lê (registre-a como arquivo .md, .txt ou .docx)")
    return t


def _texto_registrado(pasta):
    'A redação registrada no PECA_STATE da pasta; sem ela, o arquivo que o `planejar --texto` gravou no plano'




    try:
        return texto_da_redacao(pasta)
    except (Recusa, OSError):
        pass
    plano, _erro = _ler_plano(pasta)
    origem = (plano or {}).get("arquivo_texto")
    if not isinstance(origem, str) or not origem.strip() or origem.startswith("("):
        return None
    try:
        return texto_da_redacao(pasta, origem)
    except (Recusa, OSError):
        return None






def _base_do_plugin():
    b = os.environ.get("DSR_CASO_BASE")
    if isinstance(b, str) and b.strip():
        return os.path.abspath(b.strip())
    return os.path.join(os.path.expanduser("~"), ".dissero")


def _caminho_do_pedido(pasta, k):
    chave = hashlib.sha256(os.path.normcase(os.path.realpath(pasta)).encode("utf-8")).hexdigest()[:16]
    return os.path.join(_base_do_plugin(), "pedidos", "%s-lote%d.txt" % (chave, int(k)))


def gravar_pedido(pasta, k, texto):
    destino = _caminho_do_pedido(pasta, k)
    os.makedirs(os.path.dirname(destino), exist_ok=True)
    with open(destino, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(texto if texto.endswith("\n") else texto + "\n")


    devolucao = os.path.join(os.path.abspath(pasta), "devolucao-lote%d.md" % int(k))
    script = os.path.abspath(__file__)
    return {"arquivo": destino, "lote": int(k), "bytes": len(texto.encode("utf-8")), "devolucao": devolucao,
            "registrar": (f'python {_q(script)} registrar --pasta {_q(os.path.abspath(pasta))} --lote {int(k)} '
                          f'--devolucao {_q(devolucao)} --agente-id <id do agente que voltou>')}


def gravar_pedido_curto(pasta, k, so_faltantes=False):
    'O pedido em arquivo com o prompt curto: o arquivo leva as citações (dado) entre uma linha de conferência no'



    cab, corpo = _partes_do_pedido(pasta, k, so_faltantes)
    plano = _plano_ou_recusa(pasta)
    lote = _lote(plano, k)
    marca = cab.split("\n", 1)[0]
    sha = hashlib.sha256(corpo.encode("utf-8")).hexdigest()[:16]
    linha = LINHA_CONFERENCIA.format(marca=marca, sha=sha)
    destino = _caminho_do_pedido(pasta, lote["k"])
    os.makedirs(os.path.dirname(destino), exist_ok=True)
    with open(destino, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(linha + "\n\n```json\n" + corpo + "\n```\n\n" + LINHA_FIM_PEDIDO.format(sha=sha) + "\n")
    prompt = cab + INSTRUCAO_ARQUIVO.format(arquivo=destino) + "\n\n" + INSTRUCAO_DEVOLUCAO
    devolucao = os.path.join(os.path.abspath(pasta), "devolucao-lote%d.md" % int(lote["k"]))
    script = os.path.abspath(__file__)
    base = f'python {_q(script)} registrar --pasta {_q(os.path.abspath(pasta))} --lote {int(lote["k"])} '
    return {"arquivo": destino, "lote": int(lote["k"]), "bytes": os.path.getsize(destino), "prompt": prompt,
            "registrar": base + "--agente-id <id do agente que voltou>",
            "devolucao": devolucao,
            "registrar_por_arquivo": base + f'--devolucao {_q(devolucao)} --agente-id <id do agente que voltou>',
            "nota": NOTA_PEDIDO_CURTO}


NOTA_PEDIDO_CURTO = ("Despache o Agent com o «prompt» acima, tal como veio, sem acrescentar nada e sem ler o arquivo "
                     "(quem o lê é o verificador). Quando o agente voltar, rode o «registrar» com o id dele: a "
                     "devolução é lida da transcrição do agente, e não se copia nem se regrava. Só se o registro "
                     "recusar com transcricao_ausente, transcricao_ambigua ou transcricao_grande, grave a devolução em "
                     "«devolucao» e rode o «registrar_por_arquivo». Com transcricao_em_andamento, espere a notificação "
                     "do agente e registre de novo (se ele já voltou e a recusa se repete, refaça o lote). Com "
                     "regras_indisponiveis_login (ou regras_indisponiveis), confira o login do conector dissero antes "
                     "de refazer; com regras_indisponiveis_instalacao o login está bom: refaça o lote uma vez e, "
                     "repetindo, verifique em série. Com "
                     "pedido_lido_em_parte, refaça o lote com o pedido inteiro no prompt (o comando pedido sem "
                     "--arquivo). Com pedido_nao_lido, transcricao_de_outro_lote ou devolucao_incompleta, refaça o "
                     "lote. Na verificação em série (sem subagente), não use este prompt: rode o pedido sem --arquivo.")








TETO_TRANSCRICAO = 8 << 20

_RX_CITACOES_NO_PEDIDO = re.compile(r'```json\s*\{\s*"lote"\s*:\s*\d+\s*,\s*"de"\s*:\s*\d+\s*,\s*"citacoes"\s*:')
_RX_ID_AGENTE = re.compile(r"[0-9A-Za-z_-]{1,80}")
_RX_SESSAO = re.compile(r"[0-9A-Za-z_-]{8,80}")


def _pasta_config(env):
    if _falas is not None and hasattr(_falas, "pasta_config"):
        try:
            return _falas.pasta_config(env)
        except Exception:
            pass
    c = str(env.get("CLAUDE_CONFIG_DIR") or "").strip()
    return os.path.abspath(c) if c else os.path.join(os.path.expanduser("~"), ".claude")


def _sessao_do_plano(plano):
    sid = str(((plano or {}).get("orcamento") or {}).get("session_id") or "").strip()
    return sid if _RX_SESSAO.fullmatch(sid) else ""


def transcricoes_disponiveis(plano, env=None):
    'Há transcrição local desta sessão? Prova positiva: o arquivo da conversa principal existe, e é um só. Sem'

    env = os.environ if env is None else env
    over = str(env.get("DSR_TRANSCRIPTS_DIR") or "").strip()
    if over:
        return os.path.isdir(over) and bool(_sessao_do_plano(plano))
    sid = _sessao_do_plano(plano)
    if not sid:
        return False
    return len(glob.glob(os.path.join(glob.escape(_pasta_config(env)), "projects", "*", sid + ".jsonl"))) == 1


def _transcricao_do_agente(plano, agente_id, env):
    if not _RX_ID_AGENTE.fullmatch(agente_id or ""):
        raise Recusa("transcricao_ausente: o identificador do agente tem forma inesperada; grave a devolução no "
                     "arquivo indicado e use --devolucao")
    nome = "agent-%s.jsonl" % agente_id
    over = str(env.get("DSR_TRANSCRIPTS_DIR") or "").strip()
    if over:
        achados = [os.path.join(over, nome)] if os.path.isfile(os.path.join(over, nome)) else []
    else:
        sid = _sessao_do_plano(plano)
        achados = sorted(glob.glob(os.path.join(glob.escape(_pasta_config(env)), "projects", "*", sid, "subagents",
                                                nome))) if sid else []
    if not achados:
        raise Recusa("transcricao_ausente: a transcrição deste agente não está no disco; grave a devolução no "
                     "arquivo indicado e use --devolucao")
    if len(achados) > 1:
        raise Recusa("transcricao_ambigua: há mais de uma transcrição com este agente nesta sessão; grave a "
                     "devolução no arquivo indicado e use --devolucao")
    return achados[0]


def _texto_de_conteudo(cont):
    if isinstance(cont, str):
        return cont
    partes = []
    for x in cont if isinstance(cont, list) else ():
        if isinstance(x, dict) and isinstance(x.get("text"), str):
            partes.append(x["text"])
        elif isinstance(x, str):
            partes.append(x)
    return "\n".join(partes)


def _ler_transcricao(arq):
    """(primeiro pedido, mensagens do assistente em ordem como listas de blocos, resultados por tool_use_id)."""
    if os.path.getsize(arq) > TETO_TRANSCRICAO:
        raise Recusa("transcricao_grande: a transcrição do agente passa do teto de leitura; grave a devolução no "
                     "arquivo indicado e use --devolucao")
    primeiro, ordem, blocos, resultados = None, [], {}, {}
    with open(arq, encoding="utf-8", errors="replace") as fh:
        for n, linha in enumerate(fh):
            try:
                d = json.loads(linha)
            except ValueError:
                continue
            if not isinstance(d, dict) or not isinstance(d.get("message"), dict):
                continue
            msg = d["message"]
            cont = msg.get("content")
            if d.get("type") == "user":
                if primeiro is None:
                    primeiro = _texto_de_conteudo(cont)
                for x in cont if isinstance(cont, list) else ():
                    if isinstance(x, dict) and x.get("type") == "tool_result" and _s(x.get("tool_use_id")):
                        resultados[x["tool_use_id"]] = (bool(x.get("is_error")), _texto_de_conteudo(x.get("content")))
            elif d.get("type") == "assistant":
                mid = msg.get("id") if _s(msg.get("id")) else "linha-%d" % n
                if mid not in blocos:
                    ordem.append(mid)
                    blocos[mid] = []
                blocos[mid].extend(x for x in (cont if isinstance(cont, list) else ()) if isinstance(x, dict))
    return primeiro or "", [blocos[m] for m in ordem], resultados


def _conferencia_do_pedido(pasta, plano, lote):
    '(caminho, linha do topo, linha do fim) do pedido curto deste lote, lidos do próprio arquivo (o verificador'

    caminho = _caminho_do_pedido(pasta, lote["k"])
    try:
        with open(caminho, encoding="utf-8") as fh:
            linhas = [l.rstrip("\n") for l in fh if l.strip()]
    except OSError:
        return None
    if len(linhas) < 2:
        return None
    topo, fim = linhas[0], linhas[-1]
    m = RX_MARCA.match(topo)
    sha = topo.rsplit(" · citações ", 1)[-1] if " · citações " in topo else ""
    if (not m or m.group(1) != plano.get("documento") or int(m.group(2)) != int(lote["k"])
            or not re.fullmatch(r"[0-9a-f]{16}", sha) or fim != LINHA_FIM_PEDIDO.format(sha=sha)):
        return None
    return caminho, topo, fim


def _mesmo_arquivo(a, b):
    try:
        return os.path.normcase(os.path.realpath(a)) == os.path.normcase(os.path.realpath(b))
    except (TypeError, ValueError, OSError):
        return False




_RX_LEITURA_CORTADA = re.compile(r"The full output \(\d+ ?[KMG]?B\) is stored as|Cut, \d+ B:")


def _prova_de_leitura(conf, mensagens, resultados):
    """Levanta a recusa se o verificador não leu, inteiro, o arquivo do pedido atual deste lote."""
    if conf is None:
        raise Recusa("pedido_nao_lido: o arquivo do pedido curto deste lote não está no disco (ou foi regravado em "
                     "outra forma); refaça o lote")
    caminho, topo, fim = conf
    textos = [resultados[x["id"]][1] for b in mensagens for x in b
              if x.get("type") == "tool_use" and x.get("name") == "Read" and _s(x.get("id"))
              and x["id"] in resultados and not resultados[x["id"]][0]
              and _mesmo_arquivo(str((x.get("input") or {}).get("file_path") or ""), caminho)]
    if any(topo in t and fim in t for t in textos):
        return
    if any(topo in t or _RX_LEITURA_CORTADA.search(t) for t in textos):
        raise Recusa("pedido_lido_em_parte: o verificador leu só parte do arquivo do pedido (a leitura foi cortada, "
                     "talvez por outro plugin da sessão); refaça o lote com o pedido inteiro no prompt (o comando "
                     "pedido sem --arquivo)")
    raise Recusa("pedido_nao_lido: o verificador não leu o arquivo do pedido atual deste lote; refaça o lote")


def _sem_ferramenta(msg):
    return not any(x.get("type") == "tool_use" and x.get("name") != "SubagentHandback" for x in msg)


def _texto_da_mensagem(msg, resultados):
    partes = [x["text"] for x in msg if x.get("type") == "text" and isinstance(x.get("text"), str)]
    partes += [x["input"]["message"] for x in msg if x.get("type") == "tool_use"
               and x.get("name") == "SubagentHandback" and isinstance((x.get("input") or {}).get("message"), str)
               and not (resultados.get(x.get("id")) or (False, ""))[0]]
    return "\n".join(partes)


def _tem_vereditos(texto):
    d = _bloco_json(texto)
    return d is not None and isinstance(d.get("vereditos"), list)







_RESPOSTA_SEM_INSTALACAO = "PLUGIN DISSERO NÃO INSTALADO NESTA CONVERSA"
_RESPOSTA_SEM_LICENCA = "LICENÇA NÃO RECONHECIDA"


def _recusa_regras(mensagens, resultados):
    """A recusa nomeada pela resposta que o agente recebeu ao pedir as Regras ao conector."""
    textos = [resultados[x["id"]][1] for b in mensagens for x in b
              if x.get("type") == "tool_use" and str(x.get("name") or "").endswith("carregar_recurso")
              and x.get("id") in resultados]
    if any(_RESPOSTA_SEM_INSTALACAO in t for t in textos):
        return Recusa("regras_indisponiveis_instalacao: o conector respondeu que a cópia do plugin não está instalada "
                      "nesta conversa (o pedido das Regras não passou pela cópia); o login está bom. Refaça o lote; "
                      "se a recusa se repetir, a verificação desta sessão sai em série")
    if any(_RESPOSTA_SEM_LICENCA in t for t in textos):
        return Recusa("regras_indisponiveis_login: o conector dissero respondeu sem licença reconhecida; confira o "
                      "login do conector antes de refazer o lote")
    return Recusa("regras_indisponiveis: o verificador não carregou as Regras (conector dissero sem login ou "
                  "recurso barrado); confira o conector antes de refazer o lote")


def devolucao_da_transcricao(plano, lote, agente_id, env=None, pasta=None):
    'O texto final do verificador, lido da transcrição dele. Confere que ela abre pela marca deste documento e'


    env = os.environ if env is None else env
    primeiro, mensagens, resultados = _ler_transcricao(_transcricao_do_agente(plano, agente_id, env))
    m = RX_MARCA.match(primeiro)
    if not m or m.group(1) != plano.get("documento") or int(m.group(2)) != int(lote["k"]):
        raise Recusa("transcricao_de_outro_lote: a transcrição deste agente não abre pela marca deste documento e "
                     "lote; refaça o lote")
    if mensagens and _sem_ferramenta(mensagens[-1]) \
            and _texto_da_mensagem(mensagens[-1], resultados).strip().lower().startswith("regras indispon"):

        raise _recusa_regras(mensagens, resultados)
    if not _RX_CITACOES_NO_PEDIDO.search(primeiro):

        _prova_de_leitura(_conferencia_do_pedido(pasta, plano, lote) if pasta else None, mensagens, resultados)
    if not mensagens:
        raise Recusa("devolucao_incompleta: o agente não escreveu nada; refaça o lote")
    ultima = mensagens[-1]
    pendentes = [x for x in ultima if x.get("type") == "tool_use" and x.get("id") not in resultados]
    if not _sem_ferramenta(ultima) or any(x.get("name") != "SubagentHandback" for x in pendentes):
        raise Recusa("transcricao_em_andamento: o agente ainda não terminou (a última mensagem chama ferramenta); "
                     "registre de novo depois da notificação dele. Se ele já voltou e a recusa se repete, refaça o "
                     "lote")
    texto = _texto_da_mensagem(ultima, resultados)
    if _tem_vereditos(texto):
        return texto

    for msg in reversed(mensagens[:-1]):
        if not _sem_ferramenta(msg):
            break
        if any(x.get("type") == "tool_use" and x.get("name") == "SubagentHandback" for x in msg):
            hb = _texto_da_mensagem([x for x in msg if x.get("type") == "tool_use"], resultados)
            if _tem_vereditos(hb):
                return hb
    if texto.strip().lower().startswith("regras indispon"):
        raise _recusa_regras(mensagens, resultados)
    raise Recusa('devolucao_incompleta: a última mensagem do agente não traz o bloco json {"vereditos": [...]}; '
                 "refaça o lote")


def _saida(d, codigo):
    print(json.dumps(d, ensure_ascii=False, indent=2))
    return codigo


CODIGOS_DE_SAIDA = (
    "Códigos de saída: 0 = feito (registrar: todas as citações do lote entraram; situacao: estado ok ou "
    "sem_citacoes; tabela: sempre 0, é leitura); 1 = recusa, ou registrar com alguma citação recusada ou "
    "faltante (as válidas entraram; a saída diz quais faltaram e o comando do pedido só delas), ou situacao "
    "que não libera (sem_plano, texto_mudou, texto_ilegivel, incompleta, bloqueia: é o ESTADO da "
    "verificação, não falha de execução; o estado vai no corpo, e quem decide é o estado, não o código); "
    "2 = uso errado ou arquivo ilegível. A saída de situacao traz cada pendência uma vez: os bloqueios e os "
    "avisos (as pendências da minuta são os bloqueios seguidos dos avisos); a tabela sai pelo comando tabela "
    "(ou com --com-tabela), e pedidos_a_refazer traz o comando do pedido reduzido de cada lote com citação "
    "recusada ou faltante, a redisparar uma vez antes da situação final.")


def _situacao_da_cli(sit, pasta, com_tabela=False):
    'A situação como sai na linha de comando: cada pendência uma vez (as `pendencias` da função são os'



    out = {k: v for k, v in sit.items() if k != "pendencias" and (com_tabela or k != "tabela")}
    if sit.get("ressalvas_a_ler"):
        ids = " ".join(f"--id {x['id']}" for x in sit["ressalvas_a_ler"])
        out["pergunta_ressalva"] = PERGUNTA_RESSALVA.format(
            lista="; ".join(x["citacao"] for x in sit["ressalvas_a_ler"]))
        out["comando_ressalva_lida"] = (f'python {_q(os.path.abspath(__file__))} ressalva-lida --pasta '
                                        f'{_q(os.path.abspath(pasta))} {ids} --palavras <a resposta dele, como '
                                        f'ele escreveu>  (só depois de mostrar as ressalvas e fazer a pergunta; '
                                        f'{FRASE_MARCADOR})')
    return out


def _saida_utf8():
    """O console do Windows (cp1252) imprime o português em mojibake: a saída sai em UTF-8."""
    for fluxo in (sys.stdout, sys.stderr):
        try:
            fluxo.reconfigure(encoding="utf-8")
        except Exception:
            pass


def main(argv=None):
    _saida_utf8()
    ap = argparse.ArgumentParser(description="Verificação independente das citações da peça",
                                 epilog=CODIGOS_DE_SAIDA)
    sub = ap.add_subparsers(dest="cmd")
    p = sub.add_parser("planejar")
    p.add_argument("--pasta", required=True)
    p.add_argument("--texto", help="arquivo da redação (ou capítulos separados por «;»); sem ele, a redação "
                                    "registrada no PECA_STATE.json da pasta")
    p.add_argument("--achados")
    p.add_argument("--limite", type=int, default=LIMITE_PADRAO)
    p.add_argument("--session-id")
    q = sub.add_parser("pedido")
    q.add_argument("--pasta", required=True)
    q.add_argument("--lote", required=True, type=int)
    q.add_argument("--so-faltantes", action="store_true",
                   help="só as citações do lote que ficaram sem veredito (lote devolvido incompleto)")
    q.add_argument("--arquivo", action="store_true",
                   help="grava o pedido na pasta do plugin (fora do caso) e imprime o caminho, em vez do texto")
    rl = sub.add_parser("ressalva-lida", help="registra que o advogado leu a ressalva do CONFIRMADO")
    rl.add_argument("--pasta", required=True)
    rl.add_argument("--id", action="append", required=True, dest="ids")
    rl.add_argument("--palavras", required=True,
                    help="a resposta do advogado à pergunta das ressalvas, como ele escreveu")
    r = sub.add_parser("registrar")
    r.add_argument("--pasta", required=True)
    r.add_argument("--lote", required=True, type=int)
    r.add_argument("--devolucao", help="arquivo com a devolução; sem ele, a devolução do verificador é lida da "
                                       "transcrição do agente (pedido curto)")
    r.add_argument("--agente-id", default="")
    r.add_argument("--modo", choices=("subagente", "serial"), default="subagente")
    r.add_argument("--texto")
    s = sub.add_parser("situacao")
    s.add_argument("--pasta", required=True)
    s.add_argument("--texto")
    s.add_argument("--com-tabela", action="store_true",
                   help="inclui a tabela na saída (sem a opção, a tabela sai só pelo comando tabela)")
    t = sub.add_parser("tabela")
    t.add_argument("--pasta", required=True)
    try:
        a = ap.parse_args(argv)
    except SystemExit as e:
        return 2 if e.code else 0
    if not a.cmd:
        ap.print_help()
        return 2
    try:
        if a.cmd == "planejar":
            texto = texto_da_redacao(a.pasta, a.texto)
            plano = planejar(a.pasta, texto, a.texto or "(redação registrada)", a.achados, a.limite)
            if not plano.get("gravado"):
                return _saida({"ok": True, "estado": "sem_citacoes",
                               "nota": "a redação não cita julgado, súmula, tema nem dispositivo",
                               "nao_reconhecidas": plano.get("nao_reconhecidas") or []}, 0)
            n_lotes = len(plano.get("lotes") or [])
            orc = None
            codigo = 0
            if n_lotes and a.session_id:
                ok, det = registrar_orcamento(a.session_id, a.pasta, n_lotes, plano["documento"])
                orc = {"ok": ok, "detalhe": det}
                if ok:
                    plano["orcamento"] = {"session_id": a.session_id, "aval": det, "lotes": n_lotes,
                                          "registrado_em": _agora()}
                    plano["raiz_caso"] = os.path.dirname(det)
                    plano.pop("gravado", None)
                    _gravar_plano(a.pasta, plano)
                else:
                    codigo = 1
            elif n_lotes:
                orc = {"ok": False, "detalhe": "sem --session-id o orçamento dos verificadores não foi registrado"}
            script = os.path.abspath(__file__)
            return _saida({
                "ok": codigo == 0, "rodada": plano["rodada"], "documento": plano["documento"],
                "citacoes": len(plano["citacoes"]), "carregadas": len(plano.get("vereditos") or {}),
                "nao_verificadas": plano.get("nao_verificadas"),
                "nao_reconhecidas": plano.get("nao_reconhecidas") or [], "orcamento": orc, "paralelo": PARALELO,
                "tipo_do_agente": TIPO_AGENTE,
                "lotes": [{"k": l["k"], "tipo": l["tipo"], "tribunal": l["tribunal"], "ids": l["ids"],
                           "modelo": modelo_do_lote(plano, l),
                           "comando": f'python {_q(script)} pedido --pasta {_q(a.pasta)} --lote {l["k"]} --arquivo'}
                          for l in plano.get("lotes") or []]}, codigo)
        if a.cmd == "pedido":
            texto_pedido = pedido(a.pasta, a.lote, so_faltantes=a.so_faltantes)
            if a.arquivo:
                plano_p = _plano_ou_recusa(a.pasta)
                modelo = modelo_do_lote(plano_p, _lote(plano_p, a.lote))
                if transcricoes_disponiveis(plano_p):
                    return _saida(dict(ok=True, modelo=modelo,
                                       **gravar_pedido_curto(a.pasta, a.lote, so_faltantes=a.so_faltantes)), 0)
                return _saida(dict(ok=True, modelo=modelo, **gravar_pedido(a.pasta, a.lote, texto_pedido)), 0)
            print(texto_pedido)
            return 0
        if a.cmd == "ressalva-lida":
            return _saida(dict(ok=True, **ressalva_lida(a.pasta, a.ids, a.palavras)), 0)
        if a.cmd == "registrar":
            if a.devolucao is not None and not a.devolucao.strip():
                raise Recusa("o caminho do --devolucao veio vazio: informe o arquivo da devolução, ou tire a opção "
                             "para ler a devolução da transcrição do agente")
            dev = _ler_arquivo(a.devolucao) if a.devolucao is not None else None
            texto = texto_da_redacao(a.pasta, a.texto) if a.texto else _texto_registrado(a.pasta)
            if texto is None:

                raise Recusa("o texto da redação não se lê (nem pelo --texto nem pelo PECA_STATE.json da "
                             "pasta): sem ele a devolução não se confere contra a redação planejada")
            res = registrar(a.pasta, a.lote, dev, a.agente_id, modo=a.modo, texto_atual=texto)
            if res.get("recusadas"):

                return _saida(dict(ok=False, registrado=True, **res), 1)
            return _saida(dict(ok=True, **res), 0)
        if a.cmd == "situacao":
            texto = texto_da_redacao(a.pasta, a.texto) if a.texto else _texto_registrado(a.pasta)
            if texto is None:
                plano_s, _ = _ler_plano(a.pasta)
                return _saida({"estado": "texto_ilegivel", "bloqueios": [FRASE_TEXTO_ILEGIVEL],
                               "pendencias": [FRASE_SEM_PLANO], "tabela": [],
                               "rodada": int((plano_s or {}).get("rodada") or 0),
                               "nota": "informe --texto com o arquivo da redação ou registre-a no PECA_STATE.json"}, 1)
            sit = situacao(a.pasta, texto)
            return _saida(_situacao_da_cli(sit, a.pasta, a.com_tabela),
                          0 if sit["estado"] in ("ok", "sem_citacoes") else 1)
        if a.cmd == "tabela":
            sit = situacao(a.pasta, _texto_registrado(a.pasta))

            return _saida({"rodada": sit["rodada"], "estado": sit["estado"], "tabela": sit["tabela"]}, 0)
    except Recusa as e:
        return _saida({"ok": False, "recusa": str(e)}, 1)
    except (OSError, UnicodeDecodeError) as e:
        return _saida({"ok": False, "erro": f"arquivo ilegível: {e}"}, 2)
    return 2


if __name__ == "__main__":
    sys.exit(main())
