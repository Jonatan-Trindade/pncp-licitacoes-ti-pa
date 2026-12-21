# Licitações de TI no Pará: busca semântica + auditoria (PNCP)

<p align="center">
  <img src="figs/dashboard_pncp_ti_pa_preview.png" alt="Preview do Dashboard Power BI" width="100%">
</p>


![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)
![ChromaDB](https://img.shields.io/badge/ChromaDB-vector%20DB-orange)
![Jupyter](https://img.shields.io/badge/Jupyter-F37626?logo=jupyter&logoColor=white)
![Ollama](https://img.shields.io/badge/Ollama-opcional-lightgrey)

> Quais órgãos do Pará **realmente contratam** firewall, switch ou SD-WAN? Este projeto coleta editais do PNCP, indexa o texto e separa quem contrata o item de quem apenas o menciona.
>
> *Semantic search and deterministic classification of IT public procurement in Pará, Brazil, validated by manual audit.*

## O problema

Buscar a palavra "firewall" em um edital e achar o termo **não significa que o órgão está contratando firewall**. O termo pode aparecer numa lista de tarefas de suporte, como requisito de um software ou dentro de um serviço maior. Uma busca por palavra-chave tem boa cobertura, mas muita imprecisão.

Este projeto resolve isso em camadas: recupera os trechos relevantes, classifica o tipo de contratação com regras explicáveis e valida o resultado contra a fonte oficial.

## Resultados

- **776 documentos** de licitações indexados, gerando **12.473 trechos** vetorizados (indexação em 33 min, em máquina local).
- **5 termos** testados em lote: `firewall`, `switch`, `impressora`, `backup` e `sd-wan`, com **25 registros** classificados.
- **Auditoria manual** das 5 ocorrências em que o termo não estava no objeto da contratação, conferidas uma a uma no PNCP:

| Termo | Órgão | Decisão | O que a auditoria encontrou |
|---|---|---|---|
| backup | Município de Nova Timboteua (Municipal/PA) | `MENCIONA` | Aparece só na formatação de PCs e notebooks, sem solução dedicada |
| backup | Município de Paragominas (Municipal/PA) | `REQUISITO TÉCNICO` | Recurso exigido de um SaaS de gestão pública |
| backup | MJSP / SR-PF-PA (Federal) | `SERVIÇO` | Suporte TIC N2/N3, com backup como sistema sustentado |
| sd-wan | TSE / TRE-PA (Federal) | `CONTRATA/ADQUIRE` | Item 4: subscrição de SD-WAN, quantidade 2, R$ 457.652,58 |
| sd-wan | TST / TRT-8 (Federal) | `REQUISITO TÉCNICO` | Links dedicados BGP/anti-DDoS; os itens listados são acesso por cabo |

**Conclusão da amostra:** das 5 ocorrências fora do objeto, apenas 1 era contratação do item. É por isso que o pipeline trata esses casos como revisão por padrão e só os promove quando há sinais fortes, como linha de item com quantidade e valor. A amostra é pequena e serve como casos de teste, não como métrica de acurácia.

## Como funciona

```mermaid
flowchart LR
    A["API do PNCP"] --> B["Coleta e filtro de TI"]
    B --> C["Anexos: lista e download"]
    C --> D["Extração de texto"]
    D --> E["Chunking e embeddings"]
    E --> F[("ChromaDB")]
    F --> G["Busca semântica e por palavra-chave"]
    G --> H["Classificação determinística e esfera"]
    H --> I["Auditoria manual"]
```

| Etapa | Arquivo | O que faz |
|---|---|---|
| 1. Coleta | `01_coleta_pncp_pa.ipynb` | Coleta contratações do PNCP para o Pará e deduplica por `numeroControlePNCP` |
| 2. Filtro de TI | `filtro_ti.py`, `02_validar_filtro.ipynb` | Classificação determinística em 3 camadas para isolar contratações de TI, validada contra gabarito |
| 3. Anexos | `03a_baixar_anexos.ipynb`, `03b_baixar_anexos.ipynb` | Lista e baixa os documentos, com retomada, *circuit breaker* e escrita atômica (`.part` + `replace`) |
| 4. Texto | `04_extrair_texto.ipynb` | Detecta o formato real (pdf, docx, xlsx, zip, html) e extrai o texto, com `pymupdf` para PDF |
| 5. Indexação | `05_indexar.py`, `05_indexar.ipynb` | *Chunking* e embeddings com `intfloat/multilingual-e5-small`, gravados no ChromaDB |
| 6. Consulta | `06_responder.py`, `06_responder_ollama.ipynb` | Recupera trechos, classifica a contratação e a esfera, e exporta os resultados |
| 7. Auditoria | `analise.ipynb` | Confere esferas, itens fora do objeto e duplicidades, e gera os CSVs auditados: data/processed/resultados_pncp_pa.csv: saída completa do pipeline. data/processed/resultados_pncp_pa_auditado.csv: amostra de 25 registros com as 5 linhas fora do objeto revisadas manualmente no PNCP. Ambos alimentam o dashboard do Power BI.|

### Banco vetorial e busca semântica

Os documentos são quebrados em trechos (*chunking*) e cada trecho vira um vetor (*embedding*) guardado no **ChromaDB**, em disco, na pasta `data/chroma/` (coleção `editais_ti_pa`). A pergunta também vira um vetor, e o banco devolve os trechos mais próximos em significado, mesmo quando a palavra exata não aparece.

- **Modelo de embeddings:** `intfloat/multilingual-e5-small`, multilíngue (funciona bem em português) e leve o bastante para rodar em CPU. Usa os prefixos `passage: ` nos trechos e `query: ` nas perguntas, como o modelo pede.
- **Chunking:** trechos de cerca de 1.800 caracteres, com sobreposição de 250, cortados de preferência em fim de parágrafo ou de frase.
- **Similaridade:** distância de cosseno, com vetores normalizados.
- **Metadados por trecho:** órgão, objeto da contratação, valores estimado e homologado, modalidade, datas, município e número de controle do PNCP. Eles permitem filtrar e deduplicar por contratação.
- **Tamanho atual:** 776 documentos e 12.473 trechos.
- **Busca combinada:** a similaridade semântica é combinada com um filtro por palavra-chave, porque nomes de equipamentos (como "switch" ou "firewall") pedem correspondência exata.

### RAG e o papel do LLM

O projeto implementa as duas metades de um RAG: **recuperação** (busca semântica no ChromaDB, combinada com filtro por palavra-chave) e **geração** (um LLM local via Ollama, `qwen2.5:3b`, que usa os trechos recuperados). A geração é **opcional**, ativada por `usar_llm=True`. Por padrão, a classificação é determinística.

**Por que o LLM não é o padrão:** nos testes, o modelo de 3B omitiu fontes, trocou o nome de órgãos (escreveu "Transporte" no lugar de "Trânsito") e classificou o mesmo caso de formas diferentes entre execuções. Para uma tarefa em que cada rótulo precisa ser auditável, isso não serve. Por isso a decisão passou para regras explicáveis (regex no objeto e heurística por janela de texto), com o LLM apenas como apoio nos casos em que o termo só aparece no texto do edital.

Com um modelo maior (por exemplo, `qwen2.5:7b`), a camada de geração tende a ficar mais confiável, mas isso ainda não foi validado neste projeto.

## Classificação

Cada resultado recebe um rótulo de **tipo** e uma tag de **esfera**.

| Rótulo | Significado |
|---|---|
| `CONTRATA/ADQUIRE` | O órgão compra ou contrata o item |
| `SERVIÇO` | Contrata um serviço que usa ou sustenta o item |
| `REQUISITO TÉCNICO` | O termo é exigência de outro objeto (software, link) |
| `MENCIONA` | O termo só é citado |

- **Esfera:** `[ESTADUAL/PA]`, `[MUNICIPAL/PA]` e `[FEDERAL/NACIONAL]`. Órgãos federais são mantidos como referência de comparação (parâmetro `apenas_pa` para filtrar só o Pará).
- **Três camadas:** regex sobre o objeto da contratação, heurística por janela de texto no edital e termo de referência, e auditoria humana nos casos marcados para revisão.
- **Modo padrão determinístico (`usar_llm=False`):** o mesmo resultado a cada execução, com motivo explicável. O LLM local (Ollama, `qwen2.5:3b`) é opcional.

## Como executar

1. Crie e ative um ambiente virtual e instale as dependências:
   ```bash
   pip install -r requirements.txt
   ```
2. Gere os dados rodando os notebooks e scripts na ordem, de `01` a `05`. A pasta `data/raw/`, o banco `data/chroma/` e os textos extraídos não vão para o Git e são recriados nessas etapas.
3. Faça consultas pela linha de comando:
   ```bash
   python 06_responder.py
   ```
4. (Opcional) Para respostas assistidas por LLM local:
   ```bash
   ollama pull qwen2.5:3b
   ```
5. Revise e exporte a auditoria em `analise.ipynb`.

## Decisões e limitações

- **Só o início de cada documento é indexado.** `05_indexar.py` limita os caracteres lidos por documento (`MAX_CHARS_DOC`). Cláusulas e tabelas mais ao final podem não ser encontradas. Alterar esse limite, `TAMANHO` ou `SOBREPOSICAO` exige reindexar a coleção de propósito.
- **A auditoria é uma amostra pequena.** As 5 linhas revisadas manualmente funcionam como casos de teste. Os registros com o termo no objeto foram classificados por regra, sem revisão manual.
- **São heurísticas.** As regras são explicáveis e reprodutíveis, mas podem errar. Os casos duvidosos ficam marcados para confirmação no edital.
- **Escopo:** contratações de TI do Pará coletadas do PNCP.

## Próximos passos

- Ampliar o gabarito auditado e medir a concordância entre o pipeline e a auditoria humana.
- Auditar também uma amostra dos casos com o termo no objeto.
- Responder perguntas de valor e data diretamente nos dados tabulares.

<details>
<summary><b>Estrutura do repositório</b></summary>

```text
.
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
├── .env                         # ignorado no Git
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

**Padrões:** CSVs de saída em `utf-8-sig` (compatível com Excel e LibreOffice). Deduplicação por `numeroControlePNCP` nas etapas de contratação e indexação, e por `(objeto/contrato, termo)` na auditoria. `data/raw/`, `data/chroma/`, `data/processed/textos/`, `.env`, `__pycache__/` e `desktop.ini` ficam fora do Git.

</details>

## Autor

Jonatan Trindade

- GitHub: https://github.com/Jonatan-Trindade
- LinkedIn: https://linkedin.com/in/jonatan-trindade
- Kaggle: https://www.kaggle.com/trinmat
