
PRAGMA foreign_keys=ON;
CREATE TABLE meta(key TEXT PRIMARY KEY,value TEXT NOT NULL);
CREATE TABLE findings(aid TEXT PRIMARY KEY,blob TEXT NOT NULL,raw_sha256 TEXT NOT NULL,parsed_sha256 TEXT NOT NULL,xml_status TEXT NOT NULL,header_status TEXT NOT NULL,header_raw TEXT NOT NULL,component_count INTEGER NOT NULL);
CREATE TABLE nodes(id INTEGER PRIMARY KEY, aid TEXT NOT NULL REFERENCES findings(aid), parent_id INTEGER REFERENCES nodes(id), kind TEXT NOT NULL, component_id TEXT, level TEXT NOT NULL, title TEXT NOT NULL, hierarchy TEXT NOT NULL, description TEXT NOT NULL, terms TEXT NOT NULL, access_notes TEXT NOT NULL, use_notes TEXT NOT NULL, date_text TEXT NOT NULL, year_start INTEGER, year_end INTEGER, aspace_uri TEXT, signature TEXT NOT NULL, box_text TEXT NOT NULL, folder_text TEXT NOT NULL, raw_fields TEXT NOT NULL, dimes_links TEXT NOT NULL);
CREATE TABLE containers(node_id INTEGER NOT NULL REFERENCES nodes(id),source_id INTEGER NOT NULL REFERENCES nodes(id),type TEXT NOT NULL,value TEXT NOT NULL);
CREATE TABLE digital_objects(path TEXT PRIMARY KEY,blob TEXT NOT NULL,digital_id TEXT NOT NULL,aid TEXT,component_id TEXT,aid_raw TEXT,title TEXT NOT NULL,status TEXT NOT NULL,node_id INTEGER REFERENCES nodes(id));
CREATE INDEX node_pair ON nodes(aid,component_id);
CREATE INDEX node_parent ON nodes(parent_id);
CREATE INDEX node_aspace ON nodes(aspace_uri);
CREATE INDEX node_level ON nodes(level);
CREATE INDEX node_dates ON nodes(year_start,year_end);
CREATE INDEX container_lookup ON containers(type,value,node_id);
CREATE INDEX digital_node ON digital_objects(node_id);
CREATE VIRTUAL TABLE catalogue_fts USING fts5(title,hierarchy,description,terms,signature,date_text,content='nodes',content_rowid='id',tokenize='unicode61 remove_diacritics 2');
