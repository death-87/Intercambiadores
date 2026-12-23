// A closure links two existing faces without reversing the component tree.
// Same nominal gasket allowance as the rest of the viewer.
const gap=3,tolerance=.05;
const dot=(a,b)=>a.reduce((s,x,i)=>s+x*b[i],0);
const offset=(a,b)=>b.position.map((x,i)=>x-a.position[i]-gap*a.axis[i]);
export const isEquipmentPort=p=>Boolean(p?.equipmentId||p?.shapeOutlet);
function check(a,b){
 if(!a||!b||isEquipmentPort(a)||!isEquipmentPort(b)||!a.id.endsWith(':out')||
    a.endType!=='flanged'||b.endType!=='flanged')throw Error('Elige una brida terminal y una boquilla enflanchada libres.');
 if(a.nps!==b.nps)throw Error('La línea es de '+a.nps+'″ y la boquilla de '+b.nps+'″. Si ambas medidas son reales, coloca una reducción antes de la brida terminal.');
 if(a.rating!==b.rating)throw Error('Clases distintas: '+a.rating+' y '+b.rating+'. Revisa las dos bridas.');
 if(dot(a.axis,b.axis)>-0.99999999)throw Error('Las caras deben estar enfrentadas. Revisa la orientación de la boquilla o del último tramo.');
 const f=a.flangeSpec,g=b.flangeSpec;
 if(f&&g&&(f.boltCount!==g.boltCount||Math.abs(f.pitchMM-g.pitchMM)>1))throw Error('Los patrones de pernos son distintos.');
}
export function reserveJoins(d,ports,used){
 const joins=d.faceJoins??[];
 if(!Array.isArray(joins)||joins.length>ports.size/2)throw Error('Lista de uniones inválida.');
 for(const j of joins){
  const a=ports.get(j?.line),b=ports.get(j?.nozzle);
  if(!a||!b||used.has(a.id)||used.has(b.id))throw Error('Una unión ocupa esa conexión. Usa Unir → Separar antes de modificarla.');
  check(a,b);
  if(Math.hypot(...offset(a,b))>tolerance)throw Error('El cambio separaría dos bridas unidas. Primero usa Unir → Separar.');
  used.add(a.id);used.add(b.id);
 }
}
export function planJoin(design,result,line,nozzle,mode){
 const a=result.freePorts.find(p=>p.id===line),b=result.freePorts.find(p=>p.id===nozzle);
 check(a,b);
 const delta=offset(a,b),advance=dot(delta,a.axis);
 const lateral=Math.hypot(...delta.map((x,i)=>x-advance*a.axis[i]));
 const d=structuredClone(design);
 const mm=x=>Number(x.toFixed(2))+' mm';
 let note='Las caras ya coinciden.';
 if(Math.hypot(...delta)>tolerance){
  if(mode==='pipe'){
   if(lateral>tolerance)throw Error('Desfase lateral de '+mm(lateral)+'. Ajustar el largo no lo corrige. Revisa la posición o elige mover el equipo.');
   const terminal=result.nodes.find(n=>n.id+':out'===line);
   const pipe=terminal?.kind==='pipe'?terminal:result.nodes.find(n=>n.id+':out'===terminal?.parentPort);
   if(!pipe||pipe.kind!=='pipe'||pipe.pipeCurveDeg||pipe.nippleType||dot(pipe.axis,a.axis)<.99999999||
      !['flange','flangeSW','pipe'].includes(terminal.kind))throw Error('Se requiere un tubo recto ajustable inmediatamente antes de la brida. Puede usarse Mover equipo.');
   const c=d.components.find(c=>c.id===pipe.id);
   const next=c.lengthMM+advance;
   if(next<10||next>100000)throw Error('El largo resultante de '+c.tag+' sería '+mm(next)+'. Revisa la posición del equipo.');
   note=c.tag+' pasa de '+mm(c.lengthMM)+' a '+mm(next)+'. El equipo queda fijo.';
   c.lengthMM=next;
  }else if(mode==='equipment'){
   const host=b.equipmentId?d.equipments.find(e=>e.id===b.equipmentId):d.externalObjects.find(e=>e.id===b.shapeOutlet.hostId);
   const same=p=>b.equipmentId?p?.equipmentId===b.equipmentId:p?.shapeOutlet?.hostId===b.shapeOutlet.hostId;
   if([...result.ports.values()].some(p=>same(p)&&!result.freePorts.includes(p)))throw Error('Este equipo ya tiene otra conexión. No se moverá.');
   host.position=host.position.map((x,i)=>x-delta[i]);
   note='Mover '+host.tag+' en XYZ: '+delta.map(x=>mm(-x)).join(' / ')+'. La línea queda fija.';
  }else throw Error('Selecciona el ajuste.');
 }
 (d.faceJoins??=[]).push({line,nozzle});
 return {design:d,note:note+' Separación entre caras: 3 mm (modelo).'};
}
