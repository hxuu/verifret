/**
 * Demo data. EVERYTHING HERE IS FICTITIOUS: companies, amounts, exchange rates, tariffs, banks, references.
 * Edit freely; the demo recalculates totals, ratios, landed costs, PUMP, demurrage, duty and IFU.
 * Keep the keys and the types.
 */

export type Status = "pass" | "block" | "warn" | "wait" | "done"

export const demo = {
  company: { name: "SARL Atlas Équipement", nif: "000216099012345", capital: 20_000_000, netEquity: 62_400_000, fiscalYear: 2025 },

  kpis: [
    { label: "Opérations en cours", value: 4 },
    { label: "Écarts trouvés ce mois", value: 17 },
    { label: "Dossiers bancaires acceptés", value: 6 },
    { label: "Surestaries évitées (DA, estimation)", value: 452000 },
  ],

  findingsByRule: [
    { rule: "Chronologie", count: 3 },
    { rule: "Poids CI/PL/B/L", count: 5 },
    { rule: "NIF", count: 2 },
    { rule: "Incoterm", count: 3 },
    { rule: "Pièces manquantes", count: 4 },
  ],

  operations: [
    { id: "IMP-2026-0142", title: "Articles ménagers inox", supplier: "Ningbo Steelware Co., Ltd", country: "Chine", amount: "50 000 EUR", category: "Revente en l'état", stage: "Étape 1 : banque", status: "warn" as Status, statusLabel: "À compléter", main: true },
    { id: "IMP-2026-0139", title: "Machine de conditionnement", supplier: "Foshan Packtech", country: "Chine", amount: "82 300 EUR", category: "Équipement", stage: "Étape 2 : audit", status: "block" as Status, statusLabel: "2 écarts" },
    { id: "IMP-2026-0131", title: "Granulés PEHD", supplier: "Petkim Ticaret", country: "Turquie", amount: "38 900 USD", category: "Intrant de production", stage: "Étape 3 : coût de revient", status: "pass" as Status, statusLabel: "Exporté vers Odoo" },
    { id: "IMP-2026-0127", title: "Pièces détachées pompes", supplier: "Idromeccanica SRL", country: "Italie", amount: "21 450 EUR", category: "Revente en l'état", stage: "Clôturée", status: "done" as Status, statusLabel: "Clôturée" },
  ],

  bank: {
    profile: "Banque fictive A, agence Alger-Centre (profil de démonstration)",
    documents: [
      { name: "Facture proforma", source: "proforma_NSW-2026-118.pdf", present: true },
      { name: "Registre de commerce", source: "RC_atlas.pdf", present: true },
      { name: "Carte NIF", source: "NIF_atlas.jpg", present: true },
      { name: "Bilan 2025 approuvé", source: "bilan_2025.pdf", present: true },
      { name: "Relevé d'encours, Banque fictive A", source: "encours_A_2026-02-28.pdf", present: true },
      { name: "Relevé d'encours, Banque fictive B", source: "encours_B_2026-02-27.pdf", present: false },
    ],
    encours: [
      { bank: "Banque fictive A", asOf: "28/02/2026", amount: 41_300_000 },
      { bank: "Banque fictive B", asOf: "27/02/2026", amount: 17_600_000 },
    ],
    proformaChecks: [
      { rule: "R-S1-030", label: "Fournisseur et importateur (nom, NIF) conformes aux fiches" },
      { rule: "R-S1-031", label: "Lignes et total : 50 000,00 EUR, écart 0,00" },
      { rule: "R-S1-032", label: "Devise EUR, Incoterm FOB Ningbo" },
      { rule: "R-S1-033", label: "Proforma du 02/03/2026, valable jusqu'au 02/04/2026" },
    ],
    forms: [
      { name: "Demande de domiciliation", fields: [["Importateur", "SARL Atlas Équipement"], ["NIF", "000216099012345"], ["Fournisseur", "Ningbo Steelware Co., Ltd"], ["Montant", "50 000,00 EUR"], ["Marchandise", "Articles ménagers en acier inoxydable"], ["Incoterm", "FOB Ningbo"]] },
      { name: "Engagement d'importation", fields: [["Importateur", "SARL Atlas Équipement"], ["Objet", "Revente en l'état"], ["Montant", "50 000,00 EUR"], ["Référence proforma", "NSW-2026-118 du 02/03/2026"]] },
      { name: "Déclaration des encours", fields: [["Banque fictive A", "41 300 000 DA au 28/02/2026"], ["Banque fictive B", "17 600 000 DA au 27/02/2026"], ["Total", "58 900 000 DA"], ["Actif net 2025", "62 400 000 DA"]] },
    ],
    domiciliation: { ref: "16-0045-2026-0312", date: "14/03/2026" },
    transport: { doc: "Connaissement (projet)", date: "12/03/2026", correctedDate: "18/03/2026", field: "Date de mise à bord, case 18" },
    supplierEmail: "export@ningbo-steelware.example",
  },

  audit: {
    findings: [
      {
        rule: "R-S2-002", title: "Le poids brut ne concorde pas", severity: "block" as Status, severityLabel: "Élevé",
        docs: [
          { name: "Facture commerciale", field: "Poids brut", value: "12 400 kg", where: "page 1, ligne 14" },
          { name: "Liste de colisage", field: "Poids brut total", value: "12 040 kg", where: "page 2, total", off: true },
          { name: "Connaissement (projet)", field: "Gross weight", value: "12 400 kg", where: "page 1, case 9" },
        ],
        ask: "Corriger le poids brut total de la liste de colisage (12 040 kg) pour qu'il corresponde à la facture et au connaissement (12 400 kg), ou justifier l'écart.",
        askEn: "Packing list gross weight (12,040 kg) must match the invoice and the bill of lading (12,400 kg), or explain the difference.",
      },
      {
        rule: "R-S2-101", title: "Le NIF de l'importateur a 19 chiffres", severity: "block" as Status, severityLabel: "Élevé",
        docs: [
          { name: "Facture commerciale", field: "Consignee tax ID", value: "0002160990123456789", where: "page 1, en-tête", off: true },
          { name: "Fiche société", field: "NIF", value: "000216099012345", where: "15 chiffres" },
        ],
        ask: "Remplacer le numéro d'identification fiscale du destinataire par 000216099012345.",
        askEn: "Replace the consignee tax ID with 000216099012345.",
      },
      {
        rule: "R-S2-003", title: "Port de chargement différent de l'Incoterm", severity: "warn" as Status, severityLabel: "À vérifier",
        docs: [
          { name: "Facture commerciale", field: "Incoterm", value: "FOB Ningbo", where: "page 1, ligne 6" },
          { name: "Connaissement (projet)", field: "Port of loading", value: "Shanghai", where: "page 1, case 5", off: true },
        ],
        ask: "Confirmer le port de chargement : la facture indique FOB Ningbo et le connaissement Shanghai.",
        askEn: "Confirm the port of loading: the invoice says FOB Ningbo, the bill of lading says Shanghai.",
      },
    ],
    pack: ["Facture commerciale corrigée", "Liste de colisage corrigée", "Connaissement définitif", "Certificat d'origine", "Synthèse de l'audit", "Valeurs extraites (CSV)"],
    transitaire: "Transit Express SARL (fictif)",
  },

  cost: {
    fx: 150.2,
    lines: [
      { sku: "INX-CAS-24", name: "Casseroles inox 24 cm", qty: 1200, unitEur: 12.5, stockQty: 340, pumpBefore: 2410 },
      { sku: "INX-POE-28", name: "Poêles inox 28 cm", qty: 800, unitEur: 16.25, stockQty: 120, pumpBefore: 3120 },
      { sku: "INX-COC-08", name: "Cocottes 8 L", qty: 400, unitEur: 31.0, stockQty: 60, pumpBefore: 5950 },
      { sku: "INX-USC-06", name: "Ustensiles, lot de 6", qty: 1000, unitEur: 9.6, stockQty: 410, pumpBefore: 1730 },
    ],
    receipts: [
      { label: "Droits de douane", amount: 1_126_500 },
      { label: "Fret maritime", amount: 615_800 },
      { label: "Port et manutention", amount: 214_000 },
      { label: "Honoraires du transitaire", amount: 95_000 },
      { label: "Transport jusqu'à l'entrepôt", amount: 60_000 },
    ],
    // Days after free time and USD per day, from Maersk's public Algeria import tariff (40-foot). USD converted at `usd`.
    usd: 133,
    tiers: {
      dry: [{ from: 1, to: 7, usd: 45 }, { from: 8, to: 75, usd: 85 }],
      reefer: [{ from: 1, to: 4, usd: 110 }, { from: 5, to: 27, usd: 210 }, { from: 28, to: 87, usd: 230 }],
    },
  },

  micro: {
    person: "Yasmine B. (fictive)",
    profile: [
      { label: "Carte d'auto-entrepreneur, activité 080101", detail: "Valable jusqu'au 11/05/2030" },
      { label: "Autorisation générale, Commerce extérieur", detail: "Valable jusqu'au 10/02/2027" },
      { label: "Affiliation CNAS (non-salariés)", detail: "Attestation du 03/01/2026" },
      { label: "Compte en devises à la BEA", detail: "Carte internationale enregistrée" },
      { label: "Résidence, aucune autre activité rémunérée", detail: "Attestations du 05/01/2026" },
    ],
    trip: { place: "Istanbul, Turquie", dates: "du 08/12/2026 au 12/12/2026", tripsThisMonth: 1, tripsCap: 2, cap: 1_800_000 },
    fx: 4.1,
    goods: [
      { name: "Robes et tuniques", qty: 120, valueTry: 148000, pay: "Carte BEA" },
      { name: "Coques de téléphone", qty: 600, valueTry: 54000, pay: "Carte BEA" },
      { name: "Linge de maison", qty: 90, valueTry: 76000, pay: "Carte BEA" },
      { name: "Crème dermatologique", qty: 200, valueTry: 22000, pay: "Carte BEA", flag: "Produit pharmaceutique : catégorie exclue (art. 9)", rule: "R-M-005" },
      { name: "Chocolats en boîte", qty: 150, valueTry: 18000, pay: "Carte BEA", flag: "Durée de vie restante 40 %, sous la moitié (art. 6)", rule: "R-M-007" },
      { name: "Montres", qty: 40, valueTry: 52000, pay: "Virement d'un tiers", flag: "Payé par un tiers, hors compte en devises (art. 7)", rule: "R-M-004" },
    ],
    rates: { duty: 0.05, ifu: 0.005, margin: 0.3 },
  },
}

export type Demo = typeof demo
