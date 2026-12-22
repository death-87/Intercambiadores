import assert from 'node:assert/strict';
import fs from 'node:fs';
import {sortComponents} from '../visor_piping/equipment.mjs';
import {startPortId} from '../visor_piping/line_starts.mjs';
import {blankDesign,compute,materialRows} from '../visor_piping/model.mjs';
import {hasInletWeld} from '../visor_piping/weld_dimensions.mjs';

const fixture = name => JSON.parse(fs.readFileSync(new URL('../visor_piping/'+name,import.meta.url)));
const catalog = fixture('catalogo.json');
const pipe = fixture('ejemplo.json').components[0];
const independent = {id:'return',name:'Retorno',position:[200,300,400],direction:'+Y'};
const attached = {id:'outlet',name:'Salida',hostId:'form',position:[500,0,300],direction:'+X'};
const form = {id:'form',kind:'box',tag:'Forma',a:1000,b:800,height:600,position:[1000,2000,3000],rotation:[0,0,90]};
const equipment = {
 id:'equipment',tag:'E-1',position:[0,0,0],rotationDeg:0,
 asset:{format:'three-buffer-v1',data:{object:{type:'Group',uuid:'test'}}},
 ports:[{id:'n1',tag:'N1',nps:2,rating:'150#',position:[0,0,600],axis:[0,0,1]}],
};
const design = {
 ...blankDesign(),
 lineStarts:[independent,attached],externalObjects:[form],equipments:[equipment],
 components:[
  {...pipe,id:'main',parentPort:'origin'},
  {...pipe,id:'return',parentPort:startPortId(independent)},
  {...pipe,id:'after',parentPort:'return:out'},
  {...pipe,id:'outlet',parentPort:startPortId(attached)},
 ],
};
const layout = compute(JSON.parse(JSON.stringify(design)),catalog);
assert.deepEqual(layout.nodes[0].start,[0,0,0]);
assert.deepEqual(layout.nodes[1].start,[200,300,400]);
assert.deepEqual(layout.nodes[1].axis,[0,1,0]);
assert.equal(hasInletWeld(layout.nodes[1]),false);
assert.ok(layout.ports.has('return:in'));
assert.deepEqual(layout.nodes[3].start,[1000,2500,3300]);
assert.ok(layout.nodes[3].axis[1] > .9999);

const moved = structuredClone(design);
moved.externalObjects[0].position[2] += 200;
assert.equal(compute(moved,catalog).nodes[3].start[2],3500);
moved.components.find(c=>c.id==='return').parentPort='eq-equipment/n1';
const connected = sortComponents(moved,catalog);
const assembly = compute(connected,catalog);
const downstream = assembly.nodes.find(n=>n.id==='after');
assert.ok(downstream.start[2]>600);
assert.ok(assembly.freePorts.some(p=>p.id===startPortId(independent)));
assert.throws(()=>compute({...design,externalObjects:[]},catalog),/existente/);
assert.throws(()=>compute({...design,lineStarts:[independent,independent]},catalog),/inicio/);
console.log(JSON.stringify({design:connected,materials:materialRows(assembly,catalog)}));
