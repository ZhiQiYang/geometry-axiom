'use strict';
// 重試只包住尚未進入 CDP／產品段落的啟動；兩次共用原 120 輪。
const MAX_POLLS = 120;
const MAX_ATTEMPTS = 2;
const FIRST_ATTEMPT_POLLS = 60;
const ownedChildren=new WeakMap();
function stopBrowser(child,signal='SIGTERM'){
  const state=ownedChildren.get(child);
  if(!state)throw Error('L6_CHROME_UNOWNED_CHILD');
  if(!['SIGTERM','SIGKILL'].includes(signal))throw Error('L6_CHROME_UNKNOWN_STOP_SIGNAL');
  if(state.closed||state.signals.has(signal))return;
  state.signals.add(signal);child.kill(signal);
}
function createStartupGuard({launch,beforeRestart=async()=>{},report=()=>{}}){
  let child,attempt=0,polls=0,sealed=false,stopping=false,started=false,failed=null;
  function launchNext(){
    stopping=false;attempt++;
    try{child=launch(attempt);}catch(error){failed=error;throw error;}
    const state={closed:false,signals:new Set()};ownedChildren.set(child,state);
    child.once('close',()=>{state.closed=true;});
    report({attempt,pid:child.pid,pollsUsed:polls,maxPolls:MAX_POLLS,maxAttempts:MAX_ATTEMPTS});
    return child;
  }
  return {
    start(){
      if(started)throw Error('L6_CHROME_ALREADY_STARTED');
      started=true;return launchNext();
    },
    waiting(){return stopping;},
    async poll({endpoint=false,sectionStarted=false,websocketStarted=false}={}){
      if(failed)throw failed;
      if(!started)throw Error('L6_CHROME_STARTUP_NOT_STARTED');
      if(++polls>MAX_POLLS)throw Error('L6_CHROME_STARTUP_POLLS_EXHAUSTED');
      if(endpoint || sectionStarted || websocketStarted)sealed=true;
      const dead=child.exitCode!==null||child.signalCode!==null;
      if(sealed){
        if(dead)throw Error('L6_CHROME_EXIT_AFTER_STARTUP_BOUNDARY');
        return child;
      }
      if(attempt < MAX_ATTEMPTS && (dead||polls>=FIRST_ATTEMPT_POLLS)){
        const state=ownedChildren.get(child);
        if(!stopping){stopping=true;stopBrowser(child,'SIGTERM');}
        else if(!state.closed)stopBrowser(child,'SIGKILL');
        // close 在退出及 stdout/stderr 都關閉後才發生；不以 exit 代替。
        if(!state.closed)return child;
        if(polls>=MAX_POLLS)throw Error('L6_CHROME_NO_POLLS_FOR_RETRY');
        try{await beforeRestart();}catch(error){failed=error;throw error;}
        return launchNext();
      }
      if(dead)throw Error('L6_CHROME_EXIT_WITHOUT_CDP');
      return child;
    },
  };
}
module.exports={MAX_POLLS,MAX_ATTEMPTS,FIRST_ATTEMPT_POLLS,createStartupGuard,stopBrowser};

