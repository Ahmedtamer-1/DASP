const fs=require('fs'),assert=require('assert');
for(const id of ['f','m']){
 const buf=fs.readFileSync(id+'.bin'),n=buf.readUInt32LE(),k=buf.readUInt32LE(4);
 assert.equal(buf.length,8+n*28+4*k);
 let movable=0;
 for(let i=0;i<n;i++){
   for(let j=0;j<6;j++)assert(Number.isFinite(buf.readFloatLE(8+28*i+j*4)));
   if(buf[8+28*i+27])movable++;
 }
 for(let i=0;i<k;i++)assert(buf.readUInt32LE(8+n*28+4*i)<n);
 assert(movable>0 && k%3===0);
 console.log(id,n,k/3,movable);
}
const html=fs.readFileSync('index.html','utf8');
new Function(html.split('<script>')[1].split('</script>')[0]);
const code=html.slice(html.indexOf('let actor=null'),html.indexOf('function render(f, now, dt)'));
const seen=[];
const gl=new Proxy({},{get:(_,k)=> (...args)=>{if(k==='drawElements')seen.push(args[1]); if(k==='createVertexArray')return {};}});
const mock=async path=>({ok:true,arrayBuffer:async()=>Uint8Array.from(fs.readFileSync(path)).buffer});
new Function('gl','fetch','addEventListener','assert','seen',`
const HEADER=32,entities=[{},{},{}],f=new Float32Array(80);
f.set([1,0,0,0,0,1,0,0,0,0,1,0,0,0,0,1],32);
`+code+`
return (async()=>{for(const id of ['f','m']){
await chooseActor(id);
assert.equal(actor.id,id);
for(let k=1;k<=45;k++){f[44]=k*.06;moveActor(f,k*16);}
assert(swing.every(Number.isFinite));
drawAll(f,{},true);drawAll(f,{},false);
}assert.equal(seen.length,4); console.log('Both actor uploads, swing and draw dispatch passed')})()`)(gl,mock,()=>{},assert,seen);
