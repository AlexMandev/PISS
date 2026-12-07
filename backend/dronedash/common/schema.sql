CREATE EXTENSION IF NOT EXISTS postgis;

CREATE TABLE IF NOT EXISTS data_sources (
    key          text PRIMARY KEY,
    name         text NOT NULL,
    url          text,
    licence      text,
    attribution  text,
    max_age_h    real,
    last_attempt timestamptz,
    last_success timestamptz,
    status       text NOT NULL DEFAULT 'pending',
    message      text,
    records      integer
);

CREATE TABLE IF NOT EXISTS data_quality (
    id          serial PRIMARY KEY,
    source      text NOT NULL,
    object_id   text NOT NULL,
    issue       text NOT NULL,
    action      text NOT NULL,
    detected_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (source, object_id, issue)
);

CREATE TABLE IF NOT EXISTS boundary (
    id   integer PRIMARY KEY,
    name text NOT NULL,
    geom geometry(MultiPolygon, 4326) NOT NULL
);

CREATE TABLE IF NOT EXISTS districts (
    id         serial PRIMARY KEY,
    osm_id     bigint UNIQUE NOT NULL,
    name       text NOT NULL,
    population integer NOT NULL DEFAULT 0,
    geom       geometry(MultiPolygon, 4326) NOT NULL
);
CREATE INDEX IF NOT EXISTS districts_geom_idx ON districts USING gist (geom);

CREATE TABLE IF NOT EXISTS pharmacies (
    id     serial PRIMARY KEY,
    osm_id text UNIQUE NOT NULL,
    name   text,
    geom   geometry(Point, 4326) NOT NULL
);
CREATE INDEX IF NOT EXISTS pharmacies_geom_idx ON pharmacies USING gist (geom);

CREATE TABLE IF NOT EXISTS restaurants (
    id      serial PRIMARY KEY,
    osm_id  text UNIQUE NOT NULL,
    name    text,
    amenity text NOT NULL,
    geom    geometry(Point, 4326) NOT NULL
);
CREATE INDEX IF NOT EXISTS restaurants_geom_idx ON restaurants USING gist (geom);

CREATE TABLE IF NOT EXISTS buildings (
    id          bigserial PRIMARY KEY,
    osm_id      text UNIQUE NOT NULL,
    kind        text NOT NULL,
    residential boolean NOT NULL,
    geom        geometry(Point, 4326) NOT NULL
);
CREATE INDEX IF NOT EXISTS buildings_geom_idx ON buildings USING gist (geom);

CREATE TABLE IF NOT EXISTS residential_areas (
    id     serial PRIMARY KEY,
    osm_id text UNIQUE NOT NULL,
    geom   geometry(MultiPolygon, 4326) NOT NULL
);
CREATE INDEX IF NOT EXISTS residential_areas_geom_idx ON residential_areas USING gist (geom);

CREATE TABLE IF NOT EXISTS road_nodes (
    id   bigint PRIMARY KEY,
    geom geometry(Point, 4326) NOT NULL
);

CREATE TABLE IF NOT EXISTS road_edges (
    id        bigserial PRIMARY KEY,
    u         bigint NOT NULL,
    v         bigint NOT NULL,
    length_m  real NOT NULL,
    speed_kph real NOT NULL,
    highway   text,
    geom      geometry(LineString, 4326)
);

CREATE TABLE IF NOT EXISTS population (
    id         serial PRIMARY KEY,
    grd_id     text UNIQUE NOT NULL,
    population integer NOT NULL,
    geom       geometry(Polygon, 4326) NOT NULL
);
CREATE INDEX IF NOT EXISTS population_geom_idx ON population USING gist (geom);

CREATE TABLE IF NOT EXISTS demand_cells (
    id          serial PRIMARY KEY,
    population  real NOT NULL,
    district_id integer REFERENCES districts (id) ON DELETE SET NULL,
    geom        geometry(Point, 4326) NOT NULL
);

CREATE TABLE IF NOT EXISTS geozones (
    id           serial PRIMARY KEY,
    zone_code    text UNIQUE NOT NULL,
    name         text,
    restriction  text NOT NULL,
    purpose      text,
    lower_m      real,
    upper_m      real,
    is_permanent boolean,
    is_no_fly    boolean NOT NULL,
    message      text,
    source       text NOT NULL,
    geom         geometry(MultiPolygon, 4326) NOT NULL
);
CREATE INDEX IF NOT EXISTS geozones_geom_idx ON geozones USING gist (geom);

CREATE TABLE IF NOT EXISTS scenarios (
    id          serial PRIMARY KEY,
    name        text NOT NULL,
    description text NOT NULL DEFAULT '',
    is_baseline boolean NOT NULL DEFAULT false,
    status      text NOT NULL DEFAULT 'draft',
    error       text,
    params      jsonb NOT NULL,
    created_at  timestamptz NOT NULL DEFAULT now(),
    updated_at  timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS hubs (
    id          serial PRIMARY KEY,
    scenario_id integer NOT NULL REFERENCES scenarios (id) ON DELETE CASCADE,
    code        text NOT NULL,
    name        text NOT NULL,
    drones      integer NOT NULL CHECK (drones >= 0),
    geom        geometry(Point, 4326) NOT NULL,
    UNIQUE (scenario_id, code)
);
CREATE INDEX IF NOT EXISTS hubs_geom_idx ON hubs USING gist (geom);

CREATE TABLE IF NOT EXISTS lockers (
    id          serial PRIMARY KEY,
    scenario_id integer NOT NULL REFERENCES scenarios (id) ON DELETE CASCADE,
    code        text NOT NULL,
    name        text NOT NULL,
    geom        geometry(Point, 4326) NOT NULL,
    UNIQUE (scenario_id, code)
);
CREATE INDEX IF NOT EXISTS lockers_geom_idx ON lockers USING gist (geom);

CREATE TABLE IF NOT EXISTS drones (
    id             serial PRIMARY KEY,
    hub_id         integer NOT NULL REFERENCES hubs (id) ON DELETE CASCADE,
    code           text UNIQUE NOT NULL,
    frost_thing_id bigint
);

CREATE TABLE IF NOT EXISTS orders (
    id            bigserial PRIMARY KEY,
    created_at    timestamptz NOT NULL,
    state         text NOT NULL,
    reason        text,
    pickup_kind   text NOT NULL,
    pickup_name   text,
    pickup_geom   geometry(Point, 4326) NOT NULL,
    customer_geom geometry(Point, 4326) NOT NULL,
    locker_id     integer REFERENCES lockers (id) ON DELETE SET NULL,
    hub_id        integer REFERENCES hubs (id) ON DELETE SET NULL,
    drone_code    text,
    delivered_at  timestamptz,
    drone_min     real,
    car_min       real
);
CREATE INDEX IF NOT EXISTS orders_created_idx ON orders (created_at DESC);

CREATE TABLE IF NOT EXISTS scenario_results (
    scenario_id integer PRIMARY KEY REFERENCES scenarios (id) ON DELETE CASCADE,
    kpis        jsonb NOT NULL,
    details     jsonb NOT NULL,
    coverage    jsonb NOT NULL,
    flights     jsonb NOT NULL,
    overflight  jsonb NOT NULL,
    runtime_s   real NOT NULL,
    created_at  timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS live_state (
    id                integer PRIMARY KEY DEFAULT 1 CHECK (id = 1),
    wind_limit_ms     real NOT NULL,
    rain_limit_mmh    real NOT NULL,
    suspended_until   timestamptz,
    suspension_reason text,
    updated_at        timestamptz NOT NULL DEFAULT now()
);
ALTER TABLE live_state ADD COLUMN IF NOT EXISTS examples_seeded boolean NOT NULL DEFAULT false;

CREATE TABLE IF NOT EXISTS car_cache (
    key        text PRIMARY KEY,
    payload    bytea NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now()
);
