import {item, TYPES} from './model.mjs';
import {pipeFrame} from './pipe_path.mjs';
import {createPlanView} from './plan_view.mjs';
import {insertionDistance, pointReferences} from './point_edit.mjs';

const el = id => document.getElementById(id);
const fmt = new Intl.NumberFormat('es-CL', {maximumFractionDigits:2});
const mm = value => fmt.format(value) + ' mm';

export function setupWorkspace({catalog, webgl, state, select, insert, preview: showPreview}) {
  let pane = 'build', mode = webgl ? '3d' : '2d', detail = false;
  let lastPipe = null, preview = null;
  const drawPlan = createPlanView(el('plan-canvas'), select);

  function draw() {
    if (mode !== '2d') return;
    const {layout,design,selection,labels,referenceLayout} = state();
    drawPlan(layout,design,{detail,labels,referenceLayout,referenceSupportTags:el('reference-support-tags').checked,supportTags:el('support-tags').checked,tankTags:el('tank-tags').checked,valveTags:el('valve-tags').checked,supportDimensions:el('support-dimensions').checked,weldDimensions:el('weld-dimensions').checked,projection:el('plan-angle').value,preview,selected:selection});
  }

  function showPane(name) {
    pane = name;
    for(const section of document.querySelectorAll('[data-pane]')) section.hidden = section.dataset.pane !== pane;
    for(const button of document.querySelectorAll('[data-inspector]')) {
      button.setAttribute('aria-pressed', String(button.dataset.inspector === pane));
    }
    refreshPoint();
  }

  function showMode(name) {
    mode = name;
    const plan = mode === '2d';
    for(const [id,hidden] of [['viewport',plan],['model-views',plan],['plan-viewport',!plan],['plan-views',!plan]]) el(id).hidden = hidden;
    el('view-2d').setAttribute('aria-pressed',String(plan));
    el('view-3d').setAttribute('aria-pressed',String(!plan));
    el('view-help').textContent = plan
      ? 'Esquema ortográfico · Selecciona un TAG en el plano o en el ensamblaje'
      : 'Arrastra para girar · Rueda para acercar · Ctrl+clic para seleccionar varios soportes';
    el('weld-mode').disabled = plan;
    el('annotation-place').disabled = plan;
    el('weld-mode').title = plan ? 'Usa la inserción por distancia en el plano 2D.' : '';
    el('annotation-place').title = plan ? 'Usa Insertar punto para agregar una referencia en el plano 2D.' : '';
    requestAnimationFrame(draw);
  }

  function entries() {
    const {layout,design} = state();
    switch(el('explorer-kind').value){
      case 'components':
        return layout.nodes.map(node=>({id:node.id,kind:'components',tag:node.tag,
          subtitle:node.kind==='pipe' ? item(catalog,node.nps).label+' · '+mm(node.length) : (node.nippleType ? 'Niple ' + node.nippleType.toUpperCase() : TYPES[node.kind])}));
      case 'supports':
        return (design.externalObjects||[]).filter(object=>object.kind==='support')
          .sort((a,b)=>a.tag.localeCompare(b.tag,'es',{numeric:true}))
          .map(object=>({id:object.id,kind:'supports',tag:object.tag,subtitle:'Altura '+mm(object.height)}));
      case 'welds':
        return layout.nodes.filter(node=>node.weldTag).map(node=>({id:node.id,kind:'welds',tag:node.weldTag,subtitle:node.tag}));
      case 'equipment':
        return (design.equipments||[]).map(equipment=>({id:equipment.id,kind:'equipment',tag:equipment.tag,subtitle:equipment.ports.length+' boquillas'}));
      case 'details':
        return [
          ...(design.repairs||[]).map(repair=>({id:repair.id,kind:'repairs',tag:repair.tag,subtitle:'Reparación'})),
          ...(design.annotations||[]).map(annotation=>({id:annotation.id,kind:'annotations',tag:annotation.number,subtitle:annotation.text})),
        ];
      default:
        return (design.externalObjects||[]).filter(object=>object.kind!=='support')
          .map(object=>({id:object.id,kind:'external',tag:object.tag,subtitle:'Estanque'}));
    }
  }

  function refreshExplorer() {
    const {selection} = state();
    const list = el('explorer-items'), previous = document.activeElement;
    const query = el('explorer-search').value.trim().toLowerCase();
    const filtered = entries().filter(entry=>entry.tag.toLowerCase().includes(query));
    list.replaceChildren();
    if(!filtered.length){
      const empty = document.createElement('p');
      empty.textContent = query ? 'Sin coincidencias.' : 'Aún no hay elementos de este tipo.';
      list.append(empty);
      return;
    }
    for(const entry of filtered){
      const button = document.createElement('button');
      const title = document.createElement('strong'), subtitle = document.createElement('span');
      button.type = 'button';
      button.dataset.itemId = entry.id;
      button.setAttribute('aria-pressed',String(selection?.id === entry.id && selection.kind === entry.kind));
      title.textContent = entry.tag;
      subtitle.textContent = entry.subtitle;
      button.append(title,subtitle);
      button.addEventListener('click',()=>select(entry));
      list.append(button);
      if(previous?.dataset.itemId === entry.id) button.focus({preventScroll:true});
    }
  }

  function refreshPoint() {
    const {node,layout,design} = state();
    const pipe = node?.kind==='pipe' ? node : null;
    el('insert-point').hidden = !pipe;
    el('insert-empty').hidden = Boolean(pipe);
    const origin = el('insert-origin');
    if(!pipe){
      preview = null;
      showPreview(null);
      lastPipe = null;
      draw();
      return;
    }
    const current = lastPipe === pipe.id ? origin.value : 'start';
    origin.replaceChildren(...pointReferences(pipe,layout,design).map(ref=>new Option(ref.label,ref.id)));
    origin.value = [...origin.options].some(option=>option.value===current) ? current : 'start';
    if(lastPipe !== pipe.id) el('insert-distance').value = Number((pipe.length/2).toFixed(2));
    lastPipe = pipe.id;
    renderPoint();
  }

  function locatePoint() {
    const {node,layout,design} = state();
    if(!node) throw Error('Selecciona un tramo de tubo.');
    const reference = pointReferences(node,layout,design).find(ref=>ref.id===el('insert-origin').value);
    const kind = el('insert-kind').value;
    const offset = insertionDistance(node,kind,reference,el('insert-distance').valueAsNumber);
    return {node,kind,offset};
  }

  function renderPoint() {
    const output = el('insert-preview');
    const action = el('insert-apply');
    preview = null;
    output.classList.remove('error');
    try{
      const {node,kind,offset} = locatePoint();
      const location = mm(offset)+' desde el inicio de '+node.tag+'. ';
      output.textContent = location+(kind==='reference' ? 'Se agrega una marca al plano.'
        : mm(offset)+' + '+mm(node.length-offset)+'. '+(kind==='weld' ? 'Se agrega un cordón.' : 'La salida queda lista para editar su dirección.'));
      action.disabled = false;
      if (pane==='point') preview = pipeFrame(node,offset).point;
    }catch(error){
      output.textContent = error.message;
      output.classList.add('error');
      action.disabled = true;
    }
    showPreview(preview,state().node?.odMM);
    draw();
  }

  function refresh() {
    const {selection,node,layout} = state();
    el('inspector-title').textContent = selection?.tag || 'Nuevo componente';
    const coordinates = selection?.position;
    el('inspector-detail').textContent = coordinates ? coordinates.map((value,index)=>['X','Y','Z'][index]+' '+mm(value)).join(' · ')
      : node ? item(catalog,node.nps).label+' · '+(node.kind==='pipe'?mm(node.length):TYPES[node.kind])
      : layout.freePorts.length ? 'Elige un extremo de conexión.' : 'Selecciona un elemento del ensamblaje.';
    refreshExplorer();
    refreshPoint();
  }

  el('explorer-search').addEventListener('input',refreshExplorer);
  el('explorer-kind').addEventListener('change',()=>{el('explorer-search').value='';refreshExplorer();});
  el('view-3d').disabled = !webgl;
  el('viewer-notice').hidden = webgl;
  el('view-3d').onclick = ()=>showMode('3d');
  el('view-2d').onclick = ()=>showMode('2d');
  el('plan-angle').onchange = draw;
  for(const [id,value] of [['plan-fit',false],['plan-detail',true]]) el(id).onclick = ()=>{
    detail = value;
    el('plan-fit').setAttribute('aria-pressed',String(!value));
    el('plan-detail').setAttribute('aria-pressed',String(value));
    draw();
  };
  for(const button of document.querySelectorAll('[data-inspector]')) button.onclick = ()=>showPane(button.dataset.inspector);
  for(const id of ['insert-kind','insert-origin','insert-distance']) el(id).addEventListener('input',renderPoint);
  el('insert-point').addEventListener('submit',event=>{
    event.preventDefault();
    try{
      insert(locatePoint);
    }catch(error){
      const output=el('insert-preview');
      output.classList.add('error');
      output.textContent=error.message;
    }
  });
  new ResizeObserver(draw).observe(el('plan-viewport'));
  showMode(mode);
  return {refresh,draw,showPane,pointOpen:()=>pane==='point'};
}
