#!/usr/bin/env python3
# -*- coding: utf-8 -*-
'metricas_pecas.py — o ganho do uso, medido peça a peça e semana a semana.'





























































import argparse
import datetime
import difflib
import hashlib
import html
import json
import os
import re
import statistics
import sys
import zipfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from shell_seguro import citar as _citar, codigo as _codigo

NOME_ESTADO = "PECA_STATE.json"
NOME_METRICAS = "METRICAS.jsonl"
PASTA_VERSOES = "_versoes"
TIPO_ERRO = "erro_pos_protocolo"
TIPO_REESCRITA = "reescrita"
TIPO_FALHA = "falha"
TIPO_RETESTE = "reteste"
RESULTADOS_RETESTE = ("resolvida", "persiste")



PULAR = {PASTA_VERSOES, ".git", "__pycache__", "node_modules"}




def _data_hora(valor):
    'Converte o texto de uma marca de tempo em datetime com fuso (UTC se vier sem fuso).'


    if not isinstance(valor, str) or not valor.strip():
        return None
    t = valor.strip()
    if t.endswith(("Z", "z")):
        t = t[:-1] + "+00:00"
    try:
        d = datetime.datetime.fromisoformat(t)
    except ValueError:
        try:
            d = datetime.datetime.combine(datetime.date.fromisoformat(t[:10]), datetime.time())
        except ValueError:
            return None
    if d.tzinfo is None:
        d = d.replace(tzinfo=datetime.timezone.utc)
    return d


def _semana(d):
    """Semana ISO no formato AAAA-Www (a semana começa na segunda)."""
    ano, sem, _ = d.isocalendar()
    return f"{ano}-W{sem:02d}"


def _lista(v):
    return v if isinstance(v, list) else []


def _dic(v):
    return v if isinstance(v, dict) else {}




def _ler_json(caminho):
    try:
        with open(caminho, "rb") as fh:
            dado = json.loads(fh.read().decode("utf-8-sig"))
    except (OSError, ValueError, UnicodeDecodeError):
        return None
    return dado if isinstance(dado, dict) else None


def _marcas(st):
    'As marcas de tempo de um estado que podem marcar o início. Ficam de fora as da própria'


    vals = [st.get("atualizado"), st.get("canonico_em")]
    for nome, reg in _dic(st.get("fases")).items():
        if nome != "entrega":
            vals.append(_dic(reg).get("concluida_em"))
    for chave in ("reaberturas", "reinicios", "correcoes_modo"):
        vals.extend(_dic(e).get("em") for e in _lista(st.get(chave)))
    return [d for d in (_data_hora(v) for v in vals) if d is not None]


def _versoes(pasta_estado):
    """Estados guardados em `_versoes/` ao lado do PECA_STATE (recomeços do zero)."""
    pasta = os.path.join(pasta_estado, PASTA_VERSOES)
    try:
        nomes = sorted(os.listdir(pasta))
    except OSError:
        return []
    out = []
    for n in nomes:
        if n.startswith("PECA_STATE") and n.endswith(".json"):
            st = _ler_json(os.path.join(pasta, n))
            if st is not None:
                out.append(st)
    return out


def _fim(st):
    """(datetime do fim, situação). Situação: final, minuta_com_pendencias ou em_andamento."""
    recibos = [_dic(e) for e in _lista(st.get("entregas")) if not _dic(e).get("anexo")]
    liberadas = [_data_hora(e.get("data")) for e in recibos if not e.get("com_pendencias")]
    liberadas = [d for d in liberadas if d is not None]
    entrega = _dic(_dic(st.get("fases")).get("entrega"))
    if liberadas or (st.get("is_minuta") is False and entrega.get("status") == "concluida"):
        fim = min(liberadas) if liberadas else _data_hora(entrega.get("concluida_em"))
        return fim, "final"
    pend = [_data_hora(e.get("data")) for e in recibos if e.get("com_pendencias")]
    pend = [d for d in pend if d is not None]
    if pend:
        return min(pend), "minuta_com_pendencias"
    return None, "em_andamento"


def _pendencias_jur(st):
    topo = [p for p in _lista(st.get("pendencias_jurisprudencia")) if isinstance(p, str) and p.strip()]
    ver = _dic(_dic(_dic(st.get("fases")).get("verificacao")).get("evidencia"))
    fase = [p for p in _lista(ver.get("pendencias_jurisprudencia")) if isinstance(p, str) and p.strip()]
    return sorted(set(p.strip() for p in topo + fase))


def medir_peca(caminho, raiz):
    """Métrica de uma peça, ou None se o arquivo não for um PECA_STATE legível."""
    st = _ler_json(caminho)
    if st is None:
        return None
    pasta = os.path.dirname(caminho)
    marcas = _marcas(st)
    for v in _versoes(pasta):
        marcas.extend(_marcas(v))
    inicio = min(marcas) if marcas else None
    fim, situacao = _fim(st)
    horas, aviso = None, None
    if inicio is None:
        aviso = "sem_marca_de_inicio"
    elif fim is not None:
        if fim < inicio:
            aviso = "fim_antes_do_inicio"
        else:
            horas = round((fim - inicio).total_seconds() / 3600, 1)
    reab = [_dic(e) for e in _lista(st.get("reaberturas"))]
    por_fase = {}
    for e in reab:
        f = e.get("fase") if isinstance(e.get("fase"), str) else "?"
        por_fase[f] = por_fase.get(f, 0) + 1
    ciclo = st.get("ciclo") if isinstance(st.get("ciclo"), int) and not isinstance(st.get("ciclo"), bool) else 1
    return {
        "peca": st.get("peca") if isinstance(st.get("peca"), str) else "",
        "estado": os.path.relpath(caminho, raiz).replace(os.sep, "/"),
        "modo_execucao": st.get("modo_execucao") if isinstance(st.get("modo_execucao"), str) else None,
        "risco": st.get("risco") if isinstance(st.get("risco"), str) else None,
        "situacao": situacao,
        "is_minuta": st.get("is_minuta") is not False,
        "inicio": inicio.isoformat() if inicio else None,
        "fim": fim.isoformat() if fim else None,
        "semana": _semana(fim) if fim else None,
        "horas_ate_entrega": horas,
        "aviso_tempo": aviso,
        "ciclo": ciclo,
        "reaberturas": len(reab),
        "reaberturas_por_fase": por_fase,
        "recomecos": len(_lista(st.get("reinicios"))),
        "pendencias_jurisprudencia": len(_pendencias_jur(st)),
    }


def _arquivos(raiz, nome):
    for dirpath, dirnames, filenames in os.walk(raiz):
        dirnames[:] = sorted(d for d in dirnames if d not in PULAR)
        if nome in filenames:
            yield os.path.join(dirpath, nome)


def ler_erros(caminho, raiz):
    """Erros pós-protocolo de um METRICAS.jsonl. Linha ilegível é contada, não interrompe."""
    erros, ruins = [], 0
    try:
        with open(caminho, encoding="utf-8-sig") as fh:
            linhas = fh.read().splitlines()
    except (OSError, UnicodeDecodeError):
        return [], 1
    for ln in linhas:
        if not ln.strip():
            continue
        try:
            e = json.loads(ln)
        except ValueError:
            ruins += 1
            continue
        if not isinstance(e, dict) or e.get("tipo") != TIPO_ERRO:
            continue
        d = _data_hora(e.get("data"))
        if d is None:
            ruins += 1
            continue
        erros.append({"data": d.date().isoformat(), "semana": _semana(d),
                      "peca": e.get("peca") if isinstance(e.get("peca"), str) else None,
                      "descricao": e.get("descricao") if isinstance(e.get("descricao"), str) else "",
                      "arquivo": os.path.relpath(caminho, raiz).replace(os.sep, "/")})
    return erros, ruins




def _taxa(erros, pecas):
    return round(erros / pecas, 2) if pecas else None


def agregar(pecas, erros):
    semanas = {}

    def sem(chave):
        return semanas.setdefault(chave, {"semana": chave, "pecas_entregues": 0, "finais": 0,
                                          "minutas_com_pendencias": 0, "_horas": [],
                                          "_reab": [], "pendencias_jurisprudencia": 0,
                                          "erros_pos_protocolo": 0})

    for p in pecas:
        if p["semana"] is None:
            continue
        s = sem(p["semana"])
        s["pecas_entregues"] += 1
        s["finais" if p["situacao"] == "final" else "minutas_com_pendencias"] += 1
        if p["horas_ate_entrega"] is not None:
            s["_horas"].append(p["horas_ate_entrega"])
        s["_reab"].append(p["reaberturas"] + p["recomecos"])
        s["pendencias_jurisprudencia"] += p["pendencias_jurisprudencia"]
    for e in erros:
        sem(e["semana"])["erros_pos_protocolo"] += 1
    lista = []
    for chave in sorted(semanas):
        s = semanas[chave]
        h, r = s.pop("_horas"), s.pop("_reab")
        s["horas_mediana"] = round(statistics.median(h), 1) if h else None
        s["correcoes_por_peca"] = round(sum(r) / len(r), 2) if r else None
        s["erros_por_peca"] = _taxa(s["erros_pos_protocolo"], s["pecas_entregues"])
        lista.append(s)
    return lista


def alerta(semanas):
    'O sinal de alerta: os erros que passaram subiram da penúltima para a última semana com'


    if len(semanas) < 2:
        return None
    ant, ult = semanas[-2], semanas[-1]
    if ult["erros_pos_protocolo"] == 0:
        return None
    if ant["pecas_entregues"] and ult["pecas_entregues"]:
        subiu = ult["erros_por_peca"] > ant["erros_por_peca"]
    else:
        subiu = ult["erros_pos_protocolo"] > ant["erros_pos_protocolo"]
    if not subiu:
        return None
    return (f"Os erros achados depois do protocolo subiram na semana {ult['semana']} "
            f"(eram {ant['erros_pos_protocolo']} em {ant['semana']}, agora "
            f"{ult['erros_pos_protocolo']}). Reduza o ritmo e reforce a conferência antes do "
            f"protocolo.")


def relatorio(raiz):
    raiz = os.path.abspath(raiz)
    pecas, ilegiveis = [], []
    for c in _arquivos(raiz, NOME_ESTADO):
        m = medir_peca(c, raiz)
        if m is None:
            ilegiveis.append(os.path.relpath(c, raiz).replace(os.sep, "/"))
        else:
            pecas.append(m)
    erros, ruins = [], 0
    for c in _arquivos(raiz, NOME_METRICAS):
        e, r = ler_erros(c, raiz)
        erros.extend(e)
        ruins += r
    semanas = agregar(pecas, erros)
    entregues = [p for p in pecas if p["situacao"] != "em_andamento"]
    horas = [p["horas_ate_entrega"] for p in entregues if p["horas_ate_entrega"] is not None]
    modos = {}
    for p in pecas:
        k = p["modo_execucao"] or "?"
        modos[k] = modos.get(k, 0) + 1
    total = {
        "pecas": len(pecas),
        "entregues": len(entregues),
        "finais": sum(1 for p in pecas if p["situacao"] == "final"),
        "minutas_com_pendencias": sum(1 for p in pecas if p["situacao"] == "minuta_com_pendencias"),
        "em_andamento": sum(1 for p in pecas if p["situacao"] == "em_andamento"),
        "horas_mediana": round(statistics.median(horas), 1) if horas else None,
        "correcoes_por_peca": (round(sum(p["reaberturas"] + p["recomecos"] for p in entregues)
                                     / len(entregues), 2) if entregues else None),
        "pendencias_jurisprudencia_abertas": sum(p["pendencias_jurisprudencia"] for p in pecas),
        "erros_pos_protocolo": len(erros),
        "erros_por_peca": _taxa(len(erros), len(entregues)),
        "por_modo": dict(sorted(modos.items())),
    }
    reescritas = [e for c in _arquivos(raiz, NOME_METRICAS) for e in _registros(c)
                  if e.get("tipo") == TIPO_REESCRITA]
    falhas = listar_falhas(raiz)
    total["reescrita"] = resumo_reescrita(reescritas)
    total["falhas_abertas"] = sum(1 for f in falhas if f["situacao"] == "aberta")
    total["falhas_resolvidas"] = sum(1 for f in falhas if f["situacao"] == "resolvida")
    return {"ok": True, "pasta": raiz, "total": total, "semanas": semanas,
            "alerta": alerta(semanas), "pecas": pecas, "erros": erros,
            "estados_ilegiveis": ilegiveis, "linhas_de_metricas_ilegiveis": ruins}


def _fmt(v, suf=""):
    return "—" if v is None else f"{v}{suf}"


def texto(rel, detalhe=False):
    t = rel["total"]
    linhas = [f"Peças: {t['pecas']} ({t['finais']} finais, {t['minutas_com_pendencias']} minutas "
              f"com pendências, {t['em_andamento']} em andamento).",
              f"Tempo até a entrega (mediana): {_fmt(t['horas_mediana'], ' h')}. "
              f"Correções por peça: {_fmt(t['correcoes_por_peca'])}. "
              f"Erros depois do protocolo: {t['erros_pos_protocolo']} "
              f"({_fmt(t['erros_por_peca'])} por peça entregue).",
              f"Pendências de jurisprudência abertas: {t['pendencias_jurisprudencia_abertas']}. "
              "Modo: " + ", ".join(f"{k} {v}" for k, v in t["por_modo"].items()) + "."]
    rs = t.get("reescrita") or {}
    if rs.get("pecas"):
        linhas.append(f"Reescrita pelo advogado antes do protocolo (mediana): {rs['mediana_pct']}% "
                      f"em {rs['pecas']} peça(s). Por skill: "
                      + ", ".join(f"{k} {v['mediana_pct']}% ({v['pecas']})"
                                  for k, v in rs["por_skill"].items()) + ".")
    if t.get("falhas_abertas") or t.get("falhas_resolvidas"):
        linhas.append(f"O que o Dissero não conseguiu fazer: {t['falhas_abertas']} falha(s) aberta(s), "
                      f"{t['falhas_resolvidas']} resolvida(s) em reteste (lista: `falhas`).")
    if rel["semanas"]:
        linhas.append("Por semana (peças · mediana h · correções/peça · erros):")
        for s in rel["semanas"]:
            linhas.append(f"  {s['semana']}: {s['pecas_entregues']} · {_fmt(s['horas_mediana'])} · "
                          f"{_fmt(s['correcoes_por_peca'])} · {s['erros_pos_protocolo']}")
    if detalhe:
        for p in rel["pecas"]:
            linhas.append(f"  - {p['peca'] or p['estado']}: {p['situacao']}, "
                          f"{_fmt(p['horas_ate_entrega'], ' h')}, ciclo {p['ciclo']}, "
                          f"{p['reaberturas']} reabertura(s), {p['recomecos']} recomeço(s), "
                          f"{p['pendencias_jurisprudencia']} pendência(s) de jurisprudência")
    if rel["estados_ilegiveis"] or rel["linhas_de_metricas_ilegiveis"]:
        linhas.append(f"Ignorados: {len(rel['estados_ilegiveis'])} estado(s) ilegível(is), "
                      f"{rel['linhas_de_metricas_ilegiveis']} linha(s) de erro ilegível(is).")
    if rel["alerta"]:
        linhas.append("ALERTA: " + rel["alerta"])
    return "\n".join(linhas)




def registrar_erro(caso, descricao, peca=None, data=None, hoje=None):
    """Grava um erro pós-protocolo em <caso>/METRICAS.jsonl. Devolve (resultado, código)."""
    if not os.path.isdir(caso):
        return {"ok": False, "motivo": "caso_inexistente",
                "mensagem": f"A pasta do caso não existe: {caso}"}, 1
    if not isinstance(descricao, str) or not descricao.strip():
        return {"ok": False, "motivo": "descricao_vazia",
                "mensagem": "Descreva o erro achado depois do protocolo (--descricao)."}, 1
    if data:
        try:
            dia = datetime.date.fromisoformat(data.strip())
        except ValueError:
            return {"ok": False, "motivo": "data_invalida",
                    "mensagem": "Data no formato AAAA-MM-DD (--data)."}, 1
    else:
        dia = hoje or datetime.date.today()
    if not (isinstance(peca, str) and peca.strip()):
        nomes = []
        for c in _arquivos(caso, NOME_ESTADO):
            st = _ler_json(c)
            if st is not None and isinstance(st.get("peca"), str) and st["peca"].strip():
                nomes.append(st["peca"].strip())
        nomes = sorted(set(nomes))
        if len(nomes) != 1:
            return {"ok": False, "motivo": "peca_ambigua" if nomes else "peca_nao_encontrada",
                    "mensagem": ("Diga a qual peça o erro pertence (--peca)."
                                 + (" Peças do caso: " + "; ".join(nomes) if nomes else
                                    " Nenhuma peça registrada nesta pasta."))}, 1
        peca = nomes[0]
    linha = {"tipo": TIPO_ERRO, "data": dia.isoformat(), "descricao": descricao.strip(),
             "peca": peca.strip()}
    destino = os.path.join(caso, NOME_METRICAS)
    with open(destino, "a", encoding="utf-8", newline="\n") as fh:
        fh.write(json.dumps(linha, ensure_ascii=False) + "\n")
    return {"ok": True, "resultado": "erro_registrado", "arquivo": destino, **linha}, 0




ROTULO = re.compile(r"^[\w][\w .-]{0,59}$", re.UNICODE)

IDENTIFICAVEIS = (
    ("número de processo", re.compile(r"\d{7}-?\d{2}\.?\d{4}\.?\d\.?\d{2}\.?\d{4}")),
    ("CNPJ", re.compile(r"\d{2}\.?\d{3}\.?\d{3}/\d{4}-?\d{2}")),
    ("CPF", re.compile(r"\d{3}\.\d{3}\.\d{3}-\d{2}|(?<!\d)\d{11}(?!\d)")),
    ("e-mail", re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+")),
)


def _recusa(motivo, mensagem):
    return {"ok": False, "motivo": motivo, "mensagem": mensagem}, 1


def _dia(data, hoje=None):
    if data:
        try:
            return datetime.date.fromisoformat(data.strip()), None
        except ValueError:
            return None, _recusa("data_invalida", "Data no formato AAAA-MM-DD (--data).")
    return hoje or datetime.date.today(), None


def _peca_do_caso(caso, peca):
    """(nome da peça, recusa). Sem --peca, deduz quando o caso tem uma peça só."""
    if isinstance(peca, str) and peca.strip():
        return peca.strip(), None
    nomes = sorted({st["peca"].strip() for st in (_ler_json(c) for c in _arquivos(caso, NOME_ESTADO))
                    if st is not None and isinstance(st.get("peca"), str) and st["peca"].strip()})
    if len(nomes) == 1:
        return nomes[0], None
    return None, _recusa("peca_ambigua" if nomes else "peca_nao_encontrada",
                         "Diga a qual peça a medida pertence (--peca)."
                         + (" Peças do caso: " + "; ".join(nomes) if nomes
                            else " Nenhuma peça registrada nesta pasta."))


def _rotulo(valor, nome, padrao=None):
    """Skill, área e modelo são rótulos curtos (letras, números, espaço, ponto, hífen)."""
    if valor is None or not str(valor).strip():
        return padrao, None
    v = str(valor).strip()
    if not ROTULO.match(v):
        return None, _recusa(f"{nome}_invalido", f"--{nome} é um rótulo curto (até 60 caracteres, "
                                                  "sem barra nem pontuação além de ponto e hífen).")
    return v, None


def _gravar_linha(caso, linha):
    destino = os.path.join(caso, NOME_METRICAS)
    with open(destino, "a", encoding="utf-8", newline="\n") as fh:
        fh.write(json.dumps(linha, ensure_ascii=False) + "\n")
    return destino


def texto_do_arquivo(caminho):
    'Texto corrido de um .docx (parágrafos de word/document.xml) ou de um arquivo de texto.'

    try:
        if caminho.lower().endswith(".docx"):
            with zipfile.ZipFile(caminho) as z:
                xml = z.read("word/document.xml").decode("utf-8", "replace")
            xml = re.sub(r"</w:p>|<w:br[^>]*/>|<w:tab[^>]*/>", "\n", xml)
            return html.unescape(re.sub(r"<[^>]+>", "", xml))
        with open(caminho, encoding="utf-8-sig") as fh:
            return fh.read()
    except (OSError, KeyError, ValueError, zipfile.BadZipFile, UnicodeDecodeError):
        return None


def medir_reescrita(entregue, protocolada):
    'Quanto mudou da peça entregue para a protocolada, palavra a palavra. `reescrita_pct` é'


    a = re.findall(r"\w+", entregue.lower(), re.UNICODE)
    b = re.findall(r"\w+", protocolada.lower(), re.UNICODE)
    sm = difflib.SequenceMatcher(None, a, b, autojunk=False)
    mantidas = sum(bl.size for bl in sm.get_matching_blocks())
    maior = max(len(a), len(b))
    return {"palavras_entregues": len(a), "palavras_protocoladas": len(b),
            "palavras_mantidas": mantidas, "palavras_novas": len(b) - mantidas,
            "trechos_alterados": sum(1 for op in sm.get_opcodes() if op[0] != "equal"),
            "reescrita_pct": round(100 * (1 - mantidas / maior), 1) if maior else 0.0}


def registrar_reescrita(caso, entregue, protocolada, peca=None, skill=None, area=None, data=None,
                        hoje=None):
    """Grava em <caso>/METRICAS.jsonl a medida da reescrita, só com números. (resultado, código)"""
    if not os.path.isdir(caso):
        return _recusa("caso_inexistente", f"A pasta do caso não existe: {caso}")
    textos = []
    for rot, cam in (("entregue", entregue), ("protocolada", protocolada)):
        t = texto_do_arquivo(cam) if isinstance(cam, str) and os.path.isfile(cam) else None
        if t is None or not re.search(r"\w", t):
            return _recusa(f"{rot}_ilegivel", f"Não consegui ler o texto da peça {rot} ({cam}). "
                                              "Use o .docx, .txt ou .md da peça.")
        textos.append(t)
    dia, r = _dia(data, hoje)
    if r:
        return r
    peca, r = _peca_do_caso(caso, peca)
    if r:
        return r
    skill, r = _rotulo(skill, "skill", "dissero-peticao")
    if r:
        return r
    area, r = _rotulo(area, "area")
    if r:
        return r
    linha = {"tipo": TIPO_REESCRITA, "data": dia.isoformat(), "peca": peca, "skill": skill,
             "area": area, **medir_reescrita(*textos)}
    return {"ok": True, "resultado": "reescrita_registrada", "arquivo": _gravar_linha(caso, linha),
            **linha}, 0


def _identificavel(texto):
    return [nome for nome, rx in IDENTIFICAVEIS if rx.search(texto)]


def registrar_falha(caso, tarefa, o_que_falhou, skill=None, modelo=None, data=None, hoje=None):
    """Grava o que o Dissero não conseguiu fazer, para retestar com cada modelo novo."""
    if not os.path.isdir(caso):
        return _recusa("caso_inexistente", f"A pasta do caso não existe: {caso}")
    campos = {"tarefa": tarefa, "o_que_falhou": o_que_falhou}
    for nome, v in campos.items():
        if not isinstance(v, str) or not v.strip():
            return _recusa(f"{nome}_vazio", f"Descreva {nome.replace('_', ' ')} (--{nome.replace('_', '-')}).")
    achados = _identificavel(tarefa + " " + o_que_falhou)
    if achados:
        return _recusa("dado_identificavel",
                       f"A descrição traz {', '.join(achados)}. A lista de falhas se relê fora do "
                       f"caso a cada modelo novo: descreva o tipo de tarefa, sem identificar o caso.")
    dia, r = _dia(data, hoje)
    if r:
        return r
    skill, r = _rotulo(skill, "skill")
    if r:
        return r
    modelo, r = _rotulo(modelo, "modelo")
    if r:
        return r
    base = f"{dia.isoformat()}|{tarefa.strip()}|{o_que_falhou.strip()}"
    linha = {"tipo": TIPO_FALHA, "id": "f-" + hashlib.sha1(base.encode("utf-8")).hexdigest()[:8],
             "data": dia.isoformat(), "skill": skill, "modelo": modelo,
             "tarefa": tarefa.strip(), "o_que_falhou": o_que_falhou.strip()}
    return {"ok": True, "resultado": "falha_registrada", "arquivo": _gravar_linha(caso, linha),
            **linha}, 0


def _registros(caminho):
    """Linhas legíveis de um METRICAS.jsonl (as ilegíveis já entram na conta de `ler_erros`)."""
    try:
        with open(caminho, encoding="utf-8-sig") as fh:
            linhas = fh.read().splitlines()
    except (OSError, UnicodeDecodeError):
        return []
    out = []
    for ln in linhas:
        try:
            e = json.loads(ln) if ln.strip() else None
        except ValueError:
            continue
        if isinstance(e, dict) and _data_hora(e.get("data")) is not None:
            out.append(e)
    return out


def registrar_reteste(caso, id_falha, modelo, resultado, data=None, hoje=None):
    """Grava o reteste de uma falha registrada neste caso, com o modelo que a retestou."""
    if not os.path.isdir(caso):
        return _recusa("caso_inexistente", f"A pasta do caso não existe: {caso}")
    ids = {e.get("id") for e in _registros(os.path.join(caso, NOME_METRICAS))
           if e.get("tipo") == TIPO_FALHA}
    if not isinstance(id_falha, str) or id_falha.strip() not in ids:
        return _recusa("falha_inexistente", f"Não há falha {id_falha} registrada neste caso. "
                                            f"Rode {_codigo('falhas --pasta ' + _citar(caso))} para ver os códigos.")
    if resultado not in RESULTADOS_RETESTE:
        return _recusa("resultado_invalido", f"--resultado deve ser um de {RESULTADOS_RETESTE}.")
    modelo, r = _rotulo(modelo, "modelo")
    if r or modelo is None:
        return r or _recusa("modelo_vazio", "Diga com qual modelo retestou (--modelo).")
    dia, r = _dia(data, hoje)
    if r:
        return r
    linha = {"tipo": TIPO_RETESTE, "id": id_falha.strip(), "data": dia.isoformat(),
             "modelo": modelo, "resultado": resultado}
    return {"ok": True, "resultado": "reteste_registrado", "arquivo": _gravar_linha(caso, linha),
            **linha}, 0


def listar_falhas(raiz, modelo_atual=None):
    'Falhas de todos os casos, com o último reteste. A retestar: aberta e ainda não testada'

    raiz = os.path.abspath(raiz)
    falhas, retestes = {}, {}
    for c in _arquivos(raiz, NOME_METRICAS):
        caso = os.path.relpath(os.path.dirname(c), raiz).replace(os.sep, "/")
        for e in _registros(c):
            if e.get("tipo") == TIPO_FALHA and isinstance(e.get("id"), str):
                falhas[(caso, e["id"])] = dict(e, caso=caso)
            elif e.get("tipo") == TIPO_RETESTE and e.get("resultado") in RESULTADOS_RETESTE:
                retestes.setdefault((caso, e.get("id")), []).append(e)
    out = []
    for chave, f in sorted(falhas.items(), key=lambda kv: (kv[1]["data"], kv[0])):
        rs = sorted(retestes.get(chave, []), key=lambda e: e["data"])
        ult = rs[-1] if rs else None
        testados = {f.get("modelo")} | {e.get("modelo") for e in rs}
        situacao = "resolvida" if ult and ult["resultado"] == "resolvida" else "aberta"
        out.append({**{k: f.get(k) for k in ("id", "caso", "data", "skill", "modelo", "tarefa",
                                             "o_que_falhou")},
                    "situacao": situacao, "retestes": len(rs),
                    "ultimo_modelo": (ult or f).get("modelo"),
                    "a_retestar": bool(situacao == "aberta" and modelo_atual
                                       and modelo_atual not in testados)})
    return out


def resumo_reescrita(registros):
    """Mediana do percentual reescrito, no total, por skill e por área."""
    def med(lista):
        v = [e["reescrita_pct"] for e in lista]
        return {"pecas": len(v), "mediana_pct": round(statistics.median(v), 1) if v else None}

    validos = [e for e in registros if isinstance(e.get("reescrita_pct"), (int, float))
               and not isinstance(e.get("reescrita_pct"), bool)]
    grupos = {"por_skill": {}, "por_area": {}}
    for e in validos:
        grupos["por_skill"].setdefault(e.get("skill") or "?", []).append(e)
        grupos["por_area"].setdefault(e.get("area") or "?", []).append(e)
    return {**med(validos), **{g: {k: med(v) for k, v in sorted(d.items())}
                               for g, d in grupos.items()}}










NOME_REGRAS = "REGRAS_DA_BANCA.jsonl"
TETO_REGRA = 400


def _eventos_regras(raiz):
    """(propostas por id, confirmadas por id, retiradas por id), na ordem do arquivo."""
    prop, conf, ret = {}, {}, {}
    for e in _registros(os.path.join(raiz, NOME_REGRAS)):
        rid = e.get("id")
        if not isinstance(rid, str):
            continue
        if e.get("tipo") == "proposta" and isinstance(e.get("regra"), str):
            prop.setdefault(rid, e)
        elif e.get("tipo") == "confirmacao":
            conf[rid] = e
            ret.pop(rid, None)
        elif e.get("tipo") == "retirada":
            ret[rid] = e
    return prop, conf, ret


def _texto_sem_caso(valor, nome):
    if not isinstance(valor, str) or not valor.strip():
        return _recusa(f"{nome}_vazia", f"Escreva {nome.replace('_', ' ')} (--{nome.replace('_', '-')}).")
    achados = _identificavel(valor)
    if achados:
        return _recusa("dado_identificavel",
                       f"O texto traz {', '.join(achados)}. A regra vale para os casos seguintes: "
                       f"escreva o que fazer, sem identificar o caso de onde ela veio.")
    return None


def _gravar_regra(raiz, linha):
    destino = os.path.join(raiz, NOME_REGRAS)
    with open(destino, "a", encoding="utf-8", newline="\n") as fh:
        fh.write(json.dumps(linha, ensure_ascii=False) + "\n")
    return destino


def propor_regra(raiz, regra, area=None, skill=None, data=None, hoje=None):
    """Grava a proposta. Ela não vale até o advogado confirmar."""
    if not os.path.isdir(raiz):
        return _recusa("pasta_inexistente", f"A pasta de casos não existe: {raiz}")
    r = _texto_sem_caso(regra, "regra")
    if r:
        return r
    regra = " ".join(regra.split())
    if len(regra) > TETO_REGRA:
        return _recusa("regra_longa", f"A regra tem {len(regra)} caracteres; o teto é {TETO_REGRA}. "
                                      "Uma regra por linha, curta e acionável.")
    area, r = _rotulo(area, "area")
    if r:
        return r
    skill, r = _rotulo(skill, "skill")
    if r:
        return r
    dia, r = _dia(data, hoje)
    if r:
        return r
    rid = "r-" + hashlib.sha1(regra.lower().encode("utf-8")).hexdigest()[:8]
    prop, conf, ret = _eventos_regras(raiz)
    if rid in prop:
        situ = "confirmada" if rid in conf and rid not in ret else "retirada" if rid in ret else "proposta"
        return _recusa("regra_ja_proposta", f"Essa regra já está no arquivo com o código {rid} ({situ}).")
    linha = {"tipo": "proposta", "id": rid, "data": dia.isoformat(), "area": area, "skill": skill,
             "regra": regra}
    return {"ok": True, "resultado": "regra_proposta", "arquivo": _gravar_regra(raiz, linha),
            "vale": False, **linha}, 0


def _decidir_regra(raiz, rid, palavras, tipo, data, hoje):
    if not os.path.isdir(raiz):
        return _recusa("pasta_inexistente", f"A pasta de casos não existe: {raiz}")
    prop, conf, ret = _eventos_regras(raiz)
    rid = rid.strip() if isinstance(rid, str) else rid
    if rid not in prop:
        return _recusa("regra_inexistente", f"Não há regra {rid} proposta nesta pasta. "
                                            f"Rode {_codigo('regras --pasta ' + _citar(raiz) + ' --todas')} para ver os códigos.")
    vale = rid in conf and rid not in ret
    if tipo == "confirmacao" and vale:
        return _recusa("regra_ja_confirmada", f"A regra {rid} já vale.")
    if tipo == "retirada" and rid in ret:
        return _recusa("regra_ja_retirada", f"A regra {rid} já foi retirada.")
    r = _texto_sem_caso(palavras, "palavras")
    if r:
        return r
    dia, r = _dia(data, hoje)
    if r:
        return r
    linha = {"tipo": tipo, "id": rid, "data": dia.isoformat(), "palavras": " ".join(palavras.split())}
    return {"ok": True, "resultado": "regra_confirmada" if tipo == "confirmacao" else "regra_retirada",
            "arquivo": _gravar_regra(raiz, linha), "vale": tipo == "confirmacao",
            "regra": prop[rid]["regra"], **linha}, 0


def confirmar_regra(raiz, rid, palavras, data=None, hoje=None):
    """O sim do advogado, com as palavras dele. Sem palavras, nada muda."""
    return _decidir_regra(raiz, rid, palavras, "confirmacao", data, hoje)


def retirar_regra(raiz, rid, palavras, data=None, hoje=None):
    """O advogado retira a regra; ela deixa de ir ao briefing. Confirmada de novo, volta."""
    return _decidir_regra(raiz, rid, palavras, "retirada", data, hoje)


def listar_regras(raiz, area=None, skill=None, todas=False):
    'As regras que valem (confirmadas e não retiradas), da área e da skill pedidas e as sem'

    prop, conf, ret = _eventos_regras(os.path.abspath(raiz))
    out = []
    for rid, p in sorted(prop.items(), key=lambda kv: (kv[1]["data"], kv[0])):
        situ = "retirada" if rid in ret else "vale" if rid in conf else "proposta"
        if not todas and situ != "vale":
            continue
        if area and p.get("area") not in (None, area):
            continue
        if skill and p.get("skill") not in (None, skill):
            continue
        out.append({"id": rid, "situacao": situ, "area": p.get("area"), "skill": p.get("skill"),
                    "regra": p["regra"], "proposta_em": p["data"],
                    "confirmada_em": (conf.get(rid) or {}).get("data")})
    return out




def main(argv=None):
    for s in (sys.stdout, sys.stderr):
        try:
            s.reconfigure(encoding="utf-8")
        except (AttributeError, ValueError):
            pass
    ap = argparse.ArgumentParser(description="Métricas do uso: tempo, correções e erros por peça.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    pr = sub.add_parser("relatorio", help="mede as peças de uma pasta de casos")
    pr.add_argument("--pasta", required=True)
    pr.add_argument("--json", action="store_true")
    pr.add_argument("--detalhe", action="store_true", help="lista peça a peça no texto")
    pe = sub.add_parser("registrar-erro", help="registra erro achado depois do protocolo")
    pe.add_argument("--caso", required=True)
    pe.add_argument("--descricao", required=True)
    pe.add_argument("--peca")
    pe.add_argument("--data", help="AAAA-MM-DD; padrão, hoje")
    pe.add_argument("--json", action="store_true")
    pw = sub.add_parser("registrar-reescrita", help="mede quanto o advogado refez da peça entregue")
    for o in ("--caso", "--entregue", "--protocolada"):
        pw.add_argument(o, required=True)
    for o in ("--peca", "--skill", "--area", "--data"):
        pw.add_argument(o)
    pw.add_argument("--json", action="store_true")
    pf = sub.add_parser("registrar-falha", help="registra o que o Dissero não conseguiu fazer")
    for o in ("--caso", "--tarefa", "--o-que-falhou"):
        pf.add_argument(o, required=True)
    for o in ("--skill", "--modelo", "--data"):
        pf.add_argument(o)
    pf.add_argument("--json", action="store_true")
    pt = sub.add_parser("registrar-reteste", help="registra o reteste de uma falha com um modelo")
    for o in ("--caso", "--id", "--modelo", "--resultado"):
        pt.add_argument(o, required=True)
    pt.add_argument("--data")
    pt.add_argument("--json", action="store_true")
    pl = sub.add_parser("falhas", help="lista as falhas e o que retestar com o modelo atual")
    pl.add_argument("--pasta", required=True)
    pl.add_argument("--modelo-atual")
    pl.add_argument("--json", action="store_true")
    pp = sub.add_parser("propor-regra", help="propõe uma regra para os casos seguintes (não vale ainda)")
    for o in ("--pasta", "--regra"):
        pp.add_argument(o, required=True)
    for o in ("--area", "--skill", "--data"):
        pp.add_argument(o)
    pp.add_argument("--json", action="store_true")
    for nome, ajuda in (("confirmar-regra", "o sim do advogado, com as palavras dele"),
                        ("retirar-regra", "o advogado retira a regra")):
        pc = sub.add_parser(nome, help=ajuda)
        for o in ("--pasta", "--id", "--palavras"):
            pc.add_argument(o, required=True)
        pc.add_argument("--data")
        pc.add_argument("--json", action="store_true")
    pg = sub.add_parser("regras", help="lista as regras que valem, para o briefing")
    pg.add_argument("--pasta", required=True)
    pg.add_argument("--area")
    pg.add_argument("--skill")
    pg.add_argument("--todas", action="store_true", help="inclui propostas e retiradas")
    pg.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)

    if args.cmd == "regras":
        if not os.path.isdir(args.pasta):
            print(f"A pasta não existe: {args.pasta}")
            return 1
        lista = listar_regras(args.pasta, (args.area or "").strip() or None,
                              (args.skill or "").strip() or None, args.todas)
        if args.json:
            print(json.dumps({"ok": True, "regras": lista}, ensure_ascii=False, indent=1))
            return 0
        if not lista:
            print("Nenhuma regra confirmada pelo advogado." if not args.todas else "Nenhuma regra proposta.")
        for g in lista:
            marca = "" if g["situacao"] == "vale" else f" [{g['situacao']}]"
            print(f"{g['id']}{marca} · {g['area'] or 'todas as áreas'}: {g['regra']}")
        return 0
    if args.cmd in ("propor-regra", "confirmar-regra", "retirar-regra"):
        if args.cmd == "propor-regra":
            res, cod = propor_regra(args.pasta, args.regra, args.area, args.skill, args.data)
            ok_txt = "Regra proposta com o código {id}. Ela só vale depois do sim do advogado."
        elif args.cmd == "confirmar-regra":
            res, cod = confirmar_regra(args.pasta, args.id, args.palavras, args.data)
            ok_txt = "Regra {id} confirmada: passa a ir ao briefing dos casos seguintes."
        else:
            res, cod = retirar_regra(args.pasta, args.id, args.palavras, args.data)
            ok_txt = "Regra {id} retirada: deixa de ir ao briefing."
        print(json.dumps(res, ensure_ascii=False) if args.json
              else (ok_txt.format(**res) if res["ok"] else res["mensagem"]))
        return cod

    if args.cmd == "falhas":
        if not os.path.isdir(args.pasta):
            print(f"A pasta não existe: {args.pasta}")
            return 1
        lista = listar_falhas(args.pasta, (args.modelo_atual or "").strip() or None)
        if args.json:
            print(json.dumps({"ok": True, "falhas": lista}, ensure_ascii=False, indent=1))
            return 0
        if not lista:
            print("Nenhuma falha registrada.")
        for f in lista:
            marca = " · RETESTAR" if f["a_retestar"] else ""
            print(f"{f['id']} [{f['situacao']}{marca}] {f['data']} · {f['skill'] or '?'} · "
                  f"último modelo: {f['ultimo_modelo'] or '?'} · {f['tarefa']}: {f['o_que_falhou']}")
        return 0
    if args.cmd in ("registrar-reescrita", "registrar-falha", "registrar-reteste"):
        if args.cmd == "registrar-reescrita":
            res, cod = registrar_reescrita(args.caso, args.entregue, args.protocolada, args.peca,
                                           args.skill, args.area, args.data)
            ok_txt = "Reescrita registrada: {reescrita_pct}% da peça {peca} refeita antes do protocolo."
        elif args.cmd == "registrar-falha":
            res, cod = registrar_falha(args.caso, args.tarefa, args.o_que_falhou, args.skill,
                                       args.modelo, args.data)
            ok_txt = "Falha registrada com o código {id}."
        else:
            res, cod = registrar_reteste(args.caso, args.id, args.modelo, args.resultado, args.data)
            ok_txt = "Reteste da falha {id} registrado: {resultado} com {modelo}."
        print(json.dumps(res, ensure_ascii=False) if args.json
              else (ok_txt.format(**res) if res["ok"] else res["mensagem"]))
        return cod

    if args.cmd == "relatorio":
        if not os.path.isdir(args.pasta):
            msg = {"ok": False, "motivo": "pasta_inexistente",
                   "mensagem": f"A pasta não existe: {args.pasta}"}
            print(json.dumps(msg, ensure_ascii=False) if args.json else msg["mensagem"])
            return 1
        rel = relatorio(args.pasta)
        print(json.dumps(rel, ensure_ascii=False, indent=1) if args.json else texto(rel, args.detalhe))
        return 0
    res, cod = registrar_erro(args.caso, args.descricao, args.peca, args.data)
    if args.json:
        print(json.dumps(res, ensure_ascii=False))
    elif res["ok"]:
        print(f"Erro registrado em {res['arquivo']} ({res['data']}, peça: {res['peca']}).")
    else:
        print(res["mensagem"])
    return cod


if __name__ == "__main__":
    sys.exit(main())
