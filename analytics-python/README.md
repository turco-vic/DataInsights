# DataInsights · Ciência de dados

Serviço em **Python** que faz o ETL e a análise estatística de cada planilha importada. Recebe do back-end as linhas já validadas e gravadas, limpa e padroniza com pandas, calcula os indicadores, gera as frases de análise e grava o resultado no mesmo PostgreSQL do back-end. A tela **Análise (Python)** do front lê esse resultado pela API Java (`GET /api/estatisticas`).

| | Endereço |
|---|---|
| Serviço em produção (Azure App Service) | https://datainsights-etl-enzo-aggjbjftgahkdvfe.italynorth-01.azurewebsites.net/saude |
| Documentação da API (Swagger) | https://datainsights-etl-enzo-aggjbjftgahkdvfe.italynorth-01.azurewebsites.net/docs |
| Documentação da API (ReDoc) | https://datainsights-etl-enzo-aggjbjftgahkdvfe.italynorth-01.azurewebsites.net/redoc |
| Local | http://localhost:8000/saude, http://localhost:8000/docs, http://localhost:8000/redoc |

> O back-end só chama este serviço com `ETL_ATIVO=true` e `ETL_URL` apontando para o `/etl` dele (veja [Deploy](#deploy)).

## Tecnologias

Do `requirements.txt`:

| Pacote | Uso |
|---|---|
| `fastapi` + `uvicorn` | API HTTP (`api.py`) e servidor |
| Pydantic | Modelo `Pedido` do corpo de `POST /etl` (instalado junto com o FastAPI; não está listado à parte no `requirements.txt`) |
| `pandas` | Tabelas, limpeza, agrupamentos, quartis |
| `numpy` | Base numérica do pandas e do SciPy (não é importado direto no código) |
| `scipy` | Correlação de Pearson e de Spearman (`scipy.stats`) |
| `SQLAlchemy` + `psycopg[binary]` | Conexão e SQL no PostgreSQL |
| `python-dotenv` | Lê o `.env` da pasta (`config.py`) |

## Pipeline

```mermaid
flowchart TD
    J["Back-end Spring<br/>PythonEtlService"] -->|"POST /etl + X-ETL-Key"| A["api.py<br/>etl(): confere chave e corpo"]
    A --> M["main.py<br/>processar_lote()"]
    M --> R["banco.py<br/>reservar_lote(): PROCESSANDO"]
    R --> L["limpeza.py<br/>tratar(): limpa, padroniza e descarta"]
    L --> C["analise.py<br/>calcular(): indicadores"]
    C --> I["insights.py<br/>gerar_insights(): frases"]
    I --> G["banco.py<br/>gravar_resultado(): PROCESSADO"]
    G --> DB[("PostgreSQL Azure<br/>estatistica_lote e importacoes")]
    L -. "falha" .-> E["banco.py<br/>marcar_erro(): ERRO"]
    C -. "falha" .-> E
    E --> DB
    G --> OK["200 ok e loteId"]
```

1. O back-end grava a importação com `status_etl = AGUARDANDO_ETL` e, depois do commit, chama `POST /etl`.
2. `reservar_lote()` troca o status para `PROCESSANDO`, só se ainda estiver `AGUARDANDO_ETL` (evita dois ETLs no mesmo lote).
3. `tratar()` limpa e padroniza; `calcular()` monta o JSON de indicadores e chama `gerar_insights()`.
4. `gravar_resultado()` grava o JSON e marca `PROCESSADO`, numa transação só.
5. Se qualquer etapa falhar, `marcar_erro()` grava `ERRO` com o motivo e a API responde `500`.

O serviço não devolve os indicadores ao back-end: grava no banco e responde só que terminou.

| Arquivo | Responsabilidade |
|---|---|
| `api.py` | Rotas `/saude`, `/etl` e `/testar`; confere `X-ETL-Key` |
| `main.py` | `processar_lote()`: coordena reserva, limpeza, cálculo, gravação e erro |
| `limpeza.py` | `tratar()`: limpeza, padronização, conversão de tipos e descarte |
| `analise.py` | `calcular()`: indicadores estatísticos e agrupamentos |
| `insights.py` | `gerar_insights()`: frases em português |
| `banco.py` | Único módulo que escreve no banco (`reservar_lote`, `marcar_erro`, `gravar_resultado`) |
| `config.py` | Lê o `.env` e monta a URL de conexão |
| `testar_conexao.py` | Testa a conexão e as tabelas |
| `amostras/clientes.json` | Duas linhas de exemplo para `POST /testar` |

## Limpeza e padronização · `limpeza.py`

As colunas chegam em `snake_case`. Nomes em `camelCase` (como em `amostras/clientes.json`) são convertidos: `codigoCliente` → `codigo_cliente`. Colunas usadas: `codigo_cliente`, `nome_cliente`, `consultor`, `segmento`, `nivel_cliente`, `faturamento_anual`, `servicos_contratados`, `data_contratacao`, `cidade`, `uf` (o e-mail não entra na análise).

### Textos

| Regra | Função | Antes → depois |
|---|---|---|
| Espaços nas pontas e duplicados; vazio vira `None` | `limpar_texto()` | `"  Metalúrgica   Horizonte "` → `"Metalúrgica Horizonte"` |
| Consultor: só a limpeza de espaços, sem mexer em maiúsculas. O Java já padronizou o nome antes de enviar, e ele precisa ficar igual ao da tabela `consultores` | `limpar_texto()` | `"João McDonald"` → `"João McDonald"` |
| Código e nível em maiúsculas | `tratar()` | `"cti001"` → `"CTI001"`, `"a"` → `"A"` |
| UF em maiúsculas; o que não tiver 2 letras vira vazio | `tratar()` | `"sp"` → `"SP"`, `"São Paulo"` → `None` |

`nome_cliente`, `consultor` e `cidade` só passam pela limpeza de espaços. `titulo()` (com `PARTICULAS`) só é usada no segmento que não está no dicionário, e essa linha é descartada.

### Sinônimos de segmento

A chave é o texto sem acento, minúsculo e sem pontuação (`_simples()`), procurada no dicionário `SEGMENTOS`:

| Antes | Depois |
|---|---|
| `IND.`, `industria`, `Industrial` | `Indústria` |
| `COM`, `Comercio` | `Comércio` |
| `serv`, `Servico`, `SERVIÇOS` | `Serviços` |
| `saude` | `Saúde` |
| `edu`, `Educacao` | `Educação` |
| `tec`, `TI`, `tecnologia` | `Tecnologia` |

Segmento fora do dicionário vira formato título e a linha é descartada.

### Serviços

`padronizar_servicos()` separa por `;` (ou aceita uma lista), limpa os espaços de cada item e remove repetidos. **Não renomeia:** o nome fica exatamente como o Java gravou na tabela `servicos`, para a Análise não mostrar um serviço que não existe no banco.

| Antes | Depois |
|---|---|
| `"Internet Dedicada; Firewall;Firewall"` | `["Internet Dedicada", "Firewall"]` |
| `"internet dedicada;MPLS"` | `["internet dedicada", "MPLS"]` |

### Valores · `parse_numero()`

| Antes | Depois |
|---|---|
| `1850000` | `1850000.0` |
| `"1850000.50"` | `1850000.5` |
| `"1.850.000,50"` | `1850000.5` |
| `"R$ 1.850.000,50"` | `1850000.5` |
| `"1.850.000"` | `1850000.0` |
| `"1,850,000"` (várias vírgulas = milhar) | `1850000.0` |
| `"abc"` | `None` |

Quando há ponto e vírgula juntos, o último símbolo é o decimal.

### Datas · `parse_data()`

| Antes | Depois |
|---|---|
| `"2025-01-15"` | `2025-01-15` |
| `"2025-04-21T12:00:00.000Z"` | `2025-04-21` |
| `"15/01/2025"` | `2025-01-15` |
| `"31/02/2025"` (não existe) | `None` |

### Regras de descarte

O back-end já validou; esta é uma proteção extra. Uma linha é descartada quando:

| Motivo | Mensagem gravada |
|---|---|
| Coluna obrigatória vazia ou que não converteu (as 8 primeiras: código, nome, consultor, segmento, nível, faturamento, serviços, data) | `"<coluna>: vazio ou inválido"` |
| Segmento fora do dicionário | `"segmento: '<valor>' não reconhecido"` |
| Nível fora de A, B e C | `"nivel_cliente: '<valor>' fora de A/B/C"` |
| Faturamento zero ou negativo (mesma regra do `@Positive` do Java) | `"faturamento_anual: deve ser maior que zero"` |
| Código repetido (fica o primeiro) | `"codigo_cliente: duplicado"` |

As descartadas não entram no cálculo. A quantidade aparece em `qualidade.avisos` e na mensagem final do lote.

## Estatísticas · `analise.py`

Só o que `calcular()` realmente devolve:

| Grupo | Indicadores |
|---|---|
| `resumo` | `totalClientes`, `faturamentoTotal` (soma), `media`, `mediana`, `desvioPadrao` (amostral, `ddof=1`, só com 2 ou mais clientes), `minimo`, `maximo`, `amplitude` (máximo menos mínimo), `q1` e `q3` (quartis 25% e 75%), `coeficienteVariacao` (desvio padrão ÷ média), moda de segmento, nível e serviço (`segmentoMaisFrequente`, `nivelMaisFrequente`, `servicoMaisContratado`), `mediaServicosPorCliente`, `consultores` (quantidade distinta) |
| `porSegmento`, `porNivel`, `porConsultor` | Por categoria: `clientes`, `percentual`, `percentualFaturamento`, `faturamentoTotal`, `media`, `mediana`, `desvioPadrao`, `minimo`, `maximo` |
| `porServico` | `contratos` (clientes distintos com o serviço), `percentual`, `faturamentoMedio` |
| `porMes` | Meses contínuos (inclusive os sem contratação): `clientes`, `faturamento`, `acumulado` |
| `correlacao` | Pearson (`pearson`, `p`) e Spearman (`spearman`, `spearmanP`) entre quantidade de serviços e faturamento, com `interpretacao` (forte se \|r\| ≥ 0,7, moderada se ≥ 0,4, senão fraca); só com 3 ou mais clientes e variação nas duas colunas |
| `topClientes` | Os 5 maiores faturamentos |
| `qualidade` | `linhasRecebidas`, `linhasValidas`, `linhasInvalidas`, `correcoesSegmento`, `correcoesConsultor`, `correcoesNivel`, `segmentosOriginais`, `avisos` |
| `insights` | Frases geradas por `insights.py` |

Números `NaN` ou infinitos viram `null` (`num()`), e os valores saem com 2 casas (3 na correlação e no coeficiente de variação). **Não são calculados:** variância e intervalo interquartil.

### Frases · `insights.py`

1. Segmento com a maior carteira (clientes e percentual).
2. Média × mediana: se a média passa 10% da mediana, avisa que poucos clientes grandes puxam a média; senão, carteira equilibrada.
3. Participação dos clientes nível A no faturamento.
4. Consultor com maior faturamento sob gestão.
5. Serviço mais contratado.
6. Pico de contratações por mês (ou distribuição, se o pico se repete em mais de 3 meses).
7. Força e sentido da correlação de Pearson, quando calculada.

## O que o Python grava no banco

As tabelas são criadas pelo back-end (rode o Spring uma vez antes). O Python **não** grava clientes, contratos nem consultores: isso já foi feito pelo back-end na importação.

| Tabela | Operação | Quando |
|---|---|---|
| `importacoes` | `UPDATE status_etl = 'PROCESSANDO'`, `mensagem_etl = 'ETL em andamento...'` | `reservar_lote()`, no início |
| `estatistica_lote` | `DELETE` do lote e `INSERT (lote_id, gerado_em, resultado)` com o JSON completo | `gravar_resultado()` |
| `importacoes` | `UPDATE status_etl = 'PROCESSADO'`, `mensagem_etl = 'ETL concluído: N clientes analisados...'` | `gravar_resultado()`, na mesma transação |
| `importacoes` | `UPDATE status_etl = 'ERRO'`, `mensagem_etl` com o motivo (até 480 caracteres) | `marcar_erro()` |

`gerado_em` é gravado em UTC sem fuso, como o Spring faz.

## API

| Método | Rota | Função |
|---|---|---|
| `GET` | `/saude` | Verifica se o serviço está no ar |
| `POST` | `/etl` | Processa e grava um lote enviado pelo back-end |
| `POST` | `/testar` | Limpa e calcula uma lista de linhas, **sem acessar o banco** |

### `GET /saude`

Resposta `200`: `{"status": "ok"}`.

### `POST /etl`

**Cabeçalho:** `X-ETL-Key`, igual a `ETL_API_KEY`. Com a variável vazia, a chave não é exigida.

**Corpo** (modelo `Pedido`):

| Campo | Tipo | Descrição |
|---|---|---|
| `loteId` | número | `id` da importação (tabela `importacoes`) |
| `recebidas` | número | Total de linhas que chegaram ao back-end |
| `linhas` | lista | Linhas importadas com `linha`, `codigo_cliente`, `nome_cliente`, `consultor`, `segmento`, `nivel_cliente`, `faturamento_anual`, `servicos_contratados` (texto separado por `;`), `data_contratacao`, `cidade`, `uf` |

```json
{
  "loteId": 12,
  "recebidas": 1,
  "linhas": [
    { "linha": 2, "codigo_cliente": "CTI001", "nome_cliente": "Empresa Exemplo", "consultor": "Ana Souza",
      "segmento": "Indústria", "nivel_cliente": "A", "faturamento_anual": 1850000,
      "servicos_contratados": "Internet Dedicada;Firewall", "data_contratacao": "2025-01-15",
      "cidade": "Campinas", "uf": "SP" }
  ]
}
```

| Código | Situação |
|---|---|
| `200` | Lote processado e gravado: `{"ok": true, "loteId": 12}` |
| `401` | `X-ETL-Key` ausente ou diferente: `{"detail": "Chave do ETL inválida."}` |
| `422` | `linhas` vazia (`"Nenhuma linha válida foi enviada."`) ou corpo fora do modelo `Pedido` (validação do Pydantic) |
| `500` | Falha no processamento (lote marcado `ERRO`) ou lote que não estava `AGUARDANDO_ETL`: `{"detail": "Falha no ETL (veja o terminal do Python)."}` |

### `POST /testar`

**Corpo:** uma lista de linhas, em `snake_case` ou `camelCase` (o conteúdo de `amostras/clientes.json` serve).

| Código | Situação |
|---|---|
| `200` | JSON de indicadores (mesmo formato gravado em `estatistica_lote.resultado`) |
| `422` | Lista vazia (`"Envie pelo menos um cliente."`) ou nenhuma linha válida depois da limpeza |

## Configuração

```bash
copy .env.example .env      # Linux/macOS: cp .env.example .env
```

| Variável | Descrição | Padrão em `config.py` |
|---|---|---|
| `DB_HOST` | Servidor do Azure Database for PostgreSQL | o servidor do projeto |
| `DB_PORT` | Porta | `5432` |
| `DB_NAME` | Banco | `postgres` |
| `DB_USER` | Usuário | o usuário do projeto |
| `DB_PASSWORD` | Senha | vazio |
| `DB_SSLMODE` | O Azure exige `require` | `require` |
| `ETL_API_KEY` | Chave exigida em `X-ETL-Key`; igual a `ETL_KEY` do back-end | vazio (sem chave) |

O `.env` nunca vai para o Git (está no `.gitignore`). O IP de quem roda o serviço precisa estar liberado no firewall do Azure.

## Execução e testes

```bash
cd analytics-python
python -m venv .venv
.venv\Scripts\activate             # Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
python testar_conexao.py            # "Conectou!" + versão do banco e total de planilhas
uvicorn api:app --port 8000         # http://localhost:8000/docs
```

| Teste | Como | Esperado |
|---|---|---|
| Conexão | `python testar_conexao.py` | `Conectou!` e `Planilhas no banco: N`; se as tabelas não existem, pede para rodar o back-end antes |
| Cálculo sem gravar | `POST /testar` no Swagger com `amostras/clientes.json` | 2 clientes; segmentos `IND.` → `Indústria` e `Comercio` → `Comércio`; consultor sem mudança de maiúsculas (quem padroniza o nome é o Java); no `resumo`: média e mediana `1135000.0`, desvio padrão `1011162.7`, mínimo `420000.0`, máximo `1850000.0`, amplitude `1430000.0` |
| Automatizado (sem banco) | `python -m unittest discover -s tests -v` | 6 testes OK: `docs/planilha_demo_valida.xlsx` e `docs/planilha_teste_valida.xlsx` passam inteiras, nomes de consultor e serviço não mudam, faturamento `0` é recusado |
| Integrado | Python ligado, back-end com `ETL_ATIVO=true`, enviar uma planilha pelo site | Na tela Análise, a etapa passa de "Aguardando o Python" para "Processado" e os gráficos aparecem |

## Deploy

O serviço roda no Azure App Service `datainsights-etl-enzo` (Linux, Python 3.12), publicado pelo GitHub Actions em `.github/workflows/main_datainsights-etl-enzo.yml`.

| Etapa | O que acontece |
|---|---|
| Disparo | Push na `main` que mexa em `analytics-python/**` ou no próprio workflow, ou disparo manual (`workflow_dispatch`) |
| Conferência | No runner, `pip install -r requirements.txt` e `python -c "import api"`; se falhar, nada é publicado |
| Pacote | Zip só com o conteúdo de `analytics-python/` (sem `.env`, `.venv` e `__pycache__`) |
| Publicação | `azure/webapps-deploy` com o publish profile do App Service |
| No servidor | Com `SCM_DO_BUILD_DURING_DEPLOYMENT=true`, o App Service instala o `requirements.txt`; o comando de inicialização é `python -m uvicorn api:app --host 0.0.0.0 --port 8000` |

| Onde | Configuração |
|---|---|
| App Service do Python | `DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_SSLMODE` e `ETL_API_KEY` (a tabela de [Configuração](#configuração)) |
| App Service do back-end | `ETL_ATIVO=true`, `ETL_URL=https://datainsights-etl-enzo-aggjbjftgahkdvfe.italynorth-01.azurewebsites.net/etl` e `ETL_KEY` igual ao `ETL_API_KEY` |
| Firewall do PostgreSQL | Liberar o acesso do App Service do Python |
