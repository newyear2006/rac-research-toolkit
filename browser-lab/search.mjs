// Same literal tokenization and ranked query as scripts/search_catalogue.py, limited preview fields.
export function literalMatch(query,phrase){const value=(query||'').trim();if(!value)return null;const words=value.match(/[\p{L}\p{N}]+/gu);if(!words)throw Error('Search requires letters or digits');return phrase?'"'+words.join(' ')+'"':words.map(w=>'"'+w+'"').join(' AND ');}
// Each term may occur in a different index; phrases stay within one indexed field/record.
export function expandedMatch(q,schema){
  const scope=q.search_scope||'legacy';if(!['legacy','global','direct'].includes(scope))throw Error('Invalid search scope');
  if(scope==='legacy')return null;
  if(String(schema)!=='2')throw Error('Global/direct search requires catalogue schema 2');
  const words=(q.query||'').match(/[\p{L}\p{N}]+/gu);if(!words||words.length>32)throw Error('Expected 1–32 search words');
  const terms=q.phrase?['"'+words.join(' ')+'"']:words.map(w=>'"'+w+'"');
  const base='SELECT rowid AS node_id FROM catalogue_fts WHERE catalogue_fts MATCH ? UNION SELECT rowid FROM catalogue_extra_fts WHERE catalogue_extra_fts MATCH ?';
  const union=base+(scope==='global'?" UNION SELECT d.node_id FROM catalogue_mets_fts f JOIN catalogue_mets_titles t ON t.id=f.rowid JOIN digital_objects d ON d.path=t.path WHERE catalogue_mets_fts MATCH ? AND d.status='exact' AND d.node_id IS NOT NULL":'');
  const ctes=terms.map((_,i)=>`term${i} AS (${union})`).join(', ');
  return {sql:'WITH '+ctes+' '+terms.map((_,i)=>`SELECT node_id FROM term${i}`).join(' INTERSECT '),bind:terms.flatMap(t=>scope==='global'?[t,t,t]:['{title description terms signature date_text} : '+t,t])};
}
// Browser-only optional filter: own exact METS or explicit DIMES evidence,
// never inherited descendant evidence. Same predicate in search and timeline.
export const digitalIdsSql="SELECT node_id FROM digital_objects WHERE status='exact' AND node_id IS NOT NULL UNION SELECT id FROM nodes WHERE dimes_links<>'[]' AND json_array_length(dimes_links)>0";
export const digitalMatch=`n.id IN (${digitalIdsSql})`;
export function querySpec(q,schema='1',snapshotIds=null){

  const where=q.include_resources?[]:["n.kind='component'"], bind=[];
  let join='',score='NULL',order='n.aid,n.id';
  const match=literalMatch(q.query,q.phrase);
  const expanded=expandedMatch(q,schema);
  if(expanded){where.push('n.id IN ('+expanded.sql+')');bind.push(...expanded.bind);}
  else if(match){join='JOIN catalogue_fts ON catalogue_fts.rowid=n.id';where.push('catalogue_fts MATCH ?');bind.push(match);score='bm25(catalogue_fts,5,1,1,2,2,1)';order='score,n.aid,n.id';}
  for(const key of ['aid','level','aspace_uri'])if(q[key]){where.push('n.'+key+'=?');bind.push(key==='aid'&&!q[key].endsWith('.xml')?q[key]+'.xml':q[key]);}
  const dates=[];
  for(const [key,expr] of [['year_from','n.year_end>=?'],['year_to','n.year_start<=?']])if(q[key]!==undefined&&q[key]!==null&&q[key]!==''){let v=Number(q[key]);if(!Number.isInteger(v)||v<1||v>9999)throw Error('Invalid year');dates.push(expr);bind.push(v);}
  if(q.year_from&&q.year_to&&Number(q.year_from)>Number(q.year_to))throw Error('Invalid year range');
  if(dates.length)where.push('('+dates.join(' AND ')+(q.include_unknown_dates?' OR n.year_start IS NULL':'')+')');
  const day=q.date||null;let low=q.date_from||null,high=q.date_to||null;
  const mode=q.date_match||'overlap';
  if(!['overlap','contained','exact'].includes(mode))throw Error('Invalid date match mode');
  if(day||low||high){
    if(day&&(low||high))throw Error('Use date or date bounds, not both');
    if(dates.length)throw Error('Use date bounds or year bounds, not both');
    if(String(schema)!=='2')throw Error('Historical date search requires catalogue schema 2');
    if(day)low=high=day;
    for(const v of [low,high])if(v!==null){
      if(typeof v!=='string'||!/^\d{4}-\d{2}-\d{2}$/.test(v)||v.startsWith('0000')||!Number.isFinite(Date.parse(v+'T00:00:00Z'))||new Date(v+'T00:00:00Z').toISOString().slice(0,10)!==v)throw Error('Invalid calendar date');
    }
    if(low&&high&&low>high)throw Error('Invalid date range');
    const parts=['d.lower_bound IS NOT NULL'];
    if(mode==='exact')parts.push("d.lower_bound=d.upper_bound AND d.start_precision='day' AND d.end_precision='day'");
    if(low){parts.push((mode==='overlap'?'d.upper_bound':'d.lower_bound')+'>=?');bind.push(low);}
    if(high){parts.push((mode==='overlap'?'d.lower_bound':'d.upper_bound')+'<=?');bind.push(high);}
    where.push('(n.id IN (SELECT d.node_id FROM archival_date_fields d WHERE '+parts.join(' AND ')+')'+(q.include_unknown_dates?' OR NOT EXISTS (SELECT 1 FROM archival_date_fields d WHERE d.node_id=n.id AND d.lower_bound IS NOT NULL)':'')+')');
  }else if(mode!=='overlap')throw Error('Date match requires date bounds');
  for(const typ of ['box','folder'])if(q[typ]){where.push('EXISTS (SELECT 1 FROM containers c WHERE c.node_id=n.id AND c.type=? AND c.value=?)');bind.push(typ,String(q[typ]));}
  if(q.digital_mode){if(!Array.isArray(snapshotIds))throw Error('Online Discovery Register nicht verfügbar');where.push('n.id IN (SELECT value FROM json_each(?))');bind.push(JSON.stringify(snapshotIds));}else if(q.digital_only)where.push(digitalMatch);
  if(['linked','unlinked'].includes(q.mets))where.push((q.mets==='unlinked'?'NOT ':'')+'EXISTS (SELECT 1 FROM digital_objects d WHERE d.node_id=n.id)');
  if(where.length===(q.include_resources?0:1))throw Error('At least one search/filter required');
  const limit=Number(q.limit||30);if(!Number.isInteger(limit)||limit<1||limit>1000)throw Error('Limit 1..1000');const countSql=`SELECT count(*) AS total FROM nodes n ${join} WHERE ${where.join(' AND ')}`,countBind=[...bind];bind.push(limit);
  return {countSql,countBind,matchedSql:`SELECT n.id,n.aid FROM nodes n ${join} WHERE ${where.join(' AND ')}`,sql:`SELECT n.id,n.aid,n.title,n.level,n.date_text,n.signature,n.component_id,n.aspace_uri,${score} AS score FROM nodes n ${join} WHERE ${where.join(' AND ')} ORDER BY ${order} LIMIT ?`,bind};
}

// Full-result statistics, never based on the displayed LIMIT. Field counts are non-additive.
export function statisticsSpec(q,schema='1',snapshotIds=null){
  const s=querySpec(q,schema,snapshotIds),scope=q.search_scope||'legacy',bind=[...s.countBind];
  const fields=['title','hierarchy','description','terms','signature','date_text'].filter(f=>scope!=='direct'||f!=='hierarchy').map(f=>[f,'catalogue_fts']);
  if(scope!=='legacy')fields.push(...['access_notes','use_notes','aspace_uri'].map(f=>[f,'catalogue_extra_fts']));
  if(scope==='global')fields.push(['mets_title','catalogue_mets_fts']);
  const parts=[`SELECT 'finding_aid' AS kind,m.aid AS key,count(*) AS total,count(d.node_id) AS linked_descriptions,coalesce(sum(d.objects),0) AS digital_objects FROM matched m LEFT JOIN digital d ON d.node_id=m.id GROUP BY m.aid`];
  const words=(q.query||'').match(/[\p{L}\p{N}]+/gu);
  if(words){const term=q.phrase?'"'+words.join(' ')+'"':words.map(w=>'"'+w+'"').join(' OR ');
    for(const [field,table] of fields){
      const ids=field==='mets_title'?`SELECT d.node_id FROM catalogue_mets_fts f JOIN catalogue_mets_titles t ON t.id=f.rowid JOIN digital_objects d ON d.path=t.path WHERE catalogue_mets_fts MATCH ? AND d.status='exact' AND d.node_id IS NOT NULL`:`SELECT rowid FROM ${table} WHERE ${table} MATCH ?`;
      bind.push(field==='mets_title'?term:`${field} : (${term})`);
      parts.push(`SELECT 'field' AS kind,'${field}' AS key,count(*) AS total,NULL AS linked_descriptions,NULL AS digital_objects FROM matched WHERE id IN (${ids})`);
    }
  }
  return {sql:`WITH matched AS MATERIALIZED (${s.matchedSql}), digital AS MATERIALIZED (SELECT node_id,count(*) AS objects FROM digital_objects WHERE status='exact' AND node_id IS NOT NULL GROUP BY node_id) ${parts.join(' UNION ALL ')} ORDER BY kind,total DESC,key`,bind};
}
