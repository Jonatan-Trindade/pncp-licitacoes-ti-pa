import re
import unicodedata


def normalizar(texto) -> str:
    t = unicodedata.normalize("NFKD", str(texto)).encode("ascii", "ignore").decode()
    return re.sub(r"\s+", " ", t.lower()).strip()


# Linhas marcadas com [NOVO] foram alteradas em relação à sua versão.
# Lines marked [NOVO] were changed from your version.
FORTES = re.compile(
    r"""
    \bsoftwares?\b|licenciamento\ de\ software|
    licencas?\ de\ uso(?!\ e\ ocupacao)|licencas?\ (?:de\ )?(?:software|microsoft|windows|office|antivirus)|\bmicrosoft\b|office\ 365|
    tecnologia\ da\ informacao|\btics?\b|\bti\b|business\ intelligence|power\ bi|
    computador(?:es)?\b|notebooks?|desktops?|estacoes?\ de\ trabalho|workstations?|tablets?|
    servidor(?:es)?\ (?:de\ (?:rede|dados|arquivos?|aplicacao|aplicacoes)|fisicos?|virtuais?|rack)|
    nuvem|\bcloud\b|backup|firewall|\bswitch(?:es)?\b|roteador(?:es)?|access\ point|antivirus|
    cabeamento\ (?:estruturado|de\ rede|utp|optico|logico)|par\ trancado|\butp\b|fibra\ optica|rede\ logica|data\ ?center|\bstorage\b|virtualizacao|banco\ de\ dados|
    desenvolvimento\ de\ sistemas?|sistemas?\ de\ informacao|seguranca\ da\ informacao|ciberseguranca|
    no[- ]?breaks?|\bpabx\b|\bvoip\b|link\ de\ (?:dados|internet|acesso)|link\ dedicado|
    \btoners?\b|cartuchos?\ (?:de\ |para\ )?(?:toner|tinta|impressoras?|impressao)|impressoras?
    """,
    re.VERBOSE,
)
# [NOVO] licencas (microsoft/software/...), business intelligence, power bi, computador\b,
#        cabeamento utp/optico, fibra optica, link de acesso, link dedicado

_AMB = {
    "informatica": (r"informatica", None, r"curso|aulas?|oficina|capacitacao|professor|instrutor"),
    "impressao": (
        r"impressao|impressoes",
        r"outsourcing|locacao|multifuncion|solucao de impressao|gerenciamento|bilhetagem",
        r"grafic|banner|cartilha|folder|livro|revista|impressos?|material grafico",
    ),
    "internet": (
        r"internet",
        r"link|acesso|banda|conectividade|provedor|dedicad|fibra|wi-?fi|provimento|"
        r"fornecimento de internet|contratacao de internet|servicos? de internet",
        r"publicidade|propaganda|divulgacao|marketing|redes? sociais?|anuncio",
    ),
    "telefonia": (r"telefonia", r"voip|pabx|central telefonica|\bip\b", None),
    "suporte tecnico": (
        r"suporte tecnico",
        r"software|sistema|informatica|computador|\brede\b|usuario|help ?desk|service ?desk|\bti\b|\btic\b",
        r"ar condicionado|elevador|veiculo|medic|hospitalar|odontolog",
    ),
}
AMBIGUOS = {
    nome: tuple(re.compile(p) if p else None for p in padroes) for nome, padroes in _AMB.items()
}


def classificar(texto):
    t = normalizar(texto)
    m = FORTES.search(t)
    if m:
        return True, f"forte:{m.group(0)}"
    for nome, (termo, ctx, excl) in AMBIGUOS.items():
        if termo.search(t):
            if excl and excl.search(t):
                continue
            if ctx is None or ctx.search(t):
                return True, f"ctx:{nome}"
    return False, None


if __name__ == "__main__":
    casos = {
        "Aquisição de computadores e notebooks": True,
        "Contratação de licenças de uso de software": True,
        "Serviço de outsourcing de impressão com locação de equipamentos": True,
        "Serviços gráficos: impressão de cartilhas e banners": False,
        "Curso de informática básica para servidores": False,
        "Material de informática (cabos, teclados)": True,
        "Link de internet dedicado de 1 Gbps": True,
        "Fornecimento de internet para a escola": True,
        "Suporte técnico de ar condicionado": False,
        "Suporte técnico a usuários e sistemas": True,
        "Capacitação de servidores de saúde": False,
        "Licença ambiental para obra": False,
        "Telefonia móvel (linhas celulares)": False,
        "Central telefônica PABX": True,
        "Aquisição de toner para impressoras": True,
        "Aquisição de toner": True,
        "Cartucho de tinta para impressora": True,
        "Cartucho de gás para maçarico": False,
        "Publicidade na internet e redes sociais": False,
        "Aquisição de no break 1500VA": True,
        # [NOVO] casos vindos dos seus dados / cases from your data
        "COMPRA CENTRAL - LICENÇAS MICROSOFT": True,
        "Solução de Business Intelligence, incluindo as licenças": True,
        "Cabeamento par trançado UTP e fibra óptica": True,
        "Serviços de telecomunicações: link de acesso": True,
        "Aquisição de aparelho de tomografia computadorizada": False,
        "Licença de uso e ocupação do solo para obra": False,
    }
    erros = [(t, esp) for t, esp in casos.items() if classificar(t)[0] != esp]
    for t, esp in erros:
        print(f"ERRO: esperado {esp}: {t!r} -> {classificar(t)}")
    print(f"{len(casos) - len(erros)}/{len(casos)} testes ok")
