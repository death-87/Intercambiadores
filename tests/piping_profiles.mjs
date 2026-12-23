import assert from 'node:assert/strict';
import fs from 'node:fs';
import {dimensions} from '../visor_piping/parts.mjs';
import {compute,materialRows,blankDesign} from '../visor_piping/model.mjs';
const catalog=JSON.parse(fs.readFileSync(new URL('../visor_piping/catalogo.json',import.meta.url)));
const ref=catalog.items.find(i=>i.nps===1.25).flanges['150#'];
assert.equal(dimensions('NPT90',1.25,'150#',ref).radiusMM,51);
assert.equal(dimensions('SWT',1.25,'150#',ref).branchLengthMM,39.5);
let total=0;
for(const {nps,flanges} of catalog.items)for(const [rating,f] of Object.entries(flanges)){
 for(const [profile,p] of Object.entries(catalog.profiles)){
  if(nps>3&&p.exit!=='flanged'||profile==='BUSH'&&nps===.5)continue;
  const c={kind:p.kind,id:'c1',tag:'T1',profile,parentPort:'origin',rating,nps,branchNps:nps,outNps:.5,lengthMM:100,radiusMM:100,branchLengthMM:100,rollDeg:0,bendAngle:90,valveType:'gate',reduction:'concentric',outletEnd:'welded',branchEnd:'welded',...dimensions(profile,nps,rating,f)};
  const d=blankDesign();d.components=[c];
  const r=compute(d,catalog);
  assert.equal(materialRows(r,catalog)[0].description,p.label);
  assert.equal(r.ports.has('c1:out'),p.exit!=='closed');
  if(p.kind==='tee')assert.equal(r.ports.get('c1:branch').endType,r.ports.get('c1:out').endType);
  if(profile==='BUSH')assert.equal(r.ports.get('c1:out').nps,.5);
  if(p.exit==='flanged'){
   d.components.push({...c,id:'c2',tag:'T2',parentPort:'c1:out'});
   assert.equal(compute(d,catalog).nodes[1].endType,profile==='TH'?'threaded':'plain');
  }
  total++;
 }
}
console.log(total,'profiles OK');
