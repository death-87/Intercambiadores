import {isFreeOrigin} from './line_starts.mjs';
// Terminaciones NPT de niples y válvulas; diseños anteriores conservan sus uniones.
export const nippleEnds = {
 sw: ['welded','welded'],
 npt: ['threaded','threaded'],
 'sw-npt': ['welded','threaded'],
 'npt-sw': ['threaded','welded'],
};

export const valveEnds = {
 flanged: ['flanged','flanged'],
 threaded: ['threaded','threaded'],
 sw: ['socket','socket'],
 'sw-npt': ['socket','threaded'],
 'npt-sw': ['threaded','socket'],
};

export function connection(c,origin){
 if(c.kind==='gauge'&&(origin.endType!=='threaded'||origin.threadGender!=='male'))throw Error('El manómetro requiere un niple con salida NPT macho.');
 const valveInlet = c.kind === 'valve' ? valveEnds[c.valveConnection || 'flanged'][0] : null;
 const femaleThreaded=['couplingNPT','halfCouplingNPT'].includes(c.kind)||c.kind==='gauge'||valveInlet==='threaded'||c.kind==='elbow'&&c.outletEnd==='threaded';
 const inletType=c.kind==='pipe'?(c.inletEnd==='threaded'||c.inletEnd!=='welded'&&origin.endType==='threaded'?'threaded':'plain'):femaleThreaded?'threaded':valveInlet||'plain';
 if(!isFreeOrigin(origin.id)){
  if (origin.endType === 'socket' && (c.kind !== 'pipe' || inletType !== 'plain')) throw Error('La salida SW requiere un tramo recto o niple con extremo liso.');
  if (inletType === 'socket' && origin.endType !== 'plain' && origin.endType !== 'threaded') throw Error('La entrada SW requiere un extremo liso.');
  if(origin.endType==='threaded'&&inletType!=='threaded')throw Error('El extremo NPT requiere un accesorio con conexión roscada NPT compatible.');
  if(origin.endType!=='threaded'&&inletType==='threaded')throw Error('Configura primero una salida roscada NPT en el componente anterior.');
  if(origin.endType==='threaded'&&origin.threadGender===(c.kind==='pipe'?'male':'female'))throw Error('La unión NPT necesita una rosca macho y una hembra. Intercala un niple o una unión compatible.');
 }
 return {inletType,femaleThreaded};
}
export function threadDetail(c,inletType,endType){
 if(c.kind==='pipe' && c.nippleType) return ' · Niple ' + c.nippleType.toUpperCase();
 if(c.kind==='valve' && ['sw','sw-npt','npt-sw'].includes(c.valveConnection)) return ' · ' + c.valveConnection.toUpperCase();
 if(c.kind==='gauge')return ' · NPT hembra';
 if(c.outletEnd==='vent45')return ' · venteo a 45°'+(inletType==='threaded'?' · entrada NPT macho':'');
 if(c.kind==='elbow'&&endType==='threaded')return ' · roscado NPT hembra';
 if(c.kind==='valve'&&c.valveConnection==='threaded')return ' · roscada NPT';
 if(c.kind==='pipe'&&(inletType==='threaded'||endType==='threaded'))return ' · NPT '+(inletType==='threaded'&&endType==='threaded'?'ambos extremos':inletType==='threaded'?'entrada':'salida');
 return '';
}
