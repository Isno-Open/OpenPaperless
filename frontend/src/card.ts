/**
 * Carte « Factures » d'OpenPaperless pour Home Assistant.
 *
 * Une seule carte, `custom:openpaperless-card`, et une vue choisie par `view`. Le cadre (en-tête,
 * corps défilant, couleurs du thème) est le même pour toutes : seul le contenu change. Les
 * données sont les attributs du capteur « Dépenses du mois », dont la forme est définie une
 * fois, dans attributes.schema.json ; leurs types sont engendrés dans types.generated.ts.
 */
import { LitElement, css, html, nothing, svg, type TemplateResult } from "lit";
import type { Cell, LedgerAttributes, Month, MonthDocument, Row } from "./types.generated.ts";

/** Les vues de la carte. */
export const VIEW = {
  /** Les dépenses du mois en cours, avec ce qui reste attendu. */
  month: "month",
  /** Ce qui reste à payer, échéance par échéance. */
  upcoming: "upcoming",
  /** Les derniers documents. */
  recent: "recent",
  /** Tableau croisé : une ligne par fournisseur, une colonne par mois. */
  table: "table",
  /** Barres empilées par fournisseur, mois par mois. */
  chart: "chart",
  /** La page d'un mois (`month: "2026-12"`). */
  detail: "detail",
} as const;
export type View = (typeof VIEW)[keyof typeof VIEW];
const VIEWS: readonly string[] = Object.values(VIEW);

export interface CardConfig {
  type: string;
  /** Le capteur « Dépenses du mois », porteur des attributs. */
  entity: string;
  view: View;
  title?: string;
  /** Pour la vue `detail` : le mois montré. */
  month?: string;
  /** Début de l'adresse de la page d'un mois ; la clé du mois s'y ajoute. */
  month_path?: string;
}

/** Le peu de Home Assistant dont la carte a besoin. */
interface EntityState {
  state: string;
  attributes: Record<string, unknown>;
}
interface Hass {
  states: Record<string, EntityState | undefined>;
  locale?: { language: string };
}

/** Couleurs des fournisseurs : lisibles sur fond clair comme sombre, dans l'ordre des totaux. */
const PALETTE = ["#4e79a7", "#f28e2b", "#59a14f", "#e15759", "#76b7b2", "#edc948", "#b07aa1", "#9c755f"];
const CHART_HEIGHT = 180;
const CHART_BAR = 0.62;
const DAY_MS = 86_400_000;

function isObject(x: unknown): x is Record<string, unknown> {
  return typeof x === "object" && x !== null;
}

/** Vérifie la forme à l'exécution : un service plus ancien ne doit pas casser la page en silence. */
function isLedger(x: unknown): x is LedgerAttributes {
  if (!isObject(x) || !isObject(x["tableau"])) return false;
  const t = x["tableau"];
  return (
    Array.isArray(x["a_venir"]) &&
    Array.isArray(x["ce_mois"]) &&
    Array.isArray(x["dernieres"]) &&
    Array.isArray(t["fournisseurs"]) &&
    Array.isArray(t["mois"]) &&
    isObject(t["liens"])
  );
}

function isView(v: unknown): v is View {
  return typeof v === "string" && VIEWS.includes(v);
}

export class OpenPaperlessCard extends LitElement {
  static override properties = { hass: { attribute: false }, config: { state: true } };

  hass?: Hass;
  config?: CardConfig;

  setConfig(config: unknown): void {
    if (!isObject(config) || typeof config["entity"] !== "string") {
      throw new Error("openpaperless-card : « entity » est obligatoire");
    }
    if (!isView(config["view"])) {
      throw new Error(`openpaperless-card : « view » doit être l'une de ${VIEWS.join(", ")}`);
    }
    if (config["view"] === VIEW.detail && typeof config["month"] !== "string") {
      throw new Error("openpaperless-card : la vue « detail » demande « month »");
    }
    const c: CardConfig = { type: String(config["type"]), entity: config["entity"], view: config["view"] };
    if (typeof config["title"] === "string") c.title = config["title"];
    if (typeof config["month"] === "string") c.month = config["month"];
    if (typeof config["month_path"] === "string") c.month_path = config["month_path"];
    this.config = c;
  }

  getCardSize(): number {
    return this.config?.view === VIEW.table ? 8 : 5;
  }

  private get locale(): string {
    return this.hass?.locale?.language ?? document.documentElement.lang ?? "fr";
  }

  private get unit(): string | undefined {
    const u = this.config && this.hass?.states[this.config.entity]?.attributes["unit_of_measurement"];
    return typeof u === "string" ? u : undefined;
  }

  private money(v: number | null | undefined): string {
    if (v === null || v === undefined) return "";
    const unit = this.unit;
    return unit
      ? new Intl.NumberFormat(this.locale, { style: "currency", currency: unit }).format(v)
      : new Intl.NumberFormat(this.locale, { minimumFractionDigits: 2, maximumFractionDigits: 2 }).format(v);
  }

  private day(iso: string | null, withYear = false): string {
    if (!iso) return "";
    const options: Intl.DateTimeFormatOptions = withYear
      ? { day: "2-digit", month: "2-digit", year: "numeric" }
      : { day: "2-digit", month: "2-digit" };
    return new Intl.DateTimeFormat(this.locale, options).format(new Date(`${iso}T12:00:00`));
  }

  private color(provider: string, table: LedgerAttributes["tableau"]): string {
    const i = table.fournisseurs.indexOf(provider);
    return PALETTE[(i < 0 ? table.fournisseurs.length : i) % PALETTE.length] ?? "currentColor";
  }

  private monthHref(key: string): string | undefined {
    return this.config?.month_path ? `${this.config.month_path}${key}` : undefined;
  }

  /** Navigation interne de Home Assistant : la page du mois s'ouvre dans le tableau de bord. */
  private open(key: string, e?: Event): void {
    const href = this.monthHref(key);
    if (!href) return;
    e?.preventDefault();
    history.pushState(null, "", href);
    window.dispatchEvent(new CustomEvent("location-changed", { detail: { replace: false } }));
  }

  override render(): TemplateResult | typeof nothing {
    if (!this.config || !this.hass) return nothing;
    const state = this.hass.states[this.config.entity];
    const data = state?.attributes;
    const body = !state
      ? html`<p class="empty">Entité introuvable : ${this.config.entity}</p>`
      : isLedger(data)
        ? this.view(data)
        : html`<p class="empty">Données incomplètes : mettre à jour le service OpenPaperless.</p>`;
    return html`<ha-card>
      ${this.config.title ? html`<h1 class="title">${this.config.title}</h1>` : nothing}
      <div class="body ${this.config.view}">${body}</div>
    </ha-card>`;
  }

  private view(d: LedgerAttributes): TemplateResult {
    const config = this.config;
    if (!config) return html``;
    switch (config.view) {
      case VIEW.month:
        return this.monthView(d, d.tableau.mois[0]);
      case VIEW.upcoming:
        return this.upcomingView(d);
      case VIEW.recent:
        return this.rowsView(d.dernieres, d, true);
      case VIEW.table:
        return this.tableView(d);
      case VIEW.chart:
        return this.chartView(d);
      case VIEW.detail:
        return this.monthView(
          d,
          d.tableau.mois.find((m) => m.cle === config.month),
        );
    }
  }

  private pdf(link: string | null): TemplateResult | typeof nothing {
    return link ? html`<a class="pdf" href=${link} target="_blank" rel="noopener">PDF</a>` : nothing;
  }

  private dot(provider: string, d: LedgerAttributes): TemplateResult {
    return html`<span class="dot" style="background:${this.color(provider, d.tableau)}"></span>`;
  }

  /** Un mois : ses dépenses, ce qui reste attendu, son total ; puis le locatif à part. */
  private monthView(d: LedgerAttributes, m: Month | undefined): TemplateResult {
    if (!m) return html`<p class="empty">Ce mois n'est plus dans le tableau.</p>`;
    const spent = m.documents.filter((x) => !x.locatif);
    const rental = m.documents.filter((x) => x.locatif);
    const expected = Object.entries(m.prevu);
    const wide = this.config?.view === VIEW.detail;
    const docRow = (x: MonthDocument) => html`<tr>
      <td class="muted">${this.day(x.date)}</td>
      <td class="name">${this.dot(x.fournisseur, d)}${x.fournisseur}</td>
      <td class="num ${(x.montant ?? 0) < 0 ? "credit" : ""}">${this.money(x.montant)}</td>
      ${wide ? html`<td class="muted">${x.echeance ? `éch. ${this.day(x.echeance)}` : ""}</td>` : nothing}
      <td class="num">${this.pdf(x.pdf)}</td>
    </tr>`;
    return html`<div class="scroll">
        <table>
          ${spent.map(docRow)}
          ${expected.map(
            ([p, v]) => html`<tr class="expected">
              <td class="muted">≈</td>
              <td class="name">${this.dot(p, d)}${p}</td>
              <td class="num">${this.money(v)}</td>
              ${wide ? html`<td class="muted">attendue</td>` : nothing}
              <td></td>
            </tr>`,
          )}
          ${spent.length || expected.length ? nothing : html`<tr><td class="empty">Aucune dépense.</td></tr>`}
        </table>
        ${rental.length
          ? html`<div class="section">Locatif</div>
              <table>
                ${rental.map(docRow)}
              </table>`
          : nothing}
      </div>
      <div class="foot">
        <span>Total</span><strong>${this.money(m.total)}</strong>
        ${m.prevision !== null ? html`<span class="muted">≈ ${this.money(m.prevision)} prévus</span>` : nothing}
        ${this.config?.view === VIEW.month ? this.moreLink(m) : nothing}
      </div>`;
  }

  private moreLink(m: Month): TemplateResult | typeof nothing {
    const href = this.monthHref(m.cle);
    return href
      ? html`<a class="more" href=${href} @click=${(e: Event) => this.open(m.cle, e)}>Tout le mois →</a>`
      : nothing;
  }

  private provider(p: string, d: LedgerAttributes): TemplateResult {
    const link = d.tableau.liens[p];
    return html`${this.dot(p, d)}${link ? html`<a href=${link} target="_blank" rel="noopener">${p}</a>` : p}`;
  }

  private upcomingView(d: LedgerAttributes): TemplateResult {
    if (!d.a_venir.length) return html`<p class="empty">Rien à payer pour l'instant.</p>`;
    const today = new Date(new Date().toDateString()).getTime();
    return html`<div class="scroll">
      <table>
        ${d.a_venir.map((r) => {
          const days = r.echeance ? Math.round((new Date(`${r.echeance}T00:00:00`).getTime() - today) / DAY_MS) : null;
          return html`<tr>
            <td><span class="badge">${days === null ? "" : days <= 0 ? "aujourd'hui" : `dans ${days} j`}</span></td>
            <td class="name">${this.dot(r.fournisseur, d)}${r.fournisseur}</td>
            <td class="num">${this.money(r.montant)}</td>
            <td class="muted">${this.day(r.echeance)}</td>
            <td class="num">${this.pdf(r.pdf)}</td>
          </tr>`;
        })}
      </table>
    </div>`;
  }

  private rowsView(rows: Row[], d: LedgerAttributes, withYear: boolean): TemplateResult {
    return html`<div class="scroll">
      <table>
        ${rows.map(
          (r) => html`<tr>
            <td class="muted">${this.day(r.date, withYear)}</td>
            <td class="name">${this.dot(r.fournisseur, d)}${r.fournisseur}</td>
            <td class="num ${(r.montant ?? 0) < 0 ? "credit" : ""}">${this.money(r.montant)}</td>
            <td class="num">${this.pdf(r.pdf)}</td>
          </tr>`,
        )}
      </table>
    </div>`;
  }

  private cell(cells: Cell[] | undefined, expected: number | undefined): TemplateResult {
    return html`${(cells ?? []).map(
      (c) =>
        html`<div class=${(c.montant ?? 0) < 0 ? "credit" : ""}>
          ${c.pdf
            ? html`<a href=${c.pdf} target="_blank" rel="noopener">${this.money(c.montant)}</a>`
            : this.money(c.montant)}
        </div>`,
    )}${expected !== undefined ? html`<div class="expected">≈ ${this.money(expected)}</div>` : nothing}`;
  }

  private monthHead(m: Month): TemplateResult {
    const href = this.monthHref(m.cle);
    return href
      ? html`<a href=${href} @click=${(e: Event) => this.open(m.cle, e)}>${m.libelle}</a>`
      : html`${m.libelle}`;
  }

  /** Une ligne par fournisseur, une colonne par mois ; la première colonne reste en place. */
  private tableView(d: LedgerAttributes): TemplateResult {
    const t = d.tableau;
    return html`<div class="hscroll">
        <table class="cross">
          <thead>
            <tr>
              <th class="sticky">Fournisseur</th>
              ${t.mois.map((m) => html`<th class="num">${this.monthHead(m)}</th>`)}
            </tr>
          </thead>
          <tbody>
            ${t.fournisseurs.map(
              (p) => html`<tr class="provider" style="--c:${this.color(p, t)}">
                <th class="sticky">${this.provider(p, d)}</th>
                ${t.mois.map((m) => html`<td class="num">${this.cell(m.cellules[p], m.prevu[p])}</td>`)}
              </tr>`,
            )}
          </tbody>
          <tfoot>
            <tr>
              <th class="sticky">Total</th>
              ${t.mois.map(
                (m) => html`<td class="num">
                  <strong>${this.money(m.total)}</strong>
                  ${m.prevision !== null ? html`<div class="expected">≈ ${this.money(m.prevision)}</div>` : nothing}
                </td>`,
              )}
            </tr>
            ${t.locatif
              ? html`<tr class="rental">
                  <th class="sticky">Locatif</th>
                  ${t.mois.map((m) => html`<td class="num">${m.locatif ? this.money(m.locatif) : ""}</td>`)}
                </tr>`
              : nothing}
          </tfoot>
        </table>
      </div>
      <div class="foot muted">
        Un fournisseur ouvre son espace client, un mois sa page. ≈ : facture attendue, à son montant habituel.
      </div>`;
  }

  /** Barres empilées par fournisseur, du plus ancien mois au plus récent ; un clic ouvre le mois. */
  private chartView(d: LedgerAttributes): TemplateResult {
    const t = d.tableau;
    const months = [...t.mois].reverse();
    const sumOf = (cells: Cell[] | undefined) => (cells ?? []).reduce((a, c) => a + (c.montant ?? 0), 0);
    const stacks = months.map((m) => {
      let up = 0;
      let down = 0;
      const parts = t.fournisseurs.flatMap((p) => {
        const out: { p: string; from: number; to: number; expected: boolean }[] = [];
        const v = sumOf(m.cellules[p]);
        if (v > 0) out.push({ p, from: up, to: (up += v), expected: false });
        if (v < 0) out.push({ p, from: down, to: (down += v), expected: false });
        const e = m.prevu[p];
        if (e !== undefined && e > 0) out.push({ p, from: up, to: (up += e), expected: true });
        return out;
      });
      return { m, parts, up, down };
    });
    const top = Math.max(1, ...stacks.map((s) => s.up));
    const bottom = Math.min(0, ...stacks.map((s) => s.down));
    const scale = CHART_HEIGHT / (top - bottom);
    const y = (v: number) => (top - v) * scale;
    const width = 100 / Math.max(1, months.length);
    return html`<svg class="bars" viewBox="0 0 100 ${CHART_HEIGHT + 14}" preserveAspectRatio="none" role="img">
        <line class="axis" x1="0" x2="100" y1=${y(0)} y2=${y(0)}></line>
        <line class="grid" x1="0" x2="100" y1=${y(top)} y2=${y(top)}></line>
        ${stacks.map(
          (s, i) => svg`<g class="bar" @click=${() => this.open(s.m.cle)}>
            <title>${s.m.libelle} : ${this.money(s.m.total)}${s.m.prevision !== null ? ` (≈ ${this.money(s.m.prevision)} prévus)` : ""}</title>
            <rect class="hit" x=${i * width} y="0" width=${width} height=${CHART_HEIGHT}></rect>
            ${s.parts.map(
              (part) => svg`<rect x=${i * width + (width * (1 - CHART_BAR)) / 2} width=${width * CHART_BAR}
                y=${y(Math.max(part.from, part.to))} height=${Math.abs(part.to - part.from) * scale}
                fill=${this.color(part.p, t)} class=${part.expected ? "expected" : ""}></rect>`,
            )}
          </g>`,
        )}
      </svg>
      <div class="scale muted">${this.money(top)}</div>
      <div class="months">${months.map((m) => html`<span>${m.libelle.split(" ")[0]}</span>`)}</div>
      <div class="legend">
        ${t.fournisseurs.map((p) => html`<span>${this.dot(p, d)}${p}</span>`)}
        <span class="muted">clair : attendu</span>
      </div>`;
  }

  static override styles = css`
    :host {
      --op-gap: 8px;
      --op-scroll: 320px;
    }
    ha-card {
      overflow: hidden;
    }
    .title {
      margin: 0;
      padding: 16px 16px 4px;
      font-size: var(--ha-card-header-font-size, 22px);
      font-weight: 400;
      color: var(--ha-card-header-color, var(--primary-text-color));
    }
    .body > * {
      min-width: 0;
      flex-shrink: 0;
    }
    td.name {
      white-space: normal;
    }
    .body {
      box-sizing: border-box;
      padding: 8px 16px 16px;
      display: flex;
      flex-direction: column;
      gap: var(--op-gap);
    }
    .scroll {
      max-height: var(--op-scroll);
      overflow-y: auto;
    }
    .detail .scroll {
      max-height: none;
    }
    .hscroll {
      overflow-x: auto;
    }
    table {
      width: 100%;
      border-collapse: collapse;
      font-variant-numeric: tabular-nums;
    }
    td,
    th {
      padding: 6px 8px;
      border-bottom: 1px solid var(--divider-color);
      text-align: left;
      vertical-align: top;
      white-space: nowrap;
    }
    th {
      font-weight: 500;
      color: var(--secondary-text-color);
    }
    .num {
      text-align: right;
    }
    .muted {
      color: var(--secondary-text-color);
    }
    .credit {
      color: var(--success-color, #43a047);
    }
    .expected {
      color: var(--secondary-text-color);
      font-style: italic;
    }
    a {
      color: var(--primary-color);
      text-decoration: none;
    }
    a:hover {
      text-decoration: underline;
    }
    .pdf {
      font-size: 0.85em;
      font-weight: 500;
    }
    .dot {
      display: inline-block;
      width: 8px;
      height: 8px;
      border-radius: 50%;
      margin-right: 6px;
      vertical-align: middle;
    }
    .badge {
      font-size: 0.8em;
      padding: 2px 6px;
      border-radius: 10px;
      background: var(--secondary-background-color);
      color: var(--secondary-text-color);
    }
    .section {
      margin-top: 12px;
      font-weight: 500;
      color: var(--secondary-text-color);
    }
    .foot {
      display: flex;
      flex-wrap: wrap;
      align-items: baseline;
      gap: 12px;
      padding-top: 4px;
    }
    .foot .more {
      margin-left: auto;
    }
    .empty {
      color: var(--secondary-text-color);
      margin: 0;
    }
    .cross .sticky {
      position: sticky;
      left: 0;
      background: var(--card-background-color, var(--ha-card-background));
      z-index: 1;
      color: var(--primary-text-color);
    }
    /* Une ligne, un fournisseur : ses montants dans sa couleur (assombrie pour rester lisible),
       le fond légèrement teinté, colonne figée comprise. */
    .cross .provider td,
    .cross .provider th {
      background-color: var(--card-background-color, var(--ha-card-background));
      background-image: linear-gradient(
        color-mix(in srgb, var(--c) 9%, transparent),
        color-mix(in srgb, var(--c) 9%, transparent)
      );
    }
    .cross .provider td,
    .cross .provider td a {
      color: color-mix(in srgb, var(--c) 70%, var(--primary-text-color));
    }
    .cross .provider .expected {
      color: color-mix(in srgb, var(--c) 45%, var(--secondary-text-color));
    }
    .cross .provider th a {
      color: var(--primary-text-color);
    }
    .cross tbody tr + tr td,
    .cross tbody tr + tr th {
      border-top: 2px solid var(--card-background-color, var(--ha-card-background));
    }
    .cross tfoot th,
    .cross tfoot td {
      border-bottom: none;
      border-top: 2px solid var(--divider-color);
    }
    .cross tfoot .rental td,
    .cross tfoot .rental th {
      border-top: 1px solid var(--divider-color);
      color: var(--secondary-text-color);
    }
    svg.bars {
      width: 100%;
      height: 200px;
    }
    svg.bars .axis {
      stroke: var(--divider-color);
      stroke-width: 0.3;
    }
    svg.bars .hit {
      fill: transparent;
    }
    svg.bars .bar {
      cursor: pointer;
    }
    svg.bars .bar:hover .hit {
      fill: var(--secondary-background-color);
    }
    svg.bars rect.expected {
      opacity: 0.35;
    }
    svg.bars .grid {
      stroke: var(--divider-color);
      stroke-width: 0.2;
      stroke-dasharray: 1 1;
    }
    .scale {
      order: -1;
      font-size: 0.8em;
    }
    .months {
      overflow: hidden;
      display: flex;
      color: var(--secondary-text-color);
      font-size: 0.8em;
    }
    .months span {
      flex: 1;
      min-width: 0;
      overflow: hidden;
      text-align: center;
    }
    .legend {
      display: flex;
      flex-wrap: wrap;
      gap: 4px 12px;
      font-size: 0.85em;
    }
  `;
}

if (!customElements.get("openpaperless-card")) {
  customElements.define("openpaperless-card", OpenPaperlessCard);
}

/** Proposée dans le sélecteur de cartes de Home Assistant. */
interface CustomCardEntry {
  type: string;
  name: string;
  description: string;
}
declare global {
  interface Window {
    customCards?: CustomCardEntry[];
  }
}
window.customCards ??= [];
if (!window.customCards.some((c) => c.type === "openpaperless-card")) {
  window.customCards.push({
    type: "openpaperless-card",
    name: "OpenPaperless : factures",
    description: "Dépenses du mois, à payer, tableau croisé et graphique par fournisseur.",
  });
}
