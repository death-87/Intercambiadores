import {socketFlange} from './socket_flange.mjs';
// LFP ASME B16.11 tables, class 3000, mm. SW center-to-end = A + J.
// Gross layout dimensions, without socket insertion or thread engagement.
const sizes=[.5,.75,1,1.25,1.5,2,2.5,3];
export function dimensions(code,nps,rating,f){
 const i=sizes.indexOf(nps);
 const large=[4,6,8,10,12,14,16,18,20,24].indexOf(nps);
 if(large>=0&&['SO','TH','LJ'].includes(code)){
  const j=['150#','300#','600#'].indexOf(rating);
  if(code==='LJ')return {
   lengthMM:[[33,40,44,49,56,79,87,97,103,111],[48,52,62,95,102,111,121,130,140,152],[54,67,76,111,117,127,140,152,165,184]][j][large],
   lapThickness:[[23.9,25.4,28.6,30.2,31.8,35,36.6,39.7,42.9,47.7],[31.8,36.6,41.3,47.7,50.8,54,57.2,60.4,63.5,69.9],[38.1,47.7,55.6,63.5,66.7,69.9,76.2,82.6,88.9,101.6]][j][large]};
  const y=[[32,38,43,48,54,56,62,67,71,81],[46,51,60,65,71,75,81,87,94,105],[54,67,76,86,92,94,106,117,127,140]][j][large];
  return {lengthMM:y+(f.raisedFaceMM&&f.face!=='FF'?(j===2?6.35:1.5875):0)};
 }
 if(i<0)throw Error('Perfil disponible entre ½″ y 3″.');
 const sw=socketFlange(nps,rating,f);
 if(['SO','SW','TH'].includes(code))return {lengthMM:sw.lengthMM};
 if(code==='LJ'){
  const j=['150#','300#','600#'].indexOf(rating);
  return {lengthMM:[[16,16,17,21,22,25,29,30],[22,25,27,27,30,33,38,43],[22,25,27,29,32,37,41,46]][j][i],
   lapThickness:[[11.2,12.7,14.3,15.9,17.5,19.1,22.3,23.9],[14.3,15.9,17.5,19.1,20.7,22.3,25.4,28.6],[14.3,15.9,17.5,20.7,22.3,25.4,28.6,31.8]][j][i]};
 }
 const J=[9.5,12.5,12.5,12.5,12.5,16,16,16][i];
 const A=code.startsWith('SW')?[15.5,19,22.5,27,32,38,41,57][i]+J:[33,38,44,51,60,64,83,95][i];
 const B=code.startsWith('SW')?[11,13,14,17.5,20.5,25.5,28.5,32][i]+J:[25,28,33,35,43,44,52,64][i];
 if(['SWT','NPTT'].includes(code))return {lengthMM:2*A,branchLengthMM:A};
 if(/45|90/.test(code)){
  const bendAngle=code.endsWith('45')?45:90;
  return {bendAngle,radiusMM:bendAngle===45?B/Math.tan(Math.PI/8):A};
 }
 const C=code.startsWith('SW')?2*J+[6.4,6.4,9.6,9.6,11.2,12.7,15.7,19][i]:[48,51,60,67,79,86,92,108][i];
 if(code.endsWith('C')||code.endsWith('H'))return {lengthMM:code.endsWith('C')?C:C/2};
 if(code==='SWEND')return {lengthMM:[22.5,24,28.5,30,32,41,43,44.5][i]};
 if(code==='NPTEND')return {lengthMM:[32,37,41,44,44,48,60,65][i]};
 const headMM=(code==='PLUG'?[8,10,10,14,16,18,19,21]:[5,6,6,7,8,9,10,10])[i];
 return {lengthMM:[14,16,19,21,21,22,27,28][i]+headMM,headMM};
}
export function ends(profile,origin){
 const reverse=profile.exit==='flanged'&&origin.endType==='flanged';
 const entry=reverse?'flanged':profile.entry;
 const out=reverse?profile.entry:profile.exit;
 const type=x=>['female','male'].includes(x)?'threaded':x;
 if(origin.nps!=null&&(type(entry)!==origin.endType&&!(entry==='socket'&&origin.endType==='plain')||
  origin.endType==='threaded'&&origin.threadGender===entry||origin.endType==='socket'))
  throw Error('Conexión incompatible. Revisa el extremo o intercala un niple.');
 return {inletType:type(entry),femaleThreaded:type(entry)==='threaded',out:type(out)};
}
