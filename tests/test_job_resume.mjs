import { readFileSync } from 'node:fs';
import assert from 'node:assert/strict';
import test from 'node:test';
import vm from 'node:vm';

const source=readFileSync(new URL('../web/model.js',import.meta.url),'utf8').replace(/^import .*;\r?$/gm,'');
const state=new Map();

test('experimental openings are opt-in and restricted to the selected project', async()=>{
  const run=(p,active=true)=>vm.runInContext(`paintResult({id:'A',url:'/models/A',paint_available:true,openings_available:${active},metadata:{}})`,p.context);
  const first=await page('http://localhost:8766/?model=A');
  assert.equal((await run(first)).url,'/models/A');
  const trial=await page(first.el('openings-link').href);
  assert.equal((await run(trial)).url,'/models/A/openings');
  assert.match(trial.el('paint-label').textContent,/experimental/);
  assert.equal(trial.el('paint-link').href,'http://localhost:8766/?model=A');
  assert.equal((await run(await page(trial.el('openings-link').href))).url,'/models/A/paint');
  assert.equal((await run(trial,false)).url,'/models/A');
  assert.equal((await run(await page('http://localhost:8766/?model=B&paint=openings'))).url,'/models/A');
});

test('alternate paint requires an explicit choice confined to one project',async()=>{
  state.clear();
  const run=p=>vm.runInContext("paintResult({id:'A',url:'/models/A',paint_available:true,metadata:{}})",p.context);
  const original=await page('http://localhost:8766/?model=A');
  assert.equal((await run(original)).url,'/models/A');
  const alt=await page(original.el('paint-link').href);
  assert.equal((await run(alt)).url,'/models/A/paint');
  assert.match(alt.el('paint-note').textContent,/experimental/);
  assert.equal(alt.el('paint-link').href,'http://localhost:8766/?model=A');
  vm.runInContext("rememberJob('B')",alt.context);
  assert.equal(alt.url().search,'?model=B');
});

async function page(initial, {cancelRequested=false, sheet={ready:true,roles:[]},capabilities={}}={}){
  let url=new URL(initial);
  const elements=new Map(), requests=[];
  const el=id=>{
    if(!elements.has(id))elements.set(id,{value:'',hidden:false,checked:false,classList:{toggle(){}},parentElement:{},setAttribute(){},removeAttribute(key){delete this[key];}});
    return elements.get(id);
  };
  el('engine').value='triposr';
  el('name').value='New model';
  el('cancel').hidden=true;
  el('progress-section').hidden=true;
  const fetch=async(path,options)=>{
    requests.push([path,options?.method,options?.body]);
    let data={};
    if(path==='/api/models/engine')data=await capabilities;
    if(path==='/api/models')data={id:'B',status:'queued'};
    if(path==='/api/models/A')data={id:'A',status:'failed',message:'Previous attempt'};
    if(path==='/api/models/B')data={id:'B',status:'running',progress:25,cancel_requested:cancelRequested};
    if(path.endsWith('/cancel'))data={id:'B',status:'running',cancel_requested:true};
    return {ok:true,json:async()=>data};
  };
  const sandbox={
    document:{getElementById:el,querySelectorAll:()=>[]},
    ModelViewer:class{},ProcessView:class{update(){}},
    ReferenceSheetCheck:class{get ready(){return sheet.ready;}get roles(){return sheet.roles;}setActive(){}setVehicle(value){this.vehicle=value;}setSource(){}},
    URL,URLSearchParams,fetch,
    location:{get href(){return url.href;},get search(){return url.search;}},
    history:{replaceState(_state,_title,next){url=new URL(next,url);}},
    localStorage:{getItem:key=>state.get(key),setItem:(key,value)=>state.set(key,value)},
    setTimeout(){},clearTimeout(){},
  };
  const context=vm.createContext(sandbox);
  vm.runInContext(source,context);
  await new Promise(setImmediate);
  return {context,el,requests,url:()=>url};
}

test('the new job replaces the old link and resumes controls after refresh',async()=>{
  state.clear();
  const first=await page('http://localhost:8765/?model=A&keep=1');
  await vm.runInContext("asset={id:'test'}; $('generate').onclick()",first.context);
  assert.equal(first.url().searchParams.get('model'),'B');
  assert.equal(first.url().searchParams.get('keep'),'1');
  assert.equal(state.get('forma-last-job'),'B');
  const reopened=await page(first.url().href);
  assert(!reopened.requests.some(([path])=>path==='/api/models/A'));
  assert(reopened.requests.some(([path])=>path==='/api/models/B'));
  assert.equal(reopened.el('progress').value,25);
  assert.equal(reopened.el('progress-section').hidden,false);
  assert.equal(reopened.el('cancel').hidden,false);
  assert.equal(reopened.el('cancel').disabled,false);
  await reopened.el('cancel').onclick();
  assert(reopened.requests.some(([path,method])=>path==='/api/models/B/cancel'&&method==='POST'));
  const cancelling=await page(first.url().href,{cancelRequested:true});
  assert.equal(cancelling.el('cancel').disabled,true);
});

test('multiview requires confirmation and submits the chosen cell order',async()=>{
  state.clear();
  const roles=['left','front_left','front','back_left','back','back_right','right','front_right'];
  const sheet={ready:false,roles};
  const p=await page('http://localhost:8765/',{sheet});
  p.el('engine').value='hunyuan-mv';
  await vm.runInContext("asset={id:'test'}; refresh(); $('generate').onclick()",p.context);
  assert.equal(p.el('generate').disabled,true);
  assert(!p.requests.some(([path,method])=>path==='/api/models'&&method==='POST'));
  sheet.ready=true;
  await vm.runInContext("refresh(); $('generate').onclick()",p.context);
  const req=p.requests.find(([path,method])=>path==='/api/models'&&method==='POST');
  assert.deepEqual(JSON.parse(req[2]).reference_roles,roles);
});


test('detail options follow server capability and reject incompatible UI combinations',async()=>{
  state.clear();
  const p=await page('http://localhost:8765/',{capabilities:{part_refinement_available:true,region_refinement_available:true,normal_maps_available:true,wheel_paint_available:true,thin_parts_available:true,precise_visibility_available:true,local_paint_completion_available:true}});
  p.el('engine').value='hunyuan-mv';p.el('export-mode').value='game';p.el('regular-wheels').checked=true;
  vm.runInContext('updateEngineMode()',p.context);
  assert.equal(p.el('normal-maps').disabled,false);assert.equal(p.el('wheel-paint').disabled,false);
  p.el('normal-maps').checked=true;p.el('wheel-paint').checked=true;p.el('preserve-thin-parts').checked=true;p.el('precise-visibility').checked=true;vm.runInContext('updateEngineMode()',p.context);p.el('local-paint-completion').checked=true;
  await vm.runInContext("asset={id:'test'}; $('generate').onclick()",p.context);
  const payload=JSON.parse(p.requests.find(([path,method])=>path==='/api/models'&&method==='POST')[2]);
  assert.equal(payload.normal_maps,true);assert.equal(payload.wheel_paint,true);assert.equal(payload.preserve_thin_parts,true);assert.equal(payload.precise_visibility,true);assert.equal(payload.local_paint_completion,true);
  p.el('precise-visibility').checked=false;p.el('precise-visibility').onchange();assert.equal(p.el('local-paint-completion').disabled,true);assert.equal(p.el('local-paint-completion').checked,false);
  p.el('flat').checked=true;p.el('flat').onchange();
  assert.equal(p.el('normal-maps').disabled,true);assert.equal(p.el('normal-maps').checked,false);
  p.el('regular-wheels').checked=false;p.el('regular-wheels').onchange();
  assert.equal(p.el('wheel-paint').disabled,true);assert.equal(p.el('wheel-paint').checked,false);
  const old=await page('http://localhost:8765/');old.el('engine').value='hunyuan-mv';
  vm.runInContext('updateEngineMode()',old.context);
  assert.equal(old.el('normal-maps').disabled,true);assert.equal(old.el('wheel-paint').disabled,true);assert.equal(old.el('preserve-thin-parts').disabled,true);assert.equal(old.el('precise-visibility').disabled,true);assert.equal(old.el('local-paint-completion').disabled,true);
});

test('whole turnaround opens with the fitted 3D camera; selecting a view retains reference alignment',async()=>{
  state.clear();const p=await page('http://localhost:8765/');
  await vm.runInContext("var alignments=0;viewer={load:async()=>{},setRotate:()=>{},referenceView:()=>alignments++};referenceCamera={position:[3,0,0]};referenceVariants={};$('reference-view-select').value='all';loadModel('/model.glb')",p.context);
  assert.equal(vm.runInContext('alignments',p.context),0);
  await vm.runInContext("$('reference-view-select').value='back';loadModel('/model.glb')",p.context);
  assert.equal(vm.runInContext('alignments',p.context),1);
  await vm.runInContext("referenceVariants=null;loadModel('/model.glb')",p.context);
  assert.equal(vm.runInContext('alignments',p.context),2);
});

test('saved completion stays checked while server capabilities are still pending',async()=>{
  state.clear();const p=await page('http://localhost:8765/');
  p.el('engine').value='hunyuan-mv';p.el('precise-visibility').checked=true;p.el('local-paint-completion').checked=true;
  vm.runInContext('updateEngineMode()',p.context);
  assert.equal(p.el('local-paint-completion').checked,true);assert.equal(p.el('local-paint-completion').disabled,true);
  vm.runInContext('supportsPreciseVisibility=true;supportsLocalPaint=true;updateEngineMode()',p.context);
  assert.equal(p.el('local-paint-completion').checked,true);assert.equal(p.el('local-paint-completion').disabled,false);
});

test('head evaluation is explicit and requires regional head evidence and server support',async()=>{
  state.clear();const p=await page('http://localhost:8765/',{capabilities:{head_quality_cycle_available:true,region_refinement_available:true}});
  p.el('engine').value='hunyuan-mv';p.el('coherent-parts').checked=true;p.el('segmented-head').checked=true;p.el('head-quality-cycle').checked=true;
  vm.runInContext('updateEngineMode();asset={id:"head"};',p.context);
  assert.equal(p.el('head-quality-cycle').disabled,false);
  await vm.runInContext("$('generate').onclick()",p.context);
  const payload=JSON.parse(p.requests.find(([path,method])=>path==='/api/models'&&method==='POST')[2]);assert.equal(payload.head_quality_cycle,true);
  p.el('segmented-head').checked=false;p.el('segmented-head').onchange();assert.equal(p.el('head-quality-cycle').disabled,true);
});


test('dense output is the default and cannot send hidden geometry optimization flags',async()=>{
  state.clear();const p=await page('http://localhost:8765/',{capabilities:{part_refinement_available:true,thin_parts_available:true}});
  p.el('engine').value='hunyuan-mv';p.el('flat').checked=true;p.el('regular-wheels').checked=true;p.el('preserve-thin-parts').checked=true;
  vm.runInContext('updateEngineMode()',p.context);
  assert.equal(p.el('game-options').hidden,true);assert.equal(p.el('triangles').disabled,true);assert.equal(p.el('flat').checked,false);
  await vm.runInContext("asset={id:'dense'};$('generate').onclick()",p.context);
  const payload=JSON.parse(p.requests.find(([path,method])=>path==='/api/models'&&method==='POST')[2]);
  assert.equal(payload.export_mode,'faithful');assert.equal(payload.flat,false);assert.equal(payload.regular_wheels,false);assert.equal(payload.preserve_thin_parts,false);
});

test('game optimization requires explicit selection and engine changes keep the chosen budget',async()=>{
  state.clear();const p=await page('http://localhost:8765/');p.el('export-mode').value='game';p.el('triangles').value='2300';p.el('engine').value='hunyuan-mv';
  vm.runInContext('updateEngineMode(true)',p.context);
  assert.equal(p.el('game-options').hidden,false);assert.equal(p.el('triangles').disabled,false);assert.equal(p.el('triangles').value,'2300');
  await vm.runInContext("asset={id:'game'};$('generate').onclick()",p.context);
  const payload=JSON.parse(p.requests.find(([path,method])=>path==='/api/models'&&method==='POST')[2]);assert.equal(payload.export_mode,'game');assert.equal(payload.triangles,2300);
});

test('topology option requires game multiview and excludes competing reducers',async()=>{
  state.clear();
  const p=await page('http://localhost:8765/',{capabilities:{topology_available:true,thin_parts_available:true,part_refinement_available:true}});
  p.el('engine').value='hunyuan-mv';
  p.el('export-mode').value='game';
  const refresh=()=>vm.runInContext('updateEngineMode()',p.context);
  refresh();
  assert.equal(p.el('preserve-topology').disabled,false);
  for (const id of ['regular-wheels','preserve-thin-parts']){
    p.el('preserve-topology').checked=true;
    p.el(id).checked=true;
    refresh();
    assert.equal(p.el('preserve-topology').disabled,true);
    assert.equal(p.el('preserve-topology').checked,false);
    p.el(id).checked=false;
    refresh();
  }
  p.el('preserve-topology').checked=true;
  await vm.runInContext("asset={id:'test'}; $('generate').onclick()",p.context);
  const payload=JSON.parse(p.requests.find(([path,method])=>path==='/api/models'&&method==='POST')[2]);
  assert.equal(payload.preserve_topology,true);
  p.el('export-mode').value='faithful';
  refresh();
  assert.equal(p.el('preserve-topology').disabled,true);
});

test('motion export is opt-in, compatible with topology and disabled on conflicting settings',async()=>{
  state.clear();
  const p=await page('http://localhost:8765/',{capabilities:{topology_available:true,part_refinement_available:true,normal_maps_available:true}});
  const refresh=()=>vm.runInContext('updateEngineMode()',p.context);
  p.el('engine').value='hunyuan-mv';
  p.el('export-mode').value='game';
  refresh();
  assert.equal(p.el('animated-parts').checked,false);
  for(const id of ['flat','regular-wheels','normal-maps']){
    p.el('animated-parts').checked=true;
    p.el(id).checked=true;
    refresh();
    assert.equal(p.el('animated-parts').disabled,true);
    assert.equal(p.el('animated-parts').checked,false);
    p.el(id).checked=false;
    refresh();
  }
  p.el('preserve-topology').checked=true;
  p.el('animated-parts').checked=true;
  await vm.runInContext("asset={id:'test'}; $('generate').onclick()",p.context);
  const payload=JSON.parse(p.requests.find(([path,method])=>path==='/api/models'&&method==='POST')[2]);
  assert.equal(payload.animated_parts,true);
  p.el('export-mode').value='faithful';
  refresh();
  assert.equal(p.el('animated-parts').checked,false);
});

test('facial ownership and full UV resolution only travel with compatible modes',async()=>{
  state.clear();
  const p=await page('http://localhost:8765/');
  const refresh=()=>vm.runInContext('updateEngineMode()',p.context);
  p.el('engine').value='hunyuan-mv';
  p.el('export-mode').value='game';
  refresh();
  for (const key of ['frontal-owner','full-lod-texture','head-details','regional-head','wheel-atlas']){
    assert.equal(p.el(key).disabled,false);
    assert.equal(p.el(key).checked,false);
    p.el(key).checked=true;
  }
  await vm.runInContext("asset={id:'test'}; $('generate').onclick()",p.context);
  const body=JSON.parse(p.requests.find(([path,method])=>path==='/api/models'&&method==='POST')[2]);
  assert.equal(body.head_details,true);
  assert.equal(body.regional_head,true);
  assert.equal(body.wheel_atlas,true);
  p.el('regular-wheels').checked=true;
  refresh();
  assert.equal(p.el('wheel-atlas').checked,false);
  assert.equal(body.frontal_owner,true);
  assert.equal(body.full_lod_texture,true);
  p.el('export-mode').value='faithful';
  refresh();
  assert.equal(p.el('head-details').checked,false);
  assert.equal(p.el('full-lod-texture').checked,false);
  p.el('engine').value='triposr';
  refresh();
  assert.equal(p.el('frontal-owner').checked,false);
});

for(const vehicle of [false,true])test('audit preset posts production parameters, vehicle='+vehicle,async()=>{
  state.clear();
  const p=await page('http://localhost:8765/',{capabilities:{topology_available:true,part_refinement_available:true}});
  for(const key of ['flat','normal-maps','regular-wheels','coherent-parts','segmented-head','preserve-thin-parts'])p.el(key).checked=true;
  p.el(vehicle?'audit-vehicle':'audit-character').onclick();
  assert.equal(vm.runInContext('sheetCheck.vehicle',p.context),vehicle);
  await vm.runInContext("asset={id:'test'}; $('generate').onclick()",p.context);
  const body=JSON.parse(p.requests.find(([path,method])=>path==='/api/models'&&method==='POST')[2]);
  assert.equal(body.wheel_atlas,vehicle);
  assert.equal(body.adaptive_paint,false);
  assert.equal(body.part_geometry,false);
  assert.equal(body.export_mode,'game');
  assert.equal(body.engine,'hunyuan-mv');
  assert.equal(body.triangles,12000);
  assert.equal(body.texture_resolution,1024);
  assert.equal(body.resolution,256);
  for(const key of ['regional_projection','head_details','regional_head','frontal_owner','full_lod_texture','animated_parts','preserve_topology'])assert.equal(body[key],true,key);
  for(const key of ['coherent_parts','segmented_head','normal_maps','regular_wheels','flat','preserve_thin_parts'])assert.equal(body[key],false,key);
});
test('adaptive paint is opt-in and depends on regional projection',async()=>{
  state.clear();
  const p=await page('http://localhost:8765/',{capabilities:{topology_available:true,part_refinement_available:true}});
  p.el('audit-character').onclick();
  p.el('adaptive-paint').checked=true;
  assert.equal(p.el('body-seams').checked,false);
  p.el('body-seams').checked=true;
  assert.equal(p.el('diagonal-views').checked,false);
  p.el('diagonal-views').checked=true;
  assert.equal(p.el('passenger-motion').checked,false);
  p.el('passenger-motion').checked=true;
  p.el('part-geometry').checked=true;
  await vm.runInContext("asset={id:'test'}; $('generate').onclick()",p.context);
  const body=JSON.parse(p.requests.find(([path,method])=>path==='/api/models'&&method==='POST')[2]);
  assert.equal(body.adaptive_paint,true);
  assert.equal(body.body_seams,true);
  assert.equal(body.diagonal_views,true);
  assert.equal(body.passenger_motion,true);
  p.el('animated-parts').checked=false;
  p.el('animated-parts').onchange();
  assert.equal(p.el('passenger-motion').disabled,true);
  assert.equal(p.el('passenger-motion').checked,false);
  assert.equal(body.part_geometry,true);
  p.el('regional-projection').checked=false;
  p.el('regional-projection').onchange();
  assert.equal(p.el('adaptive-paint').checked,false);
  assert.equal(p.el('adaptive-paint').disabled,true);
  assert.equal(p.el('body-seams').checked,false);
  assert.equal(p.el('body-seams').disabled,true);
  assert.equal(p.el('diagonal-views').checked,false);
  assert.equal(p.el('diagonal-views').disabled,true);
  assert.equal(p.el('part-geometry').checked,true);
  p.el('head-details').checked=false;
  p.el('head-details').onchange();
  assert.equal(p.el('part-geometry').checked,false);
});
test('legacy multiview game output retains its reduction mode',async()=>{
  const p=await page('http://localhost:8765/');
  assert.equal(vm.runInContext("outputMode({engine:'hunyuan-mv',triangles:8000})",p.context),'game');
  assert.equal(vm.runInContext("outputMode({engine:'hunyuan-mv',triangles:8000,export_mode:'faithful'})",p.context),'faithful');
});

test('saved animation and topology wait for engine capabilities',async()=>{
  state.clear();
  let resolveEngine;
  const capabilities=new Promise(resolve=>{resolveEngine=resolve});
  const p=await page('http://localhost:8765/',{capabilities});
  p.context.ComparisonView=class{setJob(){}};
  vm.runInContext('inspectExport=()=>{};loadModel=async()=>{}',p.context);
  p.el('mesh-stats').append=p.el('lods').append=()=>{};
  p.el('result').hidden=true;
  p.context.document.createTextNode=text=>text;
  p.context.document.createElement=()=>({append(){},classList:{toggle(){}}});
  for(const key of ['quality-controls','mesh-stats','lods'])p.el(key).replaceChildren=()=>{};
  const pending=vm.runInContext(`showResult({id:'X',name:'test',metadata:{
    settings:{asset_id:'A',engine:'hunyuan-mv',export_mode:'game',animated_parts:true,preserve_topology:true},
    lods:[{triangles:12000,bytes:1000}],colors:'UV'
  }})`,p.context);
  await new Promise(setImmediate);
  assert.equal(p.el('animated-parts').checked,false);
  resolveEngine({part_refinement_available:true,topology_available:true});
  await pending;
  assert.equal(p.el('animated-parts').checked,true);
  assert.equal(p.el('preserve-topology').checked,true);
});

test('protected detail trial is opt-in and isolated by model',async()=>{
  const run=p=>vm.runInContext("paintResult({id:'A',url:'/models/A',detail_available:true,metadata:{}})",p.context);
  const p=await page('http://localhost:8766/?model=A');
  assert.equal((await run(p)).url,'/models/A');
  const trial=await page(p.el('detail-link').href);
  assert.equal((await run(trial)).url,'/models/A/detail');
  assert.match(trial.el('paint-label').textContent,/experimental/);
  assert.equal(trial.el('paint-link').href,'http://localhost:8766/?model=A');
  assert.equal((await run(await page('http://localhost:8766/?model=B&paint=detail'))).url,'/models/A');
});
test('vehicle profile alone never requests extra projection',async()=>{
  state.clear();
  const p=await page('http://localhost:8765/',{capabilities:{detail_trial_available:true,topology_available:true,part_refinement_available:true}});
  p.el('audit-vehicle').onclick();
  assert.equal(p.el('detail-controls').hidden,false);
  assert.equal(p.el('detail-trial').checked,false);
  p.el('detail-trial').checked=true;
  p.el('audit-character').onclick();
  assert.equal(p.el('detail-controls').hidden,true);
  assert.equal(p.el('detail-trial').checked,false);
});

test('selective fill is optional, scoped to the project and links back to both versions',async()=>{
  const run=(p,available=true)=>vm.runInContext(`paintResult({id:'A',url:'/models/A',paint_available:true,selective_available:${available},metadata:{}})`,p.context);
  const first=await page('http://localhost:8766/?model=A');
  assert.equal((await run(first)).url,'/models/A');
  const selected=await page(first.el('selective-link').href);
  assert.equal((await run(selected)).url,'/models/A/selective');
  assert.match(selected.el('paint-label').textContent,/seletiva/);
  assert.equal(selected.el('paint-link').href,'http://localhost:8766/?model=A');
  assert.equal((await run(await page(selected.el('selective-link').href))).url,'/models/A/paint');
  assert.equal((await run(selected,false)).url,'/models/A');
  assert.equal((await run(await page('http://localhost:8766/?model=B&paint=selective'))).url,'/models/A');
});

test('parallel comparison requires an available export for this project',async()=>{
  const run=(p,available=true)=>vm.runInContext(`paintResult({id:'A',url:'/models/A',parallel_available:${available},metadata:{}})`,p.context);
  const first=await page('http://localhost:8766/?model=A');
  assert.equal((await run(first)).url,'/models/A');
  const selected=await page(first.el('parallel-link').href);
  assert.equal((await run(selected)).url,'/models/A/parallel');
  assert.match(selected.el('paint-label').textContent,/paralela/);
  assert.equal(selected.el('paint-link').href,'http://localhost:8766/?model=A');
  assert.equal((await run(selected,false)).url,'/models/A');
  assert.equal((await run(await page('http://localhost:8766/?model=B&paint=parallel'))).url,'/models/A');
});

test('interior warning takes priority over generic paint approval',async()=>{
  const p=await page('http://localhost:8766/?model=A&paint=parallel');
  const text=async levels=>{
    p.context.fetch=async()=>({ok:true,json:async()=>({paint_variant:{approved:true,levels:levels.map(status=>({wheel_interior:{status}}))}})});
    await vm.runInContext("paintResult({id:'A',url:'/models/A',parallel_available:true,metadata:{}})",p.context);
    return p.el('paint-note').textContent;
  };
  const warning=await text(['changed','unverified','changed']);
  assert.match(warning,/rodas mudou nos níveis 1, 3/);
  assert.match(warning,/verificar o interior das rodas no nível 2/);
  assert.doesNotMatch(warning,/passaram/);
  assert.match(await text(['stable','stable','stable']),/oito vistas/);
});

test('aspect comparison requires an available export for this project',async()=>{
  const run=(p,available=true)=>vm.runInContext(`paintResult({id:'A',url:'/models/A',aspect_available:${available},metadata:{}})`,p.context);
  const first=await page('http://localhost:8766/?model=A');
  assert.equal((await run(first)).url,'/models/A');
  const selected=await page(first.el('aspect-link').href);
  assert.equal((await run(selected)).url,'/models/A/aspect');
  assert.match(selected.el('paint-label').textContent,/experimental/);
  assert.equal(selected.el('paint-link').href,'http://localhost:8766/?model=A');
  assert.equal((await run(selected,false)).url,'/models/A');
  assert.equal((await run(await page('http://localhost:8766/?model=B&paint=aspect'))).url,'/models/A');
});

test('eye inspection follows only the original model with a report',async()=>{
  const p=await page('http://localhost:8766/?model=A');
  const run=job=>vm.runInContext(`eyeReview(${JSON.stringify(job)})`,p.context);
  const job={id:'A',url:'/models/A',eye_review:true};
  run(job);
  assert.equal(p.el('eye-review').hidden,false);
  assert.equal(p.el('eye-crops').src,'/models/A/eye-review.png');
  assert.equal(p.el('eye-enlarge').href,p.el('eye-crops').src);
  for(const other of [{...job,url:'/models/A/aspect'},{id:'B',url:'/models/B'}]){
    run(job);
    run(other);
    assert.equal(p.el('eye-review').hidden,true);
    assert.equal(p.el('eye-crops').src,undefined);
    assert.equal(p.el('eye-enlarge').href,undefined);
  }
});

test('silhouette comparison is independent of drawn eye detection',async()=>{
  const p=await page('http://localhost:8766/?model=B');
  const run=job=>vm.runInContext(`eyeReview(${JSON.stringify(job)})`,p.context);
  const job={id:'B',url:'/models/B',pose_review:true};
  run(job);
  assert.equal(p.el('pose-review').hidden,false);
  assert.equal(p.el('eye-review').hidden,true);
  assert.equal(p.el('pose-crops').src,'/models/B/pose-review.png');
  assert.equal(p.el('pose-enlarge').href,p.el('pose-crops').src);
  run({...job,url:'/models/B/parallel'});
  assert.equal(p.el('pose-review').hidden,true);
  assert.equal(p.el('pose-crops').src,undefined);
  assert.equal(p.el('pose-enlarge').href,undefined);
});

test('arc alternatives do not follow the user to another model',async()=>{
  const p=await page('http://localhost:8766/?model=B');
  const run=job=>vm.runInContext(`eyeReview(${JSON.stringify(job)})`,p.context);
  run({id:'B',url:'/models/B',eye_review:true,arc_review:true,eye_alternative:true,forehead_alternative:true});
  assert.equal(p.el('forehead-download').href,'/models/B/forehead-alternative.glb');
  assert.equal(p.el('arc-download').href,'/models/B/eye-alternative.glb');
  assert.equal(p.el('arc-review').hidden,false);
  assert.equal(p.el('arc-crops').src,'/models/B/arc-review.png');
  run({id:'C',url:'/models/C',eye_review:true});
  assert.equal(p.el('arc-review').hidden,true);
  assert.equal(p.el('arc-crops').src,undefined);
  assert.equal(p.el('arc-enlarge').href,undefined);
  assert.equal(p.el('forehead-download').hidden,true);
  assert.equal(p.el('forehead-download').href,undefined);
  assert.equal(p.el('arc-download').hidden,true);
  assert.equal(p.el('arc-download').href,undefined);
});
