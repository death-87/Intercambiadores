// Los inicios independientes y los puntos de una forma comparten el editor.
export const DIRECTIONS = {
 '+X':[1,0,0], '-X':[-1,0,0], '+Y':[0,1,0],
 '-Y':[0,-1,0], '+Z':[0,0,1], '-Z':[0,0,-1],
};

export function startPortId(start) {
 return (start.hostId ? 'shape-' : 'line-') + start.id + '/start';
}

export function isFreeOrigin(id) {
 return id === 'origin' || /^line-[a-zA-Z0-9_-]{1,48}\/start$/.test(id);
}

export const CONNECTION_SHAPES = ['box','cylinder','tank'];

export function validateLineStarts(design,catalog) {
 const starts = Object.hasOwn(design,'lineStarts') ? design.lineStarts : [];
 if (!Array.isArray(starts) || starts.length > 40) throw Error('Se admiten hasta 40 puntos de inicio adicionales.');
 const ids = new Set();
 for (const start of starts) {
  if (!start || typeof start.id !== 'string' || !/^[a-zA-Z0-9_-]{1,48}$/.test(start.id) ||
      ids.has(start.id) || typeof start.name !== 'string' || !start.name.trim() || start.name.length > 60 ||
      typeof start.direction !== 'string' || !Object.hasOwn(DIRECTIONS,start.direction) || !Array.isArray(start.position) ||
      start.position.length !== 3 || start.position.some(x => !Number.isFinite(x) || Math.abs(x) > 1e7))
   throw Error('Revisa el nombre, dirección y coordenadas del inicio.');
  if (Object.hasOwn(start,'hostId') && !design.externalObjects?.some(
      object => object.id === start.hostId && CONNECTION_SHAPES.includes(object.kind)))
   throw Error('El punto requiere una forma o estanque existente.');
  if (Object.hasOwn(start,'flange')) {
   const flange = start.flange;
   const row = catalog.items.find(item => item.nps === flange?.nps);
   if (!start.hostId || !row || typeof flange.rating !== 'string' ||
       !Object.hasOwn(row.flanges,flange.rating) || !Number.isFinite(flange.neckMM) ||
       flange.neckMM < 0 || flange.neckMM > 100000)
    throw Error('Revisa la medida nominal, clase y longitud del cuello de la salida.');
  }
  ids.add(start.id);
 }
 return starts;
}

// Misma rotación XYZ que usa el grupo de la forma en el visor.
function rotateXYZ(vector, angles) {
 const [x,y,z] = vector;
 const [rx,ry,rz] = angles.map(angle => angle * Math.PI / 180);
 const [cx,cy,cz] = [rx,ry,rz].map(Math.cos);
 const [sx,sy,sz] = [rx,ry,rz].map(Math.sin);
 const u = cz*x - sz*y;
 const v = sz*x + cz*y;
 const w = -sy*u + cy*z;
 return [cy*u + sy*z, cx*v - sx*w, sx*v + cx*w];
}

export function linePorts(design,catalog) {
 return (design.lineStarts || []).map(start => {
  const host = (design.externalObjects || []).find(object => object.id === start.hostId);
  const direction = DIRECTIONS[start.direction];
  const axis = host ? rotateXYZ(direction,host.rotation) : direction;
  const base = host ? rotateXYZ(start.position,host.rotation).map((x,i) => x + host.position[i]) : start.position;
  const label = host ? host.tag + ' · ' + start.name : start.name;
  const id = startPortId(start);
  if (!start.flange) return {id,position:base,axis,label,nps:null,endType:'plain',rating:null};
  const {nps,rating,neckMM} = start.flange;
  const flangeSpec = catalog.items.find(item => item.nps === nps).flanges[rating];
  const flangeStart = base.map((x,i) => x + axis[i]*neckMM);
  const position = flangeStart.map((x,i) => x + axis[i]*flangeSpec.lengthMM);
  return {id,position,axis,label,nps,rating,endType:'flanged',flangeSpec,
   shapeOutlet:{localBase:start.position,localAxis:direction,neckMM,hostId:host.id}};

 });
}
