import {pipeFrame} from './pipe_path.mjs';

export const EXTERNAL_TYPES={support:'Soporte de concreto',tank:'Estanque de almacenamiento',box:'Equipo rectangular',cylinder:'Equipo cilíndrico'};

export function supportTagSeries(tag) {
 const match = tag.trim().match(/^(.*?)[\s_-]*(\d+)$/u);
 const prefix = match?.[1].trim().replace(/[\s_-]+/g, '-').toLocaleUpperCase('es');
 return prefix && /\p{L}/u.test(prefix) ? prefix : null;
}

export function shiftSupportTags(supports, selected, delta) {
 if (!Number.isSafeInteger(delta) || delta === 0) throw Error('Indica un aumento o una disminución con un número entero.');
 const numberAtEnd = /^(.*?)([0-9]+)$/u;
 const canonicalTag = tag => {
  const series = supportTagSeries(tag);
  const suffix = tag.trim().match(/[0-9]+$/u);
  return series && suffix ? JSON.stringify([series, String(BigInt(suffix[0]))]) : tag.trim().toLocaleUpperCase('es');
 };
 const occupied = new Set(supports.filter(support => !selected.has(support.id)).map(support => canonicalTag(support.tag)));
 const changed = new Map();
 for (const support of supports) {
  if (!selected.has(support.id)) continue;
  const parts = support.tag.trim().match(numberAtEnd);
  if (!parts) throw Error('El TAG ' + support.tag + ' termina sin número.');
  const number = BigInt(parts[2]) + BigInt(delta);
  if (number < 1n) throw Error('El TAG ' + support.tag + ' quedaría con un número menor que 1.');
  const suffix = parts[2].startsWith('0') ? String(number).padStart(parts[2].length, '0') : String(number);
  const tag = parts[1] + suffix;
  if (tag.length > 60) throw Error('El TAG ' + tag + ' supera los 60 caracteres.');
  const key = canonicalTag(tag);
  if (occupied.has(key)) throw Error('El TAG ' + tag + ' ya está en uso. Revisa la selección o el desplazamiento.');
  occupied.add(key);
  changed.set(support.id, tag);
 }
 return changed;
}

export function validateExternalObjects(objects=[]){
 if(!Array.isArray(objects)||objects.length>100)throw Error('Se admiten hasta 100 elementos externos.');
 const ids=new Set();
 for(const object of objects){
  if(!object||typeof object.id!=='string'||!/^[a-zA-Z0-9_-]{1,64}$/.test(object.id)||ids.has(object.id)||
   !Object.hasOwn(EXTERNAL_TYPES,object.kind)||typeof object.tag!=='string'||!object.tag.trim()||object.tag.length>60)
   throw Error('Identificación de elemento externo inválida.');
  ids.add(object.id);
  if(object.kind==='tank' && Object.hasOwn(object,'tagPlacement') && !['top','side','hidden'].includes(object.tagPlacement))
   throw Error('Ubicación del TAG de estanque inválida.');
  if(object.kind==='support' && Object.hasOwn(object,'comment') &&
     (typeof object.comment!=='string'||Array.from(object.comment).length>500))
   throw Error('El comentario del soporte admite hasta 500 caracteres.');
  for(const [key,limit] of [['position',10000000],['rotation',360]]){
   const values=object[key];
   if(!Array.isArray(values)||values.length!==3||values.some(value=>!Number.isFinite(value)||Math.abs(value)>limit))
    throw Error('Posición o rotación de elemento externo inválida.');
  }
  if([object.a,object.b,object.height].some(value=>!Number.isFinite(value)||value<10||value>100000))
   throw Error('Las dimensiones del elemento externo deben estar entre 10 y 100.000 mm.');
 }
}

export function supportPosition(pipe,fraction,height,rotation){
 if(!pipe||pipe.kind!=='pipe'||!Number.isFinite(fraction)||fraction<0||fraction>1)
  throw Error('Selecciona un tramo y una ubicación entre 0 y 100%.');
 const {point,axis}=pipeFrame(pipe,pipe.length*fraction);
 const radial=[axis[0]*axis[2],axis[1]*axis[2],axis[2]**2-1];
 const norm=Math.hypot(...radial);
 if(norm<0.05)throw Error('Elige un punto donde el tramo no sea vertical.');
 const [x,y]=rotation.map(deg=>deg*Math.PI/180);
 // Dirección del eje Z local tras aplicar la rotación XYZ de Three.js.
 const top=[Math.sin(y),-Math.sin(x)*Math.cos(y),Math.cos(x)*Math.cos(y)];
 if(top[2]<=0)throw Error('Orienta la cara superior del soporte hacia la tubería.');
 return point.map((value,i)=>Math.round((value+radial[i]*pipe.odMM/(2*norm)-height*top[i])*100)/100);
}

export function stairLayout(diameter,width,height){
 const radius=diameter/2+width/2;
 const steps=Math.max(2,Math.min(300,Math.ceil(height/200)));
 const sweep=Math.min(1.75*Math.PI,Math.max(Math.PI/9,height*1.35/radius));
 return {radius,steps,sweep};
}

export const supportLocked=(design,object)=>design.supportsLocked===true&&object?.kind==='support';
