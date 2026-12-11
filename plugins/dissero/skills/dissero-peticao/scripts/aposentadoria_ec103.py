#!/usr/bin/env python3
# -*- coding: utf-8 -*-
'Elegibilidade às regras de aposentadoria programada do RGPS depois da EC 103/2019.'





































from __future__ import annotations

import argparse
import calendar
import datetime as dt
import json
import os
import re
import sys
from decimal import Decimal, ROUND_HALF_UP
from typing import Any, Callable

try:
    import ficha_capacidade
except ImportError:
    from . import ficha_capacidade

CAPACIDADE = "aposentadoria_ec103"
CHAVE = "DSR_PREVIDENCIARIO_EXPERIMENTAL"
VERSAO_MOTOR = "dsr.aposentadoria_ec103.motor.v1"
VERSAO_PEDIDO = "dsr.aposentadoria_ec103.pedido.v1"
VERSAO_MEMORIA = "dsr.aposentadoria_ec103.memoria.v1"
DATA_REFORMA = dt.date(2019, 11, 13)
CODIGOS = (
    "capacidade_desabilitada", "pedido_invalido", "data_referencia_anterior_a_reforma",
    "nascimento_posterior_a_referencia", "tempo_incoerente", "magisterio_incoerente",
    "carencia_incoerente", "filiacao_incoerente",
) + ficha_capacidade.CODIGOS

URL_EC103 = "https://www.planalto.gov.br/ccivil_03/constituicao/emendas/emc/emc103.htm"
URL_L8213 = "https://www.planalto.gov.br/ccivil_03/leis/l8213cons.htm"
URL_EC20 = "https://www.planalto.gov.br/ccivil_03/constituicao/emendas/emc/emc20.htm"
FONTES = (
    {"norma": "Emenda Constitucional 103/2019, arts. 3º, 15 a 20, 25, 26 e 36", "url": URL_EC103,
     "conferida_em": "2026-12-08",
     "sha256_do_html": "5b27a9c6df9ee1e162019fb782d142f1ecc141155266f2a95f7f706ab65c5aeb"},
    {"norma": "Lei 8.213/1991, arts. 25, II, 29-C, 48 e 50 (texto compilado)", "url": URL_L8213,
     "conferida_em": "2026-12-08",
     "sha256_do_html": "67a040813243d2889aea19406a3ab7e15ea52e8e3cf22ab212032d95f83f76ae"},
    {"norma": "Emenda Constitucional 20/1998 (CF, art. 201, §§ 7º, I, e 8º, na redação dela)",
     "url": URL_EC20, "conferida_em": "2026-12-08",
     "sha256_do_html": "6508d70b52a112678ebd7bbc3f87f7a60fff4ec9dd34a0ce3680fca240fe307e"},
)




CARENCIA = 180
TABELAS = {

    "art15_pontos": {"F": (86, 1, 100), "M": (96, 1, 105)},

    "art15_pontos_professor": {"F": (81, 1, 92), "M": (91, 1, 100)},

    "art16_idade": {"F": (56 * 12, 6, 62 * 12), "M": (61 * 12, 6, 65 * 12)},

    "art16_idade_professor": {"F": (51 * 12, 6, 57 * 12), "M": (56 * 12, 6, 60 * 12)},

    "art18_idade": {"F": (60 * 12, 6, 62 * 12), "M": (65 * 12, 0, 65 * 12)},
}

TEMPO = {
    "comum": {"F": 30, "M": 35},
    "professor": {"F": 25, "M": 30},
    "art17_corte": {"F": 28, "M": 33},
    "art18": {"F": 15, "M": 15},
    "art19": {"F": 15, "M": 20},
    "art19_professor": {"F": 25, "M": 25},
    "art26_excedente": {"F": 15, "M": 20},
}
IDADE = {
    "art20": {"F": 57, "M": 60},
    "art20_professor": {"F": 52, "M": 55},
    "art19": {"F": 62, "M": 65},
    "art19_professor": {"F": 57, "M": 60},
    "idade_pre_reforma": {"F": 60, "M": 65},
}


PONTOS_29C_NA_REFORMA = {"F": 86, "M": 96}
BONUS_29C_PROFESSOR = 5

HORIZONTE_ANOS = 60

LIMITES = (
    "O resultado diz se os requisitos numéricos informados se cumprem; não afirma direito. A "
    "conferência do CNIS, dos períodos, da concomitância, da carência e da qualidade de segurado "
    "é do advogado.",
    "A média dos salários de contribuição não é calculada aqui: o valor de renda só aparece se o "
    "advogado informar a média, já limitada ao teto (EC 103/2019, art. 26, § 1º).",
    "O fator previdenciário não é calculado: depende da tábua de mortalidade do IBGE vigente na "
    "data do início do benefício (Lei 8.213/1991, art. 29, §§ 7º a 9º), que não está instalada.",
    "O tempo especial não é convertido aqui. O acréscimo da conversão, calculado pelo advogado, só "
    "vale para tempo cumprido até 13/11/2019 (EC 103/2019, art. 25, § 2º).",
    "A projeção supõe contribuição contínua, sem interrupção, a partir da data de referência; nas "
    "regras do professor, supõe que ela continue em magistério.",
)
FORA_DO_ESCOPO = (
    "aposentadoria especial (EC 103/2019, arts. 19, § 1º, I, e 21)",
    "aposentadoria rural e do segurado especial",
    "aposentadoria da pessoa com deficiência (LC 142/2013)",
    "aposentadoria proporcional da EC 20/1998, art. 9º",
    "regimes próprios de previdência",
    "cálculo do fator previdenciário e da média dos salários de contribuição",
    "qualidade de segurado e carência fina (tabela do art. 142 da Lei 8.213/1991)",
)


class AposentadoriaError(RuntimeError):
    def __init__(self, code: str, errors: list[str] | str):
        self.code = code
        self.errors = [errors] if isinstance(errors, str) else list(errors)
        super().__init__("; ".join(self.errors))



_TEMPO_RX = re.compile(r"^(?:(\d{1,3})a)?(?:(\d{1,2})m)?(?:(\d{1,2})d)?$")
_DATA_RX = re.compile(r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$")
_ANO = 360




FOLGA_CONVENCAO_DIAS = 2


def ler_tempo(texto: Any, campo: str) -> int:
    """`NaNmNd` -> dias convencionais. Meses de 0 a 11 e dias de 0 a 29."""
    if not isinstance(texto, str) or not texto.strip():
        raise AposentadoriaError("pedido_invalido", f"{campo}: informe o tempo como 33a0m1d")
    m = _TEMPO_RX.match(texto.strip().lower().replace(" ", ""))
    if not m or not any(m.groups()):
        raise AposentadoriaError("pedido_invalido", f"{campo}: formato inválido ({texto!r}); "
                                 "use anos, meses e dias, como 33a0m1d")
    a, me, d = (int(g or 0) for g in m.groups())
    if me > 11 or d > 29:
        raise AposentadoriaError("pedido_invalido", f"{campo}: meses vão de 0 a 11 e dias de 0 a "
                                 f"29 ({texto!r})")
    return a * _ANO + me * 30 + d


def tempo_amd(dias: int) -> str:
    a, resto = divmod(dias, _ANO)
    me, d = divmod(resto, 30)
    return f"{a}a{me}m{d}d"


def tempo_br(dias: int) -> str:
    a, resto = divmod(dias, _ANO)
    me, d = divmod(resto, 30)
    partes = [f"{a} {'ano' if a == 1 else 'anos'}"] if a or not (me or d) else []
    if me:
        partes.append(f"{me} {'mês' if me == 1 else 'meses'}")
    if d:
        partes.append(f"{d} {'dia' if d == 1 else 'dias'}")
    return partes[0] if len(partes) == 1 else ", ".join(partes[:-1]) + " e " + partes[-1]


def _somar_meses(data: dt.date, meses: int) -> dt.date:
    'Data a data. Sem o dia correspondente no mês de chegada (29/02 num ano não bissexto, 31'


    total = data.year * 12 + (data.month - 1) + meses
    ano, mes = divmod(total, 12)
    ultimo = calendar.monthrange(ano, mes + 1)[1]
    if data.day > ultimo:
        return dt.date(ano, mes + 1, ultimo) + dt.timedelta(days=1)
    return dt.date(ano, mes + 1, data.day)


def diferenca(inicio: dt.date, fim: dt.date) -> tuple[int, int, int]:
    """Anos, meses e dias de data a data (fim >= inicio)."""
    meses = (fim.year - inicio.year) * 12 + (fim.month - inicio.month)
    if _somar_meses(inicio, meses) > fim:
        meses -= 1
    dias = (fim - _somar_meses(inicio, meses)).days
    return meses // 12, meses % 12, dias


def _conv(amd: tuple[int, int, int]) -> int:
    'Anos, meses e dias de data a data -> dias convencionais. O 30º dia de um mês de 31 dias'

    a, me, d = amd
    return a * _ANO + me * 30 + min(d, 29)


def _data_br(data: dt.date | None) -> str:
    return data.strftime("%d/%m/%Y") if data else "-"


def _flex(n: int, singular: str, plural: str) -> str:
    """Número com o substantivo concordando: 1 mês, 2 meses."""
    return f"{n} {singular if n == 1 else plural}"


def _meses_br(meses: int) -> str:
    a, me = divmod(meses, 12)
    return _flex(a, "ano", "anos") + (f" e {_flex(me, 'mês', 'meses')}" if me else "")


def _pontos_br(dias_conv: int) -> str:
    a, resto = divmod(dias_conv, _ANO)
    me, d = divmod(resto, 30)
    return (f"{_flex(a, 'ponto', 'pontos')}, {_flex(me, 'mês', 'meses')} e "
            f"{_flex(d, 'dia', 'dias')}")


def _idade_br(idade: tuple[int, int, int]) -> str:
    a, me, d = idade
    return (f"{_flex(a, 'ano', 'anos')}, {_flex(me, 'mês', 'meses')} e "
            f"{_flex(d, 'dia', 'dias')}")


def _ler_data(valor: Any, campo: str) -> dt.date:
    if not isinstance(valor, str) or not _DATA_RX.match(valor):
        raise AposentadoriaError("pedido_invalido", f"{campo}: use AAAA-MM-DD")
    try:
        return dt.date.fromisoformat(valor)
    except ValueError:
        raise AposentadoriaError("pedido_invalido", f"{campo}: data inexistente ({valor})") from None


def _ler_inteiro(valor: Any, campo: str) -> int:
    if isinstance(valor, bool) or not isinstance(valor, int):
        if isinstance(valor, str) and valor.isdigit():
            return int(valor)
        raise AposentadoriaError("pedido_invalido", f"{campo}: número inteiro não negativo")
    if valor < 0:
        raise AposentadoriaError("pedido_invalido", f"{campo}: número inteiro não negativo")
    return valor


def tabela_do_ano(nome: str, sexo: str, ano: int) -> int:
    """Valor da tabela anual no ano civil `ano` (2019 = base; acréscimos a partir de 2020)."""
    base, passo, teto = TABELAS[nome][sexo]
    return min(teto, base + passo * max(0, ano - 2019))


def coeficiente_art26(sexo: str, tempo_dias: int) -> int:
    """60% + 2 pontos percentuais por ano inteiro acima de 20 (homem) ou 15 (mulher)."""
    excedente = tempo_dias // _ANO - TEMPO["art26_excedente"][sexo]
    return 60 + 2 * max(0, excedente)



_CHAVES = {"schema_version", "sexo", "nascimento", "data_referencia", "tempo_ate_reforma",
           "tempo_total", "contribuicoes", "contribuicoes_ate_reforma",
           "magisterio_ate_reforma", "magisterio_total", "acrescimo_conversao_especial",
           "media_salarios", "filiado_ate_reforma"}
_SEXOS = {"feminino": "F", "f": "F", "mulher": "F", "masculino": "M", "m": "M", "homem": "M"}


def _normalizar(pedido: Any) -> dict[str, Any]:
    if not isinstance(pedido, dict):
        raise AposentadoriaError("pedido_invalido", "o pedido deve ser um objeto")
    sobra = set(pedido) - _CHAVES
    if sobra:
        raise AposentadoriaError("pedido_invalido", "campos desconhecidos: " + ", ".join(sorted(sobra)))
    if pedido.get("schema_version", VERSAO_PEDIDO) != VERSAO_PEDIDO:
        raise AposentadoriaError("pedido_invalido", f"schema_version deve ser {VERSAO_PEDIDO}")
    for campo in ("sexo", "nascimento", "data_referencia", "tempo_ate_reforma", "tempo_total",
                  "contribuicoes"):
        if pedido.get(campo) in (None, ""):
            raise AposentadoriaError("pedido_invalido", f"{campo}: obrigatório")
    sexo = _SEXOS.get(str(pedido["sexo"]).strip().lower())
    if not sexo:
        raise AposentadoriaError("pedido_invalido", "sexo: feminino ou masculino")
    p: dict[str, Any] = {"sexo": sexo}
    p["nascimento"] = _ler_data(pedido["nascimento"], "nascimento")
    p["referencia"] = _ler_data(pedido["data_referencia"], "data_referencia")
    p["tempo_reforma"] = ler_tempo(pedido["tempo_ate_reforma"], "tempo_ate_reforma")
    p["tempo_total"] = ler_tempo(pedido["tempo_total"], "tempo_total")
    p["carencia"] = _ler_inteiro(pedido["contribuicoes"], "contribuicoes")
    cr = pedido.get("contribuicoes_ate_reforma")
    p["carencia_reforma"] = None if cr in (None, "") else _ler_inteiro(cr, "contribuicoes_ate_reforma")
    mr, mt = pedido.get("magisterio_ate_reforma"), pedido.get("magisterio_total")
    if (mr in (None, "")) != (mt in (None, "")):
        raise AposentadoriaError("pedido_invalido", "magistério: informe o tempo até 13/11/2019 "
                                 "e o tempo total, os dois")
    p["mag_reforma"] = None if mr in (None, "") else ler_tempo(mr, "magisterio_ate_reforma")
    p["mag_total"] = None if mt in (None, "") else ler_tempo(mt, "magisterio_total")
    ac = pedido.get("acrescimo_conversao_especial")
    p["acrescimo"] = 0 if ac in (None, "") else ler_tempo(ac, "acrescimo_conversao_especial")
    media = pedido.get("media_salarios")
    if media in (None, ""):
        p["media"] = None
    else:
        if not isinstance(media, str) or not re.match(r"^(?:0|[1-9][0-9]*)(?:\.[0-9]{1,2})?$", media):
            raise AposentadoriaError("pedido_invalido", "media_salarios: valor em reais, como 4123.45")
        p["media"] = Decimal(media)
    fil = pedido.get("filiado_ate_reforma")
    if fil not in (None, True, False):
        raise AposentadoriaError("pedido_invalido", "filiado_ate_reforma: verdadeiro ou falso")
    p["filiado_declarado"] = fil
    return p


def _conferir_coerencia(p: dict[str, Any]) -> None:
    nasc, ref = p["nascimento"], p["referencia"]
    if ref < DATA_REFORMA:
        raise AposentadoriaError("data_referencia_anterior_a_reforma",
                                 "a data de referência deve ser 13/11/2019 ou posterior")
    if nasc > ref:
        raise AposentadoriaError("nascimento_posterior_a_referencia",
                                 "a data de nascimento é posterior à data de referência")
    erros = []
    if p["tempo_reforma"] > p["tempo_total"]:
        erros.append("o tempo até 13/11/2019 é maior que o tempo total")
    vida_ref = _conv(diferenca(nasc, ref))
    if p["tempo_total"] > vida_ref:
        erros.append("o tempo total é maior que a idade na data de referência")
    if nasc <= DATA_REFORMA and p["tempo_reforma"] > _conv(diferenca(nasc, DATA_REFORMA)):
        erros.append("o tempo até 13/11/2019 é maior que a idade naquela data")
    if nasc > DATA_REFORMA and p["tempo_reforma"] > 0:
        erros.append("há tempo até 13/11/2019 para quem nasceu depois dessa data")
    depois = _conv(diferenca(DATA_REFORMA, ref))
    if p["tempo_total"] - p["tempo_reforma"] > depois + FOLGA_CONVENCAO_DIAS:
        erros.append("o tempo depois de 13/11/2019 é maior que o período decorrido até a data de "
                     "referência (concomitância deve vir resolvida)")
    if erros:
        raise AposentadoriaError("tempo_incoerente", erros)
    if p["mag_reforma"] is not None:
        erros = []
        if p["mag_reforma"] > p["mag_total"]:
            erros.append("o magistério até 13/11/2019 é maior que o magistério total")
        if p["mag_reforma"] > p["tempo_reforma"]:
            erros.append("o magistério até 13/11/2019 é maior que o tempo de contribuição até lá")
        if p["mag_total"] > p["tempo_total"]:
            erros.append("o magistério total é maior que o tempo de contribuição total")
        if p["mag_total"] - p["mag_reforma"] > p["tempo_total"] - p["tempo_reforma"]:
            erros.append("o magistério depois de 13/11/2019 é maior que a contribuição no período")
        if erros:
            raise AposentadoriaError("magisterio_incoerente", erros)
    if p["carencia_reforma"] is not None and p["carencia_reforma"] > p["carencia"]:
        raise AposentadoriaError("carencia_incoerente",
                                 "as contribuições até 13/11/2019 superam as da data de referência")
    if p["acrescimo"] and p["tempo_reforma"] == 0:
        raise AposentadoriaError("tempo_incoerente", "há acréscimo de conversão de tempo especial "
                                 "sem tempo de contribuição até 13/11/2019")
    if p["filiado_declarado"] is False and p["tempo_reforma"] > 0:
        raise AposentadoriaError("filiacao_incoerente", "declarada filiação posterior a 13/11/2019 "
                                 "com tempo de contribuição até essa data")



class Estado:
    """Idade, tempo, magistério e carência numa data, pela premissa de contribuição contínua."""

    def __init__(self, p: dict[str, Any], data: dt.date):
        self.data = data
        self.ano = data.year
        corrido = _conv(diferenca(p["referencia"], data)) if data >= p["referencia"] else 0
        self.idade = diferenca(p["nascimento"], data)
        self.idade_meses = self.idade[0] * 12 + self.idade[1]
        self.idade_conv = _conv(self.idade)
        self.tempo = p["tempo_total"] + p["acrescimo"] + corrido
        self.mag = None if p["mag_total"] is None else p["mag_total"] + corrido
        a, m, _ = diferenca(p["referencia"], data) if data >= p["referencia"] else (0, 0, 0)
        self.carencia = p["carencia"] + a * 12 + m


def _req(nome: str, exigido: str, apurado: str, cumpre: bool | None, falta: str | None = None):
    return {"requisito": nome, "exigido": exigido, "apurado": apurado,
            "cumpre": cumpre, "falta": None if cumpre else falta}


def _idade_req(e: Estado, meses_exigidos: int) -> dict:
    cumpre = e.idade_meses >= meses_exigidos
    falta = None
    if not cumpre:
        falta = "idade de " + _meses_br(meses_exigidos)
    return _req("idade", _meses_br(meses_exigidos),
                _idade_br(e.idade), cumpre, falta)


def _tempo_req(rotulo: str, apurado_dias: int | None, exigido_dias: int) -> dict:
    if apurado_dias is None:
        return _req(rotulo, tempo_br(exigido_dias), "não informado", None)
    cumpre = apurado_dias >= exigido_dias
    return _req(rotulo, tempo_br(exigido_dias), tempo_br(apurado_dias), cumpre,
                None if cumpre else tempo_br(exigido_dias - apurado_dias) + " de " + rotulo)


def _carencia_req(apurado: int | None) -> dict:
    if apurado is None:
        return _req("carência", f"{CARENCIA} contribuições", "não informada", None)
    cumpre = apurado >= CARENCIA
    return _req("carência", f"{CARENCIA} contribuições", f"{apurado} contribuições", cumpre,
                None if cumpre else f"{CARENCIA - apurado} contribuições de carência")



class Regra:
    def __init__(self, ident: str, nome: str, norma: str, renda_norma: str, *,
                 aplicavel: bool, motivo: str | None,
                 requisitos: Callable[[Estado], list[dict]] | None,
                 coeficiente: Callable[[Estado], int | None] | None,
                 renda_texto: Callable[[Estado], str], projetavel: bool = True,
                 base_propria: bool = False):
        self.ident, self.nome, self.norma, self.renda_norma = ident, nome, norma, renda_norma



        self.base_propria = base_propria
        self.aplicavel, self.motivo = aplicavel, motivo
        self.requisitos, self.coeficiente, self.renda_texto = requisitos, coeficiente, renda_texto
        self.projetavel = projetavel


def _situacao(reqs: list[dict]) -> str:
    if any(r["cumpre"] is False for r in reqs):
        return "nao_cumpre"
    if any(r["cumpre"] is None for r in reqs):
        return "nao_aferido"
    return "cumpre"


def _montar_regras(p: dict[str, Any]) -> list[Regra]:
    s = p["sexo"]
    filiado = p["filiado_declarado"] if p["filiado_declarado"] is not None else p["tempo_reforma"] > 0
    t_ref = p["tempo_reforma"] + p["acrescimo"]
    prof = p["mag_total"] is not None
    nao_filiado = "não se aplica: sem filiação até 13/11/2019"
    sem_mag = "não aferida: tempo de magistério não informado"
    regras: list[Regra] = []

    def _tempo_total(e):

        return e.tempo

    def coef26(tempo_fn):
        return lambda e: coeficiente_art26(s, tempo_fn(e))

    def texto26(tempo_fn):
        def f(e):
            anos = tempo_fn(e) // _ANO
            return (f"60% da média, mais 2 pontos percentuais por ano acima de "
                    f"{TEMPO['art26_excedente'][s]} ({anos} anos inteiros de contribuição)")
        return f


    est_reforma = Estado(dict(p, referencia=DATA_REFORMA, tempo_total=p["tempo_reforma"],
                              mag_total=p["mag_reforma"],
                              carencia=p["carencia_reforma"] if p["carencia_reforma"] is not None else 0),
                         DATA_REFORMA) if p["nascimento"] <= DATA_REFORMA else None
    car_ref = p["carencia_reforma"]

    def adquirido_tc(professor: bool):
        def reqs(_e):
            e = est_reforma
            if professor:
                return [_tempo_req("tempo de magistério", e.mag, TEMPO["professor"][s] * _ANO),
                        _carencia_req(car_ref)]
            return [_tempo_req("tempo de contribuição", e.tempo, TEMPO["comum"][s] * _ANO),
                    _carencia_req(car_ref)]

        def renda(_e):
            e = est_reforma
            tempo = e.mag if professor else e.tempo
            meses = (e.idade[0] * 12 + e.idade[1]) + (tempo // 30)
            bonus = BONUS_29C_PROFESSOR * 12 if professor else 0
            exig = PONTOS_29C_NA_REFORMA[s] * 12
            soma = meses + bonus
            pts = f"{_flex(soma // 12, 'ponto', 'pontos')} e {_flex(soma % 12, 'mês', 'meses')}"
            if soma >= exig:
                return (f"média sem o fator previdenciário: soma de idade e tempo em 13/11/2019 de "
                        f"{pts}, mínimo de {PONTOS_29C_NA_REFORMA[s]} (Lei 8.213/1991, art. 29-C"
                        + (", § 3º" if professor else "") + ")")
            return (f"média multiplicada pelo fator previdenciário, não calculado; a soma de idade e "
                    f"tempo em 13/11/2019 ({pts}) não alcança os {PONTOS_29C_NA_REFORMA[s]} pontos "
                    f"do art. 29-C da Lei 8.213/1991")
        return reqs, renda

    for professor in (False, True):
        ident = "direito_adquirido_tempo" + ("_professor" if professor else "")
        nome = ("Direito adquirido: tempo de contribuição"
                + (" do professor" if professor else ""))
        norma = ("EC 103/2019, art. 3º; CF, art. 201, § 7º, I"
                 + (", e § 8º" if professor else "") + ", na redação da EC 20/1998; "
                 "Lei 8.213/1991, art. 25, II")
        aplic, motivo = True, None
        if est_reforma is None or not filiado:
            aplic, motivo = False, nao_filiado
        elif professor and not prof:
            aplic, motivo = False, sem_mag
        reqs, renda = adquirido_tc(professor)
        regras.append(Regra(ident, nome, norma, "Lei 8.213/1991, arts. 29 e 29-C",
                            aplicavel=aplic, motivo=motivo, requisitos=reqs if aplic else None,
                            coeficiente=None, renda_texto=renda, projetavel=False))

    def adq_idade_reqs(_e):
        e = est_reforma
        return [_idade_req(e, IDADE["idade_pre_reforma"][s] * 12), _carencia_req(car_ref)]

    def adq_idade_coef(_e):
        if car_ref is None:
            return None
        return min(100, 70 + car_ref // 12)

    regras.append(Regra(
        "direito_adquirido_idade", "Direito adquirido: idade",
        "EC 103/2019, art. 3º; Lei 8.213/1991, arts. 25, II, e 48", "Lei 8.213/1991, art. 50",
        aplicavel=bool(est_reforma is not None and filiado),
        motivo=None if (est_reforma is not None and filiado) else nao_filiado,
        requisitos=adq_idade_reqs, coeficiente=adq_idade_coef,
        renda_texto=lambda e: ("70% do salário de benefício mais 1% por grupo de 12 contribuições "
                               "até 13/11/2019, até 100%; o percentual incide sobre o salário de "
                               "benefício anterior à reforma (Lei 8.213/1991, art. 29, I, na "
                               "redação da Lei 9.876/1999), e não sobre a média informada, que é "
                               "a do art. 26 da EC 103/2019; por isso não há valor estimado nem "
                               "comparação com os coeficientes das outras regras"),
        projetavel=False, base_propria=True))


    def pontos_req(e: Estado, tempo: int, tabela: str) -> dict:
        exig = tabela_do_ano(tabela, s, e.ano) * _ANO
        soma = e.idade_conv + tempo
        cumpre = soma >= exig
        return _req(f"pontos (tabela de {e.ano})", f"{exig // _ANO} pontos", _pontos_br(soma),
                    cumpre, None if cumpre else _pontos_br(exig - soma) + " de pontos")

    for professor in (False, True):
        tempo_fn = (lambda e: e.mag) if professor else (lambda e: e.tempo)
        tab = "art15_pontos_professor" if professor else "art15_pontos"
        tmin = TEMPO["professor" if professor else "comum"][s] * _ANO
        rot = "tempo de magistério" if professor else "tempo de contribuição"
        aplic, motivo = filiado, None if filiado else nao_filiado
        if aplic and professor and not prof:
            aplic, motivo = False, sem_mag

        def reqs(e, tempo_fn=tempo_fn, tab=tab, tmin=tmin, rot=rot):
            return [_tempo_req(rot, tempo_fn(e), tmin), pontos_req(e, tempo_fn(e), tab),
                    _carencia_req(e.carencia)]
        regras.append(Regra(
            "art15_pontos" + ("_professor" if professor else ""),
            "Transição por pontos" + (" do professor" if professor else ""),
            "EC 103/2019, art. 15, " + ("§§ 2º e 3º" if professor else "I e II, e §§ 1º e 2º")
            + "; Lei 8.213/1991, art. 25, II",
            "EC 103/2019, art. 26, § 2º, I" + (", e § 5º" if s == "F" else ""),
            aplicavel=aplic, motivo=motivo, requisitos=reqs, coeficiente=coef26(_tempo_total),
            renda_texto=texto26(_tempo_total)))


    for professor in (False, True):
        tempo_fn = (lambda e: e.mag) if professor else (lambda e: e.tempo)
        tab = "art16_idade_professor" if professor else "art16_idade"
        tmin = TEMPO["professor" if professor else "comum"][s] * _ANO
        rot = "tempo de magistério" if professor else "tempo de contribuição"
        aplic, motivo = filiado, None if filiado else nao_filiado
        if aplic and professor and not prof:
            aplic, motivo = False, sem_mag

        def reqs(e, tempo_fn=tempo_fn, tab=tab, tmin=tmin, rot=rot):
            r = _idade_req(e, tabela_do_ano(tab, s, e.ano))
            r["requisito"] = f"idade (tabela de {e.ano})"
            return [_tempo_req(rot, tempo_fn(e), tmin), r, _carencia_req(e.carencia)]
        regras.append(Regra(
            "art16_idade_minima" + ("_professor" if professor else ""),
            "Transição por idade mínima progressiva" + (" do professor" if professor else ""),
            "EC 103/2019, art. 16, " + ("§ 2º" if professor else "I e II, e § 1º")
            + "; Lei 8.213/1991, art. 25, II",
            "EC 103/2019, art. 26, § 2º, I" + (", e § 5º" if s == "F" else ""),
            aplicavel=aplic, motivo=motivo, requisitos=reqs, coeficiente=coef26(_tempo_total),
            renda_texto=texto26(_tempo_total)))


    corte = TEMPO["art17_corte"][s] * _ANO
    tmin = TEMPO["comum"][s] * _ANO
    faltava = max(0, tmin - t_ref)
    pedagio17 = -(-faltava // 2)
    if not filiado:
        aplic, motivo = False, nao_filiado
    elif t_ref <= corte:
        aplic, motivo = False, (f"não se aplica: em 13/11/2019 o tempo era de {tempo_br(t_ref)}, "
                                f"e a regra exige mais de {TEMPO['art17_corte'][s]} anos")
    else:
        aplic, motivo = True, None
    regras.append(Regra(
        "art17_pedagio_50", "Transição com pedágio de 50%",
        "EC 103/2019, art. 17, caput, I e II; Lei 8.213/1991, art. 25, II",
        "EC 103/2019, art. 17, parágrafo único",
        aplicavel=aplic, motivo=motivo,
        requisitos=lambda e, tmin=tmin, pedagio17=pedagio17: [
            _tempo_req("tempo de contribuição", e.tempo, tmin + pedagio17),
            _carencia_req(e.carencia)],
        coeficiente=None,
        renda_texto=lambda e, pedagio17=pedagio17, faltava=faltava: (
            "média multiplicada pelo fator previdenciário, não calculado; "
                               f"pedágio de {tempo_br(pedagio17)} (metade dos {tempo_br(faltava)} "
                               "que faltavam em 13/11/2019)")))


    regras.append(Regra(
        "art18_idade", "Transição por idade",
        "EC 103/2019, art. 18, I e II, e § 1º; Lei 8.213/1991, art. 25, II",
        "EC 103/2019, art. 26, § 2º, I" + (", e § 5º" if s == "F" else ""),
        aplicavel=filiado, motivo=None if filiado else nao_filiado,
        requisitos=lambda e: [
            dict(_idade_req(e, tabela_do_ano("art18_idade", s, e.ano)),
                 requisito=f"idade (tabela de {e.ano})"),
            _tempo_req("tempo de contribuição", e.tempo, TEMPO["art18"][s] * _ANO),
            _carencia_req(e.carencia)],
        coeficiente=coef26(lambda e: e.tempo), renda_texto=texto26(lambda e: e.tempo)))


    for professor in (False, True):
        base_t = TEMPO["professor" if professor else "comum"][s] * _ANO
        t_ref_rule = (p["mag_reforma"] if professor else t_ref)
        falt = max(0, base_t - (t_ref_rule or 0))
        idade_min = IDADE["art20_professor" if professor else "art20"][s] * 12
        tempo_fn = (lambda e: e.mag) if professor else (lambda e: e.tempo)
        rot = "tempo de magistério" if professor else "tempo de contribuição"
        aplic, motivo = filiado, None if filiado else nao_filiado
        if aplic and professor and not prof:
            aplic, motivo = False, sem_mag

        def reqs(e, base_t=base_t, falt=falt, idade_min=idade_min, tempo_fn=tempo_fn, rot=rot):
            return [_idade_req(e, idade_min), _tempo_req(rot, tempo_fn(e), base_t + falt),
                    _carencia_req(e.carencia)]

        def renda(e, falt=falt):
            return (f"100% da média; pedágio de {tempo_br(falt)} (todo o tempo que faltava em "
                    "13/11/2019)")
        regras.append(Regra(
            "art20_pedagio_100" + ("_professor" if professor else ""),
            "Transição com pedágio de 100%" + (" do professor" if professor else ""),
            "EC 103/2019, art. 20, I, II e IV" + (", e § 1º" if professor else "")
            + "; Lei 8.213/1991, art. 25, II",
            "EC 103/2019, art. 20, § 2º, II, e art. 26, § 3º, I",
            aplicavel=aplic, motivo=motivo, requisitos=reqs, coeficiente=lambda e: 100,
            renda_texto=renda))


    so_depois = "não se aplica: filiado até 13/11/2019 (a regra de idade é a do art. 18)"
    for professor in (False, True):
        tempo_fn = (lambda e: e.mag) if professor else (lambda e: e.tempo)
        rot = "tempo de magistério" if professor else "tempo de contribuição"
        tmin = TEMPO["art19_professor" if professor else "art19"][s] * _ANO
        idade_min = IDADE["art19_professor" if professor else "art19"][s] * 12
        aplic, motivo = not filiado, None if not filiado else so_depois
        if aplic and professor and not prof:
            aplic, motivo = False, sem_mag

        def reqs(e, tempo_fn=tempo_fn, rot=rot, tmin=tmin, idade_min=idade_min):
            return [_idade_req(e, idade_min), _tempo_req(rot, tempo_fn(e), tmin),
                    _carencia_req(e.carencia)]
        regras.append(Regra(
            "art19_permanente" + ("_professor" if professor else ""),
            "Regra permanente" + (" do professor" if professor else ""),
            "EC 103/2019, art. 19, " + ("§ 1º, II" if professor else "caput")
            + "; Lei 8.213/1991, art. 25, II",
            "EC 103/2019, art. 19, § 2º, e art. 26, § 2º, IV" + (", e § 5º" if s == "F" else ""),
            aplicavel=aplic, motivo=motivo, requisitos=reqs, coeficiente=coef26(_tempo_total),
            renda_texto=texto26(_tempo_total)))
    return regras



def _avaliar(regra: Regra, e: Estado) -> tuple[str, list[dict]]:
    reqs = regra.requisitos(e)
    return _situacao(reqs), reqs


def _renda(regra: Regra, e: Estado, media: Decimal | None) -> dict:
    coef = regra.coeficiente(e) if regra.coeficiente else None
    valor = None
    if coef is not None and media is not None and not regra.base_propria:
        valor = str((media * Decimal(coef) / 100).quantize(Decimal("0.01"), ROUND_HALF_UP))
    return {"coeficiente_percentual": coef, "como_se_apura": regra.renda_texto(e),
            "norma": regra.renda_norma, "valor_estimado": valor,
            "base_de_calculo": ("salario_de_beneficio_anterior_a_reforma" if regra.base_propria
                                else "media_art26_ec103")}


def calcular(pedido: Any, *, hoje: dt.date | None = None, experimental_authorized: bool = False,
             registro_capacidades: Any = None) -> dict[str, Any]:
    'Memória da elegibilidade; desabilitado por padrão.'



    if experimental_authorized is not True:
        raise AposentadoriaError(
            "capacidade_desabilitada",
            "A elegibilidade às regras da EC 103/2019 é experimental e exige autorização "
            "explícita nesta execução.")
    hoje = hoje or dt.date.today()
    try:
        ficha_capacidade.exigir(CAPACIDADE, hoje=hoje, registro=registro_capacidades)
    except ficha_capacidade.FichaRecusada as exc:
        raise AposentadoriaError(exc.codigo, exc.mensagem) from None
    p = _normalizar(pedido)
    _conferir_coerencia(p)
    regras = _montar_regras(p)
    ref = p["referencia"]
    est_ref = Estado(p, ref)

    resultado: dict[str, dict[str, Any]] = {}
    pendentes = []
    for r in regras:
        afericao = ref if r.projetavel else DATA_REFORMA
        item: dict[str, Any] = {"id": r.ident, "nome": r.nome, "norma": r.norma,
                                "aplicavel": r.aplicavel, "motivo": r.motivo,
                                "aferida_em": afericao.isoformat()}
        if not r.aplicavel:

            sit = "nao_aferido" if r.motivo and r.motivo.startswith("não aferida") else "nao_aplicavel"
            item.update(situacao=sit, requisitos_na_referencia=[], falta=[],
                        data_em_que_cumpre=None, projecao=None, renda=None)
        else:
            sit, reqs = _avaliar(r, est_ref)
            item.update(situacao=sit, requisitos_na_referencia=reqs,
                        falta=[q["falta"] for q in reqs if q["falta"]])
            if sit == "cumpre":
                item.update(data_em_que_cumpre=afericao.isoformat(), projecao=None,
                            renda=_renda(r, est_ref, p["media"]))
            elif not r.projetavel:
                item.update(data_em_que_cumpre=None,
                            projecao="não se projeta: o requisito é aferido em 13/11/2019",
                            renda=None)
            elif sit == "nao_aferido":
                item.update(data_em_que_cumpre=None, projecao="não se projeta: falta dado",
                            renda=None)
            else:
                item.update(data_em_que_cumpre=None, projecao=None, renda=None)
                pendentes.append(r)
        resultado[r.ident] = item



    limite = (dt.date(9999, 12, 31) if ref.year + HORIZONTE_ANOS > 9998
              else _somar_meses(ref, HORIZONTE_ANOS * 12))
    data = ref
    while pendentes and data < limite:
        data += dt.timedelta(days=1)
        e = Estado(p, data)
        for r in list(pendentes):
            sit, reqs = _avaliar(r, e)
            if sit == "cumpre":
                item = resultado[r.ident]
                item["data_em_que_cumpre"] = data.isoformat()
                item["projecao"] = "data projetada com contribuição contínua"
                item["requisitos_na_data_projetada"] = reqs
                item["renda"] = _renda(r, e, p["media"])
                pendentes.remove(r)
    for r in pendentes:
        resultado[r.ident]["projecao"] = (f"não se cumpre até {_data_br(limite)} pela premissa de "
                                          "contribuição contínua")

    regras_saida = list(resultado.values())
    com_data = [x for x in regras_saida if x["data_em_que_cumpre"]]
    primeira = min((x["data_em_que_cumpre"] for x in com_data), default=None)
    comparaveis = [x for x in com_data if x["renda"]
                   and x["renda"]["coeficiente_percentual"] is not None
                   and x["renda"]["base_de_calculo"] == "media_art26_ec103"]
    maior = max((x["renda"]["coeficiente_percentual"] for x in comparaveis), default=None)
    comparativo = {
        "cumpre_primeiro": {"data": primeira,
                            "regras": [x["id"] for x in com_data if x["data_em_que_cumpre"] == primeira]},
        "maior_coeficiente": {"coeficiente_percentual": maior,
                              "regras": [x["id"] for x in comparaveis
                                         if x["renda"]["coeficiente_percentual"] == maior]
                              if maior is not None else []},
        "nota": ("As duas leituras aparecem lado a lado; a escolha da regra e da data é do "
                 "advogado. Regra com fator previdenciário não tem coeficiente aqui, e o "
                 "direito adquirido por idade fica fora da comparação de coeficientes: o "
                 "percentual dele incide sobre o salário de benefício anterior à reforma."),
    }
    return {
        "schema_version": VERSAO_MEMORIA,
        "motor": VERSAO_MOTOR,
        "capacidade": CAPACIDADE,
        "entrada": {
            "sexo": "feminino" if p["sexo"] == "F" else "masculino",
            "nascimento": p["nascimento"].isoformat(),
            "data_referencia": ref.isoformat(),
            "tempo_ate_reforma": tempo_amd(p["tempo_reforma"]),
            "tempo_total": tempo_amd(p["tempo_total"]),
            "acrescimo_conversao_especial": tempo_amd(p["acrescimo"]),
            "contribuicoes": p["carencia"],
            "contribuicoes_ate_reforma": p["carencia_reforma"],
            "magisterio_ate_reforma": None if p["mag_reforma"] is None else tempo_amd(p["mag_reforma"]),
            "magisterio_total": None if p["mag_total"] is None else tempo_amd(p["mag_total"]),
            "media_salarios": None if p["media"] is None else str(p["media"]),
            "filiado_ate_reforma": (p["filiado_declarado"] if p["filiado_declarado"] is not None
                                    else p["tempo_reforma"] > 0),
        },
        "na_referencia": {
            "idade": _idade_br(est_ref.idade),
            "tempo_de_contribuicao": tempo_amd(est_ref.tempo),
            "contribuicoes": est_ref.carencia,
        },
        "regras": regras_saida,
        "comparativo": comparativo,
        "convencoes": [
            "Tempo em anos, meses e dias, com o mês de 30 dias e o ano de 12 meses; contado de data "
            "a data, o mês só se completa no mesmo dia do mês seguinte.",
            "Idade e tempo corrido contados de data a data; sem o dia correspondente no mês (29 de "
            "fevereiro num ano não bissexto, dia 31 num mês de 30 dias), completam-se no primeiro "
            "dia seguinte (Lei 810/1949, art. 3º; Código Civil, art. 132, § 3º).",
            "Pontos do art. 15 com idade e tempo em dias (art. 15, § 2º), pela mesma convenção.",
            "Tabela anual pelo ano civil da data aferida; os acréscimos valem desde 1º de janeiro.",
            "Pedágio de 50% arredondado para cima ao dia inteiro.",
            "Direito adquirido aferido em 13/11/2019, data de entrada em vigor da EC 103/2019 "
            "(art. 36, III); a soma do art. 29-C da Lei 8.213/1991 conta meses completos (§ 1º).",
        ],
        "limites": list(LIMITES),
        "fora_do_escopo": list(FORA_DO_ESCOPO),
        "fontes": [dict(f) for f in FONTES],
    }



_SITUACAO_BR = {"cumpre": "cumpre", "nao_cumpre": "não cumpre", "nao_aplicavel": "não se aplica",
                "nao_aferido": "não aferida"}


def memoria_legivel(m: dict[str, Any]) -> str:
    e = m["entrada"]
    linhas = [
        "Elegibilidade às regras de aposentadoria do RGPS (EC 103/2019)",
        f"Segurado(a) do sexo {e['sexo']}, nascido(a) em "
        f"{_data_br(dt.date.fromisoformat(e['nascimento']))}; data de referência "
        f"{_data_br(dt.date.fromisoformat(e['data_referencia']))}.",
        f"Na data de referência: idade de {m['na_referencia']['idade']}, tempo de contribuição de "
        f"{tempo_br(ler_tempo(m['na_referencia']['tempo_de_contribuicao'], 'tempo'))}, "
        f"{m['na_referencia']['contribuicoes']} contribuições de carência.",
        "",
    ]
    for r in m["regras"]:
        cab = f"- {r['nome']} ({r['norma']}): "
        if not r["requisitos_na_referencia"] and r["motivo"]:
            linhas.append(cab + r["motivo"] + ".")
            continue
        cab += _SITUACAO_BR[r["situacao"]]
        na_reforma = r["aferida_em"] == DATA_REFORMA.isoformat()
        if r["data_em_que_cumpre"]:
            d = _data_br(dt.date.fromisoformat(r["data_em_que_cumpre"]))
            if r["situacao"] != "cumpre":
                cab += f"; cumpre em {d}, com contribuição contínua"
            else:
                cab += " em 13/11/2019" if na_reforma else " na data de referência"
        elif r["projecao"]:
            cab += f"; {r['projecao']}"
        linhas.append(cab + ".")
        if r["falta"]:
            quando = "Faltava em 13/11/2019" if na_reforma else "Falta na data de referência"
            linhas.append(f"  {quando}: " + "; ".join(r["falta"]) + ".")
        if r["renda"]:
            rd = r["renda"]
            txt = f"  Renda: {rd['como_se_apura']} ({rd['norma']})"
            if rd["coeficiente_percentual"] is not None:
                txt += f"; coeficiente de {rd['coeficiente_percentual']}%"
            if rd["valor_estimado"]:
                txt += f", R$ {rd['valor_estimado'].replace('.', ',')} sobre a média informada"
            linhas.append(txt + ".")
    c = m["comparativo"]
    linhas.append("")
    if c["cumpre_primeiro"]["data"]:
        nomes = [r["nome"] for r in m["regras"] if r["id"] in c["cumpre_primeiro"]["regras"]]
        linhas.append(f"Cumpre primeiro: {', '.join(nomes)}, em "
                      f"{_data_br(dt.date.fromisoformat(c['cumpre_primeiro']['data']))}.")
    if c["maior_coeficiente"]["coeficiente_percentual"] is not None:
        nomes = [r["nome"] for r in m["regras"] if r["id"] in c["maior_coeficiente"]["regras"]]
        linhas.append(f"Maior coeficiente: {c['maior_coeficiente']['coeficiente_percentual']}%, em "
                      f"{', '.join(nomes)}.")
    linhas.append(c["nota"])
    linhas.append("")
    linhas.extend(["Convenções:"] + ["  " + x for x in m["convencoes"]])
    linhas.extend(["Limites:"] + ["  " + x for x in m["limites"]])
    linhas.append("Fora do escopo: " + "; ".join(m["fora_do_escopo"]) + ".")
    linhas.append("Texto legal conferido no Planalto em 08/12/2026.")
    return "\n".join(linhas)



class _Parser(argparse.ArgumentParser):
    def error(self, message):
        raise AposentadoriaError("pedido_invalido", message)


def main(argv: list[str] | None = None) -> int:
    parser = _Parser(description="Elegibilidade às regras de aposentadoria da EC 103/2019")
    parser.add_argument("--sexo", required=True)
    parser.add_argument("--nascimento", required=True)
    parser.add_argument("--data-referencia", required=True)
    parser.add_argument("--tempo-ate-reforma", required=True,
                        help="tempo de contribuição até 13/11/2019, como 33a0m1d")
    parser.add_argument("--tempo-total", required=True,
                        help="tempo de contribuição até a data de referência")
    parser.add_argument("--contribuicoes", required=True, help="contribuições para carência")
    parser.add_argument("--contribuicoes-ate-reforma")
    parser.add_argument("--magisterio-ate-reforma")
    parser.add_argument("--magisterio-total")
    parser.add_argument("--acrescimo-conversao-especial")
    parser.add_argument("--media-salarios")
    parser.add_argument("--filiado-ate-reforma", choices=("sim", "nao"))
    parser.add_argument("--json", action="store_true", help="saída em JSON")
    como_json = "--json" in (argv if argv is not None else sys.argv[1:])
    try:
        a = parser.parse_args(argv)
        pedido = {
            "sexo": a.sexo, "nascimento": a.nascimento, "data_referencia": a.data_referencia,
            "tempo_ate_reforma": a.tempo_ate_reforma, "tempo_total": a.tempo_total,
            "contribuicoes": a.contribuicoes,
            "contribuicoes_ate_reforma": a.contribuicoes_ate_reforma,
            "magisterio_ate_reforma": a.magisterio_ate_reforma,
            "magisterio_total": a.magisterio_total,
            "acrescimo_conversao_especial": a.acrescimo_conversao_especial,
            "media_salarios": a.media_salarios,
            "filiado_ate_reforma": None if a.filiado_ate_reforma is None
            else a.filiado_ate_reforma == "sim",
        }
        autorizado = os.environ.get(CHAVE) == "1"
        memoria = calcular(pedido, experimental_authorized=autorizado)
    except AposentadoriaError as exc:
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
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass
    raise SystemExit(main())
