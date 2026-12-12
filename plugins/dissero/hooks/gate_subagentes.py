#!/usr/bin/env python3
# -*- coding: utf-8 -*-
'gate_subagentes.py — hook PreToolUse: APROVAÇÃO ANTES DO DISPARO de subagente (§13).'



















































import sys, os, json, re, time
try:
    from shell_seguro import citar as _citar, FRASE_MARCADOR
except ImportError:
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from shell_seguro import citar as _citar, FRASE_MARCADOR

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
try:
    import caso_raiz
except Exception:
    caso_raiz = None

try:
    import escolha_especialistas as _opcao
except Exception:
    _opcao = None

try:
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
except Exception:
    pass


TOOLS_SUBAGENTE = ("Task", "Agent")


PADRAO_SIMULTANEOS = 2
PADRAO_ONDAS = 1

LEDGER_NAME = "PROVENIENCIA.jsonl"
AUTORIZACAO_NAME = "AUTORIZACAO_SUBAGENTES.json"


def _full_str(x):
    return isinstance(x, str) and bool(x.strip())


def _deny(motivo):
    return {"hookSpecificOutput": {"hookEventName": "PreToolUse",
                                   "permissionDecision": "deny",
                                   "permissionDecisionReason": motivo}}


def _cwd(evento):
    c = evento.get("cwd")
    return c if _full_str(c) else os.getcwd()


def _na_raiz(nome, cwd, session_id):
    'Caminho do arquivo de controle na RAIZ DO CASO. Sem o módulo (ou com ele em pane),'

    if caso_raiz is not None:
        try:
            return caso_raiz.arquivo(nome, cwd=cwd, session_id=session_id)
        except Exception:
            pass
    return os.path.join(cwd, nome)


def contar_disparos(ledger_path, session_id):
    'Disparos REAIS já registrados para a sessão. Ledger ausente/ilegível → 0 (fail-open de'

    if not _full_str(ledger_path) or not os.path.exists(ledger_path):
        return 0
    n = 0
    try:
        with open(ledger_path, encoding="utf-8", errors="replace") as fh:
            for linha in fh:
                linha = linha.strip()
                if not linha:
                    continue
                try:
                    d = json.loads(linha)
                except Exception:
                    continue
                if not isinstance(d, dict) or d.get("evento") != "SubagentStart":
                    continue


                if _full_str(session_id) and _full_str(d.get("session_id")):
                    if d.get("session_id").strip() != session_id.strip():
                        continue
                n += 1
    except Exception:
        return 0
    return n


def contar_inicios_por_tipo(ledger_path, session_id):
    '{agent_type: SubagentStart da sessão} no mesmo ledger, com o mesmo filtro de sessão de `contar_disparos`.'






    out = {}
    if not _full_str(ledger_path) or not os.path.exists(ledger_path):
        return out
    try:
        with open(ledger_path, encoding="utf-8", errors="replace") as fh:
            for linha in fh:
                linha = linha.strip()
                if not linha:
                    continue
                try:
                    d = json.loads(linha)
                except Exception:
                    continue
                if not isinstance(d, dict) or d.get("evento") != "SubagentStart":
                    continue
                if _full_str(session_id) and _full_str(d.get("session_id")):
                    if d.get("session_id").strip() != session_id.strip():
                        continue
                t = d.get("agent_type")
                if _full_str(t):
                    out[t.strip()] = out.get(t.strip(), 0) + 1
    except Exception:
        return {}
    return out


def desconto_do_orcamento_proprio(consumo, consumo_verif, inicios):
    'Quantos disparos da sessão saem do gasto comum: os liberados pelo orçamento próprio (leitura em blocos,'


    return (min(sum(consumo.values()), inicios.get(TIPO_LEITOR, 0))
            + min(sum(consumo_verif.values()), inicios.get(TIPO_VERIFICADOR, 0)))


def ler_autorizacao(path, session_id):
    'Autorização VÁLIDA para esta sessão → dict; senão None. Autorização de outra sessão'

    if not _full_str(path) or not os.path.exists(path):
        return None
    try:
        d = json.loads(open(path, encoding="utf-8").read())
    except Exception:
        return None
    if not isinstance(d, dict):
        return None
    if _full_str(session_id) and _full_str(d.get("session_id")):
        if d.get("session_id").strip() != session_id.strip():
            return None
    elif not _full_str(d.get("session_id")):
        return None
    return d


def _inteiro(v, padrao):
    return v if isinstance(v, int) and not isinstance(v, bool) and v > 0 else padrao


def soma_acrescimos(autorizacao):
    'Agentes acrescidos ao aval por `autorizar_subagentes.py --somar` (novo ciclo na sessão).'




    lista = autorizacao.get("acrescimos") if isinstance(autorizacao, dict) else None
    if not isinstance(lista, list):
        return 0
    return sum(a["agentes"] for a in lista
               if isinstance(a, dict) and _inteiro(a.get("agentes"), 0) > 0)


def _soma_bruta_do_uso(autorizacao, uso):
    lista = autorizacao.get("acrescimos") if isinstance(autorizacao, dict) else None
    if not isinstance(lista, list):
        return 0
    return sum(a["agentes"] for a in lista
               if isinstance(a, dict) and _inteiro(a.get("agentes"), 0) > 0 and a.get("uso") == uso)


def soma_leitura_bruta(autorizacao):
    """Todos os acréscimos marcados como leitura, válidos ou não: nenhum deles é orçamento comum."""
    return _soma_bruta_do_uso(autorizacao, "leitura_em_blocos")


def soma_verificacao_bruta(autorizacao):
    """Todos os acréscimos marcados como verificação de citações, válidos ou não: nenhum é orçamento comum."""
    return _soma_bruta_do_uso(autorizacao, USO_VERIFICACAO)


def teto(autorizacao):
    """Orçamento de subagentes da sessão: max_simultaneos × ondas + soma dos acréscimos."""
    if not autorizacao:
        return PADRAO_SIMULTANEOS * PADRAO_ONDAS, PADRAO_SIMULTANEOS, PADRAO_ONDAS, False
    s = _inteiro(autorizacao.get("max_simultaneos"), PADRAO_SIMULTANEOS)
    o = _inteiro(autorizacao.get("ondas"), PADRAO_ONDAS)
    return s * o + soma_acrescimos(autorizacao), s, o, True






















TIPO_LEITOR = "dissero:leitor-de-documentos"
USO_LEITURA = "leitura_em_blocos"
CONSUMO_LEITURA = "LEITURA_EM_BLOCOS.jsonl"


_MARCA_LEITOR = re.compile(r"\A\s*\[Dissero · leitor de documentos (\d+)/(\d+) · ([0-9a-f]{16})\]")


def _por_documento(autorizacao, uso):
    lista = autorizacao.get("acrescimos") if isinstance(autorizacao, dict) else None
    out = {}
    if isinstance(lista, list):
        for a in lista:
            if (isinstance(a, dict) and a.get("uso") == uso and _full_str(a.get("documento"))
                    and _inteiro(a.get("agentes"), 0) > 0):
                doc = a["documento"].strip()
                out[doc] = out.get(doc, 0) + a["agentes"]
    return out


def leitura_por_documento(autorizacao):
    """{documento: agentes autorizados} somando os acréscimos de leitura válidos."""
    return _por_documento(autorizacao, USO_LEITURA)












TIPO_VERIFICADOR = "dissero:verificador"
USO_VERIFICACAO = "verificacao_de_citacoes"
CONSUMO_VERIFICACAO = "VERIFICACAO_DE_CITACOES.jsonl"
_MARCA_VERIFICADOR = re.compile(r"\A\s*\[Dissero · verificador · ([0-9a-f]{16}) · (\d+)/(\d+)\]")


def verificacao_por_documento(autorizacao):
    """{documento: verificadores autorizados} somando os acréscimos de verificação válidos."""
    return _por_documento(autorizacao, USO_VERIFICACAO)


def _verificador(evento):
    """(documento, k, n) quando o Agent é do tipo do verificador do plugin e o pedido começa pela marca; senão None."""
    entrada = evento.get("tool_input") if isinstance(evento.get("tool_input"), dict) else {}
    tipo = entrada.get("subagent_type")
    if not (_full_str(tipo) and tipo.strip() == TIPO_VERIFICADOR):
        return None
    prompt = entrada.get("prompt")
    m = _MARCA_VERIFICADOR.match(prompt) if _full_str(prompt) else None
    if not m:
        return None
    return m.group(1), int(m.group(2)), int(m.group(3))


def ler_consumo(path, session_id):
    """{documento: leitores já liberados} desta sessão. Arquivo ausente/ilegível → {}."""
    out = {}
    if not _full_str(path) or not os.path.exists(path):
        return out
    try:
        with open(path, encoding="utf-8", errors="replace") as fh:
            for linha in fh:
                try:
                    d = json.loads(linha)
                except Exception:
                    continue
                if not isinstance(d, dict) or not _full_str(d.get("documento")):
                    continue
                if _full_str(session_id) and _full_str(d.get("session_id")) and d["session_id"].strip() != session_id.strip():
                    continue
                out[d["documento"].strip()] = out.get(d["documento"].strip(), 0) + 1
    except Exception:
        return {}
    return out


def _leitor(evento):
    '(documento, k, n) quando o Agent é do tipo do leitor do plugin e o pedido começa pela marca de leitor'

    entrada = evento.get("tool_input") if isinstance(evento.get("tool_input"), dict) else {}
    tipo = entrada.get("subagent_type")
    if not (_full_str(tipo) and tipo.strip() == TIPO_LEITOR):
        return None
    prompt = entrada.get("prompt")
    m = _MARCA_LEITOR.match(prompt) if _full_str(prompt) else None
    if not m:
        return None
    return m.group(3).strip(), int(m.group(1)), int(m.group(2))


def _registrar_consumo(path, session_id, documento, k, campo="bloco"):




    try:
        with open(path, "a", encoding="utf-8") as fh:
            fh.write(json.dumps({"session_id": session_id, "documento": documento, campo: k,
                                 "ts": int(time.time())}, ensure_ascii=False) + "\n")
    except Exception:
        pass


_MARCA_SOLTA = re.compile(r"AGENTE DEDICADO do Cap[ií]tulo", re.I)


def conferir_briefing(evento):
    "Briefing do agente de capítulo → ('deny', motivo), ('aviso', texto) ou None."


    entrada = evento.get("tool_input") if isinstance(evento.get("tool_input"), dict) else {}
    prompt = entrada.get("prompt")
    if not (_full_str(prompt) and _MARCA_SOLTA.search(prompt)):
        return None
    try:
        import gate_entrega_subagente as ges
        cap = ges.capitulo_do_briefing(prompt)
        erros = ges.validar_briefing(prompt) if cap else []
    except Exception:
        return None
    if cap is None:
        return ("aviso", "[Dissero · subagentes] O pedido cita o AGENTE DEDICADO do Capítulo, mas não começa pelo "
                "cabeçalho \"# HANDOFF — CAPÍTULO <N>\": se é o agente de capítulo, ele vai sem a "
                "conferência da devolução. Despache o HANDOFF_CAP_<N> inteiro, a começar pelo "
                "cabeçalho. Se o pedido é de verificador ou da turma, siga.")
    if not erros:
        return None
    codigos = ", ".join(dict.fromkeys(e["codigo"] for e in erros))
    detalhes = "; ".join(e["detalhe"] for e in erros)



    novas = [t for t in ("Partes por papel processual", "Devolução") if ges._secao(prompt, t) is None]
    if novas and all(ges._secao(prompt, t) is not None for t in ges.SECOES_BRIEFING if t not in novas):
        return ("deny", f"Briefing do agente de capítulo recusado ({codigos}): {detalhes}. O "
                        f"HANDOFF_CAP_{cap} parece gerado pelo modelo anterior do Template 3, que não "
                        f"tinha {' nem '.join('«' + t + '»' for t in novas)}. Basta acrescentar "
                        + " e ".join(_SECAO_NOVA[t] for t in novas)
                        + " (references/templates-controles.md, Template 3) e despachar de novo; o "
                          "resto do handoff fica como está.")
    return ("deny", f"Briefing do agente de capítulo recusado ({codigos}): {detalhes}. Preencha o "
                    f"HANDOFF_CAP_{cap} pelo Template 3 (partes por papel processual) antes de despachar.")



_SECAO_NOVA = {
    "Partes por papel processual": (
        "a seção «## 2. Partes por papel processual», uma linha por parte começando pelo papel e "
        "sem nome, CPF ou CNPJ («- Autora: pessoa física; ...», «- Ré: pessoa jurídica; ...»)"),
    "Devolução": (
        "a seção «## 8. Devolução», que manda gravar <temp>/DEVOLUCAO_CAP_<N>.json pelo contrato "
        "dissero.devolucao_capitulo.v1 antes de parar"),
}







try:
    import agentes_dissero as _agentes
except Exception:
    _agentes = None


def _marca_do_agente(nome):
    return re.compile(r"\A\s*\[Dissero · " + re.escape(nome) + r"(?: · [^\]\n]*)?\]")


def _opcao_desligada(evento):
    'Motivo (str) quando o advogado não ligou os agentes especialistas neste caso, ou None (piloto da 3.6.0:'

    if _opcao is None:
        motivo = "o registro da opção não se lê nesta cópia"
    else:
        try:
            arq = _na_raiz(_opcao.NOME, _cwd(evento), evento.get("session_id"))
            sim, motivo = _opcao.ligado(arq)
        except Exception:
            sim, motivo = False, "o registro da opção não se lê"
        if sim:
            return None
    frase = _opcao.FRASES["ligado"] if _opcao is not None else "usar os agentes especialistas"
    return (f"Os agentes especialistas do Dissero só trabalham quando o advogado pede, com a frase «{frase}» "
            f"registrada neste caso ({motivo}). Faça esta fase no fio principal, como de costume; o Conselho segue "
            "pelo agente geral. Não ofereça a opção nem a ligue por ele.")


def conferir_tipo(evento):
    """Motivo de negação (str) para Agent de tipo do Dissero fora das regras, ou None."""
    entrada = evento.get("tool_input") if isinstance(evento.get("tool_input"), dict) else {}
    tipo = entrada.get("subagent_type")
    if _agentes is None:
        if _full_str(tipo) and tipo.strip().lower().startswith("dissero:") and tipo.strip() != TIPO_LEITOR:
            return "A lista dos agentes do Dissero não carregou nesta cópia; o agente do plugin não pode ser usado agora."
        return None
    try:
        cinto = _agentes.cinto_de(tipo)
    except Exception:
        return None
    if cinto in (None, "leitor"):
        return None
    if cinto == "desconhecido":
        return (f"Tipo de agente «{str(tipo).strip()}» não é um dos agentes do Dissero. Use um dos tipos do plugin, "
                "ou o agente geral com o papel no pedido.")
    if cinto in ("redator", "julgador"):
        desligada = _opcao_desligada(evento)
        if desligada:
            return desligada
    nome = str(tipo).strip()[len(_agentes.PREFIXO):]
    prompt = entrada.get("prompt") if _full_str(entrada.get("prompt")) else ""
    if cinto == "verificador":

        m = _MARCA_VERIFICADOR.match(prompt)
        if not m:
            return ("O pedido ao verificador de citações tem de começar pela marca que o plano da verificação gera, "
                    "«[Dissero · verificador · <código do texto> · k/N]»; na linha seguinte, «Regras:» com o papel do "
                    "verificador; depois, o lote ou o arquivo dele. Gere o pedido do lote com «pedido --arquivo» e "
                    "despache o «prompt» que ele devolve (ou, sem ele, o texto do arquivo) como saiu, sem acrescentar "
                    "nada.")
        if not 1 <= int(m.group(2)) <= int(m.group(3)):
            return ("Na marca do verificador, o lote k vai de 1 ao total N de lotes do plano (k/N). Gere o pedido do "
                    "lote pelo plano da verificação e despache-o como saiu.")
        return _forma_do_pedido(cinto, nome, prompt)


    if cinto != "redator" and _marca_do_agente(nome).match(prompt):
        return _forma_do_pedido(cinto, nome, prompt)
    if cinto == "redator" and prompt:
        try:
            import gate_entrega_subagente as ges
            cap = ges.capitulo_do_briefing(prompt)
            erros = ges.validar_briefing(prompt) if cap else None
        except Exception:
            return None
        if cap is not None:
            if not erros:
                return None
            codigos = ", ".join(dict.fromkeys(e["codigo"] for e in erros))
            detalhes = "; ".join(e["detalhe"] for e in erros)
            return (f"Briefing do redator de capítulo recusado ({codigos}): {detalhes}. Preencha o HANDOFF_CAP_{cap} "
                    "pelo Template 3 antes de despachar.")
        if _marca_do_agente(nome).match(prompt):


            if _HANDOFF_EM_QUALQUER_LUGAR.search(prompt):
                return ("O HANDOFF do capítulo tem de vir logo depois da marca e da linha «Regras:», sem nada entre "
                        "eles. Monte o pedido de novo nessa ordem e despache.")
            return _forma_do_pedido(cinto, nome, prompt)
    exigido = f"[Dissero · {nome} · <código do caso>]"
    extra = " ou pelo cabeçalho do HANDOFF do capítulo" if cinto == "redator" else ""
    return (f"O pedido ao agente {str(tipo).strip()} tem de começar pela marca {exigido}{extra}; na linha seguinte, "
            "«Regras:» com os recursos; depois, o briefing completo. Monte o pedido de novo nessa forma e despache.")



_HANDOFF_EM_QUALQUER_LUGAR = re.compile(r"^\s*#\s*HANDOFF\s*[—–-]\s*CAP", re.M | re.I)
_REGRAS_LOGO_DEPOIS = re.compile(r"\A[^\n]*\](?:[ \t]*\n)+[ \t]*Regras:[ \t]*(?:\S|\n[ \t]*[-*]?[ \t]*\S)")
ASSENTOS_DO_JULGADOR = frozenset(("relator", "merito", "coerencia", "escrita", "conformidade", "vogal5", "vogal6", "light"))


def _sem_acento(t):
    import unicodedata
    return "".join(c for c in unicodedata.normalize("NFKD", t or "") if not unicodedata.combining(c)).casefold()


def _forma_do_pedido(cinto, nome, prompt):
    """Motivo (str) quando o pedido com a marca não tem a forma fixada, ou None."""
    if not _REGRAS_LOGO_DEPOIS.match(prompt.lstrip()):
        return (f"Depois da marca do agente {_agentes.PREFIXO}{nome}, a linha seguinte é «Regras:» com os recursos que "
                "ele carrega pelo conector; depois vem o briefing. Monte o pedido de novo nessa forma e despache.")
    if cinto == "julgador":
        partes = [p.strip() for p in prompt.lstrip().split("]", 1)[0].split("·")]
        assento = _sem_acento(partes[3]) if len(partes) >= 4 else ""
        if assento not in ASSENTOS_DO_JULGADOR:
            return ("A marca do julgador termina pelo assento: relator, merito, coerencia, escrita, conformidade, "
                    "vogal5, vogal6 ou light (por exemplo «[Dissero · julgador · caso-… · merito]»).")
    return None


def decidir(evento, ledger_path=None, autorizacao_path=None):
    """Núcleo: evento PreToolUse → dict de deny, dict de aviso OU None (sem decisão)."""
    if not isinstance(evento, dict):
        return None
    tool = evento.get("tool_name")
    if not (_full_str(tool) and tool.strip() in TOOLS_SUBAGENTE):
        return None

    motivo_tipo = conferir_tipo(evento)
    if motivo_tipo:
        return _deny(motivo_tipo)
    briefing = conferir_briefing(evento)
    if briefing and briefing[0] == "deny":
        return _deny(briefing[1])
    negado = _decidir_teto(evento, ledger_path, autorizacao_path)
    if negado or not briefing:
        return negado
    return {"hookSpecificOutput": {"hookEventName": "PreToolUse", "additionalContext": briefing[1]}}


def _decidir_teto(evento, ledger_path=None, autorizacao_path=None):
    """Teto de disparos da sessão (§13): dict de deny OU None."""

    cwd = _cwd(evento)
    session_id = evento.get("session_id") if _full_str(evento.get("session_id")) else ""
    ledger = ledger_path or os.environ.get("DSR_PROV_LEDGER") or _na_raiz(LEDGER_NAME, cwd, session_id)
    autz = autorizacao_path or os.environ.get("DSR_AUTORIZACAO") or _na_raiz(AUTORIZACAO_NAME, cwd, session_id)

    autorizacao = ler_autorizacao(autz, session_id)
    limite, simult, ondas, tem_aval = teto(autorizacao)
    ja = contar_disparos(ledger, session_id)

    por_doc = leitura_por_documento(autorizacao) if tem_aval else {}
    consumo_path = _na_raiz(CONSUMO_LEITURA, cwd, session_id)
    consumo = ler_consumo(consumo_path, session_id)
    leitor = _leitor(evento)
    if leitor and por_doc:
        doc, k, n = leitor
        autorizados = por_doc.get(doc, 0)
        if 1 <= k <= n <= autorizados and consumo.get(doc, 0) < autorizados:
            _registrar_consumo(consumo_path, session_id, doc, k)
            return None
    por_verif = verificacao_por_documento(autorizacao) if tem_aval else {}
    consumo_verif_path = _na_raiz(CONSUMO_VERIFICACAO, cwd, session_id)
    consumo_verif = ler_consumo(consumo_verif_path, session_id)
    verificador = _verificador(evento)
    if verificador and por_verif:
        doc, k, n = verificador
        autorizados = por_verif.get(doc, 0)
        if 1 <= k <= n <= autorizados and consumo_verif.get(doc, 0) < autorizados:
            _registrar_consumo(consumo_verif_path, session_id, doc, k, campo="lote")
            return None
    limite_comum = limite - ((soma_leitura_bruta(autorizacao) + soma_verificacao_bruta(autorizacao)) if tem_aval else 0)

    ja = max(0, ja - desconto_do_orcamento_proprio(consumo, consumo_verif, contar_inicios_por_tipo(ledger, session_id)))
    if ja < limite_comum:
        return None
    limite = limite_comum

    sid = _citar(session_id) if session_id else "<id da sessão>"


    conta = (f"A contagem é cumulativa na sessão: entram os agentes de ciclos anteriores (do "
             f"Conselho inclusive), e regravar o aval não a zera. Para ESTE disparo o teto "
             f"precisa ser {ja + 1}; para um novo ciclo de K agentes, {ja} + K (Conselho "
             f"light: 1; Conselho completo: 5, ou 7 com o art. 942). O ciclo completo dispara "
             f"5 a 7 agentes de alto custo e pode esgotar o limite de uso de um plano "
             f"individual: ofereça ao advogado o Conselho light antes do completo.")
    if tem_aval:

        extra = (soma_acrescimos(autorizacao) - soma_leitura_bruta(autorizacao)
                 - soma_verificacao_bruta(autorizacao))
        composicao = f"{simult} simultâneos × {ondas} onda(s)"
        if extra:
            composicao += f" + {extra} de acréscimo(s)"
        return _deny(
            f"DISPARO DE SUBAGENTE BLOQUEADO (governança §13): a sessão já disparou {ja} "
            f"agente(s) e a autorização vigente cobre {limite} ({composicao}, escopo: "
            f"{autorizacao.get('escopo') or 'não declarado'}). {conta} Só com aval EXPRESSO do "
            f"advogado para o novo ciclo — pergunte a ele; este bloqueio não autoriza nada —, "
            f"registre o acréscimo ANTES de disparar: "
            f"`python scripts/autorizar_subagentes.py --session-id {sid} --somar K "
            f"--escopo <palavras do advogado>` (K = agentes do ciclo; o aval original fica "
            f"preservado em {AUTORIZACAO_NAME} e o acréscimo vale só para esta sessão). {FRASE_MARCADOR}")
    return _deny(
        f"DISPARO DE SUBAGENTE BLOQUEADO (governança §13): sem aval expresso o teto é "
        f"{PADRAO_SIMULTANEOS} agentes em 1 onda, e a sessão já disparou {ja}. "
        f"{_onde_procurou(autz, session_id)} {conta} "
        f"Aprovação vale ANTES do efeito: peça o aval EXPRESSO ao advogado e registre "
        f"{AUTORIZACAO_NAME} na RAIZ DO CASO rodando "
        f"`python scripts/autorizar_subagentes.py --session-id {sid} "
        f"--max-simultaneos N --ondas N --escopo <palavras do advogado>`, com N × N de pelo menos {ja + 1} "
        f"(ele resolve a raiz e preenche 'concedido_em'). A turma do Conselho (5 +2 do art. "
        f"942) é o caso previsto — mas também exige o aval registrado. {FRASE_MARCADOR}")


def _onde_procurou(autz, session_id):
    'O que a recusa consultou (E7 do teste do titular, 22/10/2026): a sessão corrente e o'


    sessao = session_id or "(sem id de sessão no evento)"
    try:
        d = json.loads(open(autz, encoding="utf-8").read()) if _full_str(autz) and os.path.exists(autz) else None
    except Exception:
        d = None
    if isinstance(d, dict) and _full_str(d.get("session_id")) and d.get("session_id").strip() != session_id.strip():
        return (f"Há aval em {autz}, mas para a sessão {d.get('session_id').strip()}, e esta sessão é "
                f"{sessao}: o aval vale por sessão.")
    return f"Procurei o aval em {autz or '(raiz do caso não resolvida)'}, para a sessão {sessao}, e não há."


def main():
    try:
        raw = sys.stdin.read()
    except Exception:
        raw = ""
    try:
        ev = json.loads(raw) if raw and raw.strip() else {}
    except Exception:
        ev = {}
    try:
        saida = decidir(ev)
    except Exception:
        saida = None
    if saida:
        print(json.dumps(saida, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
