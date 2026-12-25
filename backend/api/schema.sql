CREATE TABLE IF NOT EXISTS model_versions (
    version       text PRIMARY KEY,
    sha256        text NOT NULL UNIQUE,
    family        text NOT NULL,
    card          jsonb NOT NULL,
    registered_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS predictions (
    id                    bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    created_at            timestamptz NOT NULL DEFAULT now(),
    model_version         text NOT NULL REFERENCES model_versions,
    source                text NOT NULL CHECK (source IN ('form', 'file', 'device')),
    device                text CHECK ((device IS NOT NULL) = (source = 'device')),
    air_temperature_k     double precision NOT NULL,
    process_temperature_k double precision NOT NULL,
    rotational_speed_rpm  double precision NOT NULL,
    torque_nm             double precision NOT NULL,
    tool_wear_min         double precision NOT NULL,
    score                 double precision NOT NULL CHECK (score BETWEEN 0 AND 1),
    risk                  text NOT NULL CHECK (risk IN ('low', 'elevated', 'high')),
    -- Measurements outside of what the model saw in training. Its answer means less there.
    outside_range         text[] NOT NULL
);

CREATE INDEX IF NOT EXISTS predictions_of_a_device ON predictions (device, id DESC) WHERE device IS NOT NULL;
