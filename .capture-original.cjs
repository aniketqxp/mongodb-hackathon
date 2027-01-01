const http = require('http'), fs = require('fs'), path = require('path');
const base = path.resolve('..','team-repo','ui','static');
const catalog = JSON.parse(fs.readFileSync(path.resolve('..','team-repo','data','catalog.json')));
const scopes = JSON.parse(fs.readFileSync(path.resolve('..','team-repo','data','scopes.json')));
http.createServer((req,res)=>{const u=new URL(req.url,'http://localhost');let payload;
if(u.pathname==='/ui/config') payload={pack_id:'pack_video_demo',scopes,labels:{},memory_source:'seed',directive_source:'local',vocab:{topic:[],tag:[]}};
else if(u.pathname==='/ui/feed') payload={scope_id:u.searchParams.get('scope_id'),slate:catalog.filter(x=>x.maturity<=1).slice(0,6).map((x,i)=>({...x,status:'new',decision_id:'fixture_'+i})),memories:[],directives:[],removed:[],had_previous:false};
if(payload){res.writeHead(200,{'Content-Type':'application/json'});return res.end(JSON.stringify(payload));}
let file=path.join(base,u.pathname==='/'?'index.html':u.pathname); if(!file.startsWith(base)){res.writeHead(403);return res.end();} fs.readFile(file,(e,data)=>{if(e){res.writeHead(404);return res.end();}res.writeHead(200,{'Content-Type':file.endsWith('.css')?'text/css':file.endsWith('.js')?'text/javascript':'text/html'});res.end(data);});}).listen(18880,'127.0.0.1');
