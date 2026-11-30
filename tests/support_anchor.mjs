import {splitPipe,removeWeld} from '../visor_piping/split_pipe.mjs';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import {compute} from '../visor_piping/model.mjs';
import {followLockedSupports,seatedSupport} from '../visor_piping/support_anchor.mjs';
const catalog=JSON.parse(fs.readFileSync(new URL('../visor_piping/catalogo.json',import.meta.url))),example=JSON.parse(fs.readFileSync(new URL('../visor_piping/ejemplo.json',import.meta.url))),base={...example,components:[{...example.components[0],lengthMM:2000}],supportsLocked:true};
let layout=compute(base,catalog),pipe=layout.nodes[0];const support={id:'sup',tag:'SOP-1',kind:'support',a:200,b:400,height:100,position:[0,0,0],rotation:[0,0,0]};base.externalObjects=[{...support,...seatedSupport(support,pipe,500)},{...support,id:'end',tag:'SOP-2',...seatedSupport(support,pipe,1700,'end')}];
const changed=structuredClone(base);Object.assign(changed.components[0],{pipeXMM:150,pipeYMM:-700,pipeZMM:800,pipePitchDeg:20,pipeYawDeg:35,pipeCurveDeg:25,pipeCurveRollDeg:90,lengthMM:3000});const next=compute(changed,catalog);followLockedSupports(changed,layout,next);const near=(a,b)=>assert.ok(Math.hypot(...a.map((x,i)=>x-b[i]))<.001);
assert.equal(changed.externalObjects[0].seatMM,500);assert.equal(changed.externalObjects[1].seatMM,2700);assert.equal(changed.externalObjects[1].seatDistanceMM,300);near(changed.externalObjects[0].position,seatedSupport(support,next.nodes[0],500).position);assert.notDeepEqual(changed.externalObjects[0].rotation,base.externalObjects[0].rotation);
const legacy=structuredClone(changed);delete legacy.externalObjects[1].seatDistanceMM;followLockedSupports(legacy,next,next);assert.equal(legacy.externalObjects[1].seatDistanceMM,300);
const free=structuredClone(changed);free.supportsLocked=false;const frozen=JSON.stringify(free.externalObjects);followLockedSupports(free,next,layout);assert.equal(JSON.stringify(free.externalObjects),frozen);
const short=structuredClone(base);short.components[0].lengthMM=100;assert.throws(()=>followLockedSupports(short,layout,compute(short,catalog)),/largo suficiente/);const removed=structuredClone(base);removed.components=[];assert.throws(()=>followLockedSupports(removed,layout,compute(removed,catalog)),/eliminaría/);
console.log('Soportes anclados: traslación, giro, inclinación, curva, distancia inicio/final, reapertura y protección de tramo corto OK');

const split=splitPipe(base,base.components[0].id,1000,catalog,'p2'),splitLayout=compute(split.design,catalog);followLockedSupports(split.design,layout,splitLayout);assert.equal(split.design.externalObjects[1].seatPipe,'p2');near(split.design.externalObjects[1].position,base.externalObjects[1].position);const joined=removeWeld(split.design,'p2',catalog);followLockedSupports(joined.design,splitLayout,compute(joined.design,catalog));near(joined.design.externalObjects[1].position,base.externalObjects[1].position);
