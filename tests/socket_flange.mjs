import assert from 'node:assert/strict';
import fs from 'node:fs';
import {compute} from '../visor_piping/model.mjs';
import {replaceComponent} from '../visor_piping/replace_component.mjs';
import {socketFlange} from '../visor_piping/socket_flange.mjs';
const read=name=>JSON.parse(fs.readFileSync(new URL('../visor_piping/'+name+'.json',import.meta.url)));
const catalog=read('catalogo'),d=read('ejemplo');
d.components.length=2;
let count=0;
for(const {nps,flanges} of catalog.items.filter(r=>r.nps<=3)){
 for(const [rating,f] of Object.entries(flanges)){
  for(const c of d.components)Object.assign(c,{rating,nps});
  const sw=socketFlange(nps,rating,f);
  assert(sw.depth>=sw.base-f.thicknessMM&&sw.depth<sw.base);
  assert(sw.socketID>f.odMM&&sw.socketID<sw.hub);
  const copy=replaceComponent(d,'f1','flangeSW',catalog);
  const n=compute(copy,catalog).nodes.at(-1);
  assert.equal(n.length,sw.lengthMM);
  if(nps===2&&rating==='300#')assert.equal(n.length,33.5875);
  copy.components.push({...copy.components[1],id:'back',tag:'BACK',parentPort:'f1:out',lengthMM:55});
  const back=compute(JSON.parse(JSON.stringify(copy)),catalog).nodes.at(-1);
  assert(back.reverse);
  assert.equal(back.length,55);
  count++;
 }
}
assert.equal(count,24);
assert.equal(socketFlange(4,'150#',{}),null);
console.log(count,'SW OK');
