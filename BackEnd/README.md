# DataInsights · Back-end

API REST do DataInsights em **Spring Boot**. É a camada de segurança e de regras de negócio: autentica, autoriza por papel, valida a planilha de novo, grava os dados da carteira no PostgreSQL e chama o serviço Python depois de cada importação.

**API em produção (Azure App Service):** https://datainsights-api-enzo-c7hefdgjg7bdg3e5.italynorth-01.azurewebsites.net

Health check público: `GET /api/health` responde `{"status":"ok"}` quando a API está no ar.

## Tecnologias

Versões do `pom.xml`:

| Dependência | Versão | Uso |
|---|---|---|
| Java | 21 (`java.version` no `pom.xml`, `actions/setup-java` no CI e pilha do App Service) | Linguagem |
| Spring Boot (`spring-boot-starter-parent`) | 4.1.1 | Base da aplicação |
| `spring-boot-starter-web` | do Boot | API REST (controllers, JSON) |
| `spring-boot-starter-security` | do Boot | Filtro JWT, regras de acesso, BCrypt |
| `spring-boot-starter-data-jpa` (Hibernate) | do Boot | Entidades e repositories |
| `spring-boot-starter-validation` (Bean Validation) | do Boot | `@NotBlank`, `@Email`, `@Pattern`... nos DTOs |
| `spring-boot-starter-mail` | do Boot | Recuperação de senha e resumo semanal |
| `jjwt-api`, `jjwt-impl`, `jjwt-jackson` | 0.12.6 | Gerar e validar o token JWT |
| `postgresql` | do Boot | Driver JDBC do PostgreSQL |
| `lombok` | do Boot | `@Getter`/`@Setter` nos DTOs |
| `spring-boot-starter-test`, `spring-security-test`, `spring-boot-starter-webmvc-test`, `h2` | do Boot | Testes de integração com banco em memória |

## O que o back-end faz

| # | Responsabilidade | Como | Grava no banco? |
|---|---|---|---|
| 1 | **Autenticação** | Login de usuário e de consultor com BCrypt e JWT (`JwtService`, `JwtAuthFilter`); cadastro, renovação, troca e recuperação de senha | `usuarios`, `consultores`, `redefinicoes_senha` |
| 2 | **Autorização** | Regras por rota e papel em `SecurityConfig`; o papel vem do banco a cada requisição, não do token | Não |
| 3 | **Validação no servidor** | `ClienteValidacaoService` padroniza e valida a planilha inteira, linha a linha e entre linhas, e confere o banco | Não |
| 4 | **Importação** | `ImportacaoService` + `ClienteService.gravarLote()` gravam clientes, consultores, serviços e contratos, o histórico, os insights e a telemetria | `clientes`, `consultores`, `servicos`, `contratos`, `importacoes`, `insights`, `telemetrias` |
| 5 | **Chamada ao Python** | `PythonEtlService` envia as linhas importadas para `POST /etl` depois do commit | Só atualiza `importacoes.status_etl` em caso de erro |
| 6 | **Leitura** | Dashboard da carteira (`DashboardService`), cadastros, histórico e estatísticas do Python | Não |

> **Por que validar de novo se o front já validou? ("never trust the client")** Tudo o que roda no navegador pode ser alterado, e a API pode ser chamada direto, sem passar pela tela. O servidor só confia no que ele mesmo conferiu: se encontrar qualquer inconsistência, responde `400` com a lista completa e não grava nada.

## Decisões técnicas

| Decisão | Por quê |
|---|---|
| **O Java grava clientes e contratos; o Python grava só a estatística do lote** (o modelo da disciplina faz o contrário) | A importação precisa de regras que já vivem no back-end: e-mail que pertence a outro cliente, criação ou atualização pelo código, vínculo com consultor e serviço, insights automáticos e telemetria, tudo na mesma transação. Gravando no Java, a importação é **tudo ou nada** e não depende do Python estar ligado. O Python fica com o que é dele: a análise estatística (`estatistica_lote`) e a etapa do ETL (`importacoes.status_etl`). Assim os dados não são gravados duas vezes |
| **Planilha tudo ou nada** | Uma importação parcial deixaria a carteira incoerente com a planilha. Com qualquer inconsistência, nada é gravado e todas voltam de uma vez para serem corrigidas |
| **Python chamado depois do commit, em fila própria** | `@TransactionalEventListener(AFTER_COMMIT)` garante que o Python encontre a importação já gravada; a fila de uma thread não segura a resposta do upload |
| **Papel lido do banco a cada requisição** | Promoção, rebaixamento e exclusão de conta valem na hora, sem esperar o token expirar |
| **Tabelas criadas pelo Hibernate** (`ddl-auto=update`) | Simplicidade no projeto acadêmico. Não há `schema.sql` nem migrações |

## Pacotes

```
BackEnd/
├── pom.xml
└── src/
    ├── main/
    │   ├── resources/application.properties   # banco, JWT, cadastro, e-mail e Python (valores via variáveis de ambiente)
    │   └── java/com/cti/provedor/
    │       ├── CtiProvedorApplication.java    # main
    │       ├── controller/   # endpoints HTTP
    │       ├── service/      # regras de negócio
    │       ├── repository/   # Spring Data JPA
    │       ├── model/        # entidades JPA, enum Papel e o evento LoteValidadoEvent
    │       ├── dto/          # JSON de entrada e saída
    │       ├── config/       # segurança, filtro JWT, agendamento e ajuste de papéis na subida
    │       └── exception/    # exceções de negócio e GlobalExceptionHandler
    └── test/
        ├── java/com/cti/provedor/              # ApiIntegrationTests, TestCtiProvedorApplication
        └── resources/application.properties   # H2 em memória
```

```mermaid
flowchart LR
    F["Front Vue"] -->|"HTTP + JSON + JWT"| FI["JwtAuthFilter"]
    FI --> C["controller"]
    C --> S["service"]
    S --> R["repository"]
    R --> DB[("PostgreSQL Azure")]
    S -->|"POST /etl"| P["Python"]
    C -. "exceções" .-> H["GlobalExceptionHandler"]
```

## Mapa de classes

| Domínio | Controller | Service | Repository / Model |
|---|---|---|---|
| Login e cadastro | `AuthController` | `UsuarioService`, `ConsultorService`, `RecuperacaoSenhaService`, `JwtService`, `EmailService` | `UsuarioRepository`, `ConsultorRepository`, `RedefinicaoSenhaRepository` / `Usuario`, `Consultor`, `RedefinicaoSenha`, `Papel` |
| Perfil | `MeController` | `PerfilService` | `UsuarioRepository`, `ConsultorRepository` |
| Usuários | `UsuarioController` | `UsuarioService` | `UsuarioRepository` |
| Importação | `ImportacaoController` | `ImportacaoService`, `ClienteValidacaoService`, `ClienteService`, `InsightService`, `PythonEtlService` | `ImportacaoRepository`, `EstatisticaLoteRepository` / `Importacao`, `EstatisticaLote`, `LoteValidadoEvent` |
| Clientes | `ClienteController` | `ClienteService`, `ClienteValidacaoService` | `ClienteRepository` / `Cliente` |
| Contratos | `ContratoController` | `ContratoService` | `ContratoRepository` / `Contrato` |
| Serviços | `ServicoController` | `ServicoService` | `ServicoRepository` / `Servico` |
| Consultores | `ConsultorController` | `ConsultorService` | `ConsultorRepository` / `Consultor` |
| Insights | `InsightController` | `InsightService` | `InsightRepository` / `Insight` |
| Telemetria | `TelemetriaController` | `TelemetriaService`, `EventoService` (eventos do servidor) | `TelemetriaRepository` / `Telemetria` |
| Health check | `HealthController` | - | - |
| Dashboards | `PainelController` | `DashboardService`, `ImportacaoService.estatisticas()` | `ClienteRepository`, `ContratoRepository`, `InsightRepository`, `ImportacaoRepository` |
| Resumo semanal | - | `ResumoSemanalService` (`@Scheduled`, segunda 8h, `America/Sao_Paulo`) | `UsuarioRepository`, `ImportacaoRepository` |
| Configuração | - | `SecurityConfig`, `JwtAuthFilter`, `UsuarioLogado`, `AgendamentoConfig`, `MigracaoPapeis` | - |
| Erros | - | `GlobalExceptionHandler` | `AuthException`, `ConflitoException`, `PlanilhaInconsistenteException`, `ProibidoException`, `RecursoNaoEncontradoException`, `RegraNegocioException` |

### Injeção de dependência por construtor

Nenhuma classe usa `@Autowired` em atributo. Cada controller e service recebe as dependências no construtor e guarda em campos `private final`:

```java
@RestController
@RequestMapping("/api/importacoes")
public class ImportacaoController {

    private final ImportacaoService service;

    public ImportacaoController(ImportacaoService service) {
        this.service = service;
    }
}
```

Assim as dependências ficam explícitas, imutáveis e fáceis de trocar nos testes.

### DTOs

As entradas chegam em DTOs com Bean Validation; os controllers usam `@Valid` no `@RequestBody`.

| DTO | Uso |
|---|---|
| `LoginDTO`, `CadastroDTO`, `SenhaDTOs` (`AlterarSenha`, `EsqueciSenha`, `RedefinirSenha`) | Login, cadastro e senhas |
| `LoginRespostaDTO`, `PerfilRespostaDTO`, `PerfilDTO` | Resposta do login e perfil (sem senha) |
| `ImportacaoDTO` (`nomeArquivo`, `totalLinhas`, `erros`, `clientes`) | Corpo de `POST /api/importacoes` |
| `ClienteImportacaoDTO` | Uma linha da planilha, com as regras: código `CTI` + 3 dígitos ou mais, e-mail válido, segmento da lista, nível `A`/`B`/`C`, faturamento positivo, ao menos um serviço, data não futura, UF válida |
| `ImportacaoRespostaDTOs` (`Resumo`, `Detalhe`), `ImportacaoResultadoDTO`, `InconsistenciaDTO` | Respostas da importação |
| `DashboardDTO`, `EstatisticaRespostaDTO`, `ResumoDTOs` | Dashboards e listas com totais |
| `ClienteDTO` | Cadastro manual de cliente: os mesmos obrigatórios da planilha (segmento, nível, faturamento, data e consultor); só cidade e UF são opcionais |
| `Regras` | Regex única do e-mail do cliente, igual à do front (`PADRAO_EMAIL`): `contato@empresa` é recusado |
| `ContratoDTO`, `ServicoDTO`, `ConsultorDTO`, `InsightDTO`, `TelemetriaDTO`, `UsuarioDTO` | Cadastros |
| `ErroDTO` | Formato único dos erros |

A lista de clientes da planilha **não** é validada com `@Valid`: a padronização (`IND.` → `Indústria`, `sp` → `SP`) precisa acontecer antes das anotações. `ClienteValidacaoService` padroniza e depois chama o `Validator` item por item.

> As respostas de cadastro (clientes, contratos, insights, telemetria e usuários) devolvem as próprias entidades JPA. A senha nunca sai: `Usuario.senhaHash` tem `@JsonIgnore` e `Consultor.senha` é só de escrita.

## O caminho de um upload

```mermaid
sequenceDiagram
    participant F as Front (uploadStore)
    participant C as ImportacaoController
    participant I as ImportacaoService
    participant V as ClienteValidacaoService
    participant CS as ClienteService
    participant DB as PostgreSQL
    participant P as PythonEtlService
    participant Py as Python /etl

    F->>C: POST /api/importacoes (JWT, ADMIN ou ANALISTA)
    C->>I: registrar(dto, logado)
    I->>I: exigirPlanilhaCompleta (sem erros do front, todas as linhas)
    I->>V: validarEPreparar(clientes)
    V-->>I: lista padronizada ou PlanilhaInconsistenteException
    I->>CS: gravarLote(clientes)
    CS->>DB: cria ou atualiza pelo código, vincula consultor, serviços e contratos
    I->>DB: grava a importação (status_etl = AGUARDANDO_ETL)
    I->>I: publica LoteValidadoEvent, gera insights, registra telemetria
    I-->>F: 201 Detalhe (resumo, erros, rejeitados, clientes)
    Note over I,P: depois do commit
    P->>Py: POST /etl + X-ETL-Key (só se ETL_ATIVO=true)
    Py->>DB: grava estatistica_lote e status_etl
```

`ClienteValidacaoService.validarEPreparar()` faz três tipos de conferência e junta **todas** as inconsistências antes de responder:

1. regras de uma linha (anotações de `ClienteImportacaoDTO`);
2. regras do lote: código ou e-mail repetido em duas linhas;
3. regra do banco: e-mail que já pertence a outro cliente cadastrado.

Na gravação, o cliente é encontrado pelo código (`findByCodigo`): se existe, é atualizado; se não, é criado. Consultor e serviço são procurados pelo nome (sem diferenciar maiúsculas) e criados se não existirem.

| Código | Quando acontece no upload |
|---|---|
| `201` | Planilha consistente e gravada |
| `400` | Erros apontados pelo front, linhas faltando, planilha sem clientes ou alguma inconsistência no servidor (corpo com `inconsistencias`) |
| `401` | Sem token ou token inválido |
| `403` | Papel `LEITOR` ou `CONSULTOR` |

Falhas do Python não mudam a resposta do upload (ele roda depois): a importação fica com `status_etl = ERRO` e a mensagem aparece na tela Análise. Com `ETL_ATIVO=false`, nada é enviado.

## Endpoints

Acesso: **Público** (sem token), **Logado** (qualquer papel com token válido), **Editor** (`ADMIN` ou `ANALISTA`), **Admin** (`ADMIN`).

| Método | Rota | Acesso | O que faz | Sucesso |
|---|---|---|---|---|
| `POST` | `/api/usuarios/login` | Público | Login da equipe | `200` |
| `POST` | `/api/consultores/login` | Público | Login de consultor | `200` |
| `POST` | `/api/auth/cadastro` | Público | Cadastro (a primeira conta vira `ADMIN`) | `201` |
| `POST` | `/api/auth/esqueci-senha` | Público | Envia o link de redefinição | `204` |
| `POST` | `/api/auth/redefinir-senha` | Público | Troca a senha pelo link | `204` |
| `GET` | `/api/health` | Público | Health check: `{"status":"ok"}` | `200` |
| `GET` | `/api/publico/estatisticas` | Público | Total de planilhas e de clientes | `200` |
| `POST` | `/api/auth/renovar` | Logado | Novo token para a mesma sessão | `200` |
| `GET` / `PUT` | `/api/me` | Logado | Perfil e preferências | `200` |
| `PUT` | `/api/me/senha` | Logado | Troca a senha | `204` |
| `GET` | `/api/dashboard` | Logado | Indicadores da carteira | `200` |
| `GET` | `/api/estatisticas?loteId=` | Logado | Estatísticas do Python (sem `loteId`: a planilha mais recente) | `200` |
| `POST` | `/api/importacoes` | Editor | Importa a planilha. É a única entrada de planilha: grava histórico e chama o Python (o antigo `POST /api/clientes/importar`, sem histórico, foi removido) | `201` |
| `GET` | `/api/importacoes` | Logado | Histórico | `200` |
| `GET` | `/api/importacoes/{id}` | Logado | Detalhe com as linhas | `200` |
| `GET` | `/api/importacoes/{id}/csv` | Logado | Dataset limpo em CSV | `200` |
| `POST` | `/api/importacoes/{id}/etl` | Editor | Envia a planilha de novo ao Python | `200` |
| `DELETE` | `/api/importacoes/{id}` | Editor | Apaga do histórico (os clientes ficam) | `204` |
| `POST` | `/api/clientes/validar` | Editor | Padroniza e valida uma lista, sem gravar | `200` |
| `GET` | `/api/clientes?busca=&segmento=&nivel=&uf=&consultorId=` | Logado | Lista com filtros | `200` |
| `GET` | `/api/clientes/{id}` | Logado | Um cliente | `200` |
| `POST` / `PUT` / `DELETE` | `/api/clientes`, `/api/clientes/{id}` | Editor | Cria, altera e exclui (com contratos, insights e telemetria do cliente) | `201` / `200` / `204` |
| `GET` | `/api/contratos?clienteId=`, `/api/contratos/{id}` | Logado | Contratos | `200` |
| `POST` / `PUT` / `DELETE` | `/api/contratos`, `/api/contratos/{id}` | Editor | Cria, altera e exclui | `201` / `200` / `204` |
| `GET` | `/api/servicos`, `/api/servicos/{id}` | Logado | Serviços (lista com total de contratos) | `200` |
| `POST` / `PUT` / `DELETE` | `/api/servicos`, `/api/servicos/{id}` | Editor | Cria, altera e exclui | `201` / `200` / `204` |
| `GET` | `/api/consultores`, `/api/consultores/{id}` | Logado | Consultores (lista com total de clientes) | `200` |
| `POST` / `PUT` / `DELETE` | `/api/consultores`, `/api/consultores/{id}` | Editor | Cria, altera e exclui | `201` / `200` / `204` |
| `GET` | `/api/insights?clienteId=`, `/api/insights/{id}` | Logado | Insights | `200` |
| `POST` | `/api/insights/gerar` | Editor | Roda as regras automáticas na carteira | `200` |
| `POST` / `PUT` / `DELETE` | `/api/insights`, `/api/insights/{id}` | Editor | Cria, altera e exclui | `201` / `200` / `204` |
| `GET` / `POST` | `/api/telemetrias?clienteId=&evento=`, `/api/telemetrias/{id}` | Logado | Lista (até 500 sem filtro de cliente) e registra eventos | `200` / `201` |
| `PUT` / `DELETE` | `/api/telemetrias/{id}` | Admin | Altera e apaga eventos | `200` / `204` |
| `GET` / `POST` / `PUT` / `DELETE` | `/api/usuarios`, `/api/usuarios/{id}` | Admin | Gestão de usuários | `200` / `201` / `200` / `204` |

Rotas que não são públicas exigem `Authorization: Bearer <token>`. O CORS libera as origens de `CORS_ORIGINS` (padrão: `http://localhost:*`, `http://127.0.0.1:*` e `https://datainsightssenai.vercel.app`).

## Tratamento centralizado de erros

`GlobalExceptionHandler` (`@RestControllerAdvice`) transforma toda exceção em um `ErroDTO`. Erros inesperados viram uma mensagem curta e o detalhe técnico fica só no log.

```json
{
  "status": 400,
  "mensagem": "A planilha tem 1 inconsistência(s). Nada foi importado: corrija todas e envie novamente.",
  "inconsistencias": [
    { "linha": 2, "codigoCliente": "CTI002", "campo": "nivel_cliente", "erro": "O nível deve ser A, B ou C" }
  ],
  "timestamp": "2026-11-28T10:00:00"
}
```

Erros de campo trazem `campos` (`{"email": "..."}`) em vez de `inconsistencias`. Os erros de autenticação e de permissão saem do `SecurityConfig` só com `status` e `mensagem`.

### Códigos HTTP

| Código | Situação | Origem |
|---|---|---|
| `200` | Leitura ou alteração concluída | controllers |
| `201` | Recurso criado (cadastro, importação, cliente...) | `@ResponseStatus(HttpStatus.CREATED)` |
| `204` | Exclusão, troca e recuperação de senha | `@ResponseStatus(HttpStatus.NO_CONTENT)` |
| `400` | Campos inválidos (`"Dados inválidos"` + `campos`) | `MethodArgumentNotValidException` |
| `400` | Planilha inconsistente (`inconsistencias`) | `PlanilhaInconsistenteException` |
| `400` | Regra de negócio (ex.: data de fim antes da de início, link expirado, senha atual errada) | `RegraNegocioException`, `IllegalArgumentException` |
| `400` | JSON malformado ou parâmetro de tipo errado | `HttpMessageNotReadableException`, `MethodArgumentTypeMismatchException` |
| `401` | E-mail ou senha errados | `AuthException` |
| `401` | Sem token, token inválido ou expirado (`"Sessão inválida ou expirada. Entre novamente."`) | `SecurityConfig` (entry point) |
| `403` | Papel sem permissão (`"Seu papel não permite esta operação."`) | `SecurityConfig` (access denied) |
| `403` | Cadastro público fechado | `ProibidoException` |
| `404` | Registro não encontrado ou rota inexistente | `RecursoNaoEncontradoException` |
| `405` / `415` | Método não permitido ou corpo que não é JSON | erros padrão do Spring |
| `409` | E-mail ou código já cadastrado, contrato repetido (mesmo cliente e serviço), consultor ou serviço em uso, último administrador | `ConflitoException` |
| `409` | Violação de integridade no banco | `DataIntegrityViolationException` |
| `500` | Erro inesperado (`"Erro interno no servidor. Tente novamente mais tarde."`) | `Exception` |

## Configuração

Os valores vêm de variáveis de ambiente, com padrão depois do `:` no `application.properties`. Sem nenhuma variável cadastrada, valem os padrões de produção (banco, usuário e origens atuais); só `DB_PASSWORD` é obrigatória. O `BackEnd/.env.example` lista todas com exemplos fictícios, mas o Spring não lê `.env` sozinho: cadastre as variáveis no sistema, no App Service ou na configuração de execução da IDE. O `.env` está no `.gitignore`.

| Variável | Para quê | Padrão |
|---|---|---|
| `DB_URL` | URL JDBC do PostgreSQL | o banco do projeto no Azure |
| `DB_USER` | Usuário do banco | o usuário do projeto |
| `DB_PASSWORD` | Senha do banco | obrigatória |
| `CORS_ORIGINS` | Origens que podem chamar a API, separadas por vírgula (aceita padrões como `http://localhost:*`) | `http://localhost:*,http://127.0.0.1:*,https://datainsightssenai.vercel.app` |
| `JWT_SECRET` | Chave que assina o token (32 bytes ou mais) | valor de exemplo (troque em produção) |
| `JWT_EXPIRATION_LONGA_MS` | Duração com "Manter conectado" | `604800000` (7 dias); a sessão normal é 1 hora |
| `FRONTEND_URL` | Base dos links enviados por e-mail | `http://localhost:5173` |
| `CADASTRO_ABERTO` | Libera o cadastro público | `true` |
| `CADASTRO_PAPEL_PADRAO` | Papel das contas do cadastro público | `LEITOR` |
| `MAIL_FROM` | Remetente | `nao-responda@datainsights.local` |
| `SPRING_MAIL_HOST`, `SPRING_MAIL_PORT`, `SPRING_MAIL_USERNAME`, `SPRING_MAIL_PASSWORD` | Servidor de e-mail (sem ele, o e-mail vai para o log) | vazio |
| `ETL_URL` | `POST /etl` do Python | `http://localhost:8000/etl` |
| `ETL_KEY` | Valor do cabeçalho `X-ETL-Key` (igual ao `ETL_API_KEY` do Python) | vazio |
| `ETL_ATIVO` | Liga o envio ao Python | `true` |

## Execução e testes

```bash
cd BackEnd
DB_PASSWORD=sua-senha ./mvnw spring-boot:run     # PowerShell: $env:DB_PASSWORD="sua-senha"; .\mvnw.cmd spring-boot:run
./mvnw spring-boot:test-run                      # sobe com H2 em memória (TestCtiProvedorApplication), sem tocar no PostgreSQL
./mvnw test                                      # testes de integração com H2
./mvnw clean package -DskipTests                 # gera o .jar em target/
```

A API sobe em http://localhost:8080. Para conferir: `curl http://localhost:8080/api/health` deve responder `{"status":"ok"}`. Na primeira subida, o Hibernate cria as tabelas e `MigracaoPapeis` dá o papel `ADMIN` a contas antigas sem papel. O banco do Azure exige SSL e o IP liberado no firewall.

`ApiIntegrationTests` tem 16 testes, entre eles: rotas protegidas exigem token, CORS só libera as origens configuradas, papéis limitam o que cada um pode fazer, planilha com qualquer inconsistência não importa nada, importação consistente guarda histórico e alimenta o dashboard, recuperação de senha, consultor e erros inesperados viram JSON simples.

## Deploy

`.github/workflows/main_datainsights-api-enzo.yml`: a cada push na `main` que mexa em `BackEnd/**` ou no próprio workflow (ou disparo manual), o GitHub Actions configura o Java 21, roda `./mvnw clean package -DskipTests` em `BackEnd/` e publica o `.jar` no Azure App Service `datainsights-api-enzo` (slot `Production`). As variáveis da tabela de configuração são cadastradas no App Service.

O serviço Python fica em outro App Service, `datainsights-etl-enzo` (https://datainsights-etl-enzo-aggjbjftgahkdvfe.italynorth-01.azurewebsites.net/saude), com workflow próprio que só roda quando `analytics-python/` muda. Para o back-end chamá-lo em produção, cadastre aqui `ETL_ATIVO=true`, `ETL_URL=https://datainsights-etl-enzo-aggjbjftgahkdvfe.italynorth-01.azurewebsites.net/etl` e `ETL_KEY` (igual ao `ETL_API_KEY` do Python).
