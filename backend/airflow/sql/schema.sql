-- One row per uploaded file.
CREATE TABLE IF NOT EXISTS revisions (
    id          integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    label       text NOT NULL UNIQUE,
    filename    text NOT NULL,
    columns     jsonb NOT NULL,          -- which Excel column was used for what
    units       jsonb NOT NULL,
    imported_at timestamptz NOT NULL DEFAULT now()
);

-- One row per room per revision: exactly what the file said, in ft2 and cfm.
CREATE TABLE IF NOT EXISTS room_revisions (
    id             integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    revision_id    integer NOT NULL REFERENCES revisions ON DELETE CASCADE,
    source_row     integer NOT NULL,
    room_number    text NOT NULL,
    room_name      text NOT NULL,
    floor          text NOT NULL,
    room_type      text,
    area_ft2       double precision,
    people         double precision,
    design_cfm     double precision,
    ez             double precision,
    sources        jsonb NOT NULL,       -- raw value and cell address of each input
    import_reasons jsonb NOT NULL,
    UNIQUE (revision_id, source_row)     -- not room_number: files do contain duplicates
);
CREATE INDEX IF NOT EXISTS room_revisions_number ON room_revisions (lower(room_number));

-- What the tool concluded. Can always be deleted and rebuilt from room_revisions.
CREATE TABLE IF NOT EXISTS results (
    room_revision_id integer PRIMARY KEY REFERENCES room_revisions ON DELETE CASCADE,
    status           text NOT NULL CHECK (status IN ('pass', 'fail', 'cant_tell')),
    required_cfm     double precision,
    reasons          jsonb NOT NULL,
    steps            jsonb NOT NULL,
    assumptions      jsonb NOT NULL,
    calc_version     text NOT NULL       -- changes whenever rates.json or limits.json change
);

CREATE TABLE IF NOT EXISTS import_issues (
    id          integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    revision_id integer NOT NULL REFERENCES revisions ON DELETE CASCADE,
    source_row  integer,
    room_number text NOT NULL,
    code        text NOT NULL,
    message     text NOT NULL
);
CREATE INDEX IF NOT EXISTS import_issues_revision ON import_issues (revision_id);
