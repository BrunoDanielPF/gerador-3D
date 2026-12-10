const $ = id => document.getElementById(id);
let asset = null, sourceImage = null, elements = [], currentJob = null, polling = null;
const canvas = $('source'), ctx = canvas.getContext('2d');
function toast(message) { $('toast').textContent = message; $('toast').hidden = false; clearTimeout(toast.timer); toast.timer = setTimeout(() => $('toast').hidden = true, 8000); }
async function api(path, options) {
  const res = await fetch(path, options); let data;
  try { data = await res.json(); } catch { throw new Error(`Servidor respondeu ${res.status}`); }
  if (!res.ok) throw new Error(typeof data.detail === 'string' ? data.detail : 'Verifique os valores da coleção.');
  return data;
}
async function hardware() {
  try { const h = await api('/api/hardware'); $('hardware').textContent = h.cuda ? `● ${h.name.replace('NVIDIA GeForce ', '')} · ${h.vram_gb} GB` : '○ CUDA indisponível · modo fiel disponível'; $('hardware').classList.toggle('warn', !h.cuda); }
  catch { $('hardware').textContent = 'Servidor indisponível'; }
}
hardware();
function draw(selection) {
  if (!sourceImage) return;
  canvas.width = sourceImage.naturalWidth; canvas.height = sourceImage.naturalHeight;
  ctx.drawImage(sourceImage, 0, 0);
  const boxes = elements.map(e => e.box); if (selection) boxes.push(selection);
  const scale = canvas.width / Math.max(1, canvas.getBoundingClientRect().width);
  boxes.forEach((b, i) => { ctx.strokeStyle = '#b7f876'; ctx.lineWidth = 2*scale; ctx.strokeRect(b[0], b[1], b[2]-b[0], b[3]-b[1]); ctx.fillStyle = '#b7f876'; ctx.font = `${12*scale}px sans-serif`; ctx.fillText(String(i+1), b[0]+5*scale, b[1]+16*scale); });
}
function renderElements() {
  $('elements').replaceChildren();
  if (!elements.length) { const p=document.createElement('p'); p.className='muted';p.textContent='Os elementos selecionados aparecem aqui.'; $('elements').append(p); }
  elements.forEach((element, index) => {
    const row=document.createElement('div'); row.className='element';
    const thumb=document.createElement('canvas'), [x,y,r,b]=element.box; thumb.width=r-x;thumb.height=b-y;
    thumb.getContext('2d').drawImage(sourceImage,x,y,r-x,b-y,0,0,r-x,b-y);
    const image=document.createElement('img');image.src=thumb.toDataURL();image.alt=`Recorte ${index+1}`;
    const input=document.createElement('input');input.value=element.name;input.maxLength=80;input.setAttribute('aria-label',`Nome do elemento ${index+1}`);input.oninput=()=>element.name=input.value;
    const size=document.createElement('small');size.textContent=`${r-x} × ${b-y}`;
    const remove=document.createElement('button');remove.textContent='×';remove.title='Remover elemento';remove.onclick=()=>{elements.splice(index,1);renderElements();draw();};
    row.append(image,input,size,remove);$('elements').append(row);
  });
  $('element-count').textContent=`${elements.length} / 12`; refresh();
}
function refresh() {
  const movements=document.querySelectorAll('[name=motion]:checked').length;
  $('generate').disabled=!asset || !elements.length || !movements || !!currentJob;
  const count=elements.length*movements*Number($('frames').value);
  $('estimate').textContent=count ? `${elements.length} elemento(s) · ${count} quadros${$('mode').value==='gpu' ? ' · IA pode levar vários minutos' : ''}` : 'Selecione um elemento e um movimento para começar';
}
async function upload(file) {
  if (!file) return;
  if (currentJob) return toast('Aguarde a geração atual antes de trocar a referência.');
  try {
    const form = new FormData(); form.append('file',file);
    const nextAsset=await api('/api/assets',{method:'POST',body:form});
    const image = new Image(); image.src=nextAsset.url; await image.decode();
    asset=nextAsset;sourceImage=image;elements=[];
    $('empty').hidden=true;canvas.hidden=false;$('detect').disabled=false;
    $('dimensions').textContent=`${file.name} · ${asset.width} × ${asset.height}`;
    // A full-image selection is ready immediately and can be replaced by crop/detection.
    elements.push({name:'Elemento 1',box:[0,0,asset.width,asset.height]});renderElements();draw();
  } catch (error) { toast(error.message); }
}
$('file').onchange=e=>upload(e.target.files[0]);
const zone=$('dropzone');zone.ondragover=e=>{e.preventDefault();zone.classList.add('dragging');};zone.ondragleave=()=>zone.classList.remove('dragging');zone.ondrop=e=>{e.preventDefault();zone.classList.remove('dragging');upload(e.dataTransfer.files[0]);};
let start = null;
function point(event) { const rect=canvas.getBoundingClientRect();return [Math.max(0,Math.min(canvas.width,Math.round((event.clientX-rect.left)*canvas.width/rect.width))),Math.max(0,Math.min(canvas.height,Math.round((event.clientY-rect.top)*canvas.height/rect.height)))]; }
function box(a,b) {return [Math.min(a[0],b[0]),Math.min(a[1],b[1]),Math.max(a[0],b[0]),Math.max(a[1],b[1])];}
canvas.onpointerdown=e=>{if(currentJob)return;start=point(e);canvas.setPointerCapture(e.pointerId);};
canvas.onpointermove=e=>{if(start)draw(box(start,point(e)));};
canvas.onpointerup=e=>{
  if(!start)return;const bounds=box(start,point(e));start=null;
  if(bounds[2]-bounds[0]<4||bounds[3]-bounds[1]<4){draw();return;}
  if(elements.length===1&&elements[0].box.join(',')===[0,0,asset.width,asset.height].join(','))elements=[];
  if(elements.length>=12){toast('A coleção aceita até 12 elementos por vez.');draw();return;}
  elements.push({name:`Elemento ${elements.length+1}`,box:bounds});renderElements();draw();
};
canvas.onpointercancel=()=>{start=null;draw();};
$('detect').onclick=async()=>{
  if(currentJob)return;
  try { $('detect').disabled=true; const result=await api(`/api/assets/${asset.id}/elements?tolerance=${$('tolerance').value}`);
    if(!result.boxes.length) return toast('Nenhuma região encontrada. Faça o recorte manual ou ajuste a tolerância.');
    elements=result.boxes.slice(0,12).map((b,i)=>({name:`Elemento ${i+1}`,box:b}));renderElements();draw();
  }catch(e){toast(e.message);}finally{$('detect').disabled=false;}
};
$('mode').onchange=()=>{const gpu=$('mode').value==='gpu';$('mode-help').textContent=gpu?'Refina cores e detalhes na GPU. Mantém a silhueta, mas pode variar entre quadros; não sintetiza novas poses.':'Preserva o desenho. Anima o recorte com transformações, sem inventar novas poses.'; $('advanced').open=gpu;refresh();};
for(const id of ['tolerance','strength']) $(id).oninput=()=>$(id+'-value').value=$(id).value;
$('fidelity').oninput=()=>$('fidelity-value').value=Math.round(+$('fidelity').value*100)+'%';
document.querySelectorAll('[name=motion],#frames').forEach(el=>el.onchange=refresh);
$('generate').onclick=async()=>{
  try {
    if(elements.some(e=>!e.name.trim()))return toast('Dê um nome a cada elemento.');
    const payload={asset_id:asset.id,elements:structuredClone(elements),motions:[...document.querySelectorAll('[name=motion]:checked')].map(e=>e.value),mode:$('mode').value,size:+$('size').value,colors:+$('colors').value,frames:+$('frames').value,fps:+$('fps').value,remove_bg:$('remove-bg').checked,tolerance:+$('tolerance').value,prompt:$('prompt').value,seed:+$('seed').value,strength:+$('strength').value,fidelity:+$('fidelity').value,steps:+$('steps').value};
    $('generate').disabled=true;
    const job=await api('/api/jobs',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(payload)});
    currentJob=job.id;localStorage.setItem('sprite-last-job',job.id);$('progress-section').hidden=false;$('cancel').hidden=false;$('cancel').disabled=false;refresh();poll();
  }catch(e){toast(e.message);refresh();}
};
async function poll(){
  try {const job=await api(`/api/jobs/${currentJob}`);$('progress').value=job.progress;$('progress-message').textContent=job.message;$('result-status').textContent=job.status==='completed'?'COLEÇÃO PRONTA':job.status==='failed'?'FALHA NA GERAÇÃO':job.status==='cancelled'?'CANCELADO':'GERANDO';
    if(['completed','failed','cancelled'].includes(job.status)) {if(job.status==='completed')renderResults(job.results,job.download);else toast(job.message);currentJob=null;$('cancel').hidden=true;refresh();hardware();return;}
    polling=setTimeout(poll,1200);
  } catch(e){$('progress-message').textContent='Conexão interrompida. Tentando reconectar…';polling=setTimeout(poll,3000);}
}
$('cancel').onclick=async()=>{try{await api(`/api/jobs/${currentJob}/cancel`,{method:'POST'});$('cancel').disabled=true;}catch(e){toast(e.message);}};
function renderResults(results,download){
  $('results').replaceChildren();
  if(download){const all=document.createElement('a');all.href=download;all.download='collection.zip';all.className='button small';all.textContent='↓ Baixar coleção completa · ZIP';$('results').append(all);}
  for(const result of results){const card=document.createElement('article');card.className='result-card';
    const preview=document.createElement('img');preview.src=result.path+'/preview.gif';preview.alt=`Animação de ${result.name}`;
    const body=document.createElement('div'),title=document.createElement('h3');title.textContent=result.name;
    const info=document.createElement('p');info.className='hint';info.textContent=`${result.metadata.frameWidth} × ${result.metadata.frameHeight} px · ${Object.keys(result.metadata.animations).length} movimentos · ${result.metadata.fps} FPS`;
    const sheet=document.createElement('img');sheet.className='sheet';sheet.src=result.path+'/spritesheet.png';sheet.alt=`Sprite sheet de ${result.name}`;
    const links=document.createElement('div');links.className='exports';
    for(const [file,text] of [['collection.zip','↓ Coleção ZIP'],['spritesheet.png','Sprite sheet PNG'],['metadata.json','Metadados JSON']]){const a=document.createElement('a');a.href=result.path+'/'+file;a.textContent=text;a.download=file;a.className='button small';links.append(a);}
    body.append(title,info,sheet,links);card.append(preview,body);$('results').append(card);
  }
}
$('example').onclick=()=>{
  const c=document.createElement('canvas');c.width=160;c.height=128;const g=c.getContext('2d');g.fillStyle='#f0e8da';g.fillRect(0,0,160,128);
  // Hand-drawn example artwork, not an AI-generated result.
  const rect=(color,x,y,w,h)=>{g.fillStyle=color;g.fillRect(x,y,w,h);};
  rect('#302d46',30,28,28,8);rect('#302d46',26,36,36,32);rect('#b8a0ff',30,36,28,24);rect('#e6c79b',34,44,20,12);rect('#302d46',46,44,4,4);rect('#655799',30,64,28,24);rect('#b8a0ff',26,68,8,16);rect('#b8a0ff',54,68,8,16);rect('#302d46',30,88,12,12);rect('#302d46',46,88,12,12);rect('#b7f876',62,52,4,40);rect('#e4ffc3',62,44,4,12);
  rect('#254c39',104,64,24,8);rect('#254c39',100,72,32,24);rect('#80c878',104,72,24,16);rect('#302d46',108,76,4,4);rect('#302d46',120,76,4,4);rect('#b7f876',108,68,12,8);
  c.toBlob(blob=>upload(new File([blob],'exemplo-pixel-art.png',{type:'image/png'})));
};
const last=new URLSearchParams(location.search).get('job')||localStorage.getItem('sprite-last-job');if(last){api('/api/jobs/'+last).then(job=>{if(job.status==='completed'){renderResults(job.results,job.download);$('result-status').textContent='COLEÇÃO PRONTA';}else if(['running','queued'].includes(job.status)){currentJob=job.id;$('progress-section').hidden=false;refresh();poll();}}).catch(()=>localStorage.removeItem('sprite-last-job'));}
