// Same literal tokenization and ranked query as scripts/search_catalogue.py, limited preview fields.
export function querySpec(q){
  const where=q.include_resources?[]:["n.kind='component'"], bind=[];
  let join='',score='NULL',order='n.aid,n.id';
  const query=(q.query||'').trim();
  if(query){const words=query.match(/[\p{L}\p{N}]+/gu);if(!words)throw Error('Search requires letters or digits');join='JOIN catalogue_fts ON catalogue_fts.rowid=n.id';where.push('catalogue_fts MATCH ?');bind.push(q.phrase?'"'+words.join(' ')+'"':words.map(w=>'"'+w+'"').join(' AND '));score='bm25(catalogue_fts,5,1,1,2,2,1)';order='score,n.aid,n.id';}
  for(const key of ['aid','level','aspace_uri'])if(q[key]){where.push('n.'+key+'=?');bind.push(key==='aid'&&!q[key].endsWith('.xml')?q[key]+'.xml':q[key]);}
  const dates=[];
  for(const [key,expr] of [['year_from','n.year_end>=?'],['year_to','n.year_start<=?']])if(q[key]!==undefined&&q[key]!==null&&q[key]!==''){let v=Number(q[key]);if(!Number.isInteger(v)||v<1||v>9999)throw Error('Invalid year');dates.push(expr);bind.push(v);}
  if(q.year_from&&q.year_to&&Number(q.year_from)>Number(q.year_to))throw Error('Invalid year range');
  if(dates.length)where.push('('+dates.join(' AND ')+(q.include_unknown_dates?' OR n.year_start IS NULL':'')+')');
  for(const typ of ['box','folder'])if(q[typ]){where.push('EXISTS (SELECT 1 FROM containers c WHERE c.node_id=n.id AND c.type=? AND c.value=?)');bind.push(typ,String(q[typ]));}
  if(['linked','unlinked'].includes(q.mets))where.push((q.mets==='unlinked'?'NOT ':'')+'EXISTS (SELECT 1 FROM digital_objects d WHERE d.node_id=n.id)');
  if(where.length===(q.include_resources?0:1))throw Error('At least one search/filter required');
  const limit=Number(q.limit||30);if(!Number.isInteger(limit)||limit<1||limit>1000)throw Error('Limit 1..1000');bind.push(limit);
  return {sql:`SELECT n.id,n.aid,n.title,n.level,n.date_text,n.signature,n.component_id,n.aspace_uri,${score} AS score FROM nodes n ${join} WHERE ${where.join(' AND ')} ORDER BY ${order} LIMIT ?`,bind};
}
