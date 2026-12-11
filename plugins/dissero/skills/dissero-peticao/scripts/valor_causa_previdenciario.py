#!/usr/bin/env python3
# -*- coding: utf-8 -*-
'Valor da causa na ação previdenciária de benefício e a comparação com o teto do JEF.'
































































from __future__ import annotations

import argparse
import calendar
import datetime as dt
import json
import os
import re
import sys
from decimal import Decimal, ROUND_HALF_UP
from typing import Any

try:
    import ficha_capacidade
    import competencia
except ImportError:
    from . import ficha_capacidade, competencia

CAPACIDADE = "valor_causa_previdenciario"
CHAVE = "DSR_VALOR_CAUSA_PREVIDENCIARIO_EXPERIMENTAL"
VERSAO_MOTOR = "dsr.valor_causa_previdenciario.motor.v1"
VERSAO_MEMORIA = "dsr.valor_causa_previdenciario.memoria.v1"
ESPECIES = ("concessao", "restabelecimento", "revisao")
CODIGOS = (
    "capacidade_desabilitada", "pedido_invalido", "inicio_posterior_ao_ajuizamento",
    "renda_incoerente", "tabela_invalida", "tabela_sm_fora_vigencia",
) + ficha_capacidade.CODIGOS



TETO_JEF_SALARIOS_MINIMOS = 60
PARCELAS_VINCENDAS = 12
ANOS_PRESCRICAO = 5
DIAS_MES_INTEIRO_ABONO = 15

URL_L10259 = "https://www.planalto.gov.br/ccivil_03/leis/leis_2001/l10259.htm"
URL_CPC = "https://www.planalto.gov.br/ccivil_03/_ato2015-2018/2015/lei/l13105compilada.htm"
URL_L8213 = "https://www.planalto.gov.br/ccivil_03/leis/l8213cons.htm"
URL_L4090 = "https://www.planalto.gov.br/ccivil_03/leis/l4090.htm"
URL_TEMA_1030 = ("https://processo.stj.jus.br/repetitivos/temas_repetitivos/pesquisa.jsp?"
                 "novaConsulta=true&tipo_pesquisa=T&cod_tema_inicial=1030&cod_tema_final=1030")
FONTES = (
    {"norma": "Lei 10.259/2001, art. 3º, caput e §§ 2º e 3º", "url": URL_L10259,
     "conferida_em": "2026-12-08",
     "sha256_do_html": "759b021c91920a92f89e2642aa0eed0456f017d024dcda793f920286d1d20501"},
    {"norma": "CPC, art. 292, §§ 1º e 2º (texto compilado)", "url": URL_CPC,
     "conferida_em": "2026-12-08",
     "sha256_do_html": "2f62d427e7e43b30da296a77a2c495b59ac5415862682ee88386d5dc95a9c895"},
    {"norma": "Lei 8.213/1991, art. 40, parágrafo único, e art. 103, parágrafo único (texto "
              "compilado)", "url": URL_L8213, "conferida_em": "2026-12-08",
     "sha256_do_html": "da402485060e9ba7ccf89f51198b43b80bec71726120f0423f81b82baf89c961"},
    {"norma": "Lei 4.090/1962, art. 1º, §§ 1º e 2º (Gratificação de Natal)", "url": URL_L4090,
     "conferida_em": "2026-12-08",
     "sha256_do_html": "ac2fafb1abcb637f31beb97b4d1de416fcfff3fe5eadc1b402b99e7f226ca096"},
)
URL_CC = "https://www.planalto.gov.br/ccivil_03/leis/2002/l10406compilada.htm"
FONTES = FONTES + (
    {"norma": "Código Civil, art. 132, § 3º (texto compilado)", "url": URL_CC,
     "conferida_em": "2026-12-08",
     "sha256_do_html": "e46a5d9f38f5340b5229796453313866fc2ce6064a8499db9ec226188d4a5c54"},
)
URL_SCON_STJ = "https://scon.stj.jus.br/SCON/"
URL_SUMULA_17_TNU = "https://www2.cjf.jus.br/phpdoc/virtus/sumula.php?nsul=17"




TEMA_1030 = {
    "situacao": "confirmado",
    "referencia": "Tema repetitivo 1.030 do STJ: REsp 1.807.665/SC, Primeira Seção, rel. Min. "
                  "Sérgio Kukina, julgado em 28/10/2020, DJe de 26/11/2020; embargos de "
                  "declaração no REsp 1.807.665/SC, relator para o acórdão Min. "
                  "Og Fernandes, julgados em 12/05/2021, DJe de 01/07/2021 (RSTJ vol. 262, p. "
                  "123), acolhidos por contradição interna para incluir na tese as até doze "
                  "prestações vincendas; trânsito em julgado em 20/09/2021",
    "tese": "Ao autor que deseje litigar no âmbito de Juizado Especial Federal Cível, é lícito "
            "renunciar, de modo expresso e para fins de atribuição de valor à causa, ao montante "
            "que exceda os 60 (sessenta) salários mínimos previstos no art. 3º, caput, da Lei "
            "10.259/2001, aí incluídas, sendo o caso, até doze prestações vincendas, nos termos do "
            "art. 3º, § 2º, da referida lei, c/c o art. 292, §§ 1º e 2º, do CPC/2015.",
    "url": URL_TEMA_1030,
    "url_ementas": URL_SCON_STJ,
    "conferida_em": "2026-12-09",
    "alcance": "conferido em 09/12/2026 na base oficial do STJ: lidas as ementas do recurso "
               "especial e dos embargos de declaração e o dispositivo, e na ficha do tema o "
               "trânsito em julgado; o inteiro teor em PDF não foi aberto",
}

SUMULA_17_TNU = {
    "situacao": "confirmado",
    "referencia": "Súmula 17 da Turma Nacional de Uniformização dos Juizados Especiais Federais, "
                  "julgamento em 10/05/2004, DJ de 24/05/2004, p. 459",
    "enunciado": "Não há renúncia tácita no Juizado Especial Federal, para fins de competência.",
    "url": URL_SUMULA_17_TNU,
    "conferida_em": "2026-12-09",
    "alcance": "enunciado lido na página oficial do Conselho da Justiça Federal em 09/12/2026, "
               "sem marca de cancelamento",
}

LIMITES = (
    "Soma nominal: as vencidas não são corrigidas nem recebem juros aqui. Corrigidas, elas sobem; "
    "a correção, se o advogado a quiser no valor da causa, sai do motor de correção monetária da "
    "casa, com a ficha dele ligada.",
    "Não desconta o que o INSS já pagou no período (outro benefício inacumulável, parcelas de "
    "tutela): informe a renda já líquida desse desconto ou ajuste o resultado.",
    "Não confere a data de início, a renda nem a carência: são dados do advogado, lidos da carta "
    "de concessão, do CNIS ou do cálculo da renda.",
    "Não escolhe o juízo. Acima do teto, a renúncia expressa ao excedente ou a vara federal comum é "
    "escolha do advogado com o cliente; a renúncia não se presume (Súmula 17 da TNU) e tem de "
    "constar da inicial.",
)


class ValorCausaError(RuntimeError):
    def __init__(self, code: str, errors: list[str] | str):
        self.code = code
        self.errors = [errors] if isinstance(errors, str) else list(errors)
        super().__init__("; ".join(self.errors))



_DATA_RX = re.compile(r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$")
_MES_RX = re.compile(r"^([0-9]{4})-([0-9]{2})$")
_CHAVES = {"schema_version", "data_ajuizamento", "especie", "data_inicio_vencidas",
           "renda_mensal", "rendas", "abono_anual", "abono_nas_vincendas", "meses_vincendas",
           "prescricao", "acidentario", "data_fim_vencidas"}
CENTAVO = Decimal("0.01")


def _q(v: Decimal) -> Decimal:
    return v.quantize(CENTAVO, rounding=ROUND_HALF_UP)


def _reais(v: Decimal) -> str:
    return competencia._reais(v)


def _data_br(d: dt.date) -> str:
    return d.strftime("%d/%m/%Y")


def _ler_data(valor: Any, campo: str) -> dt.date:
    if not isinstance(valor, str) or not _DATA_RX.match(valor.strip()):
        raise ValorCausaError("pedido_invalido", f"{campo}: informe a data como AAAA-MM-DD")
    try:
        return dt.date.fromisoformat(valor.strip())
    except ValueError:
        raise ValorCausaError("pedido_invalido", f"{campo}: «{valor}» não é uma data válida")


def _ler_valor(valor: Any, campo: str) -> Decimal:
    try:
        v = competencia._decimal(valor, campo)
    except competencia.ErroCompetencia as exc:
        raise ValorCausaError("pedido_invalido", str(exc)) from None
    if v is None:
        raise ValorCausaError("pedido_invalido", f"{campo}: informe o valor em reais")
    return v


def _ler_bool(valor: Any, campo: str, padrao: bool | None) -> bool:
    if valor is None:
        if padrao is None:
            raise ValorCausaError("pedido_invalido", f"{campo}: informe true ou false")
        return padrao
    if not isinstance(valor, bool):
        raise ValorCausaError("pedido_invalido", f"{campo}: use true ou false, não «{valor}»")
    return valor


def _indice(ano: int, mes: int) -> int:
    return ano * 12 + (mes - 1)


def _mes(indice: int) -> tuple[int, int]:
    ano, m = divmod(indice, 12)
    return ano, m + 1


def _mes_txt(indice: int) -> str:
    ano, m = _mes(indice)
    return f"{m:02d}/{ano}"


def _normalizar(pedido: Any) -> dict[str, Any]:
    if not isinstance(pedido, dict):
        raise ValorCausaError("pedido_invalido", "o pedido é um objeto JSON")
    sobra = set(pedido) - _CHAVES
    if sobra:
        raise ValorCausaError("pedido_invalido", "campos desconhecidos: " + ", ".join(sorted(sobra)))
    p: dict[str, Any] = {}
    p["ajuizamento"] = _ler_data(pedido.get("data_ajuizamento"), "data_ajuizamento")
    p["inicio"] = _ler_data(pedido.get("data_inicio_vencidas"), "data_inicio_vencidas")
    especie = pedido.get("especie")
    if especie not in ESPECIES:
        raise ValorCausaError("pedido_invalido", f"especie: use {', '.join(ESPECIES)}")
    p["especie"] = especie
    p["abono"] = _ler_bool(pedido.get("abono_anual"), "abono_anual", None)
    p["abono_vincendas"] = _ler_bool(pedido.get("abono_nas_vincendas"), "abono_nas_vincendas",
                                     False)
    p["acidentario"] = _ler_bool(pedido.get("acidentario"), "acidentario", False)
    if p["abono_vincendas"] and not p["abono"]:
        raise ValorCausaError("pedido_invalido", "abono_nas_vincendas sem abono_anual: o abono só "
                                                 "entra nas vincendas se o benefício o tiver")
    fim = pedido.get("data_fim_vencidas")
    p["fim"] = None if fim is None else _ler_data(fim, "data_fim_vencidas")
    if p["fim"] is not None:
        if p["fim"] < p["inicio"]:
            raise ValorCausaError("pedido_invalido", "data_fim_vencidas: o fim do período é "
                                                     "anterior ao início das vencidas")
        if p["fim"] >= p["ajuizamento"]:
            raise ValorCausaError("pedido_invalido", "data_fim_vencidas: só para o período que "
                                                     "terminou antes do ajuizamento; se a "
                                                     "obrigação termina depois dele, use "
                                                     "meses_vincendas")
        if pedido.get("meses_vincendas") is not None:
            raise ValorCausaError("pedido_invalido", "meses_vincendas com data_fim_vencidas: o "
                                                     "período encerrado não tem vincendas")
        if p["abono_vincendas"]:
            raise ValorCausaError("pedido_invalido", "abono_nas_vincendas com data_fim_vencidas: "
                                                     "o período encerrado não tem vincendas")
        p["meses_vincendas"] = 0
    else:
        meses = pedido.get("meses_vincendas", PARCELAS_VINCENDAS)
        if (isinstance(meses, bool) or not isinstance(meses, int)
                or not 1 <= meses <= PARCELAS_VINCENDAS):
            raise ValorCausaError("pedido_invalido", "meses_vincendas: um inteiro de 1 a 12")
        p["meses_vincendas"] = meses
    prescricao = pedido.get("prescricao", "corre")
    if prescricao not in ("corre", "nao_corre"):
        raise ValorCausaError("pedido_invalido", "prescricao: use corre ou nao_corre")
    p["prescricao"] = prescricao == "corre"

    tem_unica, tem_lista = pedido.get("renda_mensal") is not None, pedido.get("rendas") is not None
    if tem_unica == tem_lista:
        raise ValorCausaError("pedido_invalido", "informe renda_mensal ou rendas, um dos dois")
    inicio_idx = _indice(p["inicio"].year, p["inicio"].month)
    if tem_unica:
        v = _ler_valor(pedido["renda_mensal"], "renda_mensal")
        rendas = [(inicio_idx, v)]
    else:
        lista = pedido["rendas"]
        if not isinstance(lista, list) or not lista:
            raise ValorCausaError("pedido_invalido", "rendas: uma lista não vazia de "
                                                     "{a_partir_de, valor}")
        rendas = []
        for i, item in enumerate(lista):
            if not isinstance(item, dict) or set(item) != {"a_partir_de", "valor"}:
                raise ValorCausaError("pedido_invalido", f"rendas[{i}]: use "
                                                         "{\"a_partir_de\": \"AAAA-MM\", \"valor\": ...}")
            m = _MES_RX.match(str(item["a_partir_de"]).strip())
            if not m or not 1 <= int(m.group(2)) <= 12:
                raise ValorCausaError("pedido_invalido", f"rendas[{i}].a_partir_de: use AAAA-MM")
            rendas.append((_indice(int(m.group(1)), int(m.group(2))),
                           _ler_valor(item["valor"], f"rendas[{i}].valor")))
        for (a, _), (b, _) in zip(rendas, rendas[1:]):
            if b <= a:
                raise ValorCausaError("renda_incoerente", "rendas: os meses de a_partir_de têm de "
                                                          "vir em ordem crescente, sem repetir")
        if rendas[0][0] > inicio_idx:
            raise ValorCausaError("renda_incoerente",
                                  f"rendas: a primeira começa em {_mes_txt(rendas[0][0])}, depois "
                                  f"do mês do início ({_mes_txt(inicio_idx)}); informe a renda "
                                  "desde o início")
    for idx, v in rendas:
        if v <= 0:
            rotulo = "a diferença mensal" if especie == "revisao" else "a renda mensal"
            raise ValorCausaError("renda_incoerente", f"{rotulo} de {_mes_txt(idx)} tem de ser "
                                                      "maior que zero")
    p["rendas"] = rendas
    if p["inicio"] > p["ajuizamento"]:
        raise ValorCausaError("inicio_posterior_ao_ajuizamento",
                              f"o início das vencidas ({_data_br(p['inicio'])}) é posterior ao "
                              f"ajuizamento ({_data_br(p['ajuizamento'])})")


    if p["fim"] is not None:
        ultimo, onde = _indice(p["fim"].year, p["fim"].month), "do fim do período"
    else:
        ultimo, onde = _indice(p["ajuizamento"].year, p["ajuizamento"].month), "do ajuizamento"
    for idx, _ in rendas:
        if idx > ultimo:
            raise ValorCausaError("renda_incoerente",
                                  f"rendas: a de {_mes_txt(idx)} começa depois do mês {onde} "
                                  f"({_mes_txt(ultimo)}) e não entraria na conta; as vincendas "
                                  "usam a renda do mês do ajuizamento")
    return p


def renda_em(rendas: list[tuple[int, Decimal]], indice: int) -> Decimal:
    atual = rendas[0][1]
    for idx, v in rendas:
        if idx <= indice:
            atual = v
    return atual


def fim_do_prazo(vencimento: dt.date) -> dt.date:
    'Último dia do prazo de cinco anos contado do vencimento: o de igual número no ano final'

    try:
        return vencimento.replace(year=vencimento.year + ANOS_PRESCRICAO)
    except ValueError:
        return dt.date(vencimento.year + ANOS_PRESCRICAO, 3, 1)


def prescrita(vencimento: dt.date, ajuizamento: dt.date) -> bool:
    """A parcela prescreveu se o prazo dela terminou antes do dia do ajuizamento."""
    return fim_do_prazo(vencimento) < ajuizamento


def marco_prescricao(ajuizamento: dt.date) -> dt.date:
    'O vencimento mais antigo que não prescreveu: cinco anos antes do ajuizamento; sem o dia'


    try:
        marco = ajuizamento.replace(year=ajuizamento.year - ANOS_PRESCRICAO)
    except ValueError:
        marco = dt.date(ajuizamento.year - ANOS_PRESCRICAO, 3, 1)
    vespera = marco - dt.timedelta(days=1)
    if not prescrita(vespera, ajuizamento):
        marco = vespera
    return marco



def _tabela(tabela: Any) -> list[dict]:
    if tabela is None:
        return [dict(x) for x in competencia.TABELA_SALARIO_MINIMO]
    try:
        return competencia._validar_tabela(tabela)
    except competencia.ErroCompetencia as exc:
        raise ValorCausaError("tabela_invalida", str(exc)) from None


def salario_minimo_em(data: dt.date, tabela: Any = None) -> dict | None:
    iso = data.isoformat()
    for linha in _tabela(tabela):
        if linha["inicio"] <= iso <= linha["fim"]:
            return linha
    return None



def calcular(pedido: Any, *, hoje: dt.date | None = None, experimental_authorized: bool = False,
             registro_capacidades: Any = None, tabela_salario_minimo: Any = None) -> dict:
    'Memória do valor da causa; desabilitado por padrão.'



    if experimental_authorized is not True:
        raise ValorCausaError("capacidade_desabilitada",
                              "O valor da causa previdenciário é experimental e exige autorização "
                              "explícita nesta execução.")
    hoje = hoje or dt.date.today()
    try:
        ficha_capacidade.exigir(CAPACIDADE, hoje=hoje, registro=registro_capacidades)
    except ficha_capacidade.FichaRecusada as exc:
        raise ValorCausaError(exc.codigo, exc.mensagem) from None
    p = _normalizar(pedido)
    aj, ini = p["ajuizamento"], p["inicio"]
    sm = salario_minimo_em(aj, tabela_salario_minimo)
    if sm is None:
        raise ValorCausaError(
            "tabela_sm_fora_vigencia",
            f"A tabela de salário mínimo não cobre {_data_br(aj)}, data do ajuizamento. Atualize a "
            f"tabela (--salario-minimo-tabela) com a norma oficial do período; o teto do juizado "
            f"não se estima.")
    valor_sm = Decimal(sm["valor"])
    teto = valor_sm * TETO_JEF_SALARIOS_MINIMOS

    aj_idx = _indice(aj.year, aj.month)
    ini_idx = _indice(ini.year, ini.month)
    fim = p["fim"]
    fim_idx = _indice(fim.year, fim.month) if fim is not None else None
    ultimo_idx = fim_idx if fim is not None else aj_idx - 1
    corre = p["prescricao"]
    marco = marco_prescricao(aj) if corre else None

    def dias_no_mes(idx: int) -> tuple[int, int]:
        """Dias com benefício no mês e dias do mês (início e fim do período proporcionais)."""
        ano, mes = _mes(idx)
        dias_mes = calendar.monthrange(ano, mes)[1]
        if idx < ini_idx or idx > ultimo_idx:
            return 0, dias_mes
        primeiro = ini.day if idx == ini_idx else 1
        ultimo = fim.day if fim is not None and idx == fim_idx else dias_mes
        return ultimo - primeiro + 1, dias_mes

    parcelas = []
    for idx in range(ini_idx, ultimo_idx + 1):
        ano, mes = _mes(idx)
        dias, dias_mes = dias_no_mes(idx)
        renda = renda_em(p["rendas"], idx)
        valor = _q(renda * dias / dias_mes)
        vencimento = dt.date(ano, mes, dias_mes)
        parcelas.append({"competencia": f"{ano:04d}-{mes:02d}", "renda": str(renda),
                         "dias": dias, "dias_do_mes": dias_mes, "valor": str(valor),
                         "prescrita": corre and prescrita(vencimento, aj)})

    abonos = []
    if p["abono"]:
        for ano in range(ini.year, aj.year):
            meses = sum(1 for mes in range(1, 13)
                        if dias_no_mes(_indice(ano, mes))[0] >= DIAS_MES_INTEIRO_ABONO)
            if meses == 0:
                continue
            base = renda_em(p["rendas"], min(_indice(ano, 12), ultimo_idx))
            valor = _q(base * meses / 12)
            abonos.append({"ano": ano, "meses": meses, "renda_de_dezembro": str(base),
                           "valor": str(valor),
                           "prescrito": corre and prescrita(dt.date(ano, 12, 31), aj)})

    n_vinc = p["meses_vincendas"]
    renda_atual = renda_em(p["rendas"], aj_idx) if n_vinc else Decimal("0.00")
    vincendas_parcelas = _q(renda_atual * n_vinc)
    abono_vinc = _q(renda_atual * n_vinc / 12) if p["abono_vincendas"] else Decimal("0.00")
    vincendas = vincendas_parcelas + abono_vinc

    venc_validas = sum((Decimal(x["valor"]) for x in parcelas if not x["prescrita"]), Decimal("0"))
    venc_prescritas = sum((Decimal(x["valor"]) for x in parcelas if x["prescrita"]), Decimal("0"))
    ab_validos = sum((Decimal(x["valor"]) for x in abonos if not x["prescrito"]), Decimal("0"))
    ab_prescritos = sum((Decimal(x["valor"]) for x in abonos if x["prescrito"]), Decimal("0"))
    total = venc_validas + ab_validos + vincendas
    cabe = total <= teto


    soma_vinc = vincendas_parcelas
    soma_vinc_cabe = (soma_vinc <= teto) if n_vinc else None
    excesso = total - teto if not cabe else Decimal("0.00")
    tema = ("STJ, Tema repetitivo 1.030, REsp 1.807.665/SC, com a tese ajustada nos embargos de "
            "declaração julgados em 12/05/2021, DJe de 01/07/2021, que admite a renúncia expressa "
            "ao que exceder sessenta salários mínimos, aí incluídas, sendo o caso, até doze "
            "prestações vincendas; e a renúncia tem de ser expressa, porque "
            "não há renúncia tácita no Juizado Especial Federal para fins de competência, "
            "Súmula 17 da TNU")

    avisos = []
    if p["acidentario"]:
        avisos.append("Benefício acidentário: a causa é da Justiça Estadual, não da Federal (CF, "
                      "art. 109, I, parte final), e o teto do Juizado Especial Federal não se "
                      "aplica. A conta acima serve só para o valor da causa.")
    elif cabe:
        margem = teto - total
        avisos.append(f"O total cabe no teto do Juizado Especial Federal, com margem de "
                      f"{_reais(margem)}. A soma é nominal: corrigidas, as vencidas sobem e podem "
                      f"consumir essa margem.")
    elif soma_vinc_cabe is False:
        avisos.append(f"O total passa do teto do Juizado Especial Federal em {_reais(excesso)}, "
                      f"e só as {n_vinc} parcelas vincendas ({_reais(soma_vinc)}) já passam dele. "
                      f"Para a competência do juizado, a soma de doze parcelas vincendas não pode "
                      f"exceder o teto (Lei 10.259/2001, art. 3º, § 2º), e por isso a causa fica "
                      f"fora da competência do juizado: a via que sobra é a "
                      f"vara federal comum. Propor no juizado com renúncia ao excedente esbarra "
                      f"nesse parágrafo e depende de leitura do advogado sobre ele ({tema}).")
    else:
        avisos.append(f"O total passa do teto do Juizado Especial Federal em {_reais(excesso)}. "
                      f"Há duas saídas, e a escolha é do advogado com o cliente: renunciar, de "
                      f"modo expresso, ao que exceder sessenta salários mínimos, para litigar no "
                      f"juizado ({tema}); ou propor na vara federal comum, sem renúncia.")
    if not p["acidentario"]:
        avisos.append("A competência não depende só do valor: confira o domicílio do autor e a "
                      "subseção; onde houver vara do juizado instalada, a competência dele é "
                      "absoluta (Lei 10.259/2001, art. 3º, § 3º); se a comarca do domicílio do "
                      "segurado fica a mais de 70 km de município sede de vara federal, veja a "
                      "competência delegada (CF, art. 109, § 3º; Lei 5.010/1966, art. 15, III, "
                      "na redação da Lei 13.876/2019). Os valores que servem a essa análise de "
                      "competência estão indicados abaixo.")
    if p["especie"] == "revisao":
        avisos.append("Revisão: a renda usada é a diferença mensal pedida, não o benefício "
                      "inteiro. Confira também o prazo decadencial do art. 103, caput, da Lei "
                      "8.213/1991.")
    if not p["prescricao"]:
        avisos.append("Sem recorte de prescrição, por declaração do advogado: ela não corre "
                      "contra menores, incapazes e ausentes (Lei 8.213/1991, art. 103, parágrafo "
                      "único). Confira a condição do autor em cada período.")
    if fim is not None:
        avisos.append(f"Período encerrado em {_data_br(fim)}, por declaração do advogado: o "
                      f"benefício (ou a diferença) não é devido depois dessa data, então não há "
                      f"parcelas vincendas, só as vencidas (CPC, art. 292, § 1º). A verificação "
                      f"de competência recebe só o valor da causa.")
    elif n_vinc != PARCELAS_VINCENDAS:
        avisos.append(f"Vincendas: {n_vinc} parcelas, porque o advogado declarou obrigação por "
                      f"tempo inferior a um ano (CPC, art. 292, § 2º, parte final). A "
                      f"verificação de competência recebe só o valor da causa, sem a parcela "
                      f"mensal: com ela, compararia doze parcelas, que esta obrigação não tem.")

    prescritas = [x["competencia"] for x in parcelas if x["prescrita"]]
    return {
        "schema_version": VERSAO_MEMORIA,
        "motor": VERSAO_MOTOR,
        "capacidade": CAPACIDADE,
        "entrada": {
            "data_ajuizamento": aj.isoformat(),
            "especie": p["especie"],
            "data_inicio_vencidas": ini.isoformat(),
            "data_fim_vencidas": fim.isoformat() if fim is not None else None,
            "rendas": [{"a_partir_de": "{:04d}-{:02d}".format(*_mes(i)), "valor": str(v)}
                       for i, v in p["rendas"]],
            "renda_e_diferenca": p["especie"] == "revisao",
            "abono_anual": p["abono"],
            "abono_nas_vincendas": p["abono_vincendas"],
            "meses_vincendas": n_vinc,
            "prescricao": "corre" if p["prescricao"] else "nao_corre",
            "acidentario": p["acidentario"],
        },
        "vencidas": {
            "parcelas": parcelas,
            "quantidade_contada": sum(1 for x in parcelas if not x["prescrita"]),
            "quantidade_prescrita": len(prescritas),
            "competencias_prescritas": prescritas,
            "marco_prescricao": marco.isoformat() if marco else None,
            "valor_parcelas": str(_q(venc_validas)),
            "valor_prescrito": str(_q(venc_prescritas)),
            "abonos": abonos,
            "quantidade_abonos": sum(1 for x in abonos if not x["prescrito"]),
            "valor_abonos": str(_q(ab_validos)),
            "valor_abonos_prescritos": str(_q(ab_prescritos)),
            "valor": str(_q(venc_validas + ab_validos)),
        },
        "vincendas": {
            "quantidade": n_vinc,
            "renda_mensal": str(renda_atual),
            "valor_parcelas": str(vincendas_parcelas),
            "abono": str(abono_vinc),
            "valor": str(vincendas),
        },
        "valor_causa": str(_q(total)),
        "jef": {
            "salario_minimo": {"valor": str(valor_sm), "norma": sm.get("norma"),
                               "fonte_url": sm.get("fonte_url"), "data": aj.isoformat()},
            "teto": str(_q(teto)),
            "cabe": None if p["acidentario"] else cabe,
            "excesso": str(_q(excesso)),
            "vincendas_comparadas": n_vinc,
            "soma_vincendas": str(soma_vinc),
            "soma_vincendas_cabe": soma_vinc_cabe,
            "regra": "até sessenta salários mínimos na data do ajuizamento: o total igual ao "
                     "teto cabe (Lei 10.259/2001, art. 3º, caput); a soma das parcelas "
                     "vincendas também não passa do teto (§ 2º)",
        },



        "para_a_competencia": {"valor_causa": str(_q(total)),
                               "parcela_vincenda_mensal": (str(renda_atual)
                                                           if n_vinc == PARCELAS_VINCENDAS
                                                           else None),
                               "data_referencia": aj.isoformat()},
        "avisos": avisos,
        "convencoes": [
            "Cada parcela mensal vence no último dia do mês a que se refere; o pagamento real cai "
            "no mês seguinte, e o recorte da prescrição por esta convenção pode deixar fora até "
            "uma parcela a mais.",
            "Vencidas do mês do início até o mês anterior ao do ajuizamento (ou até o fim do "
            "período, se o advogado declarou que ele terminou antes); o mês do início e o do fim "
            "entram pelos dias corridos sobre os dias do mês; a parcela do mês do ajuizamento é a "
            "primeira vincenda.",
            "Prescrição: prescreve a parcela cujo prazo de cinco anos, contado do vencimento, "
            "terminou antes do dia do ajuizamento; sem o dia correspondente no ano final (29 de "
            "fevereiro), o prazo termina no dia imediato (Código Civil, art. 132, § 3º).",
            "Abono anual: 1/12 da renda de dezembro (ou do último mês, no período encerrado) por "
            "mês com benefício no ano, contando inteiro o mês com 15 dias ou mais; ano sem nenhum "
            "mês assim não tem abono; o de cada ano vence em 31 de dezembro, e o do ano do "
            "ajuizamento ainda não venceu.",
            "Vincendas: doze vezes a renda do mês do ajuizamento (menos, se o advogado declarou "
            "obrigação mais curta; nenhuma, no período encerrado); o abono só entra nelas por "
            "decisão do advogado.",
            "Cada parcela e cada abono arredondados ao centavo, meio centavo para cima; soma "
            "nominal, sem correção nem juros.",
        ],
        "limites": list(LIMITES),
        "fontes": [dict(f) for f in FONTES],
        "precedente": dict(TEMA_1030),
        "sumula_tnu": dict(SUMULA_17_TNU),
    }



_ESPECIE_BR = {"concessao": "concessão", "restabelecimento": "restabelecimento",
               "revisao": "revisão"}


def memoria_legivel(m: dict) -> str:
    e, v, vi, j = m["entrada"], m["vencidas"], m["vincendas"], m["jef"]
    rotulo = "diferença mensal" if e["renda_e_diferenca"] else "renda mensal"
    linhas = [
        f"Valor da causa: ação previdenciária de {_ESPECIE_BR[e['especie']]}",
        f"Ajuizamento em {_data_br(dt.date.fromisoformat(e['data_ajuizamento']))}; vencidas a "
        f"partir de {_data_br(dt.date.fromisoformat(e['data_inicio_vencidas']))}"
        + (f", até {_data_br(dt.date.fromisoformat(e['data_fim_vencidas']))} (período "
           f"encerrado, por declaração do advogado)" if e.get("data_fim_vencidas") else "")
        + ".",
        f"{rotulo.capitalize()}: " + "; ".join(
            f"{_reais(Decimal(r['valor']))} desde {r['a_partir_de'][5:]}/{r['a_partir_de'][:4]}"
            for r in e["rendas"]) + ".",
        "",
        f"Vencidas: {v['quantidade_contada']} parcelas contadas, {_reais(Decimal(v['valor_parcelas']))}.",
    ]
    if v["marco_prescricao"]:
        marco = _data_br(dt.date.fromisoformat(v["marco_prescricao"]))
        if v["quantidade_prescrita"]:
            linhas.append(f"  Prescritas (vencidas antes de {marco}): {v['quantidade_prescrita']} "
                          f"parcelas, {_reais(Decimal(v['valor_prescrito']))}, fora da conta.")
        else:
            linhas.append(f"  Nenhuma parcela prescrita (marco em {marco}).")
    else:
        linhas.append("  Sem recorte de prescrição, por declaração do advogado.")
    if e["abono_anual"]:
        for a in v["abonos"]:
            situacao = "prescrito, fora da conta" if a["prescrito"] else "contado"
            linhas.append(f"  Abono anual de {a['ano']}: {a['meses']}/12 de "
                          f"{_reais(Decimal(a['renda_de_dezembro']))}, "
                          f"{_reais(Decimal(a['valor']))} ({situacao}).")
        if not v["abonos"]:
            linhas.append("  Nenhum abono anual vencido até o ajuizamento.")
    else:
        linhas.append("  Sem abono anual: o advogado declarou que o benefício não o tem.")
    linhas.append(f"  Total das vencidas: {_reais(Decimal(v['valor']))}.")
    if vi["quantidade"]:
        linhas.append(f"Vincendas: {vi['quantidade']} parcelas de "
                      f"{_reais(Decimal(vi['renda_mensal']))}, "
                      f"{_reais(Decimal(vi['valor_parcelas']))}"
                      + (f", mais o abono de {_reais(Decimal(vi['abono']))}"
                         if Decimal(vi["abono"]) else "") + ".")
    else:
        linhas.append("Vincendas: nenhuma (período encerrado antes do ajuizamento).")
    linhas.append(f"Valor da causa: {_reais(Decimal(m['valor_causa']))}.")
    linhas.append("")
    sm = j["salario_minimo"]
    linhas.append(f"Teto do Juizado Especial Federal: 60 salários mínimos de "
                  f"{_reais(Decimal(sm['valor']))} ({sm['norma']}) = {_reais(Decimal(j['teto']))}.")
    if j["cabe"] is None:
        linhas.append("Comparação com o teto: não se aplica (benefício acidentário).")
    elif j["cabe"]:
        linhas.append("Comparação com o teto: cabe.")
    else:
        linhas.append(f"Comparação com o teto: não cabe; excede em {_reais(Decimal(j['excesso']))}.")
    linhas.append("")
    linhas.extend("- " + a for a in m["avisos"])
    linhas.append("")
    pc = m["para_a_competencia"]
    referencia = _data_br(dt.date.fromisoformat(pc["data_referencia"]))
    if pc["parcela_vincenda_mensal"] is not None:
        linhas.append(f"Para a verificação de competência: valor da causa "
                      f"{_reais(Decimal(pc['valor_causa']))}, parcela vincenda mensal "
                      f"{_reais(Decimal(pc['parcela_vincenda_mensal']))}, data de referência "
                      f"{referencia}.")
    else:
        linhas.append(f"Para a verificação de competência: valor da causa "
                      f"{_reais(Decimal(pc['valor_causa']))} e data de referência {referencia}, "
                      f"sem a parcela mensal (não há doze vincendas).")
    linhas.extend(["Convenções:"] + ["  " + x for x in m["convencoes"]])
    linhas.extend(["Limites:"] + ["  " + x for x in m["limites"]])
    linhas.append("Texto legal conferido no Planalto em 08/12/2026. Tema repetitivo 1.030 do STJ "
                  "conferido em 09/12/2026 na base oficial do STJ, pelas ementas do recurso e dos "
                  "embargos de declaração e pelo dispositivo; o inteiro teor em PDF não foi "
                  "aberto. Súmula 17 da TNU conferida na página oficial do Conselho da Justiça "
                  "Federal em 09/12/2026.")
    return "\n".join(linhas)



class _Parser(argparse.ArgumentParser):
    def error(self, message):
        raise ValorCausaError("pedido_invalido", message)


def _ler_json(caminho: str, codigo: str, o_que: str):
    try:
        with open(caminho, encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, ValueError) as exc:
        raise ValorCausaError(codigo, f"{o_que} ilegível ({caminho}): {exc}") from None


def main(argv: list[str] | None = None) -> int:
    parser = _Parser(description="Valor da causa na ação previdenciária e o teto do JEF")
    parser.add_argument("--pedido", required=True, help="arquivo JSON do pedido")
    parser.add_argument("--salario-minimo-tabela", help="lista [{valor, inicio, fim, norma, "
                                                        "fonte_url}] que substitui a tabela")
    parser.add_argument("--json", action="store_true", help="saída em JSON")
    como_json = "--json" in (argv if argv is not None else sys.argv[1:])
    try:
        a = parser.parse_args(argv)
        pedido = _ler_json(a.pedido, "pedido_invalido", "o pedido")
        tabela = (_ler_json(a.salario_minimo_tabela, "tabela_invalida", "a tabela")
                  if a.salario_minimo_tabela else None)
        autorizado = os.environ.get(CHAVE) == "1"
        memoria = calcular(pedido, experimental_authorized=autorizado,
                           tabela_salario_minimo=tabela)
    except ValorCausaError as exc:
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
    sys.exit(main())
