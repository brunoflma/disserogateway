#!/usr/bin/env python3
# -*- coding: utf-8 -*-
'escolha_especialistas.py — a OPÇÃO do advogado pelos agentes especialistas (piloto da 3.6.0, F74).'






















import argparse
import datetime
import hashlib
import json
import os
import re
import sys
import unicodedata

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
try:
    import falas_do_advogado
except Exception:
    falas_do_advogado = None
try:
    import caso_raiz
except Exception:
    caso_raiz = None

NOME = "ESPECIALISTAS.json"
SCHEMA = "dsr.escolha_especialistas.v1"
ESTADOS = ("ligado", "desligado")

FRASES = {"ligado": "usar os agentes especialistas", "desligado": "sem os agentes especialistas"}


class Recusa(Exception):
    pass


def _norm(texto):
    if falas_do_advogado is not None:
        return falas_do_advogado.normalizar(texto)
    t = unicodedata.normalize("NFKD", texto or "")
    return " ".join("".join(c for c in t if not unicodedata.combining(c)).split()).casefold()


def _plano(texto):
    """Sem acento e sem caixa, MAS com pontuação, aspas e quebras de linha: são elas que dizem citação e pergunta."""
    t = unicodedata.normalize("NFKD", texto or "")
    return "".join(c for c in t if not unicodedata.combining(c)).casefold()


_ASPAS = "\"'`´«»“”‘’„‟‹›"



_ANTES_OK = frozenset(("pode", "podemos", "poderia", "voce", "vamos", "quero", "prefiro", "gostaria", "de", "eu", "ok",
                       "sim", "entao", "agora", "por", "favor", "e", "ja", "tambem", "aqui", "so", "pois", "bom", "certo"))
_DEPOIS_OK = frozenset(("nesta", "neste", "nessa", "nesse", "na", "no", "peca", "caso", "processo", "demanda", "minuta",
                        "por", "favor", "agora", "aqui", "tambem", "daqui", "em", "diante", "para", "esta", "este",
                        "essa", "esse", "obrigado", "obrigada", "ok"))
_PEDIDO_EM_PERGUNTA = frozenset(("pode", "podemos", "poderia", "voce"))


def estado_dito(texto):
    '"ligado", "desligado" ou None: a frase fixa como PEDIDO do advogado. Vale a frase numa sentença sem aspas, com'


    plano = _plano(texto)
    frases = {e: _plano(f) for e, f in FRASES.items()}
    if sum(1 for f in frases.values() if f in plano) != 1:
        return None
    for sent in re.findall(r"[^.!?\n]+[.!?]?", plano):
        for estado, f in frases.items():
            i = sent.find(f)
            if i < 0:
                continue
            if any(c in sent for c in _ASPAS) or ":" in sent[:i]:
                continue
            antes = re.findall(r"\w+", sent[:i])
            depois = re.findall(r"\w+", sent[i + len(f):])
            if any(p not in _ANTES_OK for p in antes) or len(depois) > 6 or any(p not in _DEPOIS_OK for p in depois):
                continue
            if sent.rstrip().endswith("?") and not (antes and antes[0] in _PEDIDO_EM_PERGUNTA):
                continue
            return estado
    return None




def _selo(reg):
    base = {k: v for k, v in reg.items() if k != "selo"}
    return hashlib.sha256(json.dumps(base, ensure_ascii=False, sort_keys=True,
                                     separators=(",", ":")).encode("utf-8")).hexdigest()


def _ancora_registrar(entrada):
    cmd = entrada.get("command") if isinstance(entrada, dict) else None
    return isinstance(cmd, str) and "escolha_especialistas" in cmd and "registrar" in cmd


def conferir_palavras(estado, palavras, env=None, livro=None):
    '{"estado": "conferida", "fonte", "fala"}; levanta Recusa quando a opção não se sustenta.'



    if estado_dito(palavras) != estado:
        raise Recusa(f"as palavras não trazem a frase «{FRASES[estado]}»; grave o que ele escreveu, como escreveu")
    if falas_do_advogado is None:
        raise Recusa("o leitor das mensagens do advogado não está nesta cópia; a opção não se liga e o trabalho "
                     "segue pelo fluxo de sempre")
    falas, fonte, motivo = falas_do_advogado.falas_da_sessao(env, None, _ancora_registrar, livro)
    if falas is None:
        raise Recusa(f"{motivo or 'sem registro legível da conversa'}; a opção não se liga e o trabalho segue "
                     "pelo fluxo de sempre")
    dele = [f for f in falas if getattr(f, "origem", "digitada") in ("digitada", "enfileirada")]
    com_frase = [f for f in dele if estado_dito(f)]
    if not com_frase:
        raise Recusa("o advogado não escreveu a frase nesta conversa; não ligue os especialistas por ele")
    ultima = com_frase[-1]
    if estado_dito(ultima) != estado:
        raise Recusa(f"a última mensagem dele com a frase diz «{FRASES[estado_dito(ultima)]}»")
    alvo = _norm(palavras).strip(" .,;!")
    if alvo not in _norm(ultima):
        raise Recusa("as palavras gravadas não saem da mensagem dele; grave a frase como ele a escreveu")
    return {"estado": "conferida", "fonte": fonte, "fala": " ".join(ultima.split())[:300]}


def montar(estado, palavras, conferencia, agora=None, anterior=None):
    if estado not in ESTADOS:
        raise Recusa("--estado é ligado ou desligado")
    p = " ".join((palavras or "").split())
    if not p:
        raise Recusa("--palavras é obrigatório: a frase que o advogado escreveu, como ele escreveu")
    if len(p) > 600:
        raise Recusa("--palavras leva só a frase dele (até 600 caracteres), não a conversa")
    reg = {"schema_version": SCHEMA, "gerado_por": "escolha_especialistas.py", "estado": estado, "palavras": p,
           "em": (agora or datetime.datetime.now(datetime.timezone.utc)).strftime("%Y-%m-%dT%H:%M:%SZ"),
           "conferencia": conferencia}
    if isinstance(anterior, dict) and anterior.get("estado") in ESTADOS:
        hist = list(anterior.get("historico") or [])
        hist.append({k: anterior.get(k) for k in ("estado", "palavras", "em")})
        reg["historico"] = hist[-10:]
    reg["selo"] = _selo(reg)
    return reg


def caminho(raiz=None, cwd=None, session_id=None):
    if raiz:
        return os.path.join(os.path.abspath(raiz), NOME)
    if caso_raiz is not None:
        try:
            return caso_raiz.arquivo(NOME, cwd=cwd, session_id=session_id)
        except Exception:
            pass
    return os.path.join(cwd or os.getcwd(), NOME)


def ler(arquivo):
    """(registro, None) ou (None, motivo). Registro escrito ou alterado à mão não vale."""
    if not os.path.isfile(arquivo):
        return None, "o advogado não pediu os agentes especialistas neste caso"
    try:
        with open(arquivo, encoding="utf-8") as fh:
            reg = json.load(fh)
    except Exception:
        return None, "o registro da opção pelos especialistas está ilegível"
    if (not isinstance(reg, dict) or reg.get("schema_version") != SCHEMA or reg.get("estado") not in ESTADOS
            or reg.get("gerado_por") != "escolha_especialistas.py" or not str(reg.get("palavras") or "").strip()
            or not isinstance(reg.get("conferencia"), dict) or reg["conferencia"].get("estado") != "conferida"
            or reg.get("selo") != _selo(reg)):
        return None, "o registro da opção pelos especialistas não foi gravado pelo script (ou foi alterado depois)"
    return reg, None


def ligado(arquivo):
    """(True, None) com a opção ligada e conferida; senão (False, motivo)."""
    reg, motivo = ler(arquivo)
    if reg is None:
        return False, motivo
    if reg["estado"] != "ligado":
        return False, "o advogado desligou os agentes especialistas neste caso"
    return True, None


def gravar(arquivo, reg):
    os.makedirs(os.path.dirname(arquivo) or ".", exist_ok=True)
    tmp = arquivo + ".parcial"
    with open(tmp, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(reg, fh, ensure_ascii=False, indent=2)
        fh.write("\n")
    os.replace(tmp, arquivo)
    return arquivo


def registrar(estado, palavras, raiz=None, env=None, livro=None, agora=None):
    arq = caminho(raiz, session_id=(env or os.environ).get("CLAUDE_CODE_SESSION_ID"))
    conf = conferir_palavras(estado, palavras, env=env, livro=livro)
    anterior, _ = ler(arq)
    return gravar(arq, montar(estado, palavras, conf, agora=agora, anterior=anterior))


def _saida(obj, codigo):
    print(json.dumps(obj, ensure_ascii=False))
    return codigo


def main(argv=None):
    ap = argparse.ArgumentParser(prog="escolha_especialistas.py")
    sub = ap.add_subparsers(dest="cmd")
    sub.add_parser("frases")
    r = sub.add_parser("registrar")
    r.add_argument("--estado", required=True, choices=ESTADOS)
    r.add_argument("--palavras", required=True)
    r.add_argument("--raiz")
    c = sub.add_parser("consultar")
    c.add_argument("--raiz")
    try:
        a = ap.parse_args(argv)
    except SystemExit as e:
        return 0 if e.code in (0, None) else 2
    if a.cmd == "frases":
        print("Para ligar: «%s». Para desligar: «%s»." % (FRASES["ligado"], FRASES["desligado"]))
        return 0
    if a.cmd == "registrar":
        try:
            arq = registrar(a.estado, a.palavras, raiz=a.raiz)
        except Recusa as e:
            return _saida({"ok": False, "codigo": "opcao_recusada", "motivo": str(e)}, 1)
        return _saida({"ok": True, "estado": a.estado, "arquivo": arq}, 0)
    if a.cmd == "consultar":
        arq = caminho(a.raiz, session_id=os.environ.get("CLAUDE_CODE_SESSION_ID"))
        sim, motivo = ligado(arq)
        return _saida({"ok": True, "ligado": sim, "motivo": motivo}, 0 if sim else 1)
    ap.print_usage()
    return 2


if __name__ == "__main__":
    for _fluxo_utf8 in (sys.stdout, sys.stderr):
        try:
            _fluxo_utf8.reconfigure(encoding="utf-8")
        except Exception:
            pass
    sys.exit(main())
