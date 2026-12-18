// SQLite OO1 rejects an empty parameter array on parameterless statements.
// Keep nonempty binds intact; never interpolate values into SQL.
export function rows(db,sql,bind=[]){
  const options={sql,rowMode:'object',returnValue:'resultRows'};
  if(bind.length)options.bind=bind;
  return db.exec(options);
}
export function one(db,sql,bind=[]){
  return bind.length?db.selectValue(sql,bind):db.selectValue(sql);
}
