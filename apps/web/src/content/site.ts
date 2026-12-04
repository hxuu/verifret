/**
 * Landing page copy. Edit freely: the page renders these strings as they are.
 * Keep the keys. Figures marked "source" come from public tariffs; everything else is product description.
 */
export const site = {
  contactEmail: "contact@importcontrol.dz",
  nav: [
    { label: "Comment ça marche", href: "#parcours" },
    { label: "Les preuves", href: "#preuves" },
    { label: "Micro-importateurs", href: "#micro" },
    { label: "Tarifs", href: "#audit" },
  ],
  hero: {
    title: "Votre dossier d'importation, accepté du premier coup.",
    subtitle:
      "Par la banque à la domiciliation, par la douane à l'arrivée. Import Control lit vos proformas, factures, connaissements et relevés, applique chaque règle et vous rend un dossier prêt à signer, avec la preuve de chaque anomalie. Vous approuvez, votre transitaire déclare.",
    primary: { label: "Ouvrir la démo", href: "/demo" },
    secondary: { label: "Faire auditer un dossier", href: "#audit" },
    proof: "Chaque alerte cite la règle et la ligne exacte du document.",
    risk: "Premier dossier audité sans frais. Rien n'est envoyé sans votre accord.",
    document: {
      title: "Connaissement",
      status: "Projet reçu du fournisseur",
      rows: [
        ["Chargeur", "Ningbo Steelware Co., Ltd"],
        ["Destinataire", "SARL Atlas Équipement, Alger"],
        ["Port de chargement", "Ningbo, Chine"],
        ["Port de déchargement", "Alger"],
        ["Conteneur", "MSKU 482119 7, 40' Dry"],
        ["Date de mise à bord", "12/03/2026"],
      ],
      highlightRow: 5,
      slip: { title: "Domiciliation bancaire", ref: "N° 16-0045-2026-0312", date: "14/03/2026" },
      finding: "La mise à bord est datée deux jours avant la domiciliation. La banque refusera le dossier.",
      rule: "Règle R-S1-001, Note 01/DGC/2026",
    },
  },
  rules: [
    "Note 01/DGC/2026 : domiciliation avant embarquement",
    "Instruction 05-2026 : encours et fonds propres",
    "UCP 600, art. 14 : présentation sous 21 jours",
    "UCP 600, art. 18 : description de la marchandise",
    "UCP 600, art. 30 : tolérance de 10 %",
    "Décret exécutif 25-170 : micro-importation",
    "Décret exécutif 10-288 : commissionnaires en douane",
    "NIF à 15 ou 20 chiffres",
    "Codes d'activité NAE et position tarifaire",
    "ISO 6346 : numéro de conteneur",
  ],
  cost: {
    title: "Dix jours de trop au port, ça coûte combien ?",
    intro:
      "Au tarif public de surestaries de Maersk pour l'Algérie, payé en devises, au cours officiel d'environ 133 DA pour un dollar.",
    items: [
      { value: 76000, label: "Conteneur 40' Dry, 10 jours après la franchise", note: "45 USD par jour, puis 85 USD" },
      { value: 226000, label: "Conteneur 40' Reefer, 10 jours après la franchise", note: "110 USD par jour, puis 210 USD" },
    ],
    source: "Source : tarif import Algérie publié par Maersk. Le coût réel est plus élevé quand les devises sont achetées hors cours officiel.",
  },
  problem: {
    title: "Une date mal placée suffit à bloquer une importation.",
    columns: ["Ce qui arrive", "Ce que ça vous coûte", "La règle qui l'attrape"],
    rows: [
      { what: "Le fournisseur embarque avant que la domiciliation soit faite.", cost: "Dossier refusé par la banque, paiement bloqué, conteneur qui attend au port.", rule: "Verrou de chronologie, Note 01/DGC/2026" },
      { what: "Le poids brut diffère entre la facture, la liste de colisage et le connaissement.", cost: "Réserve à la douane, jours de surestaries facturés à vous, pas au transitaire.", rule: "Concordance des documents, UCP 600" },
      { what: "Vos encours auprès de toutes vos banques dépassent vos fonds propres.", cost: "Domiciliation refusée pour une importation de revente en l'état.", rule: "Surface financière, Instruction 05-2026" },
    ],
  },
  flow: {
    title: "Un dossier entre. Trois destinataires reçoivent des papiers propres.",
    intro: "Vos documents arrivent dans n'importe quel format. Chacun en ressort vérifié, avec ce qu'il faut pour celui qui le reçoit.",
    inputs: ["Proforma", "Facture commerciale", "Connaissement", "Relevés bancaires"],
    outputs: [
      { name: "Votre banque", what: "Dossier de domiciliation complet" },
      { name: "Votre transitaire", what: "Pack pré-audité" },
      { name: "Votre ERP", what: "Coût de revient par article" },
    ],
  },
  route: {
    title: "Du proforma à votre stock, un seul dossier suit la marchandise.",
    milestones: ["Proforma", "Domiciliation", "Mise à bord", "Arrivée au port", "Mainlevée", "Entrée en stock"],
    stages: [
      {
        name: "Avant l'embarquement",
        title: "Le dossier bancaire",
        from: 0,
        to: 2,
        points: [
          "Dossier complet selon les exigences de votre banque",
          "Proforma contrôlé, jamais réécrit",
          "Brouillons de la demande de domiciliation et de l'engagement",
          "Rapport de recevabilité, condition par condition",
          "Consigne au fournisseur : ne pas embarquer, ou feu vert",
        ],
      },
      {
        name: "Pendant le transit",
        title: "Le pack pour le transitaire",
        from: 2,
        to: 4,
        points: [
          "Facture, colisage, connaissement et lettre de crédit comparés",
          "Écarts surlignés côte à côte",
          "Demande de correction au fournisseur, en français et en anglais",
          "Pack pré-audité remis au transitaire",
        ],
      },
      {
        name: "Après l'arrivée",
        title: "Le coût de revient",
        from: 4,
        to: 5,
        points: [
          "Droits, fret, port et transit répartis par article",
          "PUMP recalculé",
          "Simulation des surestaries",
          "Fichier prêt pour DLG PC Stock, Odoo ou Sage",
        ],
      },
    ],
  },
  steps: {
    title: "Quatre étapes, et vous gardez la main à chacune.",
    items: [
      { who: "Vous", kind: "you", title: "Déposez vos documents", text: "PDF, scans, photos, Excel, en français, anglais, arabe ou chinois." },
      { who: "Import Control", kind: "us", title: "Nous lisons et vérifions", text: "Chaque valeur est extraite avec sa position dans le document, puis comparée à des règles écrites et versionnées." },
      { who: "Vous", kind: "you", title: "Vous approuvez et signez", text: "Rapport, formulaires, courriels au fournisseur : rien ne part sans votre clic." },
      { who: "Banque et transitaire", kind: "them", title: "Ils décident, sur un dossier propre", text: "La banque domicilie, le transitaire déclare sur ALCES. Nous ne faisons ni l'un ni l'autre." },
    ],
  },
  proof: {
    title: "Chaque alerte arrive avec sa preuve.",
    intro:
      "Une intelligence artificielle lit les documents. Elle ne décide de rien. Les décisions viennent de règles écrites, que vous pouvez lire, et chaque résultat montre d'où il vient.",
    finding: {
      rule: "R-S2-002",
      title: "Le poids brut ne concorde pas",
      docs: [
        { name: "Facture commerciale", field: "Poids brut", value: "12 400 kg", where: "page 1, ligne 14" },
        { name: "Liste de colisage", field: "Poids brut total", value: "12 040 kg", where: "page 2, total", off: true },
        { name: "Connaissement (projet)", field: "Gross weight", value: "12 400 kg", where: "page 1, case 9" },
      ],
      note: "Écart de 360 kg entre la liste de colisage et les deux autres documents.",
    },
    facts: [
      { title: "Des règles, pas des devinettes", text: "Chaque contrôle est une règle écrite, avec sa source réglementaire et sa date d'effet. La même entrée donne toujours le même résultat." },
      { title: "La valeur et sa place", text: "Chaque montant, date ou poids garde la page et la zone du document d'où il a été lu." },
      { title: "Vos données restent les vôtres", text: "Chaque entreprise est isolée dans sa propre partition de données. Le transitaire ne voit que ce que vous partagez." },
    ],
  },
  micro: {
    title: "Micro-importateur ? Vos plafonds sont surveillés à chaque voyage.",
    intro: "Pour les auto-entrepreneurs titulaires de l'activité micro-importation (décret exécutif 25-170). Un parcours à part, avec ses propres règles.",
    quota: { label: "Voyage à Istanbul, décembre", used: 1517000, cap: 1800000, trips: 1, tripsCap: 2 },
    checks: [
      "Carte d'auto-entrepreneur et autorisation générale en cours de validité",
      "1 800 000 DA par voyage, deux voyages par mois",
      "Marchandises exclues repérées : pharmacie, produits sensibles, autorisations spéciales",
      "Paiements uniquement depuis votre compte en devises",
      "Fiche de déclaration préalable, étiquettes, bons de livraison",
      "Droits de 5 %, IFU de 0,5 %, écriture du registre",
    ],
    note: "Vous déclarez vous-même sur la plateforme officielle. Le statut est personnel : un compte, une personne.",
  },
  limits: {
    title: "Ce que nous ne faisons pas, volontairement.",
    items: [
      { title: "Nous ne déclarons rien sur ALCES.", text: "La déclaration reste l'affaire de votre commissionnaire en douane agréé (décret exécutif 10-288). Nous lui remettons un dossier propre." },
      { title: "Nous ne remplaçons pas votre banque.", text: "Le rapport de recevabilité vous dit ce qui manque. La décision de domicilier reste celle de la banque." },
      { title: "Nous n'envoyons rien sans vous.", text: "Consigne au fournisseur, demande de correction, pack, export vers l'ERP : chaque sortie attend votre approbation." },
      { title: "Nous ne touchons pas à votre comptabilité.", text: "Nous produisons un fichier d'import pour votre ERP. Aucune écriture, aucune synchronisation dans votre dos." },
    ],
  },
  pricing: {
    title: "Un prix au nombre de documents traités.",
    intro: "Prix mensuels hors taxes pour un importateur PME. Les micro-importateurs, industriels et transitaires ont leur propre grille.",
    plans: [
      { name: "Plus", price: 14900, docs: 40, for: "2 importations complètes ou 5 dossiers bancaires", features: ["Dossier bancaire complet", "Encours et fonds propres", "Rapport de recevabilité"] },
      { name: "Pro", price: 29900, docs: 120, for: "environ 6 importations complètes", features: ["Tout Plus", "Audit avant arrivée et demandes de correction", "Pack pour le transitaire"], highlight: true },
      { name: "Max", price: 54900, docs: 300, for: "environ 15 importations complètes", features: ["Tout Pro", "Coût de revient, PUMP, export ERP", "10 utilisateurs, banques illimitées"] },
    ],
  },
  audit: {
    title: "Envoyez un dossier. Recevez le rapport.",
    text: "Choisissez une importation récente ou en cours. Nous vous rendons le rapport de recevabilité bancaire et la liste des écarts entre vos documents, avec la preuve de chacun.",
    primary: { label: "Faire auditer un dossier", subject: "Audit d'un dossier d'importation" },
    risk: "Premier dossier audité sans frais.",
  },
  footer: {
    line: "Import Control prépare et vérifie. La banque domicilie, le transitaire déclare, vous décidez.",
    demoNote: "Les noms, montants et documents montrés sur ce site sont fictifs.",
  },
} as const
