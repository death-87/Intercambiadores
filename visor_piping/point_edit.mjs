import {annotationPoint} from './details.mjs';
import {pipeDistance, pipeFrame} from './pipe_path.mjs';
import {splitPipe} from './split_pipe.mjs';

export function pointReferences(node, layout, design) {
  const inlet = layout.nodes.find(part => node.parentPort === part.id + ':out');
  const outlet = layout.nodes.find(part => part.parentPort === node.id + ':out');
  const references = [
    {id: 'start', offset: 0, sign: 1, label: 'Inicio' + (node.weldTag ? ' · ' + node.weldTag : inlet ? ' · ' + inlet.tag : '')},
    {id: 'end', offset: node.length, sign: -1, label: 'Salida' + (outlet?.weldTag ? ' · ' + outlet.weldTag : '')},
  ];
  for (const support of design.externalObjects || []) {
    if (support.kind !== 'support') continue;
    const [rx, ry] = support.rotation.map(deg => deg * Math.PI / 180);
    const top = [Math.sin(ry), -Math.sin(rx) * Math.cos(ry), Math.cos(rx) * Math.cos(ry)];
    const position = support.position.map((value, axis) => value + top[axis] * support.height);
    const offset = pipeDistance(node, position);
    const station = pipeFrame(node, offset).point;
    if (Math.hypot(...station.map((value, axis) => value - position[axis])) > node.odMM / 2 + 1) continue;
    references.push({id: 'support:'+support.id, offset, sign: 1, label: support.tag+' · hacia la salida'});
  }
  return references;
}

export function insertionDistance(node, kind, reference, distance) {
  if (!node || node.kind !== 'pipe') throw Error('Selecciona un tramo de tubo.');
  if (!reference || !Number.isFinite(distance)) throw Error('Ingresa una distancia en milímetros.');
  const offset = reference.offset + reference.sign * distance;
  if (offset <= 0 || offset >= node.length) throw Error('El punto debe quedar dentro del tramo.');
  if (kind !== 'reference' && (offset < 10 || node.length - offset < 10)) {
    throw Error('Deja al menos 10 mm a cada extremo del tramo.');
  }
  return offset;
}

export function insertPoint(design, layout, node, kind, offset, catalog, id) {
  insertionDistance(node, kind, {offset: 0, sign: 1}, offset);
  if (kind === 'weld') return splitPipe(design, node.id, offset, catalog, id);
  if (kind === 'bend') {
    const split = splitPipe(design, node.id, offset, catalog, id);
    const continuation = split.design.components.find(component => component.id === id);
    delete continuation.weldTag;
    continuation.hideInletWeld = true;
    return {design: split.design, newId: id};
  }
  const point = pipeFrame(node, offset).point;
  if ((design.annotations || []).some(annotation => annotation.hostId === node.id &&
    Math.hypot(...annotationPoint(annotation, layout, design).map((value, axis) => value - point[axis])) < .001)) {
    throw Error('Ya hay una marca en este punto.');
  }
  const next = structuredClone(design);
  next.annotations ||= [];
  const existing = new Set(next.annotations.map(annotation => annotation.number));
  let sequence = 1;
  while (existing.has('PT-' + String(sequence).padStart(2, '0'))) sequence++;
  const number = 'PT-' + String(sequence).padStart(2, '0');
  next.annotations.push({
    id, number, hostType: 'component', hostId: node.id,
    coordinates: [offset / node.length, 0, 0],
    text: 'Punto de referencia', style: 'both', color: '#276caa', offsetX: 55, offsetY: -46,
  });
  return {design: next, number};
}
