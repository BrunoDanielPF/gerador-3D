// Fit every box corner, accounting for viewport width as well as height.
export function fitBoxDistance(min,max,aspect,fov=35,padding=1.08){
  if(!Number.isFinite(aspect)||aspect<=0||!Number.isFinite(fov)||fov<=0||fov>=180)throw new Error('Invalid camera framing.');
  const normalize=v=>{const n=Math.hypot(...v);return v.map(x=>x/n);};
  const cross=(a,b)=>[a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]];
  const dot=(a,b)=>a.reduce((sum,v,i)=>sum+v*b[i],0);
  const direction=normalize([.85,.5,.95]);const right=normalize(cross([0,1,0],direction)),up=cross(direction,right);
  const center=min.map((value,i)=>(value+max[i])/2),tanV=Math.tan(fov*Math.PI/360),tanH=tanV*aspect;
  let distance=.01;
  for(const x of [min[0],max[0]])for(const y of [min[1],max[1]])for(const z of [min[2],max[2]]){
    const p=[x,y,z].map((v,i)=>v-center[i]),depth=dot(p,direction);
    distance=Math.max(distance,depth+Math.abs(dot(p,right))*padding/tanH,depth+Math.abs(dot(p,up))*padding/tanV);
  }
  return {direction,distance,center,right,up};
}
