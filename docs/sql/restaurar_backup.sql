-- =====================================================================
-- restaurar_backup.sql
-- Volta os dados de clientes a partir das tabelas backup_2811_* criadas
-- no Bloco 1 de limpeza_opcao_a.sql. Não toca em usuarios nem em
-- redefinicoes_senha.
--
-- O que faz:
--   1. Confere se os backups existem.
--   2. Apaga o que entrou depois da limpeza (por exemplo, a planilha
--      reimportada), na mesma ordem das FKs.
--   3. Reinsere o backup, na ordem inversa das FKs.
--   4. Acerta as sequences para MAX(id) + 1.
--   5. Confere e termina com ROLLBACK (troque por COMMIT depois de conferir).
--
-- Cuidados:
--   * Rode com o app sem uso, na mesma conexão, bloco por bloco.
--   * Se o Bloco 4 de limpeza_opcao_a.sql já rodou, os dados antigos do
--     backup podem não respeitar as regras novas (cliente sem segmento,
--     e-mail repetido, contrato duplicado...) e o INSERT falha. Nesse caso,
--     rode antes os comandos "Para desfazer o Bloco 4" do fim daquele
--     arquivo. A transação inteira é desfeita, então nada fica pela metade.
--   * Se alguém criou depois da limpeza um consultor com o mesmo e-mail de
--     um consultor do backup, o INSERT de consultores falha (UNIQUE em
--     email). Resolva esse consultor à mão e rode de novo.
--   * INSERT ... SELECT * depende da mesma ordem de colunas. Se um deploy
--     acrescentou coluna depois do backup, troque o * pela lista de colunas.
-- =====================================================================


-- =====================================================================
-- PASSO 1: CONFERÊNCIA (só leitura)
-- =====================================================================

-- 1.1 Os 8 backups precisam existir. Se faltar algum, a consulta aborta.
DO $$
DECLARE
  t text;
BEGIN
  FOREACH t IN ARRAY ARRAY['clientes', 'contratos', 'insights', 'telemetrias', 'importacoes',
                           'estatistica_lote', 'consultores', 'servicos'] LOOP
    IF to_regclass('backup_2811_' || t) IS NULL THEN
      RAISE EXCEPTION 'Backup backup_2811_% não existe: não dá para restaurar.', t;
    END IF;
  END LOOP;
  RAISE NOTICE 'Os 8 backups existem.';
END $$;

-- 1.2 Linhas atuais x linhas no backup.
SELECT 'clientes' AS tabela, (SELECT count(*) FROM clientes) AS agora, (SELECT count(*) FROM backup_2811_clientes) AS backup
UNION ALL SELECT 'contratos',        (SELECT count(*) FROM contratos),        (SELECT count(*) FROM backup_2811_contratos)
UNION ALL SELECT 'insights',         (SELECT count(*) FROM insights),         (SELECT count(*) FROM backup_2811_insights)
UNION ALL SELECT 'telemetrias',      (SELECT count(*) FROM telemetrias),      (SELECT count(*) FROM backup_2811_telemetrias)
UNION ALL SELECT 'importacoes',      (SELECT count(*) FROM importacoes),      (SELECT count(*) FROM backup_2811_importacoes)
UNION ALL SELECT 'estatistica_lote', (SELECT count(*) FROM estatistica_lote), (SELECT count(*) FROM backup_2811_estatistica_lote)
UNION ALL SELECT 'consultores',      (SELECT count(*) FROM consultores),      (SELECT count(*) FROM backup_2811_consultores)
UNION ALL SELECT 'servicos',         (SELECT count(*) FROM servicos),         (SELECT count(*) FROM backup_2811_servicos)
UNION ALL SELECT 'usuarios (não muda)', (SELECT count(*) FROM usuarios), NULL;

-- 1.3 Guarda a "foto" de usuarios para a conferência final.
DROP TABLE IF EXISTS pg_temp.conf_restauracao_2811;
CREATE TEMP TABLE conf_restauracao_2811 AS
SELECT (SELECT count(*) FROM usuarios)           AS usuarios,
       (SELECT count(*) FROM redefinicoes_senha) AS redefinicoes;


-- =====================================================================
-- PASSO 2 A 4: RESTAURAÇÃO (dentro de uma transação)
-- =====================================================================

BEGIN;

-- 2. Trava: um consultor, serviço ou telemetria que ficou na limpeza e
--    tem o mesmo id de uma linha do backup precisa ser a MESMA linha. Se
--    não for, a restauração religaria clientes ao registro errado.
DO $$
BEGIN
  IF EXISTS (SELECT 1 FROM consultores c JOIN backup_2811_consultores b USING (id)
              WHERE c.nome IS DISTINCT FROM b.nome
                AND NOT (c.email IS NULL AND c.senha IS NULL AND c.matricula IS NULL)) THEN
    RAISE EXCEPTION 'Há consultor novo usando id do backup. Confira consultores antes de restaurar.';
  END IF;
  IF EXISTS (SELECT 1 FROM servicos s JOIN backup_2811_servicos b USING (id)
              WHERE s.nome IS DISTINCT FROM b.nome AND s.categoria IS NOT NULL) THEN
    RAISE EXCEPTION 'Há serviço novo usando id do backup. Confira servicos antes de restaurar.';
  END IF;
  IF EXISTS (SELECT 1 FROM telemetrias t JOIN backup_2811_telemetrias b USING (id)
              WHERE t.evento IS DISTINCT FROM b.evento OR t.data_hora IS DISTINCT FROM b.data_hora) THEN
    RAISE EXCEPTION 'Há telemetria nova usando id do backup. Confira telemetrias antes de restaurar.';
  END IF;
END $$;

-- 2.1 Apaga o que entrou depois da limpeza (mesma ordem da limpeza).
DELETE FROM insights;
DELETE FROM telemetrias WHERE cliente_id IS NOT NULL;
DELETE FROM contratos;
DELETE FROM clientes;
DELETE FROM consultores WHERE email IS NULL AND senha IS NULL AND matricula IS NULL;
DELETE FROM servicos    WHERE categoria IS NULL;
DELETE FROM estatistica_lote;
DELETE FROM importacoes;

-- 3. Reinsere o backup: primeiro quem é apontado, depois quem aponta.
--    ON CONFLICT (id) DO NOTHING nas tabelas que guardaram linhas na limpeza
--    (consultores e serviços com login/categoria, telemetrias sem cliente).
INSERT INTO servicos         SELECT * FROM backup_2811_servicos    ON CONFLICT (id) DO NOTHING;
INSERT INTO consultores      SELECT * FROM backup_2811_consultores ON CONFLICT (id) DO NOTHING;
INSERT INTO clientes         SELECT * FROM backup_2811_clientes;
INSERT INTO contratos        SELECT * FROM backup_2811_contratos;
INSERT INTO insights         SELECT * FROM backup_2811_insights;
INSERT INTO telemetrias      SELECT * FROM backup_2811_telemetrias ON CONFLICT (id) DO NOTHING;
INSERT INTO importacoes      SELECT * FROM backup_2811_importacoes;
INSERT INTO estatistica_lote SELECT * FROM backup_2811_estatistica_lote;

-- 4. Sequences em MAX(id) + 1, para o próximo cadastro não repetir um id
--    restaurado. ALTER ... RESTART é transacional (some no ROLLBACK).
DO $$
DECLARE
  t           text;
  proximo     bigint;
  eh_identity boolean;
  sequencia   text;
BEGIN
  FOREACH t IN ARRAY ARRAY['clientes', 'contratos', 'insights', 'telemetrias', 'importacoes',
                           'estatistica_lote', 'consultores', 'servicos'] LOOP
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
-- PASSO 5: CONFERÊNCIA (ainda dentro da transação)
-- =====================================================================

-- 5.1 Linhas restauradas x backup. Nas tabelas sem ON CONFLICT, "agora"
--     tem que ser igual a "backup". Em consultores, servicos e telemetrias,
--     "agora" pode ser maior (linhas criadas depois da limpeza que ficaram).
SELECT 'clientes' AS tabela, (SELECT count(*) FROM clientes) AS agora, (SELECT count(*) FROM backup_2811_clientes) AS backup
UNION ALL SELECT 'contratos',        (SELECT count(*) FROM contratos),        (SELECT count(*) FROM backup_2811_contratos)
UNION ALL SELECT 'insights',         (SELECT count(*) FROM insights),         (SELECT count(*) FROM backup_2811_insights)
UNION ALL SELECT 'telemetrias',      (SELECT count(*) FROM telemetrias),      (SELECT count(*) FROM backup_2811_telemetrias)
UNION ALL SELECT 'importacoes',      (SELECT count(*) FROM importacoes),      (SELECT count(*) FROM backup_2811_importacoes)
UNION ALL SELECT 'estatistica_lote', (SELECT count(*) FROM estatistica_lote), (SELECT count(*) FROM backup_2811_estatistica_lote)
UNION ALL SELECT 'consultores',      (SELECT count(*) FROM consultores),      (SELECT count(*) FROM backup_2811_consultores)
UNION ALL SELECT 'servicos',         (SELECT count(*) FROM servicos),         (SELECT count(*) FROM backup_2811_servicos);

-- 5.2 Trava: usuarios não pode ter mudado; clientes do backup têm que estar todos lá.
DO $$
DECLARE
  antes record;
BEGIN
  SELECT * INTO antes FROM conf_restauracao_2811;
  IF (SELECT count(*) FROM usuarios) <> antes.usuarios
     OR (SELECT count(*) FROM redefinicoes_senha) <> antes.redefinicoes THEN
    RAISE EXCEPTION 'usuarios ou redefinicoes_senha mudaram: NÃO dê COMMIT.';
  END IF;
  IF EXISTS (SELECT id FROM backup_2811_clientes EXCEPT SELECT id FROM clientes)
     OR EXISTS (SELECT id FROM backup_2811_consultores EXCEPT SELECT id FROM consultores)
     OR EXISTS (SELECT id FROM backup_2811_servicos EXCEPT SELECT id FROM servicos) THEN
    RAISE EXCEPTION 'Faltam linhas do backup: NÃO dê COMMIT.';
  END IF;
  RAISE NOTICE 'Restauração conferida: usuarios intactos (% linhas).', antes.usuarios;
END $$;

ROLLBACK;
-- ^ De propósito: a primeira rodada é só um ensaio. Depois de conferir,
--   rode de novo do BEGIN até aqui trocando ROLLBACK por COMMIT.


-- =====================================================================
-- DEPOIS DE TUDO CERTO (opcional): apagar os backups.
-- Só quando tiver certeza de que não vai mais precisar deles.
-- =====================================================================
-- DROP TABLE backup_2811_clientes, backup_2811_contratos, backup_2811_insights,
--            backup_2811_telemetrias, backup_2811_importacoes, backup_2811_estatistica_lote,
--            backup_2811_consultores, backup_2811_servicos;
