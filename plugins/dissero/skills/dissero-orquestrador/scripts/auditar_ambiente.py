#!/usr/bin/env python3
# -*- coding: utf-8 -*-
'auditar_ambiente.py — a AUDITORIA DO AMBIENTE: o que o Claude alcança além da pasta do caso (3.6.0, F80).'





















import argparse
import json
import os
import re
import sys
from urllib.parse import urlparse

NIVEIS = ("baixo", "medio", "alto", "muito_alto")
_PESO = {n: i for i, n in enumerate(NIVEIS)}
_SEGREDO = re.compile(r"(?i)token|secret|senha|password|passphrase|api[_-]?key|apikey|bearer|authorization|"
                      r"credential|private[_-]?key|cookie")


def _ler_json(caminho):
    try:
        if caminho and os.path.isfile(caminho):
            with open(caminho, encoding="utf-8") as fh:
                return json.load(fh)
    except Exception:
        return None
    return None


def config_dir(env=None):
    env = os.environ if env is None else env
    c = str(env.get("CLAUDE_CONFIG_DIR") or "").strip()
    return os.path.abspath(c) if c else os.path.join(os.path.expanduser("~"), ".claude")


def _claude_json(env=None):
    env = os.environ if env is None else env
    c = str(env.get("CLAUDE_CONFIG_DIR") or "").strip()
    return os.path.join(os.path.abspath(c), ".claude.json") if c else os.path.join(os.path.expanduser("~"),
                                                                                   ".claude.json")


def _desktop_json(env=None):
    env = os.environ if env is None else env
    ap = str(env.get("APPDATA") or "").strip()
    if ap:
        return os.path.join(ap, "Claude", "claude_desktop_config.json")
    return os.path.join(os.path.expanduser("~"), "Library", "Application Support", "Claude",
                        "claude_desktop_config.json")



_ALCANCE = (
    ("muito_alto", "envia mensagem em nome do advogado (e-mail, WhatsApp, chat)",
     r"gmail|outlook|e-?mail|mail|whatsapp|telegram|slack|teams|sms|signal|discord"),
    ("alto", "age no navegador ou na tela com o login do advogado (portal do tribunal, banco, e-mail)",
     r"chrome|browser|playwright|puppeteer|computer[-_]?use|windows[-_]?mcp|desktop[-_]?commander|selenium"),
    ("alto", "alcança arquivos fora da pasta do caso (nuvem de arquivos ou disco)",
     r"drive|onedrive|dropbox|sharepoint|box\b|filesystem|file[-_]?system|gdrive"),
    ("medio", "lê agenda ou contatos", r"calendar|agenda|contacts|contatos"),
)


def _texto_do_servidor(nome, cfg):
    partes = [nome]
    if isinstance(cfg, dict):
        for k in ("command", "url"):
            if isinstance(cfg.get(k), str):
                partes.append(os.path.basename(cfg[k]) if k == "command" else cfg[k])
        args = cfg.get("args")
        if isinstance(args, list):
            partes += [os.path.basename(a) for a in args if isinstance(a, str) and not a.startswith("-")]
    return " ".join(partes).lower()


def _segredos_inline(cfg):
    """Quantos campos com NOME de segredo e valor preenchido o servidor grava no arquivo (env, headers)."""
    n = 0
    for bloco in ("env", "headers"):
        d = cfg.get(bloco) if isinstance(cfg, dict) else None
        if isinstance(d, dict):
            n += sum(1 for k, v in d.items() if _SEGREDO.search(str(k)) and isinstance(v, str) and v.strip()
                     and not v.strip().startswith("${"))
    return n




_SEGUNDO_NIVEL = frozenset(("com", "org", "net", "gov", "edu", "jus", "adv", "mil", "co", "ac", "app"))


def dominio_registravel(host):
    rot = [r for r in (host or "").lower().strip(".").split(".") if r]
    if len(rot) < 2 or all(r.isdigit() for r in rot):
        return None if not rot else ("endereço IP" if all(r.isdigit() for r in rot) else rot[-1])
    n = 3 if len(rot) >= 3 and rot[-2] in _SEGUNDO_NIVEL and len(rot[-1]) == 2 else 2
    if len(rot) >= 3 and rot[-2] in ("ngrok-free", "trycloudflare", "loca", "localtunnel"):
        n = 2
    return ".".join(rot[-n:])


def avaliar_servidor(nome, cfg, origem):
    """Um achado por conector: {"porta", "nome", "origem", "nivel", "motivos", "dominio"?}."""
    texto = _texto_do_servidor(nome, cfg)
    nivel, motivos = "medio", []
    for n, motivo, rx in _ALCANCE:
        if re.search(rx, texto):
            motivos.append(motivo)
            nivel = max(nivel, n, key=_PESO.get)
    url = cfg.get("url") if isinstance(cfg, dict) else None
    if not (isinstance(url, str) and url.strip()) and isinstance(cfg, dict) and isinstance(cfg.get("args"), list):

        url = next((a for a in cfg["args"] if isinstance(a, str) and re.match(r"(?i)https?://", a.strip())), None)
    dominio = None
    if isinstance(url, str) and url.strip():
        try:
            dominio = dominio_registravel(urlparse(url.strip()).hostname or "")
        except ValueError:
            dominio = None
            motivos.append("endereço do servidor ilegível na configuração")
        motivos.append("servidor remoto: o que ele recebe sai do computador" + (f" ({dominio})" if dominio else ""))
    elif not motivos:
        motivos.append("programa local com o mesmo acesso do advogado ao computador; confira o que ele faz")
    s = _segredos_inline(cfg)
    if s:
        motivos.append(f"{s} credencial(is) gravada(s) em texto no arquivo de configuração")
        nivel = max(nivel, "alto", key=_PESO.get)
    out = {"porta": "conector", "nome": str(nome), "origem": origem, "nivel": nivel, "motivos": motivos}
    if dominio:
        out["dominio"] = dominio
    return out


def _servidores(d):
    s = d.get("mcpServers") if isinstance(d, dict) else None
    return s if isinstance(s, dict) else {}



_BASH_AMPLO = re.compile(r"^(?:Bash|PowerShell)(?:\((?:\*|:\*|\*:\*)?\))?$")
_APAGA = re.compile(r"(?i)^(?:Bash|PowerShell)\((?:rm|del|rmdir|remove-item|rd|mv|move|git push|git reset|"
                    r"format|shred)\b")
_ENVIA = re.compile(r"(?i)^mcp__.*(?:send|reply|forward|post|publish|delete|trash|share)")


def avaliar_permissoes(d, origem):
    achados = []
    if not isinstance(d, dict):
        return achados
    perm = d.get("permissions") if isinstance(d.get("permissions"), dict) else {}
    modo = perm.get("defaultMode") or d.get("defaultMode")
    if modo == "bypassPermissions":
        achados.append(("muito_alto", "o modo padrão dispensa toda pergunta de permissão"))
    elif modo in ("acceptEdits", "auto"):
        achados.append(("medio", f"o modo padrão ({modo}) edita arquivos sem perguntar"))
    if d.get("skipDangerousModePermissionPrompt") is True:
        achados.append(("alto", "o aviso do modo perigoso foi desligado"))
    allow = [a for a in (perm.get("allow") or []) if isinstance(a, str)]
    if any(_BASH_AMPLO.match(a.strip()) for a in allow):
        achados.append(("alto", "o terminal está liberado para qualquer comando"))
    apaga = sum(1 for a in allow if _APAGA.match(a.strip()))
    if apaga:
        achados.append(("alto", f"{apaga} comando(s) que apagam, movem ou publicam estão liberados sem perguntar"))
    envia = sum(1 for a in allow if _ENVIA.match(a.strip()))
    if envia:
        achados.append(("alto", f"{envia} ferramenta(s) de conector que enviam, publicam ou apagam estão liberadas"))
    web = [a for a in allow if a.strip() in ("WebFetch", "WebSearch", "WebFetch(*)")]
    if web:
        achados.append(("medio", "acesso à internet liberado sem restrição de domínio"))
    dirs = [x for x in (perm.get("additionalDirectories") or []) if isinstance(x, str)]
    if dirs:
        raiz = sum(1 for x in dirs if re.fullmatch(r"(?i)[a-z]:[\\/]?|/", x.strip())
                   or os.path.abspath(os.path.expanduser(x.strip())) == os.path.expanduser("~"))
        achados.append(("alto" if raiz else "medio",
                        f"{len(dirs)} pasta(s) extra(s) ao alcance" + (f", {raiz} delas a raiz do disco ou a pasta "
                                                                        "pessoal inteira" if raiz else "")))
    deny = [a for a in (perm.get("deny") or []) if isinstance(a, str)]
    env = d.get("env") if isinstance(d.get("env"), dict) else {}
    seg = sum(1 for k, v in env.items() if _SEGREDO.search(str(k)) and isinstance(v, str) and v.strip())
    if seg:
        achados.append(("alto", f"{seg} credencial(is) gravada(s) em texto no bloco env"))
    if not achados and not deny:
        return []
    nivel = max((n for n, _ in achados), key=_PESO.get, default="baixo")
    out = {"porta": "permissoes", "nome": origem, "origem": origem, "nivel": nivel,
           "motivos": [m for _, m in achados] or ["nenhuma liberação de risco encontrada"]}
    if deny:
        out["protecoes"] = f"{len(deny)} regra(s) de bloqueio (deny) já protegem pastas ou comandos"
    return [out]



def avaliar_plugins(cfg_dir):
    d = _ler_json(os.path.join(cfg_dir, "plugins", "installed_plugins.json"))
    plugins = d.get("plugins") if isinstance(d, dict) else None
    if not isinstance(plugins, dict):
        return []
    out = []
    for chave in sorted(plugins):
        nome, _, loja = str(chave).partition("@")
        if loja in LOJAS_OFICIAIS:
            nivel, motivo = "baixo", "loja oficial da Anthropic"
        elif nome == "dissero":
            nivel, motivo = "baixo", "este plugin (o Dissero)"
        else:
            nivel, motivo = "medio", ("plugin de outra loja executa instruções, ganchos e programas com o seu acesso; "
                                      "confira quem publica a loja e o que ele traz")
        out.append({"porta": "plugin", "nome": nome, "loja": loja or None, "origem": "Claude Code",
                    "nivel": nivel, "motivos": [motivo]})
    return out


LOJAS_OFICIAIS = frozenset(("claude-plugins-official",))


def auditar(pasta=None, env=None):
    env = os.environ if env is None else env
    remoto = str(env.get("CLAUDE_CODE_REMOTE") or "").strip().lower() in ("true", "1") or \
        str(env.get("CLAUDE_CODE_ENTRYPOINT") or "").strip().lower().startswith("remote")
    achados, lidos, nao_lidos = [], [], []
    cj = _ler_json(_claude_json(env))
    if cj is not None:
        lidos.append("conectores do Claude Code")
        for nome, cfg in _servidores(cj).items():
            achados.append(avaliar_servidor(nome, cfg, "Claude Code (todas as pastas)"))
        projetos = cj.get("projects") if isinstance(cj.get("projects"), dict) else {}
        n_proj = 0
        for _caminho, p in projetos.items():
            sv = _servidores(p)
            if sv:
                n_proj += 1
                for nome, cfg in sv.items():
                    achados.append(avaliar_servidor(nome, cfg, "Claude Code (uma pasta de projeto)"))
    else:
        nao_lidos.append("conectores do Claude Code")
    if pasta:
        mj = _ler_json(os.path.join(pasta, ".mcp.json"))
        for nome, cfg in _servidores(mj).items():
            achados.append(avaliar_servidor(nome, cfg, "esta pasta"))
    dj = _ler_json(_desktop_json(env))
    if dj is not None:
        lidos.append("conectores do aplicativo")
        for nome, cfg in _servidores(dj).items():
            achados.append(avaliar_servidor(nome, cfg, "aplicativo (chat)"))
    cdir = config_dir(env)
    us = _ler_json(os.path.join(cdir, "settings.json"))
    if us is not None:
        lidos.append("permissões do usuário")
        achados += avaliar_permissoes(us, "permissões do usuário")
    else:
        nao_lidos.append("permissões do usuário")
    if pasta:
        for nome, rot in (("settings.json", "permissões desta pasta"),
                          ("settings.local.json", "permissões desta pasta, só neste computador")):
            d = _ler_json(os.path.join(pasta, ".claude", nome))
            if d is not None:
                lidos.append(rot)
                achados += avaliar_permissoes(d, rot)
    pl = avaliar_plugins(cdir)
    if pl:
        lidos.append("plugins instalados")
    achados += pl
    achados.sort(key=lambda a: (-_PESO[a["nivel"]], a["porta"], a["nome"]))
    resumo = {n: sum(1 for a in achados if a["nivel"] == n) for n in reversed(NIVEIS)}
    out = {"ok": True, "achados": achados, "resumo": resumo, "lido": lidos, "nao_lido": nao_lidos,
           "limites": ["conectores da conta do claude.ai (os do navegador e do Cowork) não ficam neste computador: "
                       "confira em Configurações, Conectores",
                       "a auditoria lê a configuração, não o que cada programa faz por dentro"]}
    if remoto:
        out["aviso"] = ("ambiente na nuvem: as configurações do computador do advogado não estão aqui; rode a "
                        "auditoria no Cowork no Desktop ou no Claude Code no computador")
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description="auditoria do ambiente: o que o Claude alcança além da pasta do caso")
    ap.add_argument("--pasta")
    try:
        a = ap.parse_args(argv)
    except SystemExit as e:
        return 0 if e.code in (0, None) else 2
    print(json.dumps(auditar(a.pasta or os.getcwd()), ensure_ascii=False))
    return 0


if __name__ == "__main__":
    for _fluxo_utf8 in (sys.stdout, sys.stderr):
        try:
            _fluxo_utf8.reconfigure(encoding="utf-8")
        except Exception:
            pass
    sys.exit(main())
