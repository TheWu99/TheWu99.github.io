const ORIGINS=new Set(["https://thewu99.com","https://www.thewu99.com"]);
const AGENT="TheWu99-GEO-Audit", MAX=131072;
const BOTS=["Googlebot","bingbot","OAI-SearchBot","Claude-SearchBot","PerplexityBot"];
export function normalize(value){
 if(typeof value!=="string"||value.length>253)throw Error("Enter a public domain.");
 const host=value.trim().replace(/^https:\/\//i,"").replace(/\/$/,"").toLowerCase();
 if(!/^[a-z0-9-]+(?:\.[a-z0-9-]+)+$/.test(host))throw Error("Enter a public HTTPS hostname only.");
 const labels=host.split(".");
 if(labels.some(x=>x.length>63||x.startsWith("-")||x.endsWith("-"))||!/[a-z]/.test(labels.at(-1))||/^(localhost|local|internal|test|invalid|example|onion|home|arpa)$/.test(labels.at(-1))||labels.at(-1).startsWith("0x"))throw Error("Only public DNS domains are supported.");
 return host;
}
async function get(host,path){
 const r=await fetch("https://"+host+path,{redirect:"manual",signal:AbortSignal.timeout(6000),headers:{"User-Agent":AGENT+"/0.1","Accept":"text/html,text/plain,application/xml,text/xml;q=0.9","Accept-Encoding":"identity"}});
 const type=(r.headers.get("content-type")||"").toLowerCase(), robot=r.headers.get("x-robots-tag")||"";
 if(r.status!==200||!r.body||!(/text\/|application\/(?:xml|xhtml\+xml)/.test(type))){await r.body?.cancel();return {status:r.status,type,robot,text:"",truncated:false};}
 const reader=r.body.getReader();let n=0,parts=[],truncated=false;
 try{while(true){const {value,done}=await reader.read();if(done)break;if(n+value.length>MAX){parts.push(value.slice(0,MAX-n));truncated=true;await reader.cancel();break;}n+=value.length;parts.push(value);}}finally{reader.releaseLock();}
 const buf=new Uint8Array(parts.reduce((n,p)=>n+p.length,0));let pos=0;for(const p of parts){buf.set(p,pos);pos+=p.length;}
 return {status:r.status,type,robot,text:new TextDecoder().decode(buf),truncated};
}
export function rules(text){
 const groups=[];let g=null,seen=false;
 for(const line of text.replace(/^\uFEFF/,"").split(/\r?\n/)){
  const m=line.split("#",1)[0].match(/^\s*([^:]+):\s*(.*?)\s*$/);if(!m)continue;
  const k=m[1].trim().toLowerCase(),v=m[2];
  if(k==="user-agent"){if(!g||seen){g={agents:[],rules:[]};groups.push(g);seen=false;}g.agents.push(v.toLowerCase());}
  else if(g&&(k==="allow"||k==="disallow")){seen=true;if(v)g.rules.push({allow:k==="allow",path:v});}
 }
 return groups;
}
export function permission(groups,bot,path){
 let best=-1,selected=[];const name=bot.toLowerCase();
 for(const g of groups){const matches=g.agents.filter(a=>a==="*"||a===name);if(!matches.length)continue;const rank=Math.max(...matches.map(a=>a==="*"?0:a.length));if(rank>best){selected=[];best=rank;}if(rank===best)selected.push(...g.rules);}
 let win=null;
 for(const r of selected){if(!r.path.startsWith("/")||r.path.includes("%")||r.path.length>2048)return "unknown";const end=r.path.endsWith("$"),s=end?r.path.slice(0,-1):r.path;
 const esc=s.split("*").map(x=>x.replace(/[.*+?^$(){}|[\]\\]/g,"\\$&")).join(".*");
 if(new RegExp("^"+esc+(end?"$":"")).test(path)){const len=s.replace(/\*/g,"").length;if(!win||len>win.len||(len===win.len&&r.allow))win={len,allow:r.allow};}}
 return !win||win.allow?"allowed":"blocked";
}
function attrs(s){const a={};for(const m of s.matchAll(/([a-z_:][-a-z0-9_:.]*)\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s>]+))/gi))a[m[1].toLowerCase()]=m[2]??m[3]??m[4]??"";return a;}
export function inspect(html,header){
 const meta=[...html.matchAll(/<meta\b[^>]*>/gi)].map(m=>attrs(m[0]));
 const links=[...html.matchAll(/<link\b[^>]*>/gi)].map(m=>attrs(m[0]));
 const directive=[header,...meta.filter(x=>(x.name||"").toLowerCase()==="robots").map(x=>x.content||"")].join(" ");
 return {title:/<title\b[^>]*>\s*[^<\s]/i.test(html),h1:(html.match(/<h1(?:\s|>)/gi)||[]).length,desc:meta.some(x=>(x.name||"").toLowerCase()==="description"&&!!x.content?.trim()),canonical:links.some(x=>(x.rel||"").toLowerCase().split(/\s+/).includes("canonical")&&!!x.href),noindex:/\b(noindex|none)\b/i.test(directive),schema:(html.match(/<script\b[^>]*type\s*=\s*["']application\/ld\+json["']/gi)||[]).length,chars:html.replace(/<(script|style|head)\b[^>]*>[\s\S]*?<\/\1\s*>/gi," ").replace(/<[^>]*>/g," ").replace(/\s+/g," ").trim().length};
}
async function audit(host){
 const robots=await get(host,"/robots.txt");
 let groups;
 if(robots.status===404||robots.status===410)groups=[];
 else if(robots.status===200&&!robots.truncated&&robots.type.includes("text/plain"))groups=rules(robots.text);
 else throw Error("Cannot establish robots permission. Audit stopped; redirects are not followed.");
 if(permission(groups,AGENT,"/")!=="allowed")throw Error("The website does not permit this audit crawler or its rules are ambiguous.");
 const home=await get(host,"/");
 if(home.status!==200||!/(text\/html|application\/xhtml\+xml)/.test(home.type))throw Error("Homepage did not return HTTP 200 HTML. Audit the final HTTPS hostname directly.");
 const p=inspect(home.text,home.robot),rows=[];
 const add=(name,state,detail,fix,weight=0)=>rows.push({name,state,detail,fix,weight});
 const positive=found=>found?"pass":home.truncated?"unknown":"warn";
 add("Homepage HTTP","pass","HTTP 200","Keep the homepage available.",20);
 add("HTTPS","pass","HTTPS request succeeded","Maintain HTTPS.",10);
 add("Generic indexability signal",p.noindex?"fail":home.truncated?"unknown":"pass",p.noindex?"noindex or none found":home.truncated?"Truncated sample":"No generic noindex found","Review index controls for intended public pages.",20);
 add("Title and H1",positive(p.title&&p.h1>0),"Title present: "+p.title+"; H1 count: "+p.h1,"Provide a descriptive title and clear H1.",10);
 add("Meta description",positive(p.desc),p.desc?"Present":"Not observed","Provide an accurate summary.",10);
 add("Canonical URL",positive(p.canonical),p.canonical?"Present; target not validated":"Not observed","Declare preferred URL when appropriate.",10);
 add("JSON-LD","info",p.schema+" script elements observed","Use appropriate valid schema; presence is not validation.");
 add("Static text","info",p.chars+" approximate text characters; truncated="+home.truncated,"Make key content available without JavaScript.");
 for(const bot of BOTS)add(bot,"info",permission(groups,bot,"/")+" by sampled robots rules","Robots permission does not prove actual crawler access.");
 await Promise.all([["/sitemap.xml","Sitemap"],["/llms.txt","AI reading index"]].map(async([path,name])=>{
  if(permission(groups,AGENT,path)!=="allowed"){add(name,"unknown","Not fetched due to robots policy","Review public discovery files.");return;}
  try{const d=await get(host,path);const found=d.status===200&&(path.endsWith(".xml")?/<(?:urlset|sitemapindex)\b/i.test(d.text):d.type.includes("text/plain")&&!!d.text.trim());add(name,found?"info":"unknown",found?"Detected at standard path":"Not confirmed (HTTP "+d.status+")",path.endsWith(".xml")?"Submit valid sitemap URLs.":"Optional index; not a ranking guarantee.");}catch{add(name,"unknown","Fetch failed","Review standard path.");}
 }));
 const total=rows.reduce((n,r)=>n+r.weight,0),passed=rows.reduce((n,r)=>n+(r.state==="pass"?r.weight:0),0);
 return {domain:host,checked_at:new Date().toISOString(),score:Math.round(passed*100/total),checks:rows,scope:"Limited homepage sample. Unknown weighted signals receive no credit. Technical heuristic only; not actual AI citations, rankings, verified crawler access or search index inclusion."};
}
function response(data,status,origin){
 const headers={"Content-Type":"application/json; charset=utf-8","Cache-Control":"no-store","X-Content-Type-Options":"nosniff","Vary":"Origin"};
 if(ORIGINS.has(origin))Object.assign(headers,{"Access-Control-Allow-Origin":origin,"Access-Control-Allow-Methods":"GET, POST, OPTIONS","Access-Control-Allow-Headers":"Content-Type"});
 return new Response(status===204?null:JSON.stringify(data),{status,headers});
}
export default {async fetch(req,env){
 const origin=req.headers.get("Origin")||"",path=new URL(req.url).pathname;
 if(path==="/health"&&req.method==="GET")return response({service:"thewu99-geo",version:"0.1",ready:!!env.IP_LIMIT&&!!env.DOMAIN_LIMIT},env.IP_LIMIT&&env.DOMAIN_LIMIT?200:503,origin);
 if(!ORIGINS.has(origin))return response({error:"Use the official audit website."},403,origin);
 if(req.method==="OPTIONS"&&path==="/api/audit")return response(null,204,origin);
 if(req.method!=="POST"||path!=="/api/audit")return response({error:"Not found"},404,origin);
 if(!env.IP_LIMIT||!env.DOMAIN_LIMIT)return response({error:"Audit temporarily unavailable."},503,origin);
 try{
  if(!(req.headers.get("content-type")||"").startsWith("application/json"))return response({error:"JSON required"},415,origin);
  const ip=req.headers.get("CF-Connecting-IP");if(!ip)return response({error:"Request identity unavailable"},403,origin);
  if(!(await env.IP_LIMIT.limit({key:ip})).success)return response({error:"Rate limit reached. Try later."},429,origin);
  if(Number(req.headers.get("content-length")||0)>1024)return response({error:"Request too large"},413,origin);
  const reader=req.body?.getReader();if(!reader)return response({error:"Request body required"},400,origin);
  let n=0,parts=[];while(true){const {value,done}=await reader.read();if(done)break;n+=value.length;if(n>1024){await reader.cancel();return response({error:"Request too large"},413,origin);}parts.push(value);}
  const buf=new Uint8Array(n);let pos=0;for(const p of parts){buf.set(p,pos);pos+=p.length;}
  const input=JSON.parse(new TextDecoder().decode(buf)),host=normalize(input.domain);
  if(host==="api.thewu99.com")return response({error:"This API is not an audit target."},400,origin);
  if(!(await env.DOMAIN_LIMIT.limit({key:host})).success)return response({error:"This domain has reached its audit limit. Try later."},429,origin);
  return response(await audit(host),200,origin);
 }catch(e){return response({error:e instanceof SyntaxError?"Invalid JSON request.":/^(Enter|Only|Cannot establish|The website|Homepage did)/.test(e.message||"")?e.message:"Unable to retrieve the website safely."},400,origin);}
}};