-- Initial PostgreSQL schema; app currently creates this schema on first startup.
CREATE TABLE IF NOT EXISTS records (
  id VARCHAR(64) PRIMARY KEY, kind VARCHAR(32) NOT NULL,
  task_id VARCHAR(64) NOT NULL DEFAULT '', scope VARCHAR(64) NOT NULL DEFAULT 'default',
  data TEXT NOT NULL, created_at TIMESTAMPTZ NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_records_kind ON records(kind);
CREATE INDEX IF NOT EXISTS ix_records_task_id ON records(task_id);
CREATE INDEX IF NOT EXISTS ix_records_scope ON records(scope);
CREATE INDEX IF NOT EXISTS ix_records_scope_kind_created ON records(scope,kind,created_at);
