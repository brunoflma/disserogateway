# -*- coding: utf-8 -*-
'agentes_dissero.py — GERADO por build/agentes_especialistas.py; não edite à mão.'





PREFIXO = "dissero:"

TIPOS = {
    "dissero:leitor-de-documentos": "leitor",
    "dissero:redator-civel": "redator",
    "dissero:redator-familia": "redator",
    "dissero:redator-trabalhista": "redator",
    "dissero:redator-criminal": "redator",
    "dissero:redator-previdenciario": "redator",
    "dissero:redator-empresarial-tributario": "redator",
    "dissero:redator-publico": "redator",
    "dissero:anonimizador": "anonimizador",
    "dissero:julgador": "julgador",
    "dissero:verificador": "verificador",
}


def cinto_de(agent_type):
    'O cinto do tipo («leitor», «redator», «julgador», «verificador»...), «desconhecido» para tipo do Dissero'


    if not isinstance(agent_type, str):
        return None
    t = agent_type.strip()
    if not t.lower().startswith(PREFIXO):
        return None
    return TIPOS.get(t, "desconhecido")
