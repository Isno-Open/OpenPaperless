/* Engendré par scripts/gen-types.ts depuis attributes.schema.json : ne pas modifier. */

/**
 * Attributs du capteur « Dépenses du mois », lus par la carte openpaperless-card. Définition unique : les types TypeScript de la carte en sont engendrés (frontend/scripts/gen-types.ts) et les essais de l'intégration vérifient que le capteur la respecte.
 */
export interface LedgerAttributes {
  /**
   * Dépenses à régler, la plus proche en premier.
   */
  a_venir: Row[];
  /**
   * Dépenses du mois en cours, dans l'ordre des dates.
   */
  ce_mois: Row[];
  /**
   * Documents de l'année écoulée, le plus récent en premier.
   */
  dernieres: Row[];
  tableau: Table;
}
export interface Row {
  fournisseur: string;
  date: string;
  echeance: string | null;
  montant: number | null;
  numero: string;
  /**
   * Lien signé vers le PDF, valable une semaine.
   */
  pdf: string | null;
}
export interface Table {
  /**
   * Fournisseurs de dépenses, par total décroissant.
   */
  fournisseurs: string[];
  /**
   * Fournisseur → son espace client.
   */
  liens: {
    [k: string]: string;
  };
  locatif: boolean;
  /**
   * Le mois en cours d'abord.
   */
  mois: Month[];
}
export interface Month {
  /**
   * « 2026-12 » : identifiant du mois, et de sa page.
   */
  cle: string;
  libelle: string;
  documents: MonthDocument[];
  /**
   * Fournisseur → ses dépenses du mois.
   */
  cellules: {
    [k: string]: Cell[];
  };
  /**
   * Fournisseur → montant attendu et pas encore facturé (mois en cours).
   */
  prevu: {
    [k: string]: number;
  };
  total: number;
  /**
   * Total prévu du mois, s'il reste des factures attendues.
   */
  prevision: number | null;
  locatif: number;
}
export interface MonthDocument {
  fournisseur: string;
  date: string;
  echeance: string | null;
  montant: number | null;
  numero: string;
  pdf: string | null;
  /**
   * Compte rendu de gérance : ni une dépense, ni vraiment un revenu.
   */
  locatif: boolean;
}
export interface Cell {
  montant: number | null;
  pdf: string | null;
}
