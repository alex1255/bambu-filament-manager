const BFM_MATERIALS = [
  "PLA", "PLA+", "PLA+ 2.0", "PLA-S", "PETG", "PETG 2.0", "PETG-CF", "ABS", "ASA",
  "TPU", "PA", "PC", "Support"
];

class BambuFilamentManagerCard extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this._data = null;
    this._entries = [];
    this._entryId = null;
    this._loading = false;
    this._loaded = false;
    this._error = "";
    this._lastLoad = 0;
    this.shadowRoot.addEventListener("submit", (event) => this._handleSubmit(event));
    this.shadowRoot.addEventListener("click", (event) => this._handleClick(event));
    this.shadowRoot.addEventListener("change", (event) => this._handleChange(event));
  }

  static getStubConfig() {
    return { view: "all", title: "Filament Manager" };
  }

  setConfig(config) {
    const view = config.view || "all";
    if (!["all", "inventory", "slots", "manage"].includes(view)) {
      throw new Error("view must be all, inventory, slots or manage");
    }
    this._config = { title: "Filament Manager", ...config, view };
    this._entryId = config.config_entry_id || null;
    if (this._hass) this._load(true);
  }

  set hass(hass) {
    this._hass = hass;
    this._de = String(hass.language || "").toLowerCase().startsWith("de");
    if (!this._loaded && !this._loading && this._config) this._load();
  }

  connectedCallback() {
    window.clearInterval(this._timer);
    this._timer = window.setInterval(() => {
      if (this.isConnected && this._loaded && !this._loading) this._load(true);
    }, 15000);
  }

  disconnectedCallback() {
    window.clearInterval(this._timer);
  }

  getCardSize() {
    if (this._config?.view === "inventory" || this._config?.view === "slots") return 5;
    return 9;
  }

  _t(de, en) {
    return this._de ? de : en;
  }

  async _load(quiet = false) {
    if (!this._hass || this._loading) return;
    this._loading = true;
    if (!quiet) this._render();
    try {
      this._entries = await this._hass.callWS({ type: "bambu_filament_manager/entries" });
      if (!this._entryId && this._entries.length) this._entryId = this._entries[0].entry_id;
      if (this._entryId) {
        this._data = await this._hass.callWS({
          type: "bambu_filament_manager/list",
          config_entry_id: this._entryId,
        });
      }
      this._error = "";
      this._loaded = true;
      this._lastLoad = Date.now();
    } catch (err) {
      this._error = this._errorText(err);
    } finally {
      this._loading = false;
      this._render();
    }
  }

  async _call(type, payload) {
    if (!this._entryId || this._loading) return;
    this._loading = true;
    this._error = "";
    this._render();
    try {
      await this._hass.callWS({
        type: `bambu_filament_manager/${type}`,
        config_entry_id: this._entryId,
        ...payload,
      });
      this._loading = false;
      await this._load(true);
    } catch (err) {
      this._loading = false;
      this._error = this._errorText(err);
      this._render();
    }
  }

  _errorText(err) {
    return err?.message || err?.error?.message || String(err || this._t("Unbekannter Fehler", "Unknown error"));
  }

  _esc(value) {
    return String(value ?? "")
      .replaceAll("&", "&amp;")
      .replaceAll("<", "&lt;")
      .replaceAll(">", "&gt;")
      .replaceAll('"', "&quot;")
      .replaceAll("'", "&#039;");
  }

  _rollById(id) {
    return this._data?.rolls.find((roll) => roll.id === id);
  }

  _formatWeight(value) {
    return `${new Intl.NumberFormat(this._de ? "de-DE" : "en-US", { maximumFractionDigits: 1 }).format(Number(value || 0))} g`;
  }

  _render() {
    if (!this._config) return;
    const title = this._esc(this._config.title);
    let content = "";
    if (!this._loaded && this._loading) {
      content = `<div class="empty">${this._t("Wird geladen ...", "Loading ...")}</div>`;
    } else if (!this._entries.length) {
      content = `<div class="empty">${this._t(
        "Die Integration ist noch nicht eingerichtet.",
        "The integration has not been configured yet."
      )}</div>`;
    } else if (!this._data) {
      content = `<div class="empty">${this._t("Keine Daten verfügbar.", "No data available.")}</div>`;
    } else {
      const view = this._config.view;
      if (view === "all" || view === "inventory") content += this._renderInventory();
      if (view === "all" || view === "slots") content += this._renderSlots();
      if (view === "all" || view === "manage") content += this._renderManage();
    }

    this.shadowRoot.innerHTML = `
      <style>${this._styles()}</style>
      <ha-card>
        <header>
          <div>
            <h1>${title}</h1>
            ${this._entries.length > 1 ? this._renderEntrySelect() : ""}
          </div>
          <button class="icon-button" data-action="refresh" title="${this._t("Aktualisieren", "Refresh")}" ${this._loading ? "disabled" : ""}>
            &#8635;
          </button>
        </header>
        ${this._error ? `<div class="error">${this._esc(this._error)}</div>` : ""}
        ${content}
      </ha-card>`;
  }

  _renderEntrySelect() {
    return `<select class="entry-select" data-action="entry">
      ${this._entries.map((entry) => `<option value="${this._esc(entry.entry_id)}" ${entry.entry_id === this._entryId ? "selected" : ""}>${this._esc(entry.title)}</option>`).join("")}
    </select>`;
  }

  _renderInventory() {
    const rows = this._data.rolls.map((roll) => {
      const low = Number(roll.remaining_weight) < 100;
      return `<tr>
        <td><span class="sticker">${this._esc(roll.sticker)}</span></td>
        <td class="strong">${this._esc(roll.material)}</td>
        <td class="strong ${low ? "low" : ""}">${this._formatWeight(roll.remaining_weight)}</td>
        <td><span class="color-dot" style="--roll-color:${this._esc(roll.color_hex)}"></span>${this._esc(roll.color || "-")}</td>
        <td>${this._esc(roll.manufacturer || "-")}</td>
      </tr>`;
    }).join("");
    return `<section>
      <div class="section-heading">
        <h2>${this._t("Filamentbestand", "Filament inventory")}</h2>
        <span>${this._data.active_roll_count} ${this._t("Rollen", "rolls")} · ${this._formatWeight(this._data.total_remaining)}</span>
      </div>
      <div class="table-wrap">
        <table>
          <thead><tr>
            <th>${this._t("Sticker", "Sticker")}</th>
            <th>${this._t("Material", "Material")}</th>
            <th>${this._t("Rest", "Remaining")}</th>
            <th>${this._t("Farbe", "Color")}</th>
            <th>${this._t("Hersteller", "Manufacturer")}</th>
          </tr></thead>
          <tbody>${rows || `<tr><td colspan="5" class="empty-cell">${this._t("Noch keine Rollen angelegt", "No rolls yet")}</td></tr>`}</tbody>
        </table>
      </div>
    </section>`;
  }

  _renderSlots() {
    const cards = Array.from({ length: this._data.slot_count }, (_, index) => {
      const slot = index + 1;
      const rollId = this._data.slots[String(slot)];
      const roll = this._rollById(rollId);
      return `<article class="slot" style="--roll-color:${this._esc(roll?.color_hex || "#777777")}">
        <div class="slot-top"><strong>AMS ${slot}</strong><span>${roll ? this._esc(roll.sticker) : this._t("frei", "empty")}</span></div>
        <div class="slot-meta">${roll ? `${this._esc(roll.material)} · ${this._esc(roll.color || "-")}` : this._t("Keine Rolle zugeordnet", "No roll assigned")}</div>
        <div class="slot-weight ${roll && Number(roll.remaining_weight) < 100 ? "low" : ""}">${roll ? this._formatWeight(roll.remaining_weight) : "-"}</div>
        <select data-action="assign-slot" data-slot="${slot}">
          <option value="">${this._t("Nicht belegt", "Not assigned")}</option>
          ${this._data.rolls.map((candidate) => `<option value="${this._esc(candidate.id)}" ${candidate.id === rollId ? "selected" : ""}>${this._esc(candidate.sticker)} · ${this._esc(candidate.material)} · ${this._esc(candidate.color || "-")}</option>`).join("")}
        </select>
      </article>`;
    }).join("");
    return `<section>
      <div class="section-heading"><h2>${this._t("AMS-Zuordnung", "AMS assignment")}</h2></div>
      <div class="slot-grid">${cards}</div>
    </section>`;
  }

  _renderManage() {
    return `<section>
      <div class="section-heading"><h2>${this._t("Rollen verwalten", "Manage rolls")}</h2></div>
      <div class="manage-grid">
        ${this._renderCreateForm()}
        <div class="editor-list">
          <h3>${this._t("Vorhandene Rollen", "Existing rolls")}</h3>
          ${this._data.rolls.map((roll) => this._renderEditor(roll)).join("") || `<div class="empty small">${this._t("Noch keine Rollen vorhanden", "No rolls yet")}</div>`}
        </div>
      </div>
    </section>`;
  }

  _renderCreateForm() {
    const slots = Array.from({ length: this._data.slot_count }, (_, index) => index + 1);
    return `<form id="create-roll" class="form-panel">
      <h3>${this._t("Neue Rolle", "New roll")}</h3>
      <label>${this._t("Material", "Material")}<input name="material" list="bfm-materials" value="PLA" required></label>
      <datalist id="bfm-materials">${BFM_MATERIALS.map((material) => `<option value="${material}">`).join("")}</datalist>
      <label>${this._t("Hersteller", "Manufacturer")}<input name="manufacturer" placeholder="SUNLU"></label>
      <div class="color-fields">
        <label>${this._t("Farbe", "Color")}<input name="color" placeholder="White Bone"></label>
        <label>${this._t("Anzeige", "Display")}<input name="color_hex" type="color" value="#808080"></label>
      </div>
      <label>${this._t("Startgewicht in Gramm", "Initial weight in grams")}<input name="initial_weight" type="number" min="1" step="1" value="1000" required></label>
      <label>${this._t("AMS-Slot (optional)", "AMS slot (optional)")}<select name="slot"><option value="">-</option>${slots.map((slot) => `<option value="${slot}">AMS ${slot}</option>`).join("")}</select></label>
      <button class="primary" type="submit" ${this._loading ? "disabled" : ""}>${this._t("Rolle anlegen", "Create roll")}</button>
    </form>`;
  }

  _renderEditor(roll) {
    return `<details class="editor">
      <summary><span class="color-dot" style="--roll-color:${this._esc(roll.color_hex)}"></span><strong>${this._esc(roll.sticker)}</strong><span>${this._esc(roll.material)} · ${this._esc(roll.color || "-")} · ${this._formatWeight(roll.remaining_weight)}</span></summary>
      <form class="edit-roll" data-roll-id="${this._esc(roll.id)}">
        <label>${this._t("Material", "Material")}<input name="material" list="bfm-materials" value="${this._esc(roll.material)}" required></label>
        <label>${this._t("Hersteller", "Manufacturer")}<input name="manufacturer" value="${this._esc(roll.manufacturer)}"></label>
        <div class="color-fields">
          <label>${this._t("Farbe", "Color")}<input name="color" value="${this._esc(roll.color)}"></label>
          <label>${this._t("Anzeige", "Display")}<input name="color_hex" type="color" value="${this._esc(roll.color_hex || "#808080")}"></label>
        </div>
        <label>${this._t("Startgewicht", "Initial weight")}<input name="initial_weight" type="number" min="1" step="0.1" value="${Number(roll.initial_weight)}"></label>
        <label>${this._t("Restgewicht", "Remaining weight")}<input name="remaining_weight" type="number" min="0" step="0.1" value="${Number(roll.remaining_weight)}"></label>
        <div class="form-actions">
          <button class="primary" type="submit">${this._t("Speichern", "Save")}</button>
          <button class="danger" type="button" data-action="delete" data-roll-id="${this._esc(roll.id)}">${this._t("Löschen", "Delete")}</button>
        </div>
      </form>
    </details>`;
  }

  _handleSubmit(event) {
    event.preventDefault();
    const form = event.target;
    const values = Object.fromEntries(new FormData(form));
    if (form.id === "create-roll") {
      this._call("create_roll", {
        material: values.material,
        manufacturer: values.manufacturer,
        color: values.color,
        color_hex: values.color_hex,
        initial_weight: Number(values.initial_weight),
        slot: values.slot ? Number(values.slot) : null,
      });
    } else if (form.classList.contains("edit-roll")) {
      this._call("update_roll", {
        roll_id: form.dataset.rollId,
        material: values.material,
        manufacturer: values.manufacturer,
        color: values.color,
        color_hex: values.color_hex,
        initial_weight: Number(values.initial_weight),
        remaining_weight: Number(values.remaining_weight),
      });
    }
  }

  _handleClick(event) {
    const button = event.target.closest("button[data-action]");
    if (!button) return;
    if (button.dataset.action === "refresh") this._load(true);
    if (button.dataset.action === "delete") {
      const roll = this._rollById(button.dataset.rollId);
      const question = this._t(
        `Rolle ${roll?.sticker || ""} wirklich löschen?`,
        `Delete roll ${roll?.sticker || ""}?`
      );
      if (window.confirm(question)) this._call("delete_roll", { roll_id: button.dataset.rollId });
    }
  }

  _handleChange(event) {
    const element = event.target;
    if (element.dataset.action === "assign-slot") {
      this._call("assign_slot", {
        slot: Number(element.dataset.slot),
        roll_id: element.value || null,
      });
    }
    if (element.dataset.action === "entry") {
      this._entryId = element.value;
      this._data = null;
      this._load();
    }
  }

  _styles() {
    return `
      :host { display:block; color:var(--primary-text-color); }
      ha-card { overflow:hidden; border-radius:var(--ha-card-border-radius, 8px); }
      header { display:flex; align-items:center; justify-content:space-between; gap:16px; padding:20px 24px 12px; }
      h1, h2, h3 { margin:0; letter-spacing:0; }
      h1 { font-size:22px; font-weight:600; }
      h2 { font-size:18px; font-weight:600; }
      h3 { font-size:16px; font-weight:600; }
      section { padding:12px 24px 24px; }
      section + section { border-top:1px solid var(--divider-color); padding-top:22px; }
      .section-heading { display:flex; align-items:baseline; justify-content:space-between; gap:16px; margin-bottom:14px; }
      .section-heading > span { color:var(--secondary-text-color); font-size:13px; }
      button, input, select { font:inherit; color:var(--primary-text-color); }
      button { cursor:pointer; }
      button:disabled { opacity:.55; cursor:wait; }
      .icon-button { width:38px; height:38px; border:0; border-radius:50%; background:var(--secondary-background-color); font-size:23px; }
      .entry-select { margin-top:8px; min-width:220px; }
      .error { margin:4px 24px 12px; padding:11px 13px; color:var(--error-color); background:color-mix(in srgb, var(--error-color) 12%, transparent); border-left:3px solid var(--error-color); }
      .empty { padding:36px 24px; text-align:center; color:var(--secondary-text-color); }
      .empty.small { padding:20px; }
      .table-wrap { overflow-x:auto; border:1px solid var(--divider-color); border-radius:6px; }
      table { width:100%; min-width:660px; border-collapse:collapse; }
      th, td { padding:13px 14px; text-align:left; border-bottom:1px solid var(--divider-color); white-space:nowrap; }
      tr:last-child td { border-bottom:0; }
      th { color:var(--secondary-text-color); font-size:12px; font-weight:600; text-transform:uppercase; }
      td { font-size:14px; }
      .strong { font-weight:600; }
      .low { color:var(--error-color); }
      .sticker { display:inline-block; padding:5px 9px; border-radius:5px; color:#fff; background:#079bc4; font-weight:700; font-variant-numeric:tabular-nums; }
      .color-dot { display:inline-block; width:18px; height:18px; margin-right:9px; vertical-align:-4px; border-radius:50%; background:var(--roll-color); border:1px solid color-mix(in srgb, var(--primary-text-color) 35%, transparent); box-shadow:inset 0 0 0 2px color-mix(in srgb, #fff 22%, transparent); }
      .slot-grid { display:grid; grid-template-columns:repeat(auto-fit, minmax(190px, 1fr)); gap:12px; }
      .slot { position:relative; min-height:142px; padding:16px 16px 14px 21px; border:1px solid var(--divider-color); border-radius:6px; background:var(--card-background-color); overflow:hidden; }
      .slot::before { content:""; position:absolute; inset:0 auto 0 0; width:7px; background:var(--roll-color); }
      .slot-top { display:flex; justify-content:space-between; align-items:center; gap:8px; }
      .slot-top span { padding:4px 8px; border-radius:12px; color:var(--primary-text-color); background:color-mix(in srgb, var(--roll-color) 28%, var(--secondary-background-color)); font-weight:600; }
      .slot-meta { min-height:42px; margin:24px 0 12px; color:var(--secondary-text-color); }
      .slot-weight { margin-bottom:12px; font-size:20px; font-weight:600; font-variant-numeric:tabular-nums; }
      .slot select { width:100%; }
      .manage-grid { display:grid; grid-template-columns:minmax(260px, .8fr) minmax(320px, 1.2fr); gap:18px; align-items:start; }
      .form-panel, .editor-list { padding:18px; border:1px solid var(--divider-color); border-radius:6px; background:var(--secondary-background-color); }
      form { display:grid; gap:13px; }
      form h3, .editor-list > h3 { margin-bottom:4px; }
      label { display:grid; gap:6px; color:var(--secondary-text-color); font-size:12px; }
      input, select { box-sizing:border-box; width:100%; min-height:42px; padding:9px 11px; border:1px solid var(--divider-color); border-radius:4px; outline:0; background:var(--card-background-color); }
      input:focus, select:focus { border-color:var(--primary-color); box-shadow:0 0 0 1px var(--primary-color); }
      input[type="color"] { padding:5px; min-width:62px; }
      .color-fields { display:grid; grid-template-columns:1fr 86px; gap:10px; }
      .primary, .danger { min-height:40px; padding:8px 14px; border-radius:4px; font-weight:600; }
      .primary { border:0; color:var(--text-primary-color, #fff); background:var(--primary-color); }
      .danger { border:1px solid var(--error-color); color:var(--error-color); background:transparent; }
      .editor-list { display:grid; gap:10px; }
      .editor { border:1px solid var(--divider-color); border-radius:5px; background:var(--card-background-color); }
      .editor summary { display:flex; align-items:center; gap:8px; padding:13px; cursor:pointer; }
      .editor summary > span:last-child { overflow:hidden; text-overflow:ellipsis; color:var(--secondary-text-color); white-space:nowrap; }
      .edit-roll { padding:4px 14px 14px; }
      .form-actions { display:flex; justify-content:flex-end; gap:10px; }
      .empty-cell { text-align:center; color:var(--secondary-text-color); }
      @media (max-width: 680px) {
        header, section { padding-left:16px; padding-right:16px; }
        .manage-grid { grid-template-columns:1fr; }
        .section-heading { align-items:flex-start; flex-direction:column; gap:4px; }
      }
    `;
  }
}

if (!customElements.get("bambu-filament-manager-card")) {
  customElements.define("bambu-filament-manager-card", BambuFilamentManagerCard);
}

window.customCards = window.customCards || [];
window.customCards.push({
  type: "bambu-filament-manager-card",
  name: "Bambu Filament Manager",
  description: "Filament inventory and AMS slot assignments",
  preview: true,
});
