import {pipeFrame} from './pipe_path.mjs';
export function supportDimensions(design,result){
 const groups=new Map(),nodes=new Map(result.nodes.map(n=>[n.id,n]));
 for(const s of design.externalObjects||[]){const n=nodes.get(s.seatPipe);if(s.kind!=='support'||n?.kind!=='pipe'||!Number.isFinite(s.seatMM)||s.seatMM<0||s.seatMM>n.length)continue;if(!groups.has(n.id))groups.set(n.id,[]);groups.get(n.id).push(s);}
 const rows=[];for(const [id,supports] of groups){const n=nodes.get(id);supports.sort((a,b)=>a.seatMM-b.seatMM||a.id.localeCompare(b.id));for(let i=1;i<supports.length;i++){const a=supports[i-1],b=supports[i];rows.push({pipe:n,from:a,to:b,distance:b.seatMM-a.seatMM,points:Array.from({length:25},(_,j)=>pipeFrame(n,a.seatMM+(b.seatMM-a.seatMM)*j/24).point)});}}return rows;
}
