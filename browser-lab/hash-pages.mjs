// Read raw SQLite pages through the documented SQLITE_ENABLE_DBPAGE_VTAB table.
// A single page is held at a time; no exportFile() allocation of the whole DB.
export async function hashStored(db,hashFactory,expected,progress=()=>{}){
 db.selectValue('SELECT count(*) FROM sqlite_schema');
 const pageSize=db.selectValue('PRAGMA page_size'), count=db.selectValue('PRAGMA page_count');
 if(!Number.isSafeInteger(pageSize)||pageSize*count!==expected.bytes)throw Error('Stored database size mismatch');
 const h=await hashFactory();let seen=0;
 db.exec({sql:'SELECT pgno,data FROM sqlite_dbpage ORDER BY pgno',rowMode:'array',callback:([pgno,data])=>{
  if(pgno!==seen+1||data.length!==pageSize)throw Error('Invalid stored database page sequence');
  h.update(data);seen++;if(seen%1024===0||seen===count)progress(seen*pageSize,expected.bytes);
 }});
 const sha256=h.digest();if(seen!==count||sha256!==expected.sha256)throw Error('Stored database SHA-256 mismatch');return sha256;
}
