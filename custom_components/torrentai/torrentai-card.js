const labels = {movies: "Movies", tv: "TV shows"};
const lithuanian = /(?:^|[^a-z0-9])(?:\d+x)?(?:lt|ltu|lithuanian|lietuvių)(?=$|[^a-z0-9])/i;

function element(tag, text) {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  return node;
}

function sources(hass) {
  return Object.keys(hass?.states || {}).filter(id => {
    const attrs = hass.states[id].attributes;
    return id.startsWith("sensor.") && Array.isArray(attrs.movies) && Array.isArray(attrs.tv);
  });
}

function age(timestamp) {
  if (!Number.isFinite(timestamp)) return "";
  const minutes = Math.max(0, Math.floor((Date.now() / 1000 - timestamp) / 60));
  if (minutes < 1) return "Just now";
  if (minutes < 60) return minutes + " min ago";
  if (minutes < 1440) return Math.floor(minutes / 60) + " h ago";
  return Math.floor(minutes / 1440) + " d ago";
}

function size(bytes) {
  if (!Number.isFinite(bytes)) return "";
  return bytes >= 2 ** 30 ? (bytes / 2 ** 30).toFixed(1) + " GiB" : Math.round(bytes / 2 ** 20) + " MiB";
}

class TorrentaiCard extends HTMLElement {
  static getStubConfig(hass) {
    return {entity: sources(hass)[0] || "", categories: Object.keys(labels), limit: 10, lt_only: false};
  }

  static getConfigElement() { return element("torrentai-editor"); }

  constructor() {
    super();
    this.attachShadow({mode: "open"});
  }

  setConfig(config) {
    const categories = config.categories ?? Object.keys(labels);
    if (!Array.isArray(categories) || !categories.length || categories.some(c => !Object.hasOwn(labels, c))) {
      throw new Error("Choose Movies, TV shows, or both.");
    }
    const limit = Number(config.limit ?? 10);
    if (!Number.isInteger(limit) || limit < 1 || limit > 50) throw new Error("Choose a row limit from 1 to 50.");
    this.config = {...config, categories: [...new Set(categories)], limit};
    if (!categories.includes(this.tab)) this.tab = categories[0];
    this.lt = Boolean(config.lt_only);
    this.render();
  }

  set hass(hass) {
    this._hass = hass;
    if (!this.config) return;
    const entity = hass.states[this.config.entity || sources(hass)[0]];
    if (entity !== this.entity) {
      this.entity = entity;
      this.render();
    }
  }

  render() {
    if (!this.config) return;
    const card = element("ha-card");
    const style = element("style", `
      ha-card {display:block;padding:18px;color:var(--primary-text-color)}
      h2 {margin:0 0 14px;font-size:1.2rem} nav {display:flex;flex-wrap:wrap;gap:6px}
      button {font:inherit;color:inherit;background:transparent;border:1px solid var(--divider-color,#aaa);
        border-radius:20px;padding:6px 12px;cursor:pointer}
      button[aria-pressed=true] {background:var(--primary-color);color:var(--text-primary-color,white)}
      label {display:flex;align-items:center;margin-left:auto;gap:4px}
      ul {padding:0;list-style:none;margin:12px 0 0} li {padding:9px 0;border-top:1px solid var(--divider-color,#aaa);overflow-wrap:anywhere}
      li {display:flex;align-items:center;gap:12px}
      li img {width:48px;height:72px;flex:none;object-fit:cover;border-radius:4px}
      li div {min-width:0}
      small {display:block;margin-top:3px;color:var(--secondary-text-color)}
    `);
    card.append(element("h2", "Torrent.ai · New releases"));
    const nav = element("nav");
    for (const key of this.config.categories) {
      const button = element("button", labels[key]);
      button.setAttribute("aria-pressed", String(key === this.tab));
      button.onclick = () => { this.tab = key; this.render(); };
      nav.append(button);
    }
    const label = element("label");
    const check = element("input");
    check.type = "checkbox";
    check.checked = this.lt;
    check.onchange = () => { this.lt = check.checked; this.render(); };
    label.append(check, "LT only");
    nav.append(label);
    card.append(nav);
    const rows = this.entity?.attributes[this.tab];
    if (!Array.isArray(rows) || ["unavailable", "unknown"].includes(this.entity?.state)) {
      card.append(element("p", this.config.entity ? "Release feed unavailable." : "Select the release sensor in card settings."));
    } else {
      const visible = rows.filter(r => !this.lt || lithuanian.test(r.title)).slice(0, this.config.limit);
      const list = element("ul");
      for (const row of visible) {
        const li = element("li");
        if (row.cover) {
          const poster = element("img");
          poster.alt = "";
          poster.loading = "lazy";
          poster.referrerPolicy = "no-referrer";
          poster.onerror = () => poster.remove();
          poster.src = row.cover;
          li.append(poster);
        }
        const details = element("div", row.title);
        details.append(element("small", [age(row.published), size(row.size)].filter(Boolean).join(" · ")));
        li.append(details);
        list.append(li);
      }
      card.append(visible.length ? list : element("p", "No matching releases in the latest feed."));
    }
    this.shadowRoot.replaceChildren(style, card);
  }
}

class TorrentaiEditor extends HTMLElement {
  setConfig(config) { this.config = config; this.render(); }
  set hass(hass) {
    this._hass = hass;
    if (this.form) this.form.hass = hass;
    else this.render();
  }
  render() {
    if (!this.config || !this._hass) return;
    if (!this.form) {
      this.form = element("ha-form");
      this.form.schema = [
        {name:"entity", required:true, selector:{entity:{integration:"torrentai", domain:"sensor"}}},
        {name:"categories", required:true, selector:{select:{multiple:true,
          options:Object.entries(labels).map(([value,label]) => ({value,label}))}}},
        {name:"limit", required:true, selector:{number:{min:1,max:50,step:1,mode:"slider"}}},
        {name:"lt_only", selector:{boolean:{}}}
      ];
      this.form.computeLabel = field => ({entity:"Release sensor", categories:"Categories",
        limit:"Releases per tab", lt_only:"Show LT titles by default"})[field.name];
      this.form.addEventListener("value-changed", event => {
        if (!event.detail.value.categories?.length) return;
        this.dispatchEvent(new CustomEvent("config-changed", {bubbles:true, composed:true,
          detail:{config:{...this.config,...event.detail.value}}}));
      });
      this.append(this.form);
    }
    this.form.hass = this._hass;
    this.form.data = {...TorrentaiCard.getStubConfig(this._hass), ...this.config};
  }
}
customElements.define("torrentai-editor", TorrentaiEditor);
customElements.define("torrentai-card", TorrentaiCard);
window.customCards = window.customCards || [];
window.customCards.push({type:"torrentai-card", name:"Torrent.ai new releases", description:"Recent movies and TV uploads from Prowlarr."});
