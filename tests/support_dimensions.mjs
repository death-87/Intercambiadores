import assert from 'node:assert/strict';
import {supportDimensions} from '../visor_piping/support_dimensions.mjs';
const pipe={id:'p',kind:'pipe',start:[0,0,0],axis:[1,0,0],normal:[0,1,0],length:2000};const d={externalObjects:[{id:'b',tag:'S2',kind:'support',seatPipe:'p',seatMM:1300},{id:'a',tag:'S1',kind:'support',seatPipe:'p',seatMM:300},{id:'free',kind:'support',position:[0,0,0]}]};const rows=supportDimensions(d,{nodes:[pipe]});assert.equal(rows.length,1);assert.equal(rows[0].distance,1000);assert.equal(rows[0].from.tag,'S1');assert.deepEqual(rows[0].points[0],[300,0,0]);assert.deepEqual(rows[0].points.at(-1),[1300,0,0]);console.log('Cotas: orden de soportes, distancia y puntos sobre eje OK');

const continuation = {
 ...pipe, id: 'p2', parentPort: 'p:out', origin: {endType: 'plain'},
 inletType: 'plain', start: [2000, 0, 0],
};
d.externalObjects.push({id: 'c', tag: 'S3', kind: 'support', seatPipe: 'p2', seatMM: 500});
const acrossWeld = supportDimensions(d, {nodes: [pipe, continuation]});
assert.equal(acrossWeld.length, 2);
assert.equal(acrossWeld[1].distance, 1200);
assert.deepEqual(acrossWeld[1].midpoint, [1900, 0, 0]);
assert.deepEqual(acrossWeld[1].points.at(-1), [2500, 0, 0]);
