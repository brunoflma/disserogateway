#!/usr/bin/env python3
# -*- coding: utf-8 -*-
'escolha_do_metodo.py — a ESCOLHA do advogado entre a minuta rápida e o método completo.'



















































import argparse
import datetime
import hashlib
import json
import os
import re
import sys

try:
    import pesquisa_tentada
except Exception:
    pesquisa_tentada = None
try:
    import falas_do_advogado
except Exception:
    falas_do_advogado = None
try:
    import etapa_tentada
except Exception:
    etapa_tentada = None
try:
    from shell_seguro import citar as _citar, codigo as _codigo, FRASE_MARCADOR, com_frase_marcador
except ImportError:
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from shell_seguro import citar as _citar, codigo as _codigo, FRASE_MARCADOR, com_frase_marcador

NOME = "ESCOLHA_DO_METODO.json"
SCHEMA = "dsr.escolha_do_metodo.v1"
MODOS = ("rapida", "completo")



PERGUNTA = (
    "Antes de começar: como prefere receber esta peça?\n"
    "1. Minuta rápida. Entrego agora o Word com as pendências marcadas. O prazo é calculado e nada "
    "é citado de memória, mas não confirmo jurisprudência, não submeto estratégia nem roteiro de "
    "argumentos à sua aprovação e a peça não passa pela revisão do Conselho.\n"
    "2. Método completo. Sigo todas as etapas: prazo, estratégia e roteiro de argumentos (paro para "
    "a sua aprovação nos dois), teste da tese, redação, pesquisa de jurisprudência confirmada com "
    "relação de precedentes, formatação, conferência final e revisão do Conselho. Leva mais de uma "
    "rodada de conversa.\n"
    "Responda 1 ou 2. Se escolher a rápida, pode pedir o método completo depois, sobre a mesma peça.")

O_QUE_FICOU_SEM_FAZER = ("jurisprudência não confirmada, estratégia e roteiro de argumentos sem a "
                         "aprovação do advogado, sem teste da tese e sem revisão do Conselho")




ETAPAS_ANTES_DA_REDACAO = (("briefing", "o levantamento do caso"), ("prazo", "o cálculo do prazo"),
                           ("estrategia", "a estratégia, com a aprovação do advogado"),
                           ("mapa", "o roteiro de argumentos, com a aprovação do advogado"))
ETAPAS_DEPOIS = (("verificacao", "verificação das citações"),



                 ("relacao_precedentes", "relação de precedentes"),
                 ("visual_law", "formatação"),
                 ("lint", "conferência final"), ("conselho", "revisão do Conselho"))
ETAPA_RELACAO = "relacao_precedentes"
PECA_STATE = "PECA_STATE.json"



MARCA_RELACAO = "relacao-precedentes:sha256="
ACHADOS = "achados.json"


ACEITE = "ACEITE_DAS_PENDENCIAS.json"
SCHEMA_ACEITE = "dsr.aceite_pendencias.v1"
MARCA_PENDENCIAS = "Pelo método completo, a peça ainda depende de você"
TRECHOS_PENDENCIAS = (MARCA_PENDENCIAS, "Gero agora a minuta", "eu sigo o método")


def pergunta_pendencias(gaps):
    'O texto fixo da pergunta, com a lista do que falta, em português de advogado. A lista entra'

    linhas = "\n".join(f"- {g}" for g in gaps)
    return (f"{MARCA_PENDENCIAS} nestes pontos:\n{linhas}\n"
            "1. Gero agora a minuta com essas pendências marcadas, para a sua revisão.\n"
            "2. Espero: você resolve esses pontos (confere os julgados, completa os dados ou indica outra fonte) "
            "e eu sigo o método.\n"
            "Responda 1 ou 2.")







_NUM = re.compile(r'(?:(?:a|o|opcao|alternativa|resposta)\s+)?([12])(?=\s*(?:[.,;:!)\-]|$))')
_ORD = re.compile(r'(?:a\s+)?(primeira|segunda)(?:\s+opcao)?(?=\s*(?:[.,;:!]|$))')
_GERAR = re.compile(r'(?:(?:pode|quero|prefiro|entao)\s+)?(?:gero|gera|gere|gerar|manda|mande|entrega|entregue|faz|faca|'
                    r'segue|seguir|siga)(?:\s+agora)?(\s+(?:(?:a|essa|esta|com a)\s+)?minuta|'
                    r'\s+com\s+(?:as\s+|essas\s+)?pendencias)?(?!\w)')
_ESPERAR = re.compile(r'(?:(?:prefiro|pode|vou|melhor)\s+)?(?:espero|espera|espere|esperar|aguardo|aguarda|aguarde|'
                      r'aguardar)(?!\w)|vou (?:completar|conferir|mandar|enviar|indicar|resolver)(?!\w)')
_NEGA = re.compile(r'(?<!\w)(?:nao|nunca|jamais|nem)(?!\w)|so depois|'
                   r'(?<!\w)antes(?!\w)|primeiro (?:quero|vou|eu)|quero (?:ver|olhar|conferir|revisar)|'
                   r'(?<!\w)(?:esper|aguard)')
_ABRE_NEGANDO = re.compile(r'(?:nao|nunca|jamais|ainda nao|pera|calma)(?!\w)')


def aceite_da_resposta(texto):
    """"gerar", "esperar" ou None: a opção com que a resposta à pergunta das pendências abre."""
    n = re.sub(r'^[\W_]+', '', _norm(texto))
    if re.match(r'[^.!?\n]*\?', n):
        return None
    n = re.sub(r'^(?:ok|sim|certo|entao|bom|beleza)[\s,.!:-]+', '', n)
    m = _NUM.match(n) or _ORD.match(n)
    if m:
        if m.group(1) in ("1", "primeira"):
            return None if _NEGA.search(n[m.end():]) else "gerar"
        return None if re.search(r'(?<!\w)(?:nao|nunca|jamais)(?!\w)', n[m.end():]) else "esperar"
    if _ESPERAR.match(n):
        return None if re.search(r'(?<!\w)(?:nao|nunca|jamais)(?!\w)', n) else "esperar"
    m = _GERAR.match(n)
    if m:
        resto = n[m.end():]
        if not m.group(1) and resto.strip() and not re.match(r'\s*(?:[.,;:!]|agora(?!\w))', resto):
            return None
        if _NEGA.search(resto):
            return None
        return "gerar"
    return None


def _desdiz(texto):
    """A mensagem volta atrás (espera, nega, escolhe a 2)? Para a fala que vem DEPOIS da resposta."""
    n = re.sub(r'^[\W_]+', '', _norm(texto))
    return aceite_da_resposta(texto) == "esperar" or bool(_ABRE_NEGANDO.match(n)) or bool(
        re.search(r'(?<!\w)(?:nao gere|nao gera|ainda nao|prefiro a (?:2|segunda))', n))


def _sha_lista(gaps):
    return hashlib.sha256(json.dumps(list(gaps), ensure_ascii=False).encode("utf-8")).hexdigest()



_RX_CHAMADA_ACEITE = re.compile(r'(?<![A-Za-z0-9_])(?:python[0-9.]*|py)(?:\.exe)?["\']?\s+(?:-[A-Za-z]\s+)*'
                                r'["\']?[^"\';&|]*?escolha_do_metodo\.py["\']?\s+aceitar-pendencias\b'
                                r'(?:"[^"]*"|\'[^\']*\'|[^;&|"\'])*?--palavras',
                                re.I)
_SO_LE = re.compile(r'\s*(?:grep|rg|sed|cat|head|tail|less|more|type|select-string|get-content|findstr)\b', re.I)


def _ancora_aceite(entrada):
    'A chamada que GRAVA o aceite (python ... escolha_do_metodo.py aceitar-pendencias ... --palavras),'

    cmd = entrada.get("command") if isinstance(entrada, dict) else None
    return (isinstance(cmd, str) and "--help" not in cmd and not _SO_LE.match(cmd)
            and bool(_RX_CHAMADA_ACEITE.search(cmd)))


def conferir_aceite(palavras, gaps=(), env=None, livro=None):
    'Como `conferir_palavras`, para a resposta à pergunta das pendências. Levanta Recusa.'



    dito = aceite_da_resposta(palavras)
    if dito is None:
        raise Recusa("as palavras não abrem por uma das duas opções da pergunta das pendências («1», «gere a "
                     "minuta», «2», «espero»); grave a resposta dele como ele a escreveu")
    if dito != "gerar":
        raise Recusa("a resposta dele é esperar: não há minuta a gerar. Siga o método com ele (a conferência dos "
                     "julgados na tela, os dados que faltam) e gere de novo depois")
    if falas_do_advogado is None:
        return _nao_conferida("o leitor das mensagens do advogado não está nesta cópia do plugin")
    falas, fonte, motivo = falas_do_advogado.falas_da_sessao(env, TRECHOS_PENDENCIAS + tuple(gaps), _ancora_aceite,
                                                             livro, corte=_ancora_aceite)
    if falas is None:
        return _nao_conferida(motivo or "sem registro legível da conversa")
    if fonte == "livro_de_falas":




        ultima = falas[-1] if falas else ""
        if aceite_da_resposta(ultima) != "gerar" or _norm(palavras).strip(" .,;!") not in _norm(ultima):
            raise Recusa("no Cowork remoto vale a resposta DIGITADA: a última mensagem do advogado não é a opção 1 "
                         "com estas palavras. Faça a pergunta das pendências e peça que ele responda digitando 1 ou 2")
        return _nao_conferida("no Cowork remoto o registro guarda as mensagens dele, mas não a pergunta", fonte)
    resp, porque = falas_do_advogado.resposta_a_pergunta(falas, lambda f: aceite_da_resposta(f) is not None)
    if resp is None:
        raise Recusa(f"{porque}. Faça a pergunta das pendências com o texto fixo e a lista da parada de AGORA "
                     "(a lista mudou desde a última pergunta? pergunte de novo) e grave a resposta dele")
    if aceite_da_resposta(resp) != "gerar":
        raise Recusa("a resposta do advogado à pergunta das pendências é esperar, não gerar a minuta")
    idx = next((i for i, f in enumerate(falas) if f is resp), len(falas))
    depois = list(falas)[idx + 1:]
    for f in depois:
        if getattr(f, "marca_n", None) == falas.marcas and _desdiz(f):
            raise Recusa("depois do «1», o advogado voltou atrás («" + " ".join(str(f).split())[:120] + "»): "
                         "vale a última palavra dele. Não grave; pergunte de novo se for o caso")
    if _norm(palavras).strip(" .,;!") not in _norm(resp):
        raise Recusa("as palavras gravadas não saem da resposta dele à pergunta; grave a resposta como ele a escreveu")
    return {"estado": "conferida", "fonte": fonte, "motivo": None, "resposta": " ".join(resp.split())[:300]}


def _nota_aceite(ac):
    c = ac.get("conferencia") if isinstance(ac.get("conferencia"), dict) else {}
    if c.get("estado") == "conferida":
        return "resposta conferida nas mensagens dele"
    return "resposta não conferida nas mensagens dele: falta confirmar a resposta do advogado nesta conversa"


def _sha_texto(texto):
    'A impressão do texto da peça, normalizada (linhas aparadas, espaços e linhas vazias'


    t = re.sub(r"(?<!\d)(\d{2})-(\d{2})-(\d{4})(?!\d)", r"\1/\2/\3", str(texto or ""))
    linhas = [" ".join(l.split()) for l in t.splitlines()]
    return hashlib.sha256("\n".join(l for l in linhas if l).encode("utf-8")).hexdigest()


def _sha_redacao(pasta):
    st = _estado_da_peca(pasta)
    if st is None or etapa_tentada is None:
        return None
    return etapa_tentada.sha_da_redacao(st)


def texto_do_document_xml(xml):
    'O texto do corpo de um .docx, parágrafo por linha: o mesmo para o transformador e para o'

    import html
    return "\n".join(html.unescape("".join(re.findall(r"<w:t[^>]*>([^<]*)</w:t>", p)))
                     for p in re.findall(r"<w:p[ >].*?</w:p>", xml or "", re.S))


def texto_da_peca(caminho):
    """O texto da peça: .md/.txt como UTF-8; .docx pelo corpo. Levanta OSError ou ValueError."""
    if str(caminho).lower().endswith(".docx"):
        import zipfile
        try:
            with zipfile.ZipFile(caminho) as z:
                return texto_do_document_xml(z.read("word/document.xml").decode("utf-8"))
        except (zipfile.BadZipFile, KeyError) as e:
            raise ValueError(f"o .docx não se lê ({type(e).__name__})")
    with open(caminho, encoding="utf-8") as fh:
        return fh.read()


def ler_aceite(pasta):
    """O aceite gravado pelo script, ou None (ausente, ilegível ou alterado à mão)."""
    try:
        with open(os.path.join(pasta or ".", ACEITE), encoding="utf-8") as fh:
            reg = json.load(fh)
    except Exception:
        return None
    if (not isinstance(reg, dict) or reg.get("schema_version") != SCHEMA_ACEITE
            or reg.get("gerado_por") != "escolha_do_metodo.py" or reg.get("selo") != _selo(reg)):
        return None
    return reg


def _selo(reg):
    base = {k: v for k, v in reg.items() if k != "selo"}
    return hashlib.sha256(json.dumps(base, ensure_ascii=False, sort_keys=True,
                                     separators=(",", ":")).encode("utf-8")).hexdigest()


class Recusa(Exception):
    pass








MARCA_DA_PERGUNTA = "como prefere receber esta peça"







_PREFIXO = (r'(?:(?:quero|prefiro|escolho|pode ser|vai|vou|vamos|fica|fico|com|de|faz|faca|manda|e|eh|mesmo|'
            r'ok|sim|certo|beleza|blz|entao|bom|a|o|na|no|pela|pelo|opcao|alternativa|numero|n|resposta)[\s,:-]+)*')
_OPCOES = (
    ("rapida", r'1(?:a|o)?|primeira(?: opcao| alternativa)?|minuta rapida|rapida|rapido|so a minuta'),
    ("completo", r'2(?:a|o)?|segunda(?![ -]?feira)(?: opcao| alternativa)?|metodo completo|completo|completa'),
)
_SOZINHOS = {"um": "rapida", "dois": "completo"}

_DEPOIS_NEGA = re.compile(r'\s*,?\s*(?:nao|nunca|jamais|nem)(?!\w)(?!\s+(?:tenho|tem|ha|precisa|preciso|e|eh)\b)')
_FATO_DEPOIS = re.compile(r'\s*(?:dias?|horas?|anos?|meses|vara|turma|camara|reais|%|mil)\b')
_ORDINAL = re.compile(r'(?:primeira|segunda)(?: opcao| alternativa)?$')
_DEPOIS_ORDINAL_OK = frozenset(("opcao", "alternativa", "mesmo", "mesma", "por", "pf", "pfv", "ok", "e", "pode",
                                "entao", "so", "sim", "obrigado", "obrigada"))


def escolha_da_resposta(texto):
    '"rapida", "completo" ou None: a opção com que a resposta ABRE. Pergunta dele («a rápida ou'


    n = _norm(texto).replace("º", "o").replace("°", "o")
    n = re.sub(r'^[\W_]+', '', n)
    primeira_frase = re.match(r'[^.!?\n]*[.!?\n]?', n).group(0)
    if primeira_frase.rstrip().endswith("?"):
        return None
    inteira = re.sub(r'[\W_]+', ' ', n).strip()
    if inteira in _SOZINHOS:
        return _SOZINHOS[inteira]
    alvo = re.sub(r'[.](?=\s*\d)', ' ', n)
    for modo, rx in _OPCOES:
        m = re.match(_PREFIXO + r'(?:' + rx + r')(?![\w])', alvo)
        if not m or _DEPOIS_NEGA.match(n, m.end()) or _FATO_DEPOIS.match(n, m.end()):
            continue
        if re.match(r'\s*,?\s*ou(?!\w)', n[m.end():]):
            return None
        prox = re.match(r'\s+([a-z]{2,})', n[m.end():])
        if _ORDINAL.search(m.group(0)) and prox and prox.group(1) not in _DEPOIS_ORDINAL_OK:
            continue
        return modo
    return None


def modos_ditos(texto):
    """{modo} da resposta, ou vazio (compatível com a forma anterior, que devolvia conjunto)."""
    m = escolha_da_resposta(texto)
    return {m} if m else set()


def _norm(texto):
    if falas_do_advogado is not None:
        return falas_do_advogado.normalizar(texto)
    import unicodedata
    t = unicodedata.normalize("NFKD", texto or "")
    return " ".join("".join(c for c in t if not unicodedata.combining(c)).split()).casefold()


TRECHOS_DA_PERGUNTA = (MARCA_DA_PERGUNTA, "Minuta rápida", "Método completo")


_TROCA = (("rapida", re.compile(r'(?<!\w)(?:minuta rapida|so a minuta|manda a minuta|a minuta agora)(?!\w)')),
          ("completo", re.compile(r'(?<!\w)metodo completo(?!\w)')))
_NEGA_ANTES = re.compile(r'(?<!\w)(?:nao|nem|nunca|jamais|sem)(?!\w)')


def troca_dita(texto):
    """O modo que a mensagem pede pelo nome inteiro da opção, ou None (pergunta, negação, as duas)."""
    n = _norm(texto)
    if n.rstrip().endswith("?"):
        return None
    ditos = set()
    for modo, rx in _TROCA:
        for m in rx.finditer(n):
            antes = re.findall(r'\w+', n[max(0, m.start() - 40):m.start()])[-3:]
            if not any(_NEGA_ANTES.fullmatch(w) for w in antes):
                ditos.add(modo)
    return ditos.pop() if len(ditos) == 1 else None


def _ancora_registrar(entrada):
    cmd = entrada.get("command") if isinstance(entrada, dict) else None
    return isinstance(cmd, str) and "escolha_do_metodo" in cmd and "registrar" in cmd


def _nao_conferida(motivo, fonte=None):
    return {"estado": "nao_conferida", "fonte": fonte, "resposta": None, "motivo": motivo}


def conferir_palavras(modo, palavras, env=None, livro=None, ancora=_ancora_registrar, troca=False):
    'A conferência a gravar com a escolha: {"estado": "conferida"|"nao_conferida", "fonte",'











    dito_p = escolha_da_resposta(palavras) or (troca_dita(palavras) if troca else None)
    if dito_p is None:
        raise Recusa("as palavras não abrem por uma das duas opções («1», «a 2», «a rápida», «o completo»"
                     + (", ou «método completo»/«minuta rápida» na troca" if troca else "")
                     + "); grave a resposta dele à pergunta, como ele a escreveu")
    if dito_p != modo:
        raise Recusa(f"as palavras dizem «{dito_p}», e o modo gravado é «{modo}»")
    if falas_do_advogado is None:
        return _nao_conferida("o leitor das mensagens do advogado não está nesta cópia do plugin")
    falas, fonte, motivo = falas_do_advogado.falas_da_sessao(env, TRECHOS_DA_PERGUNTA, ancora, livro)
    if falas is None:
        return _nao_conferida(motivo or "sem registro legível da conversa")
    if fonte == "livro_de_falas":
        ultima = falas[-1]
        dita = escolha_da_resposta(ultima) or troca_dita(ultima)
        if dita and dita != modo:
            raise Recusa(f"a última mensagem do advogado diz «{dita}», e o modo gravado é «{modo}»")
        return _nao_conferida("no Cowork remoto o registro guarda as mensagens dele, mas não a pergunta nem a "
                              "caixa de perguntas" + ("; a última mensagem dele diz a mesma opção" if dita else ""),
                              fonte)
    if troca:
        digitadas = [f for f in falas if f.origem == "digitada"]
        if digitadas and troca_dita(digitadas[-1]) == modo and _norm(palavras).strip(" .,;!") in _norm(digitadas[-1]):
            return {"estado": "conferida", "fonte": fonte, "motivo": None,
                    "resposta": " ".join(digitadas[-1].split())[:300]}
    resp, porque = falas_do_advogado.resposta_a_pergunta(falas, lambda f: escolha_da_resposta(f) is not None)
    if resp is None:
        raise Recusa(f"{porque}. Faça a pergunta com o texto fixo e grave a resposta dele")
    dita = escolha_da_resposta(resp)
    if dita != modo:
        raise Recusa(f"a resposta do advogado à pergunta diz «{dita}», e o modo gravado é «{modo}». Não escolha "
                     "por ele: pergunte de novo, se preciso, e grave a resposta")
    if _norm(palavras).strip(" .,;!") not in _norm(resp):
        raise Recusa("as palavras gravadas não saem da resposta dele à pergunta; grave a resposta como ele a escreveu")
    return {"estado": "conferida", "fonte": fonte, "motivo": None, "resposta": " ".join(resp.split())[:300]}


def _nota_conferencia(reg):
    c = reg.get("conferencia")
    if not isinstance(c, dict):
        return "escolha não conferida: registro anterior à conferência das palavras"
    if c.get("estado") == "conferida":
        return "escolha conferida nas mensagens dele"

    return "escolha não conferida nas mensagens dele: falta confirmar a resposta do advogado nesta conversa"


def montar(modo, palavras, agora=None, anterior=None, conferencia=None):
    """O registro da escolha; levanta Recusa quando falta o modo ou as palavras do advogado."""
    if modo not in MODOS:
        raise Recusa("--modo é rapida ou completo")
    p = " ".join((palavras or "").split())
    if not p:
        raise Recusa("--palavras é obrigatório: o que o advogado escreveu ao escolher, como ele escreveu")
    if len(p) > 600:
        raise Recusa("--palavras leva só a frase da escolha (até 600 caracteres), não a conversa")
    reg = {"schema_version": SCHEMA, "gerado_por": "escolha_do_metodo.py", "modo": modo, "palavras": p,
           "em": (agora or datetime.datetime.now(datetime.timezone.utc)).strftime("%Y-%m-%dT%H:%M:%SZ")}
    if isinstance(conferencia, dict):
        reg["conferencia"] = conferencia
    if isinstance(anterior, dict) and anterior.get("modo") in MODOS:
        hist = list(anterior.get("historico") or [])
        hist.append({k: anterior.get(k) for k in ("modo", "palavras", "em")})
        reg["historico"] = hist[-10:]
    reg["selo"] = _selo(reg)
    return reg


def gravar(pasta, reg):
    caminho = os.path.join(pasta, NOME)
    tmp = caminho + ".parcial"
    with open(tmp, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(reg, fh, ensure_ascii=False, indent=2)
        fh.write("\n")
    os.replace(tmp, caminho)
    return caminho


def ler(pasta):
    """(registro, None), ou (None, motivo). Registro escrito ou alterado à mão não vale."""
    caminho = os.path.join(pasta or ".", NOME)
    if not os.path.isfile(caminho):
        return None, "o advogado ainda não escolheu entre a minuta rápida e o método completo"
    try:
        with open(caminho, encoding="utf-8") as fh:
            reg = json.load(fh)
    except Exception:
        return None, "o registro da escolha está ilegível"
    if (not isinstance(reg, dict) or reg.get("schema_version") != SCHEMA or reg.get("modo") not in MODOS
            or reg.get("gerado_por") != "escolha_do_metodo.py" or not str(reg.get("palavras") or "").strip()
            or reg.get("selo") != _selo(reg)):
        return None, "o registro da escolha não foi gravado pelo script (ou foi alterado depois)"
    return reg, None


def _estado_da_peca(pasta):
    """O PECA_STATE da pasta da peça ou de até duas pastas acima, ou None."""
    d = os.path.abspath(pasta or ".")
    for _ in range(3):
        cand = os.path.join(d, PECA_STATE)
        if os.path.isfile(cand):
            try:
                with open(cand, encoding="utf-8") as fh:
                    st = json.load(fh)
                return st if isinstance(st, dict) else None
            except Exception:
                return None
        nd = os.path.dirname(d)
        if nd == d:
            break
        d = nd
    return None


def _feita(st, fase):
    f = (st.get("fases") or {}).get(fase) if isinstance(st.get("fases"), dict) else None
    return isinstance(f, dict) and f.get("status") == "concluida"


def _status(st, fase):
    f = (st.get("fases") or {}).get(fase) if isinstance(st.get("fases"), dict) else None
    return f.get("status") if isinstance(f, dict) else None


def _tentativa(pasta, fase, st=None):
    'A tentativa registrada da etapa (`etapa_tentada.py`), na pasta do registro de andamento da'


    d = etapa_tentada.pasta_do_estado(pasta) or os.path.abspath(pasta or ".")
    t = etapa_tentada.tentativa(d, fase)
    if not t:
        return None
    if t.get("redacao_sha") != etapa_tentada.sha_da_redacao(st):
        return None
    return t


def _pasta_cmd(pasta):
    'A pasta da peça já citada para o bash (`shell_seguro.citar`), ou o marcador NU quando ela não'


    return _citar(os.path.abspath(pasta)) if pasta else "<pasta da peça>"


def _parada_etapa_depois(fase, nome, pasta=None):
    return com_frase_marcador("PARADA: o advogado escolheu o MÉTODO COMPLETO, e a minuta com pendências ainda não sai.\n"
            f"  Falta: {nome}, que não foi feita nem tentada.\n"
            "  O que fazer AGORA: faça essa etapa pelo método (a skill de petição diz como) e registre-a no "
            "registro da peça; se ela falhar, o registro guarda a falha, que entra na lista de pendências.\n"
            "  Se a etapa não puder nem rodar (o programa dela sai com erro antes de registrar, a sessão não tem "
            "como abrir os revisores do Conselho ou o verificador das citações, o tempo da sessão acabou), "
            "registre a tentativa (restando "
            "pendência, o gerador então faz a pergunta das pendências ao advogado): "
            + _codigo(f"etapa_tentada.py registrar --pasta {_pasta_cmd(pasta)} --etapa {fase} --motivo "
                      "script_falhou|sem_subagente|tempo_esgotado [--codigo-saida <n>] --detalhe <o que aconteceu>")
            + ".\n"
            "  A minuta rápida no meio do caminho só por palavra dele: se ele pedir, grave a nova escolha "
            "(" + _codigo(f"escolha_do_metodo.py registrar --pasta {_pasta_cmd(pasta)} --modo rapida "
                          "--palavras <o que ele escreveu>") + ") e gere de novo.")


def _parada_sem_escolha(porque, problema, pasta=None):
    return com_frase_marcador("PARADA: a minuta ainda não sai, porque o advogado não escolheu como quer a peça.\n"
            f"  Por quê: {porque}, e {problema}.\n"
            "  O que fazer AGORA: faça ao advogado a pergunta abaixo, com estas palavras, e espere a resposta.\n"
            "  Não escolha por ele, nem por urgência: quem tem pressa é ele, e ele diz.\n\n"
            + "\n".join("    " + linha for linha in PERGUNTA.split("\n")) + "\n\n"
            "  Com a resposta, grave-a com o "
            + _codigo(f"escolha_do_metodo.py registrar --pasta {_pasta_cmd(pasta)} --modo rapida|completo "
                      "--palavras <o que ele escreveu>")
            + " da skill de petição e siga o modo escolhido.\n"
            "  Pergunte mesmo que o pedido dele fale em pressa ou no método: a escolha vale só como RESPOSTA a esta "
            "pergunta, e o script confere a resposta no registro da conversa. Grave a resposta como ele a escreveu "
            "(«1», «a rápida», «2», «o completo»).")


def _parada_etapa(nome, pasta=None):
    return com_frase_marcador("PARADA: o advogado escolheu o MÉTODO COMPLETO, e a minuta com pendências ainda não sai.\n"
            f"  Falta: {nome}.\n"
            "  O que fazer AGORA: faça essa etapa pelo método (a skill de petição diz como) e registre-a. "
            "Onde a etapa pede a aprovação do advogado, pare e espere por ele.\n"
            "  A minuta rápida no meio do caminho só por palavra dele: se ele pedir, grave a nova escolha "
            "(" + _codigo(f"escolha_do_metodo.py registrar --pasta {_pasta_cmd(pasta)} --modo rapida "
                          "--palavras <o que ele escreveu>") + ") e gere de novo.")


def _parada_pendencias(gaps, pasta=None):
    return com_frase_marcador("PARADA: o advogado escolheu o MÉTODO COMPLETO, e a peça ainda depende dele. A minuta com "
            "pendências não sai sem a resposta dele.\n"
            "  O que fazer AGORA: faça ao advogado a pergunta abaixo, com estas palavras, e espere a resposta.\n"
            "  Não decida por ele: quem escolhe entre a minuta agora e resolver estes pontos é ele. Pela caixa de "
            "perguntas, use o enunciado e a lista inteiros; no Cowork remoto, peça que ele responda digitando.\n\n"
            + "\n".join("    " + linha for linha in pergunta_pendencias(gaps).split("\n")) + "\n\n"
            "  Resposta 1: grave-a com "
            + _codigo(f"escolha_do_metodo.py aceitar-pendencias --pasta {_pasta_cmd(pasta)} --peca "
                      "<o mesmo arquivo que o gerador recebeu: o .md, ou o .docx no transformador> --palavras "
                      "<o que ele escreveu>")
            + " e gere a minuta de novo.\n"
            "  Resposta 2: não grave nada; peça a ele o que falta (a conferência dos julgados na tela «Minha "
            "banca», os dados, a fonte que ele indicar), refaça a etapa travada e siga o método. Se a lista diz que "
            "esta sessão não abre os revisores do Conselho, diga que a revisão do Conselho se faz no Cowork no "
            "Desktop ou no Claude Code.")


def _pasta_do_estado(pasta):
    'A pasta do PECA_STATE (a da peça ou até duas acima), ou None. A mesma busca de'

    d = os.path.abspath(pasta or ".")
    for _ in range(3):
        if os.path.isfile(os.path.join(d, PECA_STATE)):
            return d
        nd = os.path.dirname(d)
        if nd == d:
            break
        d = nd
    return None


def _artefato_da_redacao(st):
    f = ((st or {}).get("fases") or {}).get("redacao") if isinstance((st or {}).get("fases"), dict) else None
    return str((f or {}).get("artefato") or "").strip() if isinstance(f, dict) else ""


def _texto_da_redacao(pasta_estado, st):
    'O texto da redação registrada no PECA_STATE (um arquivo, ou os capítulos separados por «;»),'



    art = _artefato_da_redacao(st)
    partes = [a.strip() for a in art.split(";") if a.strip()]
    if not partes:
        return None
    try:
        import verificacao_citacoes
    except Exception:
        verificacao_citacoes = None
    if verificacao_citacoes is not None and hasattr(verificacao_citacoes, "ler_redacao"):
        return verificacao_citacoes.ler_redacao(art, pasta_estado)
    textos = []
    for a in partes:
        cam = os.path.expanduser(a)
        if not os.path.isabs(cam):
            cam = os.path.join(pasta_estado, cam)
        if not os.path.isfile(cam):
            return None
        try:
            textos.append(texto_da_peca(cam))
        except (OSError, ValueError, UnicodeDecodeError):
            return None
    return "\n\n".join(textos)


def pendencias_da_verificacao(pasta, st=None):
    'As pendências da verificação independente das citações (`verificacao_citacoes.py`) da peça'


    try:
        import verificacao_citacoes
    except Exception:
        return []
    d = _pasta_do_estado(pasta)
    if d is None:
        return []
    st = st if st is not None else _estado_da_peca(d)
    texto = _texto_da_redacao(d, st)
    if texto is None:
        partes = [a.strip() for a in _artefato_da_redacao(st).split(";") if a.strip()]
        if partes and all(os.path.isfile(a if os.path.isabs(a) else os.path.join(d, os.path.expanduser(a)))
                          for a in partes):


            return [getattr(verificacao_citacoes, "FRASE_TEXTO_ILEGIVEL", verificacao_citacoes.FRASE_SEM_PLANO)]


        return []
    try:
        return list(verificacao_citacoes.pendencia_para_minuta(d, texto))
    except Exception:
        return [verificacao_citacoes.FRASE_SEM_PLANO]



def _sha256_arquivo(caminho):
    try:
        h = hashlib.sha256()
        with open(caminho, "rb") as fh:
            for bloco in iter(lambda: fh.read(1 << 20), b""):
                h.update(bloco)
        return h.hexdigest()
    except Exception:
        return None


def origem_da_relacao(docx_path):
    """Hash do `achados.json` carimbado na Relação, ou None se o .docx não é uma Relação."""
    import zipfile
    try:
        with zipfile.ZipFile(docx_path) as z:
            xml = z.read("docProps/core.xml").decode("utf-8", "replace")
    except Exception:
        return None
    m = re.search(re.escape(MARCA_RELACAO) + r"([0-9a-f]{64})", xml)
    return m.group(1) if m else None


def estado_da_relacao(anexos, achados_path, base=None):
    '«em_dia», «ausente» ou «desatualizada»: há entre os anexos da peça uma Relação carimbada com'



    h = _sha256_arquivo(achados_path) if achados_path else None
    origens = []
    for a in anexos or ():
        arq = str((a or {}).get("arquivo") or "") if isinstance(a, dict) else ""
        if not arq.lower().endswith(".docx"):
            continue
        if base and not os.path.isabs(arq):
            arq = os.path.join(base, arq)
        if os.path.isfile(arq):
            o = origem_da_relacao(arq)
            if o:
                origens.append(o)
    if not origens:
        return "ausente"
    return "em_dia" if h and h in origens else "desatualizada"


def _achados_da_peca(d_estado, st):
    'O `achados.json` de onde a Relação sai: o da pasta do registro da peça; sem ele, o da raiz'

    proprio = os.path.join(d_estado, ACHADOS)
    if os.path.isfile(proprio):
        return proprio
    try:
        import caso_raiz
        raiz, _ = caso_raiz.resolver(session_id=(st or {}).get("session_id"))
    except Exception:
        raiz = None
    cand = os.path.join(os.path.abspath(raiz), ACHADOS) if raiz else None
    return cand if cand and os.path.isfile(cand) else None


def cita_precedente(texto):
    'True quando o texto cita julgado, súmula ou tema (o que vai à Relação). A extração é a da'

    if not texto:
        return False
    try:
        import verificacao_citacoes
        return any(c.get("tipo") in ("julgado", "sumula", "tema")
                   for c in verificacao_citacoes.extrair(re.sub(r"\n+", "\n\n", texto)))
    except Exception:
        return bool(re.search(r"\b(?:REsp|RE|AREsp|AgInt|AgRg|HC|RHC|MS|ADI|ADPF|ARE|Súmula|Tema)\s+"
                              r"(?:n[º°.]\s*)?\d", texto))


def _ha_precedente_escolhido(achados_path):
    if not achados_path:
        return False
    try:
        with open(achados_path, encoding="utf-8") as fh:
            dados = json.load(fh)
    except Exception:
        return False
    return any(isinstance(a, dict) and a.get("selected_for_use")
               for a in ((dados.get("achados") or []) if isinstance(dados, dict) else []))


FRASE_RELACAO = {
    "ausente": ("relação de precedentes não gerada: a peça cita julgado, e no método completo a Relação "
                "de Precedentes acompanha a minuta"),
    "desatualizada": ("relação de precedentes desatualizada: a registrada saiu de uma versão anterior da "
                      "pesquisa (algum julgado foi conferido, vetado ou alterado depois)"),
    "sem_registro": ("relação de precedentes não gerada: a peça cita julgado, e o registro da pesquisa de "
                     "jurisprudência não está na pasta da peça nem na raiz do caso"),
}


def relacao_da_peca(pasta, st=None, texto=None):
    '(estado, frase) da etapa da Relação: «em_dia» ou «nao_se_aplica» com frase None; senão a'


    d = _pasta_do_estado(pasta)
    if d is None:
        return "nao_se_aplica", None
    st = st if st is not None else (_estado_da_peca(d) or {})
    if texto is None:
        texto = _texto_da_redacao(d, st)
    achados = _achados_da_peca(d, st)
    if texto is None:


        if not _ha_precedente_escolhido(achados):
            return "nao_se_aplica", None
    elif not cita_precedente(texto):
        return "nao_se_aplica", None
    if achados is None:
        return "sem_registro", FRASE_RELACAO["sem_registro"]
    estado = estado_da_relacao(st.get("anexos") if isinstance(st.get("anexos"), list) else [], achados, base=d)
    return estado, FRASE_RELACAO.get(estado)








PREFIXO_ORDEM_RELACAO = "RELAÇÃO DE PRECEDENTES (etapa do método completo, logo depois da verificação das citações)"


def _script_da_skill(skill, nome):
    'Caminho ABSOLUTO do script `nome` da skill `skill`, para a ordem rodar de qualquer pasta.'


    aqui = os.path.dirname(os.path.abspath(__file__))
    cands = [os.path.join(aqui, "..", "..", skill, "scripts", nome),
             os.path.join(aqui, "..", "skills", skill, "scripts", nome)]
    for c in cands:
        if os.path.isfile(c):
            return os.path.normpath(c)
    return os.path.normpath(cands[0])


def nome_do_caso(d_estado, st=None):
    'O nome do caso para a Relação de Precedentes (título e nome do arquivo): o da pasta do caso'


    try:
        import caso_raiz
        raiz, origem = caso_raiz.resolver(session_id=(st or {}).get("session_id"))
    except Exception:
        raiz, origem = None, None
    base = raiz if raiz and origem in ("env", "sessao") else d_estado
    return os.path.basename(os.path.normpath(os.path.abspath(base))) or "caso"


def instrucao_da_relacao(pasta, st=None, texto=None):
    'Para o assistente: a ordem de gerar a Relação de Precedentes AGORA, sem esperar o pedido do'



    reg, _ = ler(pasta)
    if not reg or reg.get("modo") != "completo":
        return None
    d = _pasta_do_estado(pasta)
    if d is None:
        return None
    st = st if st is not None else (_estado_da_peca(d) or {})
    if not (_feita(st, "verificacao") or _status(st, "verificacao") == "bloqueada"
            or (etapa_tentada is not None and _tentativa(pasta, "verificacao", st))):
        return None
    estado, _frase = relacao_da_peca(pasta, st, texto)
    if estado in ("em_dia", "nao_se_aplica"):
        return None
    achados = _achados_da_peca(d, st)
    if estado == "sem_registro" or not achados:
        como = ("ela sai do registro da pesquisa de jurisprudência (o achados.json), que não está na pasta da "
                "peça nem na raiz do caso: localize-o (ou registre a pesquisa) e gere a Relação a partir dele")
    else:






        caso = nome_do_caso(d, st)
        saida = os.path.join(os.path.abspath(d), f"Relação de Precedentes — {caso}.docx")
        registro_peca = os.path.join(os.path.abspath(d), PECA_STATE)
        gerar = (f"python {_citar(_script_da_skill('dissero-visual-law', 'build_precedentes.py'))} "
                 f"{_citar(os.path.abspath(achados))} -o {_citar(saida)} --caso {_citar(caso)}")
        anexar = (f"python {_citar(_script_da_skill('dissero-peticao', 'estado_peca.py'))} anexo --state "
                  f"{_citar(registro_peca)} --arquivo {_citar(saida)}")
        como = f"{_codigo(gerar)} e registre-a com {_codigo(anexar)}"
    acao = "gere-a DE NOVO sobre o registro de agora" if estado == "desatualizada" else "gere-a AGORA"
    return (f"{PREFIXO_ORDEM_RELACAO}: {acao}, sem esperar o advogado pedir e sem perguntar a ele: {como}. "
            "A relação do Zetema (`gerar_relacao_precedentes`) não a substitui. Para o assistente (não repita "
            "ao advogado): sem ela, a minuta sai com a pendência «" + (FRASE_RELACAO.get(estado) or "") + "».")


def _frase_bloqueada(st, fase, nome, pasta=None):
    """A pendência da etapa que travou, dizendo o que o advogado resolve, sem nome técnico."""
    if fase == "verificacao":
        partes = []
        n = len(st.get("pendencias_jurisprudencia") or [])
        if n:
            partes.append(f"{n} julgado(s) ainda sem confirmação em fonte oficial ou sem a sua conferência "
                          f"na tela")

        if pasta is not None:
            partes += pendencias_da_verificacao(pasta, st)
        if partes:
            return f"{nome}: " + "; ".join(partes)
    if fase == "lint":
        ev = ((st.get("fases") or {}).get("lint") or {}).get("evidencia") or {}
        if st.get("modo_execucao") == "chat":
            return f"{nome}: fica pendente nesta superfície, que não aprova a conferência final"
        if ev.get("exit_code") == 3:
            return f"{nome}: a peça tem dados a completar ou trechos marcados a conferir"
    return f"{nome}: tentada e não concluída (o motivo está no registro de andamento da peça)"


def _pendencias_do_completo(texto, pasta, reg):
    """(pendências, lacunas que só o advogado resolve, parada ou None) do modo completo."""
    st = _estado_da_peca(pasta)
    if st is None:
        return [], [], _parada_etapa("começar o método pela skill de petição (o registro das etapas da peça "
                                     "ainda não existe)", pasta)
    for fase, nome in ETAPAS_ANTES_DA_REDACAO:
        if not _feita(st, fase):
            return [], [], _parada_etapa(nome, pasta)
    _reg_p, pend_p, parada_p = pesquisa_tentada.exigir(texto, pasta, completo=True)
    if parada_p:
        return [], [], parada_p
    pend = [f"método completo, por escolha do advogado ({_nota_conferencia(reg)}): a minuta sai antes do fim das etapas"]









    faltam = []
    if etapa_tentada is not None and not _feita(st, "redacao"):
        return [], [], _parada_etapa("a redação registrada no registro de andamento da peça (as etapas depois "
                                     "dela só se registram com ela concluída)", pasta)
    travou_em = None
    pend_relacao = []
    for fase, nome in ETAPAS_DEPOIS:
        if fase == ETAPA_RELACAO:


            _estado, frase = relacao_da_peca(pasta, st, texto)
            if frase:
                pend_relacao.append(frase)
            continue
        if _feita(st, fase):
            continue
        if etapa_tentada is None:
            faltam.append(nome)
            continue
        if travou_em:
            pend.append(f"{nome} não feita: depende da {travou_em}, que não foi concluída")
            continue
        if _status(st, fase) == "bloqueada":
            pend.append(_frase_bloqueada(st, fase, nome, pasta))
            travou_em = nome
            continue
        t = _tentativa(pasta, fase, st)
        if t is None:
            return [], [], _parada_etapa_depois(fase, nome, pasta)
        pend.append(etapa_tentada.frase(fase, t))
        travou_em = nome
    if not _feita(st, "adversarial") and isinstance(st.get("fases"), dict) and "adversarial" in st["fases"]:
        pend.append("teste da tese não concluído")
    if faltam:
        pend.append("etapas do método ainda não concluídas: " + ", ".join(faltam))
    pend += pend_p
    gaps = pend[1:]
    return pend + pend_relacao, gaps, None


def _com_ordem_da_relacao(parada, pasta, texto):
    'A parada da minuta no método completo, com a ordem da Relação quando ela está fora de dia: a'


    try:
        ordem = instrucao_da_relacao(pasta, texto=texto)
    except Exception:
        ordem = None
    return parada + ("\n  Antes disso, sem perguntar ao advogado — " + ordem if ordem else "")


def exigir_para_minuta(texto, pasta):
    'Para o gerador da minuta com pendências: (pendências a listar, texto da parada ou None).'





    if pesquisa_tentada is None:
        return [], None
    tem, porque = pesquisa_tentada.tem_tese_juridica(texto)
    if not tem:
        return [], None
    reg, problema = ler(pasta)
    if reg is None:
        return [], _parada_sem_escolha(porque, problema, pasta)
    citadas = pesquisa_tentada.pendencia_das_sumulas(texto, None, pasta)
    if reg["modo"] == "rapida":
        pend = [f"minuta rápida, por escolha do advogado («{reg['palavras'][:160]}»; {_nota_conferencia(reg)}): "
                f"{O_QUE_FICOU_SEM_FAZER}. "
                f"Para o método completo sobre esta mesma peça, peça «agora faça o método completo»"]
        return pend + ([citadas] if citadas else []), None
    pend, gaps, parada = _pendencias_do_completo(texto, pasta, reg)
    if parada:
        return [], _com_ordem_da_relacao(parada, pasta, texto)
    if gaps:
        ac = ler_aceite(pasta)
        if (ac is None or ac.get("pendencias_sha") != _sha_lista(gaps) or ac.get("escolha_selo") != reg.get("selo")
                or ac.get("redacao_sha") != _sha_redacao(pasta) or ac.get("texto_sha") != _sha_texto(texto)):
            return [], _com_ordem_da_relacao(_parada_pendencias(gaps, pasta), pasta, texto)
        pend[0] = (f"método completo, por escolha do advogado ({_nota_conferencia(reg)}); a minuta com estas "
                   f"pendências, a pedido dele («{ac['palavras'][:160]}»; {_nota_aceite(ac)})")
    return pend, None


def situacao(pasta):
    'O que já vale e o que falta do método completo, na ordem, para a pasta da peça: a retomada'


    reg, _ = ler(pasta)
    hist = (reg or {}).get("historico") or []
    retomada = bool(reg and reg["modo"] == "completo" and any(h.get("modo") == "rapida" for h in hist))
    st = _estado_da_peca(pasta) or {}
    valem, faltam = [], []
    for fase, nome in ETAPAS_ANTES_DA_REDACAO:
        (valem if st and _feita(st, fase) else faltam).append(nome)
    if st and _feita(st, "redacao"):
        valem.append("a redação")
    else:
        faltam.append("a redação, depois do roteiro aprovado")
    pt = pesquisa_tentada.ler(pasta)[0] if pesquisa_tentada is not None else None
    if pt and (reg or {}).get("modo") == "completo" and not pesquisa_tentada.passou_pela_casa(pt):
        faltam.append("a pesquisa de jurisprudência pela casa (Zetema), ou a declaração de que ela não rodou")
    else:
        (valem if pt else faltam).append("a pesquisa de jurisprudência" + ("" if pt else ", tentada e registrada"))
    for fase, nome in ETAPAS_DEPOIS:
        if fase == ETAPA_RELACAO:
            estado, _frase = relacao_da_peca(pasta, st) if st else ("nao_se_aplica", None)
            if estado == "em_dia":
                valem.append(nome)
            elif estado != "nao_se_aplica":
                faltam.append(nome)
            continue
        if st and _feita(st, fase):
            valem.append(nome)
        elif st and _status(st, fase) == "bloqueada":
            valem.append(nome + " (tentada, não concluída)")
        elif etapa_tentada is not None and _tentativa(pasta, fase, st):
            valem.append(nome + " (tentativa registrada)")
        else:
            faltam.append(nome)
    return {"modo": (reg or {}).get("modo"), "retomada": retomada, "valem": valem, "faltam": faltam,
            "proxima": faltam[0] if faltam else None}


def _cmd_aceitar(a):
    def sai(ok, codigo, mensagem, rc, **extra):
        print(json.dumps(dict({"ok": ok, "codigo": codigo, "mensagem": mensagem}, **extra), ensure_ascii=False))
        return rc
    try:
        texto = texto_da_peca(a.peca)
    except (OSError, ValueError):
        return sai(False, "contrato_invalido", "a peça não foi lida (passe o .md da redação, ou o .docx que o "
                   "transformador recebeu)", 2)
    reg, problema = ler(a.pasta)
    if reg is None or reg["modo"] != "completo":
        return sai(False, "fora_do_completo", problema or "o aceite das pendências é do método completo; na "
                   "minuta rápida a minuta já sai com elas", 1)
    if pesquisa_tentada is None or not pesquisa_tentada.tem_tese_juridica(texto)[0]:
        return sai(False, "sem_tese", "a peça não tem tese jurídica: não há pendência do método a aceitar", 1)
    _pend, gaps, parada = _pendencias_do_completo(texto, a.pasta, reg)
    if parada:
        return sai(False, "etapa_por_fazer", "ainda há etapa do método a fazer antes de perguntar ao advogado",
                   1, parada=parada)
    if not gaps:
        return sai(False, "sem_pendencias", "não há pendência a aceitar: gere a minuta", 1)
    p = " ".join((a.palavras or "").split())
    if not p or len(p) > 600:
        return sai(False, "aceite_recusado", "--palavras leva a resposta dele, como ele escreveu (até 600 "
                   "caracteres)", 1)
    try:
        conf = conferir_aceite(p, gaps)
    except Recusa as e:
        return sai(False, "aceite_recusado", str(e), 1)
    rec = {"schema_version": SCHEMA_ACEITE, "gerado_por": "escolha_do_metodo.py", "palavras": p,
           "pendencias": list(gaps), "pendencias_sha": _sha_lista(gaps), "conferencia": conf,
           "escolha_selo": reg.get("selo"), "redacao_sha": _sha_redacao(a.pasta), "texto_sha": _sha_texto(texto),
           "em": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")}
    rec["selo"] = _selo(rec)
    caminho = os.path.join(a.pasta, ACEITE)
    with open(caminho + ".parcial", "w", encoding="utf-8", newline="\n") as fh:
        json.dump(rec, fh, ensure_ascii=False, indent=2)
        fh.write("\n")
    os.replace(caminho + ".parcial", caminho)
    out = {"ok": True, "codigo": "aceite_gravado", "pendencias": len(gaps), "conferencia": conf["estado"]}
    if conf["estado"] != "conferida":
        out["aviso"] = ("resposta gravada SEM conferência nas mensagens do advogado (" + (conf.get("motivo") or "")
                        + "); a minuta dirá isso na primeira pendência")
    print(json.dumps(out, ensure_ascii=False))
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(prog="escolha_do_metodo.py")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("pergunta")
    r = sub.add_parser("registrar")
    r.add_argument("--pasta", required=True)
    r.add_argument("--modo", required=True)
    r.add_argument("--palavras", required=True)
    c = sub.add_parser("conferir")
    c.add_argument("--pasta", required=True)
    c.add_argument("--peca")
    sub.add_parser("situacao").add_argument("--pasta", required=True)
    ac = sub.add_parser("aceitar-pendencias")
    ac.add_argument("--pasta", required=True)
    ac.add_argument("--peca", required=True)
    ac.add_argument("--palavras", required=True)
    try:
        a = ap.parse_args(argv)
    except SystemExit as e:
        return 2 if e.code else 0
    if a.cmd == "pergunta":
        print(PERGUNTA)
        return 0
    if not os.path.isdir(a.pasta):
        print(json.dumps({"ok": False, "codigo": "contrato_invalido", "mensagem": "a pasta não existe"},
                         ensure_ascii=False))
        return 2
    if a.cmd == "registrar":
        anterior, _ = ler(a.pasta)
        try:
            montar(a.modo, a.palavras)
            conf = conferir_palavras(a.modo, a.palavras, troca=anterior is not None)
            reg = montar(a.modo, a.palavras, anterior=anterior, conferencia=conf)
        except Recusa as e:
            print(json.dumps({"ok": False, "codigo": "escolha_recusada", "mensagem": str(e)}, ensure_ascii=False))
            return 1
        gravar(a.pasta, reg)
        out = {"ok": True, "modo": reg["modo"], "trocou": bool(anterior and anterior["modo"] != reg["modo"]),
               "conferencia": conf["estado"]}
        if reg["modo"] == "completo":

            sit = situacao(a.pasta)
            out["valem"], out["faltam"], out["proxima"] = sit["valem"], sit["faltam"], sit["proxima"]
        if conf["estado"] != "conferida":
            out["aviso"] = ("escolha gravada SEM conferência nas mensagens do advogado (" + (conf.get("motivo") or "")
                            + "); a minuta dirá isso na primeira pendência")
        print(json.dumps(out, ensure_ascii=False))
        return 0
    if a.cmd == "situacao":
        sit = dict(situacao(a.pasta), ok=True)
        ordem = instrucao_da_relacao(a.pasta) if sit.get("proxima") == dict(ETAPAS_DEPOIS)[ETAPA_RELACAO] else None
        if ordem:
            sit["como_proxima"] = ordem
        print(json.dumps(sit, ensure_ascii=False))
        return 0
    if a.cmd == "aceitar-pendencias":
        return _cmd_aceitar(a)
    texto = ""
    if a.peca:
        try:
            texto = texto_da_peca(a.peca)
        except (OSError, ValueError):
            print(json.dumps({"ok": False, "codigo": "contrato_invalido", "mensagem": "a peça não foi lida"},
                             ensure_ascii=False))
            return 2
    reg, problema = ler(a.pasta)
    if a.peca:
        pend, parada = exigir_para_minuta(texto, a.pasta)
        print(json.dumps({"ok": parada is None, "modo": (reg or {}).get("modo"), "pendencias": pend,
                          "parada": parada}, ensure_ascii=False))
        return 0 if parada is None else 1
    if reg is None:
        print(json.dumps({"ok": False, "codigo": "sem_escolha", "mensagem": problema}, ensure_ascii=False))
        return 1
    print(json.dumps({"ok": True, "modo": reg["modo"], "palavras": reg["palavras"]}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    sys.exit(main())
