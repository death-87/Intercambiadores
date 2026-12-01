import {pipeFrame} from './pipe_path.mjs';

export function hasInletWeld(node) {
 return node.origin.id !== 'origin' && ['plain','socket'].includes(node.origin.endType) && !node.hideInletWeld;
}

export function weldDimensions(result) {
 const weldedPorts = new Set(result.nodes.filter(hasInletWeld).map(node => node.parentPort));
 return result.nodes
  .filter(node => node.kind === 'pipe' && hasInletWeld(node) && weldedPorts.has(node.id + ':out'))
  .map(pipe => ({
   pipe,
   distance: pipe.length,
   midpoint: pipeFrame(pipe, pipe.length / 2).point,
   points: Array.from({length: 25}, (_, index) => pipeFrame(pipe, pipe.length * index / 24).point),
  }));
}
