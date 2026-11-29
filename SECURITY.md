# Política de Segurança

## Escopo e confidencialidade

Este repositório (`disserogateway`) é **proprietário**. Falhas de segurança, credenciais
ou dados reais de clientes nunca devem ser registrados em issues, comentários de
PR, commits ou logs.

## Como reportar uma vulnerabilidade

Relate vulnerabilidades ou incidentes diretamente em canal privado:

- **E-mail:** ferreira.brunomatos@gmail.com

Inclua no relato:
- Descrição técnica do problema e do impacto;
- Passos para reproduzir em ambiente controlado (use sempre dados sintéticos);
- Commit ou ambiente afetado.

## Práticas obrigatórias

- Nunca versionar chaves de API, tokens OAuth, segredos ou arquivos `.env`.
- Validar alterações em ambiente isolado antes de qualquer promoção em produção.
- Confirmaremos o recebimento de relatos em até **72 horas**.
