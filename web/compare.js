const ROLES=[
  ['front','Frente'],['front_left','Frente ¾ esquerda'],['left','Lateral esquerda'],
  ['back_left','Traseira ¾ esquerda'],['back','Traseira'],
  ['back_right','Traseira ¾ direita'],['right','Lateral direita'],['front_right','Frente ¾ direita'],
];
const vector=v=>Array.isArray(v)&&v.length===3&&v.every(Number.isFinite);
const cameraReady=c=>vector(c?.position)&&vector(c?.target)&&c.position.some((n,i)=>n!==c.target[i])
  &&Number.isFinite(c?.fov)&&c.fov>0&&c.fov<180;
export function comparableViews(meta){
  return ROLES.flatMap(([role,label])=>{
    const preview=meta?.comparison_views?.[role];
    // These reviewed cameras are for the comparison, never texture projection.
    if(role.includes('_')&&preview?.file===`references/${role}.png`&&cameraReady(preview.camera))
      return [{role,label,file:preview.file,camera:preview.camera,previewOnly:true}];
    const file=meta?.reference_images?.[role],camera=meta?.reference_cameras?.[role];
    if(!cameraReady(camera)||typeof file!=='string'||!/^reference-[a-z0-9_-]+\.png$/i.test(file))return [];
    return [{role,label,file,camera}];
  });
}
function overlap(variant,role){
  const marks=variant?.adjusted?.[role]?.[3];
  if(!Array.isArray(marks))return null;
  const valid=marks.filter(v=>Number.isFinite(v)&&v>=0&&v<=1);
  return valid.length?Math.min(...valid):null;
}

export function comparableModels(meta){
  const levels=meta?.paint_variant?.levels;
  const files=['model.glb','model-lod1.glb','model-lod2.glb'];
  if(meta?.paint_variant?.method==='aspect'&&Array.isArray(levels)&&levels.length===3&&
    files.every((file,i)=>meta.lods?.[i]?.file===file&&levels[i]?.adjusted)){
    return files.map((file,i)=>({file,label:['Principal','LOD 1','LOD 2'][i],adjusted:levels[i].adjusted}));
  }
  const models=[{file:'model.glb',label:'Modelo atual',note:''}];
  if(meta?.high_mesh==='model-high.glb'){
    models.push({file:meta.high_mesh,label:'Volume original · antes da redução',note:'Geometria reconstruída antes dos refinamentos e da redução. A pintura final não foi aplicada a esta versão. Arquivo mais pesado: o carregamento pode demorar.'});
  }
  const normalBaseline=meta?.lods?.[0]?.diagnostic_models?.['normal-baseline'];
  if(meta?.lods?.[0]?.normal_map&&typeof normalBaseline==='string'&&/^diagnostics\/[a-z0-9_/-]+\.glb$/i.test(normalBaseline)){
    models.push({file:normalBaseline,label:'Sem mapa de relevo · controle',note:'Mesma geometria e pintura, com o mapa de normais desativado. Compare a iluminação dos detalhes; a silhueta permanece igual.'});
  }
  const spare=meta?.structural_experiments?.spare;
  if(spare?.applied_to_final_model===false&&typeof spare.preview==='string'&&/^diagnostics\/[a-z0-9_/-]+\.glb$/i.test(spare.preview)){
    models.push({file:spare.preview,label:'Estepe · protótipo sem pintura',note:'Protótipo separado: junção com a carroceria ainda irregular. As cores sólidas identificam peças; a pintura não foi aplicada.'});
  }
  const paint=meta?.structural_experiments?.spare_paint;
  if(paint?.applied_to_final_model===false){
    for(const [key,label,note] of [
      ['baseline','Estepe · projeção livre','Experimento sobre a geometria v4: permite comparar o vazamento de pintura; não é o modelo final.'],
      ['preview','Estepe · pintura por peça','Mesmo protótipo v4 com a fonte de pintura limitada ao estepe. Laterais sem referência recebem cor estimada. Junção e forma ainda precisam de revisão.'],
    ]){
      const file=paint[key];
      if(typeof file==='string'&&/^diagnostics\/[a-z0-9_/-]+\.glb$/i.test(file))models.push({file,label,note});
    }
  }
  const hat=meta?.structural_experiments?.hat_paint;
  if(meta?.hat_paint?.experimental===true&&hat?.applied_to_final_model===false&&typeof hat.baseline==='string'&&/^diagnostics\/[a-z0-9_/-]+\.glb$/i.test(hat.baseline)){
    models[0]={file:'model.glb',label:'Chapéu · pintura por peça',note:'Experimento com a forma preservada. Confira a pintura junto à aba e ao rosto; ainda não é uma versão aprovada.'};
    models.push({file:hat.baseline,label:'Chapéu · pintura anterior',note:'Controle na mesma geometria, com a projeção global da pintura.'});
  }
  const component=meta?.spare_component_paint;
  if(component?.experimental===true&&component.geometry_changed===false&&typeof component.control==='string'&&/^diagnostics\/[a-z0-9_/-]+\.glb$/i.test(component.control)){
    models[0]={file:'model.glb',label:'Estepe · candidato parcial',note:'Mesma geometria e UVs; fontes segmentadas do estepe. Desenho frontal preservado, cores ocultas estimadas e emendas amplas ainda pendentes.'};
    models.push({file:component.control,label:'Estepe · controle preservado',note:'Pintura original, na mesma malha. Compare as laterais e a junção; o candidato não foi promovido ao padrão.'});
  }
  const body=meta?.body_panel_review;
  if(body?.experimental===true&&body.geometry_changed===false&&typeof body.preview==='string'&&/^diagnostics\/[a-z0-9_/-]+\.glb$/i.test(body.preview)){
    models.push({file:body.preview,label:'Carroceria · pintura protegida (parcial)',note:'Ensaio separado: ajuste local somente na vista validada e proteção de marcas/contornos. Mesma geometria; emendas grandes permanecem. Não substitui o modelo atual.'});
  }
  const head=meta?.head_quality_cycle;
  if(head?.paint_candidate_accepted===true&&head.applied_to_final_model===false&&typeof head.preview==='string'&&/^diagnostics\/[a-z0-9_/-]+\.glb$/i.test(head.preview)){
    models.push({file:head.preview,label:'Cabeça · candidato avaliado (experimental)',note:'Candidato separado que passou nas métricas de aparência. A forma ainda exige revisão; não é aprovação visual completa.'});
  }
  const scale=meta?.shape_scale_review;
  const safeDiagnostic=file=>typeof file==='string'&&/^diagnostics\/[a-z0-9_/-]+\.glb$/i.test(file);
  if(scale?.geometry_preview_accepted===true&&scale.applied_to_final_model===false&&safeDiagnostic(scale.control)&&safeDiagnostic(scale.preview)){
    models.push({file:scale.control,label:'Proporções · controle cinza',note:'Geração neural de controle, antes da redução e sem pintura. Compare com a escala comum usando o mesmo ângulo.'});
    models.push({file:scale.preview,label:'Proporções · escala comum (experimental)',note:'Nova geometria com escala relativa preservada entre vistas. Melhora parcial nas medidas da cabeça; pintura e ângulos não medidos ainda exigem validação. Não substitui o modelo atual.'});
  }
  return models;
}
export class ComparisonView{
  constructor({toggle,root,angles,models,image,imageError,viewport,status,close,floor},createViewer){
    Object.assign(this,{toggle,root,angles,models,image,imageError,viewport,status,close,floor,createViewer});
    this.loadVersion=0;
    toggle.onclick=()=>this.root.hidden?this.open():this.hide();
    close.onclick=()=>this.hide(true);
  }
  setJob(base,meta){
    this.hide();
    this.base=base;this.views=comparableViews(meta);this.variants=comparableModels(meta);this.variant=this.variants[0];
    this.toggle.hidden=!this.views.length;
  }
  open(){
    if(!this.views?.length||!this.root.hidden)return;
    this.root.hidden=false;
    this.toggle.setAttribute('aria-expanded','true');
    let initial=this.views.find(view=>view.role==='left')||this.views[0];
    let lowest=.65;
    for(const variant of this.variants){
      for(const view of this.views){
        const score=overlap(variant,view.role);
        if(score!==null&&score<lowest){initial=view;lowest=score;this.variant=variant;}
      }
    }
    this.buttons=this.views.map(view=>{
      const button=document.createElement('button');
      button.type='button';button.className='text-button';button.textContent=view.label;
      button.onclick=()=>this.select(view);
      return {button,view};
    });
    this.angles.replaceChildren(...this.buttons.map(({button})=>button));
    if(this.models){
      this.models.hidden=this.variants.length<2;
      this.modelButtons=this.variants.map(variant=>{
        const button=document.createElement('button');button.type='button';button.className='text-button';button.textContent=variant.label;
        button.onclick=()=>this.selectModel(variant);return {button,variant};
      });
      this.models.replaceChildren(...this.modelButtons.map(({button})=>button));
    }
    try{this.viewer=this.createViewer(this.viewport);}
    catch{this.viewer=null;}
    this.select(initial);
    this.buttons.find(({view})=>view===initial)?.button.focus({preventScroll:true});
    this.root.scrollIntoView({block:'nearest'});
    this.selectModel(this.variant);
  }
  selectModel(variant){
    this.variant=variant;
    for(const {button,view} of this.buttons){
      const score=overlap(variant,view.role);
      button.textContent=view.label+(score!==null&&score<.65?' · revisar':'');
    }
    for(const row of this.modelButtons||[])row.button.setAttribute('aria-pressed',String(row.variant===variant));
    const viewer=this.viewer,version=++this.loadVersion;
    if(viewer){
      this.status.textContent='Carregando o modelo…';
      viewer.load(this.base+'/'+variant.file).then(()=>{
        if(this.viewer!==viewer||this.loadVersion!==version)return;
        this.applyCamera();
        this.updateStatus();
      }).catch(()=>{
        if(this.viewer!==viewer||this.loadVersion!==version)return;
        this.status.textContent='Não foi possível abrir o modelo 3D.';
      });
    }else{this.status.textContent='Prévia 3D indisponível.';}
  }
  select(view){
    this.view=view;
    this.image.alt='Referência: '+view.label.toLowerCase();
    this.image.hidden=false;
    this.imageError.hidden=true;
    this.image.onerror=()=>{
      this.image.hidden=true;this.imageError.hidden=false;
    };
    this.image.src=this.base+'/'+view.file;
    for(const row of this.buttons)row.button.setAttribute('aria-pressed',String(row.view===view));
    if(this.viewer?.object){
      this.applyCamera();
      this.updateStatus();
    }
  }
  applyCamera(){
    this.viewer.referenceView(this.view.camera);
    const y=this.viewer.originHeight();
    this.floor.classList.toggle('has-guide',Number.isFinite(y)&&y>0&&y<100);
    if(Number.isFinite(y))this.floor.style.setProperty('--floor-guide',y+'%');
  }
  updateStatus(){
    if(this.variant?.adjusted){
      const score=overlap(this.variant,this.view.role);
      const message=score===null?'Sem marca pequena mensurável neste ângulo.':
        'Menor sobreposição de marca nesta vista: '+(score*100).toLocaleString('pt-BR',{maximumFractionDigits:1})+'%.'+(score<.65?' Confira a posição e o contorno.':'');
      this.status.textContent=message+' A câmera da prévia aproxima a projeção paralela usada na medição.';
      return;
    }
    const framing=this.view.camera.projection_enabled===false?
      'Enquadramento aproximado: esta vista não alinhou bem com a malha.':'Linha pontilhada: altura do chão na prévia 3D.';
    const preview=this.view.previewOnly?'Câmera ajustada para a comparação. A malha e a textura não mudaram.':'';
    this.status.textContent=[this.variant?.note,preview,framing].filter(Boolean).join(' ');
  }
  hide(restoreFocus=false){
    this.loadVersion++;
    this.root.hidden=true;
    this.toggle.setAttribute('aria-expanded','false');
    this.viewer?.dispose();this.viewer=null;this.view=null;
    this.floor.classList.remove('has-guide');this.status.textContent='';
    if(restoreFocus&&!this.toggle.hidden)this.toggle.focus();
  }
}
