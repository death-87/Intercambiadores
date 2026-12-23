export const swSource='https://lfpco.com/wp-content/uploads/2017/08/Dimensions-of-socket-welding-flanges-ASME-B16.5.pdf';
// LFP, dimensions D, E, K, F in mm. RF follows the viewer's inch convention.
const sizes=[.5,.75,1,1.25,1.5,2,2.5,3];
const lengths=new Map([
 ['150#',[14,14,16,19,21,24,27,29]],
 ['300#',[21,24,25,25,29,32,37,41]],
 ['600#',[22,25,27,29,32,37,41,46]]
]);
export function socketFlange(nps,rating,f){
 const i=sizes.indexOf(Number(nps)),base=lengths.get(rating)?.[i];
 if(!base||!f)return null;
 const face=f.raisedFaceMM&&f.face!=='FF'?(rating==='600#'?6.35:1.5875):0;
 return {lengthMM:+(base+face).toFixed(4),base,face,
  socketID:[22.2,27.7,34.5,43.2,49.5,61.9,74.6,90.7][i],
  depth:[10,11,13,14,16,17,19,21][i],
  hub:(rating==='150#'?[30,38,49,59,65,78,90,108]:[38,48,54,64,70,84,100,117])[i]};
}
