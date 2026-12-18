"""Pure JavaScript predicate generator for Playwright's browser waits."""


def wait_expression(success):
    # Success and error are evaluated in the same browser turn. Old events
    # (including deliberately induced errors) are outside the operation window.
    return """({since,allowError})=>{
      const events=JSON.parse(document.querySelector('#events').textContent||'[]').slice(since);
      if(!allowError){
        const error=events.find(x=>['initialization-error','worker-error','import-error','reopen-error','auto-reopen-error','reference-search-error','select-error','pages-error','verify-stored-error','auto-download-error'].includes(x.name));
        if(error)return {ok:false,error};
      }
      if (""" + success + """) return {ok:true};
      return false;
    }"""
