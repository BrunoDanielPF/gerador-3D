const VIEWS = [
  ['front', 'Frente'], ['front_left', 'Frente 3/4 esquerda'], ['left', 'Lateral esquerda'],
  ['back_left', 'Traseira 3/4 esquerda'], ['back', 'Traseira'], ['back_right', 'Traseira 3/4 direita'],
  ['right', 'Lateral direita'], ['front_right', 'Frente 3/4 direita'],
];
const defaults = () => VIEWS.map(([key]) => key);
// Estimate a silhouette from a light sheet without counting gridlines or faint shadows.
export function aspect({data, width, height}) {
  if (width < 32 || height < 32 || data.length !== width * height * 4) return null;
  const rows = new Uint32Array(height), cols = new Uint32Array(width);
  let area = 0;
  for (let y = 3; y < height - 3; y++) {
    for (let x = 3; x < width - 3; x++) {
      const p = 4 * (y * width + x);
      if (data[p+3] < 160 || Math.min(data[p], data[p+1], data[p+2]) > 222) continue;
      rows[y]++; cols[x]++; area++;
    }
  }
  if (area < width * height * .03 || area > width * height * .75) return null;
  function span(bins) {
    const threshold = Math.max(3, Math.max(...bins) * .06);
    const first = bins.findIndex(value => value >= threshold);
    let last = bins.length - 1;
    while (last >= 0 && bins[last] < threshold) last--;
    return first < 0 ? 0 : last - first + 1;
  }
  const w = span(cols), h = span(rows);
  return Math.min(w,h) >= 12 ? w/h : null;
}

export function sideFirst(ratios, mapping) {
  const [front,back,left,right] = ['front','back','left','right'].map(role => ratios[mapping.indexOf(role)]);
  if (![front,back,left,right].every(r => Number.isFinite(r) && r > 0)) return false;
  const similar = (a,b) => Math.max(a,b) <= 1.25 * Math.min(a,b);
  return similar(front,back) && similar(left,right) &&
    Math.min(front,back) > 1.35 * Math.max(left,right) && Math.min(front,back) > 1.25;
}
// Python rounds midpoint ties to even; match the server crop exactly.
function round(value) {
  const floor = Math.floor(value);
  return value - floor === 0.5 ? floor + (floor % 2) : Math.round(value);
}

export class ReferenceSheetCheck {
  constructor(panel, onChange) {
    this.panel = panel;
    this.onChange = onChange;
    this.grid = panel.querySelector('#sheet-cells');
    this.status = panel.querySelector('#sheet-status');
    this.confirm = panel.querySelector('#sheet-confirm');
    this.reset = panel.querySelector('#sheet-reset');
    this.active = false;
    this.vehicle = false;
    this.ratios = [];
    this.loaded = false;
    this.mapping = defaults();
    this.confirm.onchange = () => this.onChange();
    this.reset.onclick = () => {
      this.mapping = defaults();
      this.confirm.checked = false;
      this.sync();
      this.onChange();
    };
    this.selects = [];
    this.canvases = [];
    for (let index = 0; index < VIEWS.length; index++) {
      const cell = document.createElement('label');
      const caption = document.createElement('span');
      caption.textContent = 'Célula ' + (index + 1);
      const canvas = document.createElement('canvas');
      canvas.setAttribute('aria-hidden', 'true');
      const select = document.createElement('select');
      for (const [key,label] of VIEWS) select.add(new Option(label,key));
      select.onchange = () => {
        const other = this.mapping.indexOf(select.value);
        if (other < 0) {
          this.sync();
          return;
        }
        [this.mapping[index],this.mapping[other]] = [this.mapping[other],this.mapping[index]];
        this.confirm.checked = false;
        this.sync();
        this.onChange();
      };
      cell.append(caption,canvas,select);
      this.grid.append(cell);
      this.selects.push(select);
      this.canvases.push(canvas);
    }
    this.sync();
  }

  setActive(active) {
    this.active = active;
    this.panel.hidden = !active;
    this.onChange();
  }

  setVehicle(enabled) {
    this.vehicle = enabled;
    this.sync();
  }

  get ready() { return !this.active || (this.loaded && this.confirm.checked); }
  get roles() { return [...this.mapping]; }

  setSource(url, roles = null, confirmed = false) {
    const allowed = defaults();
    this.mapping = Array.isArray(roles) && roles.length === allowed.length &&
      allowed.every(role => roles.includes(role)) ? [...roles] : allowed;
    this.loaded = false;
    this.ratios = [];
    this.confirm.checked = false;
    this.status.textContent = url ? 'Preparando recortes da prancha…' : 'Importe a prancha.';
    this.sync();
    const image = new Image();
    this.loading = image;
    this.onChange();
    if (!url) return;
    const fail = () => {
      if (this.loading !== image) return;
      this.status.textContent = 'Não foi possível cortar a imagem. Importe uma prancha 4 × 2.';
      this.sync();
      this.onChange();
    };
    image.onerror = fail;
    image.onload = () => {
      if (this.loading !== image) return;
      if (image.naturalWidth < 8 || image.naturalHeight < 4) return fail();
      const w = image.naturalWidth, h = image.naturalHeight;
      for (let i = 0; i < this.canvases.length; i++) {
        const col = i % 4, row = Math.floor(i / 4);
        const x = round(col * w / 4), y = round(row * h / 2);
        const width = round((col + 1) * w / 4) - x, height = round(row * h / 2 + h / 2 * .84) - y;
        const canvas = this.canvases[i], ctx = canvas.getContext('2d');
        if (!ctx) return fail();
        canvas.width = 180;
        canvas.height = Math.max(1, Math.round(180 * height / width));
        ctx.drawImage(image,x,y,width,height,0,0,canvas.width,canvas.height);
        try {
          this.ratios[i] = aspect(ctx.getImageData(0,0,canvas.width,canvas.height));
        } catch {
          this.ratios[i] = null;
        }
      }
      this.status.textContent = 'Para corrigir a ordem, troque os rótulos dos recortes.';
      this.loaded = true;
      this.confirm.checked = Boolean(confirmed);
      this.sync();
      this.onChange();
    };
    image.src = url;
  }

  sync() {
    if (this.loaded) {
      this.status.textContent = this.vehicle && sideFirst(this.ratios, this.mapping)
        ? 'Possível lateral na posição frontal. Frente e traseira parecem mais largas que os perfis. Confira os oito rótulos antes de gerar as rodas.'
        : 'Para corrigir a ordem, troque os rótulos dos recortes.';
    }
    this.grid.hidden = !this.loaded;
    this.reset.disabled = !this.loaded;
    this.confirm.disabled = !this.loaded;
    this.selects.forEach((node,i) => {
      node.value = this.mapping[i];
      node.disabled = !this.loaded;
    });
  }
}
