# RAG Editais de TI — Pará (PNCP)

Pipeline reprodutível em Python e Jupyter Notebooks para coletar, classificar, extrair texto, indexar e consultar contratações e anexos de licitações de TI no Portal Nacional de Contratações Públicas (PNCP), com foco no estado do Pará.

## Arquitetura do Pipeline

1. **Coleta (`01_coleta_pncp_pa.ipynb`)**: coleta contratações do PNCP para o Pará, deduplica por `numeroControlePNCP` e consolida em `data/processed/`.
2. **Validação e Filtro (`filtro_ti.py`, `02_validar_filtro.ipynb`)**: classificação determinística em 3 camadas para isolar contratações de TI (`contratacoes_ti_pa_v2.csv`) e validar contra gabarito.
3. **Listagem de Anexos (`03a_baixar_anexos.ipynb`)**: consulta a API do PNCP para cada `numeroControlePNCP`, salva JSONs em `data/raw/anexos_meta/` e registra o log deduplicado em `data/raw/anexos_log.csv` (com retomada e *circuit breaker*).
4. **Manifesto e Download (`03b_baixar_anexos.ipynb`)**: gera `data/processed/documentos_manifesto.csv` (`utf-8-sig`) e baixa os documentos em `data/raw/anexos/` via escrita atômica (`.part` + `replace`).
5. **Extração de Texto (`04_extrair_texto.ipynb`)**: detecta formato real (`pdf`, `docx`, `xlsx`, `zip`, `html`), extrai texto com `pymupdf` (e XML para `docx`), salva `.txt` em `data/processed/textos/` e gera `data/processed/textos_indice.csv`.
6. **Indexação Vetorial (`05_indexar.py`, `05_indexar.ipynb`)**: faz *chunking* e gera *embeddings* com `intfloat/multilingual-e5-small` (`passage: ` / `query: `) na coleção `editais_ti_pa` do ChromaDB (`data/chroma/`).
7. **Consulta e Consolidação (`06_responder.py`, `06_responder_ollama.ipynb`)**: recupera trechos por similaridade e palavra-chave, classifica esfera (`ESTADUAL/PA`, `MUNICIPAL/PA`, `FEDERAL/NACIONAL`) e tipo de contratação, com suporte opcional a Ollama (`qwen2.5:3b`), exportando `data/processed/resultados_pncp_pa.csv`.
8. **Auditoria (`analise.ipynb`)**: confere esferas, itens fora do objeto, deduplicação e gera `data/processed/amostra_objeto_auditada.csv` e `data/processed/resultados_pncp_pa_auditado.csv`.

## Estrutura do Repositório

```text
rag-editais-ti-para - ANDAMENTO/
├── .vscode/
│   └── settings.json
├── data/
│   ├── chroma/                  # ignorado no Git
│   ├── processed/
│   │   ├── textos/              # ignorado no Git
│   │   ├── amostra_objeto_auditada.csv
│   │   ├── amostra_para_rotular_v2.csv
│   │   ├── contratacoes_ti_pa.csv
│   │   ├── contratacoes_ti_pa_v2.csv
│   │   ├── documentos_manifesto.csv
│   │   ├── gabarito_filtro_v2.csv
│   │   ├── resultados_pncp_pa.csv
│   │   ├── resultados_pncp_pa_auditado.csv
│   │   └── textos_indice.csv
│   └── raw/                     # ignorado no Git
├── figs/
├── .env                       # ignorado no Git
├── .gitignore
├── README.md
├── requirements.txt
├── 01_coleta_pncp_pa.ipynb
├── 02_validar_filtro.ipynb
├── 03a_baixar_anexos.ipynb
├── 03b_baixar_anexos.ipynb
├── 04_extrair_texto.ipynb
├── 05_indexar.ipynb
├── 05_indexar.py
├── 06_responder_ollama.ipynb
├── 06_responder.py
├── analise.ipynb
└── filtro_ti.py
```

## Como Executar

1. Crie e ative o ambiente virtual e instale as dependências:
   ```bash
   pip install -r requirements.txt
   ```
2. (Opcional) Para respostas assistidas por LLM local, suba o Ollama com o modelo configurado em `06_responder.py`:
   ```bash
   ollama pull qwen2.5:3b
   ```
3. Execute os notebooks/scripts na ordem (`01` → `06`), ou rode diretamente a consulta consolidada:
   ```bash
   python 06_responder.py
   ```
4. Revise e exporte a auditoria em `analise.ipynb`.

## Padrões e Observações

- **Encoding:** CSVs de saída usam `utf-8-sig` para compatibilidade com Excel e LibreOffice.
- **Deduplicação:** `numeroControlePNCP` nas etapas de contratação/indexação e chave `(objeto/contrato, termo)` na auditoria.
- **Limites de indexação:** `05_indexar.py` aplica `MAX_CHARS_DOC`, `TAMANHO` e `SOBREPOSICAO`; alterá-los exige reindexação consciente da coleção.
- **Segurança e limpeza:** `data/raw/`, `data/chroma/`, `data/processed/textos/`, `.env`, `__pycache__/` e `desktop.ini` ficam ignorados via `.gitignore`.

## Autor

Jonatan Trindade
- GitHub: https://github.com/Jonatan-Trindade
- LinkedIn: https://linkedin.com/in/jonatan-trindade
- Kaggle: https://www.kaggle.com/trinmat