/** Progress is derived from the job and the worker's actual milestones. */
const LABELS={waiting:'Aguardando',active:'Em execução',done:'Concluída',reused:'Reutilizada',failed:'Falhou',cancelled:'Cancelada',untracked:'Sem registro',cancelling:'Cancelando'};
const JOB_LABELS={queued:'Na fila',running:'Em execução',completed:'Concluído',failed:'Falhou',cancelled:'Cancelado'};
const SYMBOLS={active:'▶',done:'✓',reused:'↺',failed:'!',cancelled:'×',untracked:'–',cancelling:'…'};
const formatSeconds=value=>typeof value==='number'&&Number.isFinite(value)?value.toLocaleString('pt-BR',{maximumFractionDigits:1})+' s':null;
export function pipelineSteps(job){
  const data=job.process;
  const stages=data?.stages?.length?data.stages:[{id:'job',label:'Processamento'}];
  const events=data?.events||[];
  const actualCurrent=stages.findIndex(s=>s.id===data?.stage);
  const current=data?.stages?.length?actualCurrent:0;
  const seen=new Set(events.map(e=>e.stage));
  return stages.map((stage,index)=>{
    let state='waiting';
    if(job.status==='completed'){
      state=!data?.stages?.length||seen.has(stage.id)||index===current?'done':'untracked';
      const recorded=events.filter(e=>e.stage===stage.id);
      if(recorded.length&&recorded.every(e=>e.origin==='reused'))state='reused';
    }else if(job.status!=='queued'){
      if(index===current)state=job.status==='running'?(job.cancel_requested?'cancelling':'active'):job.status==='failed'?'failed':job.status==='cancelled'?'cancelled':'waiting';
      else if(seen.has(stage.id))state='done';
      else if(index<current)state='untracked';
    }
    return {...stage,state};
  });
}
const PREVIEW_STAGES = [
  [/^(references\/prepared-sheet\.png|reference\.png)$/, ['references']],
  [/^process\/contours-colors\.png$/, ['contours']],
  [/^process\/volume(?:-depth\.png|\.glb)$/, ['geometry']],
  [/^diagnostics\/(anchors\/|head-reference-)/, ['alignment']],
  [/^diagnostics\/(parts\/|regions\/|spare-depth\/)/, ['parts']],
  [/^model\.glb$/, ['texture','export']],
];
export function artifactsForStage(process, stageId){
  const artifacts=new Map();
  for(const a of process?.artifacts||[]){
    const stages=a.stage?[a.stage]:PREVIEW_STAGES.find(([pattern])=>pattern.test(a.file))?.[1]||[];
    if(stages.includes(stageId))artifacts.set(a.file,a);
  }
  return [...artifacts.values()];
}
export function isStageInspectable(process, stageId){
  return artifactsForStage(process,stageId).length>0 || (process?.events||[]).some(event=>event.stage===stageId);
}
const element=(tag,css,text)=>{
  const node=document.createElement(tag);
  if(css)node.className=css;
  if(text!==undefined)node.textContent=text;
  return node;
};

export class ProcessView {
  constructor(root,openModel,overview){this.root=root;this.openModel=openModel;this.overview=overview;this.job=null;this.selected=null;this.manual=false;this.lastModel=null;}
  get hasPinnedModel(){return !!this.pinnedModel;}
  pickStage(job,stage){
    this.stage=stage.id;
    this.stageImage=null;
    this.update(job);
    const model=artifactsForStage(job.process,stage.id).find(a=>a.kind==='model');
    if(model)this.pickModel(job,model);
  }
  pickModel(job,artifact,scroll=false){
    this.pinnedModel=artifact.file;
    this.openModel('/models/'+job.id+'/'+artifact.file,artifact);
    if(scroll)document.getElementById('viewport')?.scrollIntoView({block:'nearest'});
  }
  renderStage(job,steps){
    const stage=steps.find(s=>s.id===this.stage);
    if(!stage)return null;
    const panel=element('section','pipeline-detail');
    panel.id='pipeline-detail';panel.setAttribute('aria-label','Detalhes de '+stage.label);
    const header=element('div','pipeline-detail-header');
    const close=element('button','text-button','Fechar etapa');
    close.type='button';close.dataset.preview='reset';
    close.onclick=()=>{
      const hadPinnedModel=this.hasPinnedModel;
      this.stage=null;this.stageImage=null;this.pinnedModel=null;this.update(job);
      if(hadPinnedModel){
        const latest=(job.process?.artifacts||[]).filter(a=>a.kind==='model').at(-1);
        if(latest){this.lastModel=latest.file;this.openModel('/models/'+job.id+'/'+latest.file,latest);}
      }
      const button=this.overview.querySelector('[data-step="'+stage.id+'"]');
      button?.focus({preventScroll:true});
    };
    header.append(element('h4',null,stage.label),close);panel.append(header);
    const lastEvent=(job.process?.events||[]).filter(e=>e.stage===stage.id).at(-1);
    if(lastEvent)panel.append(element('p','pipeline-detail-note',[formatSeconds(lastEvent.seconds),lastEvent.message].filter(Boolean).join(' · ')));
    const artifacts=artifactsForStage(job.process,stage.id);
    if(!artifacts.length){panel.append(element('p','pipeline-detail-note','Sem prévia.'));return panel;}
    const selected=artifacts.find(a=>a.kind==='image'&&a.file===this.stageImage)||artifacts.find(a=>a.kind==='image');
    const controls=element('div','process-controls');
    for(const artifact of artifacts){
      const model=artifact.kind==='model';
      const action=element('button','text-button',model?'Ver em 3D':artifact.label);
      action.type='button';action.dataset.preview=artifact.file;
      if(model)action.setAttribute('aria-label','Ver em 3D: '+artifact.label);
      else action.setAttribute('aria-pressed',String(selected?.file===artifact.file));
      action.onclick=()=>{if(model)this.pickModel(job,artifact,true);else{this.stageImage=artifact.file;this.update(job);}};
      controls.append(action);
    }
    panel.append(controls);
    if(selected){
      const figure=element('figure','pipeline-detail-figure'),img=element('img');
      img.src='/models/'+job.id+'/'+selected.file;img.alt=selected.label;img.loading='lazy';
      figure.append(img,element('figcaption','pipeline-detail-note',selected.description));panel.append(figure);
    }
    return panel;
  }
  renderPipeline(job){
    if(!this.overview)return;
    const steps=pipelineSteps(job);
    const current=steps.find(s=>['active','cancelling','failed','cancelled'].includes(s.state));
    const state=job.status==='running'&&job.cancel_requested?'cancelling':job.status;
    const label=state==='cancelling'?'Cancelando':JOB_LABELS[state]||'Aguardando';
    const raw=Number(job.progress);
    const pct=state==='completed'?100:Number.isFinite(raw)?Math.max(0,Math.min(100,Math.round(raw))):0;
    const head=element('div','pipeline-header');
    const heading=element('div','pipeline-heading');
    heading.append(element('h3',null,'Etapas da geração'));
    head.append(heading,element('span','pipeline-badge',label));
    const meter=element('div','pipeline-meter');
    const progress=element('progress','pipeline-progress');
    progress.max=100;progress.value=pct;progress.setAttribute('aria-label','Progresso da geração');
    meter.append(progress,element('strong',null,pct+'%'));
    const list=element('ol','pipeline-steps');list.setAttribute('aria-label','Etapas da geração');
    steps.forEach((step,index)=>{
      const item=element('li','pipeline-step');
      item.dataset.state=step.state;
      if(step===current&&['active','cancelling'].includes(step.state))item.setAttribute('aria-current','step');
      const number=element('span','pipeline-node',SYMBOLS[step.state]||String(index+1).padStart(2,'0'));
      number.setAttribute('aria-hidden','true');
      const canExplore=isStageInspectable(job.process,step.id);
      const card=element(canExplore?'button':'div','pipeline-step-card');
      if(canExplore){
        card.type='button';card.dataset.step=step.id;
        card.setAttribute('aria-expanded',String(this.stage===step.id));
        if(this.stage===step.id)card.setAttribute('aria-controls','pipeline-detail');
        card.onclick=()=>this.pickStage(job,step);
      }
      card.append(element('strong',null,step.label),element('small',null,LABELS[step.state]));
      if(canExplore)card.append(element('span','pipeline-step-action',this.stage===step.id?'Aberta':'Ver etapa ›'));
      item.append(number,card);list.append(item);
    });
    const footer=element('div','pipeline-footer');
    const description=element('div');
    if(current)description.append(element('strong','pipeline-current',current.label));
    description.append(element('span','pipeline-message',job.message||'Aguardando a próxima atualização.'));
    footer.append(description);
    const elapsed=formatSeconds(job.process?.elapsed_seconds);
    if(elapsed)footer.append(element('span','pipeline-time','Tempo: '+elapsed));
    this.overview.dataset.state=state;
    this.overview.hidden=false;
    const focused=document.activeElement;
    const focusStep=this.overview.contains(focused)?focused?.dataset?.step:null;
    const focusPreview=this.overview.contains(focused)?focused?.dataset?.preview:null;
    const detail=this.renderStage(job,steps);
    this.overview.replaceChildren(head,meter,list,footer);
    if(detail)this.overview.append(detail);
    if(focusStep||focusPreview){
      const target=[...this.overview.querySelectorAll('button')].find(b=>focusStep?b.dataset.step===focusStep:b.dataset.preview===focusPreview);
      target?.focus({preventScroll:true});
    }
  }
  update(job){
    if(this.job!==job.id){this.job=job.id;this.selected=null;this.manual=false;this.lastModel=null;this.signature=null;this.pipelineSignature=null;this.stage=null;this.stageImage=null;this.pinnedModel=null;}
    const pipelineSignature=JSON.stringify([job.status,job.progress,job.message,job.cancel_requested,job.process?.stage,job.process?.elapsed_seconds,job.process?.events?.length,job.process?.artifacts,this.stage,this.stageImage]);
    if(pipelineSignature!==this.pipelineSignature){this.pipelineSignature=pipelineSignature;this.renderPipeline(job);}
    if(!job.process){this.root.hidden=true;return;}
    const signature=JSON.stringify([job.process,job.status,this.selected,this.manual]);
    if(signature===this.signature)return;this.signature=signature;
    const historyOpen=this.root.querySelector('details')?.open||false;
    const data=job.process,base='/models/'+job.id+'/',running=['running','queued'].includes(job.status);
    this.root.hidden=false;this.root.replaceChildren();
    this.root.append(element('h3',null,'Prévias e histórico'));
    const artifacts=[...new Map((data.artifacts||[]).map(a=>[a.file,a])).values()];
    const images=artifacts.filter(a=>a.kind==='image');
    if(!this.manual&&images.length)this.selected=images.at(-1).file;
    const controls=element('div','process-controls');
    for(const artifact of artifacts){
      const button=element('button','text-button',artifact.label);button.type='button';
      button.onclick=()=>{if(artifact.kind==='model')this.pickModel(job,artifact);else{this.manual=true;this.selected=artifact.file;this.signature=null;this.update(job);}};
      if(artifact.kind==='image')button.setAttribute('aria-pressed',String(this.selected===artifact.file));controls.append(button);
    }
    if(artifacts.length)this.root.append(controls);
    const selected=images.find(a=>a.file===this.selected);
    if(selected){const figure=element('figure'),image=element('img'),caption=element('figcaption',null,selected.description);
      image.src=base+selected.file;image.alt=selected.label;figure.append(image,caption);this.root.append(figure);}
    const history=element('details'),summary=element('summary',null,'Histórico da geração'),events=element('ol','process-events');
    for(const event of data.events||[])events.append(element('li',null,[formatSeconds(event.seconds),event.message].filter(Boolean).join(' · ')));
    history.open=historyOpen;history.append(summary,events);this.root.append(history);
    const latest=artifacts.filter(a=>a.kind==='model').at(-1);
    if(running&&!this.hasPinnedModel&&latest&&latest.file!==this.lastModel){this.lastModel=latest.file;this.openModel(base+latest.file,latest);}
  }
}
