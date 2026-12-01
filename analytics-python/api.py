# ============================================================================
# api.py — a "porta de entrada" do Python: transforma o ETL em uma API (FastAPI).
# O Spring chama POST /etl enviando o JSON do lote; o Python limpa, calcula e GRAVA no Azure.
# Como ligar:  uvicorn api:app --port 8000        (documentação automática em http://localhost:8000/docs)
# ============================================================================
import logging                                                                      # logging: escreve mensagens no terminal
import os                                                                           # os: lê variáveis de ambiente (ETL_API_KEY)
from typing import Annotated, Any                                                   # Annotated: junta tipo + exemplos; Any: "qualquer tipo"

from fastapi import Body, FastAPI, Header, HTTPException                            # FastAPI: cria a API; Body: exemplos do corpo; Header: lê cabeçalhos; HTTPException: devolve erro HTTP
import pandas as pd                                                                 # pandas: tabelas de dados
from pydantic import BaseModel, Field                                               # BaseModel: descreve o JSON que o Spring envia; Field: descrição de cada campo

import config  # noqa: F401 - carrega o .env (senha do banco, ETL_API_KEY)
from analise import calcular                                                        # calcular: indicadores e frases (analise.py)
from limpeza import tratar                                                          # tratar: limpeza e validação (limpeza.py)
from main import processar_lote                                                     # trata, calcula e grava no Azure

logging.basicConfig(level=logging.INFO)                                             # mostra as mensagens INFO no terminal
log = logging.getLogger("analytics")                                                # logger desta API

REGRAS = """
Cada linha passa pelas **mesmas regras do back-end Java** (`ClienteImportacaoDTO` e `ClienteValidacaoService`),
com os mesmos textos de mensagem:

| Coluna | Regra |
|---|---|
| `codigo_cliente` | obrigatório, padrão `CTI` + 3 ou mais números (`CTI001`), até 20 caracteres, sem repetir no lote |
| `nome_cliente` | obrigatório, até 150 caracteres |
| `email` | obrigatório no `/testar`; formato `algo@dominio.ext` (sem espaço, com ponto no domínio), sem repetir no lote |
| `consultor` | obrigatório, até 120 caracteres (o nome não é alterado) |
| `segmento` | obrigatório: Indústria, Comércio, Serviços, Saúde, Educação ou Tecnologia (aceita `IND.`, `Comercio`, `SERVIÇOS`...) |
| `nivel_cliente` | obrigatório: A, B ou C |
| `faturamento_anual` | obrigatório, número maior que zero |
| `servicos_contratados` | pelo menos um serviço (texto separado por `;` ou lista) |
| `data_contratacao` | obrigatória, `AAAA-MM-DD` ou `DD/MM/AAAA`, data que existe e não está no futuro |
| `cidade` | opcional, até 100 caracteres |
| `uf` | opcional; se vier, precisa ser a sigla de um estado (`SP`). UF inexistente **recusa a linha** |
"""

app = FastAPI(                                                                      # app: a aplicação web
    title="DataInsights — ETL em Python",                                           # título no /docs
    description="Limpa, valida e calcula as estatísticas das planilhas de clientes.\n" + REGRAS,  # texto no topo do /docs
)                                                                                   # fecha o bloco
_engine = None                                                                      # conexão com o Azure (criada na primeira vez que for usada)

# ---- exemplos que aparecem no /docs (menu "Examples" do corpo) ----
_LINHA_OK = {                                                                       # uma linha que passa em todas as regras
    "linha": 2, "codigo_cliente": "CTI001", "nome_cliente": "Metalúrgica Horizonte",  # (continuação)
    "email": "contato@metalurgicahorizonte.com.br", "consultor": "Ana Souza", "segmento": "IND.",  # (continuação)
    "nivel_cliente": "A", "faturamento_anual": 1850000, "servicos_contratados": "Internet Dedicada;Firewall",  # (continuação)
    "data_contratacao": "2025-01-15", "cidade": "Campinas", "uf": "SP",            # (continuação)
}                                                                                   # fecha o bloco
_LINHA_OK_2 = {                                                                     # outra linha válida
    "linha": 3, "codigo_cliente": "CTI002", "nome_cliente": "Mercado Central",      # (continuação)
    "email": "contato@mercadocentral.com.br", "consultor": "Carlos Lima", "segmento": "Comercio",  # (continuação)
    "nivel_cliente": "B", "faturamento_anual": 420000, "servicos_contratados": "Backup;Firewall",  # (continuação)
    "data_contratacao": "30/01/2025", "cidade": None, "uf": None,                  # cidade e UF vazias são permitidas
}                                                                                   # fecha o bloco
_LINHAS_INVALIDAS = [                                                               # uma regra quebrada por linha (linha 2 é válida)
    _LINHA_OK,                                                                      # linha 2: válida
    {**_LINHA_OK, "linha": 3, "codigo_cliente": "CTI-002", "email": "financeiro@metalurgica.com.br"},  # código fora do padrão
    {**_LINHA_OK, "linha": 4, "codigo_cliente": "CTI003", "email": "contato@clinicabemestar"},  # e-mail sem ponto no domínio
    {**_LINHA_OK, "linha": 5, "codigo_cliente": "CTI004", "email": "contato@metalurgicahorizonte.com.br"},  # e-mail repetido da linha 2
    {**_LINHA_OK, "linha": 6, "codigo_cliente": "CTI001", "email": "vendas@metalurgica.com.br"},  # código repetido da linha 2
    {**_LINHA_OK, "linha": 7, "codigo_cliente": "CTI006", "email": "a@empresa6.com.br", "uf": "XX"},  # UF que não existe
    {**_LINHA_OK, "linha": 8, "codigo_cliente": "CTI007", "email": "a@empresa7.com.br", "data_contratacao": "2030-03-15"},  # data no futuro
    {**_LINHA_OK, "linha": 9, "codigo_cliente": "CTI008", "email": "a@empresa8.com.br", "data_contratacao": "31/02/2025"},  # data que não existe
    {**_LINHA_OK, "linha": 10, "codigo_cliente": "CTI009", "email": "a@empresa9.com.br", "nivel_cliente": "D", "segmento": "Agronegócio"},  # nível e segmento
    {**_LINHA_OK, "linha": 11, "codigo_cliente": "CTI010", "email": "a@empresa10.com.br", "faturamento_anual": 0},  # faturamento zero
]                                                                                   # fecha a lista
_RESPOSTA_422 = {                                                                   # exemplo da resposta de recusa (formato do Java)
    "detail": {                                                                     # o FastAPI coloca o erro dentro de "detail"
        "mensagem": "A planilha tem 2 inconsistência(s). Nada foi calculado: corrija todas e envie novamente.",  # (continuação)
        "inconsistencias": [                                                        # um item por problema
            {"linha": 3, "codigoCliente": "CTI-002", "campo": "codigo_cliente", "erro": "O código do cliente deve seguir o padrão CTI001"},  # (continuação)
            {"linha": 7, "codigoCliente": "CTI006", "campo": "uf", "erro": "A UF deve ser a sigla de um estado brasileiro (ex.: SP)"},  # (continuação)
        ],                                                                          # fecha a lista
    },                                                                              # fecha o bloco
}                                                                                   # fecha o bloco
_ETL_JAVA = {k: v for k, v in _LINHA_OK.items() if k != "email"}                    # o Java não envia o e-mail no POST /etl


class Pedido(BaseModel):                                                            # Pedido: o formato do JSON enviado pelo Spring
    loteId: int = Field(description="id da planilha (tabela importacoes), com status_etl AGUARDANDO_ETL")  # id da planilha
    recebidas: int = Field(description="total de linhas que chegaram ao backend (relatório de qualidade)")  # total de linhas recebidas
    linhas: list[dict[str, Any]] = Field(description="as linhas já validadas pelo Java, em snake_case")  # só as linhas válidas


def _engine_azure():                                                                # devolve a conexão com o Azure (cria só uma vez)
    global _engine                                                                  # usa a variável de fora da função
    if _engine is None:                                                             # ainda não existe?
        import banco                                                                # banco.py: único arquivo que fala com o Azure
        _engine = banco.criar_engine()                                              # abre a conexão
    return _engine                                                                  # devolve


@app.get("/saude", summary="Confere se a API está no ar")                           # GET /saude: o Spring (ou você) confere se a API está de pé
def saude() -> dict:                                                                # função chamada nesse endereço
    return {"status": "ok"}                                                         # resposta simples


@app.post(                                                                          # POST /etl: recebe o lote, processa e grava no Azure
    "/etl",                                                                         # endereço
    summary="Processa um lote enviado pelo back-end e grava no Azure",              # título no /docs
    description=(                                                                   # texto no /docs
        "Chamado pelo Java depois que a planilha é importada. Exige o cabeçalho `X-ETL-Key` quando "
        "`ETL_API_KEY` está configurada e um `loteId` com status `AGUARDANDO_ETL`.\n\n"
        "As linhas passam pelas mesmas regras do `/testar`. O Java não envia a coluna `email`, então o e-mail "
        "só é conferido quando vem nas linhas. Uma linha recusada aqui não entra no cálculo e aparece na "
        "mensagem do lote (\"N linhas recusadas na limpeza\"); se todas forem recusadas, o lote fica com `ERRO`."
    ),                                                                              # fecha o texto
    responses={                                                                     # respostas documentadas
        401: {"description": "`X-ETL-Key` ausente ou diferente"},                   # (continuação)
        422: {"description": "`linhas` vazia ou corpo fora do modelo `Pedido`"},    # (continuação)
        500: {"description": "Falha no ETL (lote marcado `ERRO`) ou lote que não estava `AGUARDANDO_ETL`"},  # (continuação)
    },                                                                              # fecha o bloco
)                                                                                   # fecha o bloco
def etl(                                                                            # função chamada nesse endereço
    pedido: Annotated[Pedido, Body(openapi_examples={                               # exemplos do corpo no /docs
        "valido": {"summary": "Válido (formato que o Java envia)",                  # (continuação)
                   "value": {"loteId": 12, "recebidas": 1, "linhas": [_ETL_JAVA]}},  # (continuação)
        "invalido": {"summary": "Com uma linha inválida (UF XX e data no futuro)",  # (continuação)
                     "value": {"loteId": 12, "recebidas": 2, "linhas": [            # (continuação)
                         _ETL_JAVA,                                                 # (continuação)
                         {**_ETL_JAVA, "linha": 3, "codigo_cliente": "CTI002", "uf": "XX", "data_contratacao": "2030-03-15"},  # (continuação)
                     ]}},                                                           # (continuação)
    })],                                                                            # fecha os exemplos
    x_etl_key: str | None = Header(default=None),                                   # x_etl_key: cabeçalho X-ETL-Key
) -> dict:                                                                          # devolve um dicionário
    chave = os.getenv("ETL_API_KEY", "").strip()                                    # chave combinada com o Spring (vazia = sem chave, só para estudo)
    if chave and x_etl_key != chave:                                                # há chave configurada e a enviada não confere?
        raise HTTPException(status_code=401, detail="Chave do ETL inválida.")       # recusa: 401 não autorizado
    if not pedido.linhas:                                                           # veio vazio?
        raise HTTPException(status_code=422, detail="Nenhuma linha válida foi enviada.")  # 422: dados inválidos
    ok = processar_lote(_engine_azure(), pedido.loteId, pedido.linhas, pedido.recebidas)  # trata, calcula e grava no Azure
    if not ok:                                                                      # deu errado? (o lote já foi marcado como ERRO no banco)
        raise HTTPException(status_code=500, detail="Falha no ETL (veja o terminal do Python).")  # 500: erro no servidor
    return {"ok": True, "loteId": pedido.loteId}                                    # 200: deu certo


@app.post(                                                                          # POST /testar: valida e calcula sem banco (não grava nada no Azure)
    "/testar",                                                                      # endereço
    summary="Valida e calcula uma lista de clientes, sem gravar nada",              # título no /docs
    description=(                                                                   # texto no /docs
        "Aplica as mesmas regras do Java (tabela no topo da página) e, como o Java, é **tudo ou nada**: "
        "se qualquer linha tiver problema, nada é calculado e a resposta `422` traz todas as inconsistências "
        "(linha, código, campo e mensagem). Com todas válidas, devolve as estatísticas (mesmo JSON gravado "
        "em `estatistica_lote.resultado`). Aceita colunas em `snake_case` ou `camelCase`; o `email` é obrigatório."
    ),                                                                              # fecha o texto
    responses={422: {                                                               # resposta de recusa documentada
        "description": "Lista vazia ou alguma linha recusada (todas as inconsistências na resposta)",  # (continuação)
        "content": {"application/json": {"example": _RESPOSTA_422}},                # (continuação)
    }},                                                                             # fecha o bloco
)                                                                                   # fecha o bloco
def testar(                                                                         # função chamada nesse endereço
    linhas: Annotated[list[dict[str, Any]], Body(openapi_examples={                 # exemplos do corpo no /docs
        "valido": {"summary": "Válido: 2 clientes (200 com as estatísticas)",       # (continuação)
                   "value": [_LINHA_OK, _LINHA_OK_2]},                              # (continuação)
        "invalido": {"summary": "Inválido: uma regra quebrada por linha (422)",     # (continuação)
                     "value": _LINHAS_INVALIDAS},                                   # (continuação)
    })],                                                                            # fecha os exemplos
) -> dict:                                                                          # devolve um dicionário
    if not linhas:                                                                  # lista vazia?
        raise HTTPException(status_code=422, detail="Envie pelo menos um cliente.")  # 422: dados inválidos
    res = tratar(pd.DataFrame(linhas).astype(object), exigir_email=True)            # limpa e valida (e-mail obrigatório)
    if res.inconsistencias:                                                         # alguma linha recusada? (tudo ou nada, como o Java)
        raise HTTPException(status_code=422, detail={                               # 422 com todas as inconsistências
            "mensagem": f"A planilha tem {len(res.inconsistencias)} inconsistência(s). "  # (continuação)
                        "Nada foi calculado: corrija todas e envie novamente.",     # (continuação)
            "inconsistencias": res.inconsistencias,                                 # linha, codigoCliente, campo, erro
        })                                                                          # fecha o bloco
    return calcular(res, len(linhas))                                               # calcula e devolve os números e as frases
