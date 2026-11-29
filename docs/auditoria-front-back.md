# Auditoria front x back

Data: 28/11/2026. Base: branch `deploy/python`, commit `10a9123`. Feita só com leitura de código, sem acesso ao banco: o que depende dos dados reais está marcado como **conferir no banco** (o Bloco 0 de `docs/sql/limpeza_opcao_a.sql` faz essas consultas).

**Abreviações dos caminhos**

| Sigla | Pasta |
|---|---|
| `B/` | `BackEnd/src/main/java/com/cti/provedor/` |
| `F/` | `FrontEnd/src/` |
| `P/` | `analytics-python/` |

**Atualização de 28/11/2026:** as correções foram aplicadas; o status de cada uma está na [seção 4](#lista-priorizada-com-status).

**DIVERGÊNCIA** marca tudo o que o front mostra sem vir do back: dado fixo, cálculo no navegador, cópia antiga ou campo que o back não devolve.

---

## Resumo

1. **De onde vêm os consultores "fantasmas".** O consultor que aparece no front e não existe no back vem de telas que não leem a tabela `consultores`:
   - **Análise:** lê o JSON gravado pelo Python.
   - **Relatório do dataset:** calcula no navegador a partir de `importacoes.clientes_json`.

   As duas usam uma cópia da planilha feita no upload. Essa cópia nunca é atualizada: se um cliente é excluído ou um consultor é renomeado, ela continua igual. O Python ainda reescreve os nomes com outra regra de maiúsculas.
2. **Existem quatro caminhos de entrada com regras diferentes:**
   - planilha pelo front;
   - planilha pelo `POST /api/clientes/importar`, que não registra histórico;
   - formulário manual de cliente;
   - Thunder Client direto na API.

   O cadastro manual aceita cliente sem segmento, nível, faturamento, data e consultor. A planilha exige todos esses campos.
3. **O banco quase não se protege sozinho.** Ele não tem UNIQUE no e-mail do cliente nem nenhum CHECK. A integridade depende 100% do Java.
4. **A planilha `docs/planilha_teste_validacao.xlsx` vai ser recusada inteira.** Ela tem erros de propósito em 16 linhas e a importação é "tudo ou nada" (veja a [seção 4](#4-correções-sugeridas-até-0212)).

---

## 1. De onde o front tira cada dado

### 1.1 Consultor

**O que o back tem**
- Entity `B/model/Consultor.java:8-29`, tabela `consultores`.
- Constraints: `nome` NOT NULL (`:16`) e `email` UNIQUE (`:21`).
- Repository `B/repository/ConsultorRepository.java`.
- Endpoints:
  - `POST/GET /api/consultores` e `GET/PUT/DELETE /api/consultores/{id}` (`B/controller/ConsultorController.java:33-56`);
  - login em `POST /api/consultores/login` (`B/controller/AuthController.java:41`).

**Como um consultor nasce**
- Na importação, procurando pelo nome e criando um novo só com o nome se não achar (`B/service/ClienteService.java:180-186`).
- Na tela Consultores, com nome, matrícula, e-mail e senha (`B/service/ConsultorService.java:103-127`).

| Tela | Fonte | Situação |
|---|---|---|
| Consultores (`F/views/app/Consultores.vue:26`) | `GET /api/consultores` | OK |
| Filtro de Clientes (`F/views/app/Clientes.vue:85`) e Detalhe do cliente (`F/views/app/ClienteDetalhe.vue:59`) | `GET /api/consultores` | OK |
| Dashboard, maiores clientes (`B/service/DashboardService.java:67-74`) | `GET /api/dashboard` | OK |
| Análise: gráfico por consultor e "N consultor(es)" (`F/views/app/Analise.vue:38`, `:45`) | JSON do Python em `estatistica_lote` (`P/analise.py:116`, `:129`, `:138`) | **DIVERGÊNCIA** |
| Relatório do dataset: "X atende a maior carteira" (`F/stores/planilhasStore.js:104-106`, `:166-167`) | Cálculo no navegador sobre `clientes_json` | **DIVERGÊNCIA** |
| Relatório de validação (`F/views/app/Relatorio.vue`, `F/stores/uploadStore.js`) | Planilha ainda no navegador, antes do envio | Local de propósito (ainda não foi pro banco) |

**Por que os nomes divergem**
1. **Cópia congelada.**
   - `clientes_json` é gravado uma vez, no upload (`B/service/ImportacaoService.java:108`).
   - O que não mexe nessa cópia:
     - excluir cliente (`B/service/ClienteService.java:98-107`);
     - renomear consultor (`B/service/ConsultorService.java:86-91`).
   - Excluir a planilha apaga o histórico, mas mantém os clientes (`B/service/ImportacaoService.java:142-149`).
   - O Python recebe essa mesma cópia (`B/service/PythonEtlService.java:115-117`).
2. **Regras de maiúsculas diferentes.**
   - O Java mantém um texto que já mistura maiúsculas e minúsculas (`B/service/ClienteValidacaoService.java:141-153`).
   - O Python sempre aplica `titulo` (`P/limpeza.py:66-71`, `:171`).
   - Exemplo: "ana Souza" fica assim na tabela `consultores`, mas aparece como "Ana Souza" na Análise. "João McDonald" vira "João Mcdonald".
3. **Escopo diferente.**
   - Análise e Dataset mostram uma planilha só.
   - A tela Consultores mostra o acumulado de todas as importações e cadastros, inclusive consultores com 0 clientes (`B/service/ConsultorService.java:69-79`).
4. **Importação sem histórico.**
   - `POST /api/clientes/importar` (`B/controller/ClienteController.java:50-52`) grava clientes e consultores sem criar `importacoes` nem chamar o ETL (`B/service/ClienteService.java:142-145`).
   - Pelo Thunder Client, isso cria consultores que existem no back e nunca aparecem em Planilhas, Análise ou Dataset.

### 1.2 Cliente

**O que o back tem**
- Entity `B/model/Cliente.java`, tabela `clientes`.
- Constraints:
  - `codigo`: UNIQUE, até 20 caracteres (`:18-19`);
  - `nome`: NOT NULL, até 150 (`:21-22`);
  - `email`: nenhuma constraint (`:24`);
  - `nivel`: até 1 caractere (`:27-28`);
  - `uf`: até 2 caracteres (`:34-35`);
  - FK `consultor_id` (`:37-39`).
- Endpoints em `B/controller/ClienteController.java`:
  - `POST /validar` (`:44`) e `POST /importar` (`:50`);
  - `POST` (`:55`) e `GET` com filtros (`:61`);
  - `GET/PUT/DELETE /{id}` (`:70-82`).

| Tela | Fonte | Situação |
|---|---|---|
| Clientes (`F/views/app/Clientes.vue:46`) | `GET /api/clientes` | OK |
| Detalhe (`F/views/app/ClienteDetalhe.vue:41`) | `GET /api/clientes/{id}` | OK |
| Busca global (`F/components/layout/BuscaGlobal.vue:70`) | `GET /api/clientes?busca=` | OK |
| Dashboard (`F/views/app/Dashboard.vue:20`) | `GET /api/dashboard` (banco inteiro) | OK |
| Relatório do dataset: colunas, preenchimento e qualidade (`F/stores/planilhasStore.js:20-48`, `:120-151`) | `clientes_json` da importação | **DIVERGÊNCIA** (cópia da planilha, não a tabela) |

### 1.3 Serviço

**O que o back tem**
- Entity `B/model/Servico.java`: `nome` NOT NULL (`:15-16`), sem UNIQUE.
- Endpoints em `B/controller/ServicoController.java:33-56`.
- Na importação, o serviço é criado só com o nome, sem categoria (`B/service/ClienteService.java:203-209`).
- O Java guarda o nome como veio na planilha, só limpando os espaços (`B/service/ClienteValidacaoService.java:116-123`).

| Tela | Fonte | Situação |
|---|---|---|
| Serviços (`F/views/app/Servicos.vue:25`) | `GET /api/servicos` | OK |
| Dashboard, ranking de serviços (`B/service/DashboardService.java:62-65`) | `GET /api/dashboard` | OK |
| Análise, por serviço (`F/views/app/Analise.vue:39`) | JSON do Python | **DIVERGÊNCIA**: o Python troca pelo "nome oficial" ou aplica Título (`P/limpeza.py:27-34`, `:84-96`). "internet dedicada" fica assim na tabela `servicos` e aparece como "Internet Dedicada" na Análise. |
| Dataset, "serviço mais contratado" (`F/stores/planilhasStore.js:107-109`, `:169-172`) | `clientes_json` | **DIVERGÊNCIA** (cópia) |

### 1.4 Contrato

**O que o back tem**
- Entity `B/model/Contrato.java`: FKs `cliente_id` (`:22-24`) e `servico_id` (`:26-28`). Nenhuma coluna é NOT NULL.
- Endpoints em `B/controller/ContratoController.java:33-56`.
- A importação cria o contrato com `ativo = true`, `data_inicio` igual à data de contratação e sem valor (`B/service/ClienteService.java:188-201`).

| Tela | Fonte | Situação |
|---|---|---|
| Detalhe do cliente, contratos (`F/views/app/ClienteDetalhe.vue:42`, `:140-180`) | `/api/contratos` | OK |
| Dashboard, contratos ativos (`B/service/DashboardService.java:80`) | `/api/dashboard` | OK |

Não achei divergência. Observação: a planilha não tem coluna de valor, então todo contrato importado fica com `valor` nulo.

### 1.5 Insight

Três coisas diferentes levam o nome "insight":

| Onde aparece | Fonte | Situação |
|---|---|---|
| Insights (`F/views/app/Insights.vue:40`) e Detalhe do cliente (`F/views/app/ClienteDetalhe.vue:43`) | Tabela `insights` via `/api/insights`; regras em `B/service/InsightService.java:86-132` | OK |
| Análise, frases | Geradas pelo Python e gravadas no JSON de `estatistica_lote` (`P/analise.py:154`) | Vem do back, mas não da tabela `insights` |
| Relatório do dataset, "Insights" | Calculadas no navegador (`F/stores/planilhasStore.js:153-177`) | **DIVERGÊNCIA** (cálculo local; o próprio comentário do código avisa) |

### 1.6 Importação / lote

**O que o back tem**
- Entity `B/model/Importacao.java`, tabela `importacoes`.
- `autor_id` é só um número, sem FK (`:22`).
- `clientes_json` guarda a cópia da planilha (`:52-54`).
- Endpoints em `B/controller/ImportacaoController.java`:
  - `POST` (`:38`) e `GET` (`:45`);
  - `GET /{id}` (`:50`) e `GET /{id}/csv` (`:56`);
  - `POST /{id}/etl` (`:67`) e `DELETE /{id}` (`:72`).

| Tela | Fonte | Situação |
|---|---|---|
| Planilhas enviadas (`F/views/app/Files.vue:49`) | `GET /api/importacoes` | OK |
| Relatório do dataset (`F/views/app/Dataset.vue:17`) | `GET /api/importacoes/{id}` | OK, mas mostra a cópia da planilha |
| Planilha "ativa" | id guardado no `localStorage` (`F/stores/planilhasStore.js:5`, `:82`, `:212-216`) | Se o id não existir mais, usa a mais recente (`:90`). Depois da limpeza o id guardado fica velho, mas isso não quebra nada. |
| Relatório de validação | `uploadStore`, no navegador | Local de propósito |

### 1.7 Estatística

| Tela | Fonte | Escopo |
|---|---|---|
| Dashboard (`F/views/app/Dashboard.vue:20`) | `/api/dashboard` (`B/service/DashboardService.java:48-88`) | Banco inteiro: todas as planilhas e os cadastros manuais |
| Análise (`F/views/app/Analise.vue:62`) | `/api/estatisticas`: JSON do Python (`B/service/ImportacaoService.java:170-178`, `P/banco.py:49-59`) | Uma planilha |
| Relatório do dataset (`F/stores/planilhasStore.js:98-151`) | Cálculo no navegador sobre `clientes_json` | Uma planilha |
| Login (`F/views/Login.vue:24`) | `/api/publico/estatisticas` | Banco |
| Landing (`F/components/DashboardPreview.vue:47-59`, `F/views/LandingPage.vue:14-18`) | Números fixos no código (ex.: "14.820" registros) | **DIVERGÊNCIA** (ilustração de marketing, fora da área logada) |

**DIVERGÊNCIA:** os mesmos rótulos ("Clientes", "por nível", "por segmento") mostram números diferentes conforme a tela, porque o escopo muda. Na apresentação, vale dizer isso antes que perguntem.

### 1.8 Usuário

**O que o back tem**
- Entity `B/model/Usuario.java`, tabela `usuarios`, com `email` UNIQUE (`:18-19`).
- Endpoints:
  - `/api/usuarios`, só pra ADMIN (`B/config/SecurityConfig.java:61`);
  - `/api/me` (`B/controller/MeController.java`);
  - `/api/auth/*` (`B/controller/AuthController.java`).

| Tela | Fonte | Situação |
|---|---|---|
| Usuários (`F/views/app/Users.vue:36`) | `GET /api/usuarios` | OK |
| Configurações (`F/views/app/Settings.vue:49`) | `GET /api/me` | OK |
| Nome, papel e preferências no topo | Cópia no `localStorage`/`sessionStorage` (`F/stores/authStore.js:13-22`, `:73-80`), atualizada por `carregarPerfil` (`:85-92`) | Pode ficar desatualizado até a próxima carga do perfil |

O papel "consultor" só existe no front. Ele vem do `tipo` do login de consultor (`F/stores/authStore.js:55`, `B/service/ConsultorService.java:50-53`), não da tabela `usuarios`. Não é erro, mas vale saber.

**Telemetria**
- A tela lê de `/api/telemetrias` (`F/views/app/Telemetria.vue:28`).
- O front grava o evento `planilha_validada` (`F/stores/uploadStore.js:373-378`), que não está na lista do `B/service/EventoService.java:17-27`. Ele aparece só porque `F/utils/dominio.js` conhece o nome.

---

## 2. Mapa de validações

`DTO-I` = `B/dto/ClienteImportacaoDTO.java`, `DTO-C` = `B/dto/ClienteDTO.java`, `Valid.` = `B/service/ClienteValidacaoService.java`, `up` = `F/stores/uploadStore.js`.

### 2.1 Planilha (upload)

| Regra | Front | Java | Python ETL | Banco | Divergência |
|---|---|---|---|---|---|
| Tipo do arquivo (.xlsx, .xls, .csv) | `up:40`, `:203-207` | - (o back recebe JSON) | - | - | Só front. Não afeta a integridade: o Thunder manda JSON direto. |
| Tamanho até 50 MB | `up:41`, `:208-212` | Sem limite de linhas (`B/dto/ImportacaoDTO.java:29-30`) | - | - | Só front. |
| Colunas obrigatórias no cabeçalho | `up:47-58`, `:258-265` | Campo a campo (`DTO-I:31-68`) | 8 colunas, sem e-mail (`P/limpeza.py:12-16`) | - | O Python ignora o e-mail. |
| Campo obrigatório preenchido | `up:321-325` | `@NotBlank/@NotNull/@NotEmpty` (`DTO-I:31-68`) | `P/limpeza.py:183-187` (sem e-mail) | Só `clientes.nome` NOT NULL (`B/model/Cliente.java:21`) | O banco aceita cliente sem e-mail, segmento, nível, faturamento e data. |
| Código no padrão CTI + 3 dígitos | `up:44`, `:327-329` | `@Pattern` (`DTO-I:33`) | Não confere | - | - |
| Código até 20 caracteres | Não confere | `@Size(max=20)` (`DTO-I:32`) | - | varchar(20) UNIQUE | **Só back**: o front não avisa antes do envio. |
| Nome até 150 | Não confere | `DTO-I:37` | - | varchar(150) | **Só back.** |
| Consultor até 120 | Não confere | `DTO-I:45` | - | `consultores.nome` sem tamanho definido (255) | **Só back**; o banco aceita mais. |
| Cidade até 100 | Não confere | `DTO-I:70` | - | `cidade` sem tamanho definido (255) | **Só back.** |
| Formato do e-mail | Regex que exige ponto e 2+ letras no fim (`up:45`, `:331-333`) | `@Email` (`DTO-I:41`) | Não confere | - | **Só front**: `contato@clinicabemestar` (linha 6 da planilha de teste) é recusado no front e passa no Java pelo Thunder. |
| Segmento entre os 6 | Mapa + lista (`up:21-38`, `:290`, `:335-337`) | Padroniza (`Valid.:131-138`) + `@Pattern` (`DTO-I:49-50`) | Dicionário maior: "ti", "tec", "edu", "serv", "industrial" (`P/limpeza.py:19-26`) | Sem CHECK | Três dicionários diferentes. "IND" e "COM" sem ponto: o back aceita, porque tira os pontos (`Valid.:136`), e o front recusa, porque o mapa só tem "IND." e "COM.". |
| Nível A, B ou C | `up:291`, `:339-341` | `@Pattern("[ABC]")` (`DTO-I:54`) | `P/limpeza.py:35`, `:189` | varchar(1), sem CHECK | O banco não protege. |
| Faturamento numérico | `up:75-87`, `:343-346` | BigDecimal no JSON: texto inválido derruba o corpo inteiro com 400 "Corpo da requisição inválido" (`B/exception/GlobalExceptionHandler.java:74-76`) | `P/limpeza.py:99-117` | numeric | Pelo Thunder, o erro não aponta a linha. |
| Faturamento maior que zero | `<= 0` é erro (`up:346-347`) | `@Positive` (`DTO-I:58`) | Só recusa negativo; 0 passa (`P/limpeza.py:191`) | Sem CHECK | **O Python aceita 0.** |
| Data válida | DD/MM/AAAA, data do Excel ou texto (`up:89-109`, `:355-357`) | LocalDate no JSON: data inválida derruba o corpo (400 genérico) | `P/limpeza.py:120-134` | date | Texto ISO sem hora ("2025-01-15") é lido como UTC (`up:107`) e volta um dia no fuso de Brasília ao virar texto (`up:118-122`). A planilha de teste usa `T12:00:00Z`, por isso o problema não aparece nela. |
| Data não futura | Fim do dia local (`up:302-303`, `:358-359`) | `@PastOrPresent` com o relógio do servidor (`DTO-I:67`) | Não confere | - | O Python não confere; no limite do dia, os fusos diferem. |
| Pelo menos um serviço | `up:111-116`, `:351-353` | `@NotEmpty` + itens `@NotBlank` (`DTO-I:63-64`) | `P/limpeza.py:184` | - | OK |
| UF válida | Lista de UFs (`up:363-365`) | `@Pattern` (`DTO-I:73-75`) | Só confere 2 letras; inválida vira vazio, sem recusar (`P/limpeza.py:173`) | varchar(2), sem CHECK | O Python não recusa. |
| Código repetido na planilha | `up:367` | `Valid.:87` | `P/limpeza.py:193-195` | UNIQUE em `codigo` | OK |
| E-mail repetido na planilha | `up:368` | `Valid.:88` | Não confere | **Sem UNIQUE** | O banco não protege. |
| E-mail que já é de outro cliente | Só depois do envio, como "Recusado pelo servidor" (`up:426-428`) | `Valid.:91-95` | - | **Sem UNIQUE** | **Só back**: o front não avisa antes. |
| Tudo ou nada | `podeEnviar` (`up:186-188`) | `@Transactional` (`B/service/ImportacaoService.java:78-131`) | Recusa linha a linha e grava o resto (`P/limpeza.py:197-199`) | - | Regra diferente no Python, mas ele recebe dados já validados pelo Java. |
| Padronização (espaços, maiúsculas, segmento) | Só com "Tratar dados automaticamente" ligado (`up:152-153`, `:272`) | Sempre (`Valid.:106-128`) | Sempre, com outra regra de maiúsculas (`P/limpeza.py:66-71`) | - | Com a preferência desligada, o front aponta um erro que o back corrigiria sozinho. |

### 2.2 Formulários

| Regra | Front | Java | Banco | Divergência |
|---|---|---|---|---|
| Cliente: campos obrigatórios | Código, nome e e-mail (`F/components/forms/ClienteFormulario.vue:51`, `:55`, `:59`) | Só código, nome e e-mail (`DTO-C:19-30`); segmento, nível, faturamento, data e consultor são opcionais (`DTO-C:32-53`) | Só `nome` NOT NULL | **Brecha principal pro critério "nenhum registro inválido"**: o cliente manual pode ficar sem dados que a planilha exige. |
| Cliente: código até 20 | Sem `maxlength` (`ClienteFormulario.vue:51`) | `DTO-C:20` | varchar(20) | **Só back.** |
| Cliente: cidade até 100 | Sem `maxlength` (`ClienteFormulario.vue:85`) | `DTO-C:45` | varchar(255) | **Só back.** |
| Cliente: data não futura | `:max="hoje"` calculado em UTC (`ClienteFormulario.vue:28`, `:81`) | `@PastOrPresent` (`DTO-C:42`) | - | Depois das 21h em Brasília, o front já libera o dia seguinte. |
| Cliente: faturamento maior que zero | `min="0.01"` (`ClienteFormulario.vue:77`) | `@Positive` (`DTO-C:39`) | Sem CHECK | OK |
| Cliente: e-mail único | - | `B/service/ClienteService.java:120-125` (409) | **Sem UNIQUE** | **Só back.** |
| Contrato: fim depois do início | `:min` (`F/views/app/ClienteDetalhe.vue:399`) | `B/service/ContratoService.java:63-65` | - | OK |
| Contrato: valor maior ou igual a 0 | `min="0"` (`ClienteDetalhe.vue:403`) | `@PositiveOrZero` (`B/dto/ContratoDTO.java:26`) | Sem CHECK | OK |
| Contrato: mesmo serviço duas vezes pro cliente | - | Só na importação (`B/service/ClienteService.java:191`); `ContratoService` não confere | Sem UNIQUE | Contrato duplicado pela tela ou pelo Thunder. |
| Serviço: nome único | - | `B/service/ServicoService.java:55-57`, `:68-70` | Sem UNIQUE | **Só back.** |
| Consultor: e-mail obrigatório quando há senha | `:required` (`F/views/app/Consultores.vue:147`) | `B/service/ConsultorService.java:114-117` | - | OK |
| Consultor: e-mail único | - | `B/service/ConsultorService.java:105-113` | UNIQUE | OK |
| Cadastro: nome até 150 | Sem `maxlength` (`F/views/Signup.vue:65`) | `B/dto/CadastroDTO.java:14-16` | varchar(255) | **Só back.** |
| Cadastro: empresa até 150 | Sem `maxlength` (`F/views/Signup.vue:69`) | `B/dto/CadastroDTO.java:26-27` | - | **Só back.** |
| Login e cadastro: formato do e-mail | `type="email"` (`F/views/Signup.vue:74`, `F/views/Login.vue:105`) | `@Email` (`B/dto/CadastroDTO.java:18-20`, `B/dto/LoginDTO.java:12-14`) | `usuarios.email` UNIQUE | OK |
| Senha com no mínimo 6 caracteres | `minlength="6"`: `Signup.vue:78`, `Settings.vue:196`, `RedefinirSenha.vue:63`, `Users.vue:190` | `@Size(min=6)`: `CadastroDTO.java:22-24`, `SenhaDTOs.java:13`, `:19`, `UsuarioDTO.java:24-25` | - | OK. O medidor de força usa 8 caracteres só como dica (`Signup.vue:21-28`). |
| Confirmação de senha | `F/views/app/Settings.vue:85`, `F/views/RedefinirSenha.vue:21` | - | - | Só front, mas é regra de tela (normal). |
| Telemetria: quem pode gravar | - | Qualquer usuário logado, inclusive LEITOR (`B/config/SecurityConfig.java:64-66`) | - | Qualquer pessoa logada grava evento ligado a cliente pelo Thunder. |

### 2.3 Regras burláveis e regras que o front não avisa

**Existem só no front (burláveis pelo Thunder Client)**
- Formato de e-mail com ponto no domínio (`up:45`).
- Confirmação de senha.
- Tipo e tamanho do arquivo: não afetam o banco, porque o back recebe JSON.
- `totalLinhas` é informado pelo cliente (`B/service/ImportacaoService.java:127-130`) e não há limite de linhas no lote.
- Caminho alternativo: `POST /api/clientes/importar` não passa pelo histórico nem pelo ETL (`B/controller/ClienteController.java:50-52`).

**Existem só no back (o front não avisa antes)**
- Tamanhos máximos da planilha (código 20, nome 150, consultor 120, cidade 100).
- E-mail que já é de outro cliente no banco (`Valid.:91-95`). Aparece só depois do envio.
- "IND" e "COM" sem ponto: o back aceitaria, o front recusa.
- Padronização com a preferência desligada.
- Unicidade do nome de serviço e do e-mail do cliente nos formulários.
- Tamanhos máximos dos formulários de cliente e de cadastro.

---

## 3. Schema e chaves estrangeiras

**Como o schema é gerenciado**
- `spring.jpa.hibernate.ddl-auto=update` (`BackEnd/src/main/resources/application.properties:10`).
- Não há Flyway, Liquibase, `schema.sql` nem `data.sql`: a pasta `BackEnd/src/main/resources` só tem `application.properties`.
- Os testes usam H2 em memória com `create-drop` (`BackEnd/src/test/resources/application.properties:3`, `:7`).

**Consequências**
- A Bean Validation fica só nos DTOs. As entities não têm anotações de validação, então o Hibernate não gera NOT NULL nem CHECK a partir delas.
- O `update` só acrescenta tabelas e colunas: nunca remove nada e não cria CHECK. Um índice criado à mão (como o do Bloco 4) não é apagado por ele.
- A única carga automática é `MigracaoPapeis`, que dá ADMIN a usuários sem papel (`B/config/MigracaoPapeis.java:24-31`, `B/repository/UsuarioRepository.java:26-28`).
- **Não há seed** de consultores nem de serviços.

**FKs criadas pelo Hibernate**

Todas vêm de `@ManyToOne`/`@JoinColumn` e não têm regra ON DELETE, ou seja, valem como NO ACTION.

| Coluna | Aponta para | Origem |
|---|---|---|
| `clientes.consultor_id` | `consultores.id` | `B/model/Cliente.java:37-39` |
| `contratos.cliente_id` | `clientes.id` | `B/model/Contrato.java:22-24` |
| `contratos.servico_id` | `servicos.id` | `B/model/Contrato.java:26-28` |
| `insights.cliente_id` | `clientes.id` | `B/model/Insight.java:18-20` |
| `insights.contrato_id` | `contratos.id` | `B/model/Insight.java:22-24` |
| `telemetrias.cliente_id` | `clientes.id` | `B/model/Telemetria.java:20-22` |
| `redefinicoes_senha.usuario_id` | `usuarios.id` | `B/model/RedefinicaoSenha.java:16-18` (NOT NULL) |

**Ligações só por número, sem FK**
- `importacoes.autor_id` → `usuarios.id` (`B/model/Importacao.java:22`).
- `estatistica_lote.lote_id` → `importacoes.id`, com UNIQUE e NOT NULL (`B/model/EstatisticaLote.java:23-24`).

**O que depende de `usuarios`**
- Só `redefinicoes_senha` aponta pra `usuarios`, e `usuarios` não aponta pra nenhuma tabela.
- Nenhuma tabela de dados de cliente tem FK pra `usuarios`.
- **Conferir no banco:** a consulta 0.3 do script lista as FKs reais que apontam pra `usuarios`.

**Ordem de exclusão**

`insights` → `telemetrias` ligadas a cliente → `contratos` → `clientes` → `consultores`/`servicos`. As tabelas `estatistica_lote` e `importacoes` não dependem de nenhuma dessas.

**Por que não usar TRUNCATE CASCADE**

`TRUNCATE clientes CASCADE` esvazia a tabela `telemetrias` **inteira**, inclusive os logins e os eventos sem cliente. Isso acontece porque o TRUNCATE propaga pra toda tabela com FK pra ela, e não só pras linhas ligadas. Nada chegaria em `usuarios`, mas o histórico de eventos seria perdido. Por isso o script usa DELETE na ordem das FKs.

**Constraints que as entities geram hoje**
- `clientes`: `codigo` UNIQUE e `nome` NOT NULL.
- `consultores`: `nome` NOT NULL e `email` UNIQUE.
- `servicos`: `nome` NOT NULL.
- `usuarios`: `email` UNIQUE.
- `importacoes`: `nome_arquivo` e `enviada_em` NOT NULL.
- `estatistica_lote`: `lote_id` NOT NULL e UNIQUE.
- `telemetrias`: `evento` NOT NULL.
- `redefinicoes_senha`: `usuario_id` e `expira_em` NOT NULL; `token_hash` NOT NULL e UNIQUE.

**Conferir no banco:** se alguma tabela foi criada por uma versão antiga das entities, pode faltar uma dessas constraints. A consulta 0.4 do script lista as FKs reais.

---

## 4. Correções sugeridas (até 02/12)

### Planilhas de teste

**Correção desta auditoria:** a primeira versão dizia "20 linhas com erro" na `planilha_teste_validacao.xlsx` e "linha 4 sem nome" na `planilha_teste_valida.xlsx`. As duas afirmações estavam erradas. O leitor de XML usado na auditoria não lia células gravadas com `xml:space="preserve"`, então texto com espaço extra aparecia como vazio. Nessas linhas o espaço extra é uma padronização, não um erro. Os testes automáticos agora leem as planilhas de verdade:
- Java: `BackEnd/src/test/java/com/cti/provedor/PlanilhasDeTesteTests.java`.
- Front: `FrontEnd/src/stores/planilhasDeTeste.test.js`.
- Python: `analytics-python/tests/test_planilhas.py`.

| Planilha | Resultado (Java e front) |
|---|---|
| `planilha_demo_valida.xlsx` (nova) | 30 linhas, nenhum erro, nenhuma correção. 5 consultores e 6 serviços. Passa também na limpeza do Python com os mesmos nomes. **É a que deve ser importada.** |
| `planilha_teste_valida.xlsx` | 6 linhas, passa. Só tem padronizações (`ANA SOUZA`, `sp`, `  Logística   Rápida `). Não precisou de correção. |
| `planilha_teste_validacao.xlsx` | Recusada inteira, nas 16 linhas abaixo. Serve pra **demonstrar a recusa.** |

| Linha | Erro de propósito |
|---|---|
| 6 | E-mail sem ponto no domínio (`contato@clinicabemestar`) |
| 9 | Nível D |
| 13 | E-mail com espaço |
| 15 | Código `CTI-014` |
| 17 | Faturamento "três milhões" |
| 19 | Faturamento negativo |
| 21 | E-mail repetido da linha 20 |
| 22 | Data 31/02/2026 |
| 23 | UF "XX" |
| 26 | Data em 2030 |
| 28 | Segmento "Agronegócio" |
| 31 | Nome vazio |
| 32 | Faturamento vazio |
| 33 | Serviços vazios |
| 34 | Consultor vazio |
| 37 | `CTI035` repetido |

As linhas 8, 11, 27, 33 (consultor) e 36 têm só espaços extras e passam depois da padronização. A linha 6 só é recusada no Java depois do M3; antes, o `@Email` aceitava esse e-mail.

### Lista priorizada, com status

Status em 28/11/2026. Itens SQL "corrigido" significam que o comando está pronto no Bloco 4 de `docs/sql/limpeza_opcao_a.sql`; ele só vale no banco depois que você rodar.

| # | Prioridade | Correção | O que foi feito | Status |
|---|---|---|---|---|
| A1 | Alta | E-mail do cliente único no banco | `ux_clientes_email_lower` em `clientes (lower(email))` no Bloco 4 | Corrigido (falta rodar o Bloco 4) |
| A2 | Alta | Cadastro manual com os obrigatórios da planilha | `ClienteDTO` exige segmento, nível, faturamento, data e consultor. `ClienteFormulario.vue` marca esses campos com `required` e `*`, sem a opção "Não informado". Teste `cadastroManualExigeOsMesmosCamposDaPlanilha`. | Corrigido |
| A3 | Alta | CHECKs e NOT NULL em `clientes` e `contratos` | `ck_clientes_nivel`, `ck_clientes_faturamento_positivo`, `ck_clientes_uf_formato`, `ck_clientes_segmento`, `ck_contratos_valor_nao_negativo` e SET NOT NULL nas 7 colunas obrigatórias, no Bloco 4 | Corrigido (falta rodar o Bloco 4) |
| A4 | Alta | Análise e Dataset sem nomes "fantasmas" | O Python não reescreve mais consultor nem serviço (sem `titulo()` e sem "nome oficial"). Rótulos novos:<br>- Análise e Relatório do dataset: "Dados da planilha X, enviada em Y".<br>- Dashboard: "Todos os clientes do banco".<br>Continuam por planilha de propósito. | Corrigido |
| M1 | Média | Python recusa faturamento `<= 0` | `limpeza.py` usa `<= 0`, como o `@Positive` do Java | Corrigido |
| M2 | Média | Front confere os tamanhos máximos (20/150/120/100) | `TAMANHOS_MAXIMOS` em `dominio.js`, usado no `validarLinhas` e no formulário | Corrigido |
| M3 | Média | Uma regex só de e-mail | `Regras.EMAIL` no Java (`@Pattern` em `DTO-I` e `DTO-C`) e `PADRAO_EMAIL` no front (`uploadStore` e `ClienteFormulario`), com a mesma expressão. `contato@clinicabemestar` é recusado também pelo Thunder. | Corrigido |
| M4 | Média | `AAAA-MM-DD` lido como data local | `converterData` no `uploadStore` | Corrigido |
| M5 | Média | Remover `POST /api/clientes/importar` | O front não usava. Removido o endpoint e o `ClienteService.importar`; o README do back foi atualizado. Teste `importacaoSemHistoricoFoiRemovida`. | Corrigido |
| M6 | Média | "IND" e "COM" sem ponto | O front usa a mesma chave do back: sem acento, maiúsculas, sem pontos | Corrigido |
| B1 | Baixa | Um contrato por serviço para cada cliente | `ContratoService` responde 409 "Este cliente já tem um contrato desse serviço" e `uq_contratos_cliente_servico` está no Bloco 4 | Corrigido (Java já vale; SQL falta rodar) |
| B2 | Baixa | Nome de serviço único | `ux_servicos_nome_lower` no Bloco 4 | Corrigido (falta rodar o Bloco 4) |
| B3 | Baixa | `maxlength` nos formulários | Signup (nome e empresa, 150) e cliente (código 20, nome 150, cidade 100) | Corrigido |
| B4 | Baixa | "Hoje" no fuso local | `ClienteFormulario.vue` monta a data com o relógio local | Corrigido |
| T1 | Baixa | `planilha_validada` na lista de eventos | Constante `PLANILHA_VALIDADA` no `EventoService` | Corrigido |
| B5 | Baixa | `POST /api/telemetrias` só pra ADMIN e ANALISTA | Não foi pedido nesta rodada | Pendente |
| B6 | Baixa | Marcar o `DashboardPreview` da landing como ilustração | Não foi pedido nesta rodada | Pendente |

As referências `arquivo:linha` das seções 1 a 3 são do commit `10a9123`, anterior às correções.

### Ordem dos passos

1. Merge da branch na `main`. O deploy roda sozinho:
   - back-end, porque `BackEnd/**` mudou;
   - Python, porque `analytics-python/**` mudou;
   - front, pela Vercel.
2. Conferir que o back novo subiu, com `GET /api/health`.
3. Limpeza: rodar `docs/sql/limpeza_opcao_a.sql` do Bloco 0 ao Bloco 3. A primeira rodada termina em ROLLBACK; confira e rode de novo com COMMIT.
4. Bloco 4, com as tabelas vazias.
5. Importar `docs/planilha_demo_valida.xlsx` pela tela de upload.
6. Na apresentação, enviar a `planilha_teste_validacao.xlsx` pra mostrar a recusa das 16 linhas.
