const VIEWS = [
  ['front', 'Frente'], ['front_left', 'Frente 3/4 esquerda'], ['left', 'Lateral esquerda'],
  ['back_left', 'Traseira 3/4 esquerda'], ['back', 'Traseira'], ['back_right', 'Traseira 3/4 direita'],
  ['right', 'Lateral direita'], ['front_right', 'Frente 3/4 direita'],
];
const defaults = () => VIEWS.map(([key]) => key);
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

  get ready() { return !this.active || (this.loaded && this.confirm.checked); }
  get roles() { return [...this.mapping]; }

  setSource(url, roles = null, confirmed = false) {
    const allowed = defaults();
    this.mapping = Array.isArray(roles) && roles.length === allowed.length &&
      allowed.every(role => roles.includes(role)) ? [...roles] : allowed;
    this.loaded = false;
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
    this.grid.hidden = !this.loaded;
    this.reset.disabled = !this.loaded;
    this.confirm.disabled = !this.loaded;
    this.selects.forEach((node,i) => {
      node.value = this.mapping[i];
      node.disabled = !this.loaded;
    });
  }
}
