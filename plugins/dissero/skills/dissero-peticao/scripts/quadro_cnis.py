#!/usr/bin/env python3
# -*- coding: utf-8 -*-
'Quadro de períodos do CNIS, conferível pelo advogado, que alimenta a elegibilidade da EC 103.'








































from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import sys
from typing import Any

try:
    import ficha_capacidade
    import aposentadoria_ec103 as ec103
except ImportError:
    from . import ficha_capacidade
    from . import aposentadoria_ec103 as ec103

CAPACIDADE = "quadro_cnis"
CHAVE = "DSR_QUADRO_CNIS_EXPERIMENTAL"
VERSAO_MOTOR = "dsr.quadro_cnis.motor.v1"
VERSAO_PEDIDO = "dsr.quadro_cnis.pedido.v1"
VERSAO_MEMORIA = "dsr.quadro_cnis.memoria.v1"
DATA_REFORMA = ec103.DATA_REFORMA
MAX_PERIODOS = 500
CODIGOS = (
    "capacidade_desabilitada", "pedido_invalido", "data_referencia_anterior_a_reforma",
    "data_referencia_posterior_a_hoje", "periodo_invertido", "periodo_posterior_a_referencia",
    "periodo_anterior_ao_nascimento", "recolhimento_incoerente", "tratamento_sem_pendencia",
) + ficha_capacidade.CODIGOS

URL_L8213 = "https://www.planalto.gov.br/ccivil_03/leis/l8213cons.htm"
URL_EC103 = "https://www.planalto.gov.br/ccivil_03/constituicao/emendas/emc/emc103.htm"
FONTES = (
    {"norma": "Lei 8.213/1991, arts. 24, 27 (redação da LC 150/2015), 32 e 55, II (texto compilado)",
     "url": URL_L8213, "conferida_em": "2026-12-09",
     "sha256_do_html": "da402485060e9ba7ccf89f51198b43b80bec71726120f0423f81b82baf89c961"},
    {"norma": "Emenda Constitucional 103/2019, art. 29 (competência abaixo do mínimo)",
     "url": URL_EC103, "conferida_em": "2026-12-09",
     "sha256_do_html": "4d4d17662bb7381837f5dcfcdda71d6d8ade12c437962881ecf9ed4a58b9da5f"},
)
NAO_CONFERIDAS = (
    "STF, Tema 1.125 de repercussão geral (cômputo, para carência, do benefício por incapacidade "
    "intercalado): a ficha oficial do tema recusou a consulta automática em 09/12/2026; a conferir.",
)


ESPECIES = {
    "empregado": "art27_i", "empregado_domestico": "art27_i", "avulso": "art27_i",
    "contribuinte_individual": "art27_ii", "facultativo": "art27_ii",
    "beneficio_incapacidade": "beneficio",
}
ESPECIE_BR = {
    "empregado": "empregado", "empregado_domestico": "empregado doméstico",
    "avulso": "trabalhador avulso", "contribuinte_individual": "contribuinte individual",
    "facultativo": "facultativo", "beneficio_incapacidade": "benefício por incapacidade",
}
TRATAMENTOS = ("nao_conta", "conta")
_INDICADOR_RX = re.compile(r"^[A-Z0-9][A-Z0-9-]{1,30}$")
_ID_RX = re.compile(r"^[A-Za-z0-9._-]{1,40}$")
_UM_DIA = dt.timedelta(days=1)

LIMITES = (
    "O quadro soma o que o advogado copiou do CNIS; não lê o extrato, não acrescenta período e "
    "não decide pendência: o período com indicador fica fora até o advogado escrever que conta.",
    "Não confere o valor de cada competência. Depois de 13/11/2019, competência com contribuição "
    "abaixo do mínimo só conta complementada, compensada ou agrupada no mesmo ano civil (EC "
    "103/2019, art. 29): o advogado a marca com o indicador do CNIS e ela vira pendência.",
    "Não examina a qualidade de segurado nem o efeito da perda dela sobre a carência, nem o "
    "efeito de filiação anterior como empregado sobre a regra do art. 27, II.",
    "Na regra do art. 27, II, a data de cada pagamento não é informada: conta-se a partir da "
    "primeira competência que o advogado marcou como recolhida em dia.",
    "Não converte tempo especial; mostra o tempo especial já reconhecido até 13/11/2019 para o "
    "advogado calcular o acréscimo (EC 103/2019, art. 25, § 2º).",
)


class QuadroError(RuntimeError):
    def __init__(self, code: str, errors: list[str] | str):
        self.code = code
        self.errors = [errors] if isinstance(errors, str) else list(errors)
        super().__init__("; ".join(self.errors))



def dias_conv(inicio: dt.date, fim: dt.date) -> int:
    'Trecho contínuo, do primeiro ao último dia inclusive, em dias convencionais do motor da'

    return ec103._conv(ec103.diferenca(inicio, fim + _UM_DIA))


def juntar(intervalos: list[tuple[dt.date, dt.date]]) -> list[tuple[dt.date, dt.date]]:
    """Une os que se sobrepõem ou se encostam (o dia seguinte ao fim de um é o início do outro)."""
    saida: list[list[dt.date]] = []
    for a, b in sorted(intervalos):
        if saida and a <= saida[-1][1] + _UM_DIA:
            saida[-1][1] = max(saida[-1][1], b)
        else:
            saida.append([a, b])
    return [(a, b) for a, b in saida]


def tempo_de(uniao: list[tuple[dt.date, dt.date]]) -> tuple[int, int]:
    '(dias até 13/11/2019, dias totais). O total conta cada trecho contínuo inteiro, cruze ele'



    ate = total = 0
    for a, b in uniao:
        total += dias_conv(a, b)
        if a <= DATA_REFORMA:
            ate += dias_conv(a, min(b, DATA_REFORMA))
    return ate, total


def competencias(a: dt.date, b: dt.date) -> list[tuple[int, int]]:
    meses, ano, mes = [], a.year, a.month
    while (ano, mes) <= (b.year, b.month):
        meses.append((ano, mes))
        ano, mes = (ano + 1, 1) if mes == 12 else (ano, mes + 1)
    return meses


def _comp_br(c: tuple[int, int]) -> str:
    return f"{c[1]:02d}/{c[0]}"


def _data_br(d: dt.date) -> str:
    return d.strftime("%d/%m/%Y")



_CHAVES = {"schema_version", "data_referencia", "sexo", "nascimento",
           "contar_beneficio_na_carencia", "periodos"}
_CHAVES_PERIODO = {"id", "inicio", "fim", "origem", "especie", "especial_reconhecido",
                   "recolhimento", "indicadores", "tratamento_pendencia", "linha_cnis"}


def _data(valor: Any, campo: str) -> dt.date:
    try:
        return ec103._ler_data(valor, campo)
    except ec103.AposentadoriaError as exc:
        raise QuadroError("pedido_invalido", exc.errors) from None


def _normalizar(pedido: Any, hoje: dt.date) -> dict[str, Any]:
    if not isinstance(pedido, dict):
        raise QuadroError("pedido_invalido", "o pedido deve ser um objeto")
    sobra = set(pedido) - _CHAVES
    if sobra:
        raise QuadroError("pedido_invalido", "campos desconhecidos: " + ", ".join(sorted(sobra)))
    if pedido.get("schema_version", VERSAO_PEDIDO) != VERSAO_PEDIDO:
        raise QuadroError("pedido_invalido", f"schema_version deve ser {VERSAO_PEDIDO}")
    if pedido.get("data_referencia") in (None, ""):
        raise QuadroError("pedido_invalido", "data_referencia: obrigatória")
    ref = _data(pedido["data_referencia"], "data_referencia")
    if ref < DATA_REFORMA:
        raise QuadroError("data_referencia_anterior_a_reforma",
                          "a data de referência deve ser 13/11/2019 ou posterior")
    if ref > hoje:
        raise QuadroError("data_referencia_posterior_a_hoje",
                          f"a data de referência ({_data_br(ref)}) é posterior à data de hoje "
                          f"({_data_br(hoje)}); o quadro conta só o tempo já decorrido, não projeta")
    nasc = pedido.get("nascimento")
    nasc = None if nasc in (None, "") else _data(nasc, "nascimento")
    sexo = pedido.get("sexo")
    if sexo not in (None, "") and str(sexo).strip().lower() not in ec103._SEXOS:
        raise QuadroError("pedido_invalido", "sexo: feminino ou masculino")
    cb = pedido.get("contar_beneficio_na_carencia", False)
    if not isinstance(cb, bool):
        raise QuadroError("pedido_invalido", "contar_beneficio_na_carencia: verdadeiro ou falso")
    brutos = pedido.get("periodos")
    if not isinstance(brutos, list) or not brutos:
        raise QuadroError("pedido_invalido", "periodos: lista com ao menos um período")
    if len(brutos) > MAX_PERIODOS:
        raise QuadroError("pedido_invalido", f"periodos: no máximo {MAX_PERIODOS}")
    periodos, vistos = [], set()
    for i, bruto in enumerate(brutos, 1):
        periodos.append(_periodo(bruto, i, ref, nasc, vistos))
    return {"ref": ref, "nascimento": nasc, "sexo": None if sexo in (None, "") else sexo,
            "contar_beneficio": cb, "periodos": periodos}


def _periodo(bruto: Any, i: int, ref: dt.date, nasc: dt.date | None, vistos: set) -> dict:
    rot = f"período {i}"
    if not isinstance(bruto, dict):
        raise QuadroError("pedido_invalido", f"{rot}: objeto obrigatório")
    sobra = set(bruto) - _CHAVES_PERIODO
    if sobra:
        raise QuadroError("pedido_invalido", f"{rot}: campos desconhecidos: " + ", ".join(sorted(sobra)))
    bruto_id = bruto.get("id")
    if bruto_id is not None and not isinstance(bruto_id, str):
        raise QuadroError("pedido_invalido", f"{rot}: id é texto ({bruto_id!r})")
    ident = bruto_id if bruto_id is not None else str(i)
    if not _ID_RX.match(ident) or ident in vistos:
        raise QuadroError("pedido_invalido", f"{rot}: id ausente, inválido ou repetido ({ident!r})")
    vistos.add(ident)
    rot = f"período {ident}"
    for campo in ("inicio", "fim", "especie"):
        if bruto.get(campo) in (None, ""):
            raise QuadroError("pedido_invalido", f"{rot}: {campo} obrigatório")
    inicio = _data(bruto["inicio"], f"{rot}, inicio")
    fim = _data(bruto["fim"], f"{rot}, fim")
    if fim < inicio:
        raise QuadroError("periodo_invertido", f"{rot}: o fim ({_data_br(fim)}) é anterior ao "
                          f"início ({_data_br(inicio)})")
    if inicio > ref:
        raise QuadroError("periodo_posterior_a_referencia",
                          f"{rot}: começa depois da data de referência")
    if nasc is not None and inicio <= nasc:
        raise QuadroError("periodo_anterior_ao_nascimento",
                          f"{rot}: começa no dia do nascimento ou antes dele")
    especie = str(bruto["especie"]).strip().lower()
    if especie not in ESPECIES:
        raise QuadroError("pedido_invalido", f"{rot}: espécie desconhecida ({especie!r}); use "
                          + ", ".join(ESPECIES))
    rec = bruto.get("recolhimento")
    if ESPECIES[especie] == "art27_ii":
        if rec not in ("em_dia", "em_atraso"):
            raise QuadroError("recolhimento_incoerente", f"{rot}: contribuinte individual e "
                              "facultativo pedem o recolhimento, em_dia ou em_atraso")
    elif rec not in (None, ""):
        raise QuadroError("recolhimento_incoerente", f"{rot}: recolhimento em dia ou em atraso "
                          "só se informa para contribuinte individual e facultativo")
    especial = bruto.get("especial_reconhecido", False)
    if not isinstance(especial, bool):
        raise QuadroError("pedido_invalido", f"{rot}: especial_reconhecido: verdadeiro ou falso")
    if especial and especie == "beneficio_incapacidade":
        raise QuadroError("pedido_invalido", f"{rot}: benefício não se marca como especial")
    ind = bruto.get("indicadores") or []
    if not isinstance(ind, list):
        raise QuadroError("pedido_invalido", f"{rot}: indicadores é uma lista")
    indicadores = []
    for x in ind:
        if not isinstance(x, str):
            raise QuadroError("pedido_invalido", f"{rot}: indicador inválido ({x!r}); é texto")
        y = x.strip().upper()
        if not _INDICADOR_RX.match(y):
            raise QuadroError("pedido_invalido", f"{rot}: indicador inválido ({x!r})")
        if y not in indicadores:
            indicadores.append(y)
    trat = bruto.get("tratamento_pendencia")
    if trat not in (None, ""):
        if trat not in TRATAMENTOS:
            raise QuadroError("pedido_invalido", f"{rot}: tratamento_pendencia: nao_conta ou conta")
        if not indicadores:
            raise QuadroError("tratamento_sem_pendencia",
                              f"{rot}: há tratamento de pendência sem indicador")
    origem, linha = bruto.get("origem"), bruto.get("linha_cnis")
    for nome, valor in (("origem", origem), ("linha_cnis", linha)):
        if valor is not None and (not isinstance(valor, str) or len(valor) > 500):
            raise QuadroError("pedido_invalido", f"{rot}: {nome} é texto de até 500 caracteres")
    return {"id": ident, "inicio": inicio, "fim_informado": fim, "fim": min(fim, ref),
            "especie": especie, "regra": ESPECIES[especie], "especial": especial,
            "recolhimento": rec or None, "indicadores": indicadores,
            "tratamento": trat or ("nao_conta" if indicadores else None),
            "origem": origem or "", "linha_cnis": linha}



def _apurar(periodos: list[dict], contar_beneficio: bool, forcados: frozenset = frozenset()):
    'Situação de cada período, a união que conta como tempo e as competências de carência.'

    sit: dict[str, str] = {}
    for p in periodos:
        if p["indicadores"] and p["tratamento"] != "conta" and p["id"] not in forcados:
            sit[p["id"]] = "pendente_nao_conta"
        elif p["indicadores"]:
            sit[p["id"]] = "conta_por_escolha_do_advogado"
        else:
            sit[p["id"]] = "conta"
    contrib = [p for p in periodos if p["regra"] != "beneficio" and sit[p["id"]] != "pendente_nao_conta"]
    for p in periodos:
        if p["regra"] != "beneficio" or sit[p["id"]] == "pendente_nao_conta":
            continue
        antes = any(c["inicio"] < p["inicio"] for c in contrib)
        depois = any(c["fim"] > p["fim"] for c in contrib)
        if not (antes and depois):
            sit[p["id"]] = "beneficio_nao_intercalado"
    contam = [p for p in periodos if sit[p["id"]] in ("conta", "conta_por_escolha_do_advogado")]
    uniao = juntar([(p["inicio"], p["fim"]) for p in contam])


    em_dia = [c for p in contam if p["regra"] == "art27_ii" and p["recolhimento"] == "em_dia"
              for c in competencias(p["inicio"], p["fim"])]
    primeira = min(em_dia) if em_dia else None
    carencia: dict[tuple[int, int], dt.date] = {}
    excluidas: set[tuple[int, int]] = set()
    beneficio: dict[tuple[int, int], dt.date] = {}

    def marcar(alvo, p, filtro=None):
        for c in competencias(p["inicio"], p["fim"]):
            if filtro and not filtro(c):
                continue
            dia = max(p["inicio"], dt.date(c[0], c[1], 1))
            if c not in alvo or dia < alvo[c]:
                alvo[c] = dia

    for p in contam:
        if p["regra"] == "art27_i":
            marcar(carencia, p)
        elif p["regra"] == "art27_ii":
            if p["recolhimento"] == "em_dia":
                marcar(carencia, p)
            else:
                for c in competencias(p["inicio"], p["fim"]):
                    if primeira is None or c < primeira:
                        excluidas.add(c)
                marcar(carencia, p, lambda c: primeira is not None and c >= primeira)
        else:
            marcar(beneficio, p)
    excluidas -= set(carencia)
    so_beneficio = {c: d for c, d in beneficio.items() if c not in carencia}
    if contar_beneficio:
        carencia.update(so_beneficio)

        excluidas -= set(so_beneficio)
    return sit, uniao, carencia, excluidas, so_beneficio, primeira


def _contar_carencia(carencia: dict) -> tuple[int, int]:
    total = len(carencia)
    ate = sum(1 for d in carencia.values() if d <= DATA_REFORMA)
    return total, ate


def _concomitancias(contam: list[dict]) -> list[dict]:
    eventos: dict[dt.date, list[tuple[int, str]]] = {}
    for p in contam:
        eventos.setdefault(p["inicio"], []).append((1, p["id"]))
        eventos.setdefault(p["fim"] + _UM_DIA, []).append((-1, p["id"]))
    ativos: list[str] = []
    segmentos: list[dict] = []
    datas = sorted(eventos)
    for i, d in enumerate(datas):
        for sinal, ident in eventos[d]:
            if sinal < 0:
                ativos.remove(ident)
            else:
                ativos.append(ident)
        if len(ativos) >= 2 and i + 1 < len(datas):
            fim = datas[i + 1] - _UM_DIA
            ids = sorted(ativos)
            ult = segmentos[-1] if segmentos else None
            if ult and ult["ids"] == ids and ult["fim"] + _UM_DIA == d:
                ult["fim"] = fim
            else:
                segmentos.append({"inicio": d, "fim": fim, "ids": ids})
    return [{"inicio": s["inicio"].isoformat(), "fim": s["fim"].isoformat(),
             "dias_corridos": (s["fim"] - s["inicio"]).days + 1, "periodos": s["ids"]}
            for s in segmentos]


def _lacunas(uniao, ref, periodos, sit) -> list[dict]:
    'Trechos sem período que conte, do início do primeiro período informado (conte ele ou não)'

    saida = []
    primeiro = min(p["inicio"] for p in periodos)
    if not uniao:
        saida.append((primeiro, ref, True))
    elif primeiro < uniao[0][0]:
        saida.append((primeiro, uniao[0][0] - _UM_DIA, False))
    for (a1, b1), (a2, _) in zip(uniao, uniao[1:]):
        saida.append((b1 + _UM_DIA, a2 - _UM_DIA, False))
    if uniao and uniao[-1][1] < ref:
        saida.append((uniao[-1][1] + _UM_DIA, ref, True))
    lac = []
    for a, b, final in saida:
        cobrem = sorted(p["id"] for p in periodos if sit[p["id"]] not in ("conta", "conta_por_escolha_do_advogado")
                        and p["inicio"] <= b and p["fim"] >= a)
        lac.append({"inicio": a.isoformat(), "fim": b.isoformat(),
                    "dias_corridos": (b - a).days + 1, "ate_a_data_de_referencia": final,
                    "periodos_fora_da_conta_nela": cobrem})
    return lac


def calcular(pedido: Any, *, hoje: dt.date | None = None, experimental_authorized: bool = False,
             registro_capacidades: Any = None) -> dict[str, Any]:
    'Memória do quadro; desabilitado por padrão. `registro_capacidades` substitui o registro'

    if experimental_authorized is not True:
        raise QuadroError("capacidade_desabilitada", "O quadro do CNIS é experimental e exige "
                          "autorização explícita nesta execução.")
    hoje = hoje or dt.date.today()
    try:
        ficha_capacidade.exigir(CAPACIDADE, hoje=hoje, registro=registro_capacidades)
    except ficha_capacidade.FichaRecusada as exc:
        raise QuadroError(exc.codigo, exc.mensagem) from None
    p = _normalizar(pedido, hoje)
    periodos = sorted(p["periodos"], key=lambda x: (x["inicio"], x["fim"], x["id"]))
    ref = p["ref"]
    sit, uniao, carencia, excluidas, so_beneficio, primeira = _apurar(periodos, p["contar_beneficio"])
    antes, total = tempo_de(uniao)
    total_car, car_ref = _contar_carencia(carencia)
    contam = [x for x in periodos if sit[x["id"]] in ("conta", "conta_por_escolha_do_advogado")]
    especial = juntar([(x["inicio"], min(x["fim"], DATA_REFORMA)) for x in contam
                       if x["especial"] and x["inicio"] <= DATA_REFORMA])
    concomitancias = _concomitancias(contam)
    dias_uniao = sum((b - a).days + 1 for a, b in uniao)

    quadro = []
    for x in periodos:
        s = sit[x["id"]]
        obs = []
        if x["fim"] != x["fim_informado"]:
            obs.append(f"fim informado {_data_br(x['fim_informado'])}, recortado na data de "
                       "referência")
        if s == "beneficio_nao_intercalado":
            obs.append("sem contribuição antes e depois dele no quadro: não conta como tempo "
                       "(Lei 8.213/1991, art. 55, II, exige o benefício intercalado)")
        if s in ("conta", "conta_por_escolha_do_advogado"):
            if x["regra"] == "beneficio":
                car = "conta, a conferir" if p["contar_beneficio"] else "à parte, a conferir"
            elif x["regra"] == "art27_ii" and x["recolhimento"] == "em_atraso":
                comps = competencias(x["inicio"], x["fim"])
                fora = [c for c in comps if primeira is None or c < primeira]
                car = ("não conta (art. 27, II)" if len(fora) == len(comps)
                       else "conta em parte (art. 27, II)" if fora else "conta")
                if len(fora) < len(comps):
                    obs.append("recolhido em atraso depois da primeira competência em dia: conta "
                               "para carência pela letra do art. 27, II; confira a data do "
                               "pagamento e a qualidade de segurado")
            else:
                car = "conta"
        else:
            car = "não conta"
        if s == "conta_por_escolha_do_advogado":
            obs.append("pendência do CNIS que o advogado decidiu contar")
        quadro.append({
            "id": x["id"], "origem": x["origem"], "especie": x["especie"],
            "especial_reconhecido": x["especial"], "inicio": x["inicio"].isoformat(),
            "fim": x["fim"].isoformat(), "recolhimento": x["recolhimento"],
            "indicadores": x["indicadores"], "linha_cnis": x["linha_cnis"],
            "tempo_proprio": ec103.tempo_amd(dias_conv(x["inicio"], x["fim"])),
            "situacao": s, "carencia": car, "observacoes": obs})

    pendencias = []
    base_tempo, base_car = total, total_car
    for x in periodos:
        if sit[x["id"]] != "pendente_nao_conta":
            continue
        s2, u2, c2, *_ = _apurar(periodos, p["contar_beneficio"], frozenset({x["id"]}))
        _, t2 = tempo_de(u2)
        pendencias.append({
            "id": x["id"], "origem": x["origem"], "indicadores": x["indicadores"],
            "inicio": x["inicio"].isoformat(), "fim": x["fim"].isoformat(),
            "efeito": "não conta até o advogado resolver",
            "como_resolver": "resolvida a pendência, informe tratamento_pendencia: conta",
            "tempo_que_somaria": ec103.tempo_amd(max(0, t2 - base_tempo)),
            "carencia_que_somaria": max(0, len(c2) - base_car),
        })
        if x["regra"] == "beneficio" and s2[x["id"]] == "beneficio_nao_intercalado":
            pendencias[-1]["efeito"] += "; mesmo resolvida, não é benefício intercalado"

    para_ec103: dict[str, Any] = {
        "schema_version": ec103.VERSAO_PEDIDO, "data_referencia": ref.isoformat(),
        "tempo_ate_reforma": ec103.tempo_amd(antes), "tempo_total": ec103.tempo_amd(total),
        "contribuicoes": total_car, "contribuicoes_ate_reforma": car_ref,
    }
    if p["sexo"]:
        para_ec103["sexo"] = p["sexo"]
    if p["nascimento"]:
        para_ec103["nascimento"] = p["nascimento"].isoformat()

    return {
        "schema_version": VERSAO_MEMORIA, "motor": VERSAO_MOTOR, "capacidade": CAPACIDADE,
        "entrada": {"data_referencia": ref.isoformat(), "periodos": len(periodos),
                    "contar_beneficio_na_carencia": p["contar_beneficio"]},
        "quadro": quadro,
        "concomitancias": concomitancias,
        "lacunas": _lacunas(uniao, ref, periodos, sit),
        "tempo": {
            "ate_reforma": ec103.tempo_amd(antes),
            "depois_da_reforma": ec103.tempo_amd(total - antes),
            "total": ec103.tempo_amd(total),
            "especial_reconhecido_ate_reforma": ec103.tempo_amd(sum(dias_conv(a, b) for a, b in especial)),
            "dias_corridos_contados": dias_uniao,
            "dias_concomitantes_contados_uma_vez": sum(c["dias_corridos"] for c in concomitancias),
        },
        "carencia": {
            "contribuicoes": total_car, "ate_reforma": car_ref,
            "primeira_competencia_em_dia_art27_ii": None if primeira is None else _comp_br(primeira),
            "fora_por_atraso_art27_ii": [_comp_br(c) for c in sorted(excluidas)],
            "beneficio_intercalado": {
                "competencias_so_de_beneficio": [_comp_br(c) for c in sorted(so_beneficio)],
                "incluidas_na_soma": p["contar_beneficio"],
                "nota": ("O cômputo, para carência, do benefício por incapacidade intercalado vem "
                         "de julgamento do STF (Tema 1.125 de repercussão geral) não conferido na "
                         "fonte oficial: a conferir. Só entra na soma se o advogado pedir."),
            },
        },
        "pendencias": pendencias,
        "para_aposentadoria_ec103": para_ec103,
        "convencoes": [
            "Os períodos que contam são juntados quando se sobrepõem ou se encostam; o dia coberto "
            "por dois períodos conta uma vez (atividades concomitantes somam salários, não tempo: "
            "Lei 8.213/1991, art. 32).",
            "Cada trecho contínuo é contado de data a data, do primeiro ao último dia inclusive, em "
            "anos, meses e dias, com o mês de 30 dias e o ano de 12 meses, como no motor da EC "
            "103; o 30º dia de um mês de 31 dias não completa o mês. Os trechos se somam.",
            "O tempo total conta o trecho contínuo inteiro, atravesse ele 13/11/2019 ou não. O tempo "
            "até 13/11/2019 conta o trecho até esse dia, inclusive; o tempo depois da reforma é a "
            "diferença entre o total e o tempo até a reforma.",
            "Carência por competência (art. 24): o mês civil coberto conta uma vez; a competência "
            "conta até 13/11/2019 se algum dia dela até essa data estiver coberto.",
            "Período com fim depois da data de referência é recortado nela.",
            "Benefício por incapacidade é intercalado quando há período que conta começando antes "
            "dele e período que conta terminando depois dele.",
        ],
        "limites": list(LIMITES),
        "fontes": [dict(f) for f in FONTES],
        "nao_conferidas": list(NAO_CONFERIDAS),
    }



_SIT_BR = {"conta": "conta", "conta_por_escolha_do_advogado": "conta por decisão do advogado",
           "pendente_nao_conta": "pendente: não conta até o advogado resolver",
           "beneficio_nao_intercalado": "não conta: benefício não intercalado"}


def memoria_legivel(m: dict[str, Any]) -> str:
    def br(iso):
        return _data_br(dt.date.fromisoformat(iso))

    def t(amd):
        return ec103.tempo_br(ec103.ler_tempo(amd, "tempo"))

    linhas = [f"Quadro de períodos do CNIS, até {br(m['entrada']['data_referencia'])}", ""]
    for q in m["quadro"]:
        esp = ESPECIE_BR[q["especie"]] + (", especial reconhecido" if q["especial_reconhecido"] else "")
        txt = (f"- [{q['id']}] {br(q['inicio'])} a {br(q['fim'])}, {esp}"
               + (f", {q['origem']}" if q["origem"] else "")
               + f": {t(q['tempo_proprio'])}; {_SIT_BR[q['situacao']]}; carência: {q['carencia']}")
        if q["indicadores"]:
            txt += f"; indicadores {', '.join(q['indicadores'])}"
        linhas.append(txt + ".")
        for o in q["observacoes"]:
            linhas.append(f"  {o[0].upper() + o[1:]}.")
    tp, cr = m["tempo"], m["carencia"]
    linhas += ["", f"Tempo de contribuição até 13/11/2019: {t(tp['ate_reforma'])}.",
               f"Tempo de contribuição até a data de referência: {t(tp['total'])}.",
               f"Carência: {cr['contribuicoes']} contribuições ({cr['ate_reforma']} até 13/11/2019)."]
    if tp["dias_concomitantes_contados_uma_vez"]:
        linhas.append(f"Concomitância: {tp['dias_concomitantes_contados_uma_vez']} dias corridos "
                      "cobertos por mais de um período, contados uma vez.")
    if tp["especial_reconhecido_ate_reforma"] != "0a0m0d":
        linhas.append(f"Tempo especial reconhecido até 13/11/2019 (sem conversão): "
                      f"{t(tp['especial_reconhecido_ate_reforma'])}.")
    if cr["fora_por_atraso_art27_ii"]:
        linhas.append("Fora da carência por recolhimento em atraso anterior ao primeiro em dia "
                      f"(art. 27, II): {', '.join(cr['fora_por_atraso_art27_ii'])}.")
    bi = cr["beneficio_intercalado"]
    if bi["competencias_so_de_beneficio"]:
        linhas.append(f"Meses só de benefício intercalado ({len(bi['competencias_so_de_beneficio'])}): "
                      + ("incluídos na carência a pedido do advogado. " if bi["incluidas_na_soma"]
                         else "fora da soma da carência. ") + bi["nota"])
    for lac in m["lacunas"]:
        txt = f"Lacuna de {br(lac['inicio'])} a {br(lac['fim'])} ({lac['dias_corridos']} dias)"
        if lac["periodos_fora_da_conta_nela"]:
            txt += "; períodos fora da conta nela: " + ", ".join(lac["periodos_fora_da_conta_nela"])
        linhas.append(txt + ".")
    for pd in m["pendencias"]:
        linhas.append(f"Pendência [{pd['id']}] ({', '.join(pd['indicadores'])}): {pd['efeito']}; "
                      f"se contasse, somaria {t(pd['tempo_que_somaria'])} e "
                      f"{pd['carencia_que_somaria']} contribuições de carência.")
    e = m["para_aposentadoria_ec103"]
    linhas += ["", "Para a elegibilidade às regras da EC 103/2019: tempo até 13/11/2019 "
               f"{e['tempo_ate_reforma']}, tempo total {e['tempo_total']}, {e['contribuicoes']} "
               f"contribuições ({e['contribuicoes_ate_reforma']} até 13/11/2019)."]
    linhas.extend(["Convenções:"] + ["  " + x for x in m["convencoes"]])
    linhas.extend(["Limites:"] + ["  " + x for x in m["limites"]])
    linhas.append("Não conferido: " + " ".join(m["nao_conferidas"]))
    linhas.append("Texto legal conferido no Planalto em 09/12/2026.")
    return "\n".join(linhas)



class _Parser(argparse.ArgumentParser):
    def error(self, message):
        raise QuadroError("pedido_invalido", message)


def main(argv: list[str] | None = None) -> int:
    parser = _Parser(description="Quadro de períodos do CNIS para a contagem do tempo e da carência")
    parser.add_argument("--pedido", required=True, help="arquivo JSON com os períodos")
    parser.add_argument("--json", action="store_true", help="saída em JSON")
    como_json = "--json" in (argv if argv is not None else sys.argv[1:])
    try:
        a = parser.parse_args(argv)
        try:
            with open(a.pedido, encoding="utf-8") as f:
                pedido = json.load(f)
        except (OSError, ValueError) as exc:
            raise QuadroError("pedido_invalido", f"não foi possível ler o pedido: {exc}") from None
        memoria = calcular(pedido, experimental_authorized=os.environ.get(CHAVE) == "1")
    except QuadroError as exc:
        if como_json:
            print(json.dumps({"ok": False, "error_code": exc.code, "errors": exc.errors,
                              "status": "INCONCLUSIVO"}, ensure_ascii=False, indent=2))
        else:
            print(f"Recusado ({exc.code}): " + "; ".join(exc.errors))
        return 2
    if como_json:
        print(json.dumps({"ok": True, "memoria": memoria}, ensure_ascii=False, indent=2))
    else:
        print(memoria_legivel(memoria))
    return 0


if __name__ == "__main__":
    for _fluxo_utf8 in (sys.stdout, sys.stderr):
        try:
            _fluxo_utf8.reconfigure(encoding="utf-8")
        except Exception:
            pass
    raise SystemExit(main())
