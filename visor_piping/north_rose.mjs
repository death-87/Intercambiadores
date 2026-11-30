export function drawNorthRose(canvas,camera,settings={}){
 const c=canvas.getContext('2d'),size=canvas.width;c.clearRect(0,0,size,size);if(!settings.visible)return;
 const x=size/2,y=size/2,r=size*.32;c.fillStyle='rgba(255,255,255,.95)';c.beginPath();c.arc(x,y,r*1.4,0,Math.PI*2);c.fill();c.strokeStyle='#244255';c.lineWidth=2;c.beginPath();c.arc(x,y,r,0,Math.PI*2);c.stroke();
 const a=(settings.angleDeg||0)*Math.PI/180,dirs=[['N',[Math.sin(a),Math.cos(a),0]],['S',[-Math.sin(a),-Math.cos(a),0]],['E',[Math.cos(a),-Math.sin(a),0]],['O',[-Math.cos(a),Math.sin(a),0]]],m=camera.matrixWorld.elements;
 for(const [label,v] of dirs){const dx=v[0]*m[0]+v[1]*m[1],dy=-(v[0]*m[4]+v[1]*m[5]),length=Math.hypot(dx,dy)||1,ux=dx/length,uy=dy/length;c.strokeStyle=label==='N'?'#b54430':'#244255';c.fillStyle=c.strokeStyle;c.beginPath();c.moveTo(x,y);c.lineTo(x+ux*r*.88,y+uy*r*.88);c.stroke();c.beginPath();c.moveTo(x+ux*r*.9,y+uy*r*.9);c.lineTo(x+ux*r*.65-uy*6,y+uy*r*.65+ux*6);c.lineTo(x+ux*r*.65+uy*6,y+uy*r*.65-ux*6);c.closePath();c.fill();c.font='bold '+Math.round(size*.085)+'px sans-serif';c.textAlign='center';c.textBaseline='middle';c.fillText(label,x+ux*r*1.2,y+uy*r*1.2);}
}
