-- =====================================================================
-- limpeza_opcao_a.sql
-- Apaga os dados de clientes e mantém usuários e logins.
-- NÃO rode o arquivo inteiro de uma vez sem ler: rode bloco por bloco,
-- na MESMA conexão (o Bloco 3 usa uma tabela temporária do Bloco 0).
-- Banco: PostgreSQL (Azure), schema public, tabelas criadas pelo
-- Hibernate com ddl-auto=update (veja docs/auditoria-front-back.md, seção 3).
-- =====================================================================
--
-- O QUE SAI
--   clientes, contratos, insights, importacoes, estatistica_lote: tudo.
--   telemetrias: só as linhas com cliente_id (ligadas a um cliente).
--   consultores: só os criados pela importação (sem e-mail, senha e matrícula).
--   servicos: só os criados pela importação (sem categoria).
--
-- O QUE FICA (E POR QUÊ)
--   usuarios e redefinicoes_senha: não são tocadas. Nenhuma tabela apagada
--     aqui tem FK para usuarios; a única FK para usuarios vem de
--     redefinicoes_senha (RedefinicaoSenha.java:16-18). importacoes.autor_id
--     é só um número, sem FK (Importacao.java:22).
--   consultores com e-mail, senha ou matrícula: a importação cria consultor
--     só com o nome (ClienteService.java:180-186). E-mail, senha e matrícula
--     só vêm da tela Consultores, e com e-mail e senha o consultor faz login
--     (ConsultorService.java:42-54). Esses são logins: ficam.
--   servicos com categoria: a importação cria serviço só com o nome
--     (ClienteService.java:203-209). Categoria só vem da tela Serviços: ficam.
--   telemetrias sem cliente_id (logins, cadastros, importações): ficam.
--   Não existe seed no projeto (sem data.sql, schema.sql ou Flyway), então
--   não há consultor ou serviço "de fábrica".
--
--   LIMITE: um consultor ou serviço cadastrado à mão SÓ com o nome é igual a
--   um criado pela importação e será apagado. A consulta 0.5 mostra a lista
--   com APAGA/FICA para você conferir antes.
--
-- POR QUE DELETE E NÃO TRUNCATE ... CASCADE
--   As FKs não têm ON DELETE (NO ACTION), então a ordem importa. TRUNCATE
--   clientes CASCADE esvaziaria a tabela telemetrias INTEIRA (inclusive
--   logins), porque o TRUNCATE propaga para toda tabela com FK para
--   clientes, não só para as linhas ligadas. Nada chegaria em usuarios, mas
--   o histórico seria perdido. DELETE na ordem das FKs evita isso.
--
-- SEQUENCES
--   O reset usa ALTER ... RESTART, que é transacional: se der ROLLBACK, ele
--   também é desfeito. (setval NÃO é desfeito pelo ROLLBACK e deixaria a
--   sequence em 1 com os dados ainda lá, gerando ids repetidos.)
--   Só são reiniciadas as tabelas que ficam vazias. consultores, servicos e
--   telemetrias guardam linhas, então mantêm a sequence: assim um id novo
--   nunca colide com um id do backup se precisar restaurar.
--
-- QUANDO RODAR
--   Com o app sem uso e nenhuma planilha sendo enviada. Entre o BEGIN e o
--   ROLLBACK/COMMIT as tabelas ficam travadas para o app.
-- =====================================================================


-- =====================================================================
-- BLOCO 0: CONFERÊNCIA ANTES (só leitura)
-- =====================================================================

-- 0.1 Quantidade de linhas de cada tabela.
SELECT 'usuarios'                    AS tabela, count(*) AS linhas FROM usuarios
UNION ALL SELECT 'redefinicoes_senha',           count(*) FROM redefinicoes_senha
UNION ALL SELECT 'clientes',                     count(*) FROM clientes
UNION ALL SELECT 'contratos',                    count(*) FROM contratos
UNION ALL SELECT 'insights',                     count(*) FROM insights
UNION ALL SELECT 'telemetrias (todas)',          count(*) FROM telemetrias
UNION ALL SELECT 'telemetrias (ligadas a cliente, saem)', count(*) FROM telemetrias WHERE cliente_id IS NOT NULL
UNION ALL SELECT 'importacoes',                  count(*) FROM importacoes
UNION ALL SELECT 'estatistica_lote',             count(*) FROM estatistica_lote
UNION ALL SELECT 'consultores (todos)',          count(*) FROM consultores
UNION ALL SELECT 'consultores (saem)',           count(*) FROM consultores WHERE email IS NULL AND senha IS NULL AND matricula IS NULL
UNION ALL SELECT 'servicos (todos)',             count(*) FROM servicos
UNION ALL SELECT 'servicos (saem)',              count(*) FROM servicos WHERE categoria IS NULL;

-- 0.2 Guarda a "foto" de usuarios para o Bloco 3 comparar.
--     (Só id, e-mail, hash e papel: ultimo_acesso muda se alguém fizer login.)
DROP TABLE IF EXISTS pg_temp.conf_2811;   -- pg_temp: só a temporária desta conexão
CREATE TEMP TABLE conf_2811 AS
SELECT (SELECT count(*) FROM usuarios)            AS usuarios,
       (SELECT count(*) FROM redefinicoes_senha)  AS redefinicoes,
       (SELECT md5(coalesce(string_agg(id || '|' || coalesce(email, '') || '|' ||
                   coalesce(senha_hash, '') || '|' || coalesce(papel, ''), ',' ORDER BY id), ''))
          FROM usuarios)                          AS hash_usuarios;
SELECT usuarios, redefinicoes FROM conf_2811;

-- 0.3 FKs que apontam para usuarios. Esperado: só redefinicoes_senha.
--     Se aparecer qualquer tabela da lista de limpeza aqui, PARE.
SELECT conrelid::regclass AS tabela, conname AS constraint_fk,
       pg_get_constraintdef(oid) AS definicao
  FROM pg_constraint
 WHERE contype = 'f' AND confrelid = 'usuarios'::regclass;

-- 0.4 Todas as FKs que envolvem as tabelas da limpeza (confirma a ordem do Bloco 2).
--     Esperado: clientes->consultores, contratos->clientes, contratos->servicos,
--     insights->clientes, insights->contratos, telemetrias->clientes.
SELECT conrelid::regclass AS tabela, confrelid::regclass AS aponta_para,
       pg_get_constraintdef(oid) AS definicao
  FROM pg_constraint
 WHERE contype = 'f'
   AND (conrelid  = ANY (ARRAY['clientes', 'contratos', 'insights', 'telemetrias', 'importacoes',
                               'estatistica_lote', 'consultores', 'servicos']::regclass[])
     OR confrelid = ANY (ARRAY['clientes', 'contratos', 'insights', 'telemetrias', 'importacoes',
                               'estatistica_lote', 'consultores', 'servicos']::regclass[]))
 ORDER BY 1, 2;

-- 0.5 Consultores e serviços: quais saem e quais ficam.
SELECT id, nome, matricula, email, (senha IS NOT NULL) AS tem_senha,
       CASE WHEN email IS NULL AND senha IS NULL AND matricula IS NULL THEN 'APAGA' ELSE 'FICA' END AS acao
  FROM consultores
 ORDER BY acao, nome;

SELECT id, nome, categoria,
       CASE WHEN categoria IS NULL THEN 'APAGA' ELSE 'FICA' END AS acao
  FROM servicos
 ORDER BY acao, nome;


-- =====================================================================
-- BLOCO 1: BACKUP (fica gravado mesmo com o ROLLBACK do Bloco 2)
-- IF NOT EXISTS: se o backup já existir de uma rodada anterior, ele NÃO é
-- sobrescrito (protege o backup original). Para refazer, apague à mão.
-- =====================================================================

CREATE TABLE IF NOT EXISTS backup_2811_clientes         AS SELECT * FROM clientes;
CREATE TABLE IF NOT EXISTS backup_2811_contratos        AS SELECT * FROM contratos;
CREATE TABLE IF NOT EXISTS backup_2811_insights         AS SELECT * FROM insights;
CREATE TABLE IF NOT EXISTS backup_2811_telemetrias      AS SELECT * FROM telemetrias;
CREATE TABLE IF NOT EXISTS backup_2811_importacoes      AS SELECT * FROM importacoes;
CREATE TABLE IF NOT EXISTS backup_2811_estatistica_lote AS SELECT * FROM estatistica_lote;
CREATE TABLE IF NOT EXISTS backup_2811_consultores      AS SELECT * FROM consultores;
CREATE TABLE IF NOT EXISTS backup_2811_servicos         AS SELECT * FROM servicos;

-- 1.1 Confere: as duas colunas têm que ser iguais em todas as linhas.
SELECT 'clientes' AS tabela, (SELECT count(*) FROM clientes) AS original, (SELECT count(*) FROM backup_2811_clientes) AS backup
UNION ALL SELECT 'contratos',        (SELECT count(*) FROM contratos),        (SELECT count(*) FROM backup_2811_contratos)
UNION ALL SELECT 'insights',         (SELECT count(*) FROM insights),         (SELECT count(*) FROM backup_2811_insights)
UNION ALL SELECT 'telemetrias',      (SELECT count(*) FROM telemetrias),      (SELECT count(*) FROM backup_2811_telemetrias)
UNION ALL SELECT 'importacoes',      (SELECT count(*) FROM importacoes),      (SELECT count(*) FROM backup_2811_importacoes)
UNION ALL SELECT 'estatistica_lote', (SELECT count(*) FROM estatistica_lote), (SELECT count(*) FROM backup_2811_estatistica_lote)
UNION ALL SELECT 'consultores',      (SELECT count(*) FROM consultores),      (SELECT count(*) FROM backup_2811_consultores)
UNION ALL SELECT 'servicos',         (SELECT count(*) FROM servicos),         (SELECT count(*) FROM backup_2811_servicos);


-- =====================================================================
-- BLOCO 2: LIMPEZA (dentro de uma transação)
-- =====================================================================

BEGIN;

-- Ordem das FKs: primeiro quem aponta, depois quem é apontado.
DELETE FROM insights;                                    -- aponta para clientes e contratos
DELETE FROM telemetrias WHERE cliente_id IS NOT NULL;    -- só as ligadas a cliente
DELETE FROM contratos;                                   -- aponta para clientes e servicos
DELETE FROM clientes;                                    -- aponta para consultores
DELETE FROM consultores WHERE email IS NULL AND senha IS NULL AND matricula IS NULL;
DELETE FROM servicos    WHERE categoria IS NULL;
DELETE FROM estatistica_lote;                            -- sem FK (lote_id é só um número)
DELETE FROM importacoes;                                 -- sem FK (autor_id é só um número)

-- Opcional: apagar também os eventos de importação que não têm cliente.
-- DELETE FROM telemetrias
--  WHERE cliente_id IS NULL
--    AND evento IN ('importacao', 'importacao_recusada', 'planilha_validada', 'insights_gerados', 'cliente_excluido');

-- Reset das sequences só das tabelas que ficaram vazias (próximo id = 1).
-- Funciona com coluna IDENTITY (Hibernate novo) e com serial (Hibernate antigo).
DO $$
DECLARE
  t           text;
  proximo     bigint;
  eh_identity boolean;
  sequencia   text;
BEGIN
  FOREACH t IN ARRAY ARRAY['clientes', 'contratos', 'insights', 'importacoes', 'estatistica_lote'] LOOP
    EXECUTE format('SELECT COALESCE(MAX(id), 0) + 1 FROM %I', t) INTO proximo;
    SELECT a.attidentity IN ('a', 'd') INTO eh_identity
      FROM pg_attribute a
     WHERE a.attrelid = t::regclass AND a.attname = 'id';
    IF eh_identity THEN
      EXECUTE format('ALTER TABLE %I ALTER COLUMN id RESTART WITH %s', t, proximo);
    ELSE
      sequencia := pg_get_serial_sequence(t, 'id');
      IF sequencia IS NULL THEN
        RAISE NOTICE 'Tabela % não tem sequence na coluna id: nada a fazer.', t;
        CONTINUE;
      END IF;
      EXECUTE format('ALTER SEQUENCE %s RESTART WITH %s', sequencia, proximo);
    END IF;
    RAISE NOTICE 'Tabela %: próximo id será %.', t, proximo;
  END LOOP;
END $$;


-- =====================================================================
-- BLOCO 3: CONFERÊNCIA DEPOIS (ainda dentro da transação)
-- =====================================================================

-- 3.1 Mesmas contagens do Bloco 0.
SELECT 'usuarios'                    AS tabela, count(*) AS linhas FROM usuarios
UNION ALL SELECT 'redefinicoes_senha',           count(*) FROM redefinicoes_senha
UNION ALL SELECT 'clientes',                     count(*) FROM clientes
UNION ALL SELECT 'contratos',                    count(*) FROM contratos
UNION ALL SELECT 'insights',                     count(*) FROM insights
UNION ALL SELECT 'telemetrias (todas)',          count(*) FROM telemetrias
UNION ALL SELECT 'telemetrias (ligadas a cliente)', count(*) FROM telemetrias WHERE cliente_id IS NOT NULL
UNION ALL SELECT 'importacoes',                  count(*) FROM importacoes
UNION ALL SELECT 'estatistica_lote',             count(*) FROM estatistica_lote
UNION ALL SELECT 'consultores (ficaram)',        count(*) FROM consultores
UNION ALL SELECT 'servicos (ficaram)',           count(*) FROM servicos;

-- 3.2 Trava de segurança: se usuarios mudou ou sobrou dado de cliente, aborta
--     a transação (aí só resta o ROLLBACK). Se a conf_2811 não existir
--     (Bloco 0 em outra conexão), também aborta: rode o Bloco 0 de novo.
DO $$
DECLARE
  antes record;
BEGIN
  SELECT * INTO antes FROM conf_2811;
  IF (SELECT count(*) FROM usuarios) <> antes.usuarios
     OR (SELECT count(*) FROM redefinicoes_senha) <> antes.redefinicoes
     OR (SELECT md5(coalesce(string_agg(id || '|' || coalesce(email, '') || '|' ||
                    coalesce(senha_hash, '') || '|' || coalesce(papel, ''), ',' ORDER BY id), ''))
           FROM usuarios) IS DISTINCT FROM antes.hash_usuarios THEN
    RAISE EXCEPTION 'usuarios ou redefinicoes_senha mudaram: NÃO dê COMMIT.';
  END IF;
  IF EXISTS (SELECT 1 FROM clientes) OR EXISTS (SELECT 1 FROM contratos)
     OR EXISTS (SELECT 1 FROM insights) OR EXISTS (SELECT 1 FROM importacoes)
     OR EXISTS (SELECT 1 FROM estatistica_lote)
     OR EXISTS (SELECT 1 FROM telemetrias WHERE cliente_id IS NOT NULL) THEN
    RAISE EXCEPTION 'Ainda há dados de cliente: confira o Bloco 2.';
  END IF;
  RAISE NOTICE 'Conferência OK: usuarios intactos (% linhas) e dados de cliente apagados.', antes.usuarios;
END $$;

ROLLBACK;
-- ^ De propósito: a primeira rodada é só um ensaio e nada fica gravado.
--   Depois de conferir o resultado dos Blocos 2 e 3, rode de novo do BEGIN
--   até aqui trocando ROLLBACK por COMMIT. (O Bloco 1 não precisa repetir:
--   o backup já existe.)


-- =====================================================================
-- BLOCO 4: CONSTRAINTS DE INTEGRIDADE (rodar só DEPOIS do COMMIT da limpeza)
-- Momento certo: logo depois do COMMIT, com clientes e contratos vazias e
-- ANTES de importar a planilha_demo_valida. Com as tabelas vazias, nenhum
-- comando pode falhar por causa de dado antigo.
--
-- O que entra (nomes explícitos, todos idempotentes):
--   A1  ux_clientes_email_lower          e-mail do cliente único, sem diferenciar maiúsculas
--   A3  ck_clientes_nivel                nivel IN ('A','B','C')
--       ck_clientes_faturamento_positivo faturamento_anual > 0
--       ck_clientes_uf_formato           uf com 2 letras maiúsculas (ou vazia)
--       ck_clientes_segmento             segmento na lista exata que o Java grava
--       ck_contratos_valor_nao_negativo  contratos.valor >= 0 (ou vazio)
--       NOT NULL em codigo, email, consultor_id, segmento, nivel,
--       faturamento_anual e data_contratacao (nome já é NOT NULL)
--   B1  uq_contratos_cliente_servico     um contrato por serviço para cada cliente
--   B2  ux_servicos_nome_lower           nome de serviço único, sem diferenciar maiúsculas
--
-- ADD CONSTRAINT não aceita IF NOT EXISTS no PostgreSQL: por isso cada um
-- vem precedido de DROP CONSTRAINT IF EXISTS (rodar duas vezes não quebra).
-- Índices usam CREATE UNIQUE INDEX IF NOT EXISTS.
--
-- CONVIVÊNCIA COM ddl-auto=update (confirmado no código):
--   * O update do Hibernate só CRIA o que falta (tabela, coluna e as
--     FK/unique declaradas nas entities). Ele não altera a nulabilidade de
--     coluna existente, não apaga constraint e não mexe em CHECK ou índice
--     que não conhece. Então nada disto é desfeito quando o back reinicia.
--   * Nenhuma entity declara estas regras (não há @Column(unique/nullable)
--     nesses campos), então o Hibernate nunca tenta criar uma cópia com
--     outro nome. Não coloque @Column(unique = true) no email de Cliente:
--     criaria uma segunda regra, sensível a maiúsculas.
--   * Todo INSERT/UPDATE do Java já respeita as regras: a planilha
--     (ClienteImportacaoDTO) e o cadastro manual (ClienteDTO) exigem os
--     mesmos campos, segmento/nível/UF saem padronizados, contrato
--     duplicado vira 409 no ContratoService e na importação é pulado, e
--     serviço é buscado por nome ignorando maiúsculas antes de criar.
--   * Se algo furar a regra do Java, o banco recusa e o back responde
--     409 "Operação viola a integridade dos dados" (GlobalExceptionHandler).
--   * Os testes usam H2 com create-drop: lá estas regras não existem e
--     os testes continuam cobrindo as do Java.
--   * O client precisa estar em UTF-8 (acentos da lista de segmentos).
-- =====================================================================

-- 4.0 Conferências (só leitura). Com as tabelas vazias, tudo volta 0/vazio.
--     Se rodar com dados, cada linha diferente de 0 bloqueia o comando
--     correspondente do 4.1.
SELECT 'clientes com campo obrigatório vazio' AS conferencia, count(*) AS qtd FROM clientes
 WHERE codigo IS NULL OR email IS NULL OR consultor_id IS NULL OR segmento IS NULL
    OR nivel IS NULL OR faturamento_anual IS NULL OR data_contratacao IS NULL
UNION ALL SELECT 'nivel fora de A/B/C', count(*) FROM clientes WHERE nivel NOT IN ('A', 'B', 'C')
UNION ALL SELECT 'faturamento <= 0', count(*) FROM clientes WHERE faturamento_anual <= 0
UNION ALL SELECT 'uf fora do formato', count(*) FROM clientes WHERE uf !~ '^[A-Z]{2}$'
UNION ALL SELECT 'segmento fora da lista', count(*) FROM clientes
 WHERE segmento NOT IN ('Indústria', 'Comércio', 'Serviços', 'Saúde', 'Educação', 'Tecnologia')
UNION ALL SELECT 'contrato com valor negativo', count(*) FROM contratos WHERE valor < 0
UNION ALL SELECT 'e-mails de cliente repetidos', count(*) FROM (
    SELECT 1 FROM clientes WHERE email IS NOT NULL GROUP BY lower(email) HAVING count(*) > 1) d
UNION ALL SELECT 'contratos repetidos (cliente + serviço)', count(*) FROM (
    SELECT 1 FROM contratos GROUP BY cliente_id, servico_id HAVING count(*) > 1) d
UNION ALL SELECT 'serviços com nome repetido', count(*) FROM (
    SELECT 1 FROM servicos GROUP BY lower(nome) HAVING count(*) > 1) d;

-- 4.1 As regras, numa transação só: ou entram todas, ou nenhuma.
BEGIN;

-- Trava: este bloco foi feito para rodar com clientes e contratos vazias.
-- (Também impede que rodar o arquivo inteiro de uma vez aplique as regras
-- antes da limpeza ter COMMIT.)
DO $$
BEGIN
  IF EXISTS (SELECT 1 FROM clientes) OR EXISTS (SELECT 1 FROM contratos) THEN
    RAISE EXCEPTION 'Rode o Bloco 4 com clientes e contratos vazias (logo depois do COMMIT da limpeza). Nada foi alterado.';
  END IF;
END $$;

-- A1: e-mail único (o back grava sempre trim + minúsculo).
CREATE UNIQUE INDEX IF NOT EXISTS ux_clientes_email_lower ON clientes (lower(email));

-- A3: valores aceitos (os mesmos do ClienteImportacaoDTO e do ClienteDTO).
ALTER TABLE clientes DROP CONSTRAINT IF EXISTS ck_clientes_nivel;
ALTER TABLE clientes ADD CONSTRAINT ck_clientes_nivel CHECK (nivel IN ('A', 'B', 'C'));

ALTER TABLE clientes DROP CONSTRAINT IF EXISTS ck_clientes_faturamento_positivo;
ALTER TABLE clientes ADD CONSTRAINT ck_clientes_faturamento_positivo CHECK (faturamento_anual > 0);

ALTER TABLE clientes DROP CONSTRAINT IF EXISTS ck_clientes_uf_formato;
ALTER TABLE clientes ADD CONSTRAINT ck_clientes_uf_formato CHECK (uf ~ '^[A-Z]{2}$');

ALTER TABLE clientes DROP CONSTRAINT IF EXISTS ck_clientes_segmento;
ALTER TABLE clientes ADD CONSTRAINT ck_clientes_segmento
  CHECK (segmento IN ('Indústria', 'Comércio', 'Serviços', 'Saúde', 'Educação', 'Tecnologia'));

ALTER TABLE contratos DROP CONSTRAINT IF EXISTS ck_contratos_valor_nao_negativo;
ALTER TABLE contratos ADD CONSTRAINT ck_contratos_valor_nao_negativo CHECK (valor >= 0);

-- A3: colunas obrigatórias (SET NOT NULL já é idempotente). cidade e uf continuam opcionais.
ALTER TABLE clientes
  ALTER COLUMN codigo            SET NOT NULL,
  ALTER COLUMN email             SET NOT NULL,
  ALTER COLUMN consultor_id      SET NOT NULL,
  ALTER COLUMN segmento          SET NOT NULL,
  ALTER COLUMN nivel             SET NOT NULL,
  ALTER COLUMN faturamento_anual SET NOT NULL,
  ALTER COLUMN data_contratacao  SET NOT NULL;

-- B1: um contrato por serviço para cada cliente.
ALTER TABLE contratos DROP CONSTRAINT IF EXISTS uq_contratos_cliente_servico;
ALTER TABLE contratos ADD CONSTRAINT uq_contratos_cliente_servico UNIQUE (cliente_id, servico_id);

-- B2: nome de serviço único, sem diferenciar maiúsculas.
CREATE UNIQUE INDEX IF NOT EXISTS ux_servicos_nome_lower ON servicos (lower(nome));

COMMIT;

-- 4.2 Conferência: as 7 constraints e os 2 índices têm que aparecer.
SELECT conrelid::regclass::text AS tabela, conname::text AS nome, pg_get_constraintdef(oid) AS definicao
  FROM pg_constraint
 WHERE conname IN ('ck_clientes_nivel', 'ck_clientes_faturamento_positivo', 'ck_clientes_uf_formato',
                   'ck_clientes_segmento', 'ck_contratos_valor_nao_negativo', 'uq_contratos_cliente_servico')
UNION ALL
SELECT tablename::text, indexname::text, indexdef
  FROM pg_indexes
 WHERE indexname IN ('ux_clientes_email_lower', 'ux_servicos_nome_lower')
 ORDER BY 1, 2;

SELECT column_name, is_nullable
  FROM information_schema.columns
 WHERE table_name = 'clientes'
 ORDER BY ordinal_position;

-- Para desfazer o Bloco 4 (se precisar):
-- DROP INDEX IF EXISTS ux_clientes_email_lower, ux_servicos_nome_lower;
-- ALTER TABLE clientes DROP CONSTRAINT IF EXISTS ck_clientes_nivel,
--   DROP CONSTRAINT IF EXISTS ck_clientes_faturamento_positivo,
--   DROP CONSTRAINT IF EXISTS ck_clientes_uf_formato,
--   DROP CONSTRAINT IF EXISTS ck_clientes_segmento;
-- ALTER TABLE contratos DROP CONSTRAINT IF EXISTS ck_contratos_valor_nao_negativo,
--   DROP CONSTRAINT IF EXISTS uq_contratos_cliente_servico;
-- ALTER TABLE clientes ALTER COLUMN codigo DROP NOT NULL, ALTER COLUMN email DROP NOT NULL,
--   ALTER COLUMN consultor_id DROP NOT NULL, ALTER COLUMN segmento DROP NOT NULL,
--   ALTER COLUMN nivel DROP NOT NULL, ALTER COLUMN faturamento_anual DROP NOT NULL,
--   ALTER COLUMN data_contratacao DROP NOT NULL;
