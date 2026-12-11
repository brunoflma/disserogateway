#!/usr/bin/env python3
# -*- coding: utf-8 -*-
'escolha_anonimizacao.py — a PERGUNTA de anonimizar, por documento, antes de qualquer leitura (3.6.0, F77).'























import argparse
import hashlib
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
try:
    import caso_raiz
except Exception:
    caso_raiz = None
try:
    import falas_do_advogado
except Exception:
    falas_do_advogado = None
try:
    import semaforo_sigilo
except Exception:
    semaforo_sigilo = None

NOME = "ANONIMIZACAO_DOCUMENTOS.json"
RESPOSTAS = ("sim", "nao")
PERGUNTA = ("Antes de eu ler este documento: quer que ele seja anonimizado? Os dados pessoais (nomes das partes, "
            "CPF, endereço, telefone, e-mail, número do processo) são trocados por marcadores no seu computador, "
            "a leitura e a minuta correm sobre os marcadores, e a minuta volta com os nomes reais no fim. Advogado, "
            "magistrado, promotor e razão social continuam visíveis. Mascarado não é anônimo: você confere o "
            "resultado antes da leitura. Responda sim ou não.")
INDISPONIVEL = ("A anonimização roda no computador do advogado. Neste ambiente na nuvem ela não está disponível: "
                "para anonimizar, use o Cowork no Desktop com a pasta do caso ou o Claude Code no computador.")







ENV_RAIZ_SEGURA = "DSR_PSEUDONIMIZACAO_LOCAL_ROOT"
VERSAO_AUTORIZACAO = "dsr.pseudonimizacao.autorizacao.v1"


def raiz_segura():
    """A mesma raiz local segura do pseudonimizar_local.py (paridade provada no teste)."""
    if os.environ.get(ENV_RAIZ_SEGURA):
        base = os.environ[ENV_RAIZ_SEGURA]
    elif os.environ.get("LOCALAPPDATA"):
        base = os.path.join(os.environ["LOCALAPPDATA"], "Dissero", "pseudonimizacao")
    else:
        base = os.path.join(os.path.expanduser("~"), ".local", "share", "dissero", "pseudonimizacao")
    return os.path.realpath(os.path.abspath(base))


def caminho_autorizacao(chave, session_id=None):
    caso = None
    if caso_raiz is not None:
        try:
            caso, _origem, _erro = caso_raiz.caso_id_vigente(session_id=session_id, criar=True)
        except Exception:
            caso = None
    partes = [raiz_segura()] + ([caso] if isinstance(caso, str) and caso.startswith("caso-") else [])
    return os.path.join(*partes, "autorizacao", chave + ".json")


def gravar_autorizacao(chave, session_id=None):
    path = caminho_autorizacao(chave, session_id)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    dados = {"schema_version": VERSAO_AUTORIZACAO, "authorized_by_lawyer": True,
             "scope": "anonimizar o documento %s para leitura e minuta; resposta do advogado registrada em %s"
                      % (chave, time.strftime("%Y-%m-%dT%H:%M:%S")),
             "expires_at": time.strftime("%Y-%m-%d")}
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(dados, fh, ensure_ascii=False, indent=2)
        fh.write("\n")
    return path


def apagar_autorizacao(chave, session_id=None):
    try:
        os.remove(caminho_autorizacao(chave, session_id))
    except OSError:
        pass


def _saida(payload, code=0):
    print(json.dumps(payload, ensure_ascii=False))
    return code


def _remota():
    try:
        return bool(caso_raiz.superficie_remota()) if caso_raiz is not None else False
    except Exception:
        return False


def _caminho(raiz=None, session_id=None):
    if raiz and raiz.strip():
        return os.path.join(os.path.abspath(raiz.strip()), NOME)
    if caso_raiz is not None:
        try:
            return caso_raiz.arquivo(NOME, session_id=session_id)
        except Exception:
            pass
    return os.path.join(os.getcwd(), NOME)


def impressao(documento):
    h = hashlib.sha256()
    with open(documento, "rb") as fh:
        for bloco in iter(lambda: fh.read(1 << 20), b""):
            h.update(bloco)
    return h.hexdigest()[:16]






PASTA_MARCAS = "anonimizacao"
IMPRESSAO_DO_VAZIO = "e3b0c44298fc1c14"


def pasta_marcas():
    base = None
    if caso_raiz is not None:
        try:
            base = caso_raiz.base_dir()
        except Exception:
            base = None
    return os.path.join(base or os.path.join(os.path.expanduser("~"), ".dissero"), PASTA_MARCAS)


def marcar(impressoes, sim, liberar=None):
    'A decisão do advogado por impressão, na pasta base: `<imp>.sim` tranca a leitura (anonimizar) e `<imp>.nao`'



    d = pasta_marcas()
    liberar = set(impressoes if liberar is None else liberar)
    tocadas = []
    for imp in impressoes:
        if not (isinstance(imp, str) and len(imp) == 16 and all(c in "0123456789abcdef" for c in imp)):
            continue
        if imp == IMPRESSAO_DO_VAZIO:
            continue
        os.makedirs(d, exist_ok=True)
        sim_p, nao_p = os.path.join(d, imp + ".sim"), os.path.join(d, imp + ".nao")
        if sim:
            open(sim_p, "w").close()
            if os.path.isfile(nao_p):
                os.remove(nao_p)
        else:
            if imp in liberar and os.path.isfile(sim_p):
                os.remove(sim_p)
            if not os.path.isfile(sim_p):
                open(nao_p, "w").close()
        tocadas.append(imp)
    return tocadas


def decisao(caminho):
    """"sim", "nao" ou None: a decisão do advogado sobre o arquivo (pela impressão), na pasta base."""
    try:
        if not os.path.isfile(caminho):
            return None
        imp = impressao(caminho)
        d = pasta_marcas()
        if os.path.isfile(os.path.join(d, imp + ".sim")):
            return "sim"
        if os.path.isfile(os.path.join(d, imp + ".nao")):
            return "nao"
    except OSError:
        return None
    return None


def marcado(caminho):
    """True quando o arquivo tem a marca da anonimização (o advogado respondeu sim para ele)."""
    try:
        return os.path.isfile(caminho) and os.path.isfile(os.path.join(pasta_marcas(), impressao(caminho) + ".sim"))
    except OSError:
        return False





TRECHOS_DA_PERGUNTA = ("quer que ele seja anonimizado", "responda sim ou nao")
_SIM = frozenset(("sim", "s", "pode", "quero", "anonimize", "anonimizar", "anonimiza", "claro", "ok"))
_NAO = frozenset(("nao", "n", "dispenso", "negativo"))


class Recusa(Exception):
    pass


class SemRegistro(Recusa):
    """Não há registro legível da conversa para conferir a resposta (não é discordância: é falta de prova)."""


def resposta_dita(texto):
    """"sim", "nao" ou None: a resposta com que o texto ABRE (a primeira palavra)."""
    import unicodedata
    t = "".join(c for c in unicodedata.normalize("NFKD", texto or "") if not unicodedata.combining(c)).casefold()
    palavras = [p for p in "".join(c if c.isalnum() else " " for c in t).split()]
    if not palavras:
        return None
    return "sim" if palavras[0] in _SIM else "nao" if palavras[0] in _NAO else None


def _ancora_registrar(entrada):
    cmd = entrada.get("command") if isinstance(entrada, dict) else None
    return isinstance(cmd, str) and "escolha_anonimizacao" in cmd and "registrar" in cmd


def conferir_nao(palavras, env=None):
    """Levanta Recusa quando o «não» não sai da resposta do advogado à pergunta, nesta sessão."""
    if resposta_dita(palavras) != "nao":
        raise Recusa("--palavras leva a resposta do advogado à pergunta, como ele a escreveu (abrindo por «não»)")
    if falas_do_advogado is None:
        raise SemRegistro("o leitor das mensagens do advogado não está nesta cópia")
    falas, fonte, motivo = falas_do_advogado.falas_da_sessao(env, TRECHOS_DA_PERGUNTA, _ancora_registrar)
    if falas is None:
        raise SemRegistro(motivo or "sem registro legível da conversa")
    resp, porque = falas_do_advogado.resposta_a_pergunta(falas, lambda f: resposta_dita(f) is not None)
    if resp is None or fonte == "livro_de_falas":
        raise Recusa(f"{porque or 'a pergunta não está no registro'}: faça a pergunta de anonimizar com o texto fixo e "
                     "grave a resposta dele")
    if resposta_dita(resp) != "nao":
        raise Recusa("a resposta do advogado à pergunta é «sim»: o documento continua anonimizado")
    alvo = falas_do_advogado.normalizar(palavras).strip(" .,;!")
    if alvo not in falas_do_advogado.normalizar(resp):
        raise Recusa("as palavras gravadas não saem da resposta dele; grave a resposta como ele a escreveu")


def _semaforo(texto):
    """A cor, as categorias e a recomendação do semáforo para o texto extraído, ou None (sem texto, sem módulo)."""
    if not (texto and os.path.isfile(texto)) or semaforo_sigilo is None:
        return None
    try:
        r = semaforo_sigilo.avaliar_arquivo(texto)
    except Exception:
        return None
    return {"cor": r["cor"], "recomendacao": r["recomendacao"],
            "categorias": [{"rotulo": c["rotulo"], "cor": c["cor"], "ocorrencias": c["ocorrencias"],
                            "paginas": c["paginas"]} for c in r["categorias"]]}


def _ler(path):
    if not os.path.isfile(path):
        return {"documentos": {}}
    with open(path, encoding="utf-8") as fh:
        d = json.load(fh)
    if not isinstance(d, dict) or not isinstance(d.get("documentos"), dict):
        return {"documentos": {}}
    return d


def main(argv=None):
    ap = argparse.ArgumentParser(description="pergunta de anonimizar, por documento")
    ap.add_argument("acao", choices=("pergunta", "registrar", "consultar"))
    ap.add_argument("--documento")
    ap.add_argument("--resposta", choices=RESPOSTAS)
    ap.add_argument("--session-id")
    ap.add_argument("--raiz")
    ap.add_argument("--texto")
    ap.add_argument("--palavras", help="no registrar com --resposta nao: a resposta do advogado, como ele a escreveu")
    try:
        a = ap.parse_args(argv)
    except SystemExit as e:
        return 0 if e.code in (0, None) else 2
    if a.acao == "pergunta":
        if _remota():
            return _saida({"ok": True, "disponivel": False, "perguntar": False, "mensagem": INDISPONIVEL})
        resposta = None
        if a.documento and os.path.isfile(a.documento):
            try:
                resposta = (_ler(_caminho(a.raiz, a.session_id))["documentos"].get(impressao(a.documento)) or {}).get("resposta")
            except (OSError, ValueError):
                resposta = None
        out = {"ok": True, "disponivel": True, "perguntar": resposta is None, "resposta_registrada": resposta,
               "pergunta": PERGUNTA if resposta is None else None}
        sem = _semaforo(a.texto)
        if sem:
            out["semaforo"] = sem
        return _saida(out)
    if not (a.documento and os.path.isfile(a.documento)):
        return _saida({"ok": False, "codigo": "DOCUMENTO_AUSENTE"}, 2)
    try:
        chave = impressao(a.documento)
        path = _caminho(a.raiz, a.session_id)
        reg = _ler(path)
    except (OSError, ValueError) as e:
        return _saida({"ok": False, "codigo": "LEITURA_FALHOU", "erro": type(e).__name__}, 1)
    if a.acao == "consultar":
        r = reg["documentos"].get(chave) or {}
        return _saida({"ok": True, "documento": chave, "resposta": r.get("resposta") or "pendente"})
    if _remota():
        return _saida({"ok": False, "codigo": "ANONIMIZACAO_INDISPONIVEL_REMOTA", "mensagem": INDISPONIVEL}, 2)
    if not a.resposta or not a.session_id:
        return _saida({"ok": False, "codigo": "USO_INVALIDO",
                       "orientacao": "registrar exige a resposta do advogado (sim ou nao) e o id da sessão"}, 2)
    anterior = reg["documentos"].get(chave) or {}
    conferencia = None
    if a.resposta == "nao":




        destravar = anterior.get("resposta") == "sim" or marcado(a.documento)
        try:
            conferir_nao(a.palavras or "")
            conferencia = "conferida"
        except SemRegistro as e:
            if destravar:
                return _saida({"ok": False, "codigo": "NAO_CONFERIDO", "motivo": f"{e}: o documento continua anonimizado"}, 1)
            conferencia = "nao_conferida"
        except Recusa as e:
            return _saida({"ok": False, "codigo": "NAO_CONFERIDO", "motivo": str(e)}, 1)
    reg["documentos"][chave] = {"resposta": a.resposta, "session_id": a.session_id,
                                "respondido_em": time.strftime("%Y-%m-%dT%H:%M:%S")}
    if conferencia:
        reg["documentos"][chave]["conferencia"] = conferencia
    impressoes, liberar = [chave], [chave]
    texto_imp = None
    if a.texto and os.path.isfile(a.texto):
        try:
            texto_imp = impressao(a.texto)
        except OSError:
            texto_imp = None
    if texto_imp:
        impressoes.append(texto_imp)
        reg["documentos"][chave]["texto_extraido"] = texto_imp
    if a.resposta == "nao" and anterior.get("texto_extraido"):

        impressoes.append(anterior["texto_extraido"])
        liberar.append(anterior["texto_extraido"])
    try:
        marcar(impressoes, a.resposta == "sim", liberar=liberar)
    except OSError as e:
        return _saida({"ok": False, "codigo": "MARCA_FALHOU", "erro": type(e).__name__}, 1)
    try:
        os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
        with open(path, "w", encoding="utf-8", newline="\n") as fh:
            json.dump(reg, fh, ensure_ascii=False, indent=2)
            fh.write("\n")
    except OSError as e:
        return _saida({"ok": False, "codigo": "GRAVACAO_FALHOU", "erro": type(e).__name__}, 1)
    out = {"ok": True, "documento": chave, "resposta": a.resposta}
    try:
        if a.resposta == "sim":
            out["autorizacao"] = gravar_autorizacao(chave, a.session_id)
        else:
            apagar_autorizacao(chave, a.session_id)
    except OSError as e:
        return _saida({"ok": False, "codigo": "AUTORIZACAO_FALHOU", "erro": type(e).__name__}, 1)
    return _saida(out)


if __name__ == "__main__":
    for _fluxo_utf8 in (sys.stdout, sys.stderr):
        try:
            _fluxo_utf8.reconfigure(encoding="utf-8")
        except Exception:
            pass
    sys.exit(main())
