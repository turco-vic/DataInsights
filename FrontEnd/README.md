# DataInsights · Front-end

Interface web do DataInsights em **Vue 3** (Composition API, `<script setup>`). A pessoa envia a planilha de clientes, vê cada inconsistência antes de qualquer gravação e só consegue enviar uma planilha 100% consistente. Depois acompanha a carteira nos dashboards, mantém os cadastros e, se for administradora, gerencia as contas.

**Aplicação:** https://datainsightssenai.vercel.app

## Tecnologias

Só o que está no `package.json`:

| Pacote | Versão | Uso |
|---|---|---|
| `vue` | ^3.5.40 | Framework da interface (Composition API, `<script setup>`) |
| `vite` | ^8.2.0 | Servidor de desenvolvimento e build (cada tela vira um arquivo separado) |
| `vue-router` | ^4.6.4 | Rotas e guarda de navegação por login e papel |
| `pinia` | ^4.0.3 | Estado global: sessão, upload, histórico de planilhas e avisos |
| `axios` | ^1.20.0 | Comunicação com a API |
| `xlsx` (SheetJS) | 0.20.2 | Leitura de `.xlsx`, `.xls` e `.csv` no navegador |
| `chart.js` | ^4.5.1 | Gráficos da tela Análise (`BaseChart.vue`) |
| `tailwindcss` + `@tailwindcss/vite` | ^4.3.3 | Estilização |
| `eslint`, `eslint-plugin-vue`, `vitest`, `jsdom` | dev | Lint e testes |

> O `xlsx` vem do CDN oficial da SheetJS (`https://cdn.sheetjs.com/xlsx-0.20.2/xlsx-0.20.2.tgz`), não do npm: a versão do npm está parada na 0.18.5, com vulnerabilidades sem correção.

## O que o front faz

| Função | Onde |
|---|---|
| Login (equipe ou consultor), cadastro, recuperação e redefinição de senha | `views/Login.vue`, `Signup.vue`, `ForgotPassword.vue`, `RedefinirSenha.vue`, `stores/authStore.js` |
| Leitura e validação da planilha no navegador | `views/app/Upload.vue`, `stores/uploadStore.js` |
| Relatório de validação e envio da planilha consistente | `views/app/Relatorio.vue`, `uploadStore.importar()` |
| Dashboards | `views/app/Dashboard.vue` (carteira, dados do Java) e `views/app/Analise.vue` (estatísticas do Python) |
| Histórico e relatório do dataset | `views/app/Files.vue`, `views/app/Dataset.vue`, `stores/planilhasStore.js` |
| Cadastros | `views/app/Clientes.vue`, `ClienteDetalhe.vue`, `Consultores.vue`, `Servicos.vue`, `Insights.vue` |
| Gestão de contas | `views/app/Users.vue` (administrador), `views/app/Settings.vue` (perfil, preferências e senha), `views/app/Telemetria.vue` |

### O front não acessa o banco

O navegador só conversa com a API (`services/api.js`). Ele não tem credencial do banco nem sabe onde ele fica: quem lê e grava é o back-end, depois de conferir o token e o papel de quem pediu.

### Validar no front não substitui o servidor

A validação no navegador existe para **usabilidade**: a pessoa vê todos os erros na hora, com linha, coluna e descrição, sem esperar a rede e sem gravar nada. Mas qualquer código que roda no navegador pode ser alterado, e a API pode ser chamada direto (Postman, Thunder Client). Por isso o back-end padroniza e valida a planilha inteira de novo (`ClienteValidacaoService`) e confere regras que o front não consegue ver, como um e-mail que já pertence a outro cliente do banco. Se o servidor achar algo, as inconsistências dele entram na lista de erros da tela (tipo "Recusado pelo servidor").

## Arquitetura

```mermaid
flowchart LR
    C["Componentes<br/>components/"] --> V["Telas<br/>views/"]
    V --> S["Stores Pinia<br/>stores/"]
    S --> SV["Serviço de login<br/>services/auth.js"]
    SV --> A["Axios<br/>services/api.js"]
    S --> A
    V -. "telas de cadastro<br/>e dashboards" .-> A
    A -->|"Authorization: Bearer token"| B["API Spring Boot"]
    R["Vue Router<br/>router/index.js"] -. "auth.logado e auth.papel" .-> S
```

O caminho **View → Store → Service → API** é seguido no login e na sessão (`authStore` → `services/auth.js` → `api.js`). Upload e histórico passam pela store, que chama `api.js` direto. As telas de cadastro, os dashboards, Configurações e Telemetria importam `api.js` e fazem as requisições elas mesmas.

### Princípios

| Princípio | Como aparece no código |
|---|---|
| Separação de responsabilidades | A regra da planilha (ler, padronizar, validar, enviar) fica em `uploadStore.js`; as telas só mostram. Configuração do HTTP e tratamento de erro ficam em `services/api.js` |
| Componentização | Layout (`AppShell`, `Sidebar`, `Topbar`), UI reutilizável (`Modal`, `DialogoConfirmacao`, `Notificacoes`, `BaseChart`, `StatusBadge`, `SemPlanilhas`) e formulário de cliente (`ClienteFormulario`) |
| Estado centralizado | Sessão, planilha em validação, histórico e avisos ficam nas stores Pinia e são lidos por várias telas |
| Valores do domínio num lugar só | `utils/dominio.js`: segmentos, níveis, UFs, papéis e nomes dos eventos; `utils/formato.js`: moeda, data e porcentagem; `utils/estilos.js`: classes Tailwind repetidas |
| Carregamento sob demanda | Cada tela é importada com `import()` no router; o `xlsx` só é baixado quando alguém processa um arquivo |

## Estrutura de `src/`

```
src/
├── main.js                  # cria o app, registra Pinia e Router, agenda a renovação do token e carrega o perfil
├── App.vue                  # <router-view>, notificações e diálogo de confirmação
├── style.css                # Tailwind e tokens de cor (navy, ocean, sky, mist)
├── router/index.js          # rotas e guarda de navegação
├── layouts/AppShell.vue     # moldura das telas internas (menu lateral e barra superior)
├── services/
│   ├── api.js               # instância do Axios, interceptadores e mensagemErro()
│   └── auth.js              # authService (login, cadastro, renovação, perfil, senha)
├── stores/
│   ├── authStore.js         # sessão
│   ├── uploadStore.js       # leitura, padronização, validação e envio da planilha
│   ├── planilhasStore.js    # histórico de planilhas e relatório do dataset
│   ├── uiStore.js           # notificações e diálogo de confirmação
│   └── *.test.js            # testes (Vitest)
├── utils/                   # dominio.js, formato.js, estilos.js
├── components/
│   ├── layout/              # Sidebar, Topbar, BuscaGlobal
│   ├── ui/                  # Modal, DialogoConfirmacao, Notificacoes
│   ├── forms/               # ClienteFormulario
│   └── ...                  # AppLogo, BaseChart, DashboardPreview, Footer, Header, Icon, PaginaLegal, SemPlanilhas, StatusBadge
└── views/
    ├── LandingPage, Login, Signup, ForgotPassword, RedefinirSenha, Termos, Privacidade, NotFound
    └── app/                 # telas internas (Dashboard, Analise, Upload, Relatorio, Files, Dataset, Clientes...)
```

## Mapa de arquivos por domínio

| Domínio | Telas | Store / serviço | Rotas da API usadas |
|---|---|---|---|
| Acesso | `Login`, `Signup`, `ForgotPassword`, `RedefinirSenha` | `authStore`, `services/auth.js` | `POST /api/usuarios/login`, `POST /api/consultores/login`, `POST /api/auth/cadastro`, `POST /api/auth/renovar`, `POST /api/auth/esqueci-senha`, `POST /api/auth/redefinir-senha`, `GET /api/me`, `GET /api/publico/estatisticas` |
| Planilha | `Upload`, `Relatorio` | `uploadStore` | `POST /api/importacoes`, `POST /api/telemetrias` |
| Histórico | `Files`, `Dataset` | `planilhasStore` | `GET /api/importacoes`, `GET`/`DELETE /api/importacoes/{id}`, `GET /api/importacoes/{id}/csv` |
| Dashboards | `Dashboard`, `Analise` | - | `GET /api/dashboard`, `GET /api/estatisticas`, `POST /api/importacoes/{id}/etl` |
| Clientes | `Clientes`, `ClienteDetalhe`, `BuscaGlobal` | - | `/api/clientes`, `/api/contratos`, `/api/insights`, `/api/telemetrias?clienteId=` |
| Cadastros | `Consultores`, `Servicos`, `Insights` | - | `/api/consultores`, `/api/servicos`, `/api/insights`, `POST /api/insights/gerar` |
| Contas | `Users`, `Settings`, `Telemetria` | - | `/api/usuarios`, `GET`/`PUT /api/me`, `PUT /api/me/senha`, `GET /api/telemetrias` |

## Pinia

As stores usam a forma de opções (`state`, `getters`, `actions`).

### `authStore` · sessão

| Parte | Itens |
|---|---|
| State | `token`, `usuario` (`id`, `tipo`, `papel`, `nome`, `email`, `inicial`, `prefs`), `manterConectado` |
| Getters | `logado` (token presente e não expirado), `nomeExibicao`, `papel`, `ehAdmin`, `podeEditar` (admin ou analista), `ehConsultor` |
| Actions | `login(email, senha, { manterConectado, consultor })`, `cadastrar(...)` (cadastra e já entra), `salvarSessao()`, `carregarPerfil()`, `atualizarUsuario()`, `agendarRenovacao()` (renova 5 min antes de expirar), `renovar()`, `limparArmazenamento()`, `logout()` |

Com "Manter conectado", token e usuário ficam no `localStorage` (chaves `di_token` e `di_user`); sem ele, no `sessionStorage`. O `logout()` também limpa as stores de upload e de planilhas.

### `uploadStore` · planilha

| Parte | Itens |
|---|---|
| State | `arquivo`, `erroArquivo`, `dataValidacao`, `dadosOriginais`, `dadosTratados`, `erros`, `avisos`, `carregando`, `importando`, `resultadoImportacao`, `erroImportacao`, `tratarAutomaticamente` |
| Getters | `nomeArquivo`, `temDados`, `totalRegistros`, `totalErros`, `totalAvisos`, `errosEstrutura`, `numerosLinhasComErro`, `linhasValidas`, `linhasComErro`, `registrosValidos`, `registrosComErro`, `percentualValidos`, `errosPorTipo`, `avisosPorTipo`, `podeEnviar` (tem linhas e nenhum erro) |
| Actions | `selecionarArquivo()`, `validarArquivo()` (extensão e tamanho), `processarPlanilha({ tratar })`, `validarColunas()`, `tratarLinha()`, `validarLinhas()`, `registrarErro()`, `registrarAviso()`, `registrarValidacao()` (telemetria), `importar()`, `limpar()` |

### `planilhasStore` · histórico

| Parte | Itens |
|---|---|
| State | `lista`, `carregada`, `carregando`, `erro`, `ativaId` (salvo em `localStorage`, chave `di_importacao_ativa`), `detalhe`, `carregandoDetalhe`, `erroDetalhe` |
| Getters | `temPlanilhas`, `ativaResumo`, `ativa`, `clientes`, `porNivel`, `porSegmento`, `porConsultor`, `servicos`, `faturamentoPorSegmento`, `qualidade`, `colunas`, `insights` (frases sobre a planilha, calculadas no front) |
| Actions | `carregarLista()`, `garantirAtiva()`, `selecionar(id)`, `remover(id)`, `limpar()` |

### `uiStore` · avisos

| Parte | Itens |
|---|---|
| State | `notificacoes`, `dialogo` |
| Actions | `notificar(mensagem, tipo, duracao)`, `dispensar(id)`, `confirmar({ titulo, mensagem, botao, perigo })` (devolve uma Promise com `true`/`false`), `responder(confirmou)` |

## Leitura e validação da planilha

`processarPlanilha()` lê a **primeira aba** do arquivo. CSV é lido como texto para que `05/07/2024` seja tratado como data brasileira. Os nomes das colunas são normalizados (sem espaços nas pontas, minúsculas, espaços viram `_`).

**Arquivo:** `.xlsx`, `.xls` ou `.csv`, até 50 MB (`TAMANHO_MAXIMO_MB`).

**Colunas:** obrigatórias `codigo_cliente`, `nome_cliente`, `email`, `consultor`, `segmento`, `nivel_cliente`, `faturamento_anual`, `servicos_contratados`, `data_contratacao`; opcionais `cidade` e `uf`.

**Padronização** (desligada quando a preferência "Tratar dados automaticamente" está desativada; aí as divergências viram erro):

| Campo | Tratamento | Exemplo |
|---|---|---|
| Textos | Remove espaços nas pontas e duplicados (aviso "Espaço em branco") | `"  Ana   Souza "` → `"Ana Souza"` |
| `codigo_cliente`, `nivel_cliente`, `uf` | Maiúsculas | `cti001` → `CTI001`, `sp` → `SP` |
| `email` | Minúsculas | `Contato@MH.com.br` → `contato@mh.com.br` |
| `nome_cliente`, `consultor`, `cidade` | Capitaliza quando o texto está todo em maiúsculas ou minúsculas; `de`, `da`, `do`, `das`, `dos`, `e` ficam minúsculos | `ANA SOUZA` → `Ana Souza` |
| `segmento` | Sinônimos de `MAPA_SEGMENTOS`, com a mesma chave do back-end (sem acento, maiúsculas, sem pontos) | `IND`, `IND.` → `Indústria`, `COMERCIO` → `Comércio` |
| `faturamento_anual` | Número (aceita `R$`, ponto de milhar e vírgula decimal) | `R$ 1.850.000,50` → `1850000.5` |
| `servicos_contratados` | Lista separada por `;` | `Backup; Firewall` → `["Backup", "Firewall"]` |
| `data_contratacao` | `DD/MM/AAAA`, `AAAA-MM-DD` (lida como data local), data do Excel ou texto de data | `15/01/2025` → 15 de janeiro de 2025 |

**Regras** (cada violação vira um erro com linha, coluna, tipo e descrição):

| Tipo de erro | Regra |
|---|---|
| Coluna ausente | Coluna obrigatória faltando no cabeçalho |
| Campo vazio | Coluna obrigatória sem valor |
| Dado fora do padrão | Código fora de `CTI` + 3 ou mais dígitos; segmento fora de Indústria, Comércio, Serviços, Saúde, Educação e Tecnologia; nível fora de A/B/C; faturamento que não é número ou não é maior que zero; serviços vazios; data inválida ou no futuro; UF que não existe; texto acima do tamanho máximo do back-end (código 20, nome 150, consultor 120, cidade 100) |
| E-mail inválido | Fora de `PADRAO_EMAIL` (`utils/dominio.js`), a mesma regex do back-end: exige ponto no domínio, então `contato@empresa` é recusado |
| Registro duplicado | Código ou e-mail repetido na planilha |
| Recusado pelo servidor | Inconsistência devolvida pelo back-end no `400` |

O botão de envio só habilita com `podeEnviar` (nenhum erro). `importar()` envia **todas as linhas** para `POST /api/importacoes`, junto com `nomeArquivo`, `totalLinhas` e `erros`, com tempo limite de 120 s.

## Axios

### Instância (`services/api.js`)

| Configuração | Valor |
|---|---|
| `baseURL` | `import.meta.env.VITE_API_BASE_URL` ou `http://localhost:8080` |
| `timeout` | 15 s (a importação usa 120 s) |
| `Content-Type` | `application/json` |

### Interceptadores

| Interceptador | Função |
|---|---|
| Requisição | Lê o token da `authStore` e adiciona `Authorization: Bearer <token>` |
| Resposta | Em `401` fora das rotas que terminam em `/login`, chama `logout()` e redireciona para `/login?redirect=<página atual>` |

`mensagemErro(error, padrao)` monta o texto da tela a partir do JSON de erro da API (`mensagem` e, quando houver, os `campos` inválidos). Sem resposta do servidor, devolve "Servidor indisponível: não foi possível falar com o back-end."

### `authService` (`services/auth.js`)

| Função | Requisição |
|---|---|
| `login(email, senha, { manterConectado, consultor })` | `POST /api/usuarios/login` ou `POST /api/consultores/login` |
| `cadastrar(dados)` | `POST /api/auth/cadastro` |
| `renovar()` | `POST /api/auth/renovar` |
| `perfil()` | `GET /api/me` |
| `esqueciSenha(email)` | `POST /api/auth/esqueci-senha` |
| `redefinirSenha(token, novaSenha)` | `POST /api/auth/redefinir-senha` |

## Vue Router

`createWebHistory()` (URLs sem `#`); todas as telas, menos a landing e o `AppShell`, são carregadas com `import()`.

| Rota | Tela | Meta |
|---|---|---|
| `/` | `LandingPage` | - |
| `/login`, `/cadastro`, `/recuperar-senha` | `Login`, `Signup`, `ForgotPassword` | `somenteVisitante` |
| `/redefinir-senha` | `RedefinirSenha` | - |
| `/termos`, `/privacidade` | `Termos`, `Privacidade` | - |
| `/app` | `AppShell` + `Dashboard` | `requiresAuth` (vale para todas as filhas) |
| `/app/analise`, `/app/planilhas`, `/app/dataset` | `Analise`, `Files`, `Dataset` | - |
| `/app/upload`, `/app/relatorio` | `Upload`, `Relatorio` | `papeis: ['admin', 'analista']` |
| `/app/clientes`, `/app/clientes/:id` | `Clientes`, `ClienteDetalhe` | - |
| `/app/consultores`, `/app/servicos`, `/app/insights` | `Consultores`, `Servicos`, `Insights` | - |
| `/app/usuarios`, `/app/telemetria` | `Users`, `Telemetria` | `papeis: ['admin']` |
| `/app/configuracoes` | `Settings` | - |
| qualquer outra | `NotFound` | - |

Guarda (`router.beforeEach`):

- `requiresAuth` sem login → `/login?redirect=<rota>`;
- `somenteVisitante` com login → `/app`;
- `papeis` sem o papel da pessoa → `/app`.

A guarda só controla a navegação. Quem protege os dados é o back-end, que confere o token e o papel em cada requisição.

## Interface

| Token (`style.css`) | Cor | Uso |
|---|---|---|
| `navy` | `#16233f` | Textos, títulos e menu |
| `ocean` | `#2563a8` | Botões principais e links |
| `sky` | `#4a9fe0` | Destaques |
| `mist` | `#f6f8fb` | Fundo das páginas |

Fonte **Inter**, carregada do Google Fonts no `index.html`.

## Configuração, execução e build

```bash
cp .env.example .env      # Windows: copy .env.example .env
npm install
npm run dev               # http://localhost:5173
npm run lint              # ESLint
npm test                  # Vitest
npm run build             # produção em dist/
npm run preview           # serve o dist/ localmente
```

| Variável | Uso |
|---|---|
| `VITE_API_BASE_URL` | Endereço da API, sem `/api` no final (vazio = `http://localhost:8080`) |
| `VITE_CONTATO_EMAIL` | E-mail do link "Contato" no rodapé (vazio = link oculto) |

Variáveis `VITE_` entram no momento do build: depois de mudar, reinicie o `npm run dev` ou gere o build de novo.

**Vercel:** o projeto tem raiz em `FrontEnd/`. O `vercel.json` reescreve todas as rotas para `/index.html`, então links diretos (como o de redefinir senha que vai por e-mail) e F5 em telas como `/app/clientes` abrem a aplicação em vez de dar 404.
