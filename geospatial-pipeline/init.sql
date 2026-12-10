-- Position reports from tracked assets
CREATE TABLE position_reports (
    id              SERIAL PRIMARY KEY,
    asset_id        VARCHAR(50) NOT NULL,
    asset_type      VARCHAR(20) NOT NULL,  -- 'VESSEL', 'AIRCRAFT', 'VEHICLE'
    timestamp       TIMESTAMP WITH TIME ZONE NOT NULL,
    location        GEOGRAPHY(POINT, 4326) NOT NULL,
    speed_knots     DECIMAL(6,2),
    heading         DECIMAL(5,2),
    metadata        JSONB,
    created_at      TIMESTAMP DEFAULT NOW()
);

-- Geographic regions of interest
CREATE TABLE regions (
    id              SERIAL PRIMARY KEY,
    name            VARCHAR(100) NOT NULL,
    region_type     VARCHAR(30) NOT NULL,
    boundary        GEOGRAPHY(POLYGON, 4326) NOT NULL,
    properties      JSONB,
    created_at      TIMESTAMP DEFAULT NOW()
);

-- Detected boundary crossings
CREATE TABLE region_crossings (
    id              SERIAL PRIMARY KEY,
    asset_id        VARCHAR(50) NOT NULL,
    region_id       INTEGER REFERENCES regions(id),
    crossing_type   VARCHAR(10) NOT NULL,  -- 'ENTRY', 'EXIT'
    crossing_time   TIMESTAMP WITH TIME ZONE NOT NULL,
    position        GEOGRAPHY(POINT, 4326) NOT NULL,
    created_at      TIMESTAMP DEFAULT NOW()
);

-- Spatial indexes: make point-in-polygon / bbox queries fast
CREATE INDEX idx_position_reports_location ON position_reports USING GIST (location);
CREATE INDEX idx_position_reports_asset_time ON position_reports (asset_id, timestamp);
CREATE INDEX idx_regions_boundary ON regions USING GIST (boundary);

-- Seed data: San Francisco Bay Area geofences (WKT is lon lat order).
-- Shapes are approximate - good enough for a demo, not for navigation.
-- properties.severity drives how the UI highlights an alert.
INSERT INTO regions (name, region_type, boundary, properties) VALUES
(
  'San Francisco Bay', 'BAY',
  'POLYGON((-122.475 37.830, -122.470 37.815, -122.440 37.808, -122.415 37.809, -122.397 37.806, -122.388 37.790, -122.385 37.772, -122.375 37.745, -122.360 37.715, -122.375 37.610, -122.230 37.610, -122.200 37.690, -122.250 37.715, -122.300 37.745, -122.330 37.775, -122.325 37.800, -122.310 37.835, -122.320 37.875, -122.385 37.915, -122.430 37.935, -122.455 37.900, -122.455 37.870, -122.475 37.855, -122.475 37.830))',
  '{"severity": "INFO", "description": "Open water of San Francisco Bay (coarse outline)"}'
),
(
  'Golden Gate Strait', 'CHOKEPOINT',
  'POLYGON((-122.495 37.805, -122.465 37.805, -122.465 37.835, -122.495 37.835, -122.495 37.805))',
  '{"severity": "INFO", "description": "Shipping chokepoint under the Golden Gate Bridge"}'
),
(
  'Alcatraz Exclusion Zone', 'RESTRICTED',
  'POLYGON((-122.423 37.83074, -122.42168 37.8306, -122.42044 37.8302, -122.41938 37.82956, -122.41857 37.82872, -122.41806 37.82775, -122.41788 37.8267, -122.41806 37.82565, -122.41857 37.82468, -122.41938 37.82384, -122.42044 37.8232, -122.42168 37.8228, -122.423 37.82266, -122.42432 37.8228, -122.42556 37.8232, -122.42662 37.82384, -122.42743 37.82468, -122.42794 37.82565, -122.42812 37.8267, -122.42794 37.82775, -122.42743 37.82872, -122.42662 37.82956, -122.42556 37.8302, -122.42432 37.8306, -122.423 37.83074))',
  '{"severity": "HIGH", "description": "450 m restricted zone around Alcatraz Island - unauthorized entry triggers an alert"}'
),
(
  'Port of Oakland', 'PORT',
  'POLYGON((-122.335 37.790, -122.295 37.790, -122.295 37.812, -122.335 37.812, -122.335 37.790))',
  '{"severity": "INFO", "description": "Container terminals - geofence for arriving ships and trucks"}'
),
(
  'SFO Terminal Area', 'AIRSPACE',
  'POLYGON((-122.379 37.7291, -122.35537 37.72746, -122.33245 37.7226, -122.31095 37.71466, -122.29152 37.70388, -122.27474 37.69059, -122.26114 37.6752, -122.25111 37.65817, -122.24497 37.64002, -122.2429 37.6213, -122.24497 37.60258, -122.25111 37.58443, -122.26114 37.5674, -122.27474 37.55201, -122.29152 37.53872, -122.31095 37.52794, -122.33245 37.52, -122.35537 37.51514, -122.379 37.5135, -122.40263 37.51514, -122.42555 37.52, -122.44705 37.52794, -122.46648 37.53872, -122.48326 37.55201, -122.49686 37.5674, -122.50689 37.58443, -122.51303 37.60258, -122.5151 37.6213, -122.51303 37.64002, -122.50689 37.65817, -122.49686 37.6752, -122.48326 37.69059, -122.46648 37.70388, -122.44705 37.71466, -122.42555 37.7226, -122.40263 37.72746, -122.379 37.7291))',
  '{"severity": "INFO", "description": "12 km terminal area around San Francisco International"}'
);
-- No seeded position reports: data arrives through POST /api/positions
-- (see simulator/ and DEMO.md).