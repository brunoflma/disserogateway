#!/usr/bin/env python3
# -*- coding: utf-8 -*-
'calcular_prazo.py — Cálculo determinístico de prazos processuais (Dissero).'

































































import argparse, calendar, json, os, sys
from datetime import date, timedelta



try:
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
except Exception:
    pass


_AQUI = os.path.dirname(os.path.abspath(__file__))
if _AQUI not in sys.path:
    sys.path.insert(0, _AQUI)
from pascoa import pascoa







COBERTURA = (
    "— COBERTURA DO CALENDÁRIO —\n"
    "  Cobre: feriados nacionais (1/1, 21/4, 1/5, 7/9, 12/10, 2/11, 15/11, 20/11 e\n"
    "         25/12); suspensão de 20/12 a 20/01 na contagem em dias úteis (CPC 220;\n"
    "         CLT 775-A).\n"
    "  NÃO cobre: a suspensão de TRIBUNAL SUPERIOR além de 20/01 (o STJ suspende até\n"
    "         31/01, pela Portaria STJ/GP 1.038/2026 no recesso de 2026/2027): informe-a\n"
    "         com --suspensao-tribunal-ate AAAA-01-DD; sem ela, o vencimento sai mais cedo\n"
    "         que o real nesse tribunal.\n"
    "         Também NÃO cobre: feriado ESTADUAL, inclusive o 9/7 de SP; CARNAVAL (segunda e terça);\n"
    "         SEXTA-FEIRA SANTA; CORPUS CHRISTI; FERIADO MUNICIPAL, inclusive\n"
    "         o 25/1 da Capital (Lei mun. 14.485/2007, art. 10: vale 'no Município da\n"
    "         Capital'; em processo da Capital, informe com --feriado AAAA-01-25); ponto\n"
    "         facultativo do tribunal; portaria de SUSPENSÃO DE EXPEDIENTE;\n"
    "         INDISPONIBILIDADE do sistema (PJe, e-SAJ, eproc, Projudi); feriado municipal\n"
    "         de outra comarca.\n"
    "  Sem --feriado, cada um desses dias conta como ÚTIL no VENCIMENTO: se o tribunal\n"
    "         não teve expediente nele, o vencimento real nunca é ANTES do calculado, e\n"
    "         protocolar na data calculada nunca é chegar tarde.\n"
    "  A DATA-ALVO (D-N úteis) e os dias úteis restantes da triagem do DJEN usam o\n"
    "         CONJUNTO CONSERVADOR: o 9/7, a segunda e a terça de Carnaval, a Sexta-feira\n"
    "         Santa e o Corpus Christi contam sempre como NÃO úteis nessas duas contas,\n"
    "         informados por --feriado ou não. Contados como úteis, atrasariam a data-alvo\n"
    "         e diminuiriam a urgência onde o tribunal não teve expediente; onde teve, a\n"
    "         data-alvo só sai um pouco mais cedo.\n"
    "  Cada dia que o motor não cobre entra com --feriado AAAA-MM-DD, e vem desta fonte:\n"
    "         feriado, ponto facultativo e suspensão do calendário ANUAL: do ATO do tribunal\n"
    "         que o índice anual da AASP aponta (consultar_calendario_aasp.py --tribunal\n"
    "         <sigla> --ano AAAA devolve o ato e o link).\n"
    "         Leia o ato e informe cada dia com --feriado AAAA-MM-DD.\n"
    "         Ato posterior ao anual que acrescente ou mude data, inclusive portaria de\n"
    "         suspensão de expediente: do site do próprio tribunal.\n"
    "         Indisponibilidade do sistema: da certidão do tribunal, e só quando cai no dia\n"
    "         do começo ou do vencimento (CPC 224, § 1º).\n"
    "         Tribunal \"não divulgado\" no índice, ou ano sem página na AASP: não há fonte\n"
    "         para o calendário anual; declare a lacuna e escale ao advogado antes de\n"
    "         protocolar.\n"
    "  A contagem acima NÃO distingue esfera: aplica o mesmo conjunto a processo\n"
    "         federal, estadual e trabalhista. Os feriados forenses da Justiça Federal\n"
    "         (Lei 5.010/66, art. 62 — Semana Santa, da quarta-feira ao Domingo de Páscoa;\n"
    "         segunda e terça de Carnaval; 11/8, 1º/11, 2/11, 8/12 e o recesso 20/12–6/1)\n"
    "         estão na BASE DE CAMADAS, e não nesta contagem:\n"
    "         rode com --calendario --escopo esfera=federal e a conferência aponta\n"
    "         divergência dia a dia. A base é CONSULTIVA — relata, não recalcula.\n"
    "  Antes de protocolar, confira o ato e as portarias do TRIBUNAL competente."
)
























MSG_SEM_UF = ("O motor não tem tabela de feriados estaduais e não aceita UF. O feriado estadual "
              "vem do ato do tribunal: rode consultar_calendario_aasp.py --tribunal <sigla> "
              "--ano AAAA, leia o ato que ele aponta e informe cada data com --feriado AAAA-MM-DD.")





UTEIS_PARA_URGENTE = 3






NOTA_AVISO_INDENIZADO = (
    "se esta é a prescrição trabalhista (CF, art. 7º, XXIX) e o contrato terminou com aviso "
    "prévio indenizado, o TST firmou no Tema 169 dos recursos repetitivos (RRAg "
    "0010195-61.2022.5.03.0035, julgado em 27/6/2025) que a prescrição bienal começa a fluir do "
    "término do aviso prévio, ainda que indenizado (CLT, art. 487, § 1º; OJs 82 e 83 da SDI-1). "
    "Contar do último dia trabalhado, sem a projeção, é o conservador: vence antes. Se o termo "
    "inicial informado já é o fim do aviso projetado, confira a data da projeção antes de "
    "contar com ela.")







_LEI_662 = "Lei 662/1949, art. 1º, na redação da Lei 10.607/2002"
FERIADOS_NACIONAIS = (
    (1, 1, "1º de janeiro", _LEI_662),
    (4, 21, "21 de abril", _LEI_662),
    (5, 1, "1º de maio", _LEI_662),
    (9, 7, "7 de setembro", _LEI_662),
    (10, 12, "12 de outubro, Nossa Senhora Aparecida", "Lei 6.802/1980, art. 1º"),
    (11, 2, "2 de novembro", _LEI_662),
    (11, 15, "15 de novembro", _LEI_662),
    (11, 20, "20 de novembro, Dia Nacional de Zumbi e da Consciência Negra",
     "Lei 14.759/2023, art. 1º"),
    (12, 25, "25 de dezembro", _LEI_662),
)


def feriados(ano):
    'Dias não úteis do padrão: só os feriados nacionais por lei federal.'



    return {date(ano, mes, dia) for mes, dia, _, _ in FERIADOS_NACIONAIS}








def dias_conservadores(ano):
    'O 9/7, a segunda e a terça de Carnaval, a Sexta-feira Santa e o Corpus Christi do ano,'

    return set(_conservadores_nomeados(ano))


def _conservadores_nomeados(ano):
    """Os dias de `dias_conservadores`, cada um com o nome que o prazo dia a dia mostra."""
    p = pascoa(ano)
    return {date(ano, 7, 9): "9 de julho (feriado estadual de SP)",
            p - timedelta(48): "segunda-feira de Carnaval",
            p - timedelta(47): "terça-feira de Carnaval",
            p - timedelta(2): "Sexta-feira Santa",
            p + timedelta(60): "Corpus Christi"}

def feriados_do_perfil(perfil):
    'As datas de `perfil.foro.feriados_locais`, como `date`. PURA.'








    if not isinstance(perfil, dict):
        return set()
    foro = perfil.get("foro")
    brutos = foro.get("feriados_locais") if isinstance(foro, dict) else None
    if not brutos:
        return set()
    fora = set()
    for bruto in brutos:
        try:
            fora.add(date.fromisoformat(str(bruto).strip()))
        except ValueError:
            raise ValueError(
                f"data invalida em foro.feriados_locais do perfil: '{bruto}' "
                f"(use AAAA-MM-DD). Corrija o perfil: ignorado, o feriado que voce declarou "
                f"contaria como dia util e o vencimento sairia de outro calendario."
            )
    return fora


def _perfil_do_ambiente():
    'O perfil resolvido, ou None. Nao e erro nao haver perfil: o CLI serve tambem a quem'

    try:
        import perfil_advogado as _pa
    except ImportError:
        return None
    try:
        caminho = _pa.resolver_caminho()
        return _pa.carregar(caminho) if caminho else None
    except Exception:
        return None


class Calendario:
    def __init__(self, extras=(), *, uf=None):

        if uf:
            raise ValueError(MSG_SEM_UF)
        self.extras=set(extras); self.conservador_ativo=False; self._cache={}
    def conservador(self):
        'Este calendário com os dias de `dias_conservadores` também como não úteis. Só a'


        derivado = Calendario(self.extras)
        derivado.conservador_ativo = True
        return derivado
    def fer(self, ano):
        if ano not in self._cache:
            dias = feriados(ano) | {e for e in self.extras if e.year == ano}
            if self.conservador_ativo:
                dias |= dias_conservadores(ano)
            self._cache[ano] = dias
        return self._cache[ano]
    def util(self, d):
        return d.weekday()<5 and d not in self.fer(d.year)
    def prox_util(self, d):
        while not self.util(d): d+=timedelta(1)
        return d
    def util_antes(self, d, n):
        while n>0:
            d-=timedelta(1)
            if self.util(d): n-=1
        return d








_SUSPENSAO_TRIBUNAL = frozenset()


def em_recesso(d):
    return (d.month==12 and d.day>=20) or (d.month==1 and d.day<=20) or d in _SUSPENSAO_TRIBUNAL


def janela_superior(d):
    """21 a 31/01: dias que a lei conta como úteis e que tribunal superior pode suspender."""
    return d.month == 1 and 21 <= d.day <= 31


def somar_meses(dia, meses):
    'Vencimento do prazo de `meses` meses contado de `dia`, o dia do começo (CC, art. 132,'






    total = dia.month - 1 + meses
    ano, mes = dia.year + total // 12, total % 12 + 1
    ultimo = calendar.monthrange(ano, mes)[1]
    if dia.day <= ultimo:
        return date(ano, mes, dia.day), True
    return date(ano, mes, ultimo) + timedelta(1), False


def contar_corridos_com_suspensao(ini, dias):
    'Vencimento de `dias` dias CORRIDOS a partir de `ini` (contado), sem contar os dias de 20/12'

    d, rest = ini, dias
    while True:
        if not em_recesso(d):
            rest -= 1
            if rest == 0:
                return d
        d += timedelta(1)


def contar_uteis(ini, dias, cal, suspender_recesso):
    'Vencimento de `dias` dias ÚTEIS a partir do termo inicial `ini` (contado se for útil).'



    d = cal.prox_util(ini); rest = dias; pulou_recesso = False
    while True:
        if suspender_recesso and em_recesso(d):
            pulou_recesso = True
            d = cal.prox_util(d + timedelta(1)); continue
        if cal.util(d):
            rest -= 1
            if rest == 0:
                break
        d = cal.prox_util(d + timedelta(1))
    return d, pulou_recesso


def calcular_vencimento(disponibilizacao, dias, contagem, cal, suspender_recesso=None):
    'Rota da DISPONIBILIZAÇÃO no DJEN, reutilizável por outros scripts (a triagem do'






    if dias <= 0:
        raise ValueError("dias deve ser >= 1")
    disp = disponibilizacao if isinstance(disponibilizacao, date) else date.fromisoformat(str(disponibilizacao))
    pub = cal.prox_util(disp + timedelta(1))
    ini = cal.prox_util(pub + timedelta(1))
    if contagem == "uteis":
        susp = True if suspender_recesso is None else bool(suspender_recesso)
        venc, _ = contar_uteis(ini, dias, cal, susp)
    elif contagem == "corridos":
        venc = ini + timedelta(dias - 1)
        if not cal.util(venc):
            venc = cal.prox_util(venc)
    else:
        raise ValueError("contagem deve ser uteis ou corridos")
    return {"disponibilizacao": disp, "publicacao": pub, "termo_inicial": ini, "vencimento": venc,
            "dias": dias, "contagem": contagem}
















DIAS_DE_CONSULTA_DOMICILIO = 10
UTEIS_APOS_CONFIRMACAO_CITACAO = 5


def termo_eletronico(cal, envio=None, consulta=None, confirmacao=None):
    'Termo inicial pelo Domicílio Judicial Eletrônico (`envio` e/ou `consulta`) ou pela citação'



    um = timedelta(1)
    if confirmacao is not None:
        d = confirmacao
        for _ in range(UTEIS_APOS_CONFIRMACAO_CITACAO):
            d = cal.prox_util(d + um)
        return {"curta": {"intimacao": None, "dia_do_comeco": d, "termo_inicial": d},
                "longa": {"intimacao": None, "dia_do_comeco": d, "termo_inicial": cal.prox_util(d + um)},
                "consulta_fora_do_prazo": False, "fora_por_leitura": {"curta": False, "longa": False},
                "sem_envio": False}
    if envio is None and consulta is None:
        raise ValueError("termo eletrônico sem data")
    if envio is not None and consulta is not None and consulta < envio:
        raise ValueError(f"a consulta ({consulta:%d/%m/%Y}) é anterior ao envio ({envio:%d/%m/%Y})")
    leituras, fora = {}, {}


    for nome, extra in (("curta", DIAS_DE_CONSULTA_DOMICILIO - 1), ("longa", DIAS_DE_CONSULTA_DOMICILIO)):
        fim = envio + timedelta(extra) if envio is not None else None
        if consulta is not None and (fim is None or consulta <= fim):
            intim, fora[nome] = cal.prox_util(consulta), False
        else:
            intim, fora[nome] = fim, consulta is not None
        comeco = cal.prox_util(intim + um)
        ini = comeco if nome == "curta" else cal.prox_util(comeco + um)
        leituras[nome] = {"intimacao": intim, "dia_do_comeco": comeco, "termo_inicial": ini,
                          "fim_da_consulta": fim}
    leituras.update(consulta_fora_do_prazo=any(fora.values()), fora_por_leitura=fora,
                    sem_envio=envio is None)
    return leituras


def _vencer_em_dias(ini, dias, contagem, cal, susp_uteis, susp_corr, decadencial):
    """Vencimento em dias pela mesma regra do `main()`; serve à leitura longa do termo eletrônico."""
    if contagem == "uteis":
        return contar_uteis(ini, dias, cal, susp_uteis)[0]
    venc = contar_corridos_com_suspensao(ini, dias) if susp_corr else ini + timedelta(dias - 1)
    return venc if decadencial or cal.util(venc) else cal.prox_util(venc)


def dias_uteis_entre(hoje, alvo, cal):
    """Dias úteis estritamente DEPOIS de `hoje` até `alvo` inclusive (negativo se já passou)."""
    if alvo >= hoje:
        n, d = 0, hoje
        while d < alvo:
            d += timedelta(1)
            if cal.util(d):
                n += 1
        return n
    n, d = 0, alvo
    while d < hoje:
        d += timedelta(1)
        if cal.util(d):
            n += 1
    return -n


def data_alvo(vencimento, margem, cal):
    'Data-alvo de protocolo: `margem` dias úteis antes do vencimento, contados no calendário'

    return cal.conservador().util_antes(vencimento, margem)


def dias_uteis_restantes(hoje, vencimento, cal):
    'Dias úteis depois de `hoje` até o vencimento, inclusive, no calendário conservador'




    n = dias_uteis_entre(hoje, vencimento, cal.conservador())
    return min(n, -1) if vencimento < hoje else n









_SEMANA = ["seg", "ter", "qua", "qui", "sex", "sáb", "dom"]
MOTIVO_SUSPENSAO_CIVEL = "suspensão dos prazos de 20/12 a 20/01 (CPC, art. 220; CLT, art. 775-A)"
MOTIVO_SUSPENSAO_PENAL = "suspensão dos prazos de 20/12 a 20/01 (CPP, art. 798-A)"
MOTIVO_SUSPENSAO_TRIBUNAL = "suspensão dos prazos do tribunal, conforme o ato informado pelo advogado"


def _motivos_do_dia(d, cal, origem_extras, motivos_informados, suspensao):
    """Por que `d` não conta, pelas mesmas fontes que `cal.util` e a suspensão usam."""
    motivos = []
    if d.weekday() == 5:
        motivos.append("sábado")
    elif d.weekday() == 6:
        motivos.append("domingo")
    if d in feriados(d.year):
        nome, lei = next((n, l) for m, dd, n, l in FERIADOS_NACIONAIS if (m, dd) == (d.month, d.day))
        motivos.append(f"feriado nacional de {nome} ({lei})")
    if d in cal.extras:
        nomeado = motivos_informados.get(d)


        for origem in dict.fromkeys(origem_extras.get(d) or ["feriado"]):
            if origem == "perfil":
                motivos.append("feriado local declarado no perfil do advogado")
            elif nomeado:
                motivos.append(f"{nomeado} (dia sem expediente informado pelo advogado)")
            else:
                motivos.append("dia sem expediente informado pelo advogado (feriado local, ponto "
                               "facultativo, suspensão de expediente ou indisponibilidade do "
                               "sistema, conforme o ato lido)")
    if suspensao and em_recesso(d):
        motivos.append(MOTIVO_SUSPENSAO_TRIBUNAL if d in _SUSPENSAO_TRIBUNAL else suspensao)
    return motivos


def detalhar_dias(cal, *, ini, venc, dias, contagem, susp_uteis=False, susp_corr=False,
                  decadencial=False, marcos=None, origem_extras=None, motivos_informados=None,
                  alvo=None):
    'O prazo dia a dia, do primeiro marco (ou do termo inicial) ao vencimento. PURA.'





    marcos = marcos or {}
    origem_extras = origem_extras or {}
    motivos_informados = motivos_informados or {}
    if contagem == "uteis":
        venc_contagem = contar_uteis(ini, dias, cal, susp_uteis)[0]
        final = venc_contagem
        suspensao = MOTIVO_SUSPENSAO_CIVEL if susp_uteis else None
    elif contagem == "corridos":
        venc_contagem = (contar_corridos_com_suspensao(ini, dias) if susp_corr
                         else ini + timedelta(dias - 1))
        final = (venc_contagem if decadencial or cal.util(venc_contagem)
                 else cal.prox_util(venc_contagem))
        suspensao = MOTIVO_SUSPENSAO_PENAL if susp_corr else None
    else:
        raise ValueError("contagem deve ser uteis ou corridos")
    if final != venc:
        raise ValueError(f"detalhamento_incoerente: a contagem do motor vence em {final:%d/%m/%Y} "
                         f"e o vencimento informado é {venc:%d/%m/%Y}")
    conta = (lambda d: cal.util(d) and not (susp_uteis and em_recesso(d))) if contagem == "uteis" \
        else (lambda d: not (susp_corr and em_recesso(d)))
    inicio = min([ini] + [d for d in marcos if d < ini])
    lista, n, ultimo, d = [], 0, None, inicio
    while d <= venc:
        situacao, papel = marcos.get(d, (None, None))
        item = {"data": d.isoformat(), "dia_semana": _SEMANA[d.weekday()], "situacao": None,
                "ordem": None, "motivos": [], "papel": papel, "vencimento": d == venc,
                "prorrogado_de": None, "conservador": None, "data_alvo": d == alvo,
                "sem_expediente": []}
        if d < ini:
            item["situacao"] = situacao or "antes_do_termo"
            if not cal.util(d):
                item["motivos"] = _motivos_do_dia(d, cal, origem_extras, motivos_informados, None)
        elif d <= venc_contagem:
            if conta(d) and n < dias:
                n += 1; ultimo = d
                item["situacao"], item["ordem"] = "contado", n


                if contagem == "corridos" and not cal.util(d):
                    item["sem_expediente"] = _motivos_do_dia(d, cal, origem_extras,
                                                             motivos_informados, None)
            else:
                item["situacao"] = "nao_contado"


                item["motivos"] = ([suspensao] if contagem == "corridos" else
                                   _motivos_do_dia(d, cal, origem_extras, motivos_informados,
                                                   suspensao))
        else:
            item["situacao"] = "vencimento" if d == venc else "prorrogacao"
            if d != venc:
                item["motivos"] = _motivos_do_dia(d, cal, origem_extras, motivos_informados, None)
        if d == venc and venc != venc_contagem:
            item["prorrogado_de"] = venc_contagem.isoformat()
        nome = _conservadores_nomeados(d.year).get(d)
        if nome and cal.util(d):
            onde = "na data-alvo e nos dias úteis restantes" if alvo else "nos dias úteis restantes"
            if contagem == "uteis":
                item["conservador"] = (f"{nome}: conta como dia útil no vencimento, porque não "
                                       f"foi informado como dia sem expediente; {onde} "
                                       f"(conjunto conservador) conta como não útil")
            elif d == venc_contagem and not decadencial:


                item["conservador"] = (f"{nome}: em dias corridos o dia conta de qualquer modo; "
                                       f"o vencimento não foi prorrogado porque o dia não foi "
                                       f"informado como dia sem expediente, e, se o foro não "
                                       f"teve expediente, passa ao dia útil seguinte")
        lista.append(item)
        d += timedelta(1)
    if n != dias or ultimo != venc_contagem:
        raise ValueError(f"detalhamento_incoerente: a lista contou {n} dia(s), até "
                         f"{ultimo:%d/%m/%Y}, e a contagem do motor tem {dias}, até "
                         f"{venc_contagem:%d/%m/%Y}" if ultimo else
                         "detalhamento_incoerente: a lista não contou nenhum dia")
    return {"termo_inicial": ini.isoformat(), "vencimento_da_contagem": venc_contagem.isoformat(),
            "vencimento": venc.isoformat(), "prazo_em_dias": dias, "contagem": contagem,
            "dias_contados": n, "dias": lista}


def linhas_dia_a_dia(det, corridos_referencia="CPC, art. 224, § 1º"):
    """O prazo dia a dia em texto, na ordem da lista de `detalhar_dias`."""
    br = lambda iso: date.fromisoformat(iso).strftime("%d/%m/%Y")
    linhas = ["— PRAZO DIA A DIA —",
              "  Mesmo calendário da contagem acima: feriados nacionais, dias sem expediente "
              "informados pelo advogado ou declarados no perfil e a suspensão aplicada. A base de "
              "calendário dos tribunais só confere a conta e não entra nesta lista."]
    for item in det["dias"]:
        s = item["situacao"]
        if s in ("excluido", "marco"):
            texto = item["papel"]
            if item["motivos"]:
                texto += " (" + "; ".join(item["motivos"]) + ")"
        elif s == "antes_do_termo":
            texto = "antes do termo inicial, não conta"
            if item["motivos"]:
                texto += ": " + "; ".join(item["motivos"])
        elif s == "contado":
            texto = f"dia {item['ordem']} contado"
            if det["contagem"] == "corridos" and item.get("sem_expediente"):
                texto += (" (em dias corridos conta mesmo sem expediente: "
                          + "; ".join(item["sem_expediente"]) + ")")
            if item["papel"]:
                texto += f"; {item['papel']}"
        elif s == "nao_contado":
            texto = "não conta: " + "; ".join(item["motivos"])
            if item["papel"]:
                texto = (f"{item['papel']}; {texto}; a contagem começa no primeiro dia seguinte "
                         f"que conta")
        elif s == "prorrogacao":
            texto = "prorrogação, dia sem expediente: " + "; ".join(item["motivos"])
        else:
            texto = "dia útil seguinte"
        if item["vencimento"]:
            texto += " ← VENCIMENTO"
            if item["prorrogado_de"]:
                texto += (f" (prorrogado de {br(item['prorrogado_de'])}, que caiu em dia sem "
                          f"expediente: {corridos_referencia})")
        if item["data_alvo"]:
            texto += " ← data-alvo de protocolo"
        linhas.append(f"  {br(item['data'])} {item['dia_semana']}  {texto}")
        if item["conservador"]:
            linhas.append(f"      nota: {item['conservador']}")
    linhas.append(f"  Dias contados na lista: {det['dias_contados']} de {det['prazo_em_dias']}; "
                  f"último dia contado: {br(det['vencimento_da_contagem'])}; vencimento: "
                  f"{br(det['vencimento'])}.")
    linhas.append("— FIM DO PRAZO DIA A DIA —")
    return linhas


def _datas_por_extenso(datas):
    """'a', 'a e b', 'a, b e c', em DD/MM/AAAA."""
    textos = [d.strftime("%d/%m/%Y") for d in datas]
    return textos[0] if len(textos) == 1 else ", ".join(textos[:-1]) + " e " + textos[-1]














def conferir_base(caminho, escopo, ini, venc, cal):
    'Confere o intervalo contra a base de camadas e devolve linhas de relato.'


    try:
        import calendario_camadas as cc
    except ImportError:
        return ["  base NAO consultada: `calendario_camadas.py` nao esta ao lado deste script "
                "(ele vive na skill dissero-orquestrador). O calculo acima nao depende dela."]
    try:
        base = cc.carregar(caminho)
    except Exception as erro:
        return ["  base NAO consultada: %s" % erro]
    problemas = cc.validar(base)
    if problemas:
        return ["  base INVALIDA, e por isso nao foi usada nem para avisar:"] + \
               ["    - %s" % p for p in list(problemas)[:5]]

    linhas = ["  base: %s" % (caminho or cc.CAMINHO_BASE_PADRAO),
              "  estado da base: %s | perguntas juridicas ainda em aberto: %s"
              % (base.get("estado"),
                 [p.get("id") for p in
                  ((base.get("pendencia_juridica") or {}).get("perguntas") or [])
                  if p.get("resposta") in (None, "")] or "nenhuma")]
    achou = False
    d = ini
    while d <= venc:
        try:
            res = cc.consultar(base, d, escopo or None)
        except Exception as erro:
            linhas.append("  %s: base nao respondeu (%s)" % (d.strftime("%d/%m/%Y"), erro))
            d += timedelta(1); continue
        nao_util_na_base = bool((res.get("efeitos") or {}).get("dia_nao_util"))
        rotulos = ", ".join(r.get("rotulo", "?") for r in
                            (res.get("efeitos") or {}).get("dia_nao_util", []))[:70]
        if nao_util_na_base and cal.util(d):
            achou = True
            linhas.append("  ! %s — a base diz DIA NAO UTIL (%s) e a contagem o tratou como util."
                          % (d.strftime("%d/%m/%Y"), rotulos))
            linhas.append("      o vencimento real não seria antes do calculado — erro conservador.")
        elif (d.weekday() < 5 and not cal.util(d) and not nao_util_na_base
              and d not in feriados(d.year)):
            achou = True
            linhas.append("  ! %s — a contagem o tratou como NAO UTIL e a base nao o registra."
                          % d.strftime("%d/%m/%Y"))
            linhas.append("      ATENCAO: o vencimento real seria ANTES do calculado — e assim "
                          "que se perde prazo. Confira o dia antes de protocolar.")
        d += timedelta(1)
    if not achou:
        linhas.append("  sem divergencia entre a contagem e a base, no intervalo conferido.")
    return linhas

def main():
    ap=argparse.ArgumentParser(add_help=True)


    TERMOS=("disponibilizacao","publicacao","intimacao","inicio","confirmacao_citacao",
            "envio_domicilio","consulta_domicilio")
    AJUDA_TERMOS={
        "envio_domicilio":"envio ao Domicílio Judicial Eletrônico (AAAA-MM-DD). Vale para intimação; "
                          "para citação pelo Domicílio não há intimação automática (sem confirmação em "
                          "3 dias úteis, a citação se faz por outro meio: CPC, art. 246, § 1º-A): use "
                          "--confirmacao-citacao",
        "consulta_domicilio":"consulta ao teor no Domicílio Judicial Eletrônico (intimação; AAAA-MM-DD)",
        "confirmacao_citacao":"confirmação do recebimento da citação eletrônica (CPC, art. 231, IX); é o "
                              "único termo da citação pelo Domicílio",
    }
    for k in TERMOS: ap.add_argument("--"+k.replace("_","-"),help=AJUDA_TERMOS.get(k))
    u=ap.add_mutually_exclusive_group(required=True)
    u.add_argument("--dias",type=int,help="prazo em dias, contado pela --contagem")
    u.add_argument("--meses",type=int,
                   help="prazo em meses, de data a data (CC, art. 132, § 3º): vence no dia de "
                        "igual número ao do dia do começo; sem ele, no dia seguinte")
    u.add_argument("--anos",type=int,help="prazo em anos, de data a data, como --meses")
    ap.add_argument("--contagem",choices=("uteis","corridos"),help="obrigatória com --dias")
    ap.add_argument("--dobro",action="store_true"); ap.add_argument("--sem-suspensao",action="store_true")
    ap.add_argument("--suspende-recesso",action="store_true",
                    help="no processo penal, suspende a contagem corrida de 20/12 a 20/01 (CPP, "
                         "art. 798-A), depois de o advogado confirmar que não há exceção (réu "
                         "preso, Lei Maria da Penha, medida urgente)")
    ap.add_argument("--suspensao-tribunal-ate",metavar="AAAA-01-DD",
                    help="o tribunal suspende os prazos além de 20/01, até esta data (21 a 31 de "
                         "janeiro), pelo ato dele: no STJ, 2027-01-31 (Portaria STJ/GP 1.038/2026). "
                         "Os dias não contam, como os do CPC, art. 220; a publicação no DJEN segue "
                         "nos dias úteis. Vale para --dias com --contagem uteis")
    ap.add_argument("--decadencial",action="store_true")
    ap.add_argument("--prescricional",action="store_true",
                    help="prazo prescricional (material), em --meses ou --anos, sem margem D-2")
    ap.add_argument("--feriado",action="append",default=[])
    ap.add_argument("--margem",type=int,default=2)
    ap.add_argument("--registrar",metavar="ARQUIVO",
                    help="grava o resultado em JSON (gerado_por calcular_prazo.py): é o artefato que a "
                         "fase `prazo` do estado_peca.py exige")
    ap.add_argument("--hoje",metavar="AAAA-MM-DD",
                    help="data de referência dos dias úteis restantes (padrão: a data do sistema)")

    ap.add_argument("--uf",help=argparse.SUPPRESS)
    ap.add_argument("--calendario",nargs="?",const="",
                    help="MODO AVISO: confere o resultado contra a base de camadas e RELATA "
                         "divergencia; NAO muda o calculo. Sem valor, usa a base padrao do "
                         "plugin, que traz o art. 62 da Lei 5.010/66 para a esfera federal só "
                         "para conferência: essa camada é consultiva e não muda a conta, e o dia "
                         "sem expediente entra por --feriado, lido no ato do tribunal que o "
                         "índice da AASP aponta. Com valor, usa o arquivo indicado.")
    ap.add_argument("--detalhar",action="store_true",
                    help="lista o prazo dia a dia, da ciência ao vencimento: o dia do começo "
                         "excluído, cada dia contado com o número de ordem, cada dia que não "
                         "conta com o motivo e a prorrogação. Só acrescenta: o cálculo não muda. "
                         "Com --registrar, a lista vai também no JSON (dia_a_dia). Vale para "
                         "--dias")
    ap.add_argument("--motivo",action="append",default=[],metavar="AAAA-MM-DD=TEXTO",
                    help="com --detalhar, nomeia o motivo de um dia informado com --feriado (ex.: "
                         "indisponibilidade do sistema, pela certidão do tribunal). Não muda a "
                         "contagem")
    ap.add_argument("--escopo",action="append",default=[],metavar="NIVEL=VALOR",
                    help="escopo da consulta a base, ex.: tribunal=TRT-15 (repetivel)")
    ap.add_argument("--processo",metavar="CNJ",
                    help="numero CNJ do processo: preenche `esfera` e `tribunal` do escopo a "
                         "partir do proprio numero (Res. CNJ 65/2008). NAO substitui --escopo "
                         "informado a mao, que sempre vence. Nao altera a contagem.")
    a=ap.parse_args()
    global _SUSPENSAO_TRIBUNAL
    _SUSPENSAO_TRIBUNAL = frozenset()
    if a.uf is not None: sys.exit(f"ERRO: {MSG_SEM_UF}")
    if a.suspensao_tribunal_ate is not None:
        try:
            fim_trib=date.fromisoformat(a.suspensao_tribunal_ate)
        except ValueError:
            fim_trib=None
        if fim_trib is None or not janela_superior(fim_trib):
            sys.exit(f"ERRO (suspensao_tribunal_fora_da_janela): --suspensao-tribunal-ate espera uma "
                     f"data de 21 a 31 de janeiro, AAAA-01-DD (recebido: '{a.suspensao_tribunal_ate}'). "
                     f"A suspensão de 20/12 a 20/01 do CPC, art. 220, já está no cálculo.")
        if a.dias is None or a.contagem!="uteis":
            sys.exit("ERRO (suspensao_tribunal_contagem): --suspensao-tribunal-ate vale para prazo em "
                     "--dias com --contagem uteis, a contagem que a suspensão do CPC, art. 220, alcança.")
        if a.sem_suspensao or a.decadencial:
            sys.exit("ERRO (suspensao_tribunal_conflito): --suspensao-tribunal-ate prolonga a suspensão "
                     "de 20/12 a 20/01; não combina com --sem-suspensao nem com --decadencial, que "
                     "contam sem ela.")
        _SUSPENSAO_TRIBUNAL = frozenset(date(fim_trib.year,1,21)+timedelta(i)
                                        for i in range(fim_trib.day-20))
    dados=[k for k in TERMOS if getattr(a,k)]
    grupos={("envio_domicilio" if k=="consulta_domicilio" else k) for k in dados}
    if not grupos:
        sys.exit("ERRO: informe o termo inicial: --disponibilizacao, --publicacao, --intimacao, --inicio, "
                 "--confirmacao-citacao ou --envio-domicilio/--consulta-domicilio.")
    if len(grupos)>1:
        sys.exit("ERRO: informe um termo inicial só (o envio e a consulta do Domicílio contam como um); "
                 f"recebidos: {', '.join('--'+k.replace('_','-') for k in dados)}.")
    eletronico=bool(grupos & {"confirmacao_citacao","envio_domicilio"})
    if eletronico and a.dias is None:
        sys.exit("ERRO: o termo do Domicílio Judicial Eletrônico e o da citação eletrônica valem com "
                 "--dias; prazo em meses ou anos conta de data a data.")
    if a.prescricional and a.decadencial:
        sys.exit("ERRO: --prescricional e --decadencial são regimes diferentes; use um só.")
    if a.prescricional and a.dias is not None:
        sys.exit("ERRO: --prescricional conta de data a data, em --meses ou --anos, e não em --dias.")
    if a.dias is not None:
        if a.dias<=0: sys.exit(f"ERRO: --dias deve ser >= 1 (recebido: {a.dias}).")
        if a.contagem is None: sys.exit("ERRO: --contagem uteis|corridos é obrigatória com --dias.")
        em_meses=None
    else:

        opcao,valor=("--meses",a.meses) if a.meses is not None else ("--anos",a.anos)
        if valor<=0: sys.exit(f"ERRO: {opcao} deve ser >= 1 (recebido: {valor}).")
        if a.contagem=="uteis":
            sys.exit(f"ERRO: prazo em meses ou anos conta de data a data (CC, art. 132, § 3º), "
                     f"e não em dias úteis. Tire --contagem uteis.")
        if a.dobro:
            sys.exit("ERRO: --dobro vale para prazo em dias. Confira na lei se o prazo em meses "
                     "ou anos é dobrado e informe-o já dobrado.")
        if a.suspende_recesso:
            sys.exit("ERRO: --suspende-recesso vale para prazo em dias corridos. Prazo em meses "
                     "ou anos corre de data a data.")
        em_meses=a.meses if a.meses is not None else 12*a.anos
    def _data(s,rotulo):
        try: return date.fromisoformat(s)
        except ValueError: sys.exit(f"ERRO: data invalida em {rotulo}: '{s}' (use AAAA-MM-DD).")
    hoje=_data(a.hoje,"--hoje") if a.hoje else date.today()



    try:
        do_perfil = feriados_do_perfil(_perfil_do_ambiente())
    except ValueError as erro:
        sys.exit(f"ERRO: {erro}")
    try:
        cal=Calendario(set(_data(f,"--feriado") for f in a.feriado)|do_perfil)
    except ValueError as erro:
        sys.exit(f"ERRO: {erro}")

    motivos_informados={}
    if a.motivo and not a.detalhar:
        sys.exit("ERRO (motivo_sem_detalhar): --motivo nomeia, na lista do --detalhar, um dia "
                 "informado com --feriado; use-o junto com --detalhar.")
    if a.detalhar:
        if em_meses is not None:
            sys.exit("ERRO (detalhar_em_meses): --detalhar lista os dias de prazo em --dias. Prazo "
                     "em meses ou anos conta de data a data (CC, art. 132, § 3º), e não dia a dia.")
        informados_cli={date.fromisoformat(f) for f in a.feriado}
        for par in a.motivo:
            data_txt,_,texto=par.partition("=")
            try:
                dia_m=date.fromisoformat(data_txt.strip())
            except ValueError:
                dia_m=None
            if dia_m is None or not texto.strip():
                sys.exit(f"ERRO (motivo_invalido): --motivo espera AAAA-MM-DD=TEXTO (recebido: '{par}').")
            if dia_m not in informados_cli:
                sys.exit(f"ERRO (motivo_sem_feriado): {dia_m:%d/%m/%Y} não foi informado com --feriado. "
                         f"--motivo só nomeia um dia que já entrou na contagem por --feriado.")
            if dia_m in motivos_informados:
                sys.exit(f"ERRO (motivo_repetido): {dia_m:%d/%m/%Y} recebeu --motivo mais de uma vez. "
                         f"Dê um só texto por dia; se forem dois motivos, junte-os no mesmo texto.")
            motivos_informados[dia_m]=texto.strip()
    dias=(a.dias*2 if a.dobro else a.dias) if em_meses is None else None
    cadeia=[]; termo=None; venc_longo=None; marcos={}


    if a.disponibilizacao:
        disp=_data(a.disponibilizacao,"--disponibilizacao")
        pub=cal.prox_util(disp+timedelta(1)); cadeia.append(f"Disponibilização DJEN/DJe: {disp:%d/%m/%Y}")
        cadeia.append(f"Considerado PUBLICADO no 1º dia útil seguinte: {pub:%d/%m/%Y} (Lei 11.419, art. 4º, §3º)")
        ini=cal.prox_util(pub+timedelta(1)); cadeia.append(f"Termo inicial (1º dia útil após a publicação): {ini:%d/%m/%Y} (CPC art. 224, §§2º-3º)")
        comeco=pub
        marcos={disp:("marco","disponibilização no Diário da Justiça eletrônico: não conta"),
                pub:("excluido","publicação (1º dia útil seguinte à disponibilização): dia do começo, excluído (CPC, art. 224, §§ 2º e 3º)")}
    elif a.publicacao:
        pub=_data(a.publicacao,"--publicacao"); cadeia.append(f"Publicação: {pub:%d/%m/%Y}")
        ini=cal.prox_util(pub+timedelta(1)); cadeia.append(f"Termo inicial (1º dia útil seguinte): {ini:%d/%m/%Y}")
        comeco=pub
        marcos={pub:("excluido","publicação: dia do começo, excluído (CPC, art. 224, § 3º)")}
    elif a.intimacao:
        itm=_data(a.intimacao,"--intimacao"); cadeia.append(f"Intimação/ciência: {itm:%d/%m/%Y} (exclui-se o dia do começo)")
        if a.decadencial:
            ini=itm+timedelta(1); cadeia.append(f"Termo inicial: {ini:%d/%m/%Y} (decadência corre mesmo em dia não útil)")
        else:
            ini=cal.prox_util(itm+timedelta(1)); cadeia.append(f"Termo inicial: {ini:%d/%m/%Y} (CPC 224 §1º / Súmula 310-STF)")
        comeco=itm


        marcos={itm:("excluido","intimação: dia do começo, excluído (decadência corre mesmo em dia não útil)"
                     if a.decadencial else
                     "intimação: dia do começo, excluído (CPC, art. 224; CPP, art. 798, § 1º)")}
    elif a.inicio:
        ini=_data(a.inicio,"--inicio"); cadeia.append(f"Termo inicial informado: {ini:%d/%m/%Y}")
        comeco=ini-timedelta(1)
    else:
        env=_data(a.envio_domicilio,"--envio-domicilio") if a.envio_domicilio else None
        con=_data(a.consulta_domicilio,"--consulta-domicilio") if a.consulta_domicilio else None
        conf=_data(a.confirmacao_citacao,"--confirmacao-citacao") if a.confirmacao_citacao else None
        try:
            termo=termo_eletronico(cal,envio=env,consulta=con,confirmacao=conf)
        except ValueError as erro:
            sys.exit(f"ERRO: {erro}.")
        curta,longa=termo["curta"],termo["longa"]
        if conf:
            cadeia.append(f"Confirmação do recebimento da citação eletrônica: {conf:%d/%m/%Y}")
            cadeia.append(f"Dia do começo (5º dia útil seguinte à confirmação): {curta['dia_do_comeco']:%d/%m/%Y} (CPC art. 231, IX)")
        else:
            if env: cadeia.append(f"Envio ao Domicílio Judicial Eletrônico: {env:%d/%m/%Y}")
            if con: cadeia.append(f"Consulta ao teor no Domicílio: {con:%d/%m/%Y}")
            origem=("consulta" if con and not termo["fora_por_leitura"]["curta"] else
                    "fim dos 10 dias corridos, intimação automática; a consulta veio depois" if con else
                    "fim dos 10 dias corridos sem consulta, intimação automática")
            cadeia.append(f"Intimação ({origem}): {curta['intimacao']:%d/%m/%Y} (Lei 11.419, art. 5º, §§ 1º a 3º; "
                          f"Res. CNJ 455/2022, art. 20, §§ 1º e 4º)")
            cadeia.append(f"Dia do começo (dia útil seguinte à intimação): {curta['dia_do_comeco']:%d/%m/%Y} (CPC art. 231, V)")
        ini=curta["termo_inicial"]
        for dia_m,papel_m in ((env,"envio ao Domicílio Judicial Eletrônico"),(con,"consulta ao teor no Domicílio"),
                              (curta["intimacao"],"intimação (Lei 11.419, art. 5º)"),
                              (conf,"confirmação do recebimento da citação eletrônica")):
            if dia_m is not None and dia_m<ini:
                antes=marcos.get(dia_m,("marco",None))[1]
                marcos[dia_m]=("marco",f"{antes}; {papel_m}" if antes else papel_m)
        marcos[ini]=(None,"dia do começo do CPC, art. 231 (termo inicial na leitura mais curta)")
        cadeia.append(f"Termo inicial, leitura mais curta (o dia do começo já é o 1º dia contado): {ini:%d/%m/%Y}")
        comeco=ini-timedelta(1)
    if a.dobro: cadeia.append(f"Prazo em DOBRO: {a.dias} → {dias} dias")

    susp_uteis = (a.contagem=="uteis") and not a.sem_suspensao and not a.decadencial
    susp_corr  = (a.contagem=="corridos") and a.suspende_recesso and not a.decadencial
    avisos=[]; a_conferir=False



    if not a.feriado and not do_perfil:
        avisos.append("feriados ESTADUAIS e MUNICIPAIS NÃO foram verificados: o perfil não tem "
                      "foro.feriados_locais e nenhum --feriado foi informado. Se a comarca ou o "
                      "estado teve feriado no período, o vencimento real nunca é antes do calculado "
                      "e protocolar na data acima nunca é chegar tarde, mas a conta não é a do "
                      "tribunal. Leia o ato do tribunal (consultar_calendario_aasp.py) e "
                      "recalcule com --feriado.")
    if em_meses is not None:
        unidade=(f"{a.meses} {'MÊS' if a.meses==1 else 'MESES'}" if a.meses is not None
                 else f"{a.anos} {'ANO' if a.anos==1 else 'ANOS'}")
        venc,igual=somar_meses(comeco,em_meses)
        cadeia.append(f"Contagem: {unidade} de data a data a partir de {comeco:%d/%m/%Y} (CC art. 132, § 3º)")
        if igual:
            cadeia.append(f"Vence no dia de igual número: {venc:%d/%m/%Y}")
        else:
            cadeia.append(f"Sem o dia {comeco.day} no mês do vencimento: vence no dia seguinte, {venc:%d/%m/%Y}")
        if a.decadencial:
            avisos.append("prazo DECADENCIAL: sem prorrogação garantida do vencimento — protocolar ANTES")
        elif not cal.util(venc):
            v2=cal.prox_util(venc); cadeia.append(f"Vencimento em dia sem expediente ({venc:%d/%m/%Y}) → prorrogado: {v2:%d/%m/%Y} (CC art. 132, § 1º; na rescisória, CPC art. 975, § 1º)"); venc=v2
    elif a.contagem=="uteis":
        venc, pulou_recesso = contar_uteis(ini, dias, cal, susp_uteis)
        if pulou_recesso and _SUSPENSAO_TRIBUNAL:
            fim_t=max(_SUSPENSAO_TRIBUNAL)
            cadeia.append(f"Contagem: {dias} dias ÚTEIS (suspensão 20/12–20/01 aplicada — CPC 220/CLT 775-A — "
                          f"e, informada pelo advogado, a do tribunal até {fim_t:%d/%m/%Y})")
        else:
            cadeia.append(f"Contagem: {dias} dias ÚTEIS"+(" (suspensão 20/12–20/01 aplicada — CPC 220/CLT 775-A)" if pulou_recesso else ""))

        if susp_uteis and not _SUSPENSAO_TRIBUNAL and any(
                janela_superior(ini+timedelta(i)) for i in range((venc-ini).days+1)):
            a_conferir=True
            avisos.append("VENCIMENTO A CONFERIR SE O PROCESSO ESTÁ EM TRIBUNAL SUPERIOR: a contagem "
                          "passou por dias de 21 a 31 de janeiro, que o CPC, art. 220, conta como úteis, "
                          "mas tribunal superior pode suspender os prazos até 31/01 (o STJ, de 20/12/2026 "
                          "a 31/01/2027, pela Portaria STJ/GP 1.038/2026; em outro ano ou tribunal, confira "
                          "o ato dele). Nesse tribunal, o vencimento acima sai MAIS CEDO que o real: "
                          "protocolar nele nunca é chegar tarde, mas ele não serve para afirmar que um ato "
                          "da outra parte foi fora do prazo. Recalcule com --suspensao-tribunal-ate "
                          "e a data final do ato (no STJ, 2027-01-31).")
    else:
        if susp_corr:
            venc=contar_corridos_com_suspensao(ini, dias)
            cadeia.append(f"Contagem: {dias} dias CORRIDOS com suspensão 20/12–20/01 (CPP art. 798-A; sem exceção, confirmado pelo advogado)")
        else:
            venc=ini+timedelta(dias-1)
            rotulo = "decadencial — Lei/CC" if a.decadencial else "CPP art. 798"
            cadeia.append(f"Contagem: {dias} dias CORRIDOS ({rotulo})")




            if not a.decadencial and any(em_recesso(ini+timedelta(i)) for i in range(dias)):
                ref=contar_corridos_com_suspensao(ini, dias)
                if not cal.util(ref): ref=cal.prox_util(ref)
                avisos.append("a contagem corrida atravessa 20/12–20/01. Se o prazo é do processo "
                              "penal, o CPP, art. 798-A (Lei 14.365/2022), suspende o prazo de "
                              "20/12 a 20/01, salvo nos processos de réu preso vinculados à prisão, "
                              "nos procedimentos da Lei Maria da Penha (Lei 11.340/2006) e nas "
                              "medidas urgentes por despacho fundamentado do juízo. O vencimento "
                              "acima, sem a suspensão, é o que vale até o advogado confirmar que não "
                              "há exceção. Confirmado, recalcule com --suspende-recesso. Vencimento "
                              f"com a suspensão, só como referência: {ref:%d/%m/%Y}.")
        if a.decadencial:
            avisos.append("prazo DECADENCIAL: sem suspensão e sem prorrogação garantida do vencimento — protocolar ANTES")
        elif not cal.util(venc):
            v2=cal.prox_util(venc); cadeia.append(f"Vencimento em dia sem expediente ({venc:%d/%m/%Y}) → prorrogado: {v2:%d/%m/%Y} (CPP 798 §3º / CPC 224 §1º)"); venc=v2
    cadeia.append(f"VENCIMENTO LEGAL: {venc:%d/%m/%Y} ({['seg','ter','qua','qui','sex','sáb','dom'][venc.weekday()]})")
    if termo is not None:
        longa=termo["longa"]
        venc_longo=_vencer_em_dias(longa["termo_inicial"],dias,a.contagem,cal,susp_uteis,susp_corr,a.decadencial)
        fora=termo["fora_por_leitura"]
        fim_dos_dez=lambda: (f"o fim dos 10 dias corridos sai {curta['intimacao']:%d/%m/%Y} contando o dia do "
                             f"envio e {longa['intimacao']:%d/%m/%Y} sem contá-lo; a leitura longa usa o segundo.")
        if termo["sem_envio"] or a.confirmacao_citacao or (fora["curta"] != fora["longa"]):
            envio_lido=""
        elif not a.consulta_domicilio:
            envio_lido=" Sem consulta, "+fim_dos_dez()
        elif fora["curta"]:
            envio_lido=" Como a consulta passou desse prazo, "+fim_dos_dez()
        else:
            envio_lido=""
        avisos.append("há duas leituras do termo inicial. Na leitura mais longa, o dia do começo do CPC, "
                      "art. 231, fica fora da contagem (art. 224), e o prazo começa em "
                      f"{longa['termo_inicial']:%d/%m/%Y}, com vencimento em {venc_longo:%d/%m/%Y}.{envio_lido} "
                      "O vencimento acima é o da leitura mais curta, que protege o prazo nas duas; a longa "
                      "só vale por decisão do advogado.")
        if fora["curta"] and fora["longa"]:
            avisos.append("a consulta informada é posterior aos 10 dias corridos do envio nas duas leituras: a "
                          "intimação foi automática no fim desse prazo, e é dela que o prazo conta (Lei 11.419, "
                          "art. 5º, § 3º).")
        elif fora["curta"]:
            avisos.append(f"a consulta informada ({con:%d/%m/%Y}) "
                          f"está fora dos 10 dias na leitura curta, que conta o dia do envio (fim em "
                          f"{curta['fim_da_consulta']:%d/%m/%Y}), e dentro deles na leitura longa, que não o conta (fim em "
                          f"{longa['fim_da_consulta']:%d/%m/%Y}). Na curta, a intimação foi automática em "
                          f"{curta['intimacao']:%d/%m/%Y} (Lei 11.419, art. 5º, § 3º); na longa, foi na consulta, em "
                          f"{longa['intimacao']:%d/%m/%Y} (art. 5º, § 1º). O vencimento acima é o da curta.")
        if not a.confirmacao_citacao:
            avisos.append("o termo do Domicílio Judicial Eletrônico calculado aqui vale para intimação. Na "
                          "citação pelo Domicílio não há intimação automática: sem confirmação do recebimento "
                          "em 3 dias úteis, a citação se faz por outro meio (CPC, art. 246, § 1º-A; Res. CNJ "
                          "455/2022, art. 20, § 3º); a pessoa jurídica de direito público que não consulta em 10 dias "
                          "corridos do envio se considera citada no término deles (art. 20, § 3º-A). Citação "
                          "confirmada se calcula com --confirmacao-citacao.")
        if termo["sem_envio"]:
            avisos.append("sem a data do envio ao Domicílio, a janela de 10 dias corridos não foi conferida. "
                          "Se a consulta passou dela, a intimação foi automática antes e o vencimento real é "
                          "anterior ao calculado: confira a data do envio no Domicílio e recalcule com "
                          "--envio-domicilio.")
    alvo_reg=None
    if a.prescricional:
        avisos.append("prazo PRESCRICIONAL (material): sem margem de protocolo D-2. Vence no dia "
                      "legal acima; distribua antes dele.")



        avisos.append(NOTA_AVISO_INDENIZADO)
    elif a.decadencial:
        avisos.append("prescrição não é decadência: prazo prescricional vai com --prescricional "
                      "(em --meses ou --anos), e não com --decadencial. Este cálculo saiu como "
                      "DECADENCIAL.")
    if a.margem>0 and not a.decadencial and not a.prescricional:
        alvo=data_alvo(venc,a.margem,cal)
        if alvo < ini:

            cadeia.append(f"DATA-ALVO DE PROTOCOLO: prazo curto ({f'{dias}d' if em_meses is None else unidade.lower()}) — margem D-{a.margem} cairia antes do início ({ini:%d/%m/%Y}); proteja o vencimento {venc:%d/%m/%Y} e protocole o quanto antes")
        else:
            cadeia.append(f"DATA-ALVO DE PROTOCOLO (D-{a.margem} úteis): {alvo:%d/%m/%Y}")
            alvo_reg=alvo

            conservador=cal.conservador()
            tirados=[d for d in (alvo+timedelta(i) for i in range(1,(venc-alvo).days))
                     if cal.util(d) and not conservador.util(d)]
            if tirados:
                cadeia.append(f"  Na margem, {_datas_por_extenso(tirados)} não "
                              f"{'conta' if len(tirados)==1 else 'contam'} como "
                              f"{'útil' if len(tirados)==1 else 'úteis'} (conjunto conservador, "
                              f"ver a cobertura).")


    restam=dias_uteis_restantes(hoje, venc, cal)
    cadeia.append(f"Dias úteis restantes (calendário conservador): {restam} (de {hoje:%d/%m/%Y} ao vencimento)")
    if restam < 0:
        cadeia.append("VENCIDO: o vencimento é anterior à data de referência. Leve ao advogado antes de qualquer outra etapa.")
    elif restam <= UTEIS_PARA_URGENTE:
        cadeia.append(f"URGENTE: faltam {UTEIS_PARA_URGENTE} dias úteis ou menos. Priorize a peça sobre qualquer outra etapa.")
    det=None
    if a.detalhar:
        origem_extras={}
        for f in a.feriado: origem_extras.setdefault(date.fromisoformat(f),[]).append("feriado")
        for f in sorted(do_perfil): origem_extras.setdefault(f,[]).append("perfil")
        try:
            det=detalhar_dias(cal,ini=ini,venc=venc,dias=dias,contagem=a.contagem,
                              susp_uteis=susp_uteis,susp_corr=susp_corr,decadencial=a.decadencial,
                              marcos=marcos,origem_extras=origem_extras,
                              motivos_informados=motivos_informados,alvo=alvo_reg)
        except ValueError as erro:
            codigo,_,resto=str(erro).partition(": ")
            sys.exit(f"ERRO ({codigo}): {resto or codigo}")
    for c in cadeia: print(c)
    for w in avisos: print(f"⚠ AVISO: {w}")
    if det is not None:
        referencia=("CPP, art. 798, § 3º; CPC, art. 224, § 1º" if a.contagem=="corridos"
                    else "CPC, art. 224, § 1º")
        for linha in linhas_dia_a_dia(det,referencia): print(linha)



    conf_linhas=None
    if a.calendario is not None:
        conf_linhas=[]
        escopo={}



        if a.processo:
            try:
                import numero_cnj as ncnj
                comp = ncnj.componentes(a.processo)
            except ImportError:
                comp = None
                conf_linhas.append("  aviso: `numero_cnj.py` nao esta ao lado deste script; "
                      "--processo ignorado.")
            if comp is None:
                conf_linhas.append(f"  aviso: '{a.processo}' nao tem forma de numero CNJ; "
                      f"--processo ignorado.")
            else:
                if comp.get("esfera"):
                    escopo["esfera"]=comp["esfera"]
                origem=comp.get("tribunal_origem") or []
                if len(origem)==1:
                    escopo["tribunal"]=origem[0]
                elif len(origem)>1:
                    conf_linhas.append(f"  aviso: o codigo do tribunal e AMBIGUO ({', '.join(origem)}); "
                          f"informe --escopo tribunal=... para desempatar.")
                if not comp.get("valido"):
                    conf_linhas.append(f"  aviso: o digito verificador do numero NAO fecha "
                          f"(seria {comp.get('dv_correto')}) — escopo derivado assim mesmo, "
                          f"mas confira o numero.")
        for par in a.escopo:
            if "=" not in par: sys.exit(f"ERRO: --escopo espera NIVEL=VALOR (recebido: '{par}').")
            nivel,valor=par.split("=",1); escopo[nivel.strip()]=valor.strip()
        conf_linhas.append("— CONFERÊNCIA CONTRA A BASE DE CALENDÁRIO (modo AVISO) —")
        conf_linhas.append("  O cálculo acima NÃO foi alterado por esta conferência.")
        conf_linhas.extend(conferir_base(a.calendario or None,escopo,ini,venc,cal))
    if a.registrar:


        reg={"gerado_por":"calcular_prazo.py","formato":1,"termo_inicial":ini.isoformat(),
             "vencimento_legal":venc.isoformat(),
             "vencimento_leitura_longa":venc_longo.isoformat() if venc_longo else None,"data_alvo_D2":alvo_reg.isoformat() if alvo_reg else None,
             "margem_uteis":0 if a.prescricional else a.margem,"decadencial":bool(a.decadencial),
             "prescricional":bool(a.prescricional),
             "natureza":"prescricional" if a.prescricional else ("decadencial" if a.decadencial else "processual"),
             "dias_uteis_restantes":restam,
             "urgente":0<=restam<=UTEIS_PARA_URGENTE,"vencido":restam<0,"referencia":hoje.isoformat(),
             "cadeia":cadeia,"avisos":avisos,"argumentos":sys.argv[1:],
             "vencimento_a_conferir":a_conferir,
             "suspensao_tribunal_ate":max(_SUSPENSAO_TRIBUNAL).isoformat() if _SUSPENSAO_TRIBUNAL else None,
             "conferencia_calendario":conf_linhas,
             "cobertura":COBERTURA.strip().split("\n")}
        if det is not None:
            reg["dia_a_dia"]=det
        with open(a.registrar,"w",encoding="utf-8") as fh:
            fh.write(json.dumps(reg,ensure_ascii=False,indent=2))
        print(f"Resultado registrado em {a.registrar} (artefato da fase prazo).")
    if conf_linhas is not None:
        print()
        for linha in conf_linhas: print(linha)
    print(COBERTURA)
    print("Conferência final da intimação no DJEN e responsabilidade pelo protocolo: do advogado.")
if __name__=="__main__": main()
