// Drive the actual Store programs; only the panel, ABI and installed apps are simulated.
'use strict';
const fs = require('node:fs'), path = require('node:path'), http = require('node:http');
const assert = require('node:assert/strict');
const sim = path.resolve(process.env.ASTER_SIM_ROOT || '../aster-sim');
const {Host} = require(path.join(sim,'src/host'));
const {loadPackage} = require(path.join(sim,'src/package'));
const {MemoryFS} = require(path.join(sim,'src/memory-fs'));
const [oldDir, folder, mode] = process.argv.slice(2);
assert(['local','stage','live'].includes(mode));
const read = p => JSON.parse(fs.readFileSync(p));
const channel = read('../aster-firmware/config/distribution.json').source_url;
const web = read(path.join(folder,'aster-source.json')).base_url;
const bits = read('../aster-sdk/contract/api.json').feature_bits;
function store(dir, id) {
  const plan = read(path.join(dir,'setup-'+id+'.json'));
  const last = read(path.join(dir,'setup-'+plan.release+'-10.json'));
  return loadPackage(path.join(dir,last.url));
}
function catalog(dir,id,prefix) {
  const items=[];
  for(let i=0;i<64;i++){
    const page=read(path.join(dir,'catalog-'+prefix+id+'-'+i+'.json'));
    items.push(...page.items);
    if(page.next===-1){assert.equal(page.total,items.length);return items;}
  }
  throw Error('unbounded catalog');
}
function program(dir, item) {
  const info=read(path.join(dir,'manifest-'+item.release+'-0.json')).files[0];
  return loadPackage(path.join(dir,'blob-'+info.sha256));
}
const server=http.createServer((req,res)=>{
  const name=req.url.split('/').pop();
  if(!/^[a-z0-9_.-]+$/i.test(name))return res.writeHead(400).end();
  const file=path.join(folder,name);
  if(!fs.existsSync(file))return res.writeHead(404).end();
  const size=fs.statSync(file).size;
  let start=0,end=size-1;
  if(req.headers.range){
    [,start,end]=req.headers.range.match(/^bytes=(\d+)-(\d+)$/).map(Number);
    end=Math.min(end,size-1);
    res.statusCode=206;
    res.setHeader('Content-Range','bytes '+start+'-'+end+'/'+size);
  }
  res.setHeader('Content-Length',end-start+1);
  fs.createReadStream(file,{start,end}).pipe(res);
});
function tap(h,x,y){
  for(const action of [1,3])h.input({type:'touch',action,x,y});
}
async function until(h,pred){
  const deadline=Date.now()+55000;
  while(Date.now()<deadline){
    h.tick();
    if(pred())return;
    if(h.exitCode!==null||h.logs.some(l=>l.message.includes('STORE FAIL')))break;
    await new Promise(resolve=>setTimeout(resolve,6));
  }
  throw Error(JSON.stringify(h.logs.slice(-12)));
}
async function test(profile,action){
  const board=profile.board_id;
  const target=profile.cpu;
  const id=board+'-'+target;
  const [width,height]=target==='xtensa'?[240,320]:[profile.display.width,profile.display.height];
  const old=store(oldDir,id), recent=store(folder,id);
  const previous=action==='self'||action==='legacy';
  const list=catalog(folder,id,'v47-');
  const s3=target==='xtensa';
  const want=action==='add'?(s3?'aster.goldminer.party':'aster.reader'):'aster.touchtest';
  const index=list.findIndex(i=>i.id===want);
  assert(index>=0&&index<3);
  const installed=[previous?old:recent];
  if(action==='update')installed.push(program(oldDir,catalog(oldDir,id,'').find(i=>i.id===want)));
  const host=new Host(installed[0],{width,height,network:true,networkCA:'../aster-firmware/config/certificates/roots.pem',storageBytes:128<<20,
    deviceProfile:{board,arch:s3?1:3,platform:'desktop'},catalog:installed,
    memoryStorage:new MemoryFS(),rgb565Frames:true});
  const requests=[];
  for(const f of profile.capabilities)host.features.add(bits[f]);
  if(action==='legacy'||action==='old-abi'){
    if(board==='osptek-p4-st7102')host.features.delete(bits['media-player']);
    const imports=host.imports.bind(host);
    host.imports=()=>{
      const a=imports(), info=a.aster_system_get_info;
      a.aster_system_get_info=(p,n)=>{const rc=info(p,n);if(!rc)host.u32(p+8,0x040500);return rc;};
      return a;
    };
  }
  const original=host.http.text.bind(host.http);
  host.http.text=(...args)=>{
    const v=original(...args);
    if(v===channel||v.startsWith(web+'/')){
      requests.push(v.split('/').pop());
      if(mode==='stage' && v===channel)return web+'/aster-source.json';
      if(mode==='local')return 'http://127.0.0.1:'+server.address().port+'/'+v.split('/').pop();
    }
    return v;
  };
  const logged=s=>host.logs.some(l=>l.message.includes(s));
  try {
    host.start();
    await until(host,()=>logged('STORE page current=1'));
    const pages=requests.filter(s=>s.startsWith('catalog-'));
    if(action==='legacy'||action==='old-abi'){
      // S3 has a compatible Xtensa multiplayer package with no private RV32 memory.
      assert.equal(pages.some(n=>n.startsWith('catalog-v')),s3 && action==='old-abi');
      assert.equal(pages.some(n=>n.startsWith('catalog-extended-')),board==='fakepod-s31');
    }else if(action==='self'){
      tap(host,32,height-30);tap(host,width-45,14);
      await until(host,()=>logged('available=1'));
      tap(host,width-50,height-30);
      await until(host,()=>host.pendingInstall);
      host.stop();host.completeInstall();
      assert.equal(installed[0].manifest.version,recent.manifest.version);
    }else{
      assert(pages.includes('catalog-v47-'+id+'-0.json'),JSON.stringify(requests.slice(0,5)));
      if(action==='browse'){
        const rows=s3?3:4;
        const count=Math.floor(list.length/8)*Math.ceil(8/rows)+Math.ceil((list.length%8)/rows);
        for(let j=2;j<=count;j++){
          tap(host,width-36,height-26);
          await until(host,()=>logged('STORE page current='+j+' total='+count));
        }
      }else{
        const prior=installed.find(x=>x.manifest.id===want);
        assert(logged('STORE version id='+want+' local='+(prior?prior.manifest.version:'none')+' remote='+list[index].version+' state='+(prior?'1':'0')),JSON.stringify(host.logs.slice(-12)));
        tap(host,width-48,s3?98+index*56:136+index*72);
        await until(host,()=>host.pendingInstall);
        host.stop();host.completeInstall();
        const result=installed.find(p=>p.manifest.id===want);
        assert.equal(result?.manifest.version,list[index].version);
        if(want==='aster.goldminer.party')assert(result.assets.has('assets/game.gma'));
      }
    }
    console.log('PASS',mode,board,action,requests.length,'requests');
  }catch(error){console.error(board,action,requests.slice(-4));throw error;}finally{host.stop();}
}
(async()=>{
  if(mode==='local' && process.argv[5])await new Promise(r=>server.listen(0,'127.0.0.1',r));
  // A simulator process shares a single TLS slot. Keep boards isolated.
  if(!process.argv[5]){
    const {fork}=require('node:child_process');
    await Promise.all(['osptek-p4','fakepod-s31','lckfb-s3'].map(name=>new Promise((resolve,reject)=>{
      const worker=fork(__filename,[oldDir,folder,mode,name]);
      worker.on('error',reject);
      worker.on('exit',code=>code===0?resolve():reject(Error(name+' failed '+code)));
    })));
    return;
  }
  const board=read('../aster-sdk/hardware/'+process.argv[5]+'.json');
  for(const action of ['legacy','old-abi','self','browse','update','add'])
    await test(board,action);
})().catch(e=>{console.error(e);process.exitCode=1;}).finally(()=>server.close());
