import math
import re
import time
from pathlib import Path

import pandas as pd

# --- Caminhos e configurações ---
INDICE = Path("data/processed/textos_indice.csv")
CONTRATACOES = Path("data/processed/contratacoes_ti_pa_v2.csv")
CHROMA_DIR = "data/chroma"
COLECAO = "editais_ti_pa"
MODELO = "intfloat/multilingual-e5-small"

TAMANHO = 1800        # caracteres por trecho
SOBREPOSICAO = 250    # sobreposição entre trechos
# Limite de caracteres lidos por documento (só o começo é indexado).
# ATENÇÃO: confira qual valor foi usado quando o banco foi criado
# antes de reindexar, senão os documentos serão refeitos com outro tamanho.
MAX_CHARS_DOC = 12000
MINIMO = 100          # descarta trechos menores que isso
LOTE_EMBEDDING = 64
LOTE_CHROMA = 256

COLUNAS_META = [
    "orgaoEntidade.razaoSocial",
    "objetoCompra",
    "valorTotalEstimado",
    "valorTotalHomologado",
    "modalidadeNome",
    "dataPublicacaoPncp",
    "dataAberturaProposta",
    "unidadeOrgao.municipioNome",
    "unidadeOrgao.ufSigla",
    "linkSistemaOrigem",
]

_modelo = None


def embed(textos, prefixo):
    """Modelos E5 pedem 'passage: ' nos trechos e 'query: ' nas perguntas."""
    global _modelo
    if _modelo is None:
        from sentence_transformers import SentenceTransformer

        _modelo = SentenceTransformer(MODELO)
    return _modelo.encode(
        [prefixo + t for t in textos],
        batch_size=LOTE_EMBEDDING,
        normalize_embeddings=True,
        show_progress_bar=False,
    ).tolist()


def dividir(texto, tamanho=TAMANHO, sobre=SOBREPOSICAO):
    """Chunking: quebra o texto em trechos, preferindo cortar em parágrafo ou ponto final."""
    texto = re.sub(r"[ \t]+", " ", texto)
    texto = re.sub(r"\n{3,}", "\n\n", texto).strip()
    trechos, i = [], 0
    while i < len(texto):
        fim = min(i + tamanho, len(texto))
        if fim < len(texto):
            corte = max(texto.rfind("\n\n", i, fim), texto.rfind(". ", i, fim))
            if corte > i + tamanho // 2:
                fim = corte + 1
        trecho = texto[i:fim].strip()
        if len(trecho) >= MINIMO:
            trechos.append(trecho)
        if fim >= len(texto):
            break
        i = max(fim - sobre, i + 1)
    return trechos


def ler(caminho):
    t = Path(caminho).read_text(encoding="utf-8")
    return t[:MAX_CHARS_DOC] if MAX_CHARS_DOC else t


def carregar(tipos=None):
    idx = pd.read_csv(INDICE)
    idx = idx[(idx.n_chars > 0) & idx.arquivo_txt.notna()].copy()
    if tipos:
        idx = idx[idx.tipoDocumentoNome.isin(tipos)]
    cont = pd.read_csv(CONTRATACOES)
    cont = cont[cont["numeroControlePNCP"].notna()].drop_duplicates("numeroControlePNCP")
    cols = [c for c in COLUNAS_META if c in cont.columns]
    cont = cont.set_index("numeroControlePNCP")[cols]
    return idx, cont, cols


def metadados(row, cont, cols):
    meta = {
        "numeroControlePNCP": row.numeroControlePNCP,
        "tipoDocumento": str(row.tipoDocumentoNome),
        "titulo": str(row.titulo),
        "origem": str(row.origem),
        "arquivo": str(row.arquivo_txt),
    }
    if row.numeroControlePNCP in cont.index:
        for c in cols:
            v = cont.at[row.numeroControlePNCP, c]
            if pd.isna(v):
                continue
            meta[c.replace(".", "_")] = (
                float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else str(v)
            )
    return meta


def contar_trechos(tipos=None):
    idx, cont, cols = carregar(tipos)
    n_trechos, n_chars = 0, 0
    for p in idx.arquivo_txt:
        t = ler(p)
        n_chars += len(t)
        n_trechos += len(dividir(t))
    print(f"{len(idx)} documentos com texto, {n_chars / 1e6:.1f} milhões de caracteres")
    print(f"{n_trechos} trechos de ~{TAMANHO} caracteres")
    print(f"Metadados encontrados: {cols}")
    print(f"Estimativa grosseira de embedding: {math.ceil(n_trechos / 30 / 60)} min a 30 trechos/s (varia com a máquina)")
    return n_trechos


def indexar(limite_docs=None, tipos=None):
    """Gera os vetores e grava no ChromaDB. Pula documentos já indexados com a mesma contagem de trechos."""
    import chromadb

    idx, cont, cols = carregar(tipos)
    if limite_docs:
        idx = idx.head(limite_docs)
    colecao = chromadb.PersistentClient(path=CHROMA_DIR).get_or_create_collection(
        COLECAO, metadata={"hnsw:space": "cosine"}
    )
    novos, inicio, n_novos_trechos = 0, time.time(), 0
    for i, row in enumerate(idx.itertuples(), 1):
        arq = str(row.arquivo_txt)
        caminho = Path(arq)
        if not caminho.exists():
            continue
        trechos = dividir(ler(caminho))
        ids = [f"{caminho.stem}|{k}" for k in range(len(trechos))]
        existentes = colecao.get(where={"arquivo": arq}, include=[])["ids"]
        if len(existentes) == len(trechos):
            continue
        if existentes:
            colecao.delete(ids=existentes)
        vetores = embed(trechos, "passage: ")
        meta = metadados(row, cont, cols)
        for ini in range(0, len(trechos), LOTE_CHROMA):
            fim = ini + LOTE_CHROMA
            colecao.add(
                ids=ids[ini:fim],
                documents=trechos[ini:fim],
                embeddings=vetores[ini:fim],
                metadatas=[{**meta, "trecho": k} for k in range(ini, min(fim, len(trechos)))],
            )
        novos += 1
        n_novos_trechos += len(trechos)
        if novos % 25 == 0:
            seg = max(time.time() - inicio, 1e-6)
            print(f"{i}/{len(idx)} documentos | {colecao.count()} trechos no banco | {n_novos_trechos / seg:.1f} trechos/s")
    seg = max(time.time() - inicio, 1e-6)
    print(f"{novos} documentos novos indexados em {seg / 60:.1f} min | {colecao.count()} trechos no banco")
    if novos:
        print(f"Velocidade média: {n_novos_trechos / seg:.1f} trechos/s")


def buscar(pergunta, n=5, onde=None):
    import chromadb

    colecao = chromadb.PersistentClient(path=CHROMA_DIR).get_collection(COLECAO)
    r = colecao.query(query_embeddings=embed([pergunta], "query: "), n_results=n, where=onde)
    for doc, meta, dist in zip(r["documents"][0], r["metadatas"][0], r["distances"][0]):
        print(f"[{1 - dist:.2f}] {meta.get('orgaoEntidade_razaoSocial', '?')} | {meta['numeroControlePNCP']}")
        print(f"      {meta['tipoDocumento']}: {meta['titulo'][:70]} | valor estimado: {meta.get('valorTotalEstimado', '?')}")
        print(f"      {doc[:300].replace(chr(10), ' ')}\n")


if __name__ == "__main__":
    # Deixe tudo comentado para não indexar sem querer.
    # contar_trechos(tipos={"Edital"})
    # indexar(limite_docs=20, tipos={"Edital"})
    # buscar("Quais órgãos compraram firewall?")
    pass
