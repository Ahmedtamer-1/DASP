const fs=require('fs'),assert=require('assert'),DaspLook=require('./look.js');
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
const gl=new Proxy({},{get:(_,k)=> (...args)=>{if(k==='drawElements')seen.push(args[1]); if(/^create/.test(k))return {}; if(/^get.*Parameter$/.test(k))return 1; if(k==='getActiveUniform')return {name:'x'};}});
const mock=async path=>({ok:true,arrayBuffer:async()=>Uint8Array.from(fs.readFileSync(path)).buffer});
(async()=>{
const wasm=(await WebAssembly.instantiate(fs.readFileSync('dist/play.wasm'),{})).instance.exports;wasm.__wasm_call_ctors?.();
let game=wasm.play_new();const room=1<<20, out=wasm.blood_alloc(room*4,16)>>>0;
// Plays with the buttons and stick given, one exact step at a time.
const fresh=()=>{game=wasm.play_new();wasm.play_frame(game,.0165,1.5,0,0,0,0,0,out,room);return game}; // From then on a frame shows its newest step.
const play=(steps,buttons,forward,each=()=>{})=>{for(let i=0;i<steps;i++){wasm.play_frame(game,1/60,1.5,buttons,0,forward,0,0,out,room);each(i)}};
await new Function('gl','fetch','addEventListener','assert','seen','wasm','fresh','DaspLook','play','rest',`
let game;const HERO_HEAD='',scene={},depth={},HEADER=32,entities=[{},{},{}],f=new Float32Array(80);
f.set([1,0,0,0,0,1,0,0,0,0,1,0,0,0,0,1],32);
`+code+`
return (async()=>{for(const id of ['f','m']){
game=fresh();await chooseActor(id);
assert.equal(actor.id,id);
play(45,0,1,()=>readBody());
assert(pose&&pose.bones.every(Number.isFinite)&&pose.model.every(Number.isFinite));
drawPerson(f,[0,1,3],f,false);drawPerson(null,[0,1,3],new Float32Array(16),true);
// A planted foot stays where it is, on the real skeleton in the real game, from standing to sprinting and back.
const soles=rest(id), at=(foot,part)=>{const m=pose.bones,b=(part?[17,21]:[16,20])[foot]*12,p=soles[foot*3+part],q=[0,1,2].map(r=>m[b+r*4]*p[0]+m[b+r*4+1]*p[1]+m[b+r*4+2]*p[2]+m[b+r*4+3]),M=pose.model;return [0,1,2].map(r=>M[r]*q[0]+M[4+r]*q[1]+M[8+r]*q[2]+M[12+r])};
let was=[null,null],worst=0,held=0,total=0;
for(const [name,steps,buttons,forward] of [['stand',40,0,0],['run',90,0,1],['sprint',60,2,1],['stop',80,0,0]])play(steps,buttons,forward,()=>{readBody();total++;
for(const foot of [0,1]){const part=pose.held[foot],p=part?at(foot,part-1):null;if(p&&was[foot]?.part===part){held++;const d=Math.hypot(...p.map((x,k)=>x-was[foot].p[k]));if(d>worst)worst=d}was[foot]=p&&{p,part}}});
console.log(id,'planted feet moved at most',(worst*1000).toFixed(1),'mm a frame,',held,'of',total*2,'foot frames planted');
assert(worst<.006,'a planted foot slides');assert(held>total*2*.22,'feet are hardly ever planted'); // Runners are in the air for most of a stride.
}assert.equal(seen.length,4); console.log('Both actor uploads, foot locking and draw dispatch passed')})()`)(gl,mock,()=>{},assert,seen,wasm,fresh,DaspLook,play,id=>{const b=JSON.parse((()=>{const b=require('zlib').gunzipSync(fs.readFileSync(`pack/rig_${id}.bin.gz`));return b.subarray(4,4+b.readUInt32LE()).toString()})()),v=b.soles;return [...Array(6)].map((_,i)=>v.slice(i*3,i*3+3))});
})().catch(e=>{console.error(e);process.exit(1)});
