#!/usr/bin/env python3
# -*- coding: utf-8 -*-
'Cabimento no Juizado Especial Cível estadual e no Juizado Especial da Fazenda Pública.'




















































from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import sys
from decimal import Decimal
from typing import Any

try:
    import ficha_capacidade
    import competencia
except ImportError:
    from . import ficha_capacidade, competencia

CAPACIDADE = "juizado_especial_estadual"
CHAVE = "DSR_JUIZADO_ESPECIAL_EXPERIMENTAL"
VERSAO_MEMORIA = "dsr.juizado_especial_estadual.memoria.v1"
CODIGOS = (
    "capacidade_desabilitada", "pedido_invalido", "campo_incompativel", "exclusoes_incoerentes",
    "valor_incoerente", "tabela_invalida", "tabela_sm_fora_vigencia",
) + ficha_capacidade.CODIGOS



TETO_CIVEL_SALARIOS_MINIMOS = 40
ADVOGADO_FACULTATIVO_ATE_SM = 20
TETO_FAZENDA_SALARIOS_MINIMOS = 60
PARCELAS_VINCENDAS_FAZENDA = 12

URL_L9099 = "https://www.planalto.gov.br/ccivil_03/leis/l9099.htm"
URL_L12153 = "https://www.planalto.gov.br/ccivil_03/_ato2007-2010/2009/lei/l12153.htm"
URL_CPC = "https://www.planalto.gov.br/ccivil_03/_ato2015-2018/2015/lei/l13105compilada.htm"


FONTES = (
    {"norma": "Lei 9.099/1995, art. 3º (caput, I a IV e §§ 1º a 3º), art. 8º (caput e § 1º, I a "
              "IV, na redação da Lei 12.126/2009 e da LC 147/2014) e art. 9º, caput e § 1º",
     "url": URL_L9099, "conferida_em": "2026-12-09",
     "sha256_do_html": "b8b7d6a274eab9e316686fcb1a93b34cde7ddec0a9396975b9a7b1c23eda1f59"},
    {"norma": "Lei 12.153/2009, art. 2º (caput e §§ 1º, 2º e 4º), art. 5º e art. 27",
     "url": URL_L12153, "conferida_em": "2026-12-09",
     "sha256_do_html": "2ee6c547848b7d8e325e3659966cdc98aa16f937dca2e802234d5f7e3ea3c9e6"},
    {"norma": "CPC, art. 1.063 (redação da Lei 14.976/2024): o juizado cível continua competente "
              "para as causas do art. 275, II, do CPC de 1973", "url": URL_CPC,
     "conferida_em": "2026-12-09",
     "sha256_do_html": "2f62d427e7e43b30da296a77a2c495b59ac5415862682ee88386d5dc95a9c895"},
)

JUIZADOS = ("civel", "fazenda_publica")
HIPOTESES = ("valor", "art275_ii", "despejo_uso_proprio", "possessoria_imovel",
             "execucao_titulo_extrajudicial")
POLOS = ("ativo", "passivo")
QUALIDADES = (
    "pessoa_fisica_capaz", "pessoa_fisica_incapaz", "preso", "cessionario_de_pj", "mei",
    "microempresa", "epp", "oscip", "sociedade_credito_microempreendedor", "pj_privada",
    "sociedade_economia_mista", "massa_falida", "insolvente_civil", "uniao", "autarquia_federal",
    "fundacao_publica_federal", "empresa_publica_uniao", "estado", "distrito_federal",
    "territorio", "municipio", "autarquia_estadual_municipal",
    "fundacao_publica_estadual_municipal", "empresa_publica_estadual_municipal",
)
NENHUMA = "nenhuma"
EXCLUSOES_CIVEL = {
    "alimentar": "causa de natureza alimentar",
    "falimentar": "causa de natureza falimentar",
    "fiscal": "causa de natureza fiscal",
    "interesse_fazenda_publica": "causa de interesse da Fazenda Pública",
    "acidente_trabalho": "causa relativa a acidente de trabalho",
    "residuos": "causa relativa a resíduos",
    "estado_capacidade_pessoas": "causa relativa ao estado e à capacidade das pessoas, ainda que "
                                 "de cunho patrimonial",
}
EXCLUSOES_FAZENDA = {
    "mandado_seguranca": "mandado de segurança",
    "desapropriacao": "desapropriação",
    "divisao_demarcacao": "divisão e demarcação",
    "acao_popular": "ação popular",
    "improbidade": "ação por improbidade administrativa",
    "execucao_fiscal": "execução fiscal",
    "difusos_coletivos": "demanda sobre direitos ou interesses difusos e coletivos",
    "imovel_ente_publico": "causa sobre bens imóveis dos Estados, do Distrito Federal, dos "
                           "Territórios e dos Municípios, ou de autarquias e fundações públicas a "
                           "eles vinculadas",
    "demissao_servidor_sancao_militar": "impugnação da pena de demissão de servidor público civil "
                                        "ou de sanção disciplinar a militar",
}



_CIVEL_VEDADAS = {
    "pessoa_fisica_incapaz": "o incapaz", "preso": "o preso", "massa_falida": "a massa falida",
    "insolvente_civil": "o insolvente civil", "empresa_publica_uniao": "empresa pública da União",
    "uniao": "pessoa jurídica de direito público", "autarquia_federal":
    "pessoa jurídica de direito público", "estado": "pessoa jurídica de direito público",
    "distrito_federal": "pessoa jurídica de direito público",
    "territorio": "pessoa jurídica de direito público",
    "municipio": "pessoa jurídica de direito público",
    "autarquia_estadual_municipal": "pessoa jurídica de direito público",
}
_CIVEL_FUNDACAO = ("fundacao_publica_federal", "fundacao_publica_estadual_municipal")

_CIVEL_AUTORES = {
    "pessoa_fisica_capaz": "art. 8º, § 1º, I", "mei": "art. 8º, § 1º, II",
    "microempresa": "art. 8º, § 1º, II", "epp": "art. 8º, § 1º, II",
    "oscip": "art. 8º, § 1º, III", "sociedade_credito_microempreendedor": "art. 8º, § 1º, IV",
}

_FAZENDA_AUTORES = {"pessoa_fisica_capaz": "art. 5º, I", "microempresa": "art. 5º, I",
                    "epp": "art. 5º, I"}


_FAZENDA_VEDACAO_SUBSIDIARIA = {
    "pessoa_fisica_incapaz": ("do incapaz", "art. 8º, caput"),
    "preso": ("do preso", "art. 8º, caput"),
    "insolvente_civil": ("do insolvente civil", "art. 8º, caput"),
    "cessionario_de_pj": ("do cessionário de direito de pessoa jurídica", "art. 8º, § 1º, I"),
}
_FAZENDA_REUS = ("estado", "distrito_federal", "territorio", "municipio",
                 "autarquia_estadual_municipal", "fundacao_publica_estadual_municipal",
                 "empresa_publica_estadual_municipal")
_FEDERAIS = ("uniao", "autarquia_federal", "fundacao_publica_federal", "empresa_publica_uniao")

CONVENCOES = (
    "Igual ao teto cabe: a Lei 9.099 diz \"não exceda\" e \"até\", e a Lei 12.153 diz \"até o "
    "valor\"; um centavo acima não cabe.",
    "Salário mínimo da data do ajuizamento: a lei não diz qual data usar; é interpretação. A "
    "verificação de competência da casa usa a data de referência informada a ela ou, sem ela, a "
    "de hoje: as duas podem divergir.",
    "Assistência por advogado (Lei 9.099, art. 9º): medida pelo valor da causa.",
)
LIMITES = (
    "Não escolhe entre a renúncia ao excedente e a justiça comum: é escolha do advogado com o "
    "cliente.",
    "Não confere se há juizado instalado no foro nem a lei estadual de organização judiciária.",
    "Não lê a matéria da causa: as exclusões são declaradas pelo advogado.",
    "Não calcula o valor da causa: ele vem do pedido (CPC, art. 292).",
)


class JuizadoError(RuntimeError):
    def __init__(self, code: str, errors: list[str] | str):
        self.code = code
        self.errors = [errors] if isinstance(errors, str) else list(errors)
        super().__init__("; ".join(self.errors))


_DATA_RX = re.compile(r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$")
_CHAVES = {"schema_version", "juizado", "data_ajuizamento", "valor_causa", "hipotese",
           "valor_imovel", "parcela_vincenda_mensal", "valor_vencidas", "partes", "exclusoes"}



_DIGITOS_INTEIROS_MAX = 15


def _reais(v: Decimal) -> str:
    return competencia._reais(v)


def _data_br(d: dt.date) -> str:
    return d.strftime("%d/%m/%Y")


def _ler_data(valor: Any, campo: str) -> dt.date:
    if not isinstance(valor, str) or not _DATA_RX.match(valor.strip()):
        raise JuizadoError("pedido_invalido", f"{campo}: informe a data como AAAA-MM-DD")
    try:
        return dt.date.fromisoformat(valor.strip())
    except ValueError:
        raise JuizadoError("pedido_invalido", f"{campo}: «{valor}» não é uma data válida")


def _centavos(valor: Decimal) -> str:
    'Valor com os centavos sempre escritos ("0.00", "50000.00"); um valor informado com mais'

    if valor.as_tuple().exponent >= -2:
        return str(valor.quantize(Decimal("0.01")))
    return str(valor)


def _ler_valor(valor: Any, campo: str, *, zero: bool = False) -> Decimal:
    try:
        v = competencia._decimal(valor, campo)
    except competencia.ErroCompetencia as exc:
        raise JuizadoError("pedido_invalido", str(exc)) from None
    if v is None:
        raise JuizadoError("pedido_invalido", f"{campo}: informe o valor em reais")
    if v.adjusted() >= _DIGITOS_INTEIROS_MAX:
        raise JuizadoError("valor_incoerente",
                           f"{campo}: valor fora de escala (mais de {_DIGITOS_INTEIROS_MAX} "
                           f"dígitos antes dos centavos)")
    if v < 0 or (v == 0 and not zero):
        raise JuizadoError("valor_incoerente", f"{campo}: {_reais(v)} não é um valor de causa")
    return v


def _normalizar(pedido: Any) -> dict[str, Any]:
    if not isinstance(pedido, dict):
        raise JuizadoError("pedido_invalido", "o pedido é um objeto JSON")
    sobra = set(pedido) - _CHAVES
    if sobra:
        raise JuizadoError("pedido_invalido", "campos desconhecidos: " + ", ".join(sorted(sobra)))
    juizado = pedido.get("juizado")
    if juizado not in JUIZADOS:
        raise JuizadoError("pedido_invalido", f"juizado: use {' ou '.join(JUIZADOS)}")
    p: dict[str, Any] = {"juizado": juizado,
                         "ajuizamento": _ler_data(pedido.get("data_ajuizamento"),
                                                  "data_ajuizamento"),
                         "valor_causa": _ler_valor(pedido.get("valor_causa"), "valor_causa")}
    civel = juizado == "civel"
    if civel:
        for campo in ("parcela_vincenda_mensal", "valor_vencidas"):
            if pedido.get(campo) is not None:
                raise JuizadoError("campo_incompativel",
                                   f"{campo} é da Lei 12.153/2009 (art. 2º, § 2º); no juizado cível "
                                   f"o valor da causa já soma vencidas e vincendas (CPC, art. 292)")
        hip = pedido.get("hipotese")
        if hip is None:
            hip = "valor"
        if hip not in HIPOTESES:
            raise JuizadoError("pedido_invalido", f"hipotese: use uma de {', '.join(HIPOTESES)}")
        p["hipotese"] = hip
        if hip == "possessoria_imovel":
            p["valor_imovel"] = _ler_valor(pedido.get("valor_imovel"), "valor_imovel")
        elif pedido.get("valor_imovel") is not None:
            raise JuizadoError("campo_incompativel",
                               "valor_imovel só se usa na possessória de imóvel (art. 3º, IV)")
    else:
        for campo in ("hipotese", "valor_imovel"):
            if pedido.get(campo) is not None:
                raise JuizadoError("campo_incompativel",
                                   f"{campo} é da Lei 9.099/1995 (art. 3º); não se usa no juizado "
                                   f"da Fazenda Pública")
        p["hipotese"] = None
        parcela = pedido.get("parcela_vincenda_mensal")
        vencidas = pedido.get("valor_vencidas")
        if parcela is None and vencidas is not None:
            raise JuizadoError("campo_incompativel",
                               "valor_vencidas só se usa com parcela_vincenda_mensal (art. 2º, § 2º)")
        if parcela is not None:
            if vencidas is None:
                raise JuizadoError("pedido_invalido",
                                   "com parcela_vincenda_mensal, informe valor_vencidas (\"0.00\" "
                                   "se não houver): a soma do art. 2º, § 2º, inclui as vencidas")
            p["parcela"] = _ler_valor(parcela, "parcela_vincenda_mensal")
            p["vencidas"] = _ler_valor(vencidas, "valor_vencidas", zero=True)
            soma = p["parcela"] * PARCELAS_VINCENDAS_FAZENDA + p["vencidas"]
            if p["valor_causa"] < soma:
                raise JuizadoError(
                    "valor_incoerente",
                    f"valor_causa ({_reais(p['valor_causa'])}) é menor que doze vincendas e as "
                    f"vencidas ({_reais(soma)}), que ele soma (CPC, art. 292, §§ 1º e 2º)")
    partes = pedido.get("partes")
    if not isinstance(partes, list) or not partes:
        raise JuizadoError("pedido_invalido", "partes: informe ao menos o autor e o réu")
    p["partes"] = []
    for parte in partes:
        if not isinstance(parte, dict) or set(parte) - {"polo", "nome", "qualidade"}:
            raise JuizadoError("pedido_invalido", "cada parte é {polo, nome, qualidade}")
        nome = parte.get("nome")
        if not isinstance(nome, str) or not nome.strip():
            raise JuizadoError("pedido_invalido", "parte sem nome")
        if parte.get("polo") not in POLOS:
            raise JuizadoError("pedido_invalido", f"«{nome}»: polo é ativo ou passivo")
        if parte.get("qualidade") not in QUALIDADES:
            raise JuizadoError("pedido_invalido",
                               f"«{nome}»: qualidade «{parte.get('qualidade')}» fora da lista")
        p["partes"].append({"polo": parte["polo"], "nome": nome.strip(),
                            "qualidade": parte["qualidade"]})
    polos = {x["polo"] for x in p["partes"]}
    if polos != set(POLOS):
        raise JuizadoError("pedido_invalido", "partes: informe ao menos uma no polo ativo e uma no "
                                              "polo passivo")
    catalogo = EXCLUSOES_CIVEL if civel else EXCLUSOES_FAZENDA
    outro = EXCLUSOES_FAZENDA if civel else EXCLUSOES_CIVEL
    exc = pedido.get("exclusoes")
    if exc is None:
        p["exclusoes"] = None
    else:
        if not isinstance(exc, list) or not exc or not all(isinstance(x, str) for x in exc):
            raise JuizadoError("pedido_invalido", "exclusoes: lista de chaves, ou [\"nenhuma\"]")
        exc = list(dict.fromkeys(exc))
        if NENHUMA in exc and len(exc) > 1:
            raise JuizadoError("exclusoes_incoerentes",
                               "exclusoes: \"nenhuma\" não se combina com uma exclusão declarada")
        for chave in exc:
            if chave == NENHUMA or chave in catalogo:
                continue
            if chave in outro:
                raise JuizadoError("campo_incompativel",
                                   f"exclusão «{chave}» é do outro juizado; use as de "
                                   f"{'Lei 9.099, art. 3º, § 2º' if civel else 'Lei 12.153, art. 2º, § 1º'}")
            raise JuizadoError("pedido_invalido", f"exclusão «{chave}» fora da lista")
        p["exclusoes"] = list(dict.fromkeys(exc))
    return p


def _tabela(tabela: Any) -> list[dict]:
    if tabela is None:
        return [dict(x) for x in competencia.TABELA_SALARIO_MINIMO]
    try:
        return competencia._validar_tabela(tabela)
    except competencia.ErroCompetencia as exc:
        raise JuizadoError("tabela_invalida", str(exc)) from None


def _salario_minimo(data: dt.date, tabela: Any) -> dict:
    iso = data.isoformat()
    for linha in _tabela(tabela):
        if linha["inicio"] <= iso <= linha["fim"]:
            return linha
    raise JuizadoError(
        "tabela_sm_fora_vigencia",
        f"A tabela de salário mínimo não cobre {_data_br(data)}, data do ajuizamento. Atualize a "
        f"tabela de salário mínimo com a norma oficial do período; o teto não se estima.")


def _parte_civel(x: dict) -> tuple[str, str]:
    q, polo = x["qualidade"], x["polo"]
    if q in _CIVEL_VEDADAS:
        return "vedada", (f"{x['nome']}: {_CIVEL_VEDADAS[q]} não pode ser parte no juizado cível "
                          f"(Lei 9.099, art. 8º, caput)")


    if q in _CIVEL_FUNDACAO and polo == "passivo":
        return "a_confirmar", (f"{x['nome']}: fundação pública; se for de direito público, não "
                               f"pode ser parte (Lei 9.099, art. 8º, caput). Confirme a natureza")
    if polo == "ativo":
        if q in _CIVEL_AUTORES:
            return "admitida", f"{x['nome']}: admitida como autora (Lei 9.099, {_CIVEL_AUTORES[q]})"
        if q == "cessionario_de_pj":
            return "vedada", (f"{x['nome']}: o cessionário de direito de pessoa jurídica não propõe "
                              f"ação no juizado cível (Lei 9.099, art. 8º, § 1º, I)")
        return "vedada", (f"{x['nome']}: só propõem ação no juizado cível a pessoa física capaz, o "
                          f"MEI, a microempresa, a EPP, a OSCIP e a sociedade de crédito ao "
                          f"microempreendedor (Lei 9.099, art. 8º, § 1º)")
    if q == "empresa_publica_estadual_municipal":
        return "a_confirmar", (f"{x['nome']}: empresa pública estadual ou municipal não está entre "
                               f"as vedadas do art. 8º, mas a causa de interesse da Fazenda Pública "
                               f"é excluída (art. 3º, § 2º). Confirme o interesse")
    return "admitida", f"{x['nome']}: pode ser ré no juizado cível (Lei 9.099, art. 8º)"


def _parte_fazenda(x: dict) -> tuple[str, str]:
    q, polo = x["qualidade"], x["polo"]
    if q in _FEDERAIS:
        return "vedada", (f"{x['nome']}: ente federal não é parte no juizado da Fazenda Pública "
                          f"estadual (Lei 12.153, art. 5º); a causa é da Justiça Federal, e a "
                          f"verificação de competência da casa diz se cabe o JEF")
    if polo == "ativo":
        if q in _FAZENDA_AUTORES:
            return "admitida", f"{x['nome']}: admitida como autora (Lei 12.153, {_FAZENDA_AUTORES[q]})"
        if q in _FAZENDA_VEDACAO_SUBSIDIARIA:
            quem, onde = _FAZENDA_VEDACAO_SUBSIDIARIA[q]
            return "a_confirmar", (f"{x['nome']}: o art. 5º, I, da Lei 12.153 admite as pessoas "
                                   f"físicas; a vedação {quem} é da Lei 9.099 ({onde}), aplicada "
                                   f"subsidiariamente (Lei 12.153, art. 27). É interpretação; "
                                   f"confira")
        if q == "mei":
            return "a_confirmar", (f"{x['nome']}: o art. 5º, I, nomeia microempresa e EPP da LC "
                                   f"123/2006; o enquadramento do MEI não foi conferido em fonte")
        return "vedada", (f"{x['nome']}: só propõem ação no juizado da Fazenda Pública a pessoa "
                          f"física, a microempresa e a EPP (Lei 12.153, art. 5º, I)")
    if q in _FAZENDA_REUS:
        return "admitida", f"{x['nome']}: admitida como ré (Lei 12.153, art. 5º, II)"
    return "a_confirmar", (f"{x['nome']}: não está entre os réus do art. 5º, II, da Lei 12.153 "
                           f"(Estado, DF, Território, Município, e autarquias, fundações e empresas "
                           f"públicas a eles vinculadas). Confirme se pode figurar no polo passivo")


def calcular(pedido: Any, *, hoje: dt.date | None = None, experimental_authorized: bool = False,
             registro_capacidades: Any = None, tabela_salario_minimo: Any = None) -> dict:
    'Memória do cabimento no juizado; desabilitado por padrão.'



    if experimental_authorized is not True:
        raise JuizadoError("capacidade_desabilitada",
                           "O cabimento no juizado especial estadual é experimental e exige "
                           "autorização explícita nesta execução.")
    hoje = hoje or dt.date.today()
    try:
        ficha_capacidade.exigir(CAPACIDADE, hoje=hoje, registro=registro_capacidades)
    except ficha_capacidade.FichaRecusada as exc:
        raise JuizadoError(exc.codigo, exc.mensagem) from None
    p = _normalizar(pedido)
    civel = p["juizado"] == "civel"
    sm_linha = _salario_minimo(p["ajuizamento"], tabela_salario_minimo)
    sm = Decimal(sm_linha["valor"])
    teto_sm = TETO_CIVEL_SALARIOS_MINIMOS if civel else TETO_FAZENDA_SALARIOS_MINIMOS
    teto = sm * teto_sm
    nao, confirmar, avisos, saidas = [], [], [], []


    hip = p["hipotese"]
    if civel and hip == "possessoria_imovel":
        base, rotulo = p["valor_imovel"], "o valor do imóvel"
        regra = "Lei 9.099, art. 3º, IV"
    elif civel and hip == "execucao_titulo_extrajudicial":
        base, rotulo, regra = p["valor_causa"], "o valor da execução", "Lei 9.099, art. 3º, § 1º, II"
    elif civel:
        base, rotulo, regra = p["valor_causa"], "o valor da causa", "Lei 9.099, art. 3º, I"
    else:
        base, rotulo, regra = p["valor_causa"], "o valor da causa", "Lei 12.153, art. 2º, caput"
    excedente = base - teto if base > teto else Decimal("0.00")
    valor_e_criterio = not (civel and hip in ("art275_ii", "despejo_uso_proprio"))
    soma_fazenda = None
    if not civel and "parcela" in p:
        soma_fazenda = p["parcela"] * PARCELAS_VINCENDAS_FAZENDA + p["vencidas"]
    acima = base > teto
    possessoria = civel and hip == "possessoria_imovel"
    renuncia_fazenda = ("só caberia com renúncia ao excedente, e a Lei 12.153 não trata dela; "
                        "aplicar a renúncia da Lei 9.099 (art. 3º, § 3º) por subsidiariedade "
                        "(Lei 12.153, art. 27) é interpretação, a conferir")
    if not civel and soma_fazenda is not None and soma_fazenda > teto:

        confirmar.append(f"doze vincendas e as vencidas somam {_reais(soma_fazenda)}, acima do "
                         f"teto de {_reais(teto)} (Lei 12.153, art. 2º, § 2º): "
                         + renuncia_fazenda)
    elif acima and not civel:
        confirmar.append(f"{rotulo} ({_reais(base)}) passa do teto de {_reais(teto)} ({regra}) "
                         f"em {_reais(excedente)}: " + renuncia_fazenda)
    elif acima and possessoria:
        nao.append(f"o valor do imóvel ({_reais(base)}) passa de quarenta salários mínimos "
                   f"({_reais(teto)}): a possessória do juizado só alcança imóvel de valor não "
                   f"excedente a esse teto (Lei 9.099, art. 3º, IV). A renúncia do § 3º é ao "
                   f"crédito excedente e não reduz o valor do imóvel")
    elif acima and not valor_e_criterio:
        confirmar.append(f"a hipótese declarada (Lei 9.099, art. 3º, "
                         f"{'II' if hip == 'art275_ii' else 'III'}) não se define pelo valor, e "
                         f"{rotulo} ({_reais(base)}) passa de quarenta salários mínimos "
                         f"({_reais(teto)}); se o teto do inciso I e a renúncia do § 3º alcançam "
                         f"essa hipótese é interpretação, a conferir")
    if civel and hip == "art275_ii":
        avisos.append("Causas do art. 275, II, do CPC de 1973: o juizado cível continua competente "
                      "para elas (CPC, art. 1.063, na redação da Lei 14.976/2024). Confira se a "
                      "causa está naquela lista.")


    partes_out = []
    for x in p["partes"]:
        situacao, texto = (_parte_civel if civel else _parte_fazenda)(x)
        partes_out.append({"nome": x["nome"], "polo": x["polo"], "qualidade": x["qualidade"],
                           "situacao": situacao, "fundamento": texto})
        if situacao == "vedada":
            nao.append(texto)
        elif situacao == "a_confirmar":
            confirmar.append(texto)
    if not civel and not any(x["polo"] == "passivo" and x["situacao"] == "admitida"
                             for x in partes_out):
        nao.append("nenhum réu é ente estadual ou municipal do art. 5º, II, da Lei 12.153; sem ele "
                   "a causa não é do juizado da Fazenda Pública")
    if civel and any(x["qualidade"] in ("estado", "distrito_federal", "territorio", "municipio",
                                         "autarquia_estadual_municipal",
                                         "fundacao_publica_estadual_municipal",
                                         "empresa_publica_estadual_municipal")
                     for x in p["partes"]):
        avisos.append("Há ente estadual ou municipal entre as partes: a causa de interesse da "
                      "Fazenda Pública é excluída do juizado cível (Lei 9.099, art. 3º, § 2º); o "
                      "juizado próprio é o da Fazenda Pública (Lei 12.153). Confira o cabimento "
                      "no Juizado Especial da Fazenda Pública.")


    catalogo = EXCLUSOES_CIVEL if civel else EXCLUSOES_FAZENDA
    regra_exc = "Lei 9.099, art. 3º, § 2º" if civel else "Lei 12.153, art. 2º, § 1º"
    exclusoes_out: dict[str, Any] = {"regra": regra_exc, "declaradas": [], "a_conferir": []}
    if p["exclusoes"] is None:
        exclusoes_out["a_conferir"] = list(catalogo.values())
        confirmar.append(f"se a causa cai em alguma exclusão por matéria ({regra_exc}): "
                         + "; ".join(catalogo.values()))
    elif p["exclusoes"] != [NENHUMA]:
        for chave in p["exclusoes"]:
            exclusoes_out["declaradas"].append(catalogo[chave])
            nao.append(f"{catalogo[chave]} está excluída do juizado ({regra_exc})")


    vinte = sm * ADVOGADO_FACULTATIVO_ATE_SM
    if civel:
        if p["valor_causa"] <= vinte:
            advogado = {"assistencia": "facultativa", "limite": str(vinte),
                        "texto": f"Valor da causa até vinte salários mínimos ({_reais(vinte)}): a "
                                 f"parte pode comparecer sem advogado (Lei 9.099, art. 9º). Se a "
                                 f"outra parte vier com advogado, ou se o réu for pessoa jurídica "
                                 f"ou firma individual, a parte sem advogado pode ter assistência "
                                 f"judiciária do órgão do juizado (art. 9º, § 1º)."}
        else:
            advogado = {"assistencia": "obrigatoria", "limite": str(vinte),
                        "texto": f"Valor da causa acima de vinte salários mínimos ({_reais(vinte)}): "
                                 f"a assistência por advogado é obrigatória (Lei 9.099, art. 9º)."}
    else:
        advogado = {"assistencia": "a_conferir", "limite": str(vinte),
                    "texto": "A Lei 12.153/2009 não trata da assistência por advogado; a Lei "
                             "9.099 se aplica subsidiariamente (art. 27), e estender o limite de "
                             "vinte salários mínimos do art. 9º ao juizado da Fazenda Pública é "
                             "interpretação, a conferir."}


    if acima and possessoria:
        saidas = ["Ajuizar na justiça comum: a possessória de imóvel acima do teto não é do "
                  "juizado (Lei 9.099, art. 3º, IV)."]
    elif acima and valor_e_criterio:
        if civel:
            saidas = [
                f"Optar pelo juizado: a opção importa renúncia ao crédito que exceder o teto, "
                f"{_reais(excedente)} pelo valor informado, salvo conciliação (Lei 9.099, art. 3º, "
                f"§ 3º).",
                "Ajuizar na justiça comum, sem renúncia.",
            ]
        else:
            saidas = [
                "Ajuizar na vara comum (da Fazenda Pública, onde houver): o juizado só alcança "
                "causas até o teto (Lei 12.153, art. 2º, caput).",
                "Renunciar ao excedente para ficar no juizado: a Lei 12.153 não trata da renúncia; "
                "a aplicação subsidiária da Lei 9.099 (art. 27) a esse ponto é interpretação, a "
                "conferir.",
            ]
    if civel:
        avisos.append("A lei fala em opção pelo procedimento do juizado (Lei 9.099, art. 3º, § 3º): "
                      "a escolha entre o juizado e a justiça comum é do advogado com o cliente.")
    else:
        avisos.append("Onde houver juizado da Fazenda Pública instalado, a competência dele é "
                      "absoluta (Lei 12.153, art. 2º, § 4º): confira se há no foro.")

    so_valor = civel and acima and valor_e_criterio and not possessoria
    if nao:
        veredito = "nao_cabe"
    elif confirmar:
        veredito = "indeterminado"
    elif so_valor:
        veredito = "so_com_renuncia"
    else:
        veredito = "cabe"

    return {
        "schema_version": VERSAO_MEMORIA,
        "veredito": veredito,
        "juizado": p["juizado"],
        "entrada": {"data_ajuizamento": p["ajuizamento"].isoformat(),
                    "valor_causa": str(p["valor_causa"]), "hipotese": hip,
                    "valor_imovel": str(p["valor_imovel"]) if "valor_imovel" in p else None},
        "valor": {"comparado": _centavos(base), "rotulo": rotulo, "regra": regra,
                  "teto_salarios_minimos": teto_sm, "teto": _centavos(teto),
                  "salario_minimo": {"valor": sm_linha["valor"], "norma": sm_linha["norma"],
                                     "fonte_url": sm_linha["fonte_url"],
                                     "data_de_referencia": p["ajuizamento"].isoformat(),
                                     "data_e_interpretacao": True},
                  "cabe_pelo_valor": (base <= teto) if valor_e_criterio else None,
                  "excedente": _centavos(excedente),
                  "soma_vincendas_vencidas": _centavos(soma_fazenda) if soma_fazenda is not None
                  else None},
        "advogado": advogado,
        "partes": partes_out,
        "exclusoes": exclusoes_out,
        "nao_cabe_porque": nao,
        "a_confirmar": confirmar,
        "saidas": saidas,
        "avisos": avisos,
        "convencoes": list(CONVENCOES),
        "limites": list(LIMITES),
        "fontes": [dict(f) for f in FONTES],
    }


_VEREDITO_BR = {
    "cabe": "cabe no juizado",
    "so_com_renuncia": "só cabe no juizado com a renúncia ao excedente",
    "nao_cabe": "não cabe no juizado",
    "indeterminado": "depende do que está a confirmar",
}


def memoria_legivel(m: dict) -> str:
    v, e = m["valor"], m["entrada"]
    nome = ("Juizado Especial Cível (Lei 9.099/1995)" if m["juizado"] == "civel"
            else "Juizado Especial da Fazenda Pública (Lei 12.153/2009)")
    sm = v["salario_minimo"]
    linhas = [
        f"{nome}: {_VEREDITO_BR[m['veredito']]}.",
        f"Ajuizamento em {_data_br(dt.date.fromisoformat(e['data_ajuizamento']))}; valor da "
        f"causa {_reais(Decimal(e['valor_causa']))}.",
        f"Teto: {v['teto_salarios_minimos']} salários mínimos de {_reais(Decimal(sm['valor']))} "
        f"({sm['norma']}) = {_reais(Decimal(v['teto']))} ({v['regra']}).",
    ]
    if v["cabe_pelo_valor"] is None:
        linhas.append("Pelo valor: a hipótese declarada não se define pelo valor.")
    elif v["cabe_pelo_valor"]:
        linhas.append(f"Pelo valor: cabe ({v['rotulo']}, {_reais(Decimal(v['comparado']))}).")
    else:
        linhas.append(f"Pelo valor: excede em {_reais(Decimal(v['excedente']))} "
                      f"({v['rotulo']}, {_reais(Decimal(v['comparado']))}).")
    if v["soma_vincendas_vencidas"] is not None:
        linhas.append(f"Doze vincendas e as vencidas: {_reais(Decimal(v['soma_vincendas_vencidas']))}.")
    linhas.append(m["advogado"]["texto"])
    linhas.append("")
    linhas.extend("- " + x["fundamento"] + "." for x in m["partes"])
    if m["nao_cabe_porque"]:
        linhas.append("")
        linhas.append("Não cabe porque:")
        linhas.extend("  " + x + "." for x in m["nao_cabe_porque"])
    if m["a_confirmar"]:
        linhas.append("")
        linhas.append("A confirmar com o advogado:")
        linhas.extend("  " + x + "." for x in m["a_confirmar"])
    if m["saidas"]:
        linhas.append("")
        linhas.append("Saídas, sem escolha do sistema:")
        linhas.extend("  " + x for x in m["saidas"])
    linhas.append("")
    linhas.extend("- " + a for a in m["avisos"])
    linhas.extend(["Convenções:"] + ["  " + x for x in m["convencoes"]])
    linhas.extend(["Limites:"] + ["  " + x for x in m["limites"]])
    linhas.append("Texto da Lei 9.099/1995, da Lei 12.153/2009 e do art. 1.063 do CPC conferido no "
                  "Planalto em 09/12/2026.")
    return "\n".join(linhas)


class _Parser(argparse.ArgumentParser):
    def error(self, message):
        raise JuizadoError("pedido_invalido", message)


def _ler_json(caminho: str, codigo: str, o_que: str):
    try:
        with open(caminho, encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, ValueError) as exc:
        raise JuizadoError(codigo, f"{o_que} ilegível ({caminho}): {exc}") from None


def main(argv: list[str] | None = None) -> int:
    parser = _Parser(description="Cabimento no juizado especial cível ou da Fazenda Pública")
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
    except JuizadoError as exc:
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
    sys.exit(main())
