// Page-document lifecycle: an obsolete document never starts another fetch
// or paints a receipt after navigation. No change to the source/timeout policy.
export function createPageRequestScope(fetcher=(...args)=>globalThis.fetch(...args)) {
  let active=true,generation=1;
  const pending=new Set();
  const capture=()=>active?generation:null;
  const isActive=token=>active&&token===generation;
  function leave(){
    if(!active)return;
    active=false;generation++;
    for(const controller of pending)controller.abort();
    pending.clear();
  }
  function restore(){
    if(active)return false;
    active=true;generation++;return true;
  }
  async function read(address,timeout,token,options={}) {
    if(!isActive(token))return null;
    const controller=new AbortController();pending.add(controller);
    const timer=setTimeout(()=>controller.abort(),timeout);
    try{
      const response=await fetcher(address,{...options,signal:controller.signal});
      if(!isActive(token)||!response.ok)return null;
      const body=await response.json();
      if(!isActive(token))return null;
      return {body,header:response.headers.get('X-CI-News-Checked')};
    }catch{return null;}
    finally{clearTimeout(timer);pending.delete(controller);}
  }
  return {capture,isActive,leave,restore,read};
}

export async function readOfficialIndex(scope,token,previous,saved,now=Date.now){
  const valid=data=>data?.version===1&&data.sources&&typeof data.sources==='object'&&!Array.isArray(data.sources)
    &&Number.isFinite(Date.parse(data.checked_at))&&Date.parse(data.checked_at)<=now();
  const options={cache:'no-cache',credentials:'omit'};
  const fresh=await scope.read('/news/?format=index',12000,token,options);
  if(!scope.isActive(token))return null;
  if(valid(fresh?.body)&&fresh.header===fresh.body.checked_at)return {data:fresh.body,saved:false};
  if(previous)return {data:previous,saved:true};
  // Already loaded from the exact same build's news-only receipt. Never
  // enqueue another request after a failed index fetch during navigation.
  if(saved?.version===1&&saved.state==='saved_observation'&&valid(saved.index)&&saved.checked_at===saved.index.checked_at)
    return {data:saved.index,saved:true};
  return null;
}
