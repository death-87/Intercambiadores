import {CONNECTION_SHAPES,isFreeOrigin,startPortId} from './line_starts.mjs';
import {nippleEnds,valveEnds} from './connections.mjs';
import {horizontalExportAngle, projectedBounds} from './export_orientation.mjs';
import {drawNorthRose} from './north_rose.mjs';
import {supportDimensions} from './support_dimensions.mjs';
import {hasInletWeld,weldDimensions} from './weld_dimensions.mjs';
import {seatedSupport,followLockedSupports,translatedSupport} from './support_anchor.mjs';
import {createRuler} from './ruler.mjs';
import {EXTERNAL_TYPES,supportPosition,supportLocked,supportTagSeries,shiftSupportTags} from './external.mjs';
import {drawExternalObject} from './external_view.mjs';
import {socketFlange,swSource} from './socket_flange.mjs';
import {replaceComponent,REPLACEMENTS} from './replace_component.mjs?v=sw1';
function swReference(nps,p){
 const rating=p?.endType==='flanged'?p.rating:$('rating').value;
 return socketFlange(nps,rating,item(catalog,nps).flanges[rating]);
}
function useSWReference(){
 const p=context(),sw=swReference(p?.nps??Number($('nps').value),p);
 $('length').value=sw?.lengthMM??'';
 conditional();
 if(selected&&sw)updateSelected();
}
import {drawPoncho as drawPonchoGeometry} from './poncho_view.mjs';
import {reducerSection} from './reducer_profile.mjs';
import {pipeFrame,pipeDistance} from './pipe_path.mjs';
import {insertPoint} from './point_edit.mjs';
import {setupWorkspace} from './workspace_ui.mjs';
import {splitPipe,removeWeld} from './split_pipe.mjs';
import {DEFAULT_REPAIR_COLOR,REPAIRS,componentCoordinates,removeDetails} from './details.mjs';
import {drawRepairs,createAnnotations,arrangeAnnotations} from './details_view.mjs';
import * as THREE from 'three';
import {OrbitControls} from 'three/addons/controls/OrbitControls.js';
import {add,sub,mul,dot,norm,normal,cross,blankDesign,compute,validateDesign,descendants,item,materialRows,TYPES,VALVES,isRelief,isOlet,isCoupling,elbowRadius,branchCatalogRow} from './model.mjs?v=29';
import {elbowSeat} from './elbow_surface.mjs';
import {saveLocal,listLocal} from './projects.mjs';
import {adaptValveEdit} from './valve_edit.mjs';
import {sortComponents} from './equipment.mjs';
import {loadAsset,validateAsset} from './assets.mjs';
function kindValue(){
 const kind=$('kind').value;
 if(kind.startsWith('nipple-'))return 'pipe';
 if(kind==='elbowLR')return 'elbow';
 if(kind==='reducer-concentric'||kind==='reducer-eccentric')return 'reducer';
 return kind;
}
const nippleVariant = () => $('kind').value.startsWith('nipple-') ? $('kind').value.slice(7) : null;
const $=id=>document.getElementById(id),catalog=await fetch('./catalogo.json?v=26').then(r=>r.json());
const sectionPreferenceKey='jndigital.piping.sections.v1';
let sectionPreferences={};
try{sectionPreferences=JSON.parse(localStorage.getItem(sectionPreferenceKey))||{};}catch{}
for(const section of document.querySelectorAll('details.control-section, details.workspace-panel')){
 if(typeof sectionPreferences[section.id]==='boolean')section.open=sectionPreferences[section.id];
 section.addEventListener('toggle',()=>{
  sectionPreferences[section.id]=section.open;
  try{localStorage.setItem(sectionPreferenceKey,JSON.stringify(sectionPreferences));}catch{}
 });
}
const uid=()=>((globalThis.crypto?.randomUUID?.()||Date.now().toString(36)+Math.random().toString(36).slice(2)).replaceAll('-',''));
let selectedExternalId=null,externalFormObject=null,weldSelection=null;
let selectedRepairId=null,selectedAnnotationId=null,marking=false,weldMode=false,detailTimer=null;
const STORAGE='jndigital.piping.design.v1';let design=blankDesign(),result=compute(design,catalog),selected=null,selectedEquipmentId=null,continuationId=null,activePort='origin',undo=[],redo=[],loaded=false,loadToken=null,timer=null,labelsVisible=false,serverArgs={},storageWarning='';
const send=(type,data={})=>window.parent.postMessage({isStreamlitMessage:true,type,...data},'*');
let frameSize=0;
function height(){
 let outer=window.innerHeight;
 if(parent!==window&&!document.fullscreenElement){
  try{outer=parent.innerHeight;}catch{outer=screen.availHeight-110;}
  outer-=72;
 }
 const size=Math.max(440,Math.floor(outer));
 if(frameSize===size)return;
 frameSize=size;
 document.body.style.height=size+'px';
 if(!document.fullscreenElement)send('streamlit:setFrameHeight',{height:size});
}
window.addEventListener('resize',height);
try{
 if(parent!==window){
  parent.addEventListener('resize',height);
  window.addEventListener('pagehide',()=>parent.removeEventListener('resize',height),{once:true});
 }
}catch{}
height();
$('drawing-options').addEventListener('toggle',e=>{
 if(e.newState!=='open')return;
 const b=$('display-options').getBoundingClientRect(),menu=$('drawing-options');
 menu.style.left=Math.max(4,Math.min(b.right-menu.offsetWidth,innerWidth-menu.offsetWidth-5))+'px';
 menu.style.top=Math.max(4,Math.min(b.bottom+4,innerHeight-menu.offsetHeight-5))+'px';
});
$('focus-view').onclick=()=>{
 const wide=document.body.classList.toggle('focus-view');
 $('focus-view').setAttribute('aria-pressed',String(wide));
 $('focus-view').textContent=wide?'Mostrar paneles':'Ampliar croquis';
};
$('full-view').hidden=!document.fullscreenEnabled;
$('full-view').onclick=async()=>{
 try{if(document.fullscreenElement)await document.exitFullscreen();else await document.documentElement.requestFullscreen();}
 catch{status('El navegador no permite pantalla completa. Usa Ampliar croquis.',true);}
};
document.addEventListener('fullscreenchange',()=>{
 $('full-view').textContent=document.fullscreenElement?'Salir de pantalla completa':'Pantalla completa';
 frameSize=0;height();
});
function status(text,error=false){$('status').textContent=text+(storageWarning&&!error?' · '+storageWarning:'');$('status').classList.toggle('error',error||!!storageWarning);}
function notify(action='update',extra={}){clearTimeout(timer);const transmit=()=>send('streamlit:setComponentValue',{value:{action,token:loadToken,design:structuredClone(design),materials:materialRows(result,catalog),...extra},dataType:'json'});if(action==='update')timer=setTimeout(transmit,350);else transmit();}
let lastBackupAt=null,lastBackupFile='',pendingCloud=null,lastProjectAck=null;function backupInfo(dirty=true){
 const destination=serverArgs.owner_exports?'Usa Guardar proyecto para respaldarlos en la nube.':'Descarga un respaldo JSON para abrirlo en otro equipo.';
 $('backup-info').textContent=dirty
  ? (lastBackupAt?'Cambios posteriores al último respaldo. ':'')+destination
  : 'Respaldo JSON preparado · '+lastBackupAt+' · '+lastBackupFile;
}
function persist(){backupInfo();design.updatedAt=new Date().toISOString();try{if(!serverArgs.owner_exports)localStorage.setItem(STORAGE,JSON.stringify(design));storageWarning='';}catch{storageWarning='El respaldo automático rápido no está disponible. Usa Guardar proyecto o descarga una copia JSON.';status(storageWarning,true);}notify();}
function setDesign(next,record=true,reframe=false){const wasEmpty=!design.components.length&&!design.equipments?.length;validateDesign(next,catalog);for(const e of next.equipments||[])validateAsset(e.asset);const layout=compute(next,catalog);followLockedSupports(next,result,layout);if(record){undo.push(structuredClone(design));if(undo.length>30)undo.shift();redo=[];}if(next.id!==design.id)selectedSupports.clear();design=next;result=layout;selected=design.components.some(c=>c.id===selected)?selected:null;if(!result.freePorts.some(p=>p.id===activePort))activePort=result.freePorts.at(-1)?.id||'';refresh();persist();renderModel();if(reframe||(wasEmpty&&(design.components.length||design.equipments?.length)))fit('current');}
function mutate(fn){try{const {reference,...editable}=design;const next=structuredClone(editable);if(reference)next.reference=reference;fn(next);setDesign(next);return true;}catch(e){status(e.message,true);return false;}}
function exportFile(name,content,mime){const url=URL.createObjectURL(new Blob([content],{type:mime})),a=document.createElement('a');a.href=url;a.download=name;document.body.append(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(url),1000);}
function filename(){return (design.title||'Piping').replace(/[^\p{L}\p{N}_.-]+/gu,'_').slice(0,100);}
function nextTag(kind){const prefix=kind==='valve'&&['psv','rv'].includes($('valve-type').value)?$('valve-type').value.toUpperCase():{pipe:'P',elbow:'C',tee:'T',poncho:'PR',weldolet:'WO',sockolet:'SO',thredolet:'TH',latrolet:'LO',elbolet:'EO',reducer:'R',valve:'V',flange:'F',flangeSW:'FSW',couplingSW:'CSW',halfCouplingSW:'MCSW',couplingNPT:'CNPT',halfCouplingNPT:'MCNPT',cap:'BC',gauge:'PI'}[kind];let n=1;while(design.components.some(c=>c.tag===prefix+String(n).padStart(2,'0')))n++;return prefix+String(n).padStart(2,'0');}
for(const id of ['nps','out-nps','tee-run-nps'])for(const row of catalog.items)$(id).add(new Option(row.label,row.nps));
function context(){if(['weldolet','sockolet','thredolet','latrolet','elbolet','poncho'].includes(kindValue()))return result.ports.get($('run-pipe').value+':tap');return selected?result.nodes.find(n=>n.id===selected)?.origin:result.ports.get(activePort);}
function defaults(){$('elbolet-profile').value='catalog';$('valve-tag-placement').value='top';for(const id of ['pipe-x','pipe-y','pipe-z','pipe-yaw','pipe-pitch','pipe-curve','pipe-curve-roll'])$(id).value=0;const kind=kindValue();let host=result.nodes.find(n=>n.id===$('run-pipe').value);if(['weldolet','sockolet','thredolet','latrolet','elbolet','poncho'].includes(kind)&&(host?.kind!==(kind==='elbolet'?'elbow':'pipe')||(kind==='elbolet'&&host.bendAngle!==90))){$('run-pipe').value=result.nodes.find(n=>n.kind===(kind==='elbolet'?'elbow':'pipe')&&(kind!=='elbolet'||n.bendAngle===90))?.id||'';}const p=context(),nps=p?.nps||Number($('nps').value)||2,od=item(catalog,nps).odMM;$('nps').value=nps;$('tag').value=nextTag(kind);$('out-nps').value=nps;$('length').value=kind==='pipe'?(nippleVariant()?100:1000):kind==='flangeSW'?(swReference(nps,p)?.lengthMM??''):isCoupling({kind})?Math.max(25,od):kind==='gauge'?Number((4*Math.max(32,od*.9)).toFixed(1)):kind==='valve'?Math.max(300,od*6):Math.max(100,od*3);$('radius').value=(nps*25.4*1.5).toFixed(2);$('branch-length').value=Math.max(75,od*1.5).toFixed(1);$('roll').value=0;$('tee-entry').value='a';$('tee-run-nps').value=nps;$('outlet-end').value=kind==='elbow'&&p?.threadGender==='male'?'threaded':'welded';$('branch-end').value='welded';$('inlet-end').value='auto';$('valve-connection').value=p?.endType==='threaded'?'threaded':'flanged';if(['weldolet','sockolet','thredolet','latrolet','elbolet','poncho'].includes(kind)){const run=result.nodes.find(n=>n.id===$('run-pipe').value);if(run){$('tap-offset').value=run.length/2;$('tap-offset').max=run.length;$('length').value=100;}}if(kind==='poncho'){const out=catalog.items.filter(r=>r.nps<nps).filter(r=>r.nps<=nps/2).at(-1)||catalog.items.find(r=>r.nps<nps);$('out-nps').value=out?.nps||nps;$('pad-length').value=Math.max(250,item(catalog,Number($('out-nps').value)).odMM*2);$('pad-thickness').value=6;$('pad-coverage').value=160;}conditional();refreshContinuation();}
function conditional(){for(const el of document.querySelectorAll('[data-profile-lock]')){el.disabled=false;delete el.dataset.profileLock;}const nipple=nippleVariant();const root=isFreeOrigin(selected?design.components.find(c=>c.id===selected)?.parentPort:activePort);for(const id of ['pipe-x','pipe-y','pipe-z'])$(id).disabled=!root;$('pipe-position-help').textContent=root?'Mueve el inicio libre y toda su continuación conectada.':'La posición está fijada por la conexión anterior. Edita su dirección o mueve el equipo / tramo inicial.';const kind=kindValue(),relief=kind==='valve'&&['psv','rv'].includes($('valve-type').value),p=context(),nps=p?.nps??Number($('nps').value);$('nps').disabled=p?.nps!==null&&p?.nps!==undefined;if(p?.nps)$('nps').value=p.nps;
 $('rating').disabled=isCoupling({kind})||kind==='gauge'||p?.endType==='flanged'||kind==='valve'&&$('valve-connection').value==='threaded';if(p?.endType==='flanged')$('rating').value=p.rating;
 for(const [id,on] of [['poncho-row',kind==='poncho'],['pipe-shape-row',kind==='pipe'],['tee-entry-row',kind==='tee'],['tee-run-row',kind==='tee'&&$('tee-entry').value==='branch'],['out-row',['reducer','tee','weldolet','sockolet','thredolet','latrolet','elbolet','poncho'].includes(kind)||relief],['length-row',!['elbow','flange','cap'].includes(kind)],['elbow-row',kind==='elbow'],['branch-row',kind==='tee'||relief],['outlet-rating-row',relief&&$('valve-connection').value!=='threaded'],['sockolet-row',['weldolet','sockolet','thredolet','latrolet','elbolet','poncho'].includes(kind)],['olet-angle-row',kind==='elbolet'],['elbolet-rotation-row',kind==='elbolet'&&$('olet-angle').value==='custom'],['ends-row',!nipple&&['pipe','elbow','tee','reducer'].includes(kind)],['branch-end-row',kind==='tee'],['reducer-row',kind==='reducer'],['valve-row',kind==='valve'],['pipe-inlet-row',kind==='pipe'&&!nipple]])$(id).hidden=!on;
 $('length').readOnly = Boolean(nipple);
 $('pipe-curve').disabled = Boolean(nipple);
 for (const mode of ['sw', 'sw-npt', 'npt-sw']) {
  $('valve-connection').querySelector('option[value="' + mode + '"]').disabled = $('valve-type').value !== 'gate';
 }
 if ($('valve-connection').selectedOptions[0]?.disabled) $('valve-connection').value = 'flanged';
 $('length-row').querySelector('label').textContent=kind==='gauge'?'Diámetro exterior del manómetro (mm)':['weldolet','sockolet','thredolet','latrolet','elbolet','poncho'].includes(kind)?'Altura de la derivación sobre la línea (mm)':relief?'Altura total PSV / RV (mm)':nipple?'Avance del niple (mm)':kind==='pipe'?'Largo desarrollado del tubo (mm)':'Largo axial / entre caras (mm)';$('branch-row').querySelector('label').textContent=relief?'Largo de salida lateral al eje (mm)':'Largo al eje de derivación (mm)';
 $('tap-offset').disabled=kind==='elbolet';if(kind==='elbolet')$('tap-offset').value=0;for(const option of $('run-pipe').options){const run=result.nodes.find(n=>n.id===option.value);option.disabled=kind==='elbolet'?run?.kind!=='elbow'||(run.bendAngle!==90&&run.id!==design.components.find(c=>c.id===selected)?.parentPort.split(':')[0]):run?.kind!=='pipe';}
 const longRadius=$('kind').value==='elbowLR';
 $('radius').disabled=longRadius;
 if(longRadius)$('radius').value=elbowRadius({longRadius},nps).toFixed(2);
 const threadOption=$('outlet-end').querySelector('option[value=threaded]');
 threadOption.disabled=longRadius||!['pipe','elbow'].includes(kind);
 threadOption.textContent=kind==='elbow'?'Roscadas NPT hembra en ambos extremos':'Rosca macho NPT';
 const ventOption=$('outlet-end').querySelector('option[value=vent45]');
 ventOption.disabled=kind!=='pipe';
 if($('outlet-end').selectedOptions[0]?.disabled)$('outlet-end').value='welded';
 $('outlet-end').previousElementSibling.textContent=kind==='elbow'?'Conexiones del codo':kind==='tee'?('Terminación '+($('tee-entry').value==='a'?'lado B':'lado A')):'Terminación de salida principal';$('branch-end').previousElementSibling.textContent=kind==='tee'&&$('tee-entry').value==='branch'?'Terminación lado B':'Terminación de derivación de la tee';
 const viaBranch=kind==='tee'&&$('tee-entry').value==='branch';if(viaBranch){$('out-nps').value=nps;$('out-nps').disabled=true;}else $('out-nps').disabled=false;for(const option of $('tee-run-nps').options)option.disabled=Number(option.value)<nps;if(Number($('tee-run-nps').value)<nps)$('tee-run-nps').value=nps;
 $('roll').disabled=['flange','cap','elbolet'].includes(kind)||kind==='pipe'&&$('outlet-end').value!=='vent45';
 for(const option of $('out-nps').options)option.disabled=['tee','weldolet','sockolet','thredolet','latrolet','elbolet','poncho'].includes(kind)&&Number(option.value)>nps;
 if(['tee','weldolet','sockolet','thredolet','latrolet','elbolet','poncho'].includes(kind)&&Number($('out-nps').value)>nps)$('out-nps').value=nps;
 const spec=item(catalog,nps),f=spec.flanges[$('rating').value];$('dim-info').textContent=`DE cañería: ${spec.odMM} mm · Brida ${$('rating').value}: Ø ${f.diameterMM.toFixed(1)} mm · espesor ${f.thicknessMM.toFixed(1)} mm · ${f.boltCount} pernos.`;
 if(longRadius)$('dim-info').textContent='ASME B16.9 · BW · radio nominal del modelo 1,5 × NPS. Verifica las cotas entre extremos con el catálogo del fabricante.';
 $('length').step=kind==='flangeSW'?'any':'1';
 $('sw-shortcut').hidden=Boolean(selected)||kind==='flangeSW'||p?.endType==='threaded';
 const sw=kind==='flangeSW'?swReference(nps,p):null;
 $('sw-reset').hidden=!sw;
 if(kind==='flangeSW')$('dim-info').textContent=sw?
  `SW · Largo de referencia ${sw.lengthMM} mm (cuerpo ${sw.base} + resalte ${sw.face}). Alojamiento Ø ${sw.socketID} mm, profundidad ${sw.depth} mm. Vista esquemática sin descontar inserción. Verifica el largo con el fabricante.`:
  'Sin referencia SW para esta combinación. Ingresa el largo axial del fabricante. Vista esquemática.';
 if(isCoupling({kind}))$('dim-info').textContent='ASME B16.11 · ingresa el largo axial del fabricante. La vista usa una geometría de referencia.'+(kind==='halfCouplingNPT'?' Entrada NPT hembra, salida para soldar.':kind==='halfCouplingSW'?' Entrada socket weld, salida para soldar.':'');
 if(kind==='reducer')$('dim-info').textContent='ASME B16.9 · Reducción BW '+($('reduction').value==='eccentric'?'excéntrica':'concéntrica')+' · '+item(catalog,nps).label+' × '+item(catalog,Number($('out-nps').value)).label+' · extremos para soldar. El giro orienta el lado plano de la excéntrica.';
 if(kind==='gauge')$('dim-info').textContent=p?.threadGender==='male'?'Entrada NPT hembra de '+spec.label+' · instrumento terminal.':'Selecciona un niple con salida NPT macho para conectar el manómetro.';
 if(kind==='valve'&&$('valve-connection').value==='threaded')$('dim-info').textContent='Entrada y salida NPT hembra. Para conectarlas se utiliza un niple con rosca macho; las medidas se heredan del extremo elegido.';if(['weldolet','sockolet','thredolet','latrolet','elbolet','poncho'].includes(kind))$('dim-info').textContent='Principal: '+item(catalog,nps).label+' · Salida: '+item(catalog,Number($('out-nps').value)).label+' · '+(kind==='poncho'?'Poncho curvo y ramal soldado':kind==='thredolet'?'Rosca NPT':kind==='sockolet'?'Soldadura socket · SW':kind==='latrolet'?'Derivación soldada a 45°':'Derivación soldada en codo');
 const catalogFitting=kind==='weldolet'||kind==='elbolet'&&$('elbolet-profile').value==='catalog';
 if(catalogFitting){
  for(const option of $('out-nps').options)option.disabled=!branchCatalogRow(catalog,kind,nps,Number(option.value));
  if(!$('out-nps').value||$('out-nps').selectedOptions[0]?.disabled)$('out-nps').value=[...$('out-nps').options].find(option=>!option.disabled)?.value??'';
  const row=branchCatalogRow(catalog,kind,nps,Number($('out-nps').value));
  if(row)$('length').value=row.heightMM;
  $('dim-info').textContent=row?'Bonney Forge · MSS SP-97 · perfil 3D esquemático · '+(kind==='elbolet'?'E '+row.heightMM+' mm · C '+row.cMM+' mm · codo LR 90°':'A '+row.heightMM+' mm · B '+row.topMM+' mm · C '+row.baseMM+' mm'):'Sin combinación NPS en el catálogo.';
 }
 $('length').disabled=catalogFitting;
 const source=sw?swSource:catalogFitting?catalog.branchFittings?.[kind]?.source:null;
 $('catalog-source').hidden=!source;
 if(source)$('catalog-source').href=source;
 const profile=selected&&design.components.find(c=>c.id===selected)?.profile;
 if(profile){
  $('dim-info').textContent=catalog.profiles[profile].label+' · Dimensiones de catálogo. Edita TAG y giro o reemplaza la pieza.';
  $('sw-reset').hidden=$('catalog-source').hidden=true;
 }
 for(const id of ['length','radius','bend','out-nps','outlet-end','branch-end','branch-length','tee-entry','tee-run-nps','nps','rating']){
  const el=$(id);
  if(profile&&!el.disabled){el.disabled=true;el.dataset.profileLock='1';}
 }
 refreshAttachPorts();$('apply').disabled=!selected;$('delete').disabled=!selected;
 $('add').disabled=Boolean(selected)||catalogFitting&&!$('out-nps').value||kind==='gauge'&&p?.threadGender!=='male'||(['weldolet','sockolet','thredolet','latrolet','elbolet','poncho'].includes(kind)?!$('run-pipe').value:!activePort);
}
function form(){const source=selected?design.components.find(c=>c.id===selected):null;return {...(source||{}),padLengthMM:Number($('pad-length').value),padThicknessMM:Number($('pad-thickness').value),padCoverageDeg:Number($('pad-coverage').value),pipeXMM:Number($('pipe-x').value),pipeYMM:Number($('pipe-y').value),pipeZMM:Number($('pipe-z').value),pipeYawDeg:Number($('pipe-yaw').value),pipePitchDeg:Number($('pipe-pitch').value),pipeCurveDeg:Number($('pipe-curve').value),pipeCurveRollDeg:Number($('pipe-curve-roll').value),id:source?.id||'c'+uid().slice(0,24),...(source?.lineColor?{lineColor:source.lineColor}:{}),parentPort:['weldolet','sockolet','thredolet','latrolet','elbolet','poncho'].includes(kindValue())?$('run-pipe').value+':tap':source?.parentPort||activePort,branchYawDeg:Number($('branch-yaw').value),branchPitchDeg:Number($('branch-pitch').value),branchDirection:$('olet-angle').value,tapOffsetMM:kindValue()==='elbolet'?0:Number($('tap-offset').value),teeEntry:$('tee-entry').value,teeRunNps:Number($('tee-run-nps').value),kind:kindValue(),catalogElbolet:kindValue()==='elbolet'&&$('elbolet-profile').value==='catalog',longRadius:$('kind').value==='elbowLR',tag:$('tag').value.trim()||nextTag(kindValue()),nps:Number($('nps').value),outNps:Number($('out-nps').value),branchNps:Number($('out-nps').value),rating:$('rating').value,outletEnd:$('outlet-end').value,branchEnd:$('branch-end').value,outletRating:$('outlet-rating').value,lengthMM:kindValue()==='gauge'?(source?.lengthMM??100):Number($('length').value),...(kindValue()==='gauge'?{gaugeDiameterMM:Number($('length').value)}:{}),radiusMM:Number($('radius').value),branchLengthMM:Number($('branch-length').value),rollDeg:Number($('roll').value),bendAngle:Number($('bend').value),reduction:$('reduction').value,inletEnd:$('inlet-end').value,valveConnection:$('valve-connection').value,valveType:$('valve-type').value,...(nippleVariant()?{
 nippleType:nippleVariant(),lengthMM:100,pipeCurveDeg:0,
 inletEnd:nippleEnds[nippleVariant()][0],outletEnd:nippleEnds[nippleVariant()][1],
 }:{}),...(kindValue()==='valve'?{tagPlacement:$('valve-tag-placement').value}:{})};}
function componentLineRoots(source = design){
 const roots=new Map();
 for(const component of source.components){
  const parentId=component.parentPort.split(':',1)[0];
  roots.set(component.id,roots.get(parentId)||component);
 }
 return roots;
}
function savedLineColor(root){
 const color=root?.lineColor;
 return typeof color==='string'&&/^#[0-9a-f]{6}$/i.test(color)?color:null;
}
function selectedColorTarget(){
 const [collection,id]=selectedExternalId?['externalObjects',selectedExternalId]:
  selectedEquipmentId?['equipments',selectedEquipmentId]:
  selectedRepairId?['repairs',selectedRepairId]:
  selectedAnnotationId?['annotations',selectedAnnotationId]:['components',selected];
 const object=design[collection]?.find(item=>item.id===id);
 const key=collection==='components'&&weldSelection===id&&object?.weldTag?'weldColor':'elementColor';
 return {collection,id,key,object:key==='weldColor'?null:object};
}
function refreshElementColor(){
 const {object,key}=selectedColorTarget();
 elementColorControls.hidden=!object;
 elementColorInput.value=object?.[key]||object?.color||'#3977aa';
 elementColorReset.disabled=!object?.[key];
 const valve = object?.kind === 'valve' ? object : null;
 $('valve-color-controls').hidden = !valve;
 if (valve) {
  const inherited = savedLineColor(componentLineRoots().get(valve.id));
  $('valve-color').value = valve.elementColor || inherited || '#3977aa';
  $('valve-color-reset').disabled = !valve.elementColor;
 }
}
function setElementColor(color){
 const {collection,id,key,object}=selectedColorTarget();
 if(!object||object[key]===color)return;
 mutate(next=>{
  const item=next[collection].find(entry=>entry.id===id);
  if(color)item[key]=color;
  else delete item[key];
 });
}
function refreshLineColor(){
 const root=selected?componentLineRoots().get(selected):null;
 $('line-color-controls').hidden=!root;
 const color=savedLineColor(root);
 $('line-color').value=color||'#3977aa';
 $('line-color-reset').disabled=!color;
 $('line-color-help').textContent=root?'Línea desde '+root.tag+' · incluye sus derivaciones conectadas.':'';
}
function setLineColor(color){
 const root=selected?componentLineRoots().get(selected):null;
 if(!root||savedLineColor(root)===color)return;
 if(!mutate(next=>{
  const start=next.components.find(c=>c.id===root.id);
  if(color)start.lineColor=color;
  else delete start.lineColor;
 }))return;
 status(color?'Color aplicado a la línea desde '+root.tag+'.':'Colores originales restaurados en la línea desde '+root.tag+'.');
}
function externalNumber(id){
 const field=$(id);
 if(field.value==='')throw Error('Completa las dimensiones, la posición y los giros.');
 return Number(field.value);
}

function refreshExternalUI(){
 const locked=design.supportsLocked===true;$('supports-lock').checked=locked;$('supports-lock-toggle').textContent=locked?'🔒 Desbloquear soportes':'Bloquear soportes';$('supports-lock-toggle').setAttribute('aria-pressed',String(locked));document.querySelector('[data-distribute-supports]')?.toggleAttribute('disabled',locked);$('supports-lock-info').textContent=locked?'Soportes anclados: acompañan al tramo asignado y conservan la distancia desde su referencia. No se editan por separado. Los soportes sin tramo asignado permanecen en su posición.':'Soportes desbloqueados: puedes editar su posición, dimensiones y orientación.';$('external-add').disabled=locked&&$('external-kind').value==='support';
 const objects=design.externalObjects||[];
 const active=objects.find(object=>object.id===selectedExternalId);
 $('external-select').replaceChildren(new Option('Seleccionar elemento',''),...objects.map(object=>new Option(object.tag+' · '+EXTERNAL_TYPES[object.kind],object.id)));
 $('external-select').value=active?.id||'';
 $('external-fields').hidden=!active;const frozen=supportLocked(design,active);for(const field of $('external-fields').querySelectorAll('input,select,button'))field.disabled=frozen;
 if(!active){externalFormObject=null;return;}
 const tank=active.kind==='tank', cylinder=active.kind==='cylinder';
 $('shape-outlet-add').hidden=!CONNECTION_SHAPES.includes(active.kind);
 $('external-width-field').hidden=cylinder;
 $('external-height-label').textContent=cylinder?'Largo axial (mm)':'Altura (mm)';
 $('external-seat').hidden=active.kind!=='support';
 $('tank-tag-field').hidden=!tank;
 $('support-comment-field').hidden=active.kind!=='support';
 $('external-a-label').textContent=tank||cylinder?'Diámetro (mm)':'Largo (mm)';
 $('external-b-label').textContent=tank?'Ancho de escalera (mm)':'Ancho (mm)';
 const pipes=result.nodes.filter(node=>node.kind==='pipe');
 const previous=$('external-pipe').value;
 $('external-pipe').replaceChildren(...pipes.map(pipe=>new Option(pipe.tag,pipe.id)));
 if(pipes.some(pipe=>pipe.id===previous))$('external-pipe').value=previous;
 else if(pipes.some(pipe=>pipe.id===selected))$('external-pipe').value=selected;
 $('external-snap').disabled=frozen||!pipes.length;
 const serialized=JSON.stringify(active);
 if(externalFormObject===serialized)return;
 externalFormObject=serialized;
 $('external-tag').value=active.tag;
 $('tank-tag-placement').value=active.tagPlacement??'top';
 $('support-comment').value=active.comment || '';
 $('support-guides-in-side').value=active.inletGuideSide||'both';
 $('support-guides-in').checked=active.inletGuides===true;
 $('support-guides-side').value=active.outletGuideSide||'both';
 $('support-guides').checked=active.guides===true;
 if(active.seatPipe && pipes.some(n=>n.id===active.seatPipe)){
  $('external-pipe').value=active.seatPipe;
  const n=pipes.find(n=>n.id===active.seatPipe);
  $('external-fraction').value=100*active.seatMM/n.length;
  $('support-reference').value=active.seatReference||'start';
  $('support-distance').value=$('support-reference').value==='end'?n.length-active.seatMM:active.seatMM;
 }else{
  $('support-reference').value='fraction';
  $('external-fraction').value=50;
  $('support-distance').value=0;
 }
 for(const key of ['a','b','height'])$('external-'+key).value=active[key];
 for(const [index,axis] of ['x','y','z'].entries()){
  $('external-'+axis).value=active.position[index];
  $('external-r'+axis).value=active.rotation[index];
 }
}

function applyExternal(snap=false){
 const active=(design.externalObjects||[]).find(object=>object.id===selectedExternalId);
 if(!active)return;
 if(supportLocked(design,active))throw Error('Desbloquea los soportes antes de modificarlos.');
 const axes=['x','y','z'];
 const object={...active,tag:$('external-tag').value.trim(),
  a:externalNumber('external-a'),b:externalNumber('external-b'),height:externalNumber('external-height'),
  position:axes.map(axis=>externalNumber('external-'+axis)),
  rotation:axes.map(axis=>externalNumber('external-r'+axis))};
 if(object.kind==='tank') object.tagPlacement=$('tank-tag-placement').value;
 if(object.kind==='support'){
  object.inletGuides=$('support-guides-in').checked;
  object.inletGuideSide=$('support-guides-in-side').value;
  object.guides=$('support-guides').checked;
  object.outletGuideSide=$('support-guides-side').value;
 }
 if(!snap && [...object.position,...object.rotation].some((v,i)=>v!==[...active.position,...active.rotation][i]))delete object.seatPipe;
 else if(!snap && active.seatPipe && (object.height!==active.height||object.a!==active.a)){
  const pipe=result.nodes.find(n=>n.id===active.seatPipe);
  if(pipe)Object.assign(object,seatedSupport(object,pipe,active.seatMM,active.seatReference));
 }
 if(snap){
  const pipe=result.nodes.find(node=>node.id===$('external-pipe').value);
  if(!pipe)throw Error('Selecciona un tramo.');
  const ref=$('support-reference').value;
  const mm=ref==='fraction'?pipe.length*externalNumber('external-fraction')/100:externalNumber('support-distance');
  Object.assign(object,seatedSupport(object,pipe,ref==='end'?pipe.length-mm:mm,ref));
 }
 if(JSON.stringify(object)===JSON.stringify(active))return;
 if(mutate(next=>{next.externalObjects=next.externalObjects.map(old=>old.id===object.id?object:old);}))
  status(snap?'Soporte colocado bajo el tramo.':'Elemento externo actualizado.');
}

const countLabel=(count,singular,plural)=>count+' '+(count===1?singular:plural);
function refreshSupportColorSeries(supports) {
 const select = $('support-color-series');
 const previous = select.value;
 const series = new Map();
 for (const support of supports) {
  const prefix = supportTagSeries(support.tag);
  if (prefix) series.set(prefix, (series.get(prefix) || 0) + 1);
 }
 select.replaceChildren(new Option('Todos los soportes (' + supports.length + ')', ''),
  ...[...series].sort(([a], [b]) => a.localeCompare(b, 'es', {numeric: true})).map(
   ([prefix, count]) => new Option(prefix + ' (' + count + ')', prefix)
  ));
 select.value = series.has(previous) ? previous : '';
 select.disabled = !supports.length;
 $('support-bulk-color').disabled = !supports.length;
 $('support-color-apply').disabled = !supports.length;
}

let renumberDesignId;
function refreshSupportRenumber(supports) {
 const list = $('support-renumber-list');
 const checked = new Set(renumberDesignId === design.id
  ? [...list.querySelectorAll('input:checked')].map(input => input.value) : []);
 renumberDesignId = design.id;
 const numbered = supports.filter(support => /[0-9]+$/.test(support.tag.trim()))
  .sort((a,b) => a.tag.localeCompare(b.tag, 'es', {numeric:true, sensitivity:'base'}));
 list.replaceChildren(...numbered.map(support => {
  const input = document.createElement('input');
  input.type = 'checkbox';
  input.value = support.id;
  input.checked = checked.has(support.id);
  const row = document.createElement('label');
  row.append(input, support.tag);
  return row;
 }));
 if (!numbered.length) list.textContent = 'Agrega un soporte con un TAG que termine en número.';
 $('support-renumber-apply').disabled = !list.querySelector('input:checked');
}

function refresh(){
 $('route').close();$('parts-open').hidden=Boolean(selected);
 const north=design.northRose||{visible:false,locked:false,angleDeg:0};$('north-visible').checked=north.visible;$('north-locked').checked=north.locked;$('north-angle').value=north.angleDeg;$('north-angle').disabled=north.locked;$('north-canvas').hidden=!north.visible;
 refreshLineColor();refreshExternalUI();
 $('title').value=design.title;$('direction').value=design.direction;$('direction').disabled=design.components.some(c=>c.parentPort==='origin');const counts=[countLabel(design.components.length,'componente','componentes')];
 const supports=(design.externalObjects||[]).filter(object=>object.kind==='support');
 refreshSupportColorSeries(supports);
 refreshSupportRenumber(supports);
 $('apply-sp-width').disabled = design.supportsLocked || !supports.some(
  support => supportTagSeries(support.tag) === 'SP' && support.b !== spSupportWidth
 );
 const welds=design.components.filter(component=>component.weldTag).length;
 if(supports.length)counts.push(countLabel(supports.length,'soporte','soportes'));
 if(welds)counts.push(countLabel(welds,'cordón','cordones'));
 $('count').textContent=counts.join(' · ');$('project').textContent=design.title;$('empty').hidden=Boolean(design.reference)||design.components.length>0||(design.equipments||[]).length>0||(design.externalObjects||[]).length>0;
 $('port').replaceChildren(...result.freePorts.map(p=>new Option(p.label+(p.nps?' · '+item(catalog,p.nps).label:''),p.id)));$('port').value=activePort;
 const p=result.ports.get(activePort);$('port-info').textContent=p?`X ${p.position[0].toFixed(1)} · Y ${p.position[1].toFixed(1)} · Z ${p.position[2].toFixed(1)} mm${p.endType==='flanged'?' · Enflanchado '+p.rating:''}`:'No quedan extremos abiertos. Selecciona un elemento para modificarlo.';
 const eqid=$('equipment').value;$('equipment').replaceChildren(...(design.equipments||[]).map(e=>new Option(e.tag,e.id)));if((design.equipments||[]).some(e=>e.id===eqid))$('equipment').value=eqid;equipmentForm();
 const run=$('run-pipe').value;$('run-pipe').replaceChildren(...result.nodes.filter(n=>(n.kind==='pipe'||n.kind==='elbow')).map(n=>new Option(n.tag+' · '+item(catalog,n.nps).label+' · '+n.length.toFixed(0)+' mm',n.id)));if(result.nodes.some(n=>(n.kind==='pipe'||n.kind==='elbow')&&n.id===run))$('run-pipe').value=run;
 $('component-list').replaceChildren(...result.nodes.map(n=>new Option(n.tag+' · '+(n.nippleType?'Niple '+n.nippleType.toUpperCase():n.longRadius?'Codo LR '+n.bendAngle+'°':(catalog.profiles[n.profile]?.label||TYPES[n.kind]))+(n.kind==='valve'?' '+VALVES[n.valveType]:n.kind==='reducer'?' '+(n.reduction==='eccentric'?'excéntrico':'concéntrico'):'')+' · '+item(catalog,n.nps).label,n.id)));$('component-list').value=selected||'';$('undo').disabled=!undo.length;$('redo').disabled=!redo.length;conditional();refreshContinuation();refreshDetailUI();refreshReplacement();workspace.refresh();height();
}
function continueFrom(id){if(!result.freePorts.some(p=>p.id===id)||!updateSelected())return;clearOtherSelection();workspace.showPane('build');clearTimeout(liveTimer);liveSelection=null;activePort=id;if(selected)$('kind').value='pipe';selected=null;selectedEquipmentId=null;const parent=id.split(':')[0];continuationId=design.components.some(c=>c.id===parent)?parent:null;$('panel').scrollTop=0;defaults();renderModel();refresh();status('Continúa desde '+result.ports.get(id).label+'. Elige el tipo y pulsa Agregar componente.');}
function refreshContinuation(){
 const source=[selected,continuationId].find(id=>design.components.some(c=>c.id===id)),ports=result.freePorts.filter(p=>source?p.id.startsWith(source+':'):p.id===activePort);
 $('continuation').replaceChildren(...ports.map(p=>{const button=document.createElement('button');button.type='button';button.textContent='Preparar próximo · '+p.label+' · '+(p.endType==='flanged'?'enflanchado':p.endType==='threaded'?'roscado NPT':'para soldar');button.className=p.id===activePort?'primary':'';button.onclick=()=>continueFrom(p.id);return button;}));
 const host=result.nodes.find(n=>n.id===source);if(host?.kind==='tee'){const free=new Set(result.freePorts.map(p=>p.id));$('continuation').replaceChildren(...['in','out','branch'].map(suffix=>{const id=host.id+':'+suffix,port=result.ports.get(id),entryName=host.teeEntry==='branch'?'derivación':host.teeEntry==='b'?'lado B':'lado A',button=document.createElement('button');button.textContent=(free.has(id)?(selected?'Agregar después de ':'Continuar desde '):'Ocupada: ')+(port?.label||host.tag+' · '+entryName);button.disabled=!free.has(id);button.className=id===activePort?'primary':'';button.onclick=()=>continueFrom(id);return button;}));}if(host&&(host.kind==='pipe'||host.kind==='elbow'&&host.bendAngle===90)){const button=document.createElement('button');button.textContent=host.kind==='pipe'?'Agregar derivación sobre este tramo':'Agregar derivación al centro del codo';button.onclick=()=>{selected=null;$('kind').value=host.kind==='pipe'?'sockolet':'elbolet';$('run-pipe').value=host.id;defaults();refresh();};$('continuation').append(button);if(host.kind==='pipe'){const padButton=document.createElement('button');padButton.textContent='Agregar poncho de refuerzo sobre este tramo';padButton.onclick=()=>{if(!updateSelected())return;selected=null;$('kind').value='poncho';$('run-pipe').value=host.id;defaults();refresh();};$('continuation').append(padButton);}}
 if(host?.kind==='pipe'&&!result.ports.has(host.id+':in')){const note=document.createElement('div');note.className='mode-note';note.textContent='Inicio de '+host.tag+': ocupado por '+(result.nodes.find(n=>n.id===host.parentPort.split(':')[0])?.tag||'la conexión anterior')+'. Para prolongar hacia atrás, selecciona un inicio libre.';$('continuation').prepend(note);}
 const port=result.ports.get(activePort);$('connection-help').textContent=port?.endType==='threaded'?'Salida NPT '+(port.threadGender==='male'?'macho: conecta un codo, una válvula o un manómetro de rosca hembra.':'hembra: continúa con un niple de rosca macho.'):port?'Siguiente conexión: '+port.label+'. '+(port.endType==='flanged'?'Se agrega la contraparte enflanchada al continuar con piping.':'La continuación se une por soldadura.'):'Selecciona otro extremo libre para continuar.';
 const current=result.nodes.find(n=>n.id===selected);
 $('build-mode').textContent=current?'Acciones de '+current.tag:'Acciones del componente';$('section-construction').hidden=!current;$('build-mode').classList.toggle('editing',Boolean(current));$('component-heading').textContent=current?'Propiedades':'Nuevo componente';
 $('kind-label').textContent=current?'Tipo del componente seleccionado':'Tipo de componente nuevo';
 $('delete').textContent=current?'Eliminar '+current.tag:'Eliminar seleccionado';
 $('build-context').textContent=current?'Estás modificando '+current.tag+'. Los cambios se aplican de inmediato al componente existente. Para agregar otro, elige Inicio o Salida en Punto de conexión.':port?'Estás preparando un componente NUEVO en '+port.label+'. Los valores de abajo se usarán al pulsar Agregar. No editan el tramo anterior.':'Sin componente seleccionado. Elige un extremo libre para preparar la continuación.';
 $('add').textContent=current?'Elige una salida para continuar':['weldolet','sockolet','thredolet','latrolet','elbolet','poncho'].includes(kindValue())?'+ Agregar derivación':port?'+ Agregar a '+(port.id==='origin'?'inicio':port.label):'Sin extremos libres';
}
function refreshReplacement(){
 const c=design.components.find(c=>c.id===selected);$('replace-controls').hidden=!c;if(!c)return;
 const old=$('replace-kind').value;
 $('replace-kind').replaceChildren(...REPLACEMENTS.filter(x=>isOlet(x)===isOlet(c)&&(x.kind!==c.kind||x.kind==='elbow'&&Boolean(x.longRadius)!==Boolean(c.longRadius)||x.kind==='reducer'&&x.reduction!==c.reduction||x.kind==='valve'&&x.valveType&&x.valveType!==c.valveType)).map(x=>new Option(x.label,x.value)));
 if([...$('replace-kind').options].some(o=>o.value===old))$('replace-kind').value=old;
 replacementHelp();
}
function replacementHelp(){
 if(!selected)return;try{replaceComponent(design,selected,$('replace-kind').value,catalog);$('replace-component').disabled=false;$('replace-help').textContent='Compatible. Conserva el TAG, la línea de conexión y los componentes conectados. Los largos y puertos del nuevo tipo pueden mover su continuación. Puedes deshacer el cambio.';}catch(error){$('replace-component').disabled=true;$('replace-help').textContent=error.message;}
}
$('replace-kind').onchange=replacementHelp;
function applyReplacement(value){const id=selected;if(!id)return;try{clearTimeout(liveTimer);const next=replaceComponent(design,id,value,catalog);liveSelection=null;setDesign(next);selectNode(id);status('Componente reemplazado. TAG y conexiones conservados. Puedes deshacer el cambio.');}catch(error){selectNode(id);status(error.message,true);}}
$('replace-component').onclick=()=>{if(!updateSelected())return;applyReplacement($('replace-kind').value);};
function selectNode(id){clearOtherSelection();const selectedRun=result.nodes.find(n=>n.id===id&&n.kind==='pipe');if(selectedRun)$('repair-host').value=id;const component=design.components.find(c=>c.id===id);if(component&&isOlet(component)){$('run-pipe').value=component.parentPort.split(':')[0];$('tap-offset').value=component.tapOffsetMM;$('branch-yaw').value=component.branchYawDeg??0;$('branch-pitch').value=component.branchPitchDeg??0;$('olet-angle').value=component.branchDirection||(component.branchAngle===45?'inlet':'outlet');}continuationId=id;clearTimeout(liveTimer);liveSelection=null;selected=id;selectedEquipmentId=null;const c=design.components.find(c=>c.id===id);if(c){$('valve-tag-placement').value=c.tagPlacement??'top';$('elbolet-profile').value=c.catalogElbolet?'catalog':'manual';for(const [field,key] of [['pad-length','padLengthMM'],['pad-thickness','padThicknessMM'],['pad-coverage','padCoverageDeg'],['pipe-x','pipeXMM'],['pipe-y','pipeYMM'],['pipe-z','pipeZMM'],['pipe-yaw','pipeYawDeg'],['pipe-pitch','pipePitchDeg'],['pipe-curve','pipeCurveDeg'],['pipe-curve-roll','pipeCurveRollDeg'],['outlet-end','outletEnd'],['branch-end','branchEnd'],['tee-entry','teeEntry'],['tee-run-nps','teeRunNps'],['inlet-end','inletEnd'],['valve-connection','valveConnection'],['kind','kind'],['tag','tag'],['nps','nps'],['rating','rating'],['outlet-rating','outletRating'],['length','lengthMM'],['radius','radiusMM'],['branch-length','branchLengthMM'],['roll','rollDeg'],['bend','bendAngle'],['reduction','reduction'],['valve-type','valveType']])$(field).value=(key==='kind'&&c.nippleType?'nipple-'+c.nippleType:key==='kind'&&c.kind==='reducer'?'reducer-'+c.reduction:key==='kind'&&c.longRadius?'elbowLR':c[key])??(key==='padLengthMM'?250:key==='padThicknessMM'?6:key==='padCoverageDeg'?160:key.startsWith('pipe')?0:key==='inletEnd'?'auto':key==='valveConnection'?'flanged':key==='teeEntry'?'a':key==='teeRunNps'?c.nps:['outletEnd','branchEnd'].includes(key)?'welded':c.rating);$('out-nps').value=c.kind==='tee'?c.branchNps:c.outNps;if(c.kind==='gauge'){const node=result.nodes.find(n=>n.id===id);$('length').value=c.gaugeDiameterMM??Number((node.length-node.odMM*.85).toFixed(3));}status('Seleccionado '+c.tag+'. Los cambios se actualizan automáticamente.');}refresh();highlight();}
const wrap=$('viewport'),scene=new THREE.Scene();scene.background=new THREE.Color('#202A34');
let renderer;
try {
 renderer=new THREE.WebGLRenderer({antialias:true,preserveDrawingBuffer:true});
 renderer.setPixelRatio(Math.min(devicePixelRatio,1.5));
 wrap.append(renderer.domElement);
} catch {
 // Keep the editor and orthographic plan usable on devices without WebGL.
}
const canvas=renderer?.domElement||document.createElement('canvas');
const camera=new THREE.OrthographicCamera(-1000,1000,700,-700,.1,1e7);camera.up.set(0,0,1);camera.position.set(3000,-3000,3000);
const controls=new OrbitControls(camera,canvas);controls.mouseButtons={LEFT:THREE.MOUSE.ROTATE,MIDDLE:THREE.MOUSE.PAN,RIGHT:THREE.MOUSE.PAN};canvas.addEventListener('pointerdown',e=>{if(e.button===1)e.preventDefault();});controls.enableDamping=true;controls.dampingFactor=.08;controls.zoomSpeed=.7;controls.panSpeed=.7;controls.minZoom=.02;controls.maxZoom=80;
scene.add(new THREE.HemisphereLight(0xffffff,0x6a8193,2.4));const sun=new THREE.DirectionalLight(0xffffff,2.5);sun.position.set(3,-4,6);scene.add(sun);
const insertionMarker=new THREE.Mesh(new THREE.SphereGeometry(1,16,12),new THREE.MeshBasicMaterial({color:0x007eac,depthTest:false}));
insertionMarker.visible=false;
insertionMarker.renderOrder=10;
scene.add(insertionMarker);
const model=new THREE.Group(),portsGroup=new THREE.Group(),labelsGroup=new THREE.Group();scene.add(model,portsGroup,labelsGroup);
const pipeModel=new THREE.Group(),equipmentModel=new THREE.Group();const repairsGroup=new THREE.Group(),annotationsGroup=new THREE.Group();const externalGroup=new THREE.Group();model.add(pipeModel,equipmentModel,repairsGroup,externalGroup);scene.add(annotationsGroup);
const grid=new THREE.GridHelper(10000,50,0x465562,0x35424e);grid.rotation.x=Math.PI/2;grid.position.z=-1;scene.add(grid);
const axes=new THREE.AxesHelper(300);scene.add(axes);
const metal=new THREE.MeshStandardMaterial({color:0x7895a7,metalness:.6,roughness:.36,side:THREE.DoubleSide}),flangeMat=new THREE.MeshStandardMaterial({color:0xa7b9c5,metalness:.65,roughness:.3}),valveMat=new THREE.MeshStandardMaterial({color:0x168b78,metalness:.4,roughness:.37}),innerMat=new THREE.MeshStandardMaterial({color:0x415d70,roughness:.8,side:THREE.DoubleSide}),nutMat=new THREE.MeshStandardMaterial({color:0x445b6b,metalness:.65,roughness:.4});
function planeQuaternion(axis){const n=normal(axis),b=cross(axis,n);return new THREE.Quaternion().setFromRotationMatrix(new THREE.Matrix4().makeBasis(new THREE.Vector3(...n),new THREE.Vector3(...b),new THREE.Vector3(...axis)));}
const repairMat=new THREE.MeshStandardMaterial({color:0xc48c32,metalness:.55,roughness:.43,side:THREE.DoubleSide});
const weldMaterial=new THREE.MeshStandardMaterial({color:0x191b1e,metalness:.32,roughness:.64});
const v=a=>new THREE.Vector3(...a),yaxis=new THREE.Vector3(0,1,0),zaxis=new THREE.Vector3(0,0,1),shared=new Set([metal,flangeMat,valveMat,innerMat,nutMat,repairMat,weldMaterial]);
function clear(group){
 const materials=new Set();
 for(const child of [...group.children]){
  group.remove(child);
  child.traverse(object=>{
   object.geometry?.dispose();
   const list=Array.isArray(object.material)?object.material:[object.material];
   for(const material of list)if(material&&!shared.has(material))materials.add(material);
  });
 }
 for(const material of materials){material.map?.dispose();material.dispose();}
}
function mesh(geo,mat,parent=model){const m=new THREE.Mesh(geo,mat);parent.add(m);return m;}
function cylinder(a,b,r,mat=metal,parent=model,r2=r){const delta=v(sub(b,a)),m=mesh(new THREE.CylinderGeometry(r2,r,delta.length(),32,1,false),mat,parent);m.position.copy(v(mul(add(a,b),.5)));m.quaternion.setFromUnitVectors(yaxis,delta.normalize());return m;}
function tube(a,b,od,parent,mat=metal){const axis=norm(sub(b,a)),len=Math.hypot(...sub(b,a)),r=od/2,inside=r*.86;
 for(const [radius,material] of [[r,mat],[inside,innerMat]]){const m=mesh(new THREE.CylinderGeometry(radius,radius,len,36,1,true),material,parent);m.position.copy(v(mul(add(a,b),.5)));m.quaternion.setFromUnitVectors(yaxis,v(axis));}
 for(const p of [a,b]){const m=mesh(new THREE.RingGeometry(inside,r,36),mat,parent);m.position.copy(v(p));m.quaternion.setFromUnitVectors(zaxis,v(axis));}
}
function drawCurvedPipe(n,group){
 const positions=[],indices=[],steps=96,sides=48,r=n.odMM/2;
 for(const radius of [r,r*.86])for(let j=0;j<=steps;j++)for(let k=0;k<=sides;k++){
  const angle=k*2*Math.PI/sides,f=pipeFrame(n,n.length*j/steps),offset=radius*Math.cos(angle),cut=n.endType==='vent45'?offset*(j/steps)**8:0;
  positions.push(...add(add(f.point,mul(f.axis,cut)),add(mul(f.normal,offset),mul(f.binormal,radius*Math.sin(angle)))));
 }
 const ring=sides+1,layer=(steps+1)*ring;
 for(let side=0;side<2;side++)for(let j=0;j<steps;j++)for(let k=0;k<sides;k++){const a=side*layer+j*ring+k,b=a+ring;if(side)indices.push(a,b,a+1,a+1,b,b+1);else indices.push(a,a+1,b,a+1,b+1,b);}
 for(const j of [0,steps])for(let k=0;k<sides;k++){const a=j*ring+k,b=layer+a;indices.push(a,b,a+1,a+1,b,b+1);}
 const geometry=new THREE.BufferGeometry();geometry.setAttribute('position',new THREE.Float32BufferAttribute(positions,3));geometry.setIndex(indices);geometry.computeVertexNormals();const body=mesh(geometry,metal,group);body.name='Tubo curvado continuo';
}
function drawVentNipple(n,group){
 const radius=n.odMM/2,segments=48,positions=[],indices=[];
 const side=cross(n.axis,n.normal);
 for(const [r,atOutlet] of [[radius,false],[radius,true],[radius*.86,true],[radius*.86,false]]){
  for(let i=0;i<=segments;i++){
   const angle=i*2*Math.PI/segments;
   const offset=r*Math.cos(angle);
   const radial=add(mul(n.normal,offset),mul(side,r*Math.sin(angle)));
   const center=atOutlet?add(n.end,mul(n.axis,offset)):n.start;
   positions.push(...add(center,radial));
  }
 }
 for(let ring=0;ring<4;ring++){
  for(let i=0;i<segments;i++){
   const a=ring*(segments+1)+i,b=((ring+1)%4)*(segments+1)+i;
   indices.push(a,a+1,b,a+1,b+1,b);
  }
 }
 const geometry=new THREE.BufferGeometry();
 geometry.setAttribute('position',new THREE.Float32BufferAttribute(positions,3));
 geometry.setIndex(indices);
 geometry.computeVertexNormals();
 mesh(geometry,metal,group).name='Niple de venteo abierto · corte a 45°';
}
function drawSleeve(start,axis,length,outerRadius,innerRadius,parent,material=metal){
 const shape=new THREE.Shape(),bore=new THREE.Path();
 shape.absarc(0,0,outerRadius,0,Math.PI*2,false);
 bore.absarc(0,0,innerRadius,0,Math.PI*2,true);
 shape.holes.push(bore);
 const part=mesh(new THREE.ExtrudeGeometry(shape,{depth:length,bevelEnabled:false,curveSegments:48}),material,parent);
 part.position.copy(v(start));
 part.quaternion.copy(planeQuaternion(axis));
}
function plate(point,axis,f,parent,blind=false){const shape=new THREE.Shape();shape.absarc(0,0,f.diameterMM/2,0,Math.PI*2,false);
 if(!blind){const bore=new THREE.Path();bore.absarc(0,0,f.boreRadiusMM??f.odMM*.43,0,Math.PI*2,true);shape.holes.push(bore);}
 for(let i=0;i<f.boltCount;i++){const a=(i+.5)*Math.PI*2/f.boltCount,hole=new THREE.Path();hole.absarc(Math.cos(a)*f.pitchMM/2,Math.sin(a)*f.pitchMM/2,f.holeMM/2,0,Math.PI*2,true);shape.holes.push(hole);}
 const m=mesh(new THREE.ExtrudeGeometry(shape,{depth:f.thicknessMM,bevelEnabled:false,curveSegments:48}),flangeMat,parent);m.name=blind?'Brida ciega':'Brida WN';m.userData.catalog={...f};m.position.copy(v(point));m.quaternion.copy(planeQuaternion(axis));return m;
}
function drawFlange(start,axis,f,parent){const rf=f.raisedFaceMM&&f.face!=='FF'? (f.rating==='600#'?6.35:1.5875):0,hub=Math.max(1,f.lengthMM-f.thicknessMM-rf);
 cylinder(start,add(start,mul(axis,hub)),f.odMM/2,metal,parent,f.hubDiameterMM/2);plate(add(start,mul(axis,hub)),axis,f,parent);
 if(rf){const shape=new THREE.Shape();shape.absarc(0,0,f.raisedFaceMM/2,0,Math.PI*2,false);const hole=new THREE.Path();hole.absarc(0,0,f.odMM*.43,0,Math.PI*2,true);shape.holes.push(hole);const m=mesh(new THREE.ExtrudeGeometry(shape,{depth:rf,bevelEnabled:false,curveSegments:48}),flangeMat,parent);m.position.copy(v(add(start,mul(axis,f.lengthMM-rf))));m.quaternion.copy(planeQuaternion(axis));}
}
function drawShapeOutlets(group,object,layout){
 for(const port of layout.ports.values()){
  const outlet=port.shapeOutlet;
  if(outlet?.hostId!==object.id)continue;
  const {localBase,localAxis,neckMM}=outlet;
  const flangeBase=add(localBase,mul(localAxis,neckMM));
  if(neckMM>0){
   const radius=item(catalog,port.nps).odMM/2;
   drawSleeve(localBase,localAxis,neckMM,radius,radius*.86,group);
  }
  drawFlange(flangeBase,localAxis,port.flangeSpec,group);
 }
}

function bolts(seat,axis,f,parent){const n=normal(axis),b=cross(axis,n),nutH=Math.max(5,f.holeMM*.7),length=2*f.thicknessMM+3+nutH*3;
 for(let i=0;i<f.boltCount;i++){const a=(i+.5)*2*Math.PI/f.boltCount,rad=add(mul(n,Math.cos(a)*f.pitchMM/2),mul(b,Math.sin(a)*f.pitchMM/2)),p=add(seat,rad);
 const shaft=cylinder(add(p,mul(axis,-length/2)),add(p,mul(axis,length/2)),f.holeMM*.38,nutMat,parent);shaft.name='Espárrago de unión';
 for(const sign of [-1,1]){const nut=mesh(new THREE.CylinderGeometry(f.holeMM*.75,f.holeMM*.75,nutH,6),nutMat,parent);nut.name='Tuerca de unión';nut.position.copy(v(add(p,mul(axis,sign*(f.thicknessMM+nutH/2+1.5)))));nut.quaternion.setFromUnitVectors(yaxis,v(axis));}
 }
}
function reducer(n,parent){
 const outDiameter=item(catalog,n.outNps).odMM,u=n.normal,b=cross(n.axis,u),positions=[],indices=[],steps=48,sides=64,ring=sides+1,layer=(steps+1)*ring;
 for(const inside of [false,true])for(let j=0;j<=steps;j++){const f=reducerSection(n,outDiameter,j/steps),r=f.radius*(inside?.86:1);for(let k=0;k<=sides;k++){const a=k*2*Math.PI/sides;positions.push(...add(f.center,add(mul(u,Math.cos(a)*r),mul(b,Math.sin(a)*r))));}}
 for(let side=0;side<2;side++)for(let j=0;j<steps;j++)for(let k=0;k<sides;k++){const a=side*layer+j*ring+k,c=a+ring;if(side)indices.push(a,c,a+1,a+1,c,c+1);else indices.push(a,a+1,c,a+1,c+1,c);}
 for(const j of [0,steps])for(let k=0;k<sides;k++){const a=j*ring+k,c=layer+a;indices.push(a,c,a+1,a+1,c,c+1);}
 const geo=new THREE.BufferGeometry();geo.setAttribute('position',new THREE.Float32BufferAttribute(positions,3));geo.setIndex(indices);geo.computeVertexNormals();const body=mesh(geo,metal,parent);body.name=n.reduction==='eccentric'?'Reducción excéntrica BW':'Reducción concéntrica BW';
}

function label(text, position, supportLabel = false) {
 const canvas = document.createElement('canvas');
 canvas.width = 512;
 canvas.height = 80;
 const ctx = canvas.getContext('2d');
 let fontSize = 26;
 ctx.font = fontSize + 'px sans-serif';
 ctx.fillStyle = '#ffffff';
 ctx.textAlign = 'center';
 const caption = text.slice(0, 45);
 while (ctx.measureText(caption).width > 480 && fontSize > 13) {
  ctx.font = --fontSize + 'px sans-serif';
 }
 ctx.fillText(caption, 256, 49, 480);
 const texture = new THREE.CanvasTexture(canvas);
 texture.colorSpace = THREE.SRGBColorSpace;
 const material = new THREE.SpriteMaterial({
  map: texture, color: supportLabel ? 0xffffff : 0xedf2f6,
  depthTest: false, transparent: true, toneMapped: !supportLabel,
 });
 const sprite = new THREE.Sprite(material);
 sprite.position.copy(v(position));
 const scale = Math.max(250, totalSize * .23);
 sprite.scale.set(scale, scale * 80 / 512, 1);
 sprite.userData = {supportLabel, anchor: [...position], textWidth: ctx.measureText(caption).width, fontSize};
 labelsGroup.add(sprite);
 return sprite;
}
let totalSize=1500,capturing=false;
function editablePort(id){
 const p=result.ports.get(id);
 return !!(p?.equipmentId||p?.shapeOutlet);
}
function editNozzle(id){
 if(!updateSelected())return;
 const port=result.ports.get(id);
 if(port?.shapeOutlet){
  const start=design.lineStarts.find(s=>startPortId(s)===id);
  openLineStarts(start.hostId);
  $('line-start-list').value=start.id;
  $('line-start-list').onchange();
  return;
 }
 const e=design.equipments?.find(e=>e.id===port?.equipmentId);
 if(!e?.sourceDesign){status('Importa el JSON original del equipo para modificar la geometría de sus boquillas.',true);return;}
 if(equipmentTimer){clearTimeout(equipmentTimer);equipmentTimer=null;if(!$('equipment-apply').onclick())return;}
 const nozzle=e.ports.find(p=>'eq-'+e.id+'/'+p.id===id);
 notify('edit_equipment',{equipmentId:e.id,nozzleId:nozzle.id,eventId:uid()});
}
function nozzleSelector(e){
 const list=$('equipment-port'),previous=list.value;
 $('equipment-nozzles').hidden=!e?.ports.length;
 if(!e?.ports.length)return;
 list.replaceChildren(...e.ports.map(p=>{
  const id='eq-'+e.id+'/'+p.id;
  const child=design.components.find(c=>c.parentPort===id);
  return new Option(p.tag+' · '+item(catalog,p.nps).label+' · '+p.rating+(child?' → '+child.tag:' · libre'),id);
 }));
 if([...list.options].some(o=>o.value===previous))list.value=previous;
 $('equipment-port-edit').disabled=!e.sourceDesign;
 $('equipment-port-note').textContent=e.sourceDesign?'Ajusta la salida en el editor y pulsa «Usar este equipo en Piping».':'Se requiere el JSON original del equipo para editar las boquillas.';
}
$('equipment-port-edit').onclick=() => editNozzle($('equipment-port').value);
$('route-nozzle').onclick=()=>{const id=$('route-port').value;$('route').close();editNozzle(id);};
$('attach-nozzle').onclick=()=>editNozzle($('attach-port').value);
function protectConnected(old,next){
 for(const p of old.ports){
  const child=design.components.find(c=>c.parentPort==='eq-'+old.id+'/'+p.id);
  if(!child)continue;
  const q=next.ports.find(port=>port.id===p.id);
  if(!q||p.nps!==q.nps||p.rating!==q.rating)
   throw Error('La boquilla '+p.tag+' está conectada a '+child.tag+'. Desacopla la línea antes de cambiar diámetro o clase.');
 }
}
function equipmentForm(){const e=(design.equipments||[]).find(e=>e.id===$('equipment').value);for(const [id,i] of [['equipment-x',0],['equipment-y',1],['equipment-z',2]])$(id).value=e?.position[i]??0;$('equipment-rotation').value=e?.rotationDeg??0;$('equipment-apply').disabled=!e;$('equipment-remove').disabled=!e;$('equipment-edit').disabled=!e?.sourceDesign;nozzleSelector(e);}
function addNameplate(group,e){
 const canvas=document.createElement('canvas');canvas.width=1024;canvas.height=384;const ctx=canvas.getContext('2d');ctx.fillStyle='#102a3b';ctx.fillRect(0,0,1024,384);ctx.strokeStyle='#76d4bd';ctx.lineWidth=12;ctx.strokeRect(14,14,996,356);ctx.textAlign='center';ctx.fillStyle='#76d4bd';ctx.font='36px sans-serif';ctx.fillText('JNDIGITAL · EQUIPO',512,95);ctx.fillStyle='#ffffff';let font=110;do{ctx.font='bold '+font+'px sans-serif';font-=4;}while(ctx.measureText(e.tag).width>920&&font>20);ctx.fillText(e.tag,512,250,920);
 const texture=new THREE.CanvasTexture(canvas);texture.colorSpace=THREE.SRGBColorSpace;const plate=mesh(new THREE.BoxGeometry(.90,.34,.018),new THREE.MeshBasicMaterial({map:texture}),group);plate.name='Nameplate · '+e.tag;plate.visible=labelsVisible;
 if(e.nameplate?.matrix){plate.matrixAutoUpdate=false;plate.matrix.fromArray(e.nameplate.matrix);}else{const box=new THREE.Box3().setFromObject(group),size=box.getSize(new THREE.Vector3()),center=box.getCenter(new THREE.Vector3()),width=Math.min(900,Math.max(250,size.x*.6));plate.scale.set(width/.9,width/.9,width/.9);plate.rotation.x=Math.PI/2;plate.position.set(center.x,box.min.y-12,center.z);}
}
function equipmentKey(e){return e.asset.data.object.uuid+'|'+e.tag+'|'+JSON.stringify(e.nameplate||null);}
function selectEquipment(id){if(!id)return;clearOtherSelection();workspace.showPane('details');$('section-equipment').open=true;selected=null;selectedEquipmentId=id;$('equipment').value=id;equipmentForm();highlight();workspace.refresh();$('section-equipment').scrollIntoView({block:'nearest'});status('Equipo '+(design.equipments||[]).find(e=>e.id===id).tag+' seleccionado. Puedes moverlo aquí o abrir Editar equipo.');}
function equipmentDisplayKey(e){return equipmentKey(e)+'|'+(e.elementColor||'');}
function syncEquipmentModels(){
 for(const group of [...equipmentModel.children]){const e=(design.equipments||[]).find(e=>e.id===group.userData.equipmentId);if(!e||group.userData.assetKey!==equipmentDisplayKey(e)){equipmentModel.remove(group);clear(group);}}
 for(const e of design.equipments||[]){let group=equipmentModel.children.find(g=>g.userData.equipmentId===e.id);if(!group){group=new THREE.Group();const asset=loadAsset(e.asset);if(e.elementColor)colorPipeGroup(asset,e.elementColor);group.add(asset);group.userData={equipmentId:e.id,assetKey:equipmentDisplayKey(e)};addNameplate(group,e);equipmentModel.add(group);}group.position.set(...e.position);group.rotation.z=e.rotationDeg*Math.PI/180;}
}
function drawBallValve(n,f,finish,group){
 const od=n.odMM,axis=n.axis,up=n.normal,side=norm(cross(axis,up));
 const cast=new THREE.MeshStandardMaterial({color:0x9ca5ab,metalness:.56,roughness:.48,side:THREE.DoubleSide});
 cast.userData.valveBody=true;

 const blue=new THREE.MeshStandardMaterial({color:0x193a74,metalness:.24,roughness:.39});
 const seat=add(n.start,mul(axis,f.lengthMM));
 const halfRun=Math.hypot(...sub(finish,seat))/2;
 tube(seat,finish,od,group,cast);
 const body=mesh(new THREE.SphereGeometry(1,40,28),cast,group);
 body.name='Cuerpo fundido de válvula de bola';
 body.position.copy(v(n.center));
 const basis=new THREE.Matrix4().makeBasis(v(axis),v(up),v(side));
 body.quaternion.setFromRotationMatrix(basis);
 body.scale.set(Math.min(od*1.18,halfRun*.94),od*.87,od*.83);
 const joint=add(n.center,mul(axis,Math.min(od*.48,halfRun*.36)));
 const jointFace=offset=>add(joint,mul(axis,od*offset));
 cylinder(jointFace(-.14),jointFace(-.015),od*.86,cast,group).name='Unión del cuerpo partido';
 cylinder(jointFace(-.015),jointFace(.015),od*.843,nutMat,group).name='Junta del cuerpo';
 cylinder(jointFace(.015),jointFace(.14),od*.86,cast,group).name='Tapa apernada del cuerpo';
 for(let i=0;i<4;i++){
  const angle=(i+.5)*Math.PI/2;
  const radial=add(mul(up,Math.cos(angle)),mul(side,Math.sin(angle)));
  const offset=mul(radial,od*.82);
  cylinder(add(jointFace(-.14),offset),add(jointFace(.14),offset),od*.20,cast,group);
  const bolt=mesh(new THREE.CylinderGeometry(od*.11,od*.11,od*.12,6),nutMat,group);
  bolt.position.copy(v(add(jointFace(.19),offset)));
  bolt.quaternion.setFromUnitVectors(yaxis,v(axis));
  bolt.name='Perno de la unión del cuerpo';
 }
 const at=h=>add(n.center,mul(up,h*od));
 cylinder(at(.68),at(1.14),od*.35,cast,group,od*.30).name='Cuello de válvula de bola';
 cylinder(at(1.14),at(1.31),od*.42,cast,group).name='Brida del prensaestopas';
 cylinder(at(1.31),at(1.66),od*.24,flangeMat,group).name='Prensaestopas';
 for(const sign of [-1,1]){
  const offset=mul(side,od*.32*sign);
  cylinder(add(at(1.28),offset),add(at(1.69),offset),od*.052,nutMat,group).name='Espárrago del prensaestopas';
 }
 cylinder(at(1.62),at(2.35),od*.115,flangeMat,group).name='Vástago largo de válvula de bola';
 cylinder(at(2.10),at(2.31),od*.29,blue,group).name='Cubo de la manilla';
 const lever=new THREE.Shape();
 lever.moveTo(0,0);
 lever.lineTo(od*.82,0);
 lever.lineTo(od*1.60,od*.40);
 lever.lineTo(od*3.75,od*.40);
 lever.quadraticCurveTo(od*3.89,od*.40,od*3.89,od*.48);
 lever.quadraticCurveTo(od*3.89,od*.56,od*3.75,od*.56);
 lever.lineTo(od*1.56,od*.56);
 lever.lineTo(od*.78,od*.16);
 lever.lineTo(0,od*.16);
 lever.closePath();
 const geometry=new THREE.ExtrudeGeometry(lever,{depth:od*.25,bevelEnabled:false,curveSegments:8});
 geometry.translate(0,0,-od*.125);
 const handle=mesh(geometry,blue,group);
 handle.position.copy(v(at(2.14)));
 handle.quaternion.setFromRotationMatrix(basis);
 handle.name='Manilla azul de válvula de bola';
}
function threadDepth(od){return Math.min(25,Math.max(8,od*.3));}
function drawThread(point,axis,od,parent,female=false,socketMaterial=valveMat){
 const length=threadDepth(od),radial=normal(axis),side=cross(axis,radial);
 if(female){const profile=[[od*.48,0],[od*.70,0],[od*.70,length],[od*.48,length],[od*.48,0]].map(([r,y])=>new THREE.Vector2(r,y));const socket=mesh(new THREE.LatheGeometry(profile,48),socketMaterial,parent);socket.position.copy(v(point));socket.quaternion.setFromUnitVectors(yaxis,v(axis));socket.name='Conexión hembra NPT';}
 const curve=new THREE.Curve();curve.getPoint=t=>v(add(add(point,mul(axis,t*length)),add(mul(radial,Math.cos(t*Math.PI*12)*od*(female?.485:.505)),mul(side,Math.sin(t*Math.PI*12)*od*(female?.485:.505)))));const thread=mesh(new THREE.TubeGeometry(curve,96,Math.max(.55,od*.012),6,false),nutMat,parent);thread.name=female?'Rosca hembra NPT':'Rosca macho NPT';
}
function drawThreadedRV(n,group){
 const od=n.odMM,outOD=item(catalog,n.endNps).odMM;
 const castMat=new THREE.MeshStandardMaterial({color:0x52595c,metalness:.52,roughness:.65});
 castMat.userData.valveBody=true;

 const sealMat=new THREE.MeshStandardMaterial({color:0xc54427,roughness:.58});
 const atHeight=h=>add(n.start,mul(n.axis,h));
 const bodyStart=threadDepth(od),shoulder=n.length*.53,collarTop=n.length*.58;
 const outline=[[0,bodyStart],[od*.68,bodyStart],[od*.85,bodyStart+od*.18],
  [od*.94,bodyStart+od*.42],[od*.94,shoulder-od*.28],[od*.9,shoulder-od*.12],
  [od*.77,shoulder],[od*.60,shoulder+od*.08],[0,shoulder+od*.08]];
 const body=mesh(new THREE.LatheGeometry(outline.map(([r,h])=>new THREE.Vector2(r,h)),48),castMat,group);
 body.name='Cuerpo fundido RV';
 body.position.copy(v(n.start));
 body.quaternion.setFromUnitVectors(yaxis,v(n.axis));

 function hexSection(bottom,top,bottomRadius,topRadius,name){
  const part=mesh(new THREE.CylinderGeometry(topRadius,bottomRadius,top-bottom,6),castMat,group);
  part.position.copy(v(atHeight((bottom+top)/2)));
  part.quaternion.copy(body.quaternion);
  part.name=name;
 }
 hexSection(shoulder,collarTop,od*.64,od*.64,'Contratuerca hexagonal RV');
 hexSection(collarTop,n.length-od*.10,od*.59,od*.59,'Tapa hexagonal RV');
 hexSection(n.length-od*.10,n.length,od*.59,od*.52,'Bisel de la tapa RV');

 const outletSocketBack=sub(n.end,mul(n.endAxis,threadDepth(outOD)));
 const outletRoot=add(n.center,mul(n.endAxis,Math.min(od*.60,Math.hypot(...sub(outletSocketBack,n.center))*.7)));
 cylinder(outletRoot,outletSocketBack,outOD*.76,castMat,group,outOD*.70).name='Cuello de salida lateral RV';
 drawThread(n.start,n.axis,od,group,true);
 drawThread(n.end,mul(n.endAxis,-1),outOD,group,true);

 const front=norm(cross(n.axis,n.endAxis));
 const plugCenter=add(atHeight(bodyStart+od*.55),mul(front,od*.92));
 const plugRing=mesh(new THREE.TorusGeometry(od*.19,od*.044,8,32),castMat,group);
 plugRing.name='Alojamiento del tapón frontal RV';
 plugRing.position.copy(v(plugCenter));
 plugRing.quaternion.setFromUnitVectors(zaxis,v(front));
 const recess=mesh(new THREE.CircleGeometry(od*.13,6),nutMat,group);
 recess.name='Hueco hexagonal del tapón RV';
 recess.position.copy(v(add(plugCenter,mul(front,od*.015))));
 recess.quaternion.copy(plugRing.quaternion);

 const wireCenter=atHeight(collarTop-od*.07);
 const wire=mesh(new THREE.TorusGeometry(od*.59,od*.016,8,48),nutMat,group);
 wire.name='Alambre de precinto RV';
 wire.position.copy(v(wireCenter));
 wire.quaternion.setFromUnitVectors(zaxis,v(n.axis));
 const sealStart=add(wireCenter,mul(n.endAxis,od*.56));
 const sealEnd=add(add(sealStart,mul(n.endAxis,od*.43)),mul(n.axis,-od*.73));
 cylinder(sealStart,sealEnd,od*.017,nutMat,group);
 const seal=mesh(new THREE.BoxGeometry(od*.16,od*.53,od*.08),sealMat,group);
 seal.name='Precinto RV';
 seal.position.copy(v(sealEnd));
 seal.quaternion.setFromUnitVectors(yaxis,v(norm(sub(sealEnd,sealStart))));
}
function drawFlangedGate(n,f,finish,group){
 const od=n.odMM,up=n.normal,side=norm(cross(n.axis,up));
 const seat=add(n.start,mul(n.axis,f.lengthMM));
 const cast=new THREE.MeshStandardMaterial({color:0xadb2b6,metalness:.58,roughness:.48,side:THREE.DoubleSide});
 cast.userData.valveBody=true;

 const machined=new THREE.MeshStandardMaterial({color:0xc5cbd0,metalness:.67,roughness:.29});
 const at=h=>add(n.center,mul(up,h*od));
 tube(seat,finish,od,group,cast);
 const profile=[[0,-.79],[.32,-.77],[.56,-.63],[.72,-.38],[.78,-.03],[.73,.28],[.60,.51],[.58,.66],[0,.66]];
 const body=mesh(new THREE.LatheGeometry(profile.map(([r,h])=>new THREE.Vector2(r*od,h*od)),48),cast,group);
 body.name='Cuerpo de fundición de la compuerta';
 body.position.copy(v(n.center));
 body.quaternion.setFromRotationMatrix(new THREE.Matrix4().makeBasis(v(n.axis),v(up),v(side)));
 const halfRun=Math.hypot(...sub(finish,seat))/2;
 body.scale.x=Math.min(1,halfRun/(od*.82));
 cylinder(at(.60),at(.86),od*.84,cast,group).name='Brida del cuerpo';
 cylinder(at(.86),at(.89),od*.824,nutMat,group).name='Junta cuerpo–bonete';
 cylinder(at(.89),at(1.12),od*.84,machined,group).name='Brida del bonete';
 cylinder(at(1.12),at(1.37),od*.60,cast,group,od*.37).name='Bonete de fundición';
 for(let i=0;i<8;i++){
  const angle=(i+.5)*Math.PI/4;
  const offset=add(mul(n.axis,Math.cos(angle)*od*.70),mul(side,Math.sin(angle)*od*.70));
  const boltAt=h=>add(at(h),offset);
  cylinder(boltAt(.49),boltAt(1.28),od*.042,machined,group).name='Espárrago del bonete';
  for(const h of [.55,1.19]){
   const nut=mesh(new THREE.CylinderGeometry(od*.083,od*.083,od*.12,6),machined,group);
   nut.position.copy(v(boltAt(h)));
   nut.quaternion.setFromUnitVectors(yaxis,v(up));
   nut.name='Tuerca hexagonal del bonete';
  }
 }
 cylinder(at(1.29),at(1.52),od*.31,cast,group).name='Alojamiento del prensaestopas';
 cylinder(at(1.51),at(1.67),od*.27,machined,group).name='Prensaestopas';
 for(const sign of [-1,1]){
  const point=(height,offset)=>v(add(at(height),mul(side,sign*offset*od)));
  const curve=new THREE.CatmullRomCurve3([point(1.24,.32),point(1.58,.43),point(2.00,.41),point(2.39,.27)]);
  mesh(new THREE.TubeGeometry(curve,24,od*.125,12,false),cast,group).name='Puente curvo del vástago';
 }
 cylinder(at(2.30),at(2.52),od*.29,cast,group).name='Cabezal del puente';
 cylinder(at(1.49),at(2.93),od*.072,machined,group).name='Vástago ascendente';
 const wheelCenter=at(2.69);
 const wheelMaterial=new THREE.MeshStandardMaterial({color:0x193a74,metalness:.34,roughness:.42});
 const wheel=mesh(new THREE.TorusGeometry(od*.87,od*.051,12,64),wheelMaterial,group);
 wheel.name='Volante azul oscuro de tres radios';
 wheel.position.copy(v(wheelCenter));
 wheel.quaternion.setFromUnitVectors(zaxis,v(up));
 cylinder(at(2.53),at(2.79),od*.18,wheelMaterial,group).name='Cubo del volante';
 for(let i=0;i<3;i++){
  const angle=i*2*Math.PI/3;
  const radial=add(mul(n.axis,Math.cos(angle)),mul(side,Math.sin(angle)));
  cylinder(add(at(2.58),mul(radial,od*.11)),add(wheelCenter,mul(radial,od*.86)),od*.050,wheelMaterial,group);
 }
}
function drawPressureGauge(n,group){
 const od=n.odMM,radius=(n.length-od*.85)/2,face=n.normal;
 const steel=new THREE.MeshStandardMaterial({color:0xbabfc4,metalness:.62,roughness:.33});
 const depth=radius*.39;
 const back=sub(n.center,mul(face,depth*.58));
 const front=add(n.center,mul(face,depth*.42));
 const neckBase=add(n.start,mul(n.axis,threadDepth(od)));
 const neckTop=sub(n.center,mul(n.axis,radius*.87));
 cylinder(neckBase,neckTop,od*.61,steel,group,od*.46).name='Cuello del manómetro';
 drawThread(n.start,n.axis,od,group,true,steel);
 cylinder(back,front,radius,steel,group).name='Carcasa del manómetro';
 const rim=mesh(new THREE.TorusGeometry(radius*.935,radius*.056,12,64),steel,group);
 rim.position.copy(v(front));
 rim.quaternion.setFromUnitVectors(zaxis,v(face));
 rim.name='Bisel del manómetro';
 const dialCanvas=document.createElement('canvas');
 dialCanvas.width=dialCanvas.height=256;
 const ctx=dialCanvas.getContext('2d');
 ctx.fillStyle='#f5f8f9';
 ctx.fillRect(0,0,256,256);
 ctx.strokeStyle='#203342';
 ctx.fillStyle='#203342';
 ctx.textAlign='center';
 ctx.textBaseline='middle';
 ctx.font='bold 18px sans-serif';
 for(let tick=0;tick<=50;tick++){
  const angle=(135+270*tick/50)*Math.PI/180;
  const major=tick%10===0,length=major?82:92;
  const x=Math.cos(angle),y=Math.sin(angle);
  ctx.lineWidth=major?3:1.5;
  ctx.beginPath();ctx.moveTo(128+x*length,128+y*length);ctx.lineTo(128+x*104,128+y*104);ctx.stroke();
  if(major)ctx.fillText(String(tick/5),128+x*68,128+y*68);
 }
 ctx.lineWidth=4;
 ctx.beginPath();ctx.moveTo(146,110);ctx.lineTo(65,190);ctx.stroke();
 ctx.beginPath();ctx.arc(128,128,7,0,2*Math.PI);ctx.fill();
 ctx.font='bold 15px sans-serif';ctx.fillText('bar',128,192);
 const texture=new THREE.CanvasTexture(dialCanvas);
 texture.colorSpace=THREE.SRGBColorSpace;
 const dial=mesh(new THREE.CircleGeometry(radius*.90,64),new THREE.MeshBasicMaterial({map:texture}),group);
 dial.name='Carátula analógica del manómetro';
 dial.position.copy(v(add(front,mul(face,radius*.009))));
 dial.quaternion.setFromRotationMatrix(new THREE.Matrix4().makeBasis(v(norm(cross(n.axis,face))),v(n.axis),v(face)));
}
function drawFlangedPSV(n,inletFlange,finish,group){
 const od=n.odMM,axis=n.axis,outlet=n.endAxis,side=norm(cross(axis,outlet));
 const cast=new THREE.MeshStandardMaterial({color:0x66737b,metalness:.40,roughness:.62,side:THREE.DoubleSide});
 cast.userData.valveBody=true;

 const sealMaterial=new THREE.MeshStandardMaterial({color:0xb9472c,roughness:.62});
 const at=h=>add(n.start,mul(axis,h));
 const centerHeight=dot(sub(n.center,n.start),axis);
 const available=n.length-centerHeight;
 const base=centerHeight+available*.24;
 const shoulder=centerHeight+available*.60;
 const plateDepth=Math.min(od*.17,available*.075);
 const boltHeight=Math.min(od*.095,plateDepth*.75);
 const jointRotation=new THREE.Quaternion().setFromRotationMatrix(new THREE.Matrix4().makeBasis(v(outlet),v(side),v(axis)));
 const inletSeat=at(inletFlange.lengthMM);
 const outOD=item(catalog,n.endNps).odMM;
 tube(inletSeat,n.center,od,group,cast);
 tube(n.center,finish,outOD,group,cast);
 const body=mesh(new THREE.SphereGeometry(1,40,28),cast,group);
 body.name='Cuerpo fundido en ángulo de la PSV';
 body.position.copy(v(n.center));
 body.quaternion.copy(jointRotation);
 body.scale.set(od*.96,od*.89,Math.min(od*.94,available*.24));
 cylinder(n.center,at(base),od*.75,cast,group,od*.72).name='Cuello del cuerpo PSV';
 function plateAt(height,radius,depth,material,name){
  const corner=radius*.18;
  const outline=new THREE.Shape();
  const points=[[-radius+corner,-radius],[radius-corner,-radius],[radius,-radius+corner],[radius,radius-corner],[radius-corner,radius],[-radius+corner,radius],[-radius,radius-corner],[-radius,-radius+corner]];
  outline.moveTo(...points[0]);
  for(const point of points.slice(1))outline.lineTo(...point);
  outline.closePath();
  const geometry=new THREE.ExtrudeGeometry(outline,{depth,bevelEnabled:false});
  const part=mesh(geometry,material,group);
  part.position.copy(v(at(height)));
  part.quaternion.copy(jointRotation);
  part.name=name;
 }
 const jointRadius=od*.87;
 plateAt(base-plateDepth,jointRadius,plateDepth,cast,'Unión inferior del cuerpo PSV');
 plateAt(base,jointRadius,plateDepth*.12,nutMat,'Junta cuerpo–bonete PSV');
 plateAt(base+plateDepth*.12,jointRadius,plateDepth,cast,'Base del bonete PSV');
 cylinder(at(base+plateDepth),at(shoulder),od*.62,cast,group,od*.59).name='Bonete cerrado de la PSV';
 plateAt(shoulder,od*.81,plateDepth,cast,'Placa superior apernada PSV');
 for(const [height,offset] of [[base+plateDepth*1.12,od*.64],[shoulder+plateDepth,od*.60]]){
  for(const x of [-1,1])for(const y of [-1,1]){
   const point=add(add(at(height+boltHeight/2),mul(outlet,x*offset)),mul(side,y*offset));
   const bolt=mesh(new THREE.CylinderGeometry(od*.078,od*.078,boltHeight,6),flangeMat,group);
   bolt.position.copy(v(point));
   bolt.quaternion.setFromUnitVectors(yaxis,v(axis));
   bolt.name='Perno hexagonal del bonete PSV';
  }
 }
 const capBase=shoulder+plateDepth;
 const capRadius=od*.43,capHeight=n.length-capBase;
 const crown=Math.min(capRadius*.55,capHeight*.25);
 const capProfile=[[0,0],[capRadius,0],[capRadius,capHeight-crown],[capRadius*.94,capHeight-crown*.50],[capRadius*.73,capHeight-crown*.18],[capRadius*.35,capHeight],[0,capHeight]];
 const cover=mesh(new THREE.LatheGeometry(capProfile.map(([r,h])=>new THREE.Vector2(r,h)),48),cast,group);
 cover.position.copy(v(at(capBase)));
 cover.quaternion.setFromUnitVectors(yaxis,v(axis));
 cover.name='Tapa cilíndrica cerrada PSV';
 const eye=add(at(shoulder+plateDepth*.50),mul(outlet,-od*.84));
 const sealEnd=add(add(eye,mul(outlet,-od*.31)),mul(axis,-od*.29));
 cylinder(eye,sealEnd,od*.018,nutMat,group).name='Alambre del precinto PSV';
 const seal=mesh(new THREE.BoxGeometry(od*.10,od*.42,od*.065),sealMaterial,group);
 seal.position.copy(v(sealEnd));
 seal.quaternion.setFromUnitVectors(yaxis,v(norm(sub(sealEnd,eye))));
 seal.name='Precinto de seguridad PSV';
}
function drawValve(n,f,group){
 if(n.valveType==='rv'&&n.valveConnection==='threaded'){drawThreadedRV(n,group);return;}
 if (n.valveType === 'gate' && n.valveConnection && n.valveConnection !== 'flanged') {
  const [inlet, outlet] = valveEnds[n.valveConnection];
  const depth = Math.min(n.odMM * .48, n.length * .22);
  const seat = {...f, lengthMM:depth};
  const finish = sub(n.end,mul(n.axis,depth));
  drawFlangedGate(n,seat,finish,group);
  for (const [end, axis, type] of [[n.start,n.axis,inlet],[n.end,mul(n.axis,-1),outlet]]) {
   drawSleeve(end, axis, depth, n.odMM * .67, n.odMM * (type === 'socket' ? .5 : .44), group, valveMat);
   if (type === 'threaded') drawThread(end, axis, n.odMM, group, true);
  }
  return;
 }
 const threaded=n.valveConnection==='threaded';if(threaded)f={...f,lengthMM:n.odMM*.4};
 if(threaded)drawThread(n.start,n.axis,n.odMM,group,true);else drawFlange(add(n.start,mul(n.axis,f.lengthMM)),mul(n.axis,-1),f,group);
 const out=threaded?{...f,lengthMM:item(catalog,n.endNps).odMM*.4}:isRelief(n)?{...n.outletFlange,rating:n.endRating}:f,finish=sub(n.end,mul(n.endAxis,out.lengthMM));if(threaded)drawThread(n.end,mul(n.endAxis,-1),item(catalog,n.endNps).odMM,group,true);else drawFlange(finish,n.endAxis,out,group);
 if(n.valveType==='psv'&&!threaded){drawFlangedPSV(n,f,finish,group);return;}
 if(isRelief(n)){
  tube(add(n.start,mul(n.axis,f.lengthMM)),n.center,n.odMM,group,valveMat);tube(n.center,finish,item(catalog,n.endNps).odMM,group,valveMat);
  const body=mesh(new THREE.SphereGeometry(n.odMM*.9,32,24),valveMat,group);body.position.copy(v(n.center));
  const bottom=add(n.center,mul(n.axis,n.odMM)),top=add(n.start,mul(n.axis,n.length-n.odMM*.5));cylinder(bottom,top,n.odMM*.07,nutMat,group);
  const a=normal(n.axis),b=cross(n.axis,a),height=Math.hypot(...sub(top,bottom));
  for(const t of [-1,1])for(const u of [-1,1]){const offset=add(mul(a,n.odMM*.52*t),mul(b,n.odMM*.52*u));cylinder(add(bottom,offset),add(top,offset),n.odMM*.045,metal,group);}
  for(const p of [bottom,top])cylinder(sub(p,mul(n.axis,10)),add(p,mul(n.axis,10)),n.odMM*.8,valveMat,group);
  const curve=new THREE.Curve();curve.getPoint=t=>v(add(add(bottom,mul(n.axis,height*t)),add(mul(a,Math.cos(t*Math.PI*18)*n.odMM*.36),mul(b,Math.sin(t*Math.PI*18)*n.odMM*.36))));mesh(new THREE.TubeGeometry(curve,144,n.odMM*.045,8,false),nutMat,group);
  cylinder(top,add(n.start,mul(n.axis,n.length)),n.odMM*.4,valveMat,group);const leverBase=add(n.center,mul(n.normal,-n.odMM*1.05)),leverTop=add(leverBase,mul(n.axis,n.length*.28));cylinder(leverBase,leverTop,n.odMM*.045,nutMat,group).name='Palanca lateral '+n.valveType.toUpperCase();return;
 }
 if(!threaded&&n.valveType==='gate'){drawFlangedGate(n,f,finish,group);return;}
 if(n.valveType==='ball'){drawBallValve(n,f,finish,group);return;}
 tube(add(n.start,mul(n.axis,f.lengthMM)),finish,n.odMM,group,valveMat);
 const body=mesh(['globe','check'].includes(n.valveType)?new THREE.SphereGeometry(n.odMM*.85,32,24):n.valveType==='butterfly'?new THREE.CylinderGeometry(n.odMM*.95,n.odMM*.95,n.odMM*.35,40):new THREE.BoxGeometry(n.odMM*1.8,n.odMM*1.4,n.odMM*1.8),valveMat,group);body.position.copy(v(n.center));body.quaternion.setFromUnitVectors(yaxis,v(n.axis));
 if(n.valveType==='check'){cylinder(add(n.center,mul(n.normal,n.odMM*.65)),add(n.center,mul(n.normal,n.odMM)),n.odMM*.7,flangeMat,group);return;}
 const stemStart=add(n.center,mul(n.normal,n.odMM*.6)),stemEnd=add(n.center,mul(n.normal,n.odMM*2.5));cylinder(stemStart,stemEnd,n.odMM*.09,nutMat,group);
 if(['gate','globe'].includes(n.valveType)){const wheelMaterial=new THREE.MeshStandardMaterial({color:0x193a74,metalness:.34,roughness:.42});cylinder(stemStart,add(n.center,mul(n.normal,n.odMM*1.5)),n.odMM*.35,valveMat,group);const wheel=mesh(new THREE.TorusGeometry(n.odMM*.7,n.odMM*.07,10,40),wheelMaterial,group);wheel.position.copy(v(stemEnd));wheel.quaternion.setFromUnitVectors(zaxis,v(n.normal));for(const a of [0,Math.PI/2]){const side=add(mul(n.axis,Math.cos(a)*n.odMM*.65),mul(cross(n.normal,n.axis),Math.sin(a)*n.odMM*.65));cylinder(sub(stemEnd,side),add(stemEnd,side),n.odMM*.04,wheelMaterial,group);}}
 else cylinder(stemEnd,add(stemEnd,mul(n.axis,n.odMM*2)),n.odMM*.10,nutMat,group);
}
function drawElbolet(n,group){
 const host=n.origin.elbowSurface,od=item(catalog,n.outNps).odMM,axis=n.axis,u=normal(axis),b=cross(axis,u),steps=64;
 const baseR=Math.min(od*.78,host.odMM*.40),bore=Math.min(od*.42,baseR*.78),outer=od/2;
 function direction(a){return add(mul(u,Math.cos(a)),mul(b,Math.sin(a)));}
 const rings=[],seat=[];
 for(let ring=0;ring<6;ring++){const points=[];for(let i=0;i<=steps;i++){const d=direction(i*2*Math.PI/steps);let point;
  if(ring===0||ring===5){const offset=add(n.runCenter,mul(d,ring===0?baseR:bore));point=add(offset,mul(axis,elbowSeat(offset,axis,host)));if(ring===0)seat.push(v(point));}
  else{const radius=ring===1?Math.max(outer,baseR*.82):ring===2?outer:bore,center=ring===1?add(n.start,mul(axis,n.length*.36)):ring===2||ring===3?n.end:add(n.start,mul(axis,n.length*.36));point=add(center,mul(d,radius));}
  points.push(point);}rings.push(points);}
 const positions=[],indices=[];for(const ring of rings)for(const point of ring)positions.push(...point);
 for(let ring=0;ring<rings.length;ring++){const next=(ring+1)%rings.length;for(let i=0;i<steps;i++){const a=ring*(steps+1)+i,c=next*(steps+1)+i;indices.push(a,c,a+1,a+1,c,c+1);}}
 const geometry=new THREE.BufferGeometry();geometry.setAttribute('position',new THREE.Float32BufferAttribute(positions,3));geometry.setIndex(indices);geometry.computeVertexNormals();const fitting=mesh(geometry,metal,group);fitting.name='Elbolet hueco con base adaptada al codo';
 const weldPath=new THREE.CatmullRomCurve3(seat.slice(0,-1),true);const weld=mesh(new THREE.TubeGeometry(weldPath,96,Math.max(1.5,od*.035),8,true),weldMaterial,group);weld.name='Soldadura siguiendo superficie del codo';
}
function openElboletBores(geometry,elbow,layout){
 const fittings=layout.nodes.filter(n=>n.kind==='elbolet'&&n.parentPort===elbow.id+':tap');if(!fittings.length)return geometry;
 const position=geometry.getAttribute('position'),index=geometry.getIndex(),kept=[];
 for(let i=0;i<index.count;i+=3){const ids=[index.getX(i),index.getX(i+1),index.getX(i+2)],point=[0,0,0];for(const id of ids){point[0]+=position.getX(id)/3;point[1]+=position.getY(id)/3;point[2]+=position.getZ(id)/3;}
  const cut=fittings.some(n=>{const od=item(catalog,n.outNps).odMM,bore=Math.min(od*.42,Math.min(od*.78,n.odMM*.40)*.78),q=sub(point,n.runCenter),along=dot(q,n.axis);return along>0&&Math.hypot(...sub(q,mul(n.axis,along)))<bore*.98;});if(!cut)kept.push(...ids);
 }
 geometry.setIndex(kept);return geometry;
}
function colorPipeGroup(group,color,valveBodyOnly=false){
 const variants=new Map();
 group.traverse(object=>{
  const material=object.material;
  if(!object.isMesh||!material?.color||material.map||material===weldMaterial)return;
  if(valveBodyOnly&&material!==valveMat&&!material.userData.valveBody)return;
  if(!shared.has(material)){material.color.set(color);return;}
  if(!variants.has(material)){
   const tinted=material.clone();
   tinted.color.set(color);
   variants.set(material,tinted);
  }
  object.material=variants.get(material);
 });
}
$('north-visible').onchange=()=>mutate(d=>{d.northRose={visible:$('north-visible').checked,locked:d.northRose?.locked||false,angleDeg:d.northRose?.angleDeg||0};});$('north-locked').onchange=()=>mutate(d=>{d.northRose={visible:d.northRose?.visible||false,angleDeg:d.northRose?.angleDeg||0,locked:$('north-locked').checked};});$('north-angle').onchange=()=>{if(design.northRose?.locked)return;mutate(d=>{d.northRose={visible:d.northRose?.visible||false,locked:false,angleDeg:Number($('north-angle').value)};});};
const drawingOverlays=new THREE.Group();drawingOverlays.name='Cotas y TAG con controles propios';scene.add(drawingOverlays);
for (const id of ['support-tags', 'tank-tags', 'valve-tags', 'support-dimensions', 'weld-dimensions']) {
 $(id).onchange = renderModel;
}
function drawSupportTag(object, group, overlays, color = 0xffffff) {
 const top = group.localToWorld(new THREE.Vector3(0, 0, object.height));
 const sprite = label(object.tag, top.toArray(), true);
 sprite.userData.nearSupport = true;
 sprite.material.color.setHex(color);
 overlays.add(sprite);
}

function drawTankTag(object, group) {
 if (!$('tank-tags').checked || object.tagPlacement === 'hidden') return;
 const {a: diameter, height} = object;
 const radius = diameter / 2;
 const top = new THREE.Vector3(0, 0, height);
 const sprite = label(object.tag, group.localToWorld(top.clone()).toArray());
 drawingOverlays.add(sprite);
 const localView = new THREE.Vector3();
 const worldRotation = new THREE.Quaternion();
 sprite.userData.surfaceAnchor = view => {
  if (object.tagPlacement !== 'side') return group.localToWorld(top.clone());
  group.getWorldQuaternion(worldRotation);
  localView.copy(view).applyQuaternion(worldRotation.invert());
  const azimuth = Math.hypot(localView.x, localView.y) > 1e-6 ? Math.atan2(localView.y, localView.x) : 0;
  return group.localToWorld(new THREE.Vector3(radius * Math.cos(azimuth), radius * Math.sin(azimuth), height / 2));
 };
}

function drawValveTag(node, group) {
 if (!$('valve-tags').checked || node.tagPlacement === 'hidden') return;
 const bounds = new THREE.Box3().setFromObject(group);
 const center = v(node.center);
 const range = bounds.getSize(new THREE.Vector3()).length();
 const ray = new THREE.Raycaster();
 const surface = direction => {
  ray.set(center.clone().addScaledVector(direction, range), direction.clone().negate());
  return ray.intersectObject(group, true)[0]?.point;
 };
 if (node.tagPlacement === 'side') {
  const side = new THREE.Vector3(-node.axis[1], node.axis[0], 0);
  if (side.lengthSq() < 1e-8) side.set(1, 0, 0);
  side.normalize();
  const near = surface(side) ?? center.clone().addScaledVector(side, node.odMM / 2);
  const far = surface(side.clone().negate()) ?? center.clone().addScaledVector(side, -node.odMM / 2);
  const sprite = label(node.tag, near.toArray());
  drawingOverlays.add(sprite);
  sprite.userData.surfaceAnchor = view => view.dot(side) >= 0 ? near : far;
 } else {
  const top = surface(new THREE.Vector3(0, 0, 1)) ?? new THREE.Vector3(center.x, center.y, bounds.max.z);
  const sprite = label(node.tag, top.toArray());
  drawingOverlays.add(sprite);
  sprite.userData.surfaceAnchor = () => top;
 }
}

function drawDimension(dim, offset, color) {
 const points = dim.points.map(point => add(point, offset));
 const material = new THREE.LineBasicMaterial({color, depthTest:false});
 for (const path of [points, [dim.points[0], points[0]], [dim.points.at(-1), points.at(-1)]]) {
  const geometry = new THREE.BufferGeometry().setFromPoints(path.map(v));
  drawingOverlays.add(new THREE.Line(geometry, material));
 }
 const caption = dim.distance.toLocaleString('es-CL', {maximumFractionDigits:1});
 drawingOverlays.add(label(caption, add(dim.midpoint, offset), true));
}

function drawPipingComponents(source, layout, parent) {
 const lineRoots = componentLineRoots(source);
 const componentsById = new Map(source.components.map(component => [component.id, component]));
 for(const n of layout.nodes){const group=new THREE.Group();group.userData.id=n.id;parent.add(group);const f={...n.flange,rating:n.rating};
  if(n.outletEndFlange)drawFlange(n.end,n.endAxis,{...n.outletEndFlange,rating:n.rating},group);
  if(n.branch?.flangeSpec)drawFlange(n.branch.bodyPosition,n.branch.axis,{...n.branch.flangeSpec,rating:n.rating},group);
  if(n.adapter)drawFlange(n.adapter.start,n.adapter.axis,f,group);
  if(hasInletWeld(n)){const weld=mesh(new THREE.TorusGeometry(item(catalog,n.origin.nps??n.nps).odMM/2,Math.max(1.3,n.odMM*.018),8,40),weldMaterial,group);weld.name='Cordón de soldadura';if(n.weldTag)weld.userData.weldComponentId=n.id;weld.position.copy(v(n.origin.position));weld.quaternion.setFromUnitVectors(zaxis,v(n.axis));}
  if(n.origin.endType==='flanged'){bolts(add(n.origin.position,mul(n.axis,1.5)),n.axis,f,group);}else if(n.adapter&&!n.adapter.reverse){bolts(add(n.adapter.start,mul(n.axis,f.lengthMM+1.5)),n.axis,f,group);}
  if(n.kind==='weldolet'){
   const od=item(catalog,n.outNps).odMM,neck=add(n.start,mul(n.axis,n.length*.75));
   drawSleeve(n.start,n.axis,n.length*.75,n.fitting.baseMM/2,od*.43,group);
   drawSleeve(neck,n.axis,n.length*.125,n.fitting.topMM/2,od*.43,group);
   drawSleeve(add(neck,mul(n.axis,n.length*.125)),n.axis,n.length*.125,od/2,od*.43,group);
  }
  else if(n.kind==='elbolet')drawElbolet(n,group);
  else if(n.kind==='poncho')drawPonchoGeometry(n,group,metal,nutMat);
  else if(isOlet(n)){const od=item(catalog,n.outNps).odMM;const neck=add(n.start,mul(n.axis,n.length*.65));cylinder(n.start,neck,od*.88,metal,group,od*.57);tube(neck,n.end,od,group);if(n.kind==='thredolet'){for(let i=0;i<5;i++){const thread=mesh(new THREE.TorusGeometry(od*.43,Math.max(.8,od*.012),6,32),nutMat,group);thread.name='Rosca NPT thredolet';thread.position.copy(v(sub(n.end,mul(n.axis,2+i*2))));thread.quaternion.setFromUnitVectors(zaxis,v(n.axis));}}const weld=mesh(new THREE.TorusGeometry(od*.85,Math.max(2,od*.055),10,40),weldMaterial,group);weld.name='Soldadura sockolet a línea principal';weld.position.copy(v(n.start));weld.quaternion.setFromUnitVectors(zaxis,v(n.axis));}
  else if(n.kind==='pipe'){if(n.endType==='vent45'&&!n.pipeCurveDeg)drawVentNipple(n,group);else if(n.pipeCurveDeg)drawCurvedPipe(n,group);else tube(n.start,n.end,n.odMM,group);if(n.inletType==='threaded')drawThread(n.start,n.axis,n.odMM,group);if(n.endType==='threaded')drawThread(n.end,mul(n.endAxis,-1),n.odMM,group);}
  else if(n.kind==='elbow'){const R=elbowRadius(n,n.nps,n.odMM),angle=n.bendAngle*Math.PI/180,path=new THREE.Curve();path.getPoint=t=>v(add(n.start,add(mul(n.axis,R*Math.sin(angle*t)),mul(n.normal,R*(1-Math.cos(angle*t))))));mesh(openElboletBores(new THREE.TubeGeometry(path,96,n.odMM/2,64,false),n,layout),metal,group);if(n.endType==='threaded'){drawThread(n.start,n.axis,n.odMM,group,true);drawThread(n.end,mul(n.endAxis,-1),n.odMM,group,true);}}
  else if(n.kind==='tee'){tube(n.teeA,n.teeB,n.odMM,group);tube(n.center,n.teeLegEnd,item(catalog,n.branchNps).odMM,group);}
  else if(n.kind==='reducer')reducer(n,group);
  else if(n.kind==='flange')drawFlange(n.reverse?n.end:n.start,n.reverse?mul(n.axis,-1):n.axis,f,group);
  else if(n.kind==='flangeSW'){
   const axis=n.reverse?mul(n.axis,-1):n.axis,start=n.reverse?n.end:n.start;
   const faceLength=f.raisedFaceMM&&f.face!=='FF'?(f.rating==='600#'?6.35:1.5875):0;
   const hubLength=n.profile==='LJ'?n.length-n.lapThickness:n.length-f.thicknessMM-faceLength;
   if(n.profile==='LJ'){f.thicknessMM=n.lapThickness;f.face='FF';}
   const sw=socketFlange(n.nps,n.rating,f);
   const stepped=!n.profile&&sw&&Math.abs(n.length-sw.lengthMM)<.001&&sw.depth>=hubLength&&sw.depth<n.length-faceLength;
   const socketRadius=stepped?sw.socketID/2:n.odMM/2;
   drawSleeve(start,axis,hubLength,(sw?.hub??f.hubDiameterMM)/2,socketRadius,group);
   plate(add(start,mul(axis,hubLength)),axis,stepped?{...f,boreRadiusMM:socketRadius}:f,group).name=catalog.profiles[n.profile]?.label||'Brida SW';
   if(stepped)drawSleeve(add(start,mul(axis,sw.depth)),axis,n.length-faceLength-sw.depth,socketRadius,n.odMM*.43,group);
   if(faceLength&&n.profile!=='LJ')drawSleeve(add(start,mul(axis,n.length-faceLength)),axis,faceLength,f.raisedFaceMM/2,n.odMM*.43,group);
  }
  else if(n.headMM){
   const neck=sub(n.end,mul(n.axis,n.headMM));
   drawSleeve(n.start,n.axis,n.length-n.headMM,n.odMM/2,n.odMM*.34,group);
   const head=mesh(new THREE.CylinderGeometry(n.odMM*.61,n.odMM*.61,n.headMM,6),metal,group);
   head.position.copy(v(mul(add(neck,n.end),.5)));head.quaternion.setFromUnitVectors(new THREE.Vector3(0,1,0),v(n.axis));
  }
  else if(n.endType==='closed'){
   drawSleeve(n.start,n.axis,n.length*.8,n.odMM*.67,n.odMM*.5,group);
   cylinder(sub(n.end,mul(n.axis,n.length*.2)),n.end,n.odMM*.67,metal,group);
  }
  else if(isCoupling(n)){
   const threaded=n.kind.endsWith('NPT'),half=n.kind.startsWith('half');
   const bore=n.odMM*(threaded?.46:.5),outer=n.odMM*.67;
   const socketLength=n.length*.4;
   drawSleeve(n.start,n.axis,socketLength,outer,bore,group);
   drawSleeve(add(n.start,mul(n.axis,socketLength)),n.axis,n.length-socketLength*(half?1:2),outer,n.odMM*.42,group);
   if(!half)drawSleeve(sub(n.end,mul(n.axis,socketLength)),n.axis,socketLength,outer,bore,group);
   if(threaded)drawThread(n.start,n.axis,n.odMM,group,true);
   if(threaded&&!half)drawThread(n.end,mul(n.axis,-1),n.odMM,group,true);
  }
  else if(n.kind==='cap')plate(n.start,n.axis,f,group,true);
  else if(n.kind==='gauge')drawPressureGauge(n,group);
  else if(n.kind==='valve')drawValve(n,f,group);
  const component=componentsById.get(n.id);
  const color=component?.elementColor||savedLineColor(lineRoots.get(n.id));
  if(color)colorPipeGroup(group,color,n.kind==='valve');
 }
}

const referenceGroup = new THREE.Group();
const referenceLabels = new THREE.Group();
scene.add(referenceGroup, referenceLabels);
$('reference-support-tags').onchange = () => workspace.draw();
let referenceSource, referenceLayout;

function refreshReference() {
 const reference = design.reference;
 if (reference !== referenceSource) {
  for (const equipment of reference?.equipments || []) validateAsset(equipment.asset);
  referenceLayout = reference ? compute(reference, catalog) : null;
  referenceSource = reference;
  clear(referenceGroup);
  clear(referenceLabels);
  if (renderer && referenceLayout) {
   drawPipingComponents(reference, referenceLayout, referenceGroup);
   for (const node of referenceLayout.nodes) {
    const group = referenceGroup.children.find(child => child.userData.id === node.id);
    group.userData.referenceTag = node.tag;
    group.userData.referenceWeldTag = node.weldTag;
   }
   for (const object of reference.externalObjects || []) {
    drawExternalObject(referenceGroup, object, false);
    const group = referenceGroup.children.at(-1);
    drawShapeOutlets(group,object,referenceLayout);
    group.userData.referenceTag = object.tag;
    if (object.kind === 'support') drawSupportTag(object, group, referenceLabels, 0xbce4f2);
   }
   for (const equipment of reference.equipments || []) {
    const group = loadAsset(equipment.asset);
    group.position.set(...equipment.position);
    group.rotation.z = equipment.rotationDeg * Math.PI / 180;
    group.userData.referenceTag = equipment.tag;
    referenceGroup.add(group);
   }
   colorPipeGroup(referenceGroup, '#77949f');
  }
 }
 $('reference-support-tags-control').hidden = !reference?.externalObjects?.some(object => object.kind === 'support');
 $('remove-reference').hidden = !reference;
 $('load-reference').textContent = reference ? 'Actualizar referencia desde JSON' : 'Cargar referencia de solo lectura (JSON)';
 $('reference-info').hidden = !reference;
 $('reference-info').textContent = reference ? 'Referencia de solo lectura · ' + reference.title : '';
}

function identifyReference(tag) {
 $('reference-info').textContent = 'Referencia de solo lectura · ' + design.reference.title + ' · TAG ' + tag;
}

function renderModel(){
 ruler.clear();$('ruler-result').textContent='Modelo actualizado. Marca el primer punto.';if(!rulerActive)$('ruler-panel').hidden=true;
 refreshReference();
 if(!renderer){workspace.draw();return;}
 clear(drawingOverlays);clear(pipeModel);clear(externalGroup);clear(repairsGroup);clear(annotationsGroup);clear(portsGroup);clear(labelsGroup);syncEquipmentModels();
 drawPipingComponents(design, result, pipeModel);
 for(const object of design.externalObjects||[]){
  drawExternalObject(externalGroup,object,object.id===selectedExternalId);
  drawShapeOutlets(externalGroup.children.at(-1),object,result);
  if(object.elementColor)colorPipeGroup(externalGroup.children.at(-1),object.elementColor);
 }
 const details={...design};
 for(const key of ['repairs','annotations'])details[key]=(design[key]||[]).map(item=>item.elementColor?{...item,color:item.elementColor}:item);
 drawRepairs(repairsGroup,details,result,repairMat,weldMaterial);createAnnotations(annotationsGroup,details);
 const box=new THREE.Box3().setFromObject(model);totalSize=box.isEmpty()?1500:Math.max(box.getSize(new THREE.Vector3()).length(),500);grid.position.z=box.isEmpty()?-1:box.min.z-40;
 for(const repair of design.repairs||[]){const node=result.nodes.find(n=>n.id===repair.hostId),frame=pipeFrame(node,repair.startMM+repair.lengthMM/2),point=add(frame.point,mul(normal(frame.axis,repair.rollDeg),node.odMM/2+repair.thicknessMM+totalSize*.025));label(repair.tag,point);}
 for (const group of externalGroup.children) {
  const object = design.externalObjects.find(item => item.id === group.userData.externalId);
  if (object.kind === 'tank') {
   drawTankTag(object, group);
  } else if (object.kind === 'support' && $('support-tags').checked) {
   drawSupportTag(object, group, drawingOverlays);
  }
 }
 if ($('support-dimensions').checked) {
  for (const dim of supportDimensions(design, result)) {
   const drop = Math.max(80, dim.from.height, dim.to.height) + totalSize * .04;
   drawDimension(dim, [0, 0, -drop], 0xb77a29);
  }
 }
 if ($('weld-dimensions').checked) {
  for (const dim of weldDimensions(result)) {
   const direction = Math.abs(dim.pipe.axis[2]) > .85 ? dim.pipe.normal : [0, 0, 1];
   const offset = Math.max(dim.pipe.odMM * 1.2, totalSize * .025);
   drawDimension(dim, mul(direction, offset), 0x2385aa);
  }
 }
 for(const e of design.equipments||[]){const group=equipmentModel.children.find(g=>g.userData.equipmentId===e.id),box=new THREE.Box3().setFromObject(group),center=box.getCenter(new THREE.Vector3());label(e.tag,[center.x,center.y,box.max.z+totalSize*.04]);}
 for(const n of result.nodes){if(n.weldTag)label(n.weldTag,add(n.start,mul(normal(n.axis),Math.max(n.odMM,totalSize*.04))));if(n.kind==='valve'){drawValveTag(n,pipeModel.children.find(group=>group.userData.id===n.id));continue;}const shift=Math.max(n.odMM*1.3,totalSize*.06),point=add(n.center,mul(n.normal,shift));const sprite=label(n.tag+(n.kind==='pipe'?' · '+n.length.toFixed(0)+' mm':''),point);sprite.userData.selected=n.id===selected;if(sprite.userData.selected)sprite.material.color.setHex(0xffc66d);const line=new THREE.Line(new THREE.BufferGeometry().setFromPoints([v(n.center),v(point)]),new THREE.LineBasicMaterial({color:0x9eafbd,transparent:true,opacity:.8,depthTest:false}));sprite.userData.line=line;sprite.userData.center=[...n.center];labelsGroup.add(line);}
 for(const p of result.freePorts){if(p.id!=='origin')label(p.label,add(p.position,mul(normal(p.axis),Math.max(80,totalSize*.035))));const r=Math.max(8,Math.min(40,totalSize*.012)),m=mesh(new THREE.SphereGeometry(r,20,16),new THREE.MeshStandardMaterial({color:p.id===activePort?0xf7a73b:0x20b99d,emissive:p.id===activePort?0x422200:0x003329}),portsGroup);m.position.copy(v(p.position));m.userData.portId=p.id;}
 labelsGroup.visible=labelsVisible;grid.scale.setScalar(Math.max(1,totalSize/6000));axes.scale.setScalar(Math.max(1,totalSize/2000));highlight();
}
function refreshWeldedLength(){
 const nodes=new Map(result.nodes.map(node=>[node.id,node]));
 let current=nodes.get(selected);
 const end=current;
 let total=0;
 let firstPipe;
 const visited=new Set();
 while(current&&!visited.has(current.id)){
  visited.add(current.id);
  if(current.kind==='pipe'){
   total+=current.length;
   firstPipe=current;
  }
  if(current.origin.endType!=='plain'||current.hideInletWeld||current.adapter)break;
  current=nodes.get(current.parentPort?.split(':',1)[0]);
 }
 weldedLength.hidden=!firstPipe;
 weldedLength.textContent=firstPipe?'Largo de tubería soldada · '+firstPipe.tag+' → '+end.tag+' · '+(total/1000).toLocaleString('es-CL',{maximumFractionDigits:3})+' m':'';
}
function highlight(){refreshWeldedLength();refreshElementColor();workspace.draw();if(!renderer)return;refreshSupportSelection();model.traverse(o=>{if(o.isMesh&&o.material){const id=o.parent?.userData.id;/* Materiales compartidos se mantienen neutros; la selección usa un recuadro. */}});const old=scene.getObjectByName('selection-box');if(old){scene.remove(old);old.geometry.dispose();old.material.dispose();}if(selected||selectedEquipmentId||selectedRepairId){const group=selected?pipeModel.children.find(g=>g.userData.id===selected):selectedEquipmentId?equipmentModel.children.find(g=>g.userData.equipmentId===selectedEquipmentId):repairsGroup.children.find(g=>g.userData.repairId===selectedRepairId);if(group){const box=new THREE.BoxHelper(group,0xffc66d);box.name='selection-box';scene.add(box);}}}
function arrangeLabels(){
 camera.updateMatrixWorld();const size=renderer.getSize(new THREE.Vector2()),w=size.x,h=size.y,units=(camera.top-camera.bottom)/camera.zoom/h,font=capturing?22:11,occupied=[];
 const view = camera.getWorldDirection(new THREE.Vector3()).negate();
 referenceLabels.visible = !capturing && referenceGroup.visible && $('reference-support-tags').checked;
 const sprites = [
  ...(labelsVisible ? labelsGroup.children : []),
  ...drawingOverlays.children,
  ...(referenceLabels.visible ? referenceLabels.children : []),
 ].filter(item => item.isSprite);
 sprites.sort((a,b) => Number(Boolean(b.userData.surfaceAnchor)) - Number(Boolean(a.userData.surfaceAnchor)));
 for (const sprite of sprites) {
  const data = sprite.userData;
  const anchor = data.surfaceAnchor ? data.surfaceAnchor(view).clone() : v(data.anchor);
  const projected = anchor.project(camera);
  const labelWidth = Math.max(24, data.textWidth * font / data.fontSize), labelHeight = font + 5;
  const inside = capturing || [projected.x, projected.y, projected.z].every(value => value >= -1 && value <= 1);
  sprite.visible = inside;
  if (data.line) data.line.visible = inside;
  if (!inside) continue;
  let x = (projected.x + 1) * w / 2, y = (1 - projected.y) * h / 2;
  if (data.nearSupport) {
   const gap = font / 2 + 4;
   const candidates = [[0, -gap], [0, gap], [-12, -gap], [12, -gap], [0, -2 * gap]];
   const position = candidates.find(([dx,dy]) => {
    const left = x + dx - labelWidth / 2 - 4, right = left + labelWidth + 8;
    const top = y + dy - labelHeight / 2 - 3, bottom = top + labelHeight + 6;
    return left >= 0 && right <= w && top >= 0 && bottom <= h
     && !occupied.some(box => left < box.x + box.w && right > box.x && top < box.y + box.h && bottom > box.y);
   });
   if (!position && !capturing) {
    sprite.visible = false;
    continue;
   }
   const [dx,dy] = position || candidates[0];
   x += dx;
   y += dy;
  } else if (!data.surfaceAnchor) {
   x = Math.max(labelWidth / 2 + 12, Math.min(w - labelWidth / 2 - 12, x));
   y = Math.max(labelHeight + 12, Math.min(h - labelHeight - 15, y));
  }
  for (let attempt = 0; attempt < 14; attempt++) {
   const box = {x:x-labelWidth/2-4, y:y-labelHeight/2-3, w:labelWidth+8, h:labelHeight+6};
   if (data.nearSupport || data.surfaceAnchor || !occupied.some(r=>box.x<r.x+r.w&&box.x+box.w>r.x&&box.y<r.y+r.h&&box.y+box.h>r.y)) {
    occupied.push(box);
    break;
   }
   y -= labelHeight + 6;
   if (y < 25) {
    y = Math.min(h - 30, (1 - projected.y) * h / 2 + labelHeight * (attempt + 1));
    x = Math.min(w - labelWidth / 2 - 12, x + 30);
   }
  }
  sprite.scale.set(units*512*font/data.fontSize,units*80*font/data.fontSize,1);sprite.position.set(x/w*2-1,1-y/h*2,projected.z).unproject(camera);
  if(data.line){const attr=data.line.geometry.getAttribute('position');attr.setXYZ(0,...data.center);attr.setXYZ(1,sprite.position.x,sprite.position.y,sprite.position.z);attr.needsUpdate=true;}
 }
}
function fit(view='iso',aspectOverride=null,forPdf=false){
 if(!renderer){workspace.draw();return;}
 const box = new THREE.Box3();
 box.expandByObject(model);
 if (referenceGroup.visible) box.expandByObject(referenceGroup);
 if(box.isEmpty())box.setFromCenterAndSize(new THREE.Vector3(),new THREE.Vector3(1200,1200,800));
 const center=box.getCenter(new THREE.Vector3()),size=box.getSize(new THREE.Vector3()),extent=Math.max(size.length(),500),aspect=aspectOverride||((wrap.clientWidth||800)/(wrap.clientHeight||650));
 let direction={iso:[1,-1,1],front:[0,-1,0],top:[0,0,1],side:[1,0,0]}[view];if(!direction)direction=camera.position.clone().sub(controls.target).normalize().toArray();
 const damping=controls.enableDamping;controls.enableDamping=false;controls.update();controls.enableDamping=damping;
 controls.target.copy(center);camera.up.set(...(view==='top'?[0,1,0]:[0,0,1]));camera.position.copy(center).addScaledVector(v(direction).normalize(),extent*3);camera.lookAt(center);camera.updateMatrixWorld();
 const points = [];
 const corner = new THREE.Vector3();
 const matrix = new THREE.Matrix4();
 const collect = object => {
  if (!object.visible || !object.geometry || !(object.isMesh || object.isLine)) return;
  if (!object.geometry.boundingBox) object.geometry.computeBoundingBox();
  const bounds = object.geometry.boundingBox;
  matrix.multiplyMatrices(camera.matrixWorldInverse, object.matrixWorld);
  for (const x of [bounds.min.x, bounds.max.x]) {
   for (const y of [bounds.min.y, bounds.max.y]) {
    for (const z of [bounds.min.z, bounds.max.z]) {
     corner.set(x,y,z).applyMatrix4(matrix);
     points.push({x:corner.x, y:corner.y});
    }
   }
  }
 };
 model.updateMatrixWorld(true);
 model.traverseVisible(collect);
 referenceGroup.updateMatrixWorld(true);
 referenceGroup.traverseVisible(collect);
 if (forPdf) {
  drawingOverlays.updateMatrixWorld(true);
  drawingOverlays.traverseVisible(collect);
 }
 const angle = forPdf ? horizontalExportAngle(points, 260 / 124) : 0;
 const {minX, maxX, minY, maxY} = projectedBounds(points, angle);
 let width = 600, height = 400;
 if (points.length) {
  if (angle) {
   camera.up.set(-Math.sin(angle), Math.cos(angle), 0).applyQuaternion(camera.quaternion);
   camera.lookAt(center);
  }
  width = (maxX - minX) / 2;
  height = (maxY - minY) / 2;
  const shift = new THREE.Vector3((minX + maxX) / 2, (minY + maxY) / 2, 0).applyQuaternion(camera.quaternion);
  camera.position.add(shift);
  controls.target.add(shift);
 }
 const h = Math.max(150,height,width/aspect) * (forPdf ? 1.16 : 1.38);
 camera.left=-h*aspect;camera.right=h*aspect;camera.top=h;camera.bottom=-h;camera.near=.1;camera.far=Math.max(1e6,extent*10);camera.zoom=1;camera.updateProjectionMatrix();controls.update();
 camera.updateMatrixWorld();
}
function resize(){
 if(!renderer||wrap.hidden){height();return;}
 const width=wrap.clientWidth||800,heightPx=wrap.clientHeight||650;
 renderer.setSize(width,heightPx,false);
 const halfWidth=(camera.top-camera.bottom)/2*width/heightPx;
 camera.left=-halfWidth;
 camera.right=halfWidth;
 camera.updateProjectionMatrix();
 height();
}
new ResizeObserver(resize).observe(wrap);
new ResizeObserver(height).observe(document.body);
const ruler=createRuler(scene);let rulerActive=false;
function setRulerActive(on){rulerActive=on;$('ruler-toggle').setAttribute('aria-pressed',String(on));$('ruler-toggle').classList.toggle('primary',on);$('ruler-panel').hidden=!on&&!ruler.getPoints().length;canvas.style.cursor=on?'crosshair':'';}
$('ruler-toggle').onclick=()=>{if(!rulerActive){if(!renderer){status('La regla 3D requiere WebGL.',true);return;}$('view-3d').click();marking=false;setWeldMode(false);$('annotation-place').textContent='Elegir punto para nueva marca';}setRulerActive(!rulerActive);};
$('ruler-clear').onclick=()=>{ruler.clear();$('ruler-result').textContent='Marca el primer punto sobre el modelo.';if(!rulerActive)$('ruler-panel').hidden=true;};
window.addEventListener('keydown',event=>{if(event.key==='Escape'&&rulerActive)setRulerActive(false);});
function measureAt(x,y,rect){
 pickPointer.set(x/rect.width*2-1,1-y/rect.height*2);pickRay.setFromCamera(pickPointer,camera);let point=null,snapped='';
 if($('ruler-snap').checked){let best=13;for(const port of result.ports.values()){if(port.endType==='run'||port.id==='origin')continue;const p=v(port.position).project(camera);if(p.z< -1||p.z>1)continue;const distance=Math.hypot((p.x+1)*rect.width/2-x,(1-p.y)*rect.height/2-y);if(distance<best){best=distance;point=port.position;snapped=port.label;}}}
 if(!point){const hit=pickRay.intersectObject(model,true).find(h=>{for(let o=h.object;o;o=o.parent)if(!o.visible)return false;return h.object.isMesh;});if(hit)point=hit.point.toArray();}
 if(!point){status('Regla: elige un punto sobre el modelo o una conexión.',true);return;}
 const d=ruler.addPoint(point),fmt=n=>n.toLocaleString('es-CL',{maximumFractionDigits:1});$('ruler-result').textContent=d?'Distancia: '+fmt(d.length)+' mm ('+(d.length/1000).toLocaleString('es-CL',{maximumFractionDigits:3})+' m). ΔX '+fmt(d.delta[0])+' · ΔY '+fmt(d.delta[1])+' · ΔZ '+fmt(d.delta[2])+' mm.':'Primer punto marcado'+(snapped?' en '+snapped:' sobre la superficie')+'. Marca el segundo punto.';ruler.resize(camera,renderer);
}

const pickRay=new THREE.Raycaster(),pickPointer=new THREE.Vector2();
let clickStart=null;
let supportDrag=null;
const selectedSupports = new Set();
const supportSelection = new THREE.Group();
scene.add(supportSelection);

function refreshSupportSelection() {
 clear(supportSelection);
 const groups = new Map(externalGroup.children.map(group => [group.userData.externalId, group]));
 for (const id of selectedSupports) if (!groups.has(id)) selectedSupports.delete(id);
 const first = selectedSupports.values().next().value;
 for (const id of selectedSupports) {
  supportSelection.add(new THREE.BoxHelper(groups.get(id), id === first ? 0xffc66d : 0x64dcca));
 }
}

window.addEventListener('keydown', event => {
 if (event.key !== 'Escape' || supportDrag || !selectedSupports.size) return;
 selectedSupports.clear();
 refreshSupportSelection();
});
function pointerRay(e,dx=0,dy=0){
 const r=canvas.getBoundingClientRect();
 pickPointer.set(2*(e.clientX+dx-r.left)/r.width-1,1-2*(e.clientY+dy-r.top)/r.height);
 pickRay.setFromCamera(pickPointer,camera);
}
canvas.addEventListener('pointerdown',e=>{
 if(!e.isPrimary||e.button!==0||marking||weldMode||rulerActive||design.supportsLocked)return;
 pointerRay(e);
 const firstHit = pickRay.intersectObjects([pipeModel, externalGroup, equipmentModel, referenceGroup], true)[0];
 let group = firstHit?.object;
 for (let part = group; part; part = part.parent) if (part === referenceGroup) return;
 while(group&&!group.userData.externalId)group=group.parent;
 const obj=group&&design.externalObjects?.find(o=>o.id===group.userData.externalId);
 if(obj?.kind!=='support')return;
 const first = selectedSupports.values().next().value;
 const grouped = selectedSupports.size > 0 && selectedSupports.has(obj.id);
 const plane = new THREE.Plane().setFromNormalAndCoplanarPoint(camera.getWorldDirection(new THREE.Vector3()), v(obj.position));
 supportDrag = {
  id:e.pointerId, x:e.clientX, y:e.clientY, obj, group, toggle:e.ctrlKey || e.metaKey,
  grouped, leader: !grouped || first === obj.id, plane,
  grabPoint:pickRay.ray.intersectPlane(plane,new THREE.Vector3()),
 };
 canvas.setPointerCapture(e.pointerId);
 e.stopImmediatePropagation();
},true);
canvas.addEventListener('pointermove',e=>{
 const d=supportDrag;
 if(!d||e.pointerId!==d.id)return;
 if(!d.moved && Math.hypot(e.clientX-d.x,e.clientY-d.y)<4)return;
 d.moved=true;
 e.stopImmediatePropagation();
 if (d.toggle || !d.leader) return;
 d.pose=null;
 for(const [dx,dy] of [[0,0],[-7,0],[7,0],[0,-7],[0,7]]){
  pointerRay(e,dx,dy);
  const hit=pickRay.intersectObject(pipeModel,true)[0];
  let g=hit?.object;
  while(g&&!g.userData.id)g=g.parent;
  const pipe=g&&result.nodes.find(n=>n.id===g.userData.id&&n.kind==='pipe');
  if(!pipe)continue;
  try{d.pose=seatedSupport(d.obj,pipe,pipeDistance(pipe,hit.point.toArray()));}catch{continue;}
  d.group.position.set(...d.pose.position);
  d.group.rotation.set(...d.pose.rotation.map(a=>a*Math.PI/180));
  break;
 }
 if(!d.pose){
  pointerRay(e);
  const point = pickRay.ray.intersectPlane(d.plane, new THREE.Vector3());
  if (point && d.grabPoint) d.group.position.copy(v(d.obj.position).add(point.sub(d.grabPoint)));
  d.group.rotation.set(...d.obj.rotation.map(angle => angle * Math.PI / 180));
 }
 if (d.grouped) {
  const displacement = d.group.position.clone().sub(v(d.obj.position));
  for (const group of externalGroup.children) {
   const id = group.userData.externalId;
   if (id === d.obj.id || !selectedSupports.has(id)) continue;
   const support = design.externalObjects.find(object => object.id === id);
   group.position.copy(v(support.position).add(displacement));
  }
  for (const box of supportSelection.children) box.update();
 }
},true);
function finishSupportDrag(e){
 const d=supportDrag;
 if(!d||e.pointerId!==d.id)return;
 supportDrag=null;
 if(canvas.hasPointerCapture(e.pointerId))canvas.releasePointerCapture(e.pointerId);
 e.stopImmediatePropagation();
 if (e.type !== 'pointerup') {
  renderModel();
  return;
 }
 if (d.toggle) {
  if (!d.moved) {
   if (selectedSupports.has(d.obj.id)) selectedSupports.delete(d.obj.id);
   else selectedSupports.add(d.obj.id);
   refreshSupportSelection();
   const first = design.externalObjects.find(object => object.id === selectedSupports.values().next().value);
   status(first ? countLabel(selectedSupports.size,'soporte seleccionado','soportes seleccionados')
    + ' · Arrastra ' + first.tag + ' para mover la selección.' : 'Selección de soportes vacía.');
  }
  return;
 }
 if (d.grouped) {
  if (!d.leader || !d.moved) {
   const first = design.externalObjects.find(object => object.id === selectedSupports.values().next().value);
   status('Arrastra ' + first.tag + ' para mover la selección.');
   return;
  }
  const displacement = d.group.position.clone().sub(v(d.obj.position)).toArray();
  if (displacement.every(distance => Math.abs(distance) < 1e-6)) {
   renderModel();
   return;
  }
  const pipes = result.nodes.filter(node => node.kind === 'pipe');
  const moved = mutate(next => {
   next.externalObjects = next.externalObjects.map(object => {
    if (!selectedSupports.has(object.id)) return object;
    if (object.id === d.obj.id && d.pose) return {...object, ...d.pose};
    return translatedSupport(object, displacement, pipes);
   });
  });
  if (moved) status(countLabel(selectedSupports.size,'soporte movido','soportes movidos') + ' con el mismo desplazamiento.');
  else renderModel();
  return;
 }
 if (d.moved && d.pose) {
  mutate(next=>Object.assign(next.externalObjects.find(o=>o.id===d.obj.id),d.pose));
 } else renderModel();
 selectWorkspaceItem({kind:'supports',id:d.obj.id});
}
for(const event of ['pointerup','pointercancel','lostpointercapture'])canvas.addEventListener(event,finishSupportDrag,true);
canvas.addEventListener('pointerdown',event=>{
 clickStart=event.isPrimary&&event.button===0?{id:event.pointerId,x:event.clientX,y:event.clientY}:null;
});
canvas.addEventListener('pointermove',event=>{
 if(clickStart?.id===event.pointerId&&Math.hypot(event.clientX-clickStart.x,event.clientY-clickStart.y)>4)clickStart=null;
});
canvas.addEventListener('pointercancel',()=>{clickStart=null;});
canvas.addEventListener('pointerup',event=>{
 const start=clickStart;
 clickStart=null;
 if(!start||start.id!==event.pointerId||event.button!==0||Math.hypot(event.clientX-start.x,event.clientY-start.y)>4)return;
 const rect=canvas.getBoundingClientRect();
 if(!rect.width||!rect.height)return;
 const x=event.clientX-rect.left,y=event.clientY-rect.top;
 if(x<0||y<0||x>=rect.width||y>=rect.height)return;
 camera.updateMatrixWorld();
 model.updateMatrixWorld(true);
 portsGroup.updateMatrixWorld(true);
 if(rulerActive){measureAt(x,y,rect);return;}
 if(weldMode){pickPointer.set(x/rect.width*2-1,1-y/rect.height*2);pickRay.setFromCamera(pickPointer,camera);const hits=pickRay.intersectObject(pipeModel,true);let chosen=null;for(const h of hits){let g=h.object;while(g&&!g.userData.id)g=g.parent;const n=result.nodes.find(n=>n.id===g?.userData.id);if(n?.kind==='pipe'){chosen={node:n,point:h.point.toArray()};break;}}if(!chosen){status('Haz clic sobre la superficie de un tramo de tubo.',true);return;}try{if(!updateSelected())return;const output=splitPipe(design,chosen.node.id,pipeDistance(chosen.node,chosen.point),catalog,'c'+uid().slice(0,24));selected=null;setDesign(output.design);selectNode(output.newId);setWeldMode(false);status('Soldadura '+output.weldTag+' creada. Segmentos identificados; conexiones conservadas.');}catch(error){status(error.message,true);}return;}
 if(marking){pickPointer.set(x/rect.width*2-1,1-y/rect.height*2);pickRay.setFromCamera(pickPointer,camera);placeAnnotation(pickRay);return;}
 function hitAt(px,py,includePorts){
  if(px<0||py<0||px>=rect.width||py>=rect.height)return null;
  pickPointer.set(px/rect.width*2-1,1-py/rect.height*2);
  pickRay.setFromCamera(pickPointer,camera);
  const objects=includePorts?[model,portsGroup,referenceGroup]:[model,referenceGroup];
  return pickRay.intersectObjects(objects,true).find(hit=>{
   if(!hit.object.isMesh)return false;
   for(let object=hit.object;object;object=object.parent){if(!object.visible)return false;if(object.userData.externalId&&!Object.hasOwn(object.userData,'referenceTag')&&supportLocked(design,(design.externalObjects||[]).find(x=>x.id===object.userData.externalId)))return false;}
   return true;
  })||null;
 }
 let hit=hitAt(x,y,true);
 // Busca cerca del cursor únicamente si el clic no tocó una superficie.
 for(const radius of [1.5,3]){
  if(hit)break;
  const nearby=[];
  for(let i=0;i<8;i++){
   const angle=i*Math.PI/4;
   const candidate=hitAt(x+Math.cos(angle)*radius,y+Math.sin(angle)*radius,false);
   if(candidate)nearby.push(candidate);
  }
  nearby.sort((a,b)=>a.distance-b.distance);
  hit=nearby[0];
 }
 if(!hit)return;
 for (let object = hit.object; object; object = object.parent) {
  if (Object.hasOwn(object.userData, 'referenceTag')) {
   identifyReference(hit.object.userData.weldComponentId ? object.userData.referenceWeldTag || object.userData.referenceTag : object.userData.referenceTag);
   return;
  }
 }
 if(hit.object.userData.weldComponentId){const id=hit.object.userData.weldComponentId;selectNode(id);$('weld-list').value=id;status('Cordón seleccionado. Puedes eliminarlo desde Soldaduras y división en segmentos.');return;}
 if(hit.object.userData.portId){continueFrom(hit.object.userData.portId);if(activePort===hit.object.userData.portId&&!selected)openRoute(event.clientX+12,event.clientY);return;}
 let part=hit.object;
 while(part&&!part.userData.id&&!part.userData.equipmentId&&!part.userData.repairId&&!part.userData.externalId)part=part.parent;
 if(part?.userData.repairId)selectWorkspaceItem({id:part.userData.repairId,kind:'repairs'});
 else if(part?.userData.id)selectWorkspaceItem({id:part.userData.id,kind:'components'});
 else if(part?.userData.equipmentId)selectWorkspaceItem({id:part.userData.equipmentId,kind:'equipment'});
 else if(part?.userData.externalId){
  const id=part.userData.externalId;
  const object=(design.externalObjects||[]).find(entry=>entry.id===id);
  if(object)selectWorkspaceItem({id,kind:object.kind==='support'?'supports':'external'});
 }
});
async function capture(forPdf = false){
 if(!renderer)throw Error('La captura isométrica requiere WebGL.');
 const insertionWasVisible=insertionMarker.visible;insertionMarker.visible=false;
 const referenceWasVisible = referenceGroup.visible;
 supportSelection.visible = false;
 referenceGroup.visible = false;
 const old={position:camera.position.clone(),target:controls.target.clone(),up:camera.up.clone(),left:camera.left,right:camera.right,top:camera.top,bottom:camera.bottom,zoom:camera.zoom,near:camera.near,far:camera.far,bg:scene.background},size=renderer.getSize(new THREE.Vector2()),pixel=renderer.getPixelRatio(),box=scene.getObjectByName('selection-box');
 const labelSprites=[...labelsGroup.children,...drawingOverlays.children].filter(item=>item.isSprite);
 for(const sprite of labelSprites)sprite.material.color.setHex(sprite.userData.supportLabel?0x000000:0x1b3446);
 const exportWelds=[],exportWeldMaterial=new THREE.MeshBasicMaterial({color:0x111111});
 capturing=true;controls.enabled=false;
 try{
  portsGroup.visible=false;grid.visible=false;axes.visible=false;if(box)box.visible=false;scene.background=new THREE.Color(0xffffff);renderer.setPixelRatio(1);renderer.setSize(3200,1800,false);fit('iso',3200/1800,forPdf);const weldUnits=(camera.top-camera.bottom)/camera.zoom/1800;model.traverseVisible(o=>{if(!o.isMesh||!/(cordón|soldadura)/i.test(o.name))return;const original=o.geometry,p=original.parameters;exportWelds.push({o,geometry:original,material:o.material});o.material=exportWeldMaterial;if(original.type==='TorusGeometry')o.geometry=new THREE.TorusGeometry(p.radius,Math.max(p.tube,Math.min(p.radius*.15,weldUnits*2)),p.radialSegments,p.tubularSegments);else if(original.type==='TubeGeometry')o.geometry=new THREE.TubeGeometry(p.path,p.tubularSegments,Math.max(p.radius,weldUnits*1.5),p.radialSegments,p.closed);});arrangeLabels();ruler.resize(camera,renderer);arrangeAnnotations(annotationsGroup,design,result,camera,renderer,true);renderer.render(scene,camera);const output=document.createElement('canvas');output.width=3200;output.height=1800;const ctx=output.getContext('2d');ctx.drawImage(renderer.domElement,0,0);if(design.northRose?.visible){const rose=document.createElement('canvas');rose.width=rose.height=300;drawNorthRose(rose,camera,design.northRose);ctx.drawImage(rose,2880,1480);}return output.toDataURL('image/png');
 }finally{
  for(const entry of exportWelds){if(entry.o.geometry!==entry.geometry)entry.o.geometry.dispose();entry.o.geometry=entry.geometry;entry.o.material=entry.material;}exportWeldMaterial.dispose();
  for(const sprite of labelSprites)sprite.material.color.setHex(sprite.userData.supportLabel?0xffffff:sprite.userData.selected?0xffc66d:0xedf2f6);
  referenceGroup.visible = referenceWasVisible;
  supportSelection.visible = true;
  insertionMarker.visible=insertionWasVisible;scene.background=old.bg;portsGroup.visible=true;grid.visible=true;axes.visible=true;if(box)box.visible=true;renderer.setPixelRatio(pixel);renderer.setSize(size.x,size.y,false);camera.position.copy(old.position);controls.target.copy(old.target);camera.up.copy(old.up);for(const key of ['left','right','top','bottom','zoom','near','far'])camera[key]=old[key];camera.updateProjectionMatrix();controls.enabled=true;controls.update();capturing=false;arrangeLabels();arrangeAnnotations(annotationsGroup,design,result,camera,renderer);
 }
}
function refreshDetailUI(){const weldId=$('weld-list').value,welds=design.components.filter(c=>c.weldTag);$('weld-list').replaceChildren(...welds.map(c=>new Option(c.weldTag+' · '+(design.components.find(a=>c.parentPort===a.id+':out')?.tag||'entrada')+' / '+c.tag,c.id)));if(welds.some(c=>c.id===weldId))$('weld-list').value=weldId;else if(welds.some(c=>c.id===selected))$('weld-list').value=selected;$('weld-remove').disabled=$('weld-hide').disabled=!welds.length;
 const old=$('repair-host').value;$('repair-host').replaceChildren(...result.nodes.filter(n=>n.kind==='pipe').map(n=>new Option(n.tag+' · '+item(catalog,n.nps).label,n.id)));if(result.nodes.some(n=>n.id===old&&n.kind==='pipe'))$('repair-host').value=old;
 if(!(design.repairs||[]).some(r=>r.id===selectedRepairId))selectedRepairId=null;if(!(design.annotations||[]).some(a=>a.id===selectedAnnotationId))selectedAnnotationId=null;
 $('repair-list').replaceChildren(...(design.repairs||[]).map(r=>new Option(r.tag+' · '+REPAIRS[r.type],r.id)));$('repair-list').value=selectedRepairId||'';
 $('annotation-list').replaceChildren(...(design.annotations||[]).map(a=>new Option(a.number+' · '+a.text.slice(0,55),a.id)));$('annotation-list').value=selectedAnnotationId||'';
 $('repair-delete').disabled=!selectedRepairId;$('annotation-delete').disabled=!selectedAnnotationId;$('repair-add').disabled=!$('repair-host').value;const wrap=$('repair-type').value==='wrap';
 $('repair-coverage').disabled=$('repair-type').value!=='patch';
 $('repair-roll').disabled=wrap;
 $('wrap-reference-fields').hidden=!wrap;
 $('repair-start-label').textContent=wrap?'Distancia desde el extremo elegido (mm)':'Inicio desde entrada (mm)';
}
function repairForm(id){
 const type=$('repair-type').value,hostId=$('repair-host').value;
 const reference=type==='wrap'?$('wrap-reference').value:'start';
 const lengthMM=Number($('repair-length').value),offset=Number($('repair-start').value);
 const host=result.nodes.find(node=>node.id===hostId);
 const startMM=reference==='end'&&host?host.length-offset-lengthMM:offset;
 return {reference,id,hostId:$('repair-host').value,type:$('repair-type').value,tag:$('repair-tag').value.trim()||'REP'+String((design.repairs||[]).length+1).padStart(2,'0'),comment:$('repair-comment').value,startMM,lengthMM,thicknessMM:Number($('repair-thickness').value),coverageDeg:Number($('repair-coverage').value),rollDeg:Number($('repair-roll').value),color:$('repair-color').value};}
function annotationFields(){return {number:$('annotation-number').value,text:$('annotation-text').value,color:$('annotation-color').value,style:$('annotation-style').value,offsetX:Number($('annotation-x').value),offsetY:Number($('annotation-y').value)};}
function placeAnnotation(ray){
 const hits=ray.intersectObjects(model.children,true);if(!hits.length){status('Elige un punto sobre el piping o un equipo.',true);return;}const hit=hits[0];let object=hit.object;while(object&&!object.userData.id&&!object.userData.equipmentId&&!object.userData.componentId)object=object.parent;if(!object)return;
 const equipmentId=object.userData.equipmentId,hostId=equipmentId||object.userData.id||object.userData.componentId,hostType=equipmentId?'equipment':'component',coordinates=equipmentId?equipmentModel.children.find(g=>g.userData.equipmentId===equipmentId).worldToLocal(hit.point.clone()).toArray():componentCoordinates(result.nodes.find(n=>n.id===hostId),hit.point.toArray());
 const id='a'+uid().slice(0,24),annotation={id,hostType,hostId,coordinates,...annotationFields()};selectedAnnotationId=id;
 if(mutate(d=>{d.annotations||=[];d.annotations.push(annotation);})){marking=false;canvas.style.cursor='';$('annotation-place').textContent='Elegir punto para nueva marca';status('Marca '+annotation.number+' agregada. Se guardará con el proyecto.');}
}
function updateRepair(){if(!selectedRepairId)return true;const id=selectedRepairId;return mutate(d=>{const index=(d.repairs||[]).findIndex(r=>r.id===id);if(index>=0)d.repairs[index]=repairForm(id);});}
function updateAnnotation(){if(!selectedAnnotationId)return true;return mutate(d=>{const a=(d.annotations||[]).find(a=>a.id===selectedAnnotationId);if(a)Object.assign(a,annotationFields());});}
$('repair-new').onclick=()=>{selectedRepairId=null;$('wrap-reference').value='start';$('repair-color').value=DEFAULT_REPAIR_COLOR;$('repair-tag').value='REP'+String((design.repairs||[]).length+1).padStart(2,'0');$('repair-comment').value='';const host=result.nodes.find(n=>n.id===$('repair-host').value);$('repair-start').value=0;if(host)$('repair-length').value=Math.min(200,host.length);refreshDetailUI();};
$('repair-add').onclick=()=>{selected=null;selectedEquipmentId=null;const id='r'+uid().slice(0,24);selectedRepairId=id;mutate(d=>{d.repairs||=[];d.repairs.push(repairForm(id));});};
$('repair-list').onchange=()=>{selected=null;selectedEquipmentId=null;selectedRepairId=$('repair-list').value;const r=(design.repairs||[]).find(r=>r.id===selectedRepairId);if(!r)return;for(const [id,key] of [['repair-host','hostId'],['repair-type','type'],['repair-tag','tag'],['repair-start','startMM'],['repair-length','lengthMM'],['repair-thickness','thicknessMM'],['repair-roll','rollDeg'],['repair-coverage','coverageDeg'],['repair-comment','comment']])$(id).value=r[key];$('wrap-reference').value=r.type==='wrap'&&r.reference==='end'?'end':'start';
 if($('wrap-reference').value==='end'){const host=result.nodes.find(node=>node.id===r.hostId);$('repair-start').value=Math.max(0,host.length-r.startMM-r.lengthMM);}
 $('repair-color').value=r.color||DEFAULT_REPAIR_COLOR;refresh();highlight();};
$('repair-delete').onclick=()=>{mutate(d=>{d.repairs=d.repairs.filter(r=>r.id!==selectedRepairId);});};
$('repair-host').onchange=()=>{const n=result.nodes.find(n=>n.id===$('repair-host').value);if(n&&!selectedRepairId){$('repair-start').value=0;$('repair-length').value=Math.min(200,n.length);}updateRepair();};
$('wrap-full').onclick=()=>{const pipe=result.nodes.find(n=>n.id===$('repair-host').value);if(!pipe)return;$('repair-start').value=0;$('repair-length').value=pipe.length;updateRepair();};
$('wrap-reference').onchange=()=>{
 const repair=(design.repairs||[]).find(r=>r.id===selectedRepairId);
 const host=result.nodes.find(n=>n.id===$('repair-host').value);
 if(repair&&host)$('repair-start').value=$('wrap-reference').value==='end'?Math.max(0,host.length-repair.startMM-repair.lengthMM):repair.startMM;
 updateRepair();refreshDetailUI();
};
$('repair-type').addEventListener('change',()=>{
 if($('repair-type').value==='wrap' && $('repair-color').value===DEFAULT_REPAIR_COLOR)$('repair-color').value='#273342';
});
for(const id of ['repair-type','repair-color','repair-tag','repair-start','repair-length','repair-thickness','repair-roll','repair-coverage','repair-comment']){$(id).addEventListener('input',()=>{clearTimeout(detailTimer);detailTimer=setTimeout(updateRepair,160);});$(id).addEventListener('change',()=>{clearTimeout(detailTimer);updateRepair();refreshDetailUI();});}
$('annotation-place').onclick=()=>{setRulerActive(false);setWeldMode(false);if(selectedAnnotationId){const n=Number($('annotation-number').value);if(Number.isFinite(n))$('annotation-number').value=n+1;}selectedAnnotationId=null;marking=!marking;canvas.style.cursor=marking?'crosshair':'';$('annotation-place').textContent=marking?'Cancelar elección de punto':'Elegir punto para nueva marca';refreshDetailUI();status(marking?'Haz clic sobre el punto del dibujo que quieres señalar.':'Marcado cancelado.');};
$('annotation-list').onchange=()=>{selectedAnnotationId=$('annotation-list').value;const a=(design.annotations||[]).find(a=>a.id===selectedAnnotationId);if(!a)return;for(const [id,key] of [['annotation-number','number'],['annotation-text','text'],['annotation-style','style'],['annotation-color','color'],['annotation-x','offsetX'],['annotation-y','offsetY']])$(id).value=a[key];refreshDetailUI();};
$('annotation-delete').onclick=()=>mutate(d=>{d.annotations=d.annotations.filter(a=>a.id!==selectedAnnotationId);});
for(const id of ['annotation-number','annotation-text','annotation-style','annotation-color','annotation-x','annotation-y']){$(id).addEventListener('input',()=>{clearTimeout(detailTimer);detailTimer=setTimeout(updateAnnotation,160);});$(id).addEventListener('change',()=>{clearTimeout(detailTimer);updateAnnotation();});}
function guard(fn){return async(...args)=>{try{await fn(...args);}catch(e){status(e.message,true);}};}
let liveTimer=null,liveUndoTimer=null,liveSelection=null;
function setWeldMode(on){weldMode=on;$('weld-mode').classList.toggle('active',on);$('weld-mode').textContent=on?'Cancelar elección de soldadura':'Elegir punto de soldadura en el dibujo';canvas.style.cursor=on?'crosshair':'';}
function deleteWeld(join){try{if(!updateSelected())return;const output=removeWeld(design,$('weld-list').value,catalog,join);setWeldMode(false);selected=null;setDesign(output.design);selectNode(output.id);status('Cordón '+output.weldTag+' eliminado. '+(join?'Los tramos quedaron unidos.':'Se conservan los segmentos y sus formas.'));}catch(error){status(error.message,true);}}
$('weld-remove').onclick=()=>deleteWeld(true);$('weld-hide').onclick=()=>deleteWeld(false);
$('weld-mode').onclick=()=>{setRulerActive(false);if(!updateSelected())return;marking=false;$('annotation-place').textContent='Elegir punto para nueva marca';setWeldMode(!weldMode);status(weldMode?'Haz clic en el punto del tubo donde irá el cordón de soldadura.':'Selección de soldadura cancelada.');};
function updateSelected(){
 clearTimeout(liveTimer);liveTimer=null;if(!selected)return true;const current=design.components.find(c=>c.id===selected);if(!current)return true;
 const edited=current.profile?{...current,tag:$('tag').value.trim()||current.tag,rollDeg:Number($('roll').value)}:form();if(JSON.stringify(current)===JSON.stringify(edited))return true;
 try{const next=structuredClone(design);next.components[next.components.findIndex(c=>c.id===selected)]=edited;if(current.kind==='valve'&&edited.kind==='valve'&&['flanged','threaded'].includes(current.valveConnection||'flanged')&&['flanged','threaded'].includes(edited.valveConnection)&&(current.valveConnection||'flanged')!==edited.valveConnection)adaptValveEdit(next,selected,catalog);next.components=sortComponents(next,catalog).components;setDesign(next,liveSelection!==selected);liveSelection=selected;clearTimeout(liveUndoTimer);liveUndoTimer=setTimeout(()=>{liveSelection=null;},800);status('Cambios actualizados en '+edited.tag+'.');return true;}catch(error){status(error.message,true);return false;}
}
for(const id of ['elbolet-profile','pad-length','pad-thickness','pad-coverage','pipe-x','pipe-y','pipe-z','pipe-yaw','pipe-pitch','pipe-curve','pipe-curve-roll','inlet-end','valve-connection','tee-entry','tee-run-nps','branch-yaw','branch-pitch','olet-angle','run-pipe','tap-offset','outlet-end','branch-end','tag','nps','rating','out-nps','outlet-rating','length','radius','branch-length','roll','bend','reduction','valve-type','valve-tag-placement']){
 const swDimension=()=>kindValue()==='flangeSW'&&(id==='nps'||id==='rating');
 $(id).addEventListener('input',()=>{clearTimeout(liveTimer);if(selected&&!swDimension())liveTimer=setTimeout(updateSelected,160);});
 $(id).addEventListener('change',()=>{if(id==='valve-type')conditional();if(selected&&!swDimension())updateSelected();});
}
$('add').onclick=guard(()=>{if(selected)return;if(!activePort&&!['weldolet','sockolet','thredolet','latrolet','elbolet','poncho'].includes(kindValue()))throw Error('No hay un extremo libre.');const c=form();c.id='c'+uid().slice(0,24);if(!isOlet(c))c.parentPort=activePort;if(!mutate(d=>d.components.push(c)))return;selected=null;continuationId=c.id;if(isOlet(c))$('kind').value='pipe';activePort=result.freePorts.find(p=>p.id===c.id+':out')?.id||result.freePorts.at(-1)?.id||'';defaults();renderModel();refresh();status(c.kind==='gauge'?'Manómetro conectado al niple NPT macho.':c.outletEnd==='vent45'?'Niple de venteo agregado. La boca a 45° es terminal.':c.kind==='cap'?'Extremo cerrado. Elige otro extremo libre para continuar.':c.kind==='tee'?'Tee agregada. Elige lado A, lado B o derivación entre las bocas libres.':'Elemento conectado. Puedes continuar desde su salida o elegir otro extremo libre.');});
$('apply').onclick=()=>{if(!selected)return;const c=form();if(mutate(d=>{d.components[d.components.findIndex(n=>n.id===selected)]=c;}))selectNode(selected);};
$('delete').onclick=()=>{
 const component=design.components.find(c=>c.id===selected);
 if(!component)return;
 const ids=descendants(design,component.id);
 if(ids.size>1&&!confirm('¿Eliminar '+component.tag+' y sus '+(ids.size-1)+' componentes conectados aguas abajo? Puedes deshacerlo.'))return;
 clearTimeout(liveTimer);
 liveSelection=null;
 if(!mutate(d=>{d.components=d.components.filter(c=>!ids.has(c.id));removeDetails(d,ids);}))return;
 continuationId=null;
 if(result.freePorts.some(p=>p.id===component.parentPort))activePort=component.parentPort;
 defaults();renderModel();refresh();
 status('Se eliminó '+component.tag+(ids.size>1?' y su continuación.':'.')+' Puedes recuperarlo con Deshacer.');
};
$('clear').onclick=()=>{selected=null;clearOtherSelection();workspace.showPane('build');defaults();refresh();highlight();};$('reduction').onchange=()=>{if(kindValue()==='reducer')$('kind').value='reducer-'+$('reduction').value;};$('valve-connection').onchange=conditional;$('outlet-end').onchange=conditional;$('tee-entry').onchange=()=>{conditional();height();};$('olet-angle').onchange=()=>{conditional();height();};$('run-pipe').onchange=()=>{const run=result.nodes.find(n=>n.id===$('run-pipe').value);if(run){$('tap-offset').max=run.length;if(!selected)$('tap-offset').value=run.length/2;}conditional();refreshContinuation();};$('kind').onchange=()=>{if(selected){applyReplacement($('kind').value);return;}if(['reducer-concentric','reducer-eccentric'].includes($('kind').value))$('reduction').value=$('kind').value==='reducer-eccentric'?'eccentric':'concentric';if(['psv','rv'].includes(kindValue())){$('valve-type').value=kindValue();$('kind').value='valve';}if(selected){conditional();updateSelected();}else defaults();};$('nps').onchange=()=>{if(selected&&kindValue()==='flangeSW')return useSWReference();if(selected){conditional();updateSelected();}else defaults();};$('elbolet-profile').onchange=conditional;$('out-nps').onchange=conditional;$('rating').onchange=()=>kindValue()==='flangeSW'?useSWReference():conditional();
$('sw-reset').onclick=useSWReference;
$('sw-shortcut').onclick=()=>{if(!selected){$('kind').value='flangeSW';$('kind').onchange();}};$('valve-type').onchange=conditional;$('port').onchange=()=>continueFrom($('port').value);$('component-list').onchange=()=>selectNode($('component-list').value);
$('equipment').onchange=()=>selectEquipment($('equipment').value);$('equipment-edit').onclick=()=>{if(equipmentTimer){clearTimeout(equipmentTimer);equipmentTimer=null;$('equipment-apply').click();}const id=$('equipment').value;if(!id)return;notify('edit_equipment',{equipmentId:id,eventId:uid()});};
$('equipment-apply').onclick=()=>mutate(d=>{const e=d.equipments.find(e=>e.id===$('equipment').value);e.position=['equipment-x','equipment-y','equipment-z'].map(id=>Number($(id).value));e.rotationDeg=Number($('equipment-rotation').value);});
let equipmentTimer=null;for(const id of ['equipment-x','equipment-y','equipment-z','equipment-rotation'])$(id).addEventListener('input',()=>{clearTimeout(equipmentTimer);equipmentTimer=setTimeout(()=>{equipmentTimer=null;if(['equipment-x','equipment-y','equipment-z','equipment-rotation'].every(k=>$(k).value.trim()!==''))$('equipment-apply').click();},180);});
$('equipment-remove').onclick=()=>mutate(d=>{const id=$('equipment').value;if(d.components.some(c=>c.parentPort.startsWith('eq-'+id+'/')))throw Error('Desacopla o elimina primero las líneas conectadas al equipo.');d.equipments=d.equipments.filter(e=>e.id!==id);removeDetails(d,new Set(),new Set([id]));});
function refreshAttachPorts(){
 const control=$('attach-port'), previous=control.value;
 const section=$('section-components'),build=$('section-construction');
 if(selected&&section.previousElementSibling!==build)build.after(section);
 else if(!selected&&section.previousElementSibling!==$('continuation'))$('continuation').after(section);
 const component=design.components.find(c=>c.id===selected);
 const downstream=component ? descendants(design,component.id) : new Set();
 const targets=component && !isOlet(component) ?
  result.freePorts.filter(port=>!downstream.has(port.id.split(':')[0])) : [];
 control.replaceChildren(new Option('Selecciona un extremo o boquilla',''),
  ...targets.map(port=>new Option(port.label,port.id)));
 control.value=targets.some(port=>port.id===previous)?previous:
  targets.some(port=>port.id===activePort)?activePort:'';
 $('attach').disabled=!control.value;$('attach-nozzle').hidden=!editablePort(control.value);
}
$('attach-port').onchange=()=>{$('attach-nozzle').hidden=!editablePort($('attach-port').value);$('attach').disabled=!$('attach-port').value;};
$('attach').onclick=()=>{
 const target=$('attach-port').value,id=selected;
 if(!id||!target||!updateSelected())return;
 if(mutate(d=>{
  const component=d.components.find(c=>c.id===id);
  const source=result.nodes.find(n=>n.id===id),dest=result.ports.get(target);
  const inlet=source.origin.nps??component.nps;
  if(dest?.nps&&inlet!==dest.nps)throw Error('Entrada '+item(catalog,inlet).label+' y destino '+item(catalog,dest.nps).label+'. Corrige la boquilla si corresponde o agrega una reducción.');
  component.parentPort=target;
  if(component.kind==='pipe'&&(target.startsWith('eq-')||target.startsWith('shape-'))){
   component.pipeYawDeg=0;
   component.pipePitchDeg=0;
  }
  d.components=sortComponents(d,catalog).components;
 })){
  selectNode(id);
  status('Componente y continuación acoplados al punto elegido.');
 }
};

const startCoordinates=['line-start-x','line-start-y','line-start-z'];
for(const row of catalog.items)$('line-start-nps').add(new Option(row.label,row.nps));
function updateFlangeFields(){
 const hosted=Boolean($('line-start-host').value);
 $('line-start-outlet').hidden=!hosted;
 $('line-start-flange').hidden=!hosted||$('line-start-end').value!=='flanged';
 const previous=$('line-start-rating').value;
 const ratings=Object.keys(item(catalog,Number($('line-start-nps').value)).flanges);
 $('line-start-rating').replaceChildren(...ratings.map(rating=>new Option(rating,rating)));
 if(ratings.includes(previous))$('line-start-rating').value=previous;
}
function fillStartForm(){
 const start=design.lineStarts?.find(item=>item.id===$('line-start-list').value);
 $('line-start-host').value=start?.hostId||'';
 $('line-start-host').disabled=Boolean(start);
 $('line-start-name').value=start?.name||'';
 $('line-start-direction').value=start?.direction||'+X';
 startCoordinates.forEach((id,i)=>{$(id).value=start?.position[i]??0;});
 $('line-start-end').value=start&&!start.flange?'plain':'flanged';
 $('line-start-nps').value=start?.flange?.nps??2;
 $('line-start-neck').value=start?.flange?.neckMM??100;
 $('line-start-delete').disabled=!start||design.components.some(c=>c.parentPort===startPortId(start));
 $('line-start-help').textContent=start?.hostId?'Coordenadas locales desde el centro de la base del equipo.':'Coordenadas del modelo. La línea principal permanece en el mismo dibujo.';
 updateFlangeFields();
 $('line-start-rating').value=start?.flange?.rating??'150#';
 $('line-start-error').textContent='';
}
function openLineStarts(hostId){
 if(!updateSelected())return;
 const starts=(design.lineStarts||[]).filter(start=>!hostId||start.hostId===hostId);
 $('line-start-list').replaceChildren(new Option('Nuevo punto',''),
  ...starts.map(start=>new Option(result.ports.get(startPortId(start)).label,start.id)));
 $('line-start-host').replaceChildren(new Option('Libre · línea independiente',''),
  ...(design.externalObjects||[]).filter(object=>CONNECTION_SHAPES.includes(object.kind)).map(object=>new Option(object.tag,object.id)));
 $('line-start-list').onchange=()=>{
  fillStartForm();
  if(hostId&&!$('line-start-list').value){
   $('line-start-host').value=hostId;
   $('line-start-host').onchange();
  }
  if(hostId)$('line-start-host').disabled=true;
 };
 $('line-start-list').onchange();
 $('line-start-dialog').showModal();
}
$('line-starts').onclick=()=>openLineStarts();
$('shape-outlet-add').onclick=()=>openLineStarts(selectedExternalId);
$('line-start-host').onchange=()=>{
 const host=design.externalObjects?.find(object=>object.id===$('line-start-host').value);
 $('line-start-help').textContent=host?'Coordenadas locales desde el centro de la base del equipo.':'Coordenadas del modelo. La línea principal permanece en el mismo dibujo.';
 if(host){
  $('line-start-x').value=host.a/2;
  $('line-start-y').value=0;
  $('line-start-z').value=host.height/2;
  $('line-start-direction').value='+X';
 }
 updateFlangeFields();
};
$('line-start-end').onchange=updateFlangeFields;
$('line-start-nps').onchange=updateFlangeFields;
$('line-start-close').onclick=()=>$('line-start-dialog').close();
$('line-start-save').onclick=()=>{
 try {
  const hostId=$('line-start-host').value;
  const start={
   id:$('line-start-list').value||uid(),
   name:$('line-start-name').value.trim(),
   position:startCoordinates.map(id=>$(id).valueAsNumber),
   direction:$('line-start-direction').value,
   ...(hostId?{hostId}:{}),
  };
  if(hostId&&$('line-start-end').value==='flanged'){
   start.flange={
    nps:Number($('line-start-nps').value),
    rating:$('line-start-rating').value,
    neckMM:$('line-start-neck').valueAsNumber,
   };
   if(!Number.isFinite(start.flange.neckMM)||start.flange.neckMM<0||start.flange.neckMM>100000)
    throw Error('Indica una longitud del cuello entre 0 y 100.000 mm.');
  }
  if(!start.name)throw Error('Escribe un nombre para identificar el punto.');
  if(start.position.some(value=>!Number.isFinite(value)||Math.abs(value)>1e7))throw Error('Completa las coordenadas X, Y y Z en milímetros.');
  if(!mutate(next=>{
   const starts=next.lineStarts ||= [];
   const index=starts.findIndex(item=>item.id===start.id);
   if(index>=0&&design.components.some(c=>c.parentPort===startPortId(start))&&
      (start.flange?.nps!==starts[index].flange?.nps||start.flange?.rating!==starts[index].flange?.rating))
    throw Error('La salida está conectada. Desacopla la línea antes de cambiar el diámetro o la clase.');
   if(index>=0)starts[index]=start;
   else starts.push(start);
  }))throw Error('No se pudo guardar el punto. Revisa los datos y las conexiones existentes.');
  $('line-start-dialog').close();
  const port=startPortId(start);
  if(result.freePorts.some(p=>p.id===port)){selected=null;continueFrom(port);}
  status('Punto «'+start.name+'» guardado en el ensamblaje.');
 } catch(error) {
  $('line-start-error').textContent=error.message;
 }
};
$('line-start-delete').onclick=()=>{
 const id=$('line-start-list').value;
 if(mutate(next=>{next.lineStarts=next.lineStarts.filter(start=>start.id!==id);}))
  $('line-start-dialog').close();
};
$('title').onchange=()=>mutate(d=>{d.title=$('title').value.trim()||'Línea de piping';});$('direction').onchange=()=>mutate(d=>{d.direction=$('direction').value;});
$('undo').onclick=()=>{clearTimeout(liveTimer);liveSelection=null;if(!undo.length)return;redo.push(structuredClone(design));const d=undo.pop();selected=null;clearOtherSelection();setDesign(d,false);defaults();};$('redo').onclick=()=>{clearTimeout(liveTimer);liveSelection=null;if(!redo.length)return;undo.push(structuredClone(design));const d=redo.pop();selected=null;clearOtherSelection();setDesign(d,false);defaults();};
$('line-color-apply').onclick=()=>setLineColor($('line-color').value);
$('line-color-reset').onclick=()=>setLineColor(null);
function flushProject(){
 if(detailTimer){clearTimeout(detailTimer);detailTimer=null;if(updateRepair()===false||updateAnnotation()===false)throw Error('Corrige los datos de la reparación o marca antes de guardar.');}
 if(updateSelected()===false)throw Error('Corrige los valores del componente antes de guardar.');
 if(equipmentTimer){clearTimeout(equipmentTimer);equipmentTimer=null;if($('equipment-apply').onclick()===false)throw Error('Revisa la posición del equipo.');}
 validateDesign(design,catalog);
}
async function refreshProjects(){const projects=await listLocal();$('project-list').replaceChildren(...projects.map(p=>new Option(p.name+' · '+new Date(p.updatedAt).toLocaleString('es-CL'),p.name)));$('project-load-local').disabled=!projects.length;}
function syncCloudButtons(){
 const target=serverArgs.project_target;
 const canOverwrite=serverArgs.project_cloud_ready&&target?.designId===design.id;
 $('project-save-cloud').disabled=!serverArgs.project_cloud_ready||!!pendingCloud;
 $('project-overwrite').hidden=!canOverwrite;
 $('project-overwrite').disabled=!canOverwrite||!!pendingCloud;
 $('project-location').textContent=canOverwrite?'Archivo abierto: '+target.name+'. Puedes actualizarlo o guardar una copia.':'Para actualizar un archivo existente, ábrelo desde Mis diseños.';
}
function openProjectDialog(){
 $('project-name').value=design.title;
 syncCloudButtons();
 $('project-status').textContent='';
 $('project-dialog').showModal();
}
function toggleSupportLock(){mutate(d=>{d.supportsLocked=!d.supportsLocked;});status(design.supportsLocked?'Soportes anclados a sus tramos. Acompañan los cambios del piping conservando su distancia. Los que no tienen tramo asignado permanecen fijos.':'Soportes desbloqueados.');}
$('supports-lock-toggle').onclick=toggleSupportLock;$('supports-lock').onchange=toggleSupportLock;$('external-kind').onchange=refreshExternalUI;
$('external-select').onchange=()=>{
 selectedExternalId=$('external-select').value||null;
 refreshExternalUI();
 renderModel();
};
const standardSupportSize={a:200,b:400,height:100};
const spSupportWidth = 800;
function defaultSupportSize(tag) {
 return supportTagSeries(tag) === 'SP' ? {...standardSupportSize, b:spSupportWidth} : standardSupportSize;
}
$('apply-sp-width').onclick = () => {
 if (design.supportsLocked) return;
 const targets = (design.externalObjects || []).filter(
  object => object.kind === 'support' && supportTagSeries(object.tag) === 'SP' && object.b !== spSupportWidth
 );
 if (!targets.length) return;
 const ids = new Set(targets.map(object => object.id));
 if (mutate(next => {
  for (const object of next.externalObjects) {
   if (ids.has(object.id)) object.b = spSupportWidth;
  }
 })) status('Ancho de 800 mm aplicado a ' + countLabel(targets.length, 'soporte SP', 'soportes SP') + '.');
};
const distributeSupports=document.createElement('button');
distributeSupports.type='button';distributeSupports.dataset.distributeSupports='';
distributeSupports.textContent='Normalizar y distribuir todos los soportes';
$('external-add').after(distributeSupports);
distributeSupports.onclick=guard(()=>{
 if(design.supportsLocked)throw Error('Desbloquea los soportes antes de distribuirlos.');
 const supports=(design.externalObjects||[]).filter(object=>object.kind==='support');
 if(!supports.length)throw Error('Agrega al menos un soporte.');
 const pipes=result.nodes.filter(node=>node.kind==='pipe'&&node.length>0);
 const length=pipes.reduce((total,node)=>total+node.length,0);
 if(!length)throw Error('El diseño necesita al menos un tramo de tubería.');
 const ordered=[...supports].sort((a,b)=>a.tag.localeCompare(b.tag,'es',{numeric:true,sensitivity:'base'}));
 const updated=new Map();
 let index=0,offset=0;
 for(const [i,support] of ordered.entries()){
  const station=length*(i+.5)/ordered.length;
  while(station>offset+pipes[index].length){offset+=pipes[index].length;index++;}
  const object={...support,...defaultSupportSize(support.tag)};
  Object.assign(object,seatedSupport(object,pipes[index],station-offset));
  updated.set(object.id,object);
 }
 if(mutate(next=>{next.externalObjects=next.externalObjects.map(object=>updated.get(object.id)||object);}))
  status(ordered.length+' soportes normalizados y distribuidos por TAG en todo el diseño.');
});
$('support-renumber-list').onchange = () => {
 $('support-renumber-apply').disabled = !$('support-renumber-list').querySelector('input:checked');
};
$('support-renumber-apply').onclick = guard(() => {
 const list = $('support-renumber-list');
 const selectedIds = new Set([...list.querySelectorAll('input:checked')].map(input => input.value));
 const supports = (design.externalObjects || []).filter(object => object.kind === 'support');
 const tags = shiftSupportTags(supports, selectedIds, $('support-renumber-delta').valueAsNumber);
 if (!tags.size) return;
 if (mutate(next => {
  for (const support of next.externalObjects) {
   if (tags.has(support.id)) support.tag = tags.get(support.id);
  }
 })) status('TAG actualizados en ' + countLabel(tags.size, 'soporte', 'soportes') + '.');
});
$('support-color-apply').onclick = () => {
 const series = $('support-color-series').value;
 const color = $('support-bulk-color').value;
 const targets = new Set((design.externalObjects || [])
  .filter(object => object.kind === 'support' && (!series || supportTagSeries(object.tag) === series))
  .filter(object => object.elementColor !== color)
  .map(object => object.id));
 if (!targets.size) return;
 if (mutate(next => {
  for (const object of next.externalObjects) {
   if (targets.has(object.id)) object.elementColor = color;
  }
 })) status('Color aplicado a ' + countLabel(targets.size, 'soporte', 'soportes') + '.');
};
$('valve-color').onchange = () => setElementColor($('valve-color').value);
$('valve-color-reset').onclick = () => setElementColor(null);

$('base-equipment').onclick=()=>{
 workspace.showPane('details');
 $('section-external').open=true;
 $('external-kind').value='box';
 refreshExternalUI();
 $('external-kind').focus();
};
$('external-add').onclick=guard(()=>{
 const kind=$('external-kind').value,support=kind==='support';
 if(support&&design.supportsLocked)throw Error('Desbloquea los soportes antes de agregar uno.');
 const id='ext'+uid();
 const existing = design.externalObjects || [];
 let sequence = existing.length + 1;
 if (support) {
  const numbers = new Set(existing.filter(object => supportTagSeries(object.tag) === 'SP')
   .map(object => Number(object.tag.trim().match(/\d+$/)[0])));
  sequence = 1;
  while (numbers.has(sequence)) sequence++;
 }
 const tag = (support ? 'SP-' : kind==='tank' ? 'EST-' : 'EQ-') + sequence;
 const pipe=result.nodes.find(node=>node.id===selected&&node.kind==='pipe');
 const object={id,kind,tag,
  ...(support?defaultSupportSize(tag):kind==='tank'?{a:6000,b:850,height:5000}:{a:1000,b:800,height:1000}),
  position:[0,support?0:4500,0],rotation:[0,0,0]};
 if(support&&pipe){
  try{Object.assign(object,seatedSupport(object,pipe,pipe.length/2));}
  catch{object.position=[pipe.center[0],pipe.center[1]+object.b,-object.height];}
 }
 const previous=selectedExternalId;
 selectedExternalId=id;
 if(mutate(next=>{(next.externalObjects||=[]).push(object);})){
  fit('current');
  status('Elemento externo agregado. Ajusta su posición o dimensiones en el panel.');
 }else selectedExternalId=previous;
});
$('external-apply').hidden=true;
let supportEditTimer;
const seatFields=['external-pipe','external-fraction','support-reference','support-distance'];
function updateExternalField(field){
 const snap=seatFields.includes(field.id);
 if(field.id==='external-fraction')$('support-reference').value='fraction';
 if(field.id==='support-distance' && $('support-reference').value==='fraction')$('support-reference').value='start';
 if(field.id==='support-reference'){
  const pipe=result.nodes.find(n=>n.id===$('external-pipe').value);
  if(pipe){
   const mm=pipe.length*Number($('external-fraction').value)/100;
   $('support-distance').value=field.value==='end'?pipe.length-mm:mm;
  }
 }
 applyExternal(snap);
}
$('external-fields').addEventListener('input',event=>{
 const field=event.target;
 if(!field.matches('input:not([type=checkbox])'))return;
 clearTimeout(supportEditTimer);
 if(!field.value.trim()||!field.validity.valid)return;
 const id=selectedExternalId;
 supportEditTimer=setTimeout(guard(()=>{
  if(id===selectedExternalId && document.activeElement===field)updateExternalField(field);
 }),300);
});
$('external-fields').addEventListener('change',guard(event=>{
 const field=event.target;
 if(!field.matches('input,select'))return;
 clearTimeout(supportEditTimer);
 if(field.type!=='checkbox' && (!field.value.trim()||!field.validity.valid)){
  externalFormObject=null;refreshExternalUI();status('Valor inválido. Se conserva el valor anterior.',true);return;
 }
 updateExternalField(field);
}));
$('support-comment').addEventListener('change', () => {
 const comment = $('support-comment').value.trim();
 const id = selectedExternalId;
 const support = (design.externalObjects || []).find(object => object.id === id && object.kind === 'support');
 if (!support || (support.comment || '') === comment) return;
 mutate(next => {
  next.externalObjects.find(object => object.id === id).comment = comment;
 });
});
$('external-snap').onclick=guard(()=>applyExternal(true));
$('external-remove').onclick=()=>{
 if(!selectedExternalId)return;
 if(supportLocked(design,(design.externalObjects||[]).find(x=>x.id===selectedExternalId))){status('Desbloquea los soportes antes de eliminarlos.',true);return;}
 const id=selectedExternalId;
 const starts=(design.lineStarts||[]).filter(start=>start.hostId===id);
 if(starts.some(start=>design.components.some(c=>c.parentPort===startPortId(start)))){
  status('Desacopla el piping antes de quitar esta forma.',true);
  return;
 }
 selectedExternalId=null;
 mutate(next=>{
  next.externalObjects=next.externalObjects.filter(object=>object.id!==id);
  if(next.lineStarts)next.lineStarts=next.lineStarts.filter(start=>start.hostId!==id);
 });
};
$('project-save').onclick=openProjectDialog;$('project-open').onclick=openProjectDialog;$('project-close').onclick=()=>$('project-dialog').close();
$('project-save-local').onclick=async()=>{try{flushProject();const name=$('project-name').value.trim();if(!name)throw Error('Escribe un nombre para el proyecto.');if(!mutate(d=>{d.title=name;}))return;$('project-status').textContent='Guardando copia completa…';await saveLocal(name,design);lastBackupAt=new Date().toLocaleString('es-CL');await refreshProjects();$('project-status').textContent='Guardado: '+name+'. Puedes abrirlo desde Mis proyectos en este navegador.';$('backup-info').textContent='Proyecto '+name+' guardado en este navegador el '+new Date().toLocaleString('es-CL')+'. Para otro computador usa R2.';}catch(error){$('project-status').textContent=error.message;}};
$('project-load-local').onclick=async()=>{try{const projects=await listLocal(),project=projects.find(p=>p.name===$('project-list').value);if(!project)return;selected=null;setDesign(structuredClone(project.design),true,true);defaults();refresh();$('project-dialog').close();status('Proyecto abierto: '+project.name);}catch(error){$('project-status').textContent=error.message;}};
function saveCloud(overwrite){
 try{
  if(!serverArgs.project_cloud_ready||pendingCloud)return;
  flushProject();
  const target=serverArgs.project_target;
  if(overwrite&&target?.designId!==design.id)throw Error('Abre el archivo desde Mis diseños antes de sobrescribirlo.');
  const name=overwrite?target.name:$('project-name').value.trim();
  if(!name)throw Error('Escribe un nombre para el proyecto.');
  if(!overwrite&&!mutate(d=>{d.title=name;}))return;
  const eventId=uid();
  pendingCloud={eventId,snapshot:JSON.stringify(design)};
  syncCloudButtons();
  notify('save_project',{eventId,projectName:name,overwrite});
  $('project-status').textContent=overwrite?'Actualizando archivo en R2…':'Guardando copia en R2…';
 }catch(error){$('project-status').textContent=error.message;}
}
$('project-save-cloud').onclick=()=>saveCloud(false);
$('project-overwrite').onclick=()=>saveCloud(true);
$('save').onclick=guard(()=>{if(detailTimer){clearTimeout(detailTimer);detailTimer=null;if(updateRepair()===false||updateAnnotation()===false)throw Error('Corrige los datos de la reparación o marca antes de guardar.');}
 if(updateSelected()===false)throw Error('Corrige los valores del componente antes de guardar el proyecto.');
 if(equipmentTimer){clearTimeout(equipmentTimer);equipmentTimer=null;if(['equipment-x','equipment-y','equipment-z','equipment-rotation'].some(id=>$(id).value.trim()===''))throw Error('Completa la posición del equipo antes de guardar.');if($('equipment-apply').onclick()===false)throw Error('Revisa la posición del equipo antes de guardar.');}
 validateDesign(design,catalog);const now=new Date(),stamp=now.getFullYear()+'-'+String(now.getMonth()+1).padStart(2,'0')+'-'+String(now.getDate()).padStart(2,'0')+'_'+String(now.getHours()).padStart(2,'0')+'-'+String(now.getMinutes()).padStart(2,'0')+'-'+String(now.getSeconds()).padStart(2,'0');
 lastBackupFile=filename()+'_'+stamp+'.json';exportFile(lastBackupFile,JSON.stringify(design,null,2),'application/json');lastBackupAt=now.toLocaleString('es-CL');backupInfo(false);status('Respaldo completo preparado: '+(design.equipments||[]).length+' equipos y '+design.components.length+' componentes. Revisa la descarga del archivo JSON.');
});$('load').onclick=()=>$('file').click();$('file').onchange=guard(async()=>{const f=$('file').files[0];if(!f)return;if(f.size>32e6)throw Error('El JSON supera 32 MB.');setDesign(JSON.parse(await f.text()),true,true);selected=null;defaults();refresh();status('Proyecto abierto: '+(design.equipments||[]).length+' equipos y '+design.components.length+' componentes. Puedes continuar editando.');backupInfo();$('file').value='';});
function attachReference(source, projectKey = null, refreshId = null) {
 validateDesign(source, catalog);
 const {reference: nestedReference, referenceProjectKey: nestedProjectKey, ...snapshot} = source;
 for (const equipment of snapshot.equipments || []) validateAsset(equipment.asset);
 if (!snapshot.components.length && !snapshot.externalObjects?.length && !snapshot.equipments?.length) {
  throw Error('El respaldo no contiene elementos para usar como referencia.');
 }
 if (snapshot.id === design.id && (design.components.length || design.externalObjects?.length || design.equipments?.length)) {
  throw Error('Abre primero el proyecto nuevo y luego carga la línea anterior como referencia.');
 }
 if (refreshId !== null && design.reference?.id !== refreshId) {
  throw Error('La referencia activa cambió. Selecciona la que quieres actualizar.');
 }
 if (mutate(next => {
  next.reference = snapshot;
  if (projectKey) next.referenceProjectKey = projectKey;
  else delete next.referenceProjectKey;
 })) {
  if (refreshId === null) fit('current');
  status(refreshId === null ? 'Referencia cargada: ' + snapshot.title : 'Referencia actualizada: ' + snapshot.title);
 }
}
$('load-reference').onclick = () => $('reference-file').click();
$('reference-file').onchange = guard(async () => {
 const input = $('reference-file');
 const file = input.files[0];
 input.value = '';
 if (!file) return;
 if (file.size > 32e6) throw Error('El JSON supera 32 MB.');
 attachReference(JSON.parse(await file.text()));
});
$('remove-reference').onclick = () => {
 if (mutate(next => {
  delete next.reference;
  delete next.referenceProjectKey;
 })) fit('current');
};
$('example').onclick=guard(async()=>{if((design.components.length||(design.equipments||[]).length||(design.externalObjects||[]).length)&&!confirm('¿Abrir el ejemplo? Podrás recuperar el diseño actual con Deshacer.'))return;selected=null;setDesign(await fetch('./ejemplo.json').then(r=>r.json()));activePort=result.freePorts.at(-1)?.id||'';defaults();refresh();fit('iso');status('Ejemplo cargado. Selecciona un elemento para editarlo o continúa desde un extremo.');});
$('new').onclick=()=>{if((design.components.length||(design.equipments||[]).length)&&!confirm('¿Comenzar una línea nueva? Descarga antes el JSON si deseas conservar la actual.'))return;selected=null;activePort='origin';setDesign(blankDesign('p'+uid()),true,true);defaults();refresh();};
for(const b of document.querySelectorAll('[data-view]'))b.onclick=()=>{scaleSelect.value='';controls.enableZoom=true;fit('current');};
const scaleSelect=document.createElement('select');
scaleSelect.setAttribute('aria-label','Escala del visor 3D');
scaleSelect.title='Escala de referencia en pantalla. Usa la regla gráfica para leer distancias.';
scaleSelect.add(new Option('Escala automática',''));
for(const ratio of [5,10,20,25,50,100,200,250,500,1000,2000,5000])
 scaleSelect.add(new Option('1:'+ratio,String(ratio)));
$('model-angle').after(scaleSelect);
const elementColorControls=document.createElement('span');
elementColorControls.hidden=true;
const elementColorInput=document.createElement('input');
elementColorInput.type='color';
elementColorInput.setAttribute('aria-label','Color del elemento seleccionado');
elementColorInput.title='Color del elemento seleccionado';
elementColorInput.onchange=()=>setElementColor(elementColorInput.value);
const elementColorReset=document.createElement('button');
elementColorReset.type='button';
elementColorReset.textContent='Restaurar color';
elementColorReset.onclick=()=>setElementColor(null);
const elementColorLabel=document.createElement('label');
elementColorLabel.append('Color ',elementColorInput);
elementColorControls.append(elementColorLabel,elementColorReset);
scaleSelect.after(elementColorControls);
const weldedLength=document.createElement('output');
weldedLength.hidden=true;
weldedLength.setAttribute('aria-label','Largo de tubería soldada');
elementColorControls.after(weldedLength);
const scaleBar=document.createElement('div');
scaleBar.setAttribute('aria-label','Regla gráfica');
Object.assign(scaleBar.style,{position:'absolute',left:'14px',bottom:'14px',pointerEvents:'none',color:'#EDF2F6',background:'#202A34',padding:'4px 8px',fontSize:'12px',whiteSpace:'nowrap'});
const scaleLine=document.createElement('div');
Object.assign(scaleLine.style,{border:'1px solid currentColor',borderTop:'none',height:'5px'});
const scaleText=document.createElement('span');
scaleBar.append(scaleLine,scaleText);
wrap.append(scaleBar);
function updateScale(){
 const pixels=wrap.clientHeight;
 if(!pixels)return;
 const ratio=Number(scaleSelect.value);
 const span=camera.top-camera.bottom;
 if(ratio){
  const zoom=span*96/(25.4*ratio*pixels);
  if(camera.zoom!==zoom){camera.zoom=zoom;camera.updateProjectionMatrix();}
 }
 const pxPerMM=pixels*camera.zoom/span;
 const limit=Math.min(130,wrap.clientWidth/4)/pxPerMM;
 if(!(limit>0))return;
 const magnitude=10**Math.floor(Math.log10(limit));
 const distance=(limit>=5*magnitude?5:limit>=2*magnitude?2:1)*magnitude;
 scaleLine.style.width=(distance*pxPerMM)+'px';
 scaleText.textContent=distance>=1000?(distance/1000)+' m':distance.toLocaleString('es-CL',{maximumSignificantDigits:3})+' mm';
}
scaleSelect.onchange=()=>{
 controls.enableZoom=!scaleSelect.value;
 if(!scaleSelect.value)fit('current');
 updateScale();
};
$('model-angle').onchange=()=>fit($('model-angle').value);
for(const id of ['new','example','project-open','load','save','png','pdf']){
 $(id).addEventListener('click',()=>{const menu=$(id).closest('details');if(menu)menu.open=false;});
}
$('labels').onclick=()=>{
 labelsVisible = !labelsVisible;
 labelsGroup.visible = labelsVisible;
 for (const equipment of equipmentModel.children) {
  const plate = equipment.children.find(child => child.name.startsWith('Nameplate · '));
  if (plate) plate.visible = labelsVisible;
 }
 $('labels').textContent = labelsVisible ? 'Ocultar otros TAG' : 'Mostrar otros TAG';
 workspace.draw();
};
$('png').onclick=guard(async()=>{const data=await capture();const a=document.createElement('a');a.href=data;a.download=filename()+'.png';a.click();});
let lastReferenceImport;
let pendingPdfExport = null;
let pdfExportTimer;
function pdfStatus(message, error = false) {
 const feedback = $('pdf-status');
 feedback.textContent = message;
 feedback.hidden = !message;
 feedback.classList.toggle('error', error);
 status(message, error);
}
function finishPdfExport(message, error = false) {
 clearTimeout(pdfExportTimer);
 pendingPdfExport = null;
 $('pdf').disabled = false;
 pdfStatus(message, error);
}
$('pdf').onclick = async () => {
 if (!design.components.length && !(design.equipments || []).length && !(design.externalObjects || []).length) {
  pdfStatus('Agrega un componente, equipo o elemento externo antes de exportar.', true);
  return;
 }
 $('pdf').disabled = true;
 $('pdf-download').hidden = true;
 $('pdf-download').removeAttribute('href');
 pdfStatus('Preparando el PDF…');
 try {
  const image = await capture(true);
  if (!image.startsWith('data:image/png;base64,')) throw Error('No se pudo capturar el isométrico.');
  const eventId = globalThis.crypto?.randomUUID?.() ?? String(Date.now());
  pendingPdfExport = eventId;
  clearTimeout(pdfExportTimer);
  pdfExportTimer = setTimeout(() => {
   $('pdf').disabled = false;
   pdfStatus('El servidor aún no confirma el PDF. Puedes volver a intentarlo.', true);
  }, 45000);
  notify('export_pdf', {eventId, image, pdfLayout: $('pdf-layout').value});
 } catch (error) {
  finishPdfExport(error.message, true);
 }
};
window.addEventListener('message',e=>{if(e.data.type!=='streamlit:render')return;const ownerBefore=serverArgs.owner_exports;serverArgs=e.data.args||{};$('project-save').hidden=!serverArgs.owner_exports;if(ownerBefore!==serverArgs.owner_exports)backupInfo();$('export-menu').hidden=!serverArgs.owner_exports||!renderer;$('project-open').hidden=true;const pdfAck = serverArgs.pdf_ack;
 if (pendingPdfExport && pdfAck?.id === pendingPdfExport) {
  if (pdfAck.ok && pdfAck.url) {
   const link = $('pdf-download');
   link.href = pdfAck.url;
   link.download = pdfAck.filename;
   link.hidden = false;
   finishPdfExport('PDF listo. Si el navegador no inicia la descarga, usa Volver a descargar PDF.');
   link.click();
  } else {
   finishPdfExport(pdfAck.error || 'No se pudo abrir la descarga del PDF.', true);
  }
 }
 const initialize=!loaded||loadToken!==serverArgs.load_token;loadToken=serverArgs.load_token;loaded=true;
 try{if(serverArgs.project_ack&&serverArgs.project_ack.eventId!==lastProjectAck){const ack=serverArgs.project_ack;lastProjectAck=ack.eventId;if(ack.ok&&pendingCloud?.eventId===ack.eventId){const dirty=pendingCloud&&JSON.stringify(design)!==pendingCloud.snapshot;if(!dirty)lastBackupAt=new Date().toLocaleString('es-CL');$('project-status').textContent=(ack.overwrite?'Archivo actualizado en R2: ':'Copia guardada en R2: ')+ack.project.name+(dirty?'. Hay cambios posteriores pendientes.':'.');$('backup-info').textContent=$('project-status').textContent;}else if(!ack.ok)$('project-status').textContent='No se pudo confirmar el guardado: '+ack.error;pendingCloud=null;syncCloudButtons();}if(initialize){selectedExternalId=null;externalFormObject=null;if($('project-dialog').open)$('project-dialog').close();pendingCloud=null;let initial=serverArgs.initial_data||blankDesign();if(!serverArgs.imported&&!serverArgs.owner_exports){try{const saved=JSON.parse(localStorage.getItem(STORAGE));if(saved?.version===1&&(!initial.components.length||saved.updatedAt>initial.updatedAt))initial=saved;}catch{}}
 validateDesign(initial,catalog);for(const e of initial.equipments||[])validateAsset(e.asset);selectedSupports.clear();design=structuredClone(initial);result=compute(design,catalog);followLockedSupports(design,result,result);activePort=result.freePorts.at(-1)?.id||'';selected=null;renderModel();fit('iso');refresh();$('nps').value=2;defaults();notify();status(serverArgs.owner_exports?'Diseño listo. Guarda una copia en R2 o descarga el JSON.':'Diseño listo. Descarga el JSON para conservar una copia.');}
 const incomingReference = serverArgs.reference_import;
 if (incomingReference && incomingReference.token !== lastReferenceImport) {
  lastReferenceImport = incomingReference.token;
  try {
   attachReference(incomingReference.design, incomingReference.projectKey, incomingReference.refreshId);
  } catch (error) {
   status(error.message, true);
  }
  notify('reference_applied', {referenceToken:lastReferenceImport});
 }
 if(serverArgs.equipment_import&&serverArgs.equipment_import_token!==design.equipmentImportToken){const token=serverArgs.equipment_import_token,e=serverArgs.equipment_import;const ok=mutate(d=>{d.equipments ||= [];const i=d.equipments.findIndex(old=>old.id===e.id);if(i>=0){protectConnected(d.equipments[i],e);d.equipments[i]={...d.equipments[i],...e,position:d.equipments[i].position,rotationDeg:d.equipments[i].rotationDeg};}else d.equipments.push(e);d.equipmentImportToken=token;});if(ok){notify('equipment_applied',{equipmentApplied:token});status('Equipo incorporado. Elige una boquilla para continuar el piping.');}else notify('equipment_error',{equipmentApplied:token});}
 else if(serverArgs.equipment_import_token&&serverArgs.equipment_import_token===design.equipmentImportToken)notify('equipment_applied',{equipmentApplied:design.equipmentImportToken});
 }catch(err){status(err.message,true);}
});
function clearOtherSelection(){
 selectedSupports.clear();
 selectedExternalId=null;
 selectedEquipmentId=null;
 selectedRepairId=null;
 selectedAnnotationId=null;
 weldSelection=null;
}
function workspaceState(){
 const node=result.nodes.find(part=>part.id===selected);
 const external=(design.externalObjects||[]).find(object=>object.id===selectedExternalId);
 const equipment=(design.equipments||[]).find(object=>object.id===selectedEquipmentId);
 const repair=(design.repairs||[]).find(object=>object.id===selectedRepairId);
 const annotation=(design.annotations||[]).find(object=>object.id===selectedAnnotationId);
 let selection;
 if(external)selection={id:external.id,tag:external.tag,kind:external.kind==='support'?'supports':'external',position:external.position};
 else if(equipment)selection={id:equipment.id,tag:equipment.tag,kind:'equipment',position:equipment.position};
 else if(repair)selection={id:repair.id,tag:repair.tag,kind:'repairs'};
 else if(annotation)selection={id:annotation.id,tag:annotation.number,kind:'annotations'};
 else if(node)selection=weldSelection===node.id && node.weldTag
  ? {id:node.id,tag:node.weldTag,kind:'welds',position:node.start}
  : {id:node.id,tag:node.tag,kind:'components'};
 return {layout:result,design,node,selection,labels:labelsVisible,referenceLayout};
}
function selectWorkspaceItem({id,kind,tag}){
 if (kind === 'reference') { identifyReference(tag); return; }
 if(kind==='supports'&&design.supportsLocked)return;
 if(kind==='ports'){continueFrom(id);return;}
 if(liveTimer&&!updateSelected())return;
 if(kind==='components'||kind==='welds'){
  selectNode(id);
  if(kind==='welds'){
   weldSelection=id;
   $('weld-list').value=id;
   $('section-welds').open=true;
   workspace.showPane('point');
  }else if(result.nodes.find(node=>node.id===id)?.kind!=='pipe' || !workspace.pointOpen()){
   workspace.showPane('build');
  }
 }else{
  selected=null;
  clearOtherSelection();
  workspace.showPane('details');
  if(kind==='equipment')selectEquipment(id);
  else if(kind==='supports'||kind==='external'){
   selectedExternalId=id;
   $('section-external').open=true;
   renderModel();
  }else if(kind==='repairs'){
   $('section-repairs').open=true;
   $('repair-list').value=id;
   $('repair-list').onchange();
  }else if(kind==='annotations'){
   $('section-annotations').open=true;
   $('annotation-list').value=id;
   $('annotation-list').onchange();
  }
 }
 refresh();
 highlight();
}
function applyPoint(locate){
 if(liveTimer&&!updateSelected())return;
 const {node,kind,offset}=locate(), id='p'+uid();
 const output=insertPoint(design,result,node,kind,offset,catalog,id);
 liveSelection=null;
 if(kind!=='reference')selected=null;
 setDesign(output.design);
 if(kind==='bend'){
  selectNode(output.newId);
  workspace.showPane('build');
  $('section-properties').open=true;
  $('section-pipe-shape-row').open=true;
  $('pipe-yaw').focus();
  status('Punto de quiebre listo. Ajusta el giro o la inclinación del tramo de salida.');
 }else if(kind==='weld'){
  selectWorkspaceItem({id:output.newId,kind:'welds'});
  status('Cordón '+output.weldTag+' insertado. Puedes deshacer el cambio.');
 }else{
  status('Referencia '+output.number+' agregada. Puedes editarla en Marcas y comentarios.');
 }
}
const workspace=setupWorkspace({
 catalog,webgl:Boolean(renderer),state:workspaceState,select:selectWorkspaceItem,insert:applyPoint,
 preview(point,diameter){
  insertionMarker.visible=Boolean(point);
  if(point){
   insertionMarker.position.fromArray(point);
   insertionMarker.scale.setScalar(Math.max(diameter*.18,12));
  }
 },
});
function animate(){
 requestAnimationFrame(animate);
 if(wrap.hidden){$('north-canvas').hidden=true;return;}
 $('north-canvas').hidden=!design.northRose?.visible;
 controls.update();
 updateScale();
 ruler.resize(camera,renderer);
 arrangeLabels();
 arrangeAnnotations(annotationsGroup,design,result,camera,renderer,capturing);
 drawNorthRose($('north-canvas'),camera,design.northRose);
 renderer.render(scene,camera);
}
if(renderer)animate();
renderModel();fit('iso');refresh();$('nps').value=2;defaults();send('streamlit:componentReady',{apiVersion:1});height();
// Inspección de geometría sin datos privados para pruebas y soporte.
window.pipingEditor={getDesign:()=>structuredClone(design),getResult:()=>result,load:d=>setDesign(d),capture,scene,camera,model,renderer};
import {dimensions,ends} from './parts.mjs';
const route=$('route'),rp=$('route-port'),rs=$('route-size'),rr=$('route-rating'),rk=$('route-kind');
const baseChoices={pipe:'Tramo recto',npt:'Niple NPT M/M',mixed:'Niple liso → NPT',back:'Niple NPT → liso',el90:'Codo BW 90° LR',el45:'Codo BW 45° LR',WN:'Brida WN',SW:'Brida SW',blind:'Brida ciega'};
function openRoute(x=innerWidth-350,y=70){
 if(!result.freePorts.length){status('Sin conexiones libres.',true);return;}
 rp.replaceChildren(...result.freePorts.map(p=>new Option(p.label,p.id)));
 rp.value=activePort||result.freePorts[0].id;
 rs.replaceChildren(...catalog.items.map(r=>new Option(r.label,r.nps)));
 rr.replaceChildren(...Array.from($('rating').options,o=>o.cloneNode(true)));
 rs.value=$('nps').value;rr.value=$('rating').value;
 if(!route.open)route.show();routePort();
 route.style.left=Math.max(2,Math.min(x,innerWidth-route.offsetWidth-6))+'px';
 route.style.top=Math.max(2,Math.min(y,innerHeight-route.offsetHeight-80))+'px';
 rk.focus();
}
function routePort(){
 const p=result.ports.get(rp.value);
 $('route-nozzle').hidden=!editablePort(p.id);
 $('route-join').hidden=p.endType!=='flanged';
 rs.disabled=p.nps!=null;if(rs.disabled)rs.value=p.nps;
 rr.disabled=p.endType==='flanged';if(rr.disabled)rr.value=p.rating;
 routeOptions();
}
function routeOptions(){
 const p=result.ports.get(rp.value),n=+rs.value,opts=[],previous=rk.value;
 const addChoice=k=>opts.push(new Option(baseChoices[k]||catalog.profiles[k].label,k));
 const free=p.nps==null;
 if(p.endType==='plain'||p.endType==='socket'||p.endType==='flanged'){addChoice('pipe');addChoice('mixed');}
 if(free||p.threadGender==='female'){addChoice('npt');addChoice('back');}
 if(p.endType==='plain'){addChoice('el90');addChoice('el45');}
 if(['plain','flanged'].includes(p.endType)){addChoice('WN');if(n<=3)addChoice('SW');addChoice('blind');}
 for(const [code,profile] of Object.entries(catalog.profiles)){
  if(n>3&&profile.exit!=='flanged')continue;
  if(code==='BUSH'&&n<=.5)continue;
  try{ends(profile,p);}catch{continue;}
  addChoice(code);
 }
 rk.replaceChildren(...opts);
 if(opts.some(o=>o.value===previous))rk.value=previous;
 $('route-out').replaceChildren(...catalog.items.filter(i=>i.nps<n).reverse().map(i=>new Option(i.label,i.nps)));
 routePreview();
}
function routePart(){
 const code=rk.value,nps=+rs.value,rating=rr.value,f=item(catalog,nps).flanges[rating],p=catalog.profiles[code];
 const kind=p?.kind||({WN:'flange',SW:'flangeSW',blind:'cap',el90:'elbow',el45:'elbow'})[code]||'pipe';
 const c={id:'c'+uid().slice(0,24),kind,tag:nextTag(kind),parentPort:rp.value,nps,rating,outNps:nps,branchNps:nps,lengthMM:100,radiusMM:nps*38.1,branchLengthMM:100,rollDeg:0,bendAngle:90,reduction:'concentric',valveType:'gate',outletEnd:'welded',branchEnd:'welded'};
 if(p)c.profile=code;
 if(p||code==='SW')Object.assign(c,dimensions(code,nps,rating,f));
 if(code==='BUSH')c.outNps=+$('route-out').value;
 if(kind==='pipe'){
  c.lengthMM=code==='pipe'?+$('route-mm').value:100;
  c.inletEnd=['back','npt'].includes(code)?'threaded':'welded';
  c.outletEnd=['mixed','npt'].includes(code)?'threaded':'welded';
  if(code!=='pipe')c.nippleType={npt:'npt',mixed:'sw-npt',back:'npt-sw'}[code];
 }
 if(kind==='elbow'&&!p){c.longRadius=true;c.bendAngle=code==='el45'?45:90;}
 if(['tee','elbow'].includes(kind))c.rollDeg=+$('route-roll').value;
 return c;
}
function routePreview(){
 $('route-error').textContent='';
 $('route-add').disabled=!rk.value;
 if(!rk.value){$('route-note').textContent='Sin pieza rápida compatible. Usa el panel de componentes.';return;}
 const c=routePart(),f=item(catalog,c.nps).flanges[c.rating];
 $('route-mm-box').hidden=rk.value!=='pipe';
 $('route-roll-box').hidden=!['tee','elbow'].includes(c.kind);
 $('route-out-box').hidden=c.profile!=='BUSH';
 $('route-note').textContent=(result.ports.get(rp.value).endType==='flanged'&&c.kind==='pipe'?'Incluye contrabrida WN. ':'')+
 (c.kind==='elbow'?'Centro a extremo '+(c.radiusMM*Math.tan(c.bendAngle*Math.PI/360)).toFixed(1)+' mm':
 c.kind==='tee'?'Centro a extremo '+c.branchLengthMM+' mm':c.kind==='cap'?'Cierre':rk.value==='pipe'?'': 'Largo '+(c.kind==='flange'?f.lengthMM:c.lengthMM)+' mm')+
 (c.profile==='LJ'?' · Brida suelta, sin stub end.':'');
}
function routeAdd(){
 if(!route.open||!rk.value)return;
 try{
  const c=routePart(),next=structuredClone(design);
  next.components.push(c);
  compute(next,catalog);
  const x=route.offsetLeft,y=route.offsetTop;
  setDesign(next);
  selected=null;continuationId=c.id;
  const out=result.freePorts.find(p=>p.id===c.id+':out');
  activePort=out?.id||result.freePorts.at(-1)?.id||'';
  $('kind').value='pipe';defaults();renderModel();refresh();
  status(c.tag+' agregado.'+(out?' Continúa desde su salida.':' Extremo cerrado.'));
  if(out){
   rk.value='pipe';openRoute(x,y);
   if(rk.value==='pipe'){$('route-mm').focus();$('route-mm').select();}
  }
 }catch(e){$('route-error').textContent=e.message;}
}
$('parts-open').onclick=()=>openRoute();
$('quick-route').onclick=()=>{
 const p=result.freePorts.find(p=>p.id===selected+':out')||result.freePorts.find(p=>p.id===activePort)||result.freePorts[0];
 if(!p){status('Sin conexiones libres.',true);return;}
 if(selected)continueFrom(p.id);
 if(!selected)openRoute();
};
$('route-close').onclick=()=>route.close();
rp.onchange=routePort;rs.onchange=routeOptions;rr.onchange=rk.onchange=routePreview;
$('route-add').onclick=routeAdd;
route.onkeydown=e=>{
 e.stopPropagation();
 if(e.key==='Escape')route.close();
 if(e.key==='Enter'&&e.target.tagName!=='BUTTON'){e.preventDefault();if(!e.repeat)routeAdd();}
 if(e.key.toLowerCase()==='r'&&!$('route-roll-box').hidden){e.preventDefault();$('route-roll').value=(+$('route-roll').value+90)%360;}
};
import {planJoin,isEquipmentPort} from './join.mjs';
const joinBox=$('join-box'),jl=$('join-line'),jn=$('join-nozzle'),jm=$('join-mode');
function joinPreview(){
 $('join-edit').disabled=!jn.value;
 $('join-save').disabled=true;
 try{
  if(!jl.value)throw Error('Falta una salida enflanchada libre. Agrega una brida al extremo del tubo.');
  if(!jn.value)throw Error('No hay una boquilla enflanchada libre en este ensamblaje.');
  const plan=planJoin(design,result,jl.value,jn.value,jm.value);
  compute(plan.design,catalog);
  $('join-info').textContent=plan.note;
  $('join-save').disabled=false;
  return plan;
 }catch(err){$('join-info').textContent=err.message;}
}
function openJoin(preferred){
 if(!updateSelected())return;
 const ports=result.freePorts.filter(p=>p.endType==='flanged');
 const label=p=>p.label+' · '+item(catalog,p.nps).label+' · '+p.rating;
 const list=(select,options)=>{
  select.replaceChildren(...options.map(p=>new Option(label(p),p.id)));
  if(options.some(p=>p.id===preferred))select.value=preferred;
  else if(options.length>1)select.add(new Option('Selecciona…','',true,true),0);
 };
 list(jl,ports.filter(p=>!isEquipmentPort(p)&&p.id.endsWith(':out')));
 list(jn,ports.filter(isEquipmentPort));
 jm.value='pipe';
 $('join-existing').hidden=!design.faceJoins?.length;
 $('join-list').replaceChildren(...(design.faceJoins||[]).map((j,i)=>new Option(result.ports.get(j.line).label+' ↔ '+result.ports.get(j.nozzle).label,i)));
 joinPreview();
 joinBox.showModal();
}
$('join-open').onclick=()=>openJoin(selected?selected+':out':activePort);
$('route-join').onclick=()=>{route.close();openJoin(rp.value);};
jl.onchange=jn.onchange=jm.onchange=joinPreview;
$('join-close').onclick=()=>joinBox.close();
$('join-edit').onclick=()=>{joinBox.close();editNozzle(jn.value);};
$('join-save').onclick=guard(()=>{
 const plan=joinPreview();if(!plan)return;
 const note=jl.selectedOptions[0].text+' ↔ '+jn.selectedOptions[0].text;
 clearTimeout(liveTimer);selected=null;clearOtherSelection();
 setDesign(plan.design);joinBox.close();$('kind').value='pipe';defaults();refresh();
 status('Unión realizada: '+note+'. Guarda el proyecto.');
});
$('join-remove').onclick=()=>{
 if(mutate(d=>d.faceJoins.splice(Number($('join-list').value),1))){
  joinBox.close();status('Unión separada. Las piezas conservan su posición.');
 }
};
