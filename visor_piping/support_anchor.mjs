import {pipeFrame,pipeDistance} from './pipe_path.mjs';
import {supportPosition} from './external.mjs';
export function seatedSupport(object,pipe,mm,reference='start'){
 const {axis}=pipeFrame(pipe,mm),h=Math.hypot(axis[0],axis[1]);if(h<.05)throw Error('El soporte '+object.tag+' necesita un punto de apoyo no vertical.');
 const along=axis,across=[-axis[1]/h,axis[0]/h,0],up=[-axis[2]*across[1],axis[2]*across[0],h];
 const y=Math.asin(Math.max(-1,Math.min(1,up[0]))),x=Math.abs(up[0])<.9999999?Math.atan2(-up[1],up[2]):Math.atan2(across[2],across[1]),z=Math.abs(up[0])<.9999999?Math.atan2(-across[0],along[0]):0;
 const rotation=[x,y,z].map(v=>v*180/Math.PI),wall=Math.min(5,object.a/8,object.height/4);
 return {seatPipe:pipe.id,seatMM:mm,seatOD:pipe.odMM,seatReference:reference,seatDistanceMM:reference==='end'?pipe.length-mm:mm,rotation,position:supportPosition(pipe,mm/pipe.length,object.height+wall,rotation)};
}
export function translatedSupport(support, displacement, pipes) {
 const position = support.position.map((coordinate, axis) => coordinate + displacement[axis]);
 const moved = {...support, position};
 if (!support.seatPipe) return moved;
 const candidates = [...pipes].sort((a,b) => Number(b.id === support.seatPipe) - Number(a.id === support.seatPipe));
 for (const pipe of candidates) {
  try {
   const pose = seatedSupport(support, pipe, pipeDistance(pipe, position), support.seatReference);
   if (Math.hypot(...pose.position.map((coordinate, axis) => coordinate - position[axis])) <= .05) {
    return {...moved, ...pose, position};
   }
  } catch {
   // El tramo puede ser vertical y no admitir un asiento.
  }
 }
 for (const key of ['seatPipe','seatMM','seatOD','seatReference','seatDistanceMM']) delete moved[key];
 return moved;
}
export function followLockedSupports(next,previousLayout,nextLayout){
 if(!next.supportsLocked)return;
 const oldPipes=new Map(previousLayout.nodes.map(n=>[n.id,n])),newPipes=new Map(nextLayout.nodes.map(n=>[n.id,n]));
 for(const support of next.externalObjects||[]){
  if(support.kind!=='support'||!support.seatPipe)continue;
  const pipe=newPipes.get(support.seatPipe),old=oldPipes.get(support.seatPipe);
  if(!pipe||pipe.kind!=='pipe')throw Error('El soporte '+support.tag+' está anclado a un tramo que se eliminaría. Desbloquéalo o reasígnalo primero.');
  const reference=support.seatReference||'start',distance=support.seatDistanceMM??(reference==='end'?(old?.length??pipe.length)-support.seatMM:support.seatMM),mm=reference==='end'?pipe.length-distance:distance;
  if(!Number.isFinite(mm)||mm<0||mm>pipe.length)throw Error('El tramo no tiene largo suficiente para conservar la distancia del soporte '+support.tag+'.');
  Object.assign(support,seatedSupport(support,pipe,mm,reference));
 }
}
