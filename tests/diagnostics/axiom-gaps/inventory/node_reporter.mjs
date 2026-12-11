// Structured companion to Node's unmodified TAP output. This is not a test.
function errorValue(error, depth = 0) {
  if (!error || depth > 5) return null;
  return {name:error.name, code:error.code, message:error.message,
    operator:error.operator, stack:error.stack,
    cause:errorValue(error.cause, depth + 1)};
}
export default async function* reporter(events) {
  for await (const event of events) {
    if (event.type === 'test:fail' || event.type === 'test:pass') {
      yield JSON.stringify({type:event.type,name:event.data.name,
        file:event.data.file,line:event.data.line,skip:event.data.skip,
        todo:event.data.todo,error:errorValue(event.data.details?.error)}) + '\n';
    } else if (event.type === 'test:summary') {
      yield JSON.stringify({type:event.type,...event.data}) + '\n';
    }
  }
}
