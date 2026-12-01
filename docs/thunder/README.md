# Coleção do Thunder Client

Requisições da apresentação contra o back-end no Azure App Service. Cada requisição tem teste do status esperado e, quando faz sentido, da mensagem exata.

## Importar

1. No VS Code, abra o Thunder Client.
2. **Collections** → menu `≡` → **Import** → `thunder-collection_DataInsights.json`.
3. **Env** → menu `≡` → **Import** → `thunder-environment_DataInsights.json`.
4. Marque o ambiente **DataInsights** como ativo (estrela).

## Preencher localmente

Preencha os valores **só no Thunder**, nunca nestes arquivos (eles estão no git e não têm nenhuma senha):

| Variável | O que colocar |
|---|---|
| `baseUrl` | Já vem com a URL do back-end no Azure |
| `email`, `senha` | Uma conta **ADMIN** ou **ANALISTA** |
| `emailLeitor`, `senhaLeitor` | Um e-mail novo e uma senha de 6+ caracteres, para criar a conta LEITOR |
| `token`, `tokenLeitor`, `clienteId`, `servicoId` | Deixe vazios: os testes preenchem sozinhos |

## Ordem de execução

Rode na ordem das pastas. Os logins salvam `{{token}}` e `{{tokenLeitor}}`, e a busca do CTI001 salva `{{clienteId}}` e `{{servicoId}}`.

1. **Saúde**: `GET /api/health`.
2. **Autenticação**:
   - login ADMIN, senha errada, sem token e token adulterado;
   - cadastro do LEITOR: dá `201` na primeira vez e `409 "E-mail já cadastrado"` nas seguintes, e o teste aceita os dois;
   - login LEITOR e os dois 403.
3. **Validação**: seis 400 em `POST /api/clientes`.
4. **Regras de negócio**:
   - as duas buscas, que salvam `{{clienteId}}` e `{{servicoId}}`;
   - os três 409;
   - a importação com inconsistências.

Os 409 e as buscas precisam da `planilha_demo_valida.xlsx` importada (o cliente CTI001).

## O que grava no banco

| Marca | Significado |
|---|---|
| `[GRAVA]` | Grava dados se der certo. Com os dados da demo, só o **cadastro do LEITOR** dá certo (cria 1 usuário). As outras foram montadas para falhar: código, e-mail ou contrato que já existem, ou token sem permissão. |
| `[GRAVA log]` | Mesmo dando o status esperado, grava telemetria: os logins registram `login` (e o último acesso), a senha errada registra `login_falhou` e a importação recusada registra `importacao_recusada`. Nenhum cliente, contrato ou planilha é gravado. |
| sem marca | Só leitura, ou recusada antes de chegar no banco (os 400 de validação). |

Para remover o LEITOR depois da demo: tela **Usuários** (ADMIN) → excluir.
