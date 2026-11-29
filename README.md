# DataInsights · CTI Provedor

![SENAI](https://img.shields.io/badge/SENAI-An%C3%A1lise%20e%20Desenvolvimento%20de%20Sistemas-blue?style=for-the-badge)
![Status](https://img.shields.io/badge/Status-Em%20Desenvolvimento-yellow?style=for-the-badge)

**Projeto Integrador** do curso de **Análise e Desenvolvimento de Sistemas (ADS)** do **SENAI**, feito sobre a situação de aprendizagem da empresa **CTI Provedor**.

Aplicação web B2B para validar e analisar a planilha de clientes da CTI. A pessoa envia o arquivo, vê todas as inconsistências antes de qualquer gravação e só consegue importar uma planilha 100% consistente. Depois acompanha a carteira no dashboard, mantém os cadastros (clientes, contratos, consultores, serviços e insights) e vê as estatísticas calculadas pelo serviço Python.

| Serviço | Endereço |
|---|---|
| Aplicação (front-end, Vercel) | https://datainsightssenai.vercel.app |
| API (back-end, Azure App Service) | https://datainsights-api-enzo-c7hefdgjg7bdg3e5.italynorth-01.azurewebsites.net/api/health |
| Serviço de dados (Python, Azure App Service) | https://datainsights-etl-enzo-aggjbjftgahkdvfe.italynorth-01.azurewebsites.net/saude (documentação em `/docs` e `/redoc`) |

> `GET /api/health` é público e responde `{"status":"ok"}` quando a API está no ar.

---

## Pastas do repositório

```
DataInsights/
├── FrontEnd/                 # aplicação Vue 3 (Vite), publicada na Vercel
├── BackEnd/                  # API Spring Boot (Maven), publicada no Azure App Service
├── analytics-python/         # serviço de ETL e estatística (FastAPI)
├── docs/                     # planilhas de teste (.xlsx)
└── .github/workflows/        # build e deploy do back-end e do Python no Azure (GitHub Actions)
```

| Pasta | Papel |
|---|---|
| `FrontEnd/` | Lê e valida a planilha no navegador, mostra o relatório de validação, envia a planilha consistente e exibe dashboards, cadastros e gestão de contas. Não acessa o banco |
| `BackEnd/` | Autentica (JWT), autoriza por papel, valida a planilha de novo, grava clientes, contratos, consultores, serviços, insights, histórico e telemetria, e chama o Python depois de cada importação |
| `analytics-python/` | Recebe do back-end as linhas importadas, limpa, calcula as estatísticas e as frases de análise e grava o resultado (`estatistica_lote`) e a etapa do ETL (`importacoes.status_etl`) |

## Funcionalidades

**Conta e acesso**

- Login de usuário da equipe e de consultor, com token JWT (1 hora, ou 7 dias com "Manter conectado") e renovação automática
- Cadastro público (pode ser fechado por `CADASTRO_ABERTO`); a primeira conta vira administradora
- Recuperação de senha por link de uso único (30 minutos), troca de senha e edição do perfil
- Papéis: `ADMIN`, `ANALISTA`, `LEITOR` e `CONSULTOR`

**Planilha**

- Leitura de `.xlsx`, `.xls` ou `.csv` de até 50 MB no navegador (primeira aba)
- Padronização automática (pode ser desligada em Configurações) e validação linha a linha
- Envio **tudo ou nada**: com qualquer inconsistência, no front ou no back, nada é gravado
- Histórico das planilhas enviadas, relatório do dataset e download do dataset limpo em CSV

**Dashboards**

- Dashboard da carteira (calculado pelo Java sobre todos os clientes do banco)
- Análise da planilha (estatísticas e frases calculadas pelo Python)

**Cadastros e administração**

- Clientes (com contratos, insights e atividade), consultores, serviços e insights automáticos
- Gestão de usuários e telemetria (administrador), resumo semanal por e-mail

| Papel | Pode |
|---|---|
| `ADMIN` | Tudo, inclusive gerenciar usuários e alterar ou apagar telemetria |
| `ANALISTA` | Enviar planilhas e manter clientes, contratos, serviços, consultores e insights |
| `LEITOR` | Consultar (rotas `GET`) |
| `CONSULTOR` | Consultar; entra pela opção "Consultor" no login |

## Tecnologias

| Camada | Tecnologias |
|---|---|
| Front-end | Vue 3, Vite, Pinia, Vue Router, Axios, SheetJS (`xlsx`), Chart.js, Tailwind CSS 4 |
| Back-end | Java 21, Spring Boot 4.1.1 (Web, Security, Data JPA, Validation, Mail), JJWT 0.12.6, driver PostgreSQL |
| Ciência de dados | Python, FastAPI, Uvicorn, pandas, SciPy, SQLAlchemy, psycopg |
| Banco de dados | Azure Database for PostgreSQL (SSL obrigatório) |
| Hospedagem | Vercel (front-end), Azure App Service (back-end e Python) |

## Arquitetura

```mermaid
flowchart LR
    usuario(("Usuário"))

    subgraph front["FrontEnd - Vue 3 na Vercel"]
        views["Telas<br/>views/"]
        stores["Stores Pinia<br/>stores/"]
        axios["Axios<br/>services/api.js"]
    end

    subgraph back["BackEnd - Spring Boot no Azure"]
        controllers["Controllers<br/>controller/"]
        services["Services<br/>service/"]
        repos["Repositories JPA<br/>repository/"]
        etl["PythonEtlService"]
    end

    subgraph py["analytics-python - FastAPI"]
        api_py["api.py<br/>POST /etl"]
        pipeline["main.py, limpeza.py,<br/>analise.py, insights.py"]
        banco_py["banco.py"]
    end

    db[("PostgreSQL<br/>Azure")]

    usuario --> views
    views --> stores
    views --> axios
    stores --> axios
    axios -->|"HTTPS + JWT"| controllers
    controllers --> services
    services --> repos
    repos -->|"clientes, contratos,<br/>importacoes, usuarios..."| db
    services -->|"depois do commit"| etl
    etl -->|"POST /etl + X-ETL-Key"| api_py
    api_py --> pipeline
    pipeline --> banco_py
    banco_py -->|"estatistica_lote e<br/>importacoes.status_etl"| db
```

Fluxo da planilha:

1. O front lê o arquivo, padroniza e valida cada linha (`stores/uploadStore.js`).
2. Sem nenhum erro, envia a planilha inteira para `POST /api/importacoes`.
3. O back padroniza e valida de novo (`ClienteValidacaoService`); se achar qualquer inconsistência, responde `400` e não grava nada.
4. Se estiver consistente, grava os clientes e contratos, o histórico da planilha, os insights automáticos e a telemetria.
5. Depois do commit, `PythonEtlService` envia as linhas ao Python (se `ETL_ATIVO=true`), que grava as estatísticas. A tela **Análise (Python)** lê esse resultado.

## Banco de dados

As tabelas são criadas e atualizadas pelo Hibernate (`spring.jpa.hibernate.ddl-auto=update`). Não há `schema.sql` nem migrações.

```mermaid
erDiagram
    CONSULTORES ||--o{ CLIENTES : "atende"
    CLIENTES ||--o{ CONTRATOS : "possui"
    SERVICOS ||--o{ CONTRATOS : "compõe"
    CLIENTES ||--o{ INSIGHTS : "recebe"
    CONTRATOS ||--o{ INSIGHTS : "pode citar"
    CLIENTES ||--o{ TELEMETRIAS : "atividade"
    USUARIOS ||--o{ REDEFINICOES_SENHA : "pede"
    IMPORTACOES ||--o| ESTATISTICA_LOTE : "lote_id"

    CLIENTES {
        bigint id PK
        varchar codigo UK
        varchar nome
        varchar email
        varchar segmento
        varchar nivel
        numeric faturamento_anual
        date data_contratacao
        varchar cidade
        varchar uf
        bigint consultor_id FK
    }
    CONSULTORES {
        bigint id PK
        varchar nome
        varchar matricula
        varchar email UK
        varchar senha
    }
    SERVICOS {
        bigint id PK
        varchar nome
        varchar categoria
    }
    CONTRATOS {
        bigint id PK
        date data_inicio
        date data_fim
        numeric valor
        boolean ativo
        bigint cliente_id FK
        bigint servico_id FK
    }
    INSIGHTS {
        bigint id PK
        varchar tipo
        varchar descricao
        bigint cliente_id FK
        bigint contrato_id FK
    }
    TELEMETRIAS {
        bigint id PK
        varchar evento
        timestamp data_hora
        varchar mensagem
        bigint cliente_id FK
    }
    IMPORTACOES {
        bigint id PK
        varchar nome_arquivo
        bigint autor_id
        varchar autor_nome
        timestamp enviada_em
        int total_linhas
        int criados
        int atualizados
        varchar status
        varchar status_etl
        varchar mensagem_etl
        text clientes_json
    }
    ESTATISTICA_LOTE {
        bigint id PK
        bigint lote_id UK
        timestamp gerado_em
        text resultado
    }
    USUARIOS {
        bigint id PK
        varchar nome
        varchar email UK
        varchar senha_hash
        varchar papel
        varchar empresa
        varchar cargo
        timestamp criado_em
    }
    REDEFINICOES_SENHA {
        bigint id PK
        bigint usuario_id FK
        varchar token_hash UK
        timestamp expira_em
        timestamp usado_em
    }
```

| Quem grava | Tabelas |
|---|---|
| Back-end (Java) | `usuarios`, `redefinicoes_senha`, `clientes`, `consultores`, `servicos`, `contratos`, `insights`, `telemetrias`, `importacoes` |
| Python | `estatistica_lote` (insere) e as colunas `status_etl` e `mensagem_etl` de `importacoes` (atualiza) |

`estatistica_lote.lote_id` guarda o `id` da importação, mas não é uma FK declarada. O diagrama omite algumas colunas (preferências do usuário e os JSON de erros da importação); a lista completa está nas classes de `BackEnd/src/main/java/com/cti/provedor/model/`.

## Como rodar localmente

**Pré-requisitos:** Node.js, Java 21, Python 3, e acesso ao PostgreSQL do Azure (senha do banco e seu IP liberado no firewall). O Maven não precisa ser instalado: use o `mvnw` da pasta `BackEnd/`.

Ordem: **banco e Python → back-end → front-end**. O banco já existe no Azure; as tabelas são criadas pelo back-end na primeira subida.

```bash
# 1. Python (porta 8000)
cd analytics-python
python -m venv .venv
.venv\Scripts\activate             # Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
copy .env.example .env              # Linux/macOS: cp .env.example .env  (preencha DB_PASSWORD)
python testar_conexao.py            # deve mostrar "Conectou!"
uvicorn api:app --port 8000

# 2. Back-end (porta 8080)
cd BackEnd
DB_PASSWORD=sua-senha ./mvnw spring-boot:run
# PowerShell: $env:DB_PASSWORD="sua-senha"; .\mvnw.cmd spring-boot:run
# Sem banco real (H2 em memória, dados somem ao parar): ./mvnw spring-boot:test-run

# 3. Front-end (porta 5173)
cd FrontEnd
npm install
npm run dev
```

Acesse http://localhost:5173. Sem `VITE_API_BASE_URL`, o front usa `http://localhost:8080`. Se o Python estiver desligado e `ETL_ATIVO` for `true` (padrão), a importação funciona, mas a planilha fica com etapa `ERRO` na tela Análise.

### Variáveis de ambiente

| Serviço | Variável | Para quê | Padrão |
|---|---|---|---|
| `FrontEnd` | `VITE_API_BASE_URL` | Endereço da API (lido no build) | `http://localhost:8080` |
| `FrontEnd` | `VITE_CONTATO_EMAIL` | E-mail do link "Contato" no rodapé | vazio (link oculto) |
| `BackEnd` | `DB_URL` | URL JDBC do PostgreSQL | o banco do projeto no Azure (ver `application.properties`) |
| `BackEnd` | `DB_USER` | Usuário do banco | o usuário do projeto (ver `application.properties`) |
| `BackEnd` | `DB_PASSWORD` | Senha do banco | obrigatória |
| `BackEnd` | `CORS_ORIGINS` | Origens que podem chamar a API, separadas por vírgula (aceita `http://localhost:*`) | `http://localhost:*,http://127.0.0.1:*,https://datainsightssenai.vercel.app` |
| `BackEnd` | `JWT_SECRET` | Chave que assina os tokens | valor de exemplo (troque em produção) |
| `BackEnd` | `JWT_EXPIRATION_LONGA_MS` | Duração do token com "Manter conectado" | `604800000` (7 dias) |
| `BackEnd` | `FRONTEND_URL` | Endereço usado nos links enviados por e-mail | `http://localhost:5173` |
| `BackEnd` | `CADASTRO_ABERTO` | Libera o cadastro público | `true` |
| `BackEnd` | `CADASTRO_PAPEL_PADRAO` | Papel das contas do cadastro público | `LEITOR` |
| `BackEnd` | `MAIL_FROM` | Remetente dos e-mails | `nao-responda@datainsights.local` |
| `BackEnd` | `SPRING_MAIL_HOST`, `SPRING_MAIL_PORT`, `SPRING_MAIL_USERNAME`, `SPRING_MAIL_PASSWORD` | Servidor de e-mail; sem ele, os e-mails vão para o log | vazio |
| `BackEnd` | `ETL_URL` | Endereço do `POST /etl` do Python | `http://localhost:8000/etl` |
| `BackEnd` | `ETL_KEY` | Chave enviada no cabeçalho `X-ETL-Key` | vazio |
| `BackEnd` | `ETL_ATIVO` | Liga o envio ao Python (`false` em produção hoje) | `true` |
| `analytics-python` | `DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_SSLMODE` | Conexão com o mesmo PostgreSQL do back-end | ver `.env.example` |
| `analytics-python` | `ETL_API_KEY` | Chave exigida em `POST /etl` | vazio (sem chave) |

`ETL_KEY` (back-end) e `ETL_API_KEY` (Python) precisam ter o mesmo valor. `BackEnd/.env.example` e `analytics-python/.env.example` listam as variáveis com exemplos fictícios. O Python lê o `.env` da pasta; o back-end não lê `.env` sozinho e usa as variáveis de ambiente do sistema (ou do App Service).

## API

Resumo das rotas. A tabela completa, com o acesso de cada método e os códigos HTTP, está no [README do back-end](BackEnd/README.md#endpoints).

| Grupo | Rotas | Acesso |
|---|---|---|
| Login e conta | `POST /api/usuarios/login`, `POST /api/consultores/login`, `POST /api/auth/cadastro`, `POST /api/auth/esqueci-senha`, `POST /api/auth/redefinir-senha` | Público |
| Health check e números públicos | `GET /api/health`, `GET /api/publico/estatisticas` | Público |
| Sessão e perfil | `POST /api/auth/renovar`, `GET`/`PUT /api/me`, `PUT /api/me/senha` | Logado |
| Dashboards | `GET /api/dashboard`, `GET /api/estatisticas` | Logado |
| Planilhas | `/api/importacoes` (listar, detalhar, CSV, reenviar ao Python, excluir) | `GET` logado; demais `ADMIN`/`ANALISTA` |
| Cadastros | `/api/clientes`, `/api/contratos`, `/api/servicos`, `/api/consultores`, `/api/insights` | `GET` logado; demais `ADMIN`/`ANALISTA` |
| Telemetria | `/api/telemetrias` | `GET`/`POST` logado; `PUT`/`DELETE` `ADMIN` |
| Usuários | `/api/usuarios` | `ADMIN` |

Rotas que não são públicas exigem o cabeçalho `Authorization: Bearer <token>`.

## Testes

| Onde | Comando | O que cobre |
|---|---|---|
| `BackEnd/` | `./mvnw test` | 16 testes de integração da API (`ApiIntegrationTests`) com H2 em memória, mais o teste de contexto |
| `FrontEnd/` | `npm test` | Vitest: stores (`authStore`, `uploadStore`, `planilhasStore`) e `utils/formato` |
| `FrontEnd/` | `npm run lint` | ESLint |
| `analytics-python/` | `POST /testar` em http://localhost:8000/docs com `amostras/clientes.json` | Limpeza e cálculo sem gravar no banco |

## Deploy

| Serviço | Como |
|---|---|
| Front-end | Vercel, projeto com raiz em `FrontEnd/`. `FrontEnd/vercel.json` reescreve todas as rotas para `/index.html` (links diretos e F5) |
| Back-end | GitHub Actions (`.github/workflows/main_datainsights-api-enzo.yml`): a cada push na `main` que mexa em `BackEnd/**` ou no workflow (ou disparo manual), roda `./mvnw clean package -DskipTests` em `BackEnd/` e publica o `.jar` no App Service `datainsights-api-enzo` |
| Python | GitHub Actions (`.github/workflows/main_datainsights-etl-enzo.yml`): a cada push na `main` que mexa em `analytics-python/**` ou no workflow (ou disparo manual), confere as dependências, empacota só `analytics-python/` e publica no App Service `datainsights-etl-enzo`, que instala o `requirements.txt` e sobe o `uvicorn`. Detalhes no [README do Python](analytics-python/README.md#deploy) |

Cada workflow só roda quando a pasta dele muda: alterar o Python não reinicia o back-end, e vice-versa.

## Documentação

- [Front-end](FrontEnd/README.md)
- [Back-end](BackEnd/README.md)
- [Ciência de dados](analytics-python/README.md)

## Autor

- Aluno: Enzo Turcovic
- Professora: Ma. Tatiana Aparecida de Almeida
- Projeto acadêmico, SENAI
