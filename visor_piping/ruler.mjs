import * as THREE from 'three';
export function distance3D(a,b){const delta=b.map((x,i)=>x-a[i]);return {delta,length:Math.hypot(...delta),horizontal:Math.hypot(delta[0],delta[1])};}
export function createRuler(scene){
 const group=new THREE.Group();group.name='Regla de medición';scene.add(group);let points=[],caption=null;
 function clear(){points=[];for(const o of [...group.children]){group.remove(o);o.geometry?.dispose();o.material?.map?.dispose();o.material?.dispose();}caption=null;}
 function addPoint(point){if(points.length===2)clear();points.push([...point]);const m=new THREE.Mesh(new THREE.SphereGeometry(1,16,12),new THREE.MeshBasicMaterial({color:0xd57314,depthTest:false}));m.position.fromArray(point);m.renderOrder=200;group.add(m);
  if(points.length===2){const d=distance3D(...points),line=new THREE.Line(new THREE.BufferGeometry().setFromPoints(points.map(p=>new THREE.Vector3(...p))),new THREE.LineBasicMaterial({color:0xd57314,depthTest:false}));line.renderOrder=199;group.add(line);
   const c=document.createElement('canvas');c.width=640;c.height=90;const ctx=c.getContext('2d');ctx.fillStyle='white';ctx.fillRect(0,0,640,90);ctx.strokeStyle='#d57314';ctx.lineWidth=4;ctx.strokeRect(2,2,636,86);ctx.fillStyle='#713b08';ctx.font='bold 38px sans-serif';ctx.textAlign='center';ctx.fillText(d.length.toLocaleString('es-CL',{maximumFractionDigits:1})+' mm',320,59,610);caption=new THREE.Sprite(new THREE.SpriteMaterial({map:new THREE.CanvasTexture(c),depthTest:false}));caption.position.fromArray(points[0].map((x,i)=>(x+points[1][i])/2));caption.renderOrder=201;group.add(caption);
  }return points.length===2?distance3D(...points):null;
 }
 function resize(camera,renderer){const size=renderer.getSize(new THREE.Vector2()),units=(camera.top-camera.bottom)/camera.zoom/size.y;for(const o of group.children)if(o.isMesh)o.scale.setScalar(units*5);if(caption)caption.scale.set(units*180,units*180*90/640,1);}
 return {clear,addPoint,resize,getPoints:()=>points.map(p=>[...p])};
}
