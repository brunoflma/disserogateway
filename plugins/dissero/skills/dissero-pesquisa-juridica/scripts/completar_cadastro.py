#!/usr/bin/env python3
'Completa o cadastro de um julgado já gravado, com quem completou, quando e a fonte.'



























from __future__ import annotations

import argparse
import copy
import json
import os
import sys
import tempfile
from datetime import date

from achado_contract import (FONTES_PADRAO, cadastro_incompleto_para_confirmar, carregar_json,
                             texto, validar_documento, violacoes_por_achado)
from shell_seguro import citar as _citar, codigo as _codigo, FRASE_MARCADOR

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass


CAMPOS = {
    "citation.status": ("status", ("sumula", "tema")),
    "citation.identifier": ("identificador", ("sumula", "tema")),
    "situacao_tema": ("situacao_tema", ("tema",)),
}
NOME = {"citation.status": "a situação", "citation.identifier": "o número",
        "situacao_tema": "a situação do tema"}


def _ler(achado, campo):
    if campo.startswith("citation."):
        return (achado.get("citation") or {}).get(campo.split(".", 1)[1])
    return achado.get(campo)


def _escrever(achado, campo, valor):
    if campo.startswith("citation."):
        achado.setdefault("citation", {})[campo.split(".", 1)[1]] = valor
    else:
        achado[campo] = valor


def _gravar_atomico(dados, caminho):
    pasta = os.path.dirname(os.path.abspath(caminho)) or "."
    fd, tmp = tempfile.mkstemp(prefix=".cadastro-", suffix=".tmp", dir=pasta)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as fh:
            json.dump(dados, fh, ensure_ascii=False, indent=2)
            fh.write("\n")
        os.replace(tmp, caminho)
    except BaseException:
        try:
            os.remove(tmp)
        except OSError:
            pass
        raise


def completar(dados, ident, valores, por, fonte, em, fontes_path=FONTES_PADRAO, arquivo=None):
    """(resultado, codigo de saída). `valores` = {campo: valor}. Não toca em `dados` se recusar."""
    def recusa(codigo, erro, rc=1, **extra):
        return {"ok": False, "gravado": False, "codigo": codigo, "erro": erro, **extra}, rc

    achados = dados.get("achados") if isinstance(dados, dict) else None
    if not isinstance(achados, list):
        return recusa("REGISTRO_ILEGIVEL", "o registro não tem a lista de julgados", 2)
    indice = next((i for i, a in enumerate(achados)
                   if isinstance(a, dict) and texto(a.get("id")) == ident), None)
    if indice is None:
        return recusa("ITEM_DESCONHECIDO", f"não há julgado {ident} neste registro", 2)
    if len(texto(por)) < 3 or len(texto(fonte)) < 3:
        return recusa("SEM_AUTOR_OU_FONTE", "diga quem completou (--por) e a fonte oficial que "
                                            "mostra o valor (--fonte)", 2)
    achado = achados[indice]
    natureza = texto(achado.get("nature"))


    if (achado.get("use_status") == "allowed"
            or (achado.get("verification") or {}).get("result") == "confirmed"):
        return recusa("JA_CONFERIDO", f"{ident} já está confirmado; o cadastro dele não se "
                                      f"completa depois, muda-se por uma nova conferência")
    faltam = {c for c, _ in cadastro_incompleto_para_confirmar(achado)}
    novo = copy.deepcopy(dados)
    alvo = novo["achados"][indice]
    registros, mudou = [], []
    for campo, valor in valores.items():
        valor = texto(valor).strip()
        if not valor:
            return recusa("VALOR_VAZIO", f"{NOME[campo]} veio vazio", 2)
        admite = CAMPOS[campo][1]
        if admite and natureza not in admite:
            return recusa("CAMPO_FORA_DA_NATUREZA",
                          f"{NOME[campo]} só se completa em {' ou '.join(admite)}; {ident} é "
                          f"{natureza}", 2)
        antes = _ler(alvo, campo)
        if texto(antes).strip() == valor:
            continue
        if campo not in faltam and not texto(antes).strip():
            return recusa("CAMPO_NAO_PENDENTE", f"{NOME[campo]} não é o que falta para confirmar "
                                                f"{ident}; este comando só completa o que falta", 2)
        if texto(antes).strip():
            return recusa("CAMPO_JA_PREENCHIDO",
                          f"{ident}: {NOME[campo]} já está preenchida com «{texto(antes)}»; este "
                          f"comando completa o que falta, não corrige o que existe",
                          campo=campo, atual=antes)
        _escrever(alvo, campo, valor)
        registros.append({"campo": campo, "antes": antes, "depois": valor, "por": texto(por),
                          "em": em, "fonte": texto(fonte)})
        mudou.append(campo)
    if not mudou:
        return {"ok": True, "gravado": False, "id": ident, "campos": [],
                "resumo": "nada a mudar: o cadastro já tinha esses valores"}, 0
    import achado_contract as ac
    status_novo = texto((alvo.get("citation") or {}).get("status"))
    sit_nova = alvo.get("situacao_tema")
    if (natureza == "tema" and sit_nova and ac._RX_STATUS_AFETADO.search(status_novo)
            and sit_nova not in ac.SITUACOES_SEM_TESE_FIRMADA):
        return recusa("SITUACAO_INCOERENTE", f"{ident}: o status diz afetação («{status_novo}») e "
                                             f"a situação diz {sit_nova}; confira na página do "
                                             f"tribunal e complete os dois coerentes")
    alvo["cadastro_completado"] = list(alvo.get("cadastro_completado") or []) + registros



    do_item = violacoes_por_achado(novo, [indice], fontes_path=fontes_path)["achados"].get(indice)
    if do_item:
        return recusa("CONTRATO_VIOLADO", f"{ident}: o cadastro completado não cabe no contrato",
                      violacoes=do_item)
    antes_doc = set(validar_documento(copy.deepcopy(dados), fontes_path=fontes_path))
    novas = [e for e in validar_documento(copy.deepcopy(novo), fontes_path=fontes_path)
             if e not in antes_doc]
    if novas:
        return recusa("CONTRATO_VIOLADO", "completar o cadastro criaria violação nova no registro",
                      violacoes=novas)
    dados.clear()
    dados.update(novo)
    ref = texto(achado.get("reference")) or ident

    _arq = _citar(arquivo) if texto(arquivo) else "<achados.json>"
    feito = ", ".join(f"{NOME[c]} ({_ler(alvo, c)})" for c in mudou)
    return {"ok": True, "gravado": True, "id": ident, "campos": mudou, "registros": registros,
            "resumo": f"{ref}: cadastro completado com {feito}, por {texto(por)}, fonte "
                      f"{texto(fonte)}",
            "proximo_passo": (
                "Se este julgado ficou pendente no registro do recibo por cadastro incompleto, "
                "registre de novo o MESMO recibo com "
                + _codigo("registrar_confirmacao_manual.py " + _arq + " --recibo <envelope.json> -o " + _arq)
                + ": o que foi completado fica fora do conteúdo conferido na tela, e a conferência "
                "continua valendo. " + FRASE_MARCADOR)}, 0


def main(argv=None):
    parser = argparse.ArgumentParser(description="Completa o cadastro de um julgado já gravado "
                                                 "(situação e número de súmula ou tema)")
    parser.add_argument("arquivo", help="achados.json")
    parser.add_argument("--id", required=True, help="id do julgado no registro")
    parser.add_argument("--status", help="situação da súmula ou do tema, como a fonte diz "
                                         "(ex.: Vigente, Cancelada)")
    parser.add_argument("--identificador", help="número da súmula ou do tema")
    parser.add_argument("--situacao-tema", choices=("afetado_com_suspensao",
                                                     "afetado_sem_suspensao", "julgado",
                                                     "revisado", "cancelado"))
    parser.add_argument("--fonte", required=True, help="endereço ou documento oficial que mostra "
                                                       "o valor")
    parser.add_argument("--por", required=True, help="nome de quem completou")
    parser.add_argument("--data", default="", help="AAAA-MM-DD (padrão: hoje)")
    parser.add_argument("-o", "--saida", help="onde gravar (padrão: o próprio arquivo)")
    parser.add_argument("--fontes", default=FONTES_PADRAO)
    args = parser.parse_args(argv)

    valores = {c: v for c, v in (("citation.status", args.status),
                                 ("citation.identifier", args.identificador),
                                 ("situacao_tema", args.situacao_tema)) if v is not None}
    if not valores:
        print(json.dumps({"ok": False, "gravado": False, "codigo": "NADA_A_COMPLETAR",
                          "erro": "diga o que completar: --status, --identificador ou "
                                  "--situacao-tema"}, ensure_ascii=False))
        return 2
    try:
        dados = carregar_json(args.arquivo)
    except Exception as erro:
        print(json.dumps({"ok": False, "gravado": False, "codigo": "REGISTRO_ILEGIVEL",
                          "erro": str(erro)}, ensure_ascii=False))
        return 2
    em = args.data or date.today().isoformat()
    resultado, rc = completar(dados, args.id, valores, args.por, args.fonte, em, args.fontes,
                              arquivo=args.saida or args.arquivo)
    if resultado.get("gravado"):
        saida = args.saida or args.arquivo
        _gravar_atomico(dados, saida)
        resultado["saida"] = saida
    print(json.dumps(resultado, ensure_ascii=False))
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
