#!/usr/bin/env python3
'Lista fechada de ORIGEM de um julgado: o conector que o achou (decisão do titular, 11/12/2026).'
















































from __future__ import annotations

import argparse
import json
import re
import sys
import unicodedata

SCHEMA = "dsr.origem_conector.v1"



_LISTA = (
    ("zetema", "Zetema", ()),
    ("jusratio", "Jusratio", ()),
    ("nous", "NOUS Pesquisa", ("NOUS",)),
    ("iajus", "IAJus", ("IAJUS", "IAJus Juris", "iajus-juris")),
    ("jurisprudencias_ai", "Jurisprudências.ai", ("Jurisprudencias AI",)),
    ("fundamentaia", "Fundamenta IA", ("FundamentaIA",)),
    ("jusia", "JusIA", ("Jus IA",)),
    ("minutaia", "MinutaIA", ("Minuta IA",)),
    ("fidelia", "Fidelia", ()),
    ("juspilot", "Juspilot", ()),
    ("exordial", "Exordial", ("Exordial Jurisprudência",)),
    ("jurisconsulto", "Jurisconsulto", ()),
    ("wikijuridica", "Wikijurídica", ()),
    ("mcp_ai", "MCP.ai", ("MCP.ai Jurisprudência", "MCP ai")),
    ("jurisprudenciaia", "JurisprudênciaIA", ("Jurisprudência IA",)),
    ("jusbrasil", "Jusbrasil", ()),
    ("advogado", "Trazido pelo advogado", ("advogado", "banco da banca", "banco_da_banca")),
    ("embarcada", "Pesquisa embarcada do Dissero", ("rota embarcada", "embarcada")),
)

IDS = tuple(i for i, _r, _a in _LISTA)
ROTULOS = {i: r for i, r, _a in _LISTA}

PREFIXO_OUTRO = "outro:"
OUTRO_MIN, OUTRO_MAX = 2, 60
CLASSES_OUTRO = ("letra", "digito", "espaco", "ponto", "hifen")
MAX_CONECTORES = 23
CASOS = "origem_conector_casos.json"




_LEGADO = {
    "datajud": "outro:DataJud",
    "lexml": "outro:LexML",
}


class ErroOrigem(ValueError):
    """Origem fora da lista fechada. `codigo` nomeia o defeito."""

    def __init__(self, codigo, mensagem):
        super().__init__(f"{codigo}: {mensagem}")
        self.codigo = codigo


def _chave(nome):
    """Forma comparável de um nome: sem acento, minúsculo, só letras e números."""
    s = unicodedata.normalize("NFKD", str(nome or ""))
    s = "".join(c for c in s if not unicodedata.combining(c)).lower()
    return re.sub(r"[^a-z0-9]", "", s)


def chave_comparavel(nome):
    'Forma comparável da REGRA ÚNICA: NFD, sem marca combinante (Mn), minúsculo, sem espaço'

    s = unicodedata.normalize("NFD", str(nome or ""))
    s = "".join(c for c in s if unicodedata.category(c) != "Mn").lower()
    return "".join(c for c in s if c not in " .-")


def _classe(c):
    cat = unicodedata.category(c)
    if cat.startswith("L"):
        return "letra"
    if cat == "Nd":
        return "digito"
    return {" ": "espaco", ".": "ponto", "-": "hifen"}.get(c)


def _nome_outro_ok(nome):
    if not (OUTRO_MIN <= len(nome) <= OUTRO_MAX):
        return False
    classes = [_classe(c) for c in nome]
    return None not in classes and any(k in ("letra", "digito") for k in classes)


_POR_COMPARAVEL = {}
for _id, _rot, _a in _LISTA:
    for _nome in (_id, _rot):
        _POR_COMPARAVEL.setdefault(chave_comparavel(_nome), _id)

_POR_CHAVE = {}
for _id, _rot, _apelidos in _LISTA:
    for _nome in (_id, _rot) + tuple(_apelidos):
        _k = _chave(_nome)
        if _k in _POR_CHAVE and _POR_CHAVE[_k] != _id:
            raise ValueError(f"nome ambíguo entre origens: {_nome}")
        _POR_CHAVE[_k] = _id


def eh_outro(valor):
    return isinstance(valor, str) and valor.startswith(PREFIXO_OUTRO)


def validar(valor):
    'O id NORMALIZADO pela regra única: o da lista fechada volta igual; `outro:<nome>` volta com'

    if not isinstance(valor, str) or not valor.strip():
        raise ErroOrigem("origem_vazia", "a origem do julgado não foi informada")
    if valor in ROTULOS:
        return valor
    if eh_outro(valor):
        nome = valor[len(PREFIXO_OUTRO):].strip(" ")
        if not _nome_outro_ok(nome):
            raise ErroOrigem("origem_outro_invalida",
                             f"«{valor}»: depois de «outro:» vem o nome do serviço, de 2 a 60 "
                             "caracteres, só letras, números, espaço, ponto e hífen, com ao menos "
                             "uma letra ou um número")
        return _POR_COMPARAVEL.get(chave_comparavel(nome), PREFIXO_OUTRO + nome)
    raise ErroOrigem("origem_desconhecida",
                     f"«{valor}» não está na lista de origens ({', '.join(IDS)}); serviço novo "
                     "entra como «outro:<nome>»")


def valido(valor):
    try:
        validar(valor)
        return True
    except ErroOrigem:
        return False


def chave_conector(id_normalizado):
    """Chave de repetição: o id da lista, ou `outro:` + a forma comparável do nome."""
    if eh_outro(id_normalizado):
        return PREFIXO_OUTRO + chave_comparavel(id_normalizado[len(PREFIXO_OUTRO):])
    return id_normalizado


def validar_item(conector, conectores=None):
    '(primeiro, [demais]) de um julgado pela regra única, normalizados; ErroOrigem se o primeiro'


    primeiro = validar(conector)
    lista = [] if conectores is None else conectores
    if not isinstance(lista, (list, tuple)):
        raise ErroOrigem("origem_desconhecida", "os demais conectores vêm numa lista")
    if len(lista) > MAX_CONECTORES:
        raise ErroOrigem("origem_conectores_excesso",
                         f"{len(lista)} conectores além do primeiro; o máximo é {MAX_CONECTORES}")
    vistos = {chave_conector(primeiro)}
    demais = []
    for c in lista:
        n = validar(c)
        k = chave_conector(n)
        if k in vistos:
            raise ErroOrigem("origem_repetida", f"«{c}» repete um conector já informado")
        vistos.add(k)
        demais.append(n)
    return primeiro, demais


def rotulo(valor):
    """O rótulo de exibição do id (o nome do serviço, aparado, para `outro:<nome>`)."""
    n = validar(valor)
    if eh_outro(n):
        return n[len(PREFIXO_OUTRO):]
    return ROTULOS[n]


def resolver(nome):
    'O id pelo nome com que o conector se apresenta («NOUS Pesquisa», «Fundamenta IA»,'

    if not isinstance(nome, str):
        return None
    n = nome.strip()
    m = re.search(r"named\s+[\"“']?([^\"”']+)[\"”']?", n)
    if m:
        n = m.group(1).strip().rstrip(".")
    if n in ROTULOS:
        return n
    return _POR_CHAVE.get(_chave(n))


def normalizar(valor):
    '(id, aviso ou None) para um valor gravado em `discovery.provider`. Id válido volta igual,'




    if valido(valor):
        return validar(valor), None
    bruto = str(valor or "").strip()
    novo = resolver(bruto) or _LEGADO.get(_chave(bruto))
    if novo is None:
        nome = "".join(c if _classe(c) else " " for c in bruto)
        nome = re.sub(r" +", " ", nome).strip(" ")[:OUTRO_MAX].strip(" ")
        novo = validar(PREFIXO_OUTRO + nome) if _nome_outro_ok(nome) else PREFIXO_OUTRO + "desconhecido"
    return novo, (f"origem gravada como «{bruto}», fora da lista fechada: lida como «{novo}»; "
                  f"grave o id da lista na próxima atualização do registro")


def da_descoberta(discovery):
    '(primeiro, [demais], [avisos]) da origem de um achado, com o primeiro normalizado e os'



    d = discovery if isinstance(discovery, dict) else {}
    avisos = []
    primeiro, aviso = normalizar(d.get("provider"))
    if aviso:
        avisos.append(aviso)
    vistos = {chave_conector(primeiro)}
    demais = []
    outros = d.get("outros")
    for o in outros if isinstance(outros, list) else ():
        if not valido(o):
            continue
        n = validar(o)
        k = chave_conector(n)
        if k not in vistos and len(demais) < MAX_CONECTORES:
            vistos.add(k)
            demais.append(n)
    return primeiro, demais, avisos


def frase_origem(primeiro, demais=()):
    """«Origem da consulta: X» e, havendo outros, «; também em: Y, Z»."""
    txt = f"Origem da consulta: {rotulo(primeiro)}"
    if demais:
        txt += "; também em: " + ", ".join(rotulo(o) for o in demais)
    return txt


def acumular(discovery, nome_ou_id):
    'Acrescenta ao achado um conector que também o trouxe: o primeiro fica; o novo entra em'

    d = dict(discovery or {})
    novo = validar(nome_ou_id) if valido(nome_ou_id) else resolver(nome_ou_id)
    if novo is None:
        raise ErroOrigem("origem_desconhecida", f"«{nome_ou_id}» não mapeia para a lista de origens")
    if not d.get("provider"):
        d["provider"] = novo
        return d
    primeiro, outros, _ = da_descoberta(d)
    vistos = {chave_conector(primeiro)} | {chave_conector(o) for o in outros}
    if chave_conector(novo) not in vistos:
        if len(outros) >= MAX_CONECTORES:
            raise ErroOrigem("origem_conectores_excesso",
                             f"o julgado já tem {MAX_CONECTORES} conectores além do primeiro")
        outros.append(novo)
    if outros:
        d["outros"] = outros
    return d


def como_json():
    'A regra para o servidor e o Zetema, descrita por classes (sem expressão regular de Python):'

    return {
        "ids": [{"id": i, "rotulo": r} for i, r, _a in _LISTA],
        "outro": {"prefixo": PREFIXO_OUTRO, "min": OUTRO_MIN, "max": OUTRO_MAX,
                  "classes": list(CLASSES_OUTRO), "exige_alfanumerico": True},
        "max_conectores": MAX_CONECTORES,
    }


def texto_json():
    return json.dumps(como_json(), ensure_ascii=False, indent=2) + "\n"


def main(argv=None):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    ap = argparse.ArgumentParser(description="Lista fechada de origem do julgado")
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--de", metavar="NOME", help="nome com que o conector se apresenta; imprime o id")
    g.add_argument("--rotulo", metavar="ID", help="imprime o rótulo de exibição do id")
    g.add_argument("--json", action="store_true", help="imprime a regra em JSON")
    a = ap.parse_args(argv)
    if a.json:
        sys.stdout.write(texto_json())
        return 0
    if a.rotulo is not None:
        try:
            print(rotulo(a.rotulo))
            return 0
        except ErroOrigem as e:
            print(json.dumps({"ok": False, "codigo": e.codigo, "erro": str(e)}, ensure_ascii=False))
            return 2
    cid = resolver(a.de)
    if cid is None:
        print(json.dumps({"ok": False, "codigo": "origem_sem_mapeamento",
                          "erro": f"«{a.de}» não está na lista de origens; serviço novo entra como "
                                  f"«outro:<nome>»"}, ensure_ascii=False))
        return 1
    print(cid)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
