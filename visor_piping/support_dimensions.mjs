import {pipeFrame} from './pipe_path.mjs';

export function supportDimensions(design, result) {
 const pipes = new Map(result.nodes.filter(node => node.kind === 'pipe').map(node => [node.id, node]));
 const positions = new Map();
 for (const pipe of pipes.values()) {
  let previous = pipe;
  let offset = 0;
  const route = [pipe];
  while (previous.origin?.endType === 'plain' && previous.inletType === 'plain') {
   const connection = previous.parentPort || '';
   const parent = connection.endsWith(':out') && pipes.get(connection.slice(0, -4));
   if (!parent) break;
   offset += parent.length;
   route.unshift(parent);
   previous = parent;
  }
  positions.set(pipe.id, {root: previous.id, offset, route});
 }

 const groups = new Map();
 for (const support of design.externalObjects || []) {
  const pipe = pipes.get(support.seatPipe);
  if (support.kind !== 'support' || !pipe || !Number.isFinite(support.seatMM) ||
      support.seatMM < 0 || support.seatMM > pipe.length) continue;
  const position = positions.get(pipe.id);
  if (!groups.has(position.root)) groups.set(position.root, []);
  groups.get(position.root).push({support, pipe, distance: position.offset + support.seatMM});
 }

 const rows = [];
 for (const supports of groups.values()) {
  supports.sort((a, b) => a.distance - b.distance || positions.get(a.pipe.id).route.length - positions.get(b.pipe.id).route.length || a.support.id.localeCompare(b.support.id));
  for (let i = 1; i < supports.length; i++) {
   const a = supports[i - 1], b = supports[i];
   const route = positions.get(b.pipe.id).route.slice(positions.get(a.pipe.id).route.length - 1);
   const points = [];
   const distance = b.distance - a.distance;
   let halfway = distance / 2;
   let midpoint;
   for (const pipe of route) {
    const start = pipe === a.pipe ? a.support.seatMM : 0;
    const end = pipe === b.pipe ? b.support.seatMM : pipe.length;
    const length = end - start;
    if (!midpoint && halfway <= length) midpoint = pipeFrame(pipe, start + halfway).point;
    halfway -= length;
    for (let j = 0; j <= 24; j++) points.push(pipeFrame(pipe, start + length * j / 24).point);
   }
   rows.push({from: a.support, to: b.support, distance, points, midpoint: midpoint || points.at(-1)});
  }
 }
 return rows;
}
