"""Transformação: limpeza, padronização e conversão de tipos."""
from __future__ import annotations                                                  # recurso do Python para tipos mais flexíveis

import math                                                                         # math: funções matemáticas (isfinite)
import numbers                                                                      # numbers: reconhece inteiros do Python e do numpy
import re                                                                           # re: expressões regulares (padrões de texto)
import unicodedata                                                                  # unicodedata: remove acentos
from dataclasses import dataclass, field                                            # dataclass: cria classes só de dados com pouco código
from datetime import date, datetime, timezone                                       # date e datetime: datas; timezone: UTC

import pandas as pd                                                                 # pandas: tabelas de dados (DataFrame)

# As regras abaixo são as MESMAS do Java (ClienteImportacaoDTO, Regras e ClienteValidacaoService)
# e do front (uploadStore.js e utils/dominio.js), com os mesmos textos de mensagem.
COLUNAS = [                                                                         # as 11 colunas da planilha
    "codigo_cliente", "nome_cliente", "email", "consultor", "segmento", "nivel_cliente",  # (continuação)
    "faturamento_anual", "servicos_contratados", "data_contratacao", "cidade", "uf",  # (continuação)
]                                                                                   # fecha o bloco
OBRIGATORIAS = {                                                                    # coluna obrigatória -> mensagem do Java quando vem vazia
    "codigo_cliente": "O código do cliente é obrigatório",                          # @NotBlank
    "nome_cliente": "O nome do cliente é obrigatório",                              # @NotBlank
    "consultor": "O consultor é obrigatório",                                       # @NotBlank
    "segmento": "O segmento é obrigatório",                                         # @NotBlank
    "nivel_cliente": "O nível do cliente é obrigatório",                            # @NotBlank
    "faturamento_anual": "O faturamento anual é obrigatório",                       # @NotNull
    "servicos_contratados": "Informe pelo menos um serviço contratado",             # @NotEmpty
    "data_contratacao": "A data de contratação é obrigatória",                      # @NotNull
}                                                                                   # e-mail fica fora: o Java não o envia no POST /etl (veja tratar)
TAMANHOS_MAXIMOS = {                                                                # coluna -> (máximo de caracteres, mensagem do @Size do Java)
    "codigo_cliente": (20, "O código do cliente deve ter no máximo 20 caracteres"),  # (continuação)
    "nome_cliente": (150, "O nome do cliente deve ter no máximo 150 caracteres"),   # (continuação)
    "consultor": (120, "O consultor deve ter no máximo 120 caracteres"),            # (continuação)
    "cidade": (100, "A cidade deve ter no máximo 100 caracteres"),                  # (continuação)
}                                                                                   # fecha o bloco
PADRAO_CODIGO = re.compile(r"CTI\d{3,}", re.ASCII)                                  # "CTI" + 3 ou mais números (igual ao @Pattern do Java)
PADRAO_EMAIL = re.compile(r"[^\s@]+@[^\s@]+\.[^\s@]{2,}", re.ASCII)                 # Regras.EMAIL: sem espaço, com ponto no domínio e 2+ letras no fim
MENSAGEM_EMAIL = "O e-mail não é válido (ex.: contato@empresa.com.br)"              # Regras.MENSAGEM_EMAIL
UFS = {                                                                             # siglas aceitas (o mesmo @Pattern do Java)
    "AC", "AL", "AP", "AM", "BA", "CE", "DF", "ES", "GO", "MA", "MT", "MS", "MG", "PA",  # (continuação)
    "PB", "PR", "PE", "PI", "RJ", "RN", "RS", "RO", "RR", "SC", "SP", "SE", "TO",   # (continuação)
}                                                                                   # fecha o bloco
SEGMENTOS_VALIDOS = ("Indústria", "Comércio", "Serviços", "Saúde", "Educação", "Tecnologia")  # nomes oficiais

# Mesmo dicionário do Java (ClienteValidacaoService.SEGMENTOS). Chave = texto sem acento, em maiúsculas e sem pontos.
SEGMENTOS = {                                                                       # dicionário: chave -> nome oficial do segmento
    "IND": "Indústria", "INDUSTRIA": "Indústria",                                   # Indústria
    "COM": "Comércio", "COMERCIO": "Comércio",                                      # Comércio
    "SERVICO": "Serviços", "SERVICOS": "Serviços",                                  # Serviços
    "SAUDE": "Saúde",                                                               # Saúde
    "EDUCACAO": "Educação",                                                         # Educação
    "TECNOLOGIA": "Tecnologia",                                                     # Tecnologia
}                                                                                   # fecha o bloco
NIVEIS = {"A", "B", "C"}                                                            # níveis aceitos


def _chave_segmento(texto: str) -> str:                                             # _chave_segmento: igual ao Java (semAcento + toUpperCase + sem ".")
    sem_acento = "".join(c for c in unicodedata.normalize("NFD", str(texto)) if not unicodedata.combining(c))  # separa cada letra do seu acento e descarta o acento
    return sem_acento.upper().replace(".", "")                                      # "Ind." vira "IND"


def _vazio(v) -> bool:                                                              # _vazio: true se o valor é nulo ou NaN
    if v is None:                                                                   # None é vazio
        return True                                                                 # então devolve true
    try:                                                                            # tenta perguntar ao pandas
        return bool(pd.isna(v))                                                     # isna detecta NaN e None
    except (TypeError, ValueError):                                                 # se não souber (ex.: lista), não é vazio
        return False                                                                # devolve false


def limpar_texto(v) -> str | None:                                                  # limpar_texto: apaga espaços sobrando
    """Remove espaços das pontas e duplicados; vazio vira None."""
    if _vazio(v):                                                                   # vazio
        return None                                                                 # devolve None
    t = re.sub(r"\s+", " ", str(v)).strip()                                         # troca vários espaços por um e corta as pontas
    return t or None                                                                # texto vazio vira None


def _aplicar(serie: pd.Series, funcao) -> pd.Series:                                # _aplicar: aplica uma função a cada item da coluna
    """Como Series.map, mas sempre devolve dtype object e mantém None (o pandas 3 trocaria por NaN)."""
    return pd.Series([funcao(v) for v in serie], index=serie.index, dtype=object)   # cria a nova coluna mantendo None


def _em_branco(v) -> bool:                                                          # _em_branco: vazio, NaN ou texto só com espaços (como o front)
    return _vazio(v) or (isinstance(v, str) and not v.strip())                      # "" e "   " contam como vazio


def padronizar_segmento(texto: str | None) -> tuple[str | None, bool]:              # padronizar_segmento: devolve (nome oficial, foi reconhecido?)
    """Devolve (segmento padronizado, reconhecido?). Desconhecido segue como veio, igual ao Java."""
    if texto is None:                                                               # sem texto
        return None, False                                                          # devolve (None, falso)
    chave = _chave_segmento(texto)                                                  # chave simplificada
    if chave in SEGMENTOS:                                                          # está no dicionário?
        return SEGMENTOS[chave], True                                               # sim: nome oficial e reconhecido
    return texto, False                                                             # não: fica como veio e a linha é recusada


def padronizar_servicos(texto) -> list[str]:                                        # padronizar_servicos: texto "A; B" (ou lista) vira lista, sem renomear
    """Separa por ";" e limpa os espaços. O nome fica exatamente como o Java gravou (sem "nome oficial" nem Título)."""
    if _vazio(texto):                                                               # sem texto
        return []                                                                   # lista vazia
    partes = texto if isinstance(texto, list) else str(texto).split(";")            # lista já pronta ou texto separado por ;
    vistos: list[str] = []                                                          # lista de serviços já vistos (sem repetir)
    for parte in partes:                                                            # para cada pedaço
        parte = limpar_texto(parte)                                                 # limpa o pedaço
        if not parte:                                                               # vazio: pula
            continue                                                                # continue = vai para o próximo pedaço
        nome = parte                                                                # mantém o nome do Java: renomear criaria um serviço que não existe na tabela servicos
        if nome not in vistos:                                                      # se ainda não está na lista
            vistos.append(nome)                                                     # acrescenta
    return vistos                                                                   # devolve a lista


def parse_numero(v) -> float | None:                                                # parse_numero: texto vira número (aceita R$ e vírgula)
    """Aceita 1850000, '1850000.50', '1.850.000,50' e 'R$ 1.850.000,50'. Inválido -> None."""
    if _vazio(v):                                                                   # vazio
        return None                                                                 # devolve None
    if isinstance(v, (int, float)):                                                 # já é número?
        return float(v) if math.isfinite(float(v)) else None                        # devolve como float (se for finito)
    t = re.sub(r"\s", "", str(v).replace("R$", "").replace(" ", ""))                # tira "R$" e espaços
    if not re.fullmatch(r"-?[0-9.,]+", t or ""):                                    # se sobrou letra, não é número
        return None                                                                 # devolve None
    if "." in t and "," in t:                                                       # tem ponto e vírgula juntos?
        t = t.replace(".", "").replace(",", ".") if t.rfind(",") > t.rfind(".") else t.replace(",", "")  # o último símbolo é o decimal
    elif "," in t:                                                                  # só vírgula
        t = t.replace(",", "") if t.count(",") > 1 else t.replace(",", ".")         # várias vírgulas = milhar; uma = decimal
    elif "." in t and re.fullmatch(r"-?\d{1,3}(\.\d{3})+", t):                      # só ponto no formato de milhar (1.850.000)
        t = t.replace(".", "")                                                      # tira os pontos
    try:                                                                            # tenta converter
        return float(t)                                                             # devolve o número
    except ValueError:                                                              # não deu
        return None                                                                 # devolve None


def parse_data(v) -> date | None:                                                   # parse_data: texto vira data (aaaa-mm-dd ou dd/mm/aaaa)
    if _vazio(v):                                                                   # vazio
        return None                                                                 # devolve None
    if isinstance(v, (datetime, pd.Timestamp)):                                     # já é data do pandas/Excel?
        return v.date()                                                             # devolve só a data
    if isinstance(v, date):                                                         # já é date?
        return v                                                                    # devolve igual
    t = str(v).strip()                                                              # trata como texto
    m = re.match(r"^(\d{4})-(\d{2})-(\d{2})(?:[T ].*)?$", t)                        # procura o formato aaaa-mm-dd
    try:                                                                            # tenta converter
        if m:                                                                       # achou o formato ISO
            return date(int(m.group(1)), int(m.group(2)), int(m.group(3)))          # monta a data
        return datetime.strptime(t, "%d/%m/%Y").date()                              # senão tenta dd/mm/aaaa
    except ValueError:                                                              # data inexistente
        return None                                                                 # devolve None


@dataclass                                                                          # dataclass: classe só para carregar o resultado
class ResultadoTransformacao:                                                       # resultado do tratamento
    tratado: pd.DataFrame                                                           # clientes tratados (tabela)
    rejeitadas: pd.DataFrame                                                        # linhas recusadas (tabela)
    padronizacoes: dict[str, int] = field(default_factory=dict)                     # quantas padronizações foram feitas
    segmentos_originais: list[dict] = field(default_factory=list)                   # segmentos que foram corrigidos
    avisos: list[str] = field(default_factory=list)                                 # avisos de qualidade
    inconsistencias: list[dict] = field(default_factory=list)                       # um item por problema, no formato do Java (InconsistenciaDTO)


def _numero_linha(v):                                                               # _numero_linha: 5.0 ou numpy.int64(5) (vindos do pandas) viram 5
    if isinstance(v, numbers.Integral) or (isinstance(v, float) and v.is_integer()):  # número inteiro?
        return int(v)                                                               # vira int do Python (serializa em JSON)
    return v                                                                        # outros valores ficam iguais


def tratar(bruto: pd.DataFrame, exigir_email: bool = False) -> ResultadoTransformacao:  # tratar: função principal da limpeza
    """Recebe as linhas como texto e devolve o DataFrame tratado + as linhas recusadas.

    E-mail: o Java não envia a coluna email no POST /etl, então ela só é validada quando vem nas
    linhas (planilha, Swagger) ou quando exigir_email=True (POST /testar).
    """
    df = bruto.copy().reset_index(drop=True)                                        # cópia da tabela com índice 0,1,2...
    df.columns = [re.sub(r"(?<!^)(?=[A-Z])", "_", str(c)).lower() for c in df.columns]  # codigoCliente (JSON da aula 10) vira codigo_cliente
    validar_email = exigir_email or "email" in df.columns                           # e-mail é conferido se veio ou se foi exigido
    for c in COLUNAS:                                                               # para cada coluna esperada
        if c not in df.columns:                                                     # se não veio na tabela
            df[c] = None                                                            # cria vazia
    if "linha" not in df.columns:                                                   # se não há número da linha
        df["linha"] = df.index + 2  # cabeçalho é a linha 1 da planilha
    df["linha"] = [i + 2 if _vazio(v) else _numero_linha(v) for i, v in zip(df.index, df["linha"])]  # linha faltando em algum item: usa a posição
    df = df[["linha"] + COLUNAS].astype(object)                                     # deixa só as colunas que usamos

    # ---- limpeza (str.strip) ----
    brutos = {c: df[c].copy() for c in COLUNAS}                                     # guarda os valores originais (para contar mudanças)
    for c in COLUNAS:                                                               # para cada coluna
        if c not in ("faturamento_anual", "data_contratacao", "servicos_contratados"):  # menos faturamento, data e serviços (tratados depois)
            df[c] = _aplicar(df[c], limpar_texto)                                   # limpa os espaços

    # ---- padronização ----
    df["segmento_original"] = df["segmento"]                                        # guarda o segmento original
    padrao = [padronizar_segmento(v) for v in df["segmento"]]                       # padroniza cada segmento
    df["segmento"] = pd.Series([p[0] for p in padrao], index=df.index, dtype=object)  # coluna segmento com o nome oficial

    df["codigo_cliente"] = _aplicar(df["codigo_cliente"], lambda x: x.upper() if x else x)  # código em maiúsculas
    df["email"] = _aplicar(df["email"], lambda x: x.lower() if x else x)            # e-mail em minúsculas (como o Java)
    # consultor: só os espaços (acima). Sem capitalizar: o nome fica igual ao da tabela consultores, gravado pelo Java.
    df["nivel_cliente"] = _aplicar(df["nivel_cliente"], lambda x: x.upper() if x else x)  # nível em maiúsculas
    df["uf"] = _aplicar(df["uf"], lambda x: x.upper() if x else x)                  # UF em maiúsculas (inválida é recusada abaixo)
    df["servicos"] = _aplicar(df["servicos_contratados"], padronizar_servicos)      # serviços viram lista

    # ---- conversão de tipos ----
    df["faturamento_anual"] = _aplicar(df["faturamento_anual"], parse_numero)       # faturamento vira número
    df["data_contratacao"] = _aplicar(df["data_contratacao"], parse_data)           # data vira data

    # ---- validação: as mesmas regras do Java (o backend já validou; aqui também vale para quem chama direto) ----
    # "Hoje" no fuso mais adiantado entre o do servidor e UTC: uma data que o Java aceitou nunca fica "no futuro" aqui.
    hoje = max(date.today(), datetime.now(timezone.utc).date())                     # data de hoje para a regra de data futura
    motivos: list[list[tuple[str, str]]] = [[] for _ in range(len(df))]             # (coluna, mensagem) de cada problema de cada linha
    for i, row in df.iterrows():                                                    # para cada linha
        erro = motivos[i].append                                                    # erro((coluna, mensagem)) anota um problema desta linha
        for c, mensagem in OBRIGATORIAS.items():                                    # para cada coluna obrigatória
            if c == "servicos_contratados":                                         # serviços: lista vazia conta como vazio
                vazio = not row["servicos"]                                         # (continuação)
            elif c in ("faturamento_anual", "data_contratacao"):                    # número e data: vazio só se não veio nada
                vazio = _em_branco(brutos[c][i])                                    # o que veio e não converteu é tratado abaixo
            else:                                                                   # textos
                vazio = _vazio(row[c])                                              # (continuação)
            if vazio:                                                               # se está vazio
                erro((c, mensagem))                                                 # anota o motivo
        if validar_email and _vazio(row["email"]):                                  # e-mail exigido e vazio?
            erro(("email", "O e-mail é obrigatório"))                               # anota o motivo
        for c, (maximo, mensagem) in TAMANHOS_MAXIMOS.items():                      # tamanhos máximos (@Size)
            if isinstance(row[c], str) and len(row[c]) > maximo:                    # passou do limite?
                erro((c, mensagem))                                                 # anota o motivo
        if row["codigo_cliente"] and not PADRAO_CODIGO.fullmatch(row["codigo_cliente"]):  # código fora do padrão CTI + números?
            erro(("codigo_cliente", "O código do cliente deve seguir o padrão CTI001"))  # anota o motivo
        if validar_email and row["email"] and not PADRAO_EMAIL.fullmatch(row["email"]):  # e-mail fora do padrão?
            erro(("email", MENSAGEM_EMAIL))                                         # anota o motivo
        if row["segmento"] and row["segmento"] not in SEGMENTOS_VALIDOS:            # segmento desconhecido?
            erro(("segmento", "O segmento deve ser Indústria, Comércio, Serviços, Saúde, Educação ou Tecnologia"))  # anota o motivo
        if row["nivel_cliente"] and row["nivel_cliente"] not in NIVEIS:             # nível fora de A, B, C?
            erro(("nivel_cliente", "O nível deve ser A, B ou C"))                   # anota o motivo
        fat, fat_bruto = row["faturamento_anual"], brutos["faturamento_anual"][i]    # faturamento convertido e como veio
        if _vazio(fat) and not _em_branco(fat_bruto):                               # veio algo que não é número?
            erro(("faturamento_anual", f'Faturamento "{fat_bruto}" não é um número.'))  # mesma mensagem do front
        elif not _vazio(fat) and fat <= 0:                                          # faturamento zero ou negativo?
            erro(("faturamento_anual", "O faturamento anual deve ser maior que zero"))  # anota o motivo
        data, data_bruta = row["data_contratacao"], brutos["data_contratacao"][i]    # data convertida e como veio
        if data is None and not _em_branco(data_bruta):                             # data que não existe (31/02) ou formato errado?
            erro(("data_contratacao", f'Data "{data_bruta}" inválida. Use DD/MM/AAAA.'))  # mesma mensagem do front
        elif data is not None and data > hoje:                                      # data no futuro?
            erro(("data_contratacao", "A data de contratação não pode estar no futuro"))  # anota o motivo
        if row["uf"] and row["uf"] not in UFS:                                      # UF que não existe? (vazia é permitida)
            erro(("uf", "A UF deve ser a sigla de um estado brasileiro (ex.: SP)"))  # anota o motivo

    # ---- regras do lote: o mesmo código ou e-mail não pode aparecer em duas linhas (igual ao Java) ----
    repetidas = [("codigo_cliente", "O código")] + ([("email", "O e-mail")] if validar_email else [])  # colunas conferidas
    for coluna, rotulo in repetidas:                                                # para cada coluna conferida
        vistos: dict[str, int] = {}                                                 # valor (minúsculo) -> posição onde apareceu primeiro
        for i, valor in zip(df.index, df[coluna]):                                  # para cada linha
            if not valor:                                                           # vazio não conta
                continue                                                            # vai para a próxima
            primeira = vistos.setdefault(valor.lower(), i)                          # guarda a primeira vez
            if primeira != i:                                                       # já tinha aparecido antes?
                linha = _numero_linha(df.at[primeira, "linha"])                     # número da linha da primeira vez
                motivos[i].append((coluna, f"{rotulo} {valor} já aparece na linha {linha}"))  # anota o motivo

    recusada = pd.Series([bool(m) for m in motivos], index=df.index)                # linhas recusadas = as que têm algum motivo
    rejeitadas = df.loc[recusada, ["linha", "codigo_cliente", "nome_cliente"]].copy()  # tabela das recusadas
    rejeitadas["motivo"] = [" | ".join(f"{c}: {m}" for c, m in motivos[i]) for i in df.index[recusada]]  # coluna com os motivos
    inconsistencias = sorted(                                                       # lista no formato do Java, ordenada por linha e coluna
        ({"linha": _numero_linha(df.at[i, "linha"]), "codigoCliente": df.at[i, "codigo_cliente"], "campo": c, "erro": m}  # um item por problema
         for i in df.index for c, m in motivos[i]),                                 # (continuação)
        key=lambda x: (str(x["linha"]).zfill(10), x["campo"]),                      # mesma ordem do Java (linha, depois campo)
    )                                                                               # fecha a lista

    # ---- quantos valores mudaram na padronização (para o relatório de qualidade) ----
    def mudou(coluna: str, original: pd.Series) -> int:                             # mudou: conta quantos valores foram alterados
        pares = zip(original, df[coluna])                                           # compara o original com o tratado
        return sum(1 for a, b in pares if not _vazio(a) and str(a) != ("" if _vazio(b) else str(b)))  # soma as diferenças

    padronizacoes = {                                                               # relatório de qualidade
        "segmento": mudou("segmento", brutos["segmento"]),                          # segmentos corrigidos
        "consultor": mudou("consultor", brutos["consultor"]),                       # consultores corrigidos
        "nivel_cliente": mudou("nivel_cliente", brutos["nivel_cliente"]),           # níveis corrigidos
    }                                                                               # fim do relatório
    contagem = (                                                                    # conta ocorrências de cada segmento original
        df[~recusada][["segmento_original", "segmento"]].dropna().value_counts().reset_index(name="ocorrencias")  # (continuação)
    )                                                                               # (continuação)
    segmentos_originais = [                                                         # lista dos segmentos corrigidos
        {"original": str(r.segmento_original), "padronizado": str(r.segmento), "ocorrencias": int(r.ocorrencias)}  # original, padronizado e quantas vezes
        for r in contagem.sort_values(["segmento", "ocorrencias"], ascending=[True, False]).itertuples()  # ordenado por segmento
    ]                                                                               # fim da lista

    avisos: list[str] = []                                                          # lista de avisos
    if recusada.any():                                                              # alguma linha recusada?
        avisos.append(f"{int(recusada.sum())} linha(s) recusada(s) na limpeza do Python.")  # avisa quantas

    tratado = df[~recusada].copy()                                                  # tratado = só as linhas boas
    tratado["faturamento_anual"] = tratado["faturamento_anual"].astype(float)       # faturamento como número decimal
    tratado["qtd_servicos"] = tratado["servicos"].map(len)                          # quantidade de serviços por cliente
    tratado["data_contratacao"] = pd.to_datetime(pd.Series(list(tratado["data_contratacao"]), index=tratado.index, dtype=object))  # data como data/hora do pandas
    tratado["mes"] = tratado["data_contratacao"].dt.strftime("%Y-%m")               # mês no formato aaaa-mm
    tratado = tratado.reset_index(drop=True)[[                                      # organiza as colunas na ordem final
        "linha", "codigo_cliente", "nome_cliente", "consultor", "segmento", "segmento_original", "nivel_cliente",  # (continuação)
        "faturamento_anual", "servicos", "qtd_servicos", "data_contratacao", "mes", "cidade", "uf",  # (continuação)
    ]]                                                                              # fecha o bloco
    return ResultadoTransformacao(tratado, rejeitadas.reset_index(drop=True), padronizacoes, segmentos_originais, avisos, inconsistencias)  # devolve o resultado completo
