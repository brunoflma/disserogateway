#!/usr/bin/env python3
# -*- coding: utf-8 -*-
'Repetição do indébito do consumidor, parcela a parcela (CDC, art. 42, parágrafo único).'




























































from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import sys
from decimal import Decimal, InvalidOperation
from typing import Any

try:
    import ficha_capacidade
except ImportError:
    from . import ficha_capacidade

CAPACIDADE = "repeticao_indebito"
CHAVE = "DSR_REPETICAO_INDEBITO_EXPERIMENTAL"
VERSAO_MOTOR = "dsr.repeticao_indebito.motor.v1"
VERSAO_MEMORIA = "dsr.repeticao_indebito.memoria.v1"
VERSAO_PEDIDO = "dsr.repeticao_indebito.pedido.v1"
NATUREZAS = ("consumo_geral", "servico_publico")
ORIGENS = ("cobranca_sem_causa", "clausula_contratual", "nao_informada")
ORIENTACOES = ("earesp_676608_modulacao", "tema_929_sem_modulacao")
CODIGOS = (
    "capacidade_desabilitada", "pedido_invalido", "data_invalida", "valor_invalido",
    "pagamento_sem_indebito", "pagamento_futuro", "natureza_invalida", "prescricao_incoerente",
) + ficha_capacidade.CODIGOS



FATOR_DOBRO = 2
MARCO_MODULACAO = dt.date(2021, 3, 30)

URL_CDC = "https://www.planalto.gov.br/ccivil_03/leis/l8078compilado.htm"
URL_EARESP_676608 = ("https://processo.stj.jus.br/SCON/GetInteiroTeorDoAcordao?"
                     "num_registro=201500497769&dt_publicacao=30/03/2021")
URL_TEMA_929_ACORDAO = ("https://processo.stj.jus.br/SCON/GetInteiroTeorDoAcordao?"
                        "num_registro=202103159600&dt_publicacao=03/11/2026")
URL_TEMA_929_FICHA = ("https://processo.stj.jus.br/repetitivos/temas_repetitivos/pesquisa.jsp?"
                      "novaConsulta=true&tipo_pesquisa=T&cod_tema_inicial=929&cod_tema_final=929")

FONTES = (
    {"norma": "CDC (Lei 8.078/1990), art. 42, parágrafo único (texto compilado)", "url": URL_CDC,
     "artigos": ["42", "118"],
     "capturada_em": "2026-12-05", "lida_em": "2026-12-09",
     "captura": "texto servido pela conferência oficial da casa, capturado em 05/12/2026 e lido "
                "em 09/12/2026; o hash é o dessa captura",
     "sha256_do_html": "955d3fd2a4187b5e68f8a1024828a6a0c5326ca8300d7b7d93c9579232877fa5"},
)



PRECEDENTES = {
    "earesp_676608": {
        "situacao": "confirmado",
        "referencia": "EAREsp 676.608/RS, Corte Especial, rel. Min. Og Fernandes, julgado em "
                      "21/10/2020, DJe de 30/03/2021 (registro 2015/0049776-9, documento 1498374)",
        "tese": "A restituição em dobro do indébito (parágrafo único do artigo 42 do CDC) "
                "independe da natureza do elemento volitivo do fornecedor que realizou a "
                "cobrança indevida, revelando-se cabível quando a referida cobrança "
                "consubstanciar conduta contrária à boa-fé objetiva.",
        "modulacao": "Modulam-se os efeitos da presente decisão - somente com relação à primeira "
                     "tese - para que o entendimento aqui fixado quanto à restituição em dobro do "
                     "indébito seja aplicado apenas a partir da publicação do presente acórdão. A "
                     "modulação incide unicamente em relação às cobranças indevidas em contratos "
                     "de consumo que não envolvam prestação de serviços públicos pelo Estado ou "
                     "por concessionárias, as quais apenas serão atingidas pelo novo entendimento "
                     "quando pagas após a data da publicação do acórdão.",
        "url": URL_EARESP_676608,
        "conferida_em": "2026-12-09",
        "conferencia": "conferência oficial da casa: confirmado, trecho da modulação localizado "
                       "na página 139 do PDF; sha256 do PDF lido nessa conferência "
                       "4ff38189cf5d057bcd3c3318e6b665aa9adb89b53bb5f2ac847768d49ff7cbfa",
    },
    "tema_929": {
        "situacao": "a_conferir",
        "referencia": "Tema repetitivo 929 do STJ, REsp 1.963.770/CE, Corte Especial, rel. Min. "
                      "Humberto Martins, sessão virtual de 08/09/2026 a 15/09/2026, acórdão "
                      "publicado no DJEN de 03/11/2026; trânsito em julgado não registrado na "
                      "ficha do tema em 09/12/2026",
        "tese": "(i) A restituição em dobro do indébito (art. 42, parágrafo único, do CDC) "
                "independe da natureza do elemento volitivo do fornecedor que realizou a "
                "cobrança indevida, sendo cabível quando a referida cobrança consubstanciar "
                "conduta contrária à boa-fé objetiva. (i.a) A demonstração da omissão ou da "
                "recusa do fornecedor - como, por exemplo, em resposta a pedido informal e "
                "prévio do consumidor apontando a irregularidade da cobrança - será indício "
                "suficiente para embasar a pretensão de repetição em dobro. (i.b) Caberá ao "
                "fornecedor, na contestação ou na fase instrutória do processo, demonstrar que "
                "não atuou em contrariedade à boa-fé objetiva, isto é, que não agiu de forma "
                "desleal ou descuidada. (i.c) Se houver divergência jurisprudencial em relação "
                "ao objeto da cobrança indevida ou se a cláusula contratual em que se baseie for "
                "posteriormente declarada nula, configurar-se-á hipótese de engano justificável, "
                "excludente apta a afastar a incidência da sanção civil de repetição em dobro do "
                "indébito.",
        "modulacao": "fixada \"sem modulação de efeitos\" (dispositivo do acórdão), válida "
                     "\"tanto para contratos de direito privado quanto para contratos que "
                     "envolvam prestação de serviço público\" (ementa)",
        "url": URL_TEMA_929_ACORDAO,
        "url_ficha_do_tema": URL_TEMA_929_FICHA,
        "conferida_em": "2026-12-09",
        "conferencia": "lidos no PDF oficial a ementa, o dispositivo e a fundamentação sobre a "
                       "modulação; a conferência oficial da casa devolveu parcial (trecho com "
                       "mais de uma ocorrência) e o uso ficou pendente; sha256 do PDF lido "
                       "b42dc3cd873959ed1a86735093f0393ea105f6896c41e3cd4e5b6a1b3282d742; não "
                       "entra na peça como confirmado sem a conferência do advogado",
    },
}

LIMITES = (
    "O motor não afirma má-fé, engano justificável nem conduta contrária à boa-fé objetiva: diz "
    "só qual critério cada orientação aplica à parcela. Provar o fato é do advogado.",
    "Soma nominal: os valores não são corrigidos nem recebem juros aqui. A correção, se o "
    "advogado a quiser, sai do motor de correção monetária da casa, com a ficha dele.",
    "Não aplica prazo de prescrição por conta própria. O prazo depende da relação e da tese "
    "aplicável; o advogado informa a data a partir da qual os pagamentos não estão prescritos.",
    "Não confere se o pagamento foi indevido nem o valor devido: usa o que o advogado declarou.",
    "Não compensa o indébito com saldo devedor do contrato nem trata de dano moral.",
)


class RepeticaoError(RuntimeError):
    def __init__(self, code: str, errors: list[str] | str):
        self.code = code
        self.errors = [errors] if isinstance(errors, str) else list(errors)
        super().__init__("; ".join(self.errors))


_DATA_RX = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")
_VALOR_PONTO = re.compile(r"^[0-9]+(\.[0-9]{1,2})?$")
_VALOR_VIRGULA = re.compile(r"^[0-9]{1,3}(\.[0-9]{3})*(,[0-9]{1,2})?$|^[0-9]+(,[0-9]{1,2})?$")
_CHAVES = {"schema_version", "pagamentos", "data_inicial_nao_prescrita", "origem_do_indebito",
           "orientacao_adotada"}
_CHAVES_PAGAMENTO = {"data_pagamento", "valor_pago", "valor_devido", "natureza", "descricao"}
_MAX_PAGAMENTOS = 5000

_DIGITOS_INTEIROS_MAX = 13
CENTAVO = Decimal("0.01")

_DATA_MINIMA = dt.date(1900, 1, 1)



VIGENCIA_CDC_A_CONFERIR = dt.date(1991, 3, 11)
_CONTROLE_RX = re.compile("[\x00-\x1f\x7f\u2028\u2029]")


def _reais(v: Decimal) -> str:
    inteiro, _, cent = f"{v:.2f}".partition(".")
    neg = inteiro.startswith("-")
    inteiro = inteiro.lstrip("-")
    grupos = []
    while inteiro:
        grupos.insert(0, inteiro[-3:])
        inteiro = inteiro[:-3]
    return ("-" if neg else "") + "R$ " + ".".join(grupos or ["0"]) + "," + cent


def _pagamentos_anteriores(n: int) -> str:
    """"1 pagamento anterior", "3 pagamentos anteriores": concordância no texto ao advogado."""
    return "1 pagamento anterior" if n == 1 else f"{n} pagamentos anteriores"


def _data_br(d: dt.date) -> str:
    return d.strftime("%d/%m/%Y")


def _ler_data(valor: Any, campo: str) -> dt.date:
    if not isinstance(valor, str) or not _DATA_RX.fullmatch(valor):
        raise RepeticaoError("data_invalida", f"{campo}: informe a data como AAAA-MM-DD.")
    try:
        data = dt.date.fromisoformat(valor)
    except ValueError:
        raise RepeticaoError("data_invalida", f"{campo}: a data {valor} não existe.") from None
    if data < _DATA_MINIMA:
        raise RepeticaoError("data_invalida",
                             f"{campo}: a data {_data_br(data)} é anterior a "
                             f"{_data_br(_DATA_MINIMA)}; confira o ano.")
    return data


def _ler_valor(valor: Any, campo: str) -> Decimal:
    if isinstance(valor, bool) or valor is None:
        raise RepeticaoError("valor_invalido", f"{campo}: informe o valor em reais.")
    if isinstance(valor, (int, float)):


        texto = format(Decimal(str(valor)), "f")
    elif isinstance(valor, str):
        texto = valor.strip().replace("R$", "").strip()
    else:
        raise RepeticaoError("valor_invalido", f"{campo}: informe o valor em reais.")
    if texto.startswith("-"):
        raise RepeticaoError("valor_invalido", f"{campo}: valor negativo ({valor}).")
    if "," in texto and _VALOR_VIRGULA.match(texto):
        texto = texto.replace(".", "").replace(",", ".")
    elif not _VALOR_PONTO.match(texto):
        raise RepeticaoError("valor_invalido",
                             f"{campo}: valor ilegível ({valor}); use 350.00 ou 350,00, com no "
                             "máximo dois decimais.")
    try:
        d = Decimal(texto)
    except InvalidOperation:
        raise RepeticaoError("valor_invalido", f"{campo}: valor ilegível ({valor}).") from None
    if len(texto.split(".")[0].lstrip("0")) > _DIGITOS_INTEIROS_MAX:
        raise RepeticaoError("valor_invalido", f"{campo}: valor fora de escala ({valor}).")
    return d.quantize(CENTAVO)


def _normalizar(pedido: Any, hoje: dt.date) -> dict[str, Any]:
    if not isinstance(pedido, dict):
        raise RepeticaoError("pedido_invalido", "o pedido deve ser um objeto JSON.")
    sobra = set(pedido) - _CHAVES
    if sobra:
        raise RepeticaoError("pedido_invalido",
                             "campos desconhecidos no pedido: " + ", ".join(sorted(sobra)))
    if pedido.get("schema_version", VERSAO_PEDIDO) != VERSAO_PEDIDO:
        raise RepeticaoError("pedido_invalido", f"schema_version deve ser {VERSAO_PEDIDO}.")
    lista = pedido.get("pagamentos")
    if not isinstance(lista, list) or not lista:
        raise RepeticaoError("pedido_invalido", "pagamentos: informe a lista de pagamentos "
                                                "indevidos, com pelo menos um.")
    if len(lista) > _MAX_PAGAMENTOS:
        raise RepeticaoError("pedido_invalido",
                             f"pagamentos: no máximo {_MAX_PAGAMENTOS} por pedido.")
    pagamentos = []
    for i, item in enumerate(lista, 1):
        rotulo = f"pagamento {i}"
        if not isinstance(item, dict):
            raise RepeticaoError("pedido_invalido", f"{rotulo}: deve ser um objeto.")
        sobra = set(item) - _CHAVES_PAGAMENTO
        if sobra:
            raise RepeticaoError("pedido_invalido",
                                 f"{rotulo}: campos desconhecidos: " + ", ".join(sorted(sobra)))
        for campo in ("data_pagamento", "valor_pago", "valor_devido", "natureza"):
            if campo not in item:
                raise RepeticaoError("pedido_invalido", f"{rotulo}: falta {campo}.")
        data = _ler_data(item["data_pagamento"], f"{rotulo}, data_pagamento")
        if data > hoje:
            raise RepeticaoError("pagamento_futuro",
                                 f"{rotulo}: pagamento em {_data_br(data)}, depois de hoje "
                                 f"({_data_br(hoje)}). Só entra o que já foi pago.")
        pago = _ler_valor(item["valor_pago"], f"{rotulo}, valor_pago")
        devido = _ler_valor(item["valor_devido"], f"{rotulo}, valor_devido")
        if pago <= devido:
            raise RepeticaoError("pagamento_sem_indebito",
                                 f"{rotulo}: o valor pago ({_reais(pago)}) não supera o devido "
                                 f"({_reais(devido)}); não há indébito a repetir.")
        natureza = item["natureza"]
        if natureza not in NATUREZAS:
            raise RepeticaoError("natureza_invalida",
                                 f"{rotulo}: natureza deve ser consumo_geral ou servico_publico "
                                 "(serviço público prestado pelo Estado ou por concessionária).")
        descricao = item.get("descricao")
        if descricao is not None and not isinstance(descricao, str):
            raise RepeticaoError("pedido_invalido", f"{rotulo}: descricao deve ser texto.")
        if descricao is not None and _CONTROLE_RX.search(descricao):
            raise RepeticaoError("pedido_invalido",
                                 f"{rotulo}: a descrição deve caber numa linha, sem quebra de "
                                 "linha nem tabulação.")
        pagamentos.append({"item": i, "data": data, "pago": pago, "devido": devido,
                           "natureza": natureza, "descricao": descricao})
    corte = None
    if pedido.get("data_inicial_nao_prescrita") is not None:
        corte = _ler_data(pedido["data_inicial_nao_prescrita"], "data_inicial_nao_prescrita")
        if corte > hoje:
            raise RepeticaoError("prescricao_incoerente",
                                 f"data_inicial_nao_prescrita ({_data_br(corte)}) é posterior a "
                                 f"hoje ({_data_br(hoje)}).")
    origem = pedido.get("origem_do_indebito")
    if origem is None:
        origem = "nao_informada"
    if origem not in ORIGENS:
        raise RepeticaoError("pedido_invalido",
                             "origem_do_indebito deve ser cobranca_sem_causa, "
                             "clausula_contratual ou nao_informada.")
    orientacao = pedido.get("orientacao_adotada")
    if orientacao is not None and orientacao not in ORIENTACOES:
        raise RepeticaoError("pedido_invalido",
                             "orientacao_adotada deve ser earesp_676608_modulacao ou "
                             "tema_929_sem_modulacao.")
    pagamentos.sort(key=lambda p: (p["data"], p["item"]))
    return {"pagamentos": pagamentos, "corte": corte, "origem": origem,
            "orientacao": orientacao}


def _posicao(data: dt.date) -> str:
    return "depois_do_marco" if data > MARCO_MODULACAO else "ate_o_marco"


def _criterio_modulado(natureza: str, posicao: str) -> str:
    'Critério do dobro pela modulação do EAREsp 676.608/RS: só a parcela de consumo em geral'

    if natureza == "consumo_geral" and posicao == "ate_o_marco":
        return "orientacao_anterior_ma_fe"
    return "boa_fe_objetiva"


ROTULO_GRUPO = {
    ("consumo_geral", "ate_o_marco"): "consumo em geral, pago até 30/03/2021",
    ("consumo_geral", "depois_do_marco"): "consumo em geral, pago a partir de 31/03/2021",
    ("servico_publico", "ate_o_marco"): "serviço público, pago até 30/03/2021",
    ("servico_publico", "depois_do_marco"): "serviço público, pago a partir de 31/03/2021",
}
ROTULO_CRITERIO = {
    "boa_fe_objetiva": "dobro se a cobrança contrariou a boa-fé objetiva, salvo engano "
                       "justificável",
    "orientacao_anterior_ma_fe": "orientação anterior: dobro só com a prova de má-fé; sem ela, "
                                 "simples",
}


def calcular(pedido: Any, *, hoje: dt.date | None = None, experimental_authorized: bool = False,
             registro_capacidades: Any = None) -> dict:
    'Memória da repetição do indébito parcela a parcela; desabilitado por padrão.'



    if experimental_authorized is not True:
        raise RepeticaoError("capacidade_desabilitada",
                             "A repetição do indébito parcela a parcela é experimental e exige "
                             "autorização explícita nesta execução.")
    hoje = hoje or dt.date.today()
    try:
        ficha_capacidade.exigir(CAPACIDADE, hoje=hoje, registro=registro_capacidades)
    except ficha_capacidade.FichaRecusada as exc:
        raise RepeticaoError(exc.codigo, exc.mensagem) from None
    p = _normalizar(pedido, hoje)

    parcelas, prescritas = [], []
    grupos: dict[tuple[str, str], dict] = {}
    zero = Decimal("0.00")
    simples_total = dobro_total = zero
    modulado_total = zero
    for pg in p["pagamentos"]:
        indebito = pg["pago"] - pg["devido"]
        dobro = indebito * FATOR_DOBRO
        posicao = _posicao(pg["data"])
        criterio = _criterio_modulado(pg["natureza"], posicao)
        linha = {
            "item": pg["item"],
            "data_pagamento": pg["data"].isoformat(),
            "descricao": pg["descricao"],
            "natureza": pg["natureza"],
            "valor_pago": f"{pg['pago']:.2f}",
            "valor_devido": f"{pg['devido']:.2f}",
            "indebito_simples": f"{indebito:.2f}",
            "valor_em_dobro": f"{dobro:.2f}",
            "posicao_diante_do_marco": posicao,
            "criterio_pela_modulacao_do_earesp_676608": criterio,
            "criterio_pelo_tema_929": "boa_fe_objetiva",
        }
        if p["corte"] is not None and pg["data"] < p["corte"]:
            prescritas.append(linha)
            continue
        parcelas.append(linha)
        chave = (pg["natureza"], posicao)
        g = grupos.setdefault(chave, {"natureza": chave[0], "posicao_diante_do_marco": chave[1],
                                      "rotulo": ROTULO_GRUPO[chave], "parcelas": 0,
                                      "criterio_pela_modulacao_do_earesp_676608": criterio,
                                      "criterio_pelo_tema_929": "boa_fe_objetiva",
                                      "indebito_simples": zero, "valor_em_dobro": zero})
        g["parcelas"] += 1
        g["indebito_simples"] += indebito
        g["valor_em_dobro"] += dobro
        simples_total += indebito
        dobro_total += dobro
        modulado_total += indebito if criterio == "orientacao_anterior_ma_fe" else dobro

    ordem_grupos = [k for k in ROTULO_GRUPO if k in grupos]
    lista_grupos = []
    for k in ordem_grupos:
        g = dict(grupos[k])
        g["indebito_simples"] = f"{g['indebito_simples']:.2f}"
        g["valor_em_dobro"] = f"{g['valor_em_dobro']:.2f}"
        lista_grupos.append(g)

    anterior_privado = ("consumo_geral", "ate_o_marco") in grupos
    simples_anterior = grupos[("consumo_geral", "ate_o_marco")]["indebito_simples"] \
        if anterior_privado else zero
    cenarios = [
        {"orientacao": "earesp_676608_modulacao",
         "total": f"{modulado_total:.2f}",
         "composicao": "em dobro as parcelas em que o critério é a boa-fé objetiva; simples as "
                       "de consumo em geral pagas até 30/03/2021, que só dobram com a prova de "
                       "má-fé (com ela, o total iguala o do dobro em todas)",
         "situacao_do_precedente": PRECEDENTES["earesp_676608"]["situacao"]},
        {"orientacao": "tema_929_sem_modulacao",
         "total": f"{dobro_total:.2f}",
         "composicao": "em dobro todas as parcelas, pelo critério da boa-fé objetiva, salvo "
                       "engano justificável",
         "situacao_do_precedente": PRECEDENTES["tema_929"]["situacao"]},
    ]
    total_adotado = None
    if p["orientacao"] is not None:
        total_adotado = next(c["total"] for c in cenarios if c["orientacao"] == p["orientacao"])

    avisos = [
        "Nenhum total é afirmação de que o dobro cabe: o dobro depende de a cobrança ter "
        "contrariado a boa-fé objetiva e de não haver engano justificável, e a orientação "
        "anterior exigia a prova de má-fé. Essas são questões de fato do advogado.",
        "Tema 929 do STJ: tese fixada sem modulação de efeitos, para contratos privados e de "
        "serviço público (acórdão publicado em 03/11/2026). A conferência oficial ficou "
        "pendente e o trânsito em julgado não constava da ficha do tema em 09/12/2026: confira "
        "o acórdão e eventuais embargos antes de escolher a orientação na peça.",
    ]
    if anterior_privado:
        avisos.append(
            f"Há parcelas de consumo em geral pagas até 30/03/2021 (indébito simples de "
            f"{_reais(simples_anterior)}). Pela modulação do EAREsp 676.608/RS, elas ficam na "
            "orientação anterior; pelo Tema 929, sem modulação, seguem o critério da boa-fé "
            "objetiva. A diferença entre os dois totais está nelas.")
    if p["origem"] == "clausula_contratual":
        avisos.append(
            "O indébito decorre de cláusula contratual. Pela subtese (i.c) do Tema 929, se a "
            "cláusula for posteriormente declarada nula, ou se houver divergência "
            "jurisprudencial sobre o objeto da cobrança, configura-se engano justificável, que "
            "afasta o dobro. Na revisional, avalie se o pedido de dobro se sustenta antes de "
            "levá-lo à peça (a conferir no acórdão).")
    elif p["origem"] == "nao_informada":
        avisos.append(
            "Origem do indébito não informada. Se a cobrança se apoia em cláusula do contrato, "
            "veja a subtese (i.c) do Tema 929 (cláusula posteriormente declarada nula ou "
            "divergência jurisprudencial: engano justificável).")
    antes_do_cdc = [x for x in parcelas + prescritas
                    if dt.date.fromisoformat(x["data_pagamento"]) < VIGENCIA_CDC_A_CONFERIR]
    if antes_do_cdc:
        avisos.append(
            f"{_pagamentos_anteriores(len(antes_do_cdc))} a {_data_br(VIGENCIA_CDC_A_CONFERIR)}, "
            "início da vigência do CDC pelo art. 118 (180 dias da publicação; a data é a "
            "conferir no Diário Oficial). O art. 42 não alcança pagamento feito antes da "
            "vigência do CDC: confira a data e se essas parcelas devem ficar na conta.")
    if p["corte"] is None:
        avisos.append(
            "Prescrição não aplicada: nenhuma parcela saiu da conta por prazo. O prazo depende "
            "da relação (o próprio EAREsp 676.608/RS fixou o prazo decenal do art. 205 do Código "
            "Civil para a repetição de serviços de telefonia não contratados). Informe a data a "
            "partir da qual os pagamentos não estão prescritos para fazer o recorte.")
    elif prescritas:
        avisos.append(
            f"{_pagamentos_anteriores(len(prescritas))} a {_data_br(p['corte'])}, data informada "
            "pelo advogado como início do que não está prescrito, "
            + ("saiu da conta e está listado à parte." if len(prescritas) == 1
               else "saíram da conta e estão listados à parte."))
    if not parcelas:
        avisos.append("Todos os pagamentos ficaram antes da data informada para a prescrição: "
                      "não há valor a repetir na conta.")

    convencoes = [
        "Marco da modulação: o dia da publicação do acórdão do EAREsp 676.608/RS, 30/03/2021; "
        "\"pagas após\" lê-se como pagas a partir de 31/03/2021, e a parcela paga em 30/03/2021 "
        "fica antes do marco.",
        "A posição da parcela é pela data do pagamento, critério escrito na modulação (\"pagas "
        "após\") e no item 11 da ementa (\"pagos após a data da publicação do acórdão\"), não "
        "pela data da cobrança ou do vencimento.",
        "A modulação não alcança o serviço público prestado pelo Estado ou por concessionária: "
        "essas parcelas seguem o critério da boa-fé objetiva em qualquer data.",
        "Indébito simples é o pago menos o devido; o valor em dobro é o indébito vezes dois "
        "(\"dobro do que pagou em excesso\"), não o indébito mais o dobro.",
        "Valores nominais, ao centavo, como o advogado os declarou.",
    ]
    if p["corte"] is not None:
        convencoes.append(
            f"Prescrição pelo recorte informado: sai o pagamento feito antes de "
            f"{_data_br(p['corte'])}; o pagamento feito nesse dia fica.")

    return {
        "versao_motor": VERSAO_MOTOR,
        "versao_memoria": VERSAO_MEMORIA,
        "capacidade": CAPACIDADE,
        "data_de_execucao": hoje.isoformat(),
        "marco_da_modulacao": MARCO_MODULACAO.isoformat(),
        "origem_do_indebito": p["origem"],
        "data_inicial_nao_prescrita": p["corte"].isoformat() if p["corte"] else None,
        "parcelas": parcelas,
        "fora_pela_prescricao_informada": prescritas,
        "grupos": lista_grupos,
        "totais": {
            "parcelas": len(parcelas),
            "indebito_simples": f"{simples_total:.2f}",
            "valor_em_dobro_de_todas": f"{dobro_total:.2f}",
        },
        "cenarios": cenarios,
        "orientacao_adotada": p["orientacao"],
        "total_adotado": total_adotado,
        "rotulo_criterio": ROTULO_CRITERIO,
        "convencoes": convencoes,
        "avisos": avisos,
        "limites": list(LIMITES),
        "precedentes": PRECEDENTES,
        "fontes": list(FONTES),
    }


def memoria_legivel(m: dict) -> str:
    def r(v: str) -> str:
        return _reais(Decimal(v))

    linhas = ["Repetição do indébito, parcela a parcela (CDC, art. 42, parágrafo único)",
              f"Marco da modulação do EAREsp 676.608/RS: pagamentos até "
              f"{_data_br(dt.date.fromisoformat(m['marco_da_modulacao']))} ficam antes dele.",
              "", "Parcelas:"]
    for x in m["parcelas"]:
        d = _data_br(dt.date.fromisoformat(x["data_pagamento"]))
        natureza = "serviço público" if x["natureza"] == "servico_publico" else "consumo em geral"
        lado = "depois do marco" if x["posicao_diante_do_marco"] == "depois_do_marco" \
            else "até o marco"
        desc = f" ({x['descricao']})" if x.get("descricao") else ""
        linhas.append(f"  {d}{desc}: pago {r(x['valor_pago'])}, devido {r(x['valor_devido'])}; "
                      f"indébito {r(x['indebito_simples'])}, em dobro {r(x['valor_em_dobro'])}; "
                      f"{natureza}, {lado}; pela modulação: "
                      f"{m['rotulo_criterio'][x['criterio_pela_modulacao_do_earesp_676608']]}")
    if m["fora_pela_prescricao_informada"]:
        linhas.append("Fora da conta pela prescrição informada:")
        for x in m["fora_pela_prescricao_informada"]:
            d = _data_br(dt.date.fromisoformat(x["data_pagamento"]))
            linhas.append(f"  {d}: indébito {r(x['indebito_simples'])}")
    linhas.extend(["", "Grupos:"])
    for g in m["grupos"]:
        linhas.append(f"  {g['rotulo']}: {g['parcelas']} parcela(s), simples "
                      f"{r(g['indebito_simples'])}, em dobro {r(g['valor_em_dobro'])}")
    t = m["totais"]
    linhas.extend(["", f"Indébito simples de todas: {r(t['indebito_simples'])}",
                   f"Em dobro de todas: {r(t['valor_em_dobro_de_todas'])}", "",
                   "Totais por orientação (o motor não escolhe):"])
    nomes = {"earesp_676608_modulacao": "Com a modulação do EAREsp 676.608/RS",
             "tema_929_sem_modulacao": "Pelo Tema 929, sem modulação (a conferir)"}
    for c in m["cenarios"]:
        linhas.append(f"  {nomes[c['orientacao']]}: {r(c['total'])} — {c['composicao']}")
    if m["total_adotado"] is not None:
        linhas.append(f"Total da orientação adotada pelo advogado: {r(m['total_adotado'])}")
    linhas.extend(["", "Avisos:"] + ["  " + x for x in m["avisos"]])
    linhas.extend(["Convenções:"] + ["  " + x for x in m["convencoes"]])
    linhas.extend(["Limites:"] + ["  " + x for x in m["limites"]])
    linhas.append("Art. 42 do CDC lido em 09/12/2026 no texto do Planalto capturado em 05/12/2026 "
                  "pela conferência da casa; acórdãos do EAREsp 676.608/RS e do Tema 929 lidos no "
                  "site do STJ em 09/12/2026.")
    return "\n".join(linhas)


class _Parser(argparse.ArgumentParser):
    def error(self, message):
        raise RepeticaoError("pedido_invalido", message)


def _ler_json(caminho: str):
    try:

        with open(caminho, encoding="utf-8-sig") as fh:
            return json.load(fh)
    except (OSError, ValueError) as exc:
        raise RepeticaoError("pedido_invalido", f"o pedido está ilegível ({caminho}): {exc}") \
            from None


def main(argv: list[str] | None = None) -> int:
    parser = _Parser(description="Repetição do indébito do consumidor, parcela a parcela")
    parser.add_argument("--pedido", required=True, help="arquivo JSON do pedido")
    parser.add_argument("--json", action="store_true", help="saída em JSON")
    como_json = "--json" in (argv if argv is not None else sys.argv[1:])
    try:
        a = parser.parse_args(argv)
        pedido = _ler_json(a.pedido)
        autorizado = os.environ.get(CHAVE) == "1"
        memoria = calcular(pedido, experimental_authorized=autorizado)
    except RepeticaoError as exc:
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
