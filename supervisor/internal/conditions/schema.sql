-- ratekeeper conditions database (PostgreSQL 14 or later).
--
-- Append-only: triggers reject every UPDATE and DELETE, and an IOV must
-- start after the run's last one. The rules live in the database so that no
-- client, buggy or not, can rewrite history.

CREATE TABLE IF NOT EXISTS runs (
    run          BIGINT PRIMARY KEY,
    started_at   TIMESTAMPTZ NOT NULL,
    config_hash  TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS menus (
    menu_key         TEXT PRIMARY KEY,  -- content hash of the menu description
    model_spec_hash  TEXT NOT NULL,
    threshold        BIGINT NOT NULL CHECK (threshold >= 0 AND threshold < 4294967296),
    enabled          BOOLEAN NOT NULL,
    safe             BOOLEAN NOT NULL
);

CREATE TABLE IF NOT EXISTS iovs (
    run                     BIGINT NOT NULL REFERENCES runs (run),
    since_ls                BIGINT NOT NULL CHECK (since_ls >= 0),
    menu_key                TEXT NOT NULL REFERENCES menus (menu_key),
    reason                  TEXT NOT NULL,
    previous_error_percent  DOUBLE PRECISION NOT NULL,
    recorded_at             TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (run, since_ls)
);

CREATE TABLE IF NOT EXISTS lumis (
    run                BIGINT NOT NULL REFERENCES runs (run),
    ls                 BIGINT NOT NULL,
    events             BIGINT NOT NULL,
    accepts            BIGINT NOT NULL CHECK (accepts <= events),
    applied_threshold  BIGINT NOT NULL,
    recorded_at        TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (run, ls)
);

CREATE TABLE IF NOT EXISTS alarms (
    id           BIGSERIAL PRIMARY KEY,
    run          BIGINT NOT NULL,
    ls           BIGINT NOT NULL,
    kind         TEXT NOT NULL,
    detail       TEXT NOT NULL,
    recorded_at  TIMESTAMPTZ NOT NULL
);

CREATE TABLE IF NOT EXISTS overrides (
    id           BIGSERIAL PRIMARY KEY,
    run          BIGINT NOT NULL,
    ls           BIGINT NOT NULL,
    requested    BIGINT NOT NULL,
    accepted     BOOLEAN NOT NULL,
    reason       TEXT NOT NULL,
    recorded_at  TIMESTAMPTZ NOT NULL
);

CREATE OR REPLACE FUNCTION ratekeeper_append_only() RETURNS trigger AS $$
BEGIN
    RAISE EXCEPTION 'conditions are append-only: % on % is not allowed', TG_OP, TG_TABLE_NAME
        USING ERRCODE = 'integrity_constraint_violation';
END
$$ LANGUAGE plpgsql;

CREATE OR REPLACE FUNCTION ratekeeper_iov_order() RETURNS trigger AS $$
BEGIN
    IF EXISTS (SELECT 1 FROM iovs WHERE run = NEW.run AND since_ls >= NEW.since_ls) THEN
        RAISE EXCEPTION 'IOV for run % since % does not start after the previous one', NEW.run, NEW.since_ls
            USING ERRCODE = 'check_violation';
    END IF;
    RETURN NEW;
END
$$ LANGUAGE plpgsql;

CREATE OR REPLACE TRIGGER iovs_order BEFORE INSERT ON iovs
    FOR EACH ROW EXECUTE FUNCTION ratekeeper_iov_order();

CREATE OR REPLACE TRIGGER runs_append_only BEFORE UPDATE OR DELETE ON runs
    FOR EACH ROW EXECUTE FUNCTION ratekeeper_append_only();
CREATE OR REPLACE TRIGGER menus_append_only BEFORE UPDATE OR DELETE ON menus
    FOR EACH ROW EXECUTE FUNCTION ratekeeper_append_only();
CREATE OR REPLACE TRIGGER iovs_append_only BEFORE UPDATE OR DELETE ON iovs
    FOR EACH ROW EXECUTE FUNCTION ratekeeper_append_only();
CREATE OR REPLACE TRIGGER lumis_append_only BEFORE UPDATE OR DELETE ON lumis
    FOR EACH ROW EXECUTE FUNCTION ratekeeper_append_only();
CREATE OR REPLACE TRIGGER alarms_append_only BEFORE UPDATE OR DELETE ON alarms
    FOR EACH ROW EXECUTE FUNCTION ratekeeper_append_only();
CREATE OR REPLACE TRIGGER overrides_append_only BEFORE UPDATE OR DELETE ON overrides
    FOR EACH ROW EXECUTE FUNCTION ratekeeper_append_only();

-- Row triggers do not fire on TRUNCATE, so each table also gets a statement
-- trigger that refuses it.
CREATE OR REPLACE TRIGGER runs_no_truncate BEFORE TRUNCATE ON runs
    FOR EACH STATEMENT EXECUTE FUNCTION ratekeeper_append_only();
CREATE OR REPLACE TRIGGER menus_no_truncate BEFORE TRUNCATE ON menus
    FOR EACH STATEMENT EXECUTE FUNCTION ratekeeper_append_only();
CREATE OR REPLACE TRIGGER iovs_no_truncate BEFORE TRUNCATE ON iovs
    FOR EACH STATEMENT EXECUTE FUNCTION ratekeeper_append_only();
CREATE OR REPLACE TRIGGER lumis_no_truncate BEFORE TRUNCATE ON lumis
    FOR EACH STATEMENT EXECUTE FUNCTION ratekeeper_append_only();
CREATE OR REPLACE TRIGGER alarms_no_truncate BEFORE TRUNCATE ON alarms
    FOR EACH STATEMENT EXECUTE FUNCTION ratekeeper_append_only();
CREATE OR REPLACE TRIGGER overrides_no_truncate BEFORE TRUNCATE ON overrides
    FOR EACH STATEMENT EXECUTE FUNCTION ratekeeper_append_only();
