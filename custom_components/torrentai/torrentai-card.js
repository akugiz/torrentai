const labels = {movies: "Movies", tv: "TV shows", animation: "Animacija"};
// Torrent.LT native category IDs, grouped the same way as the tracker.
const trackerGroups = {
  movies: {
    "Filmai": {33:"LT", 34:"EN", 32:"RU", 43:"LT subs", 72:"3D", 31:"DVD"},
    "Filmai HD": {74:"LT", 54:"EN", 78:"RU"}
  },
  animation: {
    "Animacija": {76:"LT", 27:"EN", 81:"RU", 86:"3D", 35:"Anime"},
    "Animacija HD": {80:"LT", 52:"EN", 85:"RU"}
  },
  tv: {
    "Serialai": {58:"LT", 42:"EN", 59:"RU"},
    "Serialai HD": {79:"LT", 56:"EN", 84:"RU"}
  }
};

function categoryOptions(groups) {
  return Object.entries(groups).flatMap(([group, entries]) =>
    Object.entries(entries).map(([id, language]) => ({value:id, label:group + " · " + language})));
}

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
    return {entity: sources(hass)[0] || "", categories: Object.keys(labels), limit: 10, lt_only: false, tracker_categories: []};
  }

  static getConfigElement() { return element("torrentai-editor"); }

  constructor() {
    super();
    this.downloads = new Map();
    this.attachShadow({mode: "open"});
  }

  setConfig(config) {
    const categories = config.categories ?? Object.keys(labels);
    if (!Array.isArray(categories) || !categories.length || categories.some(c => !Object.hasOwn(labels, c))) {
      throw new Error("Choose at least one valid tab.");
    }
    const limit = Number(config.limit ?? 10);
    if (!Number.isInteger(limit) || limit < 1 || limit > 50) throw new Error("Choose a row limit from 1 to 50.");
    this.config = {...config, categories: [...new Set(categories)], limit};
    if (!categories.includes(this.tab)) this.tab = categories[0];
    this.lt = Boolean(config.lt_only);
    this.selected = new Set((config.tracker_categories || []).map(String));
    this.filterOpen = false;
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

  downloadButton(row) {
    const entityId = this.entity.entity_id;
    const category = this.tab;
    const key = entityId + "/" + row.release_key;
    const button = element("button");
    const status = this.downloads.get(key);
    button.textContent = status === "pending" ? "Sending…" : status === "sent" ? "Sent" : "Download";
    button.title = "Send this release to " + (category === "movies" ? "Radarr" : "Sonarr");
    button.disabled = !row.release_key || status === "pending" || status === "sent";
    button.onclick = async () => {
      this.downloads.set(key, "pending");
      this.render();
      try {
        await this._hass.callService("torrentai", "download", {
          entity_id: entityId, category, release_key: row.release_key
        });
        this.downloads.set(key, "sent");
      } catch (error) {
        this.downloads.set(key, {error: error.message || "Download failed."});
      }
      this.render();
    };
    const action = element("div");
    action.className = "download";
    action.append(button);
    if (status?.error) action.append(element("small", status.error));
    return action;
  }

  trackerFilter(groups, active) {
    const menu = element("details");
    menu.open = this.filterOpen;
    menu.ontoggle = () => { if (menu.isConnected) this.filterOpen = menu.open; };
    menu.append(element("summary", active.size ? "Categories (" + active.size + ")" : "Categories · All"));
    for (const [group, entries] of Object.entries(groups)) {
      const field = element("fieldset");
      const ids = Object.keys(entries);
      const choice = (caption, values) => {
        const label = element("label");
        const box = element("input");
        box.type = "checkbox";
        box.checked = values.every(id => this.selected.has(id));
        box.indeterminate = !box.checked && values.some(id => this.selected.has(id));
        box.onchange = () => {
          for (const id of values) {
            if (box.checked) this.selected.add(id);
            else this.selected.delete(id);
          }
          this.filterOpen = true;
          this.render();
        };
        label.append(box, caption);
        return label;
      };
      const legend = element("legend");
      legend.append(choice(group, ids));
      field.append(legend);
      for (const [id, language] of Object.entries(entries)) field.append(choice(language, [id]));
      menu.append(field);
    }
    return menu;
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
      details {margin-top:12px} summary, details label {cursor:pointer}
      fieldset {margin:8px 0;border:1px solid var(--divider-color,#aaa);border-radius:8px}
      fieldset label {display:inline-flex;margin:2px 8px 2px 0}
      .download {margin-inline-start:auto} .download button {white-space:nowrap}
      li a {color:inherit;text-decoration:underline;text-underline-offset:2px}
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
    const groups = trackerGroups[this.tab];
    const groupIds = categoryOptions(groups).map(option => option.value);
    const active = new Set(groupIds.filter(id => this.selected.has(id)));
    card.append(this.trackerFilter(groups, active));
    const attrs = this.entity?.attributes;
    const legacy = attrs && !Array.isArray(attrs.animation);
    const rows = attrs?.[legacy && this.tab === "animation" ? "tv" : this.tab];
    const allowed = active.size || this.tab === "movies" ? active : new Set(groupIds);
    if (!Array.isArray(rows) || ["unavailable", "unknown"].includes(this.entity?.state)) {
      card.append(element("p", this.config.entity ? "Release feed unavailable." : "Select the release sensor in card settings."));
    } else {
      const visible = rows.filter(r => (!this.lt || lithuanian.test(r.title))
        && (!allowed.size || r.tracker_ids?.some(id => allowed.has(String(id)))
          || (!legacy && !active.size && !r.tracker_ids?.length))).slice(0, this.config.limit);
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
        const details = element("div");
        if (row.details_url) {
          const link = element("a", row.title);
          link.href = row.details_url;
          link.target = "_blank";
          link.rel = "noopener noreferrer";
          details.append(link);
        } else {
          details.textContent = row.title;
        }
        const seeders = Number.isInteger(row.seeders)
          ? row.seeders + (row.seeders === 1 ? " seeder" : " seeders") : "";
        details.append(element("small", [age(row.published), size(row.size), seeders].filter(Boolean).join(" · ")));
        li.append(details);
        if (this.tab !== "animation" && this._hass?.user?.is_admin) li.append(this.downloadButton(row));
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
        {name:"tracker_categories", selector:{select:{multiple:true,
          options:categoryOptions({...trackerGroups.movies, ...trackerGroups.tv, ...trackerGroups.animation})}}},
        {name:"limit", required:true, selector:{number:{min:1,max:50,step:1,mode:"slider"}}},
        {name:"lt_only", selector:{boolean:{}}}
      ];
      this.form.computeLabel = field => ({entity:"Release sensor", categories:"Categories",
        tracker_categories:"Default Torrent.ai filters", limit:"Releases per tab", lt_only:"Show LT titles by default"})[field.name];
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
