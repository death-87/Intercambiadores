import {supportDimensions} from './support_dimensions.mjs';
import {hasInletWeld,weldDimensions} from './weld_dimensions.mjs';
import {elbowRadius} from './model.mjs';
import {pipeFrame} from './pipe_path.mjs';
import {annotationPoint} from './details.mjs';

const projections = {elevation: [0, 2], plan: [0, 1], side: [1, 2]};
const axisLabels = {elevation: ['X','Z'], plan: ['X','Y'], side: ['Y','Z']};
const number = new Intl.NumberFormat('es-CL', {maximumFractionDigits: 1});
const colors = {grid:'#d7e5eb', ink:'#203948', pipe:'#617e8e', picked:'#007463', weld:'#934614', support:'#24695c', reference:'#005986', equipment:'#614b89', background:'#edf5f7'};

function pathFor(node) {
  if (node.kind === 'pipe') {
    const steps = node.pipeCurveDeg ? 24 : 1;
    return Array.from({length:steps+1}, (_, index) => pipeFrame(node,node.length*index/steps).point);
  }
  if (node.kind === 'elbow') {
    const radius = elbowRadius(node,node.nps,node.odMM);
    return Array.from({length:25}, (_, index) => {
      const angle = node.bendAngle * Math.PI * index / (180*24);
      return node.start.map((value, axis) => value + radius * (Math.sin(angle)*node.axis[axis] + (1-Math.cos(angle))*node.normal[axis]));
    });
  }
  return [node.start,node.end];
}

export function createPlanView(canvas, select) {
  let hitTargets = [];
  const context = canvas.getContext('2d');
  canvas.addEventListener('click', event => {
    const bounds = canvas.getBoundingClientRect();
    const point = [event.clientX - bounds.left, event.clientY - bounds.top];
    const near = hitTargets
      .map(target => ({target, distance: distanceToPath(point,target.path)}))
      .filter(hit => hit.distance <= 10)
      .sort((a,b) => a.distance - b.distance || Number(a.target.kind === 'reference') - Number(b.target.kind === 'reference') || a.target.path.length - b.target.path.length);
    if (near.length) select(near[0].target);
  });
  return function draw(layout, design, options) {
    const {width, height} = canvas.getBoundingClientRect();
    if (!width || !height || !context) return;
    const ratio = Math.min(window.devicePixelRatio || 1, 2);
    const pixelWidth = Math.round(width*ratio), pixelHeight = Math.round(height*ratio);
    if (canvas.width !== pixelWidth || canvas.height !== pixelHeight) {
      canvas.width = pixelWidth;
      canvas.height = pixelHeight;
    }
    context.setTransform(ratio,0,0,ratio,0,0);
    const [horizontal,vertical] = projections[options.projection];
    const [xLabel,yLabel] = axisLabels[options.projection];
    const tagFor = (element, enabled) => enabled && element.tagPlacement !== 'hidden' ? element.tag : '';
    const paths = layout.nodes.flatMap(node => [
      {id:node.id, kind:'components', tag:tagFor(node, node.kind === 'valve' ? options.valveTags : options.labels), path:pathFor(node)},
      ...(node.branch ? [{id:node.id, kind:'components', path:[node.center,node.branch.position]}] : []),
    ]);
    const markers = [
      ...layout.nodes.filter(node=>hasInletWeld(node)).map(node=>({id:node.id,kind:'welds',tag:node.weldTag,path:[node.start]})),
      ...(design.externalObjects || []).map(object=>({id:object.id,kind:object.kind==='support'?'supports':'external',tag:tagFor(object, object.kind === 'tank' ? options.tankTags : options.supportTags),path:[object.position]})),
      ...(design.equipments || []).map(equipment=>({id:equipment.id,kind:'equipment',tag:equipment.tag,path:[equipment.position]})),
      ...(design.annotations || []).map(annotation=>({id:annotation.id,kind:'annotations',tag:annotation.number,path:[annotationPoint(annotation,layout,design)]})),
      ...(design.repairs || []).map(repair=>{
        const host = layout.nodes.find(node => node.id === repair.hostId);
        return {id:repair.id,kind:'repairs',tag:repair.tag,path:[pipeFrame(host,repair.startMM+repair.lengthMM/2).point]};
      }),
      ...layout.freePorts.filter(port=>port.id!=='origin').map(port=>({id:port.id,kind:'ports',tag:port.label,path:[port.position]})),
    ];
    const referencePaths = (options.referenceLayout?.nodes || []).flatMap(node => [
      {kind:'reference', tag:node.tag, path:pathFor(node)},
      ...(node.branch ? [{kind:'reference', tag:node.tag, path:[node.center,node.branch.position]}] : []),
    ]);
    const referenceMarkers = [
      ...(design.reference?.externalObjects || []),
      ...(design.reference?.equipments || []),
    ].map(object => ({kind:'reference', referenceSupport:object.kind==='support', tag:object.tag, path:[object.position]}));
    const active = item => item.kind===options.selected?.kind && item.id===options.selected?.id;
    const selectedItems = [...paths,...markers].filter(active);
    const extent = (options.detail && selectedItems.length ? selectedItems : [...paths,...markers,...referencePaths,...referenceMarkers]).flatMap(item=>item.path);
    if (!extent.length) extent.push([0,0,0]);
    const valuesX = extent.map(p=>p[horizontal]), valuesY = extent.map(p=>p[vertical]);
    const minX = Math.min(...valuesX), maxX = Math.max(...valuesX);
    const minY = Math.min(...valuesY), maxY = Math.max(...valuesY);
    const range = Math.max(maxX-minX,maxY-minY,500);
    const markerDetail = options.detail && selectedItems.length && selectedItems.every(item=>item.path.length===1);
    const spanX = Math.max(maxX-minX, markerDetail ? 3000 : range*.1);
    const spanY = Math.max(maxY-minY, markerDetail ? 900 : range*.1);
    const scale = Math.min((width-64)/spanX, (height-90)/spanY);
    const midpoint = [(minX+maxX)/2,(minY+maxY)/2];
    const project = point=>[width/2+(point[horizontal]-midpoint[0])*scale, height/2-(point[vertical]-midpoint[1])*scale];
    context.fillStyle=colors.background;
    context.fillRect(0,0,width,height);
    const stroke = (points, color, weight=1) => {
      context.strokeStyle=color;
      context.lineWidth=weight;
      context.beginPath();
      context.moveTo(...points[0]);
      for(const point of points.slice(1)) context.lineTo(...point);
      context.stroke();
    };
    for(let x=.5;x<width;x+=24) stroke([[x,0],[x,height]],colors.grid);
    for(let y=.5;y<height;y+=24) stroke([[0,y],[width,y]],colors.grid);
    hitTargets = [];
    const usedLabels = [];
    const label = (text, x, y, color, priority=false, background=true) => {
      if (!text || x<0 || x>width || y<12 || y>height-12) return;
      context.font='600 12px system-ui,sans-serif';
      const size=context.measureText(text).width;
      const left=Math.max(5,Math.min(width-size-5,x-size/2));
      const box=[left,y-12,left+size,y+3];
      if (!priority && usedLabels.some(other=>box[0]<other[2] && box[2]>other[0] && box[1]<other[3] && box[3]>other[1])) return;
      usedLabels.push(box);
      if (background) {
        context.fillStyle=colors.background;
        context.fillRect(left-2,y-11,size+4,14);
      }
      context.fillStyle=color;
      context.fillText(text,left,y);
    };
    stroke([[20,height-30],[width-20,height-30]],colors.pipe);
    for(let index=0;index<=(width<400?2:4);index++){
      const ticks=width<400?2:4, x=20+(width-40)*index/ticks;
      const coordinate=midpoint[0]+(x-width/2)/scale;
      stroke([[x,height-34],[x,height-26]],colors.pipe);
      label(number.format(coordinate),x,height-13,colors.ink,true);
    }
    label(xLabel+' (mm) · '+yLabel+' vertical',width/2,20,colors.ink,true);
    for (const item of [...referencePaths, ...referenceMarkers]) {
      const path = item.path.map(project);
      stroke(path, '#8ea4ae', 3);
      if (path.length === 1 || path.every(([x,y]) => Math.hypot(x-path[0][0], y-path[0][1]) < .5)) {
        context.fillStyle = '#8ea4ae';
        context.fillRect(path[0][0]-3,path[0][1]-3,6,6);
      }
      if (item.referenceSupport && options.referenceSupportTags) {
        label(item.tag,path[0][0],path[0][1]-10,colors.reference,false,false);
      }
      hitTargets.push({...item,path});
    }
    for(const item of paths){
      const path=item.path.map(project), color=active(item)?colors.picked:colors.pipe;
      stroke(path,color,active(item)?7:4);
      if (path.every(point=>Math.hypot(point[0]-path[0][0],point[1]-path[0][1])<.5)) {
        context.fillStyle=color;
        context.fillRect(path[0][0]-3,path[0][1]-3,6,6);
      }
      hitTargets.push({...item,path});
    }
    for(const item of paths) {
      if (!item.tag) continue;
      const [x,y] = project(item.path[Math.floor((item.path.length-1)/2)]);
      const last = project(item.path.at(-1));
      const center = item.path.length===2 ? [(x+last[0])/2, (y+last[1])/2] : [x,y];
      label(item.tag,center[0],center[1]-16,active(item)?colors.picked:colors.ink);
    }
    for(const item of markers){
      const [x,y]=project(item.path[0]);
      if(x<0||x>width||y<24||y>height-34) continue;
      const color=item.kind==='welds'||item.kind==='repairs'?colors.weld:item.kind==='equipment'?colors.equipment:item.kind==='annotations'?colors.reference:colors.support;
      context.fillStyle=color;
      if(item.kind==='welds') stroke([[x,y-8],[x,y+8]],color,3);
      else if (item.kind==='ports') {
        context.beginPath();
        context.arc(x,y,4,0,2*Math.PI);
        context.fill();
      } else context.fillRect(x-4,y-4,8,8);
      if(active(item)) {
        context.strokeStyle=color;
        context.lineWidth=2;
        context.strokeRect(x-8,y-8,16,16);
      }
      if(item.kind==='supports'||item.kind==='external'||options.labels&&item.kind!=='ports') label(item.tag,x,y+(item.kind==='welds'?-12:item.kind==='supports'?-10:20),item.kind==='supports'?'#000':color,active(item),item.kind!=='supports');
      hitTargets.push({...item,path:[[x,y]]});
    }
    const drawDimension = (dim, offset, color) => {
      const points = dim.points.map(project), middle = project(dim.midpoint);
      stroke(points.map(([x,y]) => [x,y+offset]), color);
      for (const point of [points[0], points.at(-1)]) {
        stroke([point, [point[0], point[1]+offset]], color);
      }
      label(number.format(dim.distance), middle[0], middle[1]+offset+(offset > 0 ? 16 : -5), color, true, false);
    };
    if (options.supportDimensions) {
      for (const dim of supportDimensions(design,layout)) drawDimension(dim, 35, colors.ink);
    }
    if (options.weldDimensions) {
      for (const dim of weldDimensions(layout)) drawDimension(dim, -24, colors.reference);
    }
    if(options.preview){
      const [x,y]=project(options.preview);
      if(x>=0&&x<=width&&y>=24&&y<=height-34){
        context.setLineDash([4,4]);
        stroke([[x,y],[x,height-30]],colors.reference);
        context.setLineDash([]);
        context.fillStyle=colors.reference;
        context.fillRect(x-4,y-4,8,8);
        label('Punto nuevo',x,y+34,colors.reference,true);
      }
    }
  };
}

function distanceToPath(point, path) {
  if (path.length===1) return Math.hypot(point[0]-path[0][0],point[1]-path[0][1]);
  let nearest=Infinity;
  for(let index=1;index<path.length;index++){
    const [x,y]=path[index-1], [nx,ny]=path[index];
    const dx=nx-x,dy=ny-y,px=point[0]-x,py=point[1]-y;
    const fraction=Math.max(0,Math.min(1,(px*dx+py*dy)/(dx*dx+dy*dy || 1)));
    nearest=Math.min(nearest,Math.hypot(px-fraction*dx,py-fraction*dy));
  }
  return nearest;
}
