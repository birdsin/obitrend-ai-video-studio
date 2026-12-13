BEGIN;
CREATE TABLE IF NOT EXISTS projects (
 id uuid PRIMARY KEY,
 owner_id uuid NOT NULL,
 title text NOT NULL CHECK (length(title) BETWEEN 1 AND 160),
 studio text NOT NULL,
 target_duration_seconds integer NOT NULL CHECK (target_duration_seconds BETWEEN 5 AND 7200),
 aspect_ratio text NOT NULL CHECK (aspect_ratio IN ('16:9','9:16','1:1','4:5')),
 created_at timestamptz NOT NULL DEFAULT now(),
 UNIQUE (id, owner_id)
);
CREATE TABLE IF NOT EXISTS media_assets (
 id uuid PRIMARY KEY,
 project_id uuid NOT NULL,
 owner_id uuid NOT NULL,
 object_key text NOT NULL UNIQUE,
 mime_type text NOT NULL,
 size_bytes bigint NOT NULL CHECK (size_bytes > 0),
 created_at timestamptz NOT NULL DEFAULT now(),
 FOREIGN KEY (project_id, owner_id) REFERENCES projects(id, owner_id) ON DELETE CASCADE,
 UNIQUE (id, project_id, owner_id)
);
CREATE TABLE IF NOT EXISTS project_references (
 id uuid PRIMARY KEY,
 project_id uuid NOT NULL,
 owner_id uuid NOT NULL,
 asset_id uuid NOT NULL,
 kind text NOT NULL CHECK (kind IN ('character','location','wardrobe','vehicle','prop')),
 name text NOT NULL,
 description text NOT NULL DEFAULT '',
 locked boolean NOT NULL DEFAULT true,
 FOREIGN KEY (asset_id, project_id, owner_id) REFERENCES media_assets(id, project_id, owner_id) ON DELETE CASCADE,
 UNIQUE (project_id, asset_id)
);
CREATE INDEX IF NOT EXISTS projects_owner_idx ON projects(owner_id);
CREATE INDEX IF NOT EXISTS media_project_idx ON media_assets(project_id, owner_id);
COMMIT;
