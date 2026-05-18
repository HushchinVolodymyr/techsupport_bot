-- PostgreSQL schema for TechSupport Bot
-- Run once: psql -U postgres -f schema.sql

CREATE TABLE IF NOT EXISTS onu_states (
    onu_id          VARCHAR(32)      PRIMARY KEY,
    onu_state       VARCHAR(10)      NOT NULL DEFAULT 'ready'
                                     CHECK (onu_state IN ('ready', 'offline')),
    phase_state     VARCHAR(10)      NOT NULL DEFAULT 'working'
                                     CHECK (phase_state IN ('working', 'standby')),
    mac_count       SMALLINT         NOT NULL DEFAULT 1,
    speed_status    VARCHAR(12)      NOT NULL DEFAULT 'full-1000'
                                     CHECK (speed_status IN ('full-1000', 'full-100', 'full-10')),
    rx_power_dbm    DOUBLE PRECISION NOT NULL DEFAULT -25.0,
    input_rate_pps  INTEGER          NOT NULL DEFAULT 100,
    output_rate_pps INTEGER          NOT NULL DEFAULT 200,
    last_event      VARCHAR(64),
    updated_at      TIMESTAMPTZ      NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS clients (
    id              SERIAL           PRIMARY KEY,
    contract_number VARCHAR(32)      NOT NULL UNIQUE,
    address         VARCHAR(255)     NOT NULL,
    full_name       VARCHAR(128)     NOT NULL,
    balance         NUMERIC(10,2)    NOT NULL DEFAULT 0.00,
    status          VARCHAR(12)      NOT NULL DEFAULT 'active'
                                     CHECK (status IN ('active', 'frozen', 'suspended', 'blocked')),
    tariff_speed    SMALLINT         NOT NULL DEFAULT 100,
    monthly_fee     NUMERIC(10,2)    NOT NULL DEFAULT 150.00,
    onu_id          VARCHAR(32)      REFERENCES onu_states(onu_id)
);

CREATE TABLE IF NOT EXISTS tickets (
    id              SERIAL           PRIMARY KEY,
    client_id       INTEGER          NOT NULL REFERENCES clients(id),
    issue_type      VARCHAR(15)      NOT NULL
                                     CHECK (issue_type IN ('no_internet', 'low_speed', 'other')),
    status          VARCHAR(10)      NOT NULL DEFAULT 'open'
                                     CHECK (status IN ('open', 'closed')),
    diagnostic_json TEXT,
    created_at      TIMESTAMPTZ      NOT NULL DEFAULT NOW(),
    closed_at       TIMESTAMPTZ
);

CREATE TABLE IF NOT EXISTS diagnostic_sessions (
    id               SERIAL          PRIMARY KEY,
    telegram_user_id BIGINT          NOT NULL,
    client_id        INTEGER         NOT NULL REFERENCES clients(id),
    issue_type       VARCHAR(15)     NOT NULL
                                     CHECK (issue_type IN ('no_internet', 'low_speed')),
    result_hash      CHAR(64)        NOT NULL,
    run_count        SMALLINT        NOT NULL DEFAULT 1,
    last_run_at      TIMESTAMPTZ     NOT NULL DEFAULT NOW(),
    UNIQUE (telegram_user_id, issue_type)
);

-- Seed ONU states
INSERT INTO onu_states
    (onu_id, onu_state, phase_state, mac_count, speed_status, rx_power_dbm, input_rate_pps, output_rate_pps, last_event)
VALUES
    ('gpon-onu_1/1/1:1', 'ready',   'working', 1, 'full-1000', -25.372,  43,  173, NULL),
    ('gpon-onu_1/1/1:2', 'offline', 'standby', 0, 'full-100',  -33.100,   0,    0, 'LOSi'),
    ('gpon-onu_1/1/2:1', 'ready',   'working', 2, 'full-100',  -28.000,   0,    0, 'DyingGasp'),
    ('gpon-onu_1/1/2:2', 'ready',   'working', 0, 'full-10',   -26.500, 200,  150, NULL),
    ('gpon-onu_1/1/3:1', 'ready',   'working', 1, 'full-100',  -25.000,  10,   20, NULL)
ON CONFLICT (onu_id) DO NOTHING;

-- Seed clients
INSERT INTO clients
    (contract_number, address, full_name, balance, status, tariff_speed, monthly_fee, onu_id)
VALUES
    ('100001', 'вул. Шевченка 1, кв. 5',      'Іваненко Іван Іванович',        150.00, 'active',    100, 150.00, 'gpon-onu_1/1/1:1'),
    ('100002', 'вул. Лесі Українки 22',        'Петренко Олена Миколаївна',     -50.00, 'active',    200, 200.00, 'gpon-onu_1/1/1:2'),
    ('100003', 'пр. Незалежності 7, кв. 3',    'Коваленко Сергій Вікторович',     0.00, 'frozen',    100, 150.00, 'gpon-onu_1/1/2:1'),
    ('100004', 'вул. Садова 14',               'Мельник Тетяна Олексіївна',     300.00, 'active',    500, 250.00, 'gpon-onu_1/1/2:2'),
    ('100005', 'вул. Центральна 3, кв. 11',    'Бондаренко Дмитро Павлович',    200.00, 'active',    100, 150.00, 'gpon-onu_1/1/3:1')
ON CONFLICT (contract_number) DO NOTHING;
