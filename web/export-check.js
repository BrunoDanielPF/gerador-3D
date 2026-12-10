const check=(label,state,detail)=>({label,state,detail});
const meters=n=>n.toLocaleString('pt-BR',{maximumFractionDigits:3})+' m';
const valid=box=>box && [box.min,box.max].every(edge=>Array.isArray(edge)&&edge.length===3&&edge.every(Number.isFinite))
  && box.max.every((n,i)=>n>=box.min[i]) && box.max.some((n,i)=>n>box.min[i]);
export function buildExportChecks(meta,model,collision){
  const rows=[], hasModel=valid(model), hasCollision=valid(collision);
  const size=hasModel?Math.max(...model.max.map((n,i)=>n-model.min[i])):null;
  const target=meta.settings?.size_m??meta.size_m;
  const hasTarget=Number.isFinite(target)&&target>0;
  const scaleFits=hasModel&&hasTarget&&Math.abs(size-target)<=Math.max(.01,target*.02);
  rows.push(check('Escala', !hasModel||!hasTarget?'unknown':scaleFits?'ok':'warn',
    hasModel&&hasTarget?'Maior dimensão: '+meters(size)+' (meta: '+meters(target)+').'
      :hasModel?'Maior dimensão: '+meters(size)+'. Meta não registrada.':'Não foi possível medir o GLB.'));
  const onGround=hasModel&&Math.abs(model.min[1])<=Math.max(.005,size*.01);
  rows.push(check('Base no chão',hasModel?(onGround?'ok':'warn'):'unknown',
    hasModel?(onGround?'Base no plano Y = 0, dentro da tolerância.':'A base está a '+meters(model.min[1])+' no eixo Y. Confira na cena.')
      :'Não foi possível conferir a altura da base.'));
  const axis=meta.up_axis;
  rows.push(check('Orientação',axis&&axis!=='Y'?'warn':'manual',
    (axis?'Eixo '+axis+' para cima (exportação). ':'Eixo vertical não registrado. ')+'Confira para onde a frente aponta na prévia.'));
  const hull=meta.collision;
  if(!hull?.file){
    rows.push(check('Colisão','unknown','Nenhuma malha de colisão registrada.'));
  }else if(!hasCollision){
    rows.push(check('Colisão','warn','Não foi possível abrir a malha de colisão.'));
  }else{
    const tolerance=Math.max(.01,(size||0)*.02);
    const encloses=hasModel&&model.min.every((n,i)=>collision.min[i]<=n+tolerance&&collision.max[i]>=model.max[i]-tolerance);
    const count=Number.isInteger(hull.triangles)&&hull.triangles>0?' ('+hull.triangles.toLocaleString('pt-BR')+' triângulos)':'';
    const kind=hull.type==='convex approximation'?'Malha convexa':'Malha separada';
    rows.push(check('Colisão',hasModel&&!encloses?'warn':'manual',
      kind+count+'. '+(hasModel&&!encloses?'Os limites não cobrem o modelo inteiro. ':'')+'Confira o encaixe e configure a forma no Godot.'));
  }
  return rows;
}
const status={ok:'OK',warn:'Atenção',unknown:'Sem verificação',manual:'Revisão manual'};
export function renderExportChecks(root,rows){
  root.replaceChildren(...rows.map(({label,state,detail})=>{
    const item=document.createElement('li');
    item.dataset.state=state;
    const title=document.createElement('strong');title.textContent=label;
    const badge=document.createElement('span');badge.className='export-check-state';badge.textContent=status[state];
    const text=document.createElement('p');text.textContent=detail;
    item.append(title,badge,text);
    return item;
  }));
}
