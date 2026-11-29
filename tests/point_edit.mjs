import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {compute} from '../visor_piping/model.mjs';
import {annotationPoint} from '../visor_piping/details.mjs';
import {insertionDistance, insertPoint, pointReferences} from '../visor_piping/point_edit.mjs';

const load = filename => JSON.parse(readFileSync(new URL('../visor_piping/'+filename, import.meta.url)));
const catalog = load('catalogo.json');
const design = load('ejemplo.json');
const first = {...design.components[0], pipeZMM:261.9, nps:12, outNps:12};
design.components = [first,{...first,id:'next',tag:'P2',parentPort:first.id+':out',lengthMM:700,weldTag:'W001'}];
design.externalObjects = [
  {id:'sp18',tag:'SP-18',kind:'support',a:60,b:300,height:100,position:[250,0,0],rotation:[0,0,0]},
  {id:'sp19',tag:'SP-19',kind:'support',a:60,b:300,height:100,position:[1250,0,0],rotation:[0,0,0]},
];
const layout = compute(design,catalog);
const node = layout.nodes[0];
const references = pointReferences(node,layout,design);
assert.deepEqual(references.map(reference=>reference.id),['start','end','support:sp18']);
assert.match(references[1].label,/W001/);
assert.equal(insertionDistance(node,'weld',references[1],500),500);
assert.equal(insertionDistance(node,'reference',references[2],150),400);
assert.throws(()=>insertionDistance(node,'weld',references[0],5),/10 mm/);
assert.throws(()=>insertionDistance(node,'reference',references[0],0),/dentro del tramo/);

const reference = insertPoint(design,layout,node,'reference',400,catalog,'new-reference');
assert.equal(reference.number,'PT-01');
assert.deepEqual(annotationPoint(reference.design.annotations[0],layout,reference.design),[400,0,261.9]);
assert.throws(()=>insertPoint(reference.design,layout,node,'reference',400,catalog,'dup'),/Ya hay una marca/);
assert.equal(reference.design.components.length,2);
for(const kind of ['weld','bend']){
  const split = insertPoint(reference.design,layout,node,kind,300,catalog,'split');
  const result = compute(split.design,catalog);
  const midpoint = result.nodes.find(part=>part.id==='split');
  assert.deepEqual(midpoint.start,[300,0,261.9]);
  assert.deepEqual(result.nodes.at(-1).end,layout.nodes.at(-1).end);
  assert.equal(result.nodes.at(-1).parentPort,'split:out');
  assert.equal(midpoint.weldTag,kind==='weld'?'W002':undefined);
  assert.equal(Boolean(midpoint.hideInletWeld),kind==='bend');
  assert.deepEqual(annotationPoint(split.design.annotations[0],result,split.design),[400,0,261.9]);
  assert.deepEqual(split.design.externalObjects,design.externalObjects);
}
assert.equal(design.components.length,2);
