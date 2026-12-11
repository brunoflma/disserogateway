#!/usr/bin/env python3
# -*- coding: utf-8 -*-
'rotear_area.py — sugere o MÓDULO DE ÁREA (e os cenários) para um pedido, respeitando o perfil.'


















from __future__ import annotations

import argparse
import json
import os
import re
import sys
import unicodedata

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass



MODO_CONFERENCIA = "conferencia_na_fonte"


def situacao_revisao(er):
    "'revisado' (advogado da área nomeado), 'conferido' (modo conferencia_na_fonte) ou 'pendente'."

    if er.get("revisado_por"):
        return "revisado"
    if er.get("modo") == MODO_CONFERENCIA:
        return "conferido"
    return "pendente"

PREFERENCIAS = ("auto", "ligada", "desligada")
SCHEMA = "dsr.roteamento_area.v1"


def _norm(t):
    t = unicodedata.normalize("NFKD", str(t or "")).encode("ascii", "ignore").decode("ascii")
    return re.sub(r"\s+", " ", t.casefold()).strip()





_SUFIXOS = ("acoes", "acao", "coes", "cao", "mente", "ados", "adas", "ado", "ada", "idos", "idas", "ido", "ida",
            "ando", "endo", "indo", "aram", "eram", "iram", "ar", "er", "ir", "ou", "eu", "iu", "es", "os", "as", "s")


def _raiz(p):
    if len(p) <= 3 or not p.isalpha():
        return p
    for s in _SUFIXOS:
        if p.endswith(s) and len(p) - len(s) >= 4:
            return p[:-len(s)]
    return p


def _raizes(texto):
    return [_raiz(w) for w in re.findall(r"[a-z0-9]+", _norm(texto))]


_ALNUM = frozenset("abcdefghijklmnopqrstuvwxyz0123456789")


def _frase_em(gn, tn):
    '`gn` aparece em `tn` sem letra ou dígito ASCII colado dos dois lados: o mesmo que a regex'


    i = tn.find(gn)
    while i != -1:
        j = i + len(gn)
        if (i == 0 or tn[i - 1] not in _ALNUM) and (j >= len(tn) or tn[j] not in _ALNUM):
            return True
        i = tn.find(gn, i + 1)
    return False


def _posicoes(raizes_texto):
    '{raiz: [posições no texto]}: montado uma vez por pedido, para `_casa` só comparar a sequência'

    pos = {}
    for i, r in enumerate(raizes_texto):
        pos.setdefault(r, []).append(i)
    return pos


def _casa(gatilho, tn, raizes_texto, posicoes=None):
    'Frase exata (sem acento/caixa) OU sequência de raízes das palavras do gatilho no texto.'




    gn = _norm(gatilho)
    if _frase_em(gn, tn):
        return True
    rg = _raizes(gn)
    if not rg:
        return False
    n = len(rg)
    if posicoes is not None:
        return any(raizes_texto[i:i + n] == rg for i in posicoes.get(rg[0], ()))
    return any(raizes_texto[i:i + n] == rg for i in range(len(raizes_texto) - n + 1))






INDICE = os.path.join(AQUI, "roteamento_areas.json")
INDICE_SCHEMA = "dsr.roteamento_areas.v1"
MOTIVO_SEM_INDICE = "roteamento_areas.json ausente ou ilegível: nenhuma área pode ser sugerida (reinstale o plugin)"


def _modulo_do_indice_ok(m):
    """Conferência ESTRUTURAL de uma entrada do índice (a de conteúdo foi feita no build)."""
    return (isinstance(m, dict) and isinstance(m.get("id"), str) and m["id"]
            and isinstance(m.get("nome"), str) and isinstance(m.get("gatilhos"), list)
            and all(isinstance(g, str) for g in m["gatilhos"])
            and isinstance(m.get("cenarios"), list)
            and all(isinstance(c, dict) and isinstance(c.get("instituto"), str) and "cenario" in c for c in m["cenarios"])
            and isinstance(m.get("estado_revisao"), dict))


def ler_indice(caminho=None):
    """O índice de roteamento como dict, ou None se ausente/ilegível/de outro formato."""
    try:
        with open(caminho or INDICE, encoding="utf-8") as f:
            d = json.load(f)
    except (OSError, ValueError):
        return None
    if not isinstance(d, dict) or (d.get("cabecalho") or {}).get("schema_version") != INDICE_SCHEMA:
        return None
    if not isinstance(d.get("modulos"), list) or not isinstance(d.get("roteiros"), list):
        return None
    return d


def carregar_modulos(pasta=None):
    '({id: modulo} só dos módulos VÁLIDOS, [inválidos com o motivo]).'



    if pasta is None:
        d = ler_indice()
        if d is None:
            print(MOTIVO_SEM_INDICE, file=sys.stderr)
            return {}, [{"modulo": "*", "motivo": MOTIVO_SEM_INDICE}]
        mods, invalidos = {}, []
        for m in d["modulos"]:
            if _modulo_do_indice_ok(m):
                mods[m["id"]] = m
            else:
                invalidos.append({"modulo": str((m or {}).get("id") if isinstance(m, dict) else m),
                                  "motivo": "entrada do índice de roteamento fora do formato"})
        return mods, invalidos
    import validar_modulo_area as vma
    mods, invalidos = {}, []
    if not os.path.isdir(pasta):
        return mods, invalidos
    for d in sorted(os.listdir(pasta)):
        cam = os.path.join(pasta, d)
        if not os.path.isdir(cam):
            continue
        erros, _avisos, m = vma.validar(cam)
        if erros or not m:
            invalidos.append({"modulo": d, "motivo": (erros or ["ilegível"])[0]})
            continue
        mods[m["id"]] = m
    return mods, invalidos


def preferencias(perfil):
    prefs, avisos = {}, []
    bloco = (perfil or {}).get("modulos_area") if isinstance(perfil, dict) else None
    if not isinstance(bloco, dict):
        return prefs, avisos
    for k, v in bloco.items():
        if k.startswith("_"):
            continue
        v = str(v or "").strip().lower()
        if v not in PREFERENCIAS:
            avisos.append(f"perfil: preferência inválida '{v}' para {k}; tratada como auto")
            v = "auto"
        prefs[k] = v
    return prefs, avisos


def carregar_perfil(caminho=None):
    'Perfil para as preferências de área: o `caminho` dado ou, sem ele, $DSR_PERFIL → ~/.config/dissero/perfil.json.'




    cands = [caminho] if caminho else [os.environ.get("DSR_PERFIL"), os.path.join(os.path.expanduser("~"), ".config", "dissero", "perfil.json")]
    for c in cands:
        if c and os.path.isfile(c):
            try:
                with open(c, encoding="utf-8") as f:
                    return json.load(f), c
            except (OSError, json.JSONDecodeError):
                return None, c
    return None, None


def _squad_da_area(area):
    'O squad da área, pela MESMA ponte do `squad.py init --area`. Falha de leitura não derruba'

    try:
        import squad
        return squad.squad_da_area(area)[0]
    except Exception:
        return None


AGENTES_POR_AREA = os.path.join(AQUI, "agentes_por_area.json")


def agente_da_area(area, caminho=None):
    'O redator padrão da área (`dissero:redator-<grande área>`), gerado por build/agentes_especialistas.py, ou None'


    try:
        with open(caminho or AGENTES_POR_AREA, encoding="utf-8") as fh:
            mapa = json.load(fh)
        return (mapa.get("areas") or {}).get(area)
    except Exception:
        return None








TPU_REPLICA = os.path.join(AQUI, "tpu_replica.json")
_SIGILOSO_TPU, _INATIVO_TPU = 1, 2
ASSUNTOS_PENAIS = frozenset((287, 1209, 11068, 11049))
CLASSES_PENAIS = frozenset((268, 385, 11028))
ASSUNTO_CONSUMO = 1156
ASSUNTO_SAUDE = 12480
ASSUNTO_AMBIENTAL = 10110
ASSUNTO_TRANSITO_ADM = 10417
ASSUNTOS_LGPD = frozenset((14202, 14205))
ASSUNTO_DIVIDA_ATIVA = 6017
CLASSE_EXECUCAO_FISCAL = 1116



RAIZ_PROCESSUAL = 8826


def ler_replica(caminho=None):
    """A réplica da TPU, ou None (ausente ou ilegível: a rota por código não roda e se diz por quê)."""
    try:
        with open(caminho or TPU_REPLICA, encoding="utf-8") as fh:
            d = json.load(fh)
        return d if isinstance(d.get("assuntos"), dict) and isinstance(d.get("classes"), dict) else None
    except Exception:
        return None


def _cadeia(tabela, cod, teto=24):
    """[cod, pai, avô, ...] até a raiz; [] quando o código não está na tabela."""
    out = []
    c = cod
    while isinstance(c, int) and c and str(c) in tabela and c not in out and len(out) < teto:
        out.append(c)
        c = tabela[str(c)][0]
    return out


def _codigos_tpu(m):
    """Os códigos da área: lista no índice gerado; objeto `{"codigos": [...]}` no módulo lido do acervo."""
    t = m.get("tpu_assuntos")
    if isinstance(t, dict):
        t = t.get("codigos")
    return {c for c in (t or []) if isinstance(c, int)}


def _nome(replica, cod, chave="nomes"):
    return (replica.get(chave) or {}).get(str(cod))


def rotear_por_tpu(assuntos, classe, modulos, replica, cnj=None, ente_publico=False, sigiloso_declarado=None,
                   prefs=None, nivel_sigilo=None):
    'A área, as etiquetas e o redator pelos códigos da TPU do processo, com o porquê de cada escolha. `prefs`: as'

    A, C = replica["assuntos"], replica["classes"]
    prefs = prefs or {}
    porque, sem_casamento, candidatos, descartadas = [], [], [], []
    cadeias = {}
    for a in assuntos:
        cad = _cadeia(A, a)
        cadeias[a] = cad
        if not cad:
            sem_casamento.append(a)
            porque.append(f"assunto {a} não está na réplica da TPU (versão {replica.get('versao')}): pode ser código "
                          "novo ou de outra tabela; confira a versão da réplica")
            continue
        if A[str(a)][1] & _INATIVO_TPU:
            porque.append(f"assunto {a} está inativo na TPU: o cartório lançou código antigo; a área sai pela cadeia")
        achado = None
        for prof, c in enumerate(cad):
            casam = sorted(mid for mid, m in modulos.items() if c in _codigos_tpu(m))
            if casam:
                achado = (prof, c, casam)
                break
        if achado is None:
            sem_casamento.append(a)
            raiz = cad[-1]
            porque.append(f"assunto {a} (sob {raiz} {_nome(replica, raiz) or ''}) não tem área do Dissero: sem módulo "
                          "da área, siga pelo cível residual ou pelo público, conforme o ente no polo, e diga isso ao "
                          "advogado")
            continue
        prof, c, casam = achado
        for mid in casam:
            if prefs.get(mid) == "desligada":
                descartadas.append({"area": mid, "motivo": "desligada no perfil", "assunto": a})
                continue
            candidatos.append({"area": mid, "nome": modulos[mid]["nome"], "assunto": a, "casou_em": c,
                               "profundidade": prof, "nivel": len(_cadeia(A, c)),
                               "processual": cad[-1] == RAIZ_PROCESSUAL,
                               "inativo": bool(A[str(a)][1] & _INATIVO_TPU),
                               "ligada": prefs.get(mid) == "ligada"})




    candidatos.sort(key=lambda x: (x["processual"], -x["nivel"], x["profundidade"], x["inativo"], not x["ligada"],
                                   assuntos.index(x["assunto"]), x["area"]))
    area = candidatos[0] if candidatos else None
    if area:
        nome_c = _nome(replica, area["casou_em"]) or ""
        onde = (f"assunto {area['assunto']} {nome_c}" if area["casou_em"] == area["assunto"]
                else f"assunto {area['assunto']} sob {area['casou_em']} {nome_c}")
        porque.append(onde.rstrip()
                      + f" → área {area['area']}"
                      + (f" (subindo {area['profundidade']} nível(is) a partir do assunto)" if area["profundidade"] else ""))
        empate = [c for c in candidatos[1:] if (c["nivel"], c["profundidade"]) == (area["nivel"], area["profundidade"])
                  and c["area"] != area["area"]]
        if empate:
            porque.append("empate na mesma profundidade com " + ", ".join(c["area"] for c in empate)
                          + ": as etiquetas e o advogado decidem")

    todos = {c for cad in cadeias.values() for c in cad}
    cad_classe = _cadeia(C, classe) if isinstance(classe, int) else []
    etiquetas = {}
    if cnj:
        try:
            import numero_cnj
            comp = numero_cnj.componentes(cnj)
        except Exception:
            comp = None
        if comp and comp.get("valido", True):
            etiquetas["ramo"] = comp.get("segmento_nome")
            trib = numero_cnj.tribunal_de_origem(cnj) or ()
            etiquetas["tribunal"] = "/".join(trib) or None
        elif comp:
            porque.append("número CNJ com dígito verificador incorreto: ramo e tribunal não foram tirados dele")
    if cad_classe:
        raiz_c = cad_classe[-1]
        etiquetas["procedimento"] = _nome(replica, raiz_c, "nomes_classes") or str(raiz_c)
        etiquetas["classe"] = _nome(replica, classe, "nomes_classes") or classe
    penal = bool(todos & ASSUNTOS_PENAIS) or bool(set(cad_classe) & CLASSES_PENAIS)
    etiquetas.update({
        "materia_penal": penal,
        "relacao_de_consumo": ASSUNTO_CONSUMO in todos,
        "ente_publico_no_polo": bool(ente_publico),
        "execucao_fiscal": ASSUNTO_DIVIDA_ATIVA in todos or CLASSE_EXECUCAO_FISCAL in cad_classe,
    })
    sig_tpu = any(A[str(a)][1] & _SIGILOSO_TPU for a in assuntos if str(a) in A)
    etiquetas["sigilo"] = {
        "assunto_sigiloso_na_tpu": sig_tpu,
        "nivel_sigilo_no_datajud": nivel_sigilo,
        "declarado_pelo_advogado": sigiloso_declarado,
        "regra": ("a marca da TPU SOMA à declaração do advogado e nunca a substitui nem a dispensa: assunto sigiloso "
                  "sugere a rota local e a pergunta ao advogado; a falta da marca não libera nada"),
    }
    if sig_tpu and sigiloso_declarado is not True:
        porque.append("a TPU marca o assunto como sigiloso: sugira a rota local e pergunte ao advogado")
    if isinstance(nivel_sigilo, int) and nivel_sigilo > 0 and sigiloso_declarado is not True:
        porque.append(f"o DataJud traz nível de sigilo {nivel_sigilo} para o processo: indício que soma à declaração do "
                      "advogado; sugira a rota local e pergunte")

    agente = agente_da_area(area["area"]) if area else None
    sem_modulo = area is None and bool(assuntos)
    if sem_modulo:

        agente = "dissero:redator-publico" if ente_publico else "dissero:redator-civel"
        porque.append(f"nenhuma área do Dissero para os assuntos: redator residual {agente} "
                      + ("(ente público no polo)" if ente_publico else "(cível residual)") + "; diga ao advogado que "
                      "não há módulo da área")
    if area:
        mid = area["area"]
        regra = None
        ramo = str(etiquetas.get("ramo") or "")
        if penal:
            agente, regra = "dissero:redator-criminal", "matéria penal"
        elif "trabalho" in _norm(ramo):
            agente, regra = "dissero:redator-trabalhista", "processo da Justiça do Trabalho"
        elif mid == "militar":
            agente, regra = "dissero:redator-publico", "militar sem matéria penal (administrativo)"
        elif etiquetas["execucao_fiscal"]:
            agente, regra = "dissero:redator-empresarial-tributario", "execução fiscal ou ação do contribuinte"
        elif mid == "medico-saude":
            agente, regra = (("dissero:redator-publico", "saúde contra ente público") if ente_publico else
                             ("dissero:redator-civel", "saúde entre particulares ou com plano de saúde"))
        elif mid == "ambiental":
            agente, regra = (("dissero:redator-publico", "ambiental com ente público no polo") if ente_publico else
                             ("dissero:redator-civel", "ambiental entre particulares"))
        elif mid == "transito":
            agente, regra = (("dissero:redator-publico", "trânsito administrativo") if ASSUNTO_TRANSITO_ADM in todos
                             else ("dissero:redator-civel", "trânsito fora do administrativo"))
        elif mid == "digital-lgpd" and ente_publico:
            agente, regra = "dissero:redator-publico", "proteção de dados com a autoridade pública no polo"
        if regra:
            porque.append(f"etiqueta «{regra}» → {agente}")
    return {"rota": "tpu", "versao_tpu": replica.get("versao"), "data_tpu": replica.get("data"),
            "area": area["area"] if area else None, "candidatos": candidatos, "agente": agente,
            "sem_modulo": sem_modulo, "descartadas_pelo_perfil": descartadas,
            "etiquetas": etiquetas, "sem_casamento": sem_casamento, "porque": porque,
            "regra": "sugestão pelo código do processo: o advogado confirma a área; o cartório pode ter lançado o "
                     "assunto errado"}


def rotear(texto, modulos, prefs):
    tn = " " + _norm(texto) + " "
    rt = _raizes(texto)
    pos = _posicoes(rt)
    cands, descartadas = [], []
    for mid, m in modulos.items():
        pref = prefs.get(mid, "auto")
        acertos = [g for g in m["gatilhos"] if _casa(g, tn, rt, pos)]
        if pref == "desligada":
            if acertos:
                descartadas.append({"area": mid, "motivo": "desligada no perfil", "gatilhos": acertos})
            continue
        if not acertos and pref != "ligada":
            continue
        cen = []
        for c in m["cenarios"]:
            palavras = list(c.get("palavras") or []) + [c["instituto"]]
            bate = any(_casa(p, tn, rt, pos) for p in palavras if p)
            cen.append({"instituto": c["instituto"], "cenario": c["cenario"], "casou": bate})
        cen.sort(key=lambda x: (not x["casou"], x["cenario"]))


        pontos = sum(max(1, len(_norm(g).split())) for g in acertos) + (2 if pref == "ligada" else 0)
        situacao = situacao_revisao(m["estado_revisao"])
        cands.append({"area": mid, "nome": m["nome"], "squad": _squad_da_area(mid), "agente": agente_da_area(mid),
                      "preferencia": pref, "pontos": pontos,
                      "gatilhos": acertos, "cenarios_sugeridos": [c for c in cen if c["casou"]][:5] or cen[:3],
                      "revisado_por_advogado": situacao == "revisado",
                      "situacao_revisao": situacao,
                      "modo_revisao": m["estado_revisao"].get("modo"),
                      "aviso_revisao": None if situacao != "pendente" else
                      "módulo não revisado por advogado da área: base legal com fonte, jurisprudência [A CONFIRMAR]"})
    cands.sort(key=lambda x: (-x["pontos"], x["area"]))
    return cands, descartadas


def main(argv=None):
    ap = argparse.ArgumentParser(description="Sugere módulo de área e cenários para um pedido, respeitando o perfil")
    ap.add_argument("--texto", help="texto do pedido do advogado")
    ap.add_argument("--listar", action="store_true", help="lista módulos válidos e preferências")
    ap.add_argument("--perfil"); ap.add_argument("--sem-perfil", dest="sem_perfil", action="store_true")
    ap.add_argument("--areas", help="pasta de módulos (padrão: o índice roteamento_areas.json, gerado do acervo)")
    ap.add_argument("--resumo", action="store_true")
    ap.add_argument("--assuntos", help="códigos de assunto da TPU do processo (do DataJud), separados por vírgula")
    ap.add_argument("--classe", type=int, help="código da classe da TPU do processo (do DataJud)")
    ap.add_argument("--cnj", help="número CNJ do processo (ramo e tribunal)")
    ap.add_argument("--ente-publico", dest="ente_publico", action="store_true",
                    help="há ente público no polo (briefing ou diligência cadastral)")
    ap.add_argument("--nivel-sigilo", dest="nivel_sigilo", type=int,
                    help="o nivelSigilo do processo no DataJud (indício que soma à declaração do advogado)")
    ap.add_argument("--sigiloso-declarado", dest="sigiloso_declarado", choices=("sim", "nao"),
                    help="o que o advogado declarou sobre sigilo (a TPU só soma)")
    a = ap.parse_args(argv)
    if a.assuntos is not None:
        try:
            cods = [int(x) for x in a.assuntos.replace(" ", "").split(",") if x]
        except ValueError:
            print(json.dumps({"schema_version": SCHEMA, "ok": False, "codigo": "uso_invalido",
                              "erro": "--assuntos leva códigos numéricos separados por vírgula"}, ensure_ascii=False))
            return 2
        replica = ler_replica()
        modulos, invalidos = carregar_modulos(a.areas)
        if replica is None:
            print(json.dumps({"schema_version": SCHEMA, "ok": False, "codigo": "replica_tpu_ausente",
                              "erro": "a réplica da TPU não está nesta cópia: siga pelo roteamento por texto"},
                             ensure_ascii=False))
            return 1
        decl = {"sim": True, "nao": False}.get(a.sigiloso_declarado)
        perfil_tpu, _orig = (None, None) if a.sem_perfil else carregar_perfil(a.perfil)
        prefs_tpu, _av = preferencias(perfil_tpu)
        out = rotear_por_tpu(cods, a.classe, modulos, replica, a.cnj, a.ente_publico, decl, prefs_tpu,
                             a.nivel_sigilo)
        out.update({"schema_version": SCHEMA, "ok": True, "sugestao": True, "invalidos": invalidos})
        if a.texto:
            perfil, origem = (None, None) if a.sem_perfil else carregar_perfil(a.perfil)
            prefs, _avisos = preferencias(perfil)
            out["por_texto"] = rotear(a.texto, modulos, prefs)[0][:3]
        print(json.dumps(out, ensure_ascii=False))
        return 0
    modulos, invalidos = carregar_modulos(a.areas)


    sem_indice = any(i.get("modulo") == "*" for i in invalidos)
    perfil, origem = (None, None) if a.sem_perfil else carregar_perfil(a.perfil)
    prefs, avisos = preferencias(perfil)
    if a.listar or not a.texto:
        out = {"schema_version": SCHEMA, "modulos": [{"id": k, "nome": m["nome"], "preferencia": prefs.get(k, "auto"),
                                                       "gatilhos": len(m["gatilhos"]), "cenarios": len(m["cenarios"]),
                                                       "situacao_revisao": situacao_revisao(m["estado_revisao"])} for k, m in modulos.items()],
               "invalidos": invalidos, "perfil": origem, "avisos": avisos}
        if not a.texto and not a.listar:
            out["erro"] = "informe --texto ou --listar"
        elif sem_indice:
            out.update({"codigo": "indice_ausente", "erro": MOTIVO_SEM_INDICE})
        print(json.dumps(out, ensure_ascii=False))
        return (1 if sem_indice else 0) if (a.listar or a.texto) else 2
    cands, descartadas = rotear(a.texto, modulos, prefs)
    out = {"schema_version": SCHEMA, "sugestao": True, "areas": cands, "descartadas_pelo_perfil": descartadas,
           "sem_area": (not cands) and not sem_indice, "invalidos": invalidos, "perfil": origem, "avisos": avisos,
           "regra": "sugestão: o advogado confirma a área; módulo desligado no perfil nunca é sugerido; jurisprudência do módulo vai como [A CONFIRMAR] até a verificação"}
    if sem_indice:
        out.update({"codigo": "indice_ausente", "erro": MOTIVO_SEM_INDICE})
    if a.resumo:
        if sem_indice:
            print(f"Roteamento por área indisponível: {MOTIVO_SEM_INDICE}.")
        elif not cands:
            print("Nenhum módulo de área casou com o pedido (o rito segue pelo catálogo geral).")
        for c in cands:
            print(f"- {c['nome']} ({c['area']}, {c['preferencia']}): gatilhos {', '.join(c['gatilhos']) or '—'} → cenários "
                  + ", ".join(f"{x['cenario']} ({x['instituto']})" for x in c["cenarios_sugeridos"])
                  + (f" · squad: squad.py init --area {c['area']}" if c.get("squad") else "")
                  + (" · NÃO REVISADO" if c["situacao_revisao"] == "pendente" else ""))
    print(json.dumps(out, ensure_ascii=False))
    return 1 if sem_indice else 0


if __name__ == "__main__":
    sys.exit(main())
