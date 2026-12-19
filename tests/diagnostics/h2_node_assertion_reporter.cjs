'use strict';
// Diagnostic reporter: read the actual Error object, never search source lines.
module.exports=async function*(source){
  for await(const event of source){
    if(event.type==='test:fail'){
      let error=event.data.details?.error;
      while(error?.cause)error=error.cause;
      yield JSON.stringify({type:'failure',name:event.data.name,
        assertion:error?.code==='ERR_ASSERTION',code:error?.code||null,
        message:String(error?.message||'')})+'\n';
    }else if(event.type==='test:summary'){
      yield JSON.stringify({type:'summary',data:event.data})+'\n';
    }
  }
};
