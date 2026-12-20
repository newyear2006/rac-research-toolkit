"""Schema 2: additive dates and metadata indexes; keep legacy ranking unchanged."""
import re

from catalogue_dates import build_dates, date_counts, one

BASE_FIELDS = ('title', 'hierarchy', 'description', 'terms', 'signature', 'date_text')
EXTRA_FIELDS = ('access_notes', 'use_notes', 'aspace_uri')
SEARCH_COVERAGE = {
    'legacy_node_fields': list(BASE_FIELDS),
    'additional_node_fields': list(EXTRA_FIELDS),
    'digital_fields': ['title'],
    'digital_node_association': 'exact only; other titles remain separately searchable',
    'exclusions': ['unindexed original EAD/METS XML values', 'document text and OCR'],
    'resource_nodes_in_global_probe': True,
    'phrase_boundary': 'one indexed column of one node or one METS record',
}
TOKENIZER = "tokenize='unicode61 remove_diacritics 2'"


def add_schema2(db):
    """Only on an unpublished writable database. Caller discards it on failure."""
    counts = build_dates(db)
    db.executescript(f'''
    CREATE VIRTUAL TABLE catalogue_extra_fts USING fts5(
      access_notes,use_notes,aspace_uri,content='nodes',content_rowid='id',{TOKENIZER});
    -- Explicit INTEGER PRIMARY KEY, not digital_objects.rowid (VACUUM can change it).
    CREATE TABLE catalogue_mets_titles (
      id INTEGER PRIMARY KEY, path TEXT NOT NULL UNIQUE REFERENCES digital_objects(path));
    INSERT INTO catalogue_mets_titles(path) SELECT path FROM digital_objects ORDER BY path;
    CREATE VIEW catalogue_mets_content AS
      SELECT t.id,d.title FROM catalogue_mets_titles t JOIN digital_objects d ON d.path=t.path;
    CREATE VIRTUAL TABLE catalogue_mets_fts USING fts5(
      title,content='catalogue_mets_content',content_rowid='id',{TOKENIZER});
    ''')
    for table in ('catalogue_extra_fts', 'catalogue_mets_fts'):
        db.execute(f"INSERT INTO {table}({table}) VALUES('rebuild')")
    check_indexes(db)
    db.commit()
    return counts


def check_indexes(db):
    for table in ('catalogue_fts', 'catalogue_extra_fts', 'catalogue_mets_fts'):
        db.execute(f"INSERT INTO {table}({table},rank) VALUES('integrity-check',1)")
    if one(db, 'SELECT count(*) FROM catalogue_mets_titles') != one(db, 'SELECT count(*) FROM digital_objects'):
        raise ValueError('METS title mapping incomplete')
    if db.execute('PRAGMA foreign_key_check').fetchone() is not None:
        raise ValueError('Foreign key check failed')


def validate_readable(db, schema):
    """Cheap structural probes, not a substitute for release hash/integrity checks."""
    if schema not in ('1', '2'):
        raise ValueError('Unsupported catalogue schema')
    if schema == '2':
        db.execute('SELECT node_id,ordinal,lower_bound,upper_bound,start_precision,end_precision,certainty,date_type,classification FROM archival_date_fields LIMIT 0')
        db.execute('SELECT t.id,d.title,d.status,d.node_id FROM catalogue_mets_titles t JOIN digital_objects d ON d.path=t.path LIMIT 0')
        for table in ('catalogue_extra_fts', 'catalogue_mets_fts'):
            db.execute(f'SELECT rowid FROM {table} WHERE {table} MATCH ? LIMIT 1', ('"zzracnonexistenttokenzz"',)).fetchone()


def global_probe(query, phrase=False, scope="global"):
    """Literal words across all indexes; AND across terms, phrases never cross fields/records.

    Return SQL and bindings for distinct archival node IDs. Non-exact METS
    records are not speculatively assigned to a node. Not a raw FTS parser.
    """
    words = re.findall(r'[^\W_]+', query, flags=re.UNICODE)
    if not words or len(words) > 32:
        raise ValueError('Expected 1–32 search words')
    terms = ['"'+' '.join(words)+'"'] if phrase else ['"'+word+'"' for word in words]
    union = '''SELECT rowid AS node_id FROM catalogue_fts WHERE catalogue_fts MATCH ?
      UNION SELECT rowid FROM catalogue_extra_fts WHERE catalogue_extra_fts MATCH ?
      UNION SELECT d.node_id FROM catalogue_mets_fts f
        JOIN catalogue_mets_titles t ON t.id=f.rowid JOIN digital_objects d ON d.path=t.path
        WHERE catalogue_mets_fts MATCH ? AND d.status='exact' AND d.node_id IS NOT NULL'''
    if scope == 'direct':
        union = "SELECT rowid AS node_id FROM catalogue_fts WHERE catalogue_fts MATCH ? UNION SELECT rowid FROM catalogue_extra_fts WHERE catalogue_extra_fts MATCH ?"
        binds = tuple(value for term in terms for value in ('{title description terms signature date_text} : '+term,term))
    elif scope == 'global':
        binds = tuple(term for term in terms for _ in range(3))
    else:
        raise ValueError('Invalid search scope')
    ctes = ', '.join(f'term{i} AS ({union})' for i in range(len(terms)))
    sql = 'WITH '+ctes+' '+ ' INTERSECT '.join(f'SELECT node_id FROM term{i}' for i in range(len(terms)))
    return sql, binds
