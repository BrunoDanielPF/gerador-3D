import {ProcessView} from './process.js?v=reused-evidence-v6';
import {ReferenceSheetCheck} from './reference-sheet.js?v=2';
import {ModelViewer} from './viewer.js?v=audit-v1';
import {ComparisonView} from './compare.js?v=mark-levels';
import {buildExportChecks,renderExportChecks} from './export-check.js?v=1';
const $=id=>document.getElementById(id);
let asset=null,jobId=null,viewer=null,referenceCamera=null,referenceVariants=null,supportsPartRefinement=false,supportsRegionRefinement=false,supportsNormalMaps=false,supportsWheelPaint=false,supportsTopology=false,supportsThinParts=false,supportsPreciseVisibility=false,supportsLocalPaint=false,supportsHeadCycle=false;
function toast(message){$('toast').textContent=message;$('toast').hidden=false;clearTimeout(toast.timer);toast.timer=setTimeout(()=>$('toast').hidden=true,9000);}
async function api(path,options){const r=await fetch(path,options);const data=await r.json();if(!r.ok)throw new Error(typeof data.detail==='string'?data.detail:'Verifique as configurações do modelo.');return data;}
try{viewer=new ModelViewer($('viewport'));}catch(e){toast('Prévia 3D indisponível. Você ainda pode gerar e baixar o modelo.');}
api('/api/hardware').then(h=>{$('hardware').textContent=h.cuda?`● ${h.name.replace('NVIDIA GeForce ','')} · ${h.vram_gb} GB`:'○ CUDA indisponível';$('hardware').classList.toggle('warn',!h.cuda);}).catch(()=>{$('hardware').textContent='Servidor indisponível';});
let aspectAvailable=false,parallelAvailable=false,detailAvailable=false;
const engineReady=api('/api/models/engine').then(e=>{aspectAvailable=!!e.aspect_trial_available;parallelAvailable=!!e.parallel_trial_available;detailAvailable=!!e.detail_trial_available;supportsHeadCycle=!!e.head_quality_cycle_available;supportsPartRefinement=!!e.part_refinement_available;supportsRegionRefinement=!!e.region_refinement_available;supportsNormalMaps=!!e.normal_maps_available;supportsWheelPaint=!!e.wheel_paint_available;supportsTopology=!!e.topology_available;supportsThinParts=!!e.thin_parts_available;supportsPreciseVisibility=!!e.precise_visibility_available;supportsLocalPaint=!!e.local_paint_completion_available;updateEngineMode();}).catch(()=>{});
const processView=new ProcessView($('process-inspector'),(url,artifact)=>{$('process-model-label').hidden=false;$('process-model-label').textContent=artifact.label+' · '+artifact.description;return loadModel(url,false);},$('pipeline-overview'));
const sheetCheck=new ReferenceSheetCheck($('sheet-preflight'),refresh);
function refresh(){$('generate').disabled=!asset||!!jobId||!sheetCheck.ready;}
function rememberJob(id){
  const url=new URL(location.href);
  if(url.searchParams.get('model')!==id)url.searchParams.delete('paint');
  url.searchParams.set('model',id);
  history.replaceState(null,'',url);
  try{localStorage.setItem('forma-last-job',id);}catch{}
}
let comparison;
function followJob(job){
  comparison?.setJob('',null);
  rememberJob(job.id);
  jobId=job.id;
  $('result').hidden=true;
  $('process-inspector').hidden=true;
  processView.update(job);
  $('progress-section').hidden=false;
  $('cancel').hidden=false;
  $('cancel').disabled=!!job.cancel_requested;
  refresh();
  poll();
}
async function upload(file){if(!file)return;if(jobId)return toast('Aguarde a geração ou cancele para trocar a imagem.');try{const form=new FormData();form.append('file',file);asset=await api('/api/assets',{method:'POST',body:form});sheetCheck.setSource(asset.url);referenceVariants=null;$('reference-view-select').hidden=true;$('reference').src=asset.url;$('reference').hidden=false;$('empty').hidden=true;$('image-info').textContent=`${file.name} · ${asset.width} × ${asset.height}`;refresh();}catch(e){toast(e.message);}}
$('file').onchange=e=>upload(e.target.files[0]);const drop=$('dropzone');drop.ondragover=e=>{e.preventDefault();drop.classList.add('dragging');};drop.ondragleave=()=>drop.classList.remove('dragging');drop.ondrop=e=>{e.preventDefault();drop.classList.remove('dragging');upload(e.dataTransfer.files[0]);};
document.querySelectorAll('.profile').forEach(button=>button.onclick=()=>{document.querySelectorAll('.profile').forEach(b=>b.classList.toggle('selected',b===button));$('triangles').value=button.dataset.triangles;});
$('triangles').oninput=()=>document.querySelectorAll('.profile').forEach(b=>b.classList.toggle('selected',+$('triangles').value===+b.dataset.triangles));
$('appearance').onchange=()=>$('texture-settings').hidden=$('appearance').value!=='texture';
$('projection-strength').oninput=()=>$('projection-value').value=Math.round(+$('projection-strength').value*100)+'%';
function updateEngineMode(reset=false){
  const mv=$('engine').value==='hunyuan-mv',experimental=$('engine').value!=='triposr',game=$('export-mode').value==='game';
  $('game-options').hidden=!game;$('triangles').disabled=!game;$('flat').disabled=!game;
  if(!game)$('flat').checked=false;
  $('export-mode-help').textContent=game?'Reduz a exportação ao orçamento escolhido; não muda a inferência neural.':'Preserva a malha densa reconstruída. A fidelidade depende do motor e das referências; não há redução automática.';
  sheetCheck.setActive(mv);
  $('sheet-guide').hidden=!mv;$('part-settings').hidden=!mv;$('coherent-parts').disabled=!supportsPartRefinement;$('regular-wheels').disabled=!game||!supportsPartRefinement;$('segmented-head').disabled=!supportsRegionRefinement||!$('coherent-parts').checked;
  $('preserve-thin-parts').disabled=!game||!mv||!supportsThinParts;
  $('preserve-topology').disabled=!game||!mv||!supportsTopology||$('regular-wheels').checked||$('preserve-thin-parts').checked;
  if($('preserve-topology').disabled)$('preserve-topology').checked=false;
  $('precise-visibility').disabled=!mv||!supportsPreciseVisibility;
  $('local-paint-completion').disabled=!mv||!supportsLocalPaint||$('precise-visibility').disabled||!$('precise-visibility').checked;
  if(!mv||!$('precise-visibility').checked)$('local-paint-completion').checked=false;
  $('head-quality-cycle').disabled=!mv||!supportsHeadCycle||!$('coherent-parts').checked||!$('segmented-head').checked;
  $('normal-maps').disabled=!game||!mv||!supportsNormalMaps||$('flat').checked;
  $('wheel-paint').disabled=!game||!mv||!supportsWheelPaint||!supportsRegionRefinement||!$('regular-wheels').checked;
  if($('flat').checked)$('normal-maps').checked=false;
  if(!$('regular-wheels').checked)$('wheel-paint').checked=false;
  $('full-lod-texture').disabled=!game||!mv;
  $('head-details').disabled=!game||!mv||$('flat').checked||$('normal-maps').checked;
  $('regional-projection').disabled=$('head-details').disabled||!$('head-details').checked;
  if($('regional-projection').disabled)$('regional-projection').checked=false;
  $('part-geometry').disabled=$('head-details').disabled||!$('head-details').checked;
  if($('part-geometry').disabled)$('part-geometry').checked=false;
  $('adaptive-paint').disabled=!$('regional-projection').checked;
  $('body-seams').disabled=!$('regional-projection').checked;
  $('diagonal-views').disabled=!$('regional-projection').checked;
  if($('diagonal-views').disabled)$('diagonal-views').checked=false;
  if($('body-seams').disabled)$('body-seams').checked=false;
  if($('adaptive-paint').disabled)$('adaptive-paint').checked=false;
  $('regional-head').disabled=!mv;
  $('wheel-atlas').disabled=!mv||$('regular-wheels').checked;
  $('frontal-owner').disabled=!mv||$('head-quality-cycle').checked;
  for(const id of ['head-details','regional-head','wheel-atlas','frontal-owner','full-lod-texture'])if($(id).disabled)$(id).checked=false;
  $('animated-parts').disabled=!game||!mv||!supportsPartRefinement||$('regular-wheels').checked||$('flat').checked||$('normal-maps').checked;
  if($('animated-parts').disabled)$('animated-parts').checked=false;
  $('aspect-controls').hidden=!(aspectAvailable&&mv&&game&&!$('head-quality-cycle').checked&&!$('normal-maps').checked);
  if($('aspect-controls').hidden)$('aspect-trial').checked=false;
  $('parallel-controls').hidden=!(parallelAvailable&&mv&&game&&!$('head-quality-cycle').checked&&!$('normal-maps').checked);
  if($('parallel-controls').hidden)$('parallel-trial').checked=false;
  const offerDetail=detailAvailable&&mv&&game&&$('wheel-atlas').checked&&$('animated-parts').checked&&!$('head-quality-cycle').checked&&!$('normal-maps').checked;
  $('detail-controls').hidden=!offerDetail;
  if(!offerDetail)$('detail-trial').checked=false;
  sheetCheck.setVehicle(mv && ($('wheel-atlas').checked || $('regular-wheels').checked));
  $('passenger-motion').disabled=!$('animated-parts').checked;
  if($('passenger-motion').disabled)$('passenger-motion').checked=false;
  $('parts-help').textContent=supportsPartRefinement?'A substituição geométrica das rodas é opcional e exige otimização para jogos.':'Refinamento indisponível.';
  $('engine-help').textContent=mv?'Usa oito vistas da mesma prancha.':experimental?'Reconstrução detalhada; pode demorar mais.':'Uma imagem de referência.';
  $('remove-bg').disabled=mv;$('appearance').disabled=mv;$('projection-strength').hidden=mv;$('projection-value').parentElement.hidden=mv;
  $('projection-help').textContent=mv?'Diferenças entre as vistas podem deixar emendas na textura.':'Ajusta a intensidade dos detalhes da imagem na textura.';
  if(mv){$('remove-bg').checked=true;$('appearance').value='texture';$('texture-settings').hidden=false;}
  if(reset&&experimental)$('resolution').value='256';
}
function outputMode(settings){
  return settings.export_mode || (settings.engine==='hunyuan-mv'&&settings.triangles?'game':'faithful');
}
function applyStudy(vehicle){
  if(jobId)return toast('Aguarde a geração em andamento.');
  if(!supportsTopology||!supportsPartRefinement)return toast('O perfil exige suporte à topologia e às peças animadas.');
  $('engine').value='hunyuan-mv';
  $('export-mode').value='game';
  for(const id of ['flat','coherent-parts','regular-wheels','segmented-head','normal-maps','wheel-paint','head-quality-cycle','preserve-thin-parts','precise-visibility','local-paint-completion'])$(id).checked=false;
  $('part-geometry').checked=false;
  $('adaptive-paint').checked=false;
  $('body-seams').checked=false;
  $('passenger-motion').checked=false;
  $('diagonal-views').checked=false;
  for(const id of ['regional-projection','head-details','regional-head','frontal-owner','animated-parts','full-lod-texture','preserve-topology'])$(id).checked=true;
  $('wheel-atlas').checked=vehicle;
  $('triangles').value='12000';
  $('triangles').oninput();
  $('texture-resolution').value='1024';
  $('size-m').value='2';
  $('projection-strength').value='0.95';
  $('projection-strength').oninput();
  updateEngineMode(true);
  refresh();
  toast('Perfil aplicado à próxima geração. A prévia atual continua sendo o arquivo salvo.');
}
$('audit-character').onclick=()=>applyStudy(false);
$('audit-vehicle').onclick=()=>applyStudy(true);
$('regional-projection').onchange=()=>updateEngineMode();
$('animated-parts').onchange=()=>updateEngineMode();
$('wheel-atlas').onchange=()=>updateEngineMode();
$('head-details').onchange=()=>updateEngineMode();
$('export-mode').onchange=()=>updateEngineMode();
$('segmented-head').onchange=()=>updateEngineMode();
$('precise-visibility').onchange=()=>updateEngineMode();
$('head-quality-cycle').onchange=()=>updateEngineMode();
$('normal-maps').onchange=()=>updateEngineMode();
$('flat').onchange=()=>updateEngineMode();$('regular-wheels').onchange=()=>updateEngineMode();$('preserve-thin-parts').onchange=()=>updateEngineMode();
$('engine').onchange=()=>updateEngineMode(true);$('coherent-parts').onchange=()=>updateEngineMode();
$('generate').onclick=async()=>{try{if(!asset||jobId)return;if(!sheetCheck.ready)return toast('Confira e confirme as oito vistas antes de gerar.');const payload={export_mode:$('export-mode').value==='game'?'game':'faithful',head_quality_cycle:!$('head-quality-cycle').disabled&&$('head-quality-cycle').checked,local_paint_completion:!$('local-paint-completion').disabled&&$('local-paint-completion').checked,precise_visibility:!$('precise-visibility').disabled&&$('precise-visibility').checked,full_lod_texture:!$('full-lod-texture').disabled&&$('full-lod-texture').checked,part_geometry:!$('part-geometry').disabled&&$('part-geometry').checked,diagonal_views:!$('diagonal-views').disabled&&$('diagonal-views').checked,body_seams:!$('body-seams').disabled&&$('body-seams').checked,adaptive_paint:!$('adaptive-paint').disabled&&$('adaptive-paint').checked,regional_projection:!$('regional-projection').disabled&&$('regional-projection').checked,head_details:!$('head-details').disabled&&$('head-details').checked,regional_head:!$('regional-head').disabled&&$('regional-head').checked,wheel_atlas:!$('wheel-atlas').disabled&&$('wheel-atlas').checked,frontal_owner:!$('frontal-owner').disabled&&$('frontal-owner').checked,passenger_motion:!$('passenger-motion').disabled&&$('passenger-motion').checked,animated_parts:!$('animated-parts').disabled&&$('animated-parts').checked,preserve_topology:!$('preserve-topology').disabled&&$('preserve-topology').checked,preserve_thin_parts:!$('preserve-thin-parts').disabled&&$('preserve-thin-parts').checked,normal_maps:!$('normal-maps').disabled&&$('normal-maps').checked,wheel_paint:!$('wheel-paint').disabled&&$('wheel-paint').checked,engine:$('engine').value,asset_id:asset.id,name:$('name').value.trim(),triangles:+$('triangles').value,resolution:+$('resolution').value,size_m:+$('size-m').value,flat:!$('flat').disabled&&$('flat').checked,remove_bg:$('remove-bg').checked,appearance:$('appearance').value,texture_resolution:+$('texture-resolution').value,projection_strength:+$('projection-strength').value,coherent_parts:supportsPartRefinement&&$('coherent-parts').checked,regular_wheels:!$('regular-wheels').disabled&&$('regular-wheels').checked,segmented_head:supportsRegionRefinement&&$('coherent-parts').checked&&$('segmented-head').checked};if(payload.engine==='hunyuan-mv')payload.reference_roles=sheetCheck.roles;if(!payload.name)return toast('Dê um nome ao modelo.');$('generate').disabled=true;const options=[];
  if($('detail-trial').checked&&!$('detail-controls').hidden)options.push('detail=true');
  if($('aspect-trial').checked&&!$('aspect-controls').hidden)options.push('aspect=true');
  if($('parallel-trial').checked&&!$('parallel-controls').hidden)options.push('parallel=true');
  const job=await api('/api/models'+(options.length?'?'+options.join('&'):''),{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(payload)});followJob(job);}catch(e){toast(e.message);refresh();}};
async function loadModel(url,applyReference=!referenceVariants||$('reference-view-select').value!=='all'){if(!viewer)return;$('viewer-loading').hidden=false;try{await viewer.load(url);
  $('pause-motion').hidden=!viewer.mixer;
  $('pause-motion').textContent='Pausar movimento';
  if(referenceVariants&&!applyReference){viewer.setRotate(false);$('rotate').setAttribute('aria-pressed','false');}if(applyReference&&referenceCamera){viewer.referenceView(referenceCamera);$('rotate').setAttribute('aria-pressed','false');}$('viewer-empty').hidden=true;}catch(e){toast('Não foi possível exibir o GLB. Baixe o arquivo para abrir no Godot.');}finally{$('viewer-loading').hidden=true;}}
function restoreInputs(settings,name){$('export-mode').value=outputMode(settings);asset={id:settings.asset_id,url:'/assets/'+settings.asset_id+'.png'};sheetCheck.setSource(asset.url,settings.reference_roles,!!settings.reference_roles);$('reference').src=asset.url;$('reference').hidden=false;$('empty').hidden=true;$('image-info').textContent='Referência da última geração';$('name').value=name;$('triangles').value=settings.triangles;$('size-m').value=settings.size_m;$('resolution').value=settings.resolution;$('flat').checked=settings.flat;$('remove-bg').checked=settings.remove_bg;$('appearance').value=settings.appearance||'vertex';$('texture-resolution').value=settings.texture_resolution||1024;$('projection-strength').value=settings.projection_strength??.95;$('projection-value').value=Math.round(+$('projection-strength').value*100)+'%';$('texture-settings').hidden=$('appearance').value!=='texture';document.querySelectorAll('.profile').forEach(b=>b.classList.toggle('selected',+b.dataset.triangles===settings.triangles));refresh();$('engine').value=settings.engine;updateEngineMode();$('coherent-parts').checked=settings.coherent_parts??true;$('regular-wheels').checked=settings.regular_wheels??false;$('segmented-head').checked=settings.segmented_head??false;$('head-quality-cycle').checked=settings.head_quality_cycle??false;$('part-geometry').checked=settings.part_geometry??false;$('diagonal-views').checked=settings.diagonal_views??false;$('body-seams').checked=settings.body_seams??false;$('adaptive-paint').checked=settings.adaptive_paint??false;$('regional-projection').checked=settings.regional_projection??false;$('head-details').checked=settings.head_details??false;$('regional-head').checked=settings.regional_head??false;$('wheel-atlas').checked=settings.wheel_atlas??false;$('frontal-owner').checked=settings.frontal_owner??false;$('full-lod-texture').checked=settings.full_lod_texture??false;$('passenger-motion').checked=settings.passenger_motion??false;$('animated-parts').checked=settings.animated_parts??false;$('preserve-topology').checked=settings.preserve_topology??false;$('preserve-thin-parts').checked=settings.preserve_thin_parts??false;$('precise-visibility').checked=settings.precise_visibility??false;$('local-paint-completion').checked=settings.local_paint_completion??false;$('normal-maps').checked=settings.normal_maps??false;$('wheel-paint').checked=settings.wheel_paint??false;updateEngineMode();}
let exportCheckVersion=0;
async function inspectExport(job){
  const version=++exportCheckVersion, meta=job.metadata;
  const modelUrl=job.url+'/model.glb';
  const collisionUrl=meta.collision?.file?job.url+'/'+meta.collision.file:null;
  const list=$('export-check-items'), status=$('export-check-loading');
  const modelButton=$('export-show-model'), collisionButton=$('export-show-collision');
  list.replaceChildren();status.hidden=false;
  modelButton.hidden=true;collisionButton.hidden=true;
  const preview=(url,label)=>{
    $('process-model-label').hidden=false;$('process-model-label').textContent=label;
    loadModel(url,false);$('viewport').scrollIntoView({block:'nearest'});
  };
  const [model,collision]=await Promise.allSettled([
    viewer?.inspectBounds(modelUrl),collisionUrl&&viewer?.inspectBounds(collisionUrl),
  ]);
  if(version!==exportCheckVersion||$('result').hidden)return;
  renderExportChecks(list,buildExportChecks(meta,model.value,collision.value));
  status.hidden=true;
  modelButton.hidden=!model.value;
  modelButton.onclick=()=>preview(modelUrl,'Modelo final');
  collisionButton.hidden=!collision.value;
  collisionButton.onclick=()=>preview(collisionUrl,'Malha de colisão');
}
async function paintResult(job){
  const choice=$('paint-choice');
  if(choice)choice.hidden=true;
  if(choice && (job.paint_available || job.detail_available || job.parallel_available || job.aspect_available)){
    const link=new URL(location.href);
    const requested=link.searchParams.get('model')===job.id ? link.searchParams.get('paint') : null;
    const aspect=job.aspect_available && requested==='aspect';
    const parallel=job.parallel_available && requested==='parallel';
    const selective=job.paint_available && job.selective_available && requested==='selective';
    const openings=job.openings_available && requested==='openings';
    const detail=job.detail_available && requested==='detail';
    const alternate=(job.paint_available && requested==='filled') || openings || detail || selective || parallel || aspect;
    link.searchParams.set('model',job.id);
    if(alternate){
      const url=job.url+(aspect?'/aspect':parallel?'/parallel':selective?'/selective':detail?'/detail':openings?'/openings':'/paint');
      const metadata=await api(url+'/metadata.json');
      job={...job,url,metadata};
      link.searchParams.delete('paint');
    }else link.searchParams.set('paint','filled');
    const report=job.metadata.paint_variant;
    $('paint-label').textContent=alternate?'Pintura com lacunas preenchidas':'Pintura original';
    $('paint-note').textContent=alternate
      ? (report?.approved?'A pintura passou nas verificações automáticas. Confira os detalhes antes de usar.':'Versão experimental. Algumas vistas ficaram fora dos limites de qualidade. Confira contornos e estampas antes de baixar.')
      : 'Há uma segunda pintura para comparar. A malha e os movimentos são os mesmos.';
    $('paint-link').hidden=!job.paint_available&&!alternate;
    $('paint-link').href=link.href;
    $('paint-link').textContent=alternate?'Voltar à original':'Ver pintura alternativa';
    const adjusted=$('aspect-link');
    adjusted.hidden=!job.aspect_available||aspect;
    link.searchParams.set('paint','aspect');
    adjusted.href=link.href;
    if(aspect){
      $('paint-label').textContent='Proporções e pintura · experimental';
      $('paint-note').textContent='A forma, a textura e a colisão foram recalculadas. Confira olhos, letras e encaixes nos três níveis.';
      const weak=new Set();
      for(const level of report?.levels||[]){
        for(const [role,values] of Object.entries(level.adjusted||{})){
          if(values[3]?.some(score=>Number.isFinite(score)&&score<.65))weak.add(role);
        }
      }
      if(weak.size)$('paint-note').textContent+=' Detalhes com baixa sobreposição em '+weak.size+' de 8 vistas.';
      $('paint-link').textContent='Voltar ao modelo original';
    }else if(!alternate&&job.aspect_available){
      $('paint-note').textContent='A comparação de proporções altera a geometria e a pintura. O modelo original permanece disponível.';
    }
    const orthographic=$('parallel-link');
    orthographic.hidden=!job.parallel_available || parallel;
    link.searchParams.set('paint','parallel');
    orthographic.href=link.href;
    if(parallel){
      $('paint-label').textContent='Pintura paralela · experimental';
      $('paint-note').textContent='As oito vistas passaram pelas verificações internas. Confira olhos, estampas e bordas antes de usar.';
    }
    const partial=$('selective-link');
    partial.hidden=!job.selective_available;
    if(job.selective_available){
      link.searchParams.set('paint',selective?'filled':'selective');
      partial.href=link.href;
      partial.textContent=selective?'Ver preenchimento completo':'Comparar pintura seletiva';
      if(selective){
        const names={front:'frente',front_left:'frente esquerda',left:'esquerda',back_left:'traseira esquerda',back:'traseira',back_right:'traseira direita',right:'direita',front_right:'frente direita'};
        const protectedViews=[...new Set((report?.levels||[]).flatMap(level=>level.withheld_views||[]))].map(key=>names[key]).filter(Boolean);
        const reason=protectedViews.length?' Vistas com áreas preservadas — '+protectedViews.join(', ')+'.':'';
        $('paint-label').textContent='Pintura seletiva · experimental';
        $('paint-note').textContent='O preenchimento foi limitado para preservar contornos e nitidez.'+reason+' Ainda podem aparecer manchas. Confira os três níveis antes de usar.';
      }
    }
    const trial=$('openings-link');
    trial.hidden=!job.openings_available;
    if(job.openings_available){
      link.searchParams.set('paint',openings?'filled':'openings');
      trial.href=link.href;
      trial.textContent=openings?'Ver pintura alternativa':'Testar pintura dos vãos';
      if(openings){
        $('paint-label').textContent='Pintura dos vãos · experimental';
        $('paint-note').textContent='O preenchimento ignora áreas brancas em possíveis aberturas. Confira as bordas de peças finas antes de baixar.';
      }else if(!alternate){
        $('paint-note').textContent='Compare duas pinturas com a mesma malha e os mesmos movimentos. O teste dos vãos pode perder detalhes das bordas.';
      }
    }
    const guarded=$('detail-link');
    guarded.hidden=!job.detail_available || detail;
    link.searchParams.set('paint','detail');
    guarded.href=link.href;
    guarded.textContent='Comparar pintura com traços protegidos';
    if(detail){
      $('paint-label').textContent='Proteção de traços · experimental';
      $('paint-note').textContent='Confira as letras, as estampas e as rodas nos três níveis. As avaliações de câmera podem divergir.';
    }
    if(alternate && Array.isArray(report?.levels)){
      const affected=status=>report.levels.flatMap((level,i)=>level?.wheel_interior?.status===status?[i+1]:[]);
      const changed=affected('changed'),unknown=affected('unverified');
      if(changed.length||unknown.length){
        const levels=items=>(items.length===1?'no nível ':'nos níveis ')+items.join(', ');
        $('paint-note').textContent=[
          changed.length?'A cor interna das rodas mudou '+levels(changed)+'.':'',
          unknown.length?'Não foi possível verificar o interior das rodas '+levels(unknown)+'.':'',
          'Confira o giro e compare com a pintura original antes de baixar.'
        ].filter(Boolean).join(' ');
      }
    }
    choice.hidden=false;
  }
  return job;
}
function eyeReview(job){
  const extra=$('forehead-download');
  extra.hidden=!(job.forehead_alternative&&job.eye_alternative&&job.arc_review&&job.url==='/models/'+job.id);
  if(extra.hidden)extra.removeAttribute('href');
  else extra.href=job.url+'/forehead-alternative.glb';
  const download=$('arc-download');
  download.hidden=!(job.eye_alternative&&job.arc_review&&job.url==='/models/'+job.id);
  if(download.hidden)download.removeAttribute('href');
  else download.href=job.url+'/eye-alternative.glb';
  for(const name of ['eye','pose','arc']){
    const panel=$(name+'-review');
    const img=$(name+'-crops'),link=$(name+'-enlarge');
    panel.hidden=!(job[name+'_review']&&job.url==='/models/'+job.id);
    panel.open=false;
    if(panel.hidden){
      img.removeAttribute('src');
      link.removeAttribute('href');
    }else{
      link.href=img.src=job.url+'/'+name+'-review.png';
    }
  }
}
async function showResult(job){
  await engineReady;
  job=await paintResult(job);
  eyeReview(job);
  comparison??=new ComparisonView({toggle:$('compare-toggle'),root:$('comparison'),angles:$('compare-angles'),models:$('compare-models'),image:$('compare-image'),imageError:$('compare-image-error'),viewport:$('compare-viewport'),status:$('compare-status'),close:$('compare-close'),floor:$('compare-panes')},container=>new ModelViewer(container,{fixed:true}));
  comparison.setJob(job.url,job.metadata);
  processView.update(job);if(!processView.hasPinnedModel)$('process-model-label').hidden=true;const meta=job.metadata;rememberJob(job.id);
  $('engine').value=meta.settings?.engine||'triposr';updateEngineMode();
  referenceCamera=meta.reference_camera||null;$('reference-view').disabled=!referenceCamera;
  referenceVariants=meta.reference_cameras?{cameras:meta.reference_cameras,images:meta.reference_images,url:job.url,sheet:'/assets/'+meta.settings.asset_id+'.png'}:null;
  $('reference-view-select').hidden=!referenceVariants;$('reference-view-select').value='all';if(referenceVariants)$('reference-view').disabled=true;
  const saved=meta.settings||{};
  $('audit-summary').textContent=referenceVariants?[
    job.aspect_requested&&!job.aspect_available?(job.aspect_note||'Comparação de proporções indisponível.')+' O original foi preservado.':'',
    job.parallel_requested&&!job.parallel_available?(job.parallel_note||'A comparação paralela ficou indisponível.')+' A pintura original foi preservada.':'',
    job.detail_requested&&!job.detail_available?'A comparação com traços protegidos não ficou disponível. A versão original foi preservada.':'',
    job.heading_review?'Possível inversão da frente e da traseira. Confira as duas laterais na comparação antes de exportar.':'',
    meta.reused_master?'Reexportação de mestre salvo. Tempo sem inferência.':'Resultado salvo.',
    meta.lods[0].triangles+' triângulos.',
    saved.head_details?'Refinamento por material solicitado.':'Sem refinamento por material.',
    saved.full_lod_texture?'Textura integral nos níveis.':'',
    meta.motion?.accepted?(meta.paint_variant?.method==='aspect'?'Confira o giro das rodas no modelo ajustado.':'Animação validada.'):'',
    meta.motion?.passenger?.applied?'Cabeça do passageiro e rodas articuladas.':meta.motion?.passenger?'Apenas rodas. Não foi possível confirmar o movimento da cabeça em todos os níveis.':''
  ].join(' '):'';
  $('appearance-summary').textContent=referenceVariants?'Textura projetada de '+(meta.texture_reference_count??Object.keys(meta.reference_cameras).length)+' vistas. Confira as emendas e o topo.':meta.colors.includes('UV')?(meta.paint?'Textura multivista experimental. Confira as partes ocultas.':meta.reference_camera?.projection_enabled===false?'A imagem não alinhou com a malha. O modelo mantém as cores estimadas.':'Textura UV incluída no GLB.'):'Com cores nos vértices, menos triângulos significa menos detalhe.';
  if(meta.spare_component_paint?.experimental)$('appearance-summary').textContent+=' Estepe: candidato parcial por componente; emendas amplas permanecem. Compare com o controle.';
  if(meta.settings?.local_paint_completion)$('appearance-summary').textContent+=' Pequenas lacunas receberam cores estimadas da vizinhança.';
  if(meta.settings?.precise_visibility)$('appearance-summary').textContent+=' Oclusão conferida por raios; regiões sem fonte válida usam cor estimada.';
  if(meta.geometry_engine?.regional_head?.muzzle?.applied)$('appearance-summary').textContent+=' Profundidade do focinho ajustada pelos perfis.';
  if(meta.geometry_engine?.regional_head?.muzzle?.applied){
    const bands=meta.geometry_engine.regional_head.muzzle.regions;
    if(bands?.mouth?.applied)$('appearance-summary').textContent+=' Profundidade da boca ajustada.';
    if(bands?.eyes?.applied)$('appearance-summary').textContent+=' Profundidade na altura dos olhos ajustada.';
  }
  if(meta.face_regions?.whiskers)$('appearance-summary').textContent+=' Bigodes projetados de cada perfil.';
  if(meta.face_regions?.mouth&&meta.frontal_owner_applied)$('appearance-summary').textContent+=' Pintura frontal restrita ao nariz.';
  if(meta.eye_anchor_applied)$('appearance-summary').textContent+=' Olhos alinhados com a vista lateral.';
  if(meta.settings?.regional_head)$('appearance-summary').textContent+=meta.geometry_engine?.regional_head?.applied?' Proporções da cabeça ajustadas.':' Proporções originais mantidas.';
  if(meta.settings?.wheel_atlas)$('appearance-summary').textContent+=meta.wheel_atlas_applied?' Pintura lateral das rodas aplicada.':' Pintura padrão das rodas mantida.';
  if(meta.settings?.frontal_owner)$('appearance-summary').textContent+=meta.frontal_owner_applied?' Projeção facial única aplicada.':' Evidência facial insuficiente. Pintura original mantida.';
  if(meta.settings?.preserve_thin_parts)$('appearance-summary').textContent+=' Redução com proteção geométrica de regiões finas.';
  if(meta.settings?.part_geometry){
    const levels=meta.lods.filter(l=>l.part_geometry?.applied).length;
    $('appearance-summary').textContent+=' Geometria por partes ajustada em '+levels+' de '+meta.lods.length+' níveis.';
    const checks=meta.lods.map(l=>l.part_geometry?.paint_guard).filter(Boolean);
    const rejected=checks.filter(c=>!c.accepted).length;
    const recovered=meta.lods.filter(l=>l.part_geometry?.initial_veto && l.part_geometry.applied).length;
    if(recovered)$('appearance-summary').textContent+=' Ajustes recuperados após nova avaliação por peça em '+recovered+' níveis.';
    if(checks.length)$('appearance-summary').textContent+=' Conferência da pintura após o ajuste em '+checks.length+' níveis. Ajustes descartados para preservar a pintura: '+rejected+'.';
  }
  if(meta.settings?.regional_projection){
    if(meta.settings.diagonal_views){
      const checked=Object.entries(meta.diagonal_views??{}).filter(([,pair])=>pair.views);
      const review=checked.filter(([,pair])=>pair.review_order).map(([key])=>key==='front'?'dianteiras':'traseiras');
      const accepted=meta.lods.filter(l=>l.diagonal_paint?.applied).length;
      $('appearance-summary').textContent+=checked.length===2?' Diagonais conferidas.':' Conferência incompleta das diagonais.';
      $('appearance-summary').textContent+=review.length?' Confira a ordem das diagonais '+review.join(' e ')+'. A ordem enviada foi mantida.':' Pintura com câmera ajustada em '+accepted+' de '+meta.lods.length+' níveis.';
    }
    if(meta.settings.body_seams){
      const repaired=meta.lods.filter(l=>l.body_seams?.applied).length;
      $('appearance-summary').textContent+=' Emendas de textura corrigidas em '+repaired+' de '+meta.lods.length+' níveis.';
    }
    const levels=meta.lods.filter(l=>l.regional_projection?.applied).length;
    $('appearance-summary').textContent+=' Projeção regional aplicada em '+levels+' de '+meta.lods.length+' níveis.';
    const report=meta.lods[0]?.regional_projection;
    if(report?.wheel_support!=null){
      const adjusted=meta.lods.filter(l=>l.regional_projection?.selected?.startsWith('adaptive')).length;
      $('appearance-summary').textContent+=' Nitidez adaptativa selecionada em '+adjusted+' de '+meta.lods.length+' níveis.';
      if(report.facial?.original?.length)$('appearance-summary').textContent+=' Regiões frontais avaliadas no nível principal — '+report.facial.original.length+'.';
      if(report.wheel_support)$('appearance-summary').textContent+=' Pares de rodas detectados nos dois perfis.';
    }
  }
  if(meta.settings?.head_details){
    const restored=meta.lods.filter(l=>l.head_details?.materials?.applied).length;
    if(restored)$('appearance-summary').textContent+=' Materiais do chapéu reconstruídos em '+restored+' de '+meta.lods.length+' níveis.';
    const regions={eyes:'olhos',skin:'pele ou pelagem',muzzle:'focinho',hair:'cabelo',clothing:'roupa'};
    const adjusted=Object.keys(regions).filter(key=>meta.lods.some(l=>{
      const region=l.head_details?.surface?.regions?.[key];
      return region && region.method!=='keep';
    }));
    if(adjusted.length)$('appearance-summary').textContent+=' Cor ajustada em '+adjusted.map(key=>regions[key]).join(', ')+'.';
    const painted=meta.lods.filter(l=>l.head_details?.surface?.applied||l.head_details?.materials?.applied||l.head_details?.seams?.applied).length;
    const changed=meta.lods.filter(l=>l.head_details?.materials?.rim?.applied||Object.values(l.head_details?.geometry||{}).some(g=>g.applied)).length;
    $('appearance-summary').textContent+=' Detalhes da cabeça em '+meta.lods.length+' níveis. Forma ajustada em '+changed+', pintura em '+painted+'.';
  }
  if(meta.lods.some(lod=>lod.normal_map))$('appearance-summary').textContent+=' Relevo do mestre incorporado por mapas de normais.';
  if(meta.wheel_paint?.applied)$('appearance-summary').textContent+=' Pintura das rodas protegida por peça; áreas ocultas estimadas.';
  if(meta.depth_experiment)$('appearance-summary').textContent='Teste de profundidade, fora da geração padrão. Confira o modelo de vários ângulos.';
  $('high-mesh').hidden=!meta.high_mesh;$('high-mesh').href=job.url+'/'+meta.high_mesh;
  if(meta.paint_variant?.method==='aspect'){
    $('appearance-summary').textContent='Proporções corrigidas e pintura projetada das oito vistas. Confira detalhes pequenos e áreas ocultas.';
  }
  if(!asset&&meta.settings?.asset_id)restoreInputs(meta.settings,job.name);
  if(referenceVariants){$('reference').src=referenceVariants.sheet;$('image-info').textContent='Prancha de referência';}
  $('coherent-parts').checked=meta.settings?.coherent_parts??true;$('regular-wheels').checked=meta.settings?.regular_wheels??false;$('segmented-head').checked=meta.settings?.segmented_head??false;$('part-geometry').checked=meta.settings?.part_geometry??false;$('diagonal-views').checked=meta.settings?.diagonal_views??false;$('body-seams').checked=meta.settings?.body_seams??false;$('adaptive-paint').checked=meta.settings?.adaptive_paint??(meta.lods?.[0]?.regional_projection?.wheel_support!=null);$('regional-projection').checked=meta.settings?.regional_projection??false;$('head-details').checked=meta.settings?.head_details??false;$('regional-head').checked=meta.settings?.regional_head??false;$('wheel-atlas').checked=meta.settings?.wheel_atlas??false;$('frontal-owner').checked=meta.settings?.frontal_owner??false;$('full-lod-texture').checked=meta.settings?.full_lod_texture??false;$('passenger-motion').checked=meta.settings?.passenger_motion??false;$('animated-parts').checked=meta.settings?.animated_parts??false;$('preserve-topology').checked=meta.settings?.preserve_topology??false;$('preserve-thin-parts').checked=meta.settings?.preserve_thin_parts??false;$('precise-visibility').checked=meta.settings?.precise_visibility??false;$('local-paint-completion').checked=meta.settings?.local_paint_completion??false;$('normal-maps').checked=meta.settings?.normal_maps??false;$('wheel-paint').checked=meta.settings?.wheel_paint??false;updateEngineMode();
  const diagnosticModels=meta.lods[0].diagnostic_models||{};const qualityAvailable=!!meta.quality_report;
  $('quality-section').hidden=!qualityAvailable;$('quality-controls').replaceChildren();
  if(qualityAvailable){$('quality-report').href=job.url+'/'+meta.quality_report;$('parts-summary').textContent=(meta.head_alignment?.applied?(meta.head_alignment?.eye_projection_guard?.applied?'Cabeça: proteção de olhos e focinho aplicada. ':'Cabeça: projeções refinadas. '):'Cabeça: textura original mantida. ')+(meta.wheel_structure?.applied?'Rodas: formato corrigido.':'Rodas: formato original mantido.');for(const [key,label] of [['conflicts','Áreas de conflito'],['paint-completion','Cores estimadas nas lacunas'],['spare-component-regions','Estepe · regiões e incertezas'],['head-sources','Fontes do rosto'],['muzzle-rejections','Projeções rejeitadas'],['eye-rejections','Olhos: projeções rejeitadas']]){if(diagnosticModels[key]){const button=document.createElement('button');button.className='text-button';button.textContent=label;button.onclick=()=>loadModel(job.url+'/'+diagnosticModels[key]);$('quality-controls').append(button);}}const restore=document.createElement('button');restore.className='text-button';restore.textContent='Ver modelo';restore.onclick=()=>loadModel(job.url+'/model.glb');$('quality-controls').append(restore);}
  if(meta.paint_variant?.method==='aspect')$('parts-summary').textContent='Comparação por vista e nível. Confira as bordas e a pintura dos componentes.';
  if(meta.spare_component_paint?.experimental)$('parts-summary').textContent+=' Mapa do estepe: roxo indica a região candidata do pneu, verde o miolo frontal, laranja marca incertezas e azul identifica regiões externas ao componente.';
  if(meta.head_alignment?.surface_anchors){const anchors=meta.head_alignment.surface_anchors;if(anchors.third_view_analysis){const tracks=Object.values(anchors.third_view_analysis.tracks);const complete=tracks.filter(t=>t.observations?.length===3).length;$('parts-summary').textContent+=' Análise: '+complete+'/'+tracks.length+' olhos com três observações.';}$('parts-summary').textContent+=anchors.accepted?' Referências alinhadas para análise, sem alterar a malha.':' As referências não alinharam com a malha.';const link=document.createElement('a');link.className='text-button';link.href=job.url+'/diagnostics/anchors/surface-anchors.json';link.download='surface-anchors.json';link.textContent='↓ Relatório de correspondências';$('quality-controls').append(link);}
  if(meta.head_alignment?.surface_anchors?.joint_calibration){const calibration=meta.head_alignment.surface_anchors.joint_calibration;const complete=Object.keys(calibration.tracks||{}).length;$('parts-summary').textContent+=' Calibração cruzada: '+complete+' traços; '+(calibration.accepted?'passou nos testes, sem alterar o modelo.':'não passou; textura mantida.');const link=document.createElement('a');link.className='text-button';link.href=job.url+'/diagnostics/anchors/joint-calibration.json';link.download='joint-calibration.json';link.textContent='↓ Relatório de calibração cruzada';$('quality-controls').append(link);}
  if(meta.head_alignment?.surface_anchors?.joint_calibration?.angular_calibration){const angular=meta.head_alignment.surface_anchors.joint_calibration.angular_calibration;$('parts-summary').textContent+=' Ângulos: '+(angular.accepted?'passou nos testes, sem alterar o modelo.':'não passou; modelo mantido.');const link=document.createElement('a');link.className='text-button';link.href=job.url+'/diagnostics/anchors/angular-calibration.json';link.download='angular-calibration.json';link.textContent='↓ Relatório dos ângulos';$('quality-controls').append(link);}
  $('result').hidden=false;void inspectExport(job);$('result-name').textContent=job.name;$('download').href=job.url+'/godot-asset.zip';$('status-label').textContent='MODELO CONCLUÍDO';$('mesh-stats').replaceChildren();for(const [value,label] of [[meta.lods[0].triangles.toLocaleString('pt-BR'),'triângulos'],[(meta.lods[0].bytes/1024).toFixed(0)+' KB','GLB principal'],[meta.size_m+' m','maior dimensão'],[meta.generation_seconds+' s',meta.review_asset?'preparação da prévia':meta.reused_master?'reexportação':meta.geometry_reused_from?'refinamento (cache)':'geração local']]){const item=document.createElement('div'),strong=document.createElement('strong');strong.textContent=value;item.append(strong,document.createTextNode(label));$('mesh-stats').append(item);}$('lods').replaceChildren();meta.lods.forEach((lod,i)=>{const card=document.createElement('div');card.className='lod-card';const title=document.createElement('h4');title.textContent=i?'LOD '+i:'Principal';const count=document.createElement('p');count.textContent=lod.triangles.toLocaleString('pt-BR')+' tris';const preview=document.createElement('button');preview.className='text-button';preview.textContent='Ver';preview.onclick=()=>loadModel(job.url+'/'+lod.file);const link=document.createElement('a');link.href=job.url+'/'+lod.file;link.download=lod.file;link.textContent='↓ GLB';card.append(title,count,preview,link);
    const motion=meta.motion?.levels?.[i];
    if(motion && meta.motion.accepted){
      if(i===0&&Object.keys(meta.motion.observations||{}).length){
        const labels={arm:'braço',hand:'mão',leg:'perna',boot:'bota',bag:'bolsa','fishing rod':'vara',eye:'olho',nose:'nariz',mouth:'boca',ear:'orelha',scarf:'cachecol'};
        const info=document.createElement('p');
        info.textContent='Indícios nas vistas · '+Object.entries(meta.motion.observations).map(([key,roles])=>(labels[key]||key)+' ('+roles.length+')').join(', ');
        card.append(info);
      }
      const play=document.createElement('button');
      play.className='text-button';play.textContent='Ver movimento';
      play.onclick=()=>loadModel(job.url+'/'+motion.file,false);
      const glb=document.createElement('a');
      glb.href=job.url+'/'+motion.file;glb.download=motion.file;glb.textContent='↓ Animado · '+motion.triangles.toLocaleString('pt-BR')+' tris';
      card.append(play,glb);
    }else if(i===0 && meta.motion?.accepted===false){
      const note=document.createElement('p');note.textContent='Peças para revisão. Exportação estática preservada.';card.append(note);
    }
    $('lods').append(card);});if(!processView.hasPinnedModel||meta.paint_variant?.method==='aspect')await loadModel(job.url+'/model.glb');}
async function poll(){if(!jobId)return;try{const job=await api('/api/models/'+jobId);processView.update(job);$('cancel').disabled=!!job.cancel_requested;if(job.process&&!asset){const settings=await api('/models/'+job.id+'/request.json');await engineReady;restoreInputs(settings,job.name);$('image-info').textContent=settings.engine==='hunyuan-mv'?'Prancha da geração em andamento':'Imagem da geração em andamento';}$('progress').value=job.progress;$('progress-message').textContent=job.message;$('status-label').textContent=job.status==='failed'?'FALHA':job.status==='cancelled'?'CANCELADO':'RECONSTRUINDO';if(['completed','failed','cancelled'].includes(job.status)){jobId=null;$('cancel').hidden=true;refresh();if(job.status==='completed')await showResult(job);else toast(job.message);return;}setTimeout(poll,1500);}catch(e){$('progress-message').textContent='Sem conexão. Tentando reconectar…';setTimeout(poll,3000);}}
$('cancel').onclick=async()=>{try{await api('/api/models/'+jobId+'/cancel',{method:'POST'});$('cancel').disabled=true;}catch(e){toast(e.message);}};
$('raw-color').onclick=()=>{
  if(!viewer)return;
  const next=$('raw-color').getAttribute('aria-pressed')!=='true';
  viewer.setRaw(next);
  $('raw-color').setAttribute('aria-pressed',String(next));
};
$('wireframe').onclick=()=>{if(!viewer)return;const next=$('wireframe').getAttribute('aria-pressed')!=='true';viewer.setWire(next);$('wireframe').setAttribute('aria-pressed',String(next));};
$('pause-motion').onclick=()=>{
  if(!viewer?.mixer)return;
  const paused=viewer.mixer.timeScale===0;
  viewer.mixer.timeScale=paused?1:0;
  $('pause-motion').textContent=paused?'Pausar movimento':'Retomar movimento';
};
$('rotate').onclick=()=>{if(!viewer)return;const next=$('rotate').getAttribute('aria-pressed')!=='true';viewer.setRotate(next);$('rotate').setAttribute('aria-pressed',String(next));};$('reset-view').onclick=()=>viewer?.reset();
$('reference-view-select').onchange=()=>{if(!referenceVariants)return;const role=$('reference-view-select').value;if(role==='all'){$('reference').src=referenceVariants.sheet;$('image-info').textContent='Prancha de referência';$('reference-view').disabled=true;return;}$('reference-view').disabled=false;referenceCamera=referenceVariants.cameras[role];$('reference').src=referenceVariants.url+'/'+referenceVariants.images[role];$('image-info').textContent=$('reference-view-select').selectedOptions[0].textContent+'';viewer?.referenceView(referenceCamera);viewer?.setRotate(false);$('rotate').setAttribute('aria-pressed','false');};
$('reference-view').onclick=()=>{if(referenceCamera&&viewer){viewer.referenceView(referenceCamera);viewer.setRotate(false);$('rotate').setAttribute('aria-pressed','false');}};
function lastJobId(){
  const explicit=new URLSearchParams(location.search).get('model');
  if(explicit)return explicit;
  try{return localStorage.getItem('forma-last-job');}catch{return null;}
}
const last=lastJobId();
if(last){
  api('/api/models/'+encodeURIComponent(last)).then(async job=>{
    if(job.status==='completed')await showResult(job);
    else if(['queued','running'].includes(job.status))followJob(job);
    else if(['failed','cancelled'].includes(job.status)){processView.update(job);toast(job.message);}
  }).catch(()=>{});
}
