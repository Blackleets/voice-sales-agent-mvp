# Contributing

Gracias por querer mejorar **Voice Sales Agent MVP**.

## Reglas rápidas

- mantén el fallback heurístico funcionando
- no metas credenciales en el código
- cualquier cambio en análisis o chat debe venir con tests
- si tocas API o UI, valida el flujo real además de `pytest`

## Setup

```bash
python -m pip install -e .[dev]
```

## Ejecutar tests

```bash
PYTHONPATH=. pytest tests/test_analysis.py tests/test_conversation.py tests/test_server.py -q
```

## Ejecutar local

```bash
python serve.py
```

## Estilo de contribución

1. cambia lo mínimo necesario
2. verifica que no rompes `heuristic`, `auto` y `llm`
3. actualiza README si cambias endpoints o UX
4. evita agregar complejidad de CRM si no aporta al MVP
