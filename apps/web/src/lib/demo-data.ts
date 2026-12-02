import { computeOpportunityScore } from "./scoring";
import type {
  CompetitorProfile,
  ConsumerProblem,
  EvidenceReference,
  IntelligenceFilters,
  IntelligenceReportSummary,
  ProductOpportunity,
  TrendSignal,
} from "./types";

/**
 * CLEARLY LABELED DEMONSTRATION DATASET (Phase 1)
 * Every record enforces:
 *   isDemo: true
 *   dataOrigin: "demo_seed"
 *   verificationStatus: "demonstration"
 * Never presented as live verified market observations.
 */

export const VERTICALS = [
  {
    slug: "fashion-streetwear",
    name: "Fashion & Streetwear",
    description: "Apparel, denim, essentials, humid-climate workwear, and independent streetwear.",
    isPrimaryVertical: true,
    categories: [
      { slug: "heavyweight-essentials", name: "Heavyweight Essentials & Tees" },
      { slug: "climate-adaptable-apparel", name: "Humid-Climate & Breathable Apparel" },
      { slug: "denim-bottoms", name: "Denim & Bottoms" },
    ],
  },
  {
    slug: "beauty-skincare",
    name: "Beauty & Skincare",
    description: "Daily SPF, barrier-repair moisturizers, active serums, and skin-tone inclusive care.",
    isPrimaryVertical: true,
    categories: [
      { slug: "sunscreens-spf", name: "Sunscreens & Daily SPF" },
      { slug: "barrier-moisturizers", name: "Barrier-Repair Moisturizers" },
      { slug: "active-serums-packaging", name: "Active Serums & Dispensing" },
    ],
  },
  {
    slug: "lifestyle-consumer",
    name: "Lifestyle & Consumer Products",
    description: "Extensible vertical template — ready for Phase 2 CSV/API ingestion.",
    isPrimaryVertical: false,
    categories: [{ slug: "everyday-carry", name: "Everyday Carry & Homeware" }],
  },
] as const;

export const GEOGRAPHY_OPTIONS = [
  "All",
  "India",
  "United States",
  "United Kingdom",
  "European Union",
  "Southeast Asia",
];

export const SOURCE_OPTIONS = [
  "All",
  "Reddit API (Demo)",
  "YouTube Comments (Demo)",
  "CSV Review Sample (Demo)",
  "Public RSS (Demo)",
];

export const TIME_PERIOD_OPTIONS = [
  { value: "all", label: "Last 6 Months" },
  { value: "90d", label: "Last 90 Days" },
  { value: "30d", label: "Last 30 Days" },
];

function demoEvidence(
  id: string,
  sourceChannel: string,
  sourceLabel: string,
  excerpt: string,
  geography: string,
  observedAt: string,
  sentiment: EvidenceReference["sentiment"],
  demandTier: EvidenceReference["demandTier"]
): EvidenceReference {
  return {
    id,
    sourceChannel,
    sourceLabel: `[DEMO SAMPLE] ${sourceLabel}`,
    sourceUrl: null,
    excerpt,
    geography,
    observedAt,
    sentiment,
    demandTier,
    isDeduplicatedCanonical: true,
    isDemo: true,
    dataOrigin: "demo_seed",
    verificationStatus: "demonstration",
  };
}

export const DEMO_PROBLEMS: ConsumerProblem[] = [
  {
    id: "prob-beau-01",
    slug: "humid-climate-spf-pilling-white-cast-eye-sting",
    title:
      "Daily SPF 50 sunscreens pill under makeup, leave ash-grey cast on medium-deep skin, or sting eyes in humidity",
    explanation:
      "Skincare consumers in high-UV, humid metros consistently abandon daily sunscreen reapplication because affordable broad-spectrum formulas either leave a purple/grey mineral cast on Fitzpatrick IV–VI skin tones, migrate into eyes with sweat, or pill into flakes when layered over niacinamide or moisturizer.",
    industrySlug: "beauty-skincare",
    industryName: "Beauty & Skincare",
    categorySlug: "sunscreens-spf",
    categoryName: "Sunscreens & Daily SPF",
    independentObservationCount: 231,
    rawMentionCount: 318,
    sourceChannels: ["Reddit API (Demo)", "YouTube Comments (Demo)", "CSV Review Sample (Demo)"],
    geographicContext: ["India", "United States", "United Kingdom"],
    consumerSegments: ["Medium-to-Deep Skin Tones", "Oily / Humid-Climate Skincare Buyers"],
    firstObservedAt: "2026-04-10",
    lastObservedAt: "2026-11-30",
    recentActivity30d: 68,
    sentiment: "very_negative",
    recurrence: "Accelerating weekly across 3 independent demo channels",
    severity: "critical",
    confidence: "high",
    activitySeries: [
      { period: "Jul 26", independentObservations: 31, rawMentions: 43 },
      { period: "Aug 26", independentObservations: 39, rawMentions: 54 },
      { period: "Sep 26", independentObservations: 46, rawMentions: 63 },
      { period: "Oct 26", independentObservations: 53, rawMentions: 73 },
      { period: "Nov 26", independentObservations: 62, rawMentions: 85 },
    ],
    supportingObservations: [
      demoEvidence(
        "ev-07",
        "Reddit API (Demo)",
        "r/IndianSkincareAddicts sunscreen megathread",
        "Tried 6 viral gel sunscreens under ₹700—every single one either burns my eyes after 20 minutes of walking outside or balls up under tinted moisturizer.",
        "India",
        "2026-11-24",
        "very_negative",
        "purchase_intention"
      ),
      demoEvidence(
        "ev-08",
        "YouTube Comments (Demo)",
        "Dermatologist SPF reapplication review",
        "Need an actual sweat-resistant fluid with transparent photostability test proof, not another greasy cream claiming 'invisible finish'.",
        "United States",
        "2026-11-28",
        "negative",
        "purchase_intention"
      ),
      demoEvidence(
        "ev-12",
        "CSV Review Sample (Demo)",
        "D2C Skincare post-purchase survey batch",
        "Zero cast initially, then turns noticeably chalky around eyebrows and hairline once humidity crosses 70%.",
        "United Kingdom",
        "2026-11-29",
        "negative",
        "interest"
      ),
    ],
    linkedOpportunityIds: ["opp-beau-01"],
    isDemo: true,
    dataOrigin: "demo_seed",
    verificationStatus: "demonstration",
  },
  {
    id: "prob-fash-01",
    slug: "heavyweight-tee-collar-warping-and-shrinkage",
    title: "Mid-tier heavyweight tees lose collar structure and shrink vertically after 3–5 washes",
    explanation:
      "Consumers purchasing ₹1,400–₹2,800 ($25–$55) 'heavyweight' 220–260 GSM streetwear T-shirts repeatedly report bacon-neck rib deformation and 1.5–2 inch vertical length shrinkage despite cold washes. Brands heavily market jersey GSM while omitting sanforized pre-shrink finishing and elastane-reinforced high-density neck ribs.",
    industrySlug: "fashion-streetwear",
    industryName: "Fashion & Streetwear",
    categorySlug: "heavyweight-essentials",
    categoryName: "Heavyweight Essentials & Tees",
    independentObservationCount: 184,
    rawMentionCount: 247,
    sourceChannels: ["Reddit API (Demo)", "YouTube Comments (Demo)", "CSV Review Sample (Demo)"],
    geographicContext: ["India", "United States", "United Kingdom"],
    consumerSegments: ["Gen Z Streetwear Buyers", "Minimalist Everyday Wardrobe"],
    firstObservedAt: "2026-06-14",
    lastObservedAt: "2026-11-28",
    recentActivity30d: 49,
    sentiment: "very_negative",
    recurrence: "Recurring weekly across 3 independent demo channels",
    severity: "high",
    confidence: "high",
    activitySeries: [
      { period: "Jul 26", independentObservations: 19, rawMentions: 26 },
      { period: "Aug 26", independentObservations: 28, rawMentions: 39 },
      { period: "Sep 26", independentObservations: 36, rawMentions: 48 },
      { period: "Oct 26", independentObservations: 44, rawMentions: 59 },
      { period: "Nov 26", independentObservations: 57, rawMentions: 75 },
    ],
    supportingObservations: [
      demoEvidence(
        "ev-01",
        "Reddit API (Demo)",
        "r/IndianFashionAddicts thread cluster",
        "Paid ₹1,999 for a 240 GSM oversized tee—felt great on day one, then after four cold washes the neck rib rippled and it turned boxy-short.",
        "India",
        "2026-11-18",
        "very_negative",
        "purchase_intention"
      ),
      demoEvidence(
        "ev-02",
        "YouTube Comments (Demo)",
        "Heavyweight blanks comparison video",
        "Every D2C streetwear brand advertises GSM now, almost none specify collar rib weight or sanforized pre-shrink specs.",
        "United States",
        "2026-11-22",
        "negative",
        "interest"
      ),
      demoEvidence(
        "ev-03",
        "CSV Review Sample (Demo)",
        "Post-purchase review batch #04",
        "Length shrank 4 cm after two air-dried washes. Would happily pay slightly more for a collar that stays flat past month two.",
        "United Kingdom",
        "2026-11-26",
        "negative",
        "purchase_intention"
      ),
    ],
    linkedOpportunityIds: ["opp-fash-01"],
    isDemo: true,
    dataOrigin: "demo_seed",
    verificationStatus: "demonstration",
  },
  {
    id: "prob-fash-03",
    slug: "petite-tall-curvy-denim-waist-gap",
    title: "Standard denim grading causes severe back-waist gapping and inconsistent inseam lengths",
    explanation:
      "Consumers with wider hip-to-waist ratios or non-average heights (under 5'3\" or over 5'9\") cite high return rates and mandatory tailoring costs when buying D2C straight-leg or wide-leg jeans. Brands shorten hems without re-grading knee placement or rise geometry.",
    industrySlug: "fashion-streetwear",
    industryName: "Fashion & Streetwear",
    categorySlug: "denim-bottoms",
    categoryName: "Denim & Bottoms",
    independentObservationCount: 163,
    rawMentionCount: 219,
    sourceChannels: ["Reddit API (Demo)", "YouTube Comments (Demo)", "CSV Review Sample (Demo)"],
    geographicContext: ["United States", "United Kingdom", "India"],
    consumerSegments: ["Petite & Tall Shoppers", "Curvy Proportion Buyers"],
    firstObservedAt: "2026-04-20",
    lastObservedAt: "2026-11-29",
    recentActivity30d: 41,
    sentiment: "very_negative",
    recurrence: "Persistent year-round complaint with high return frustration",
    severity: "critical",
    confidence: "high",
    activitySeries: [
      { period: "Jul 26", independentObservations: 28, rawMentions: 38 },
      { period: "Aug 26", independentObservations: 31, rawMentions: 42 },
      { period: "Sep 26", independentObservations: 32, rawMentions: 43 },
      { period: "Oct 26", independentObservations: 35, rawMentions: 47 },
      { period: "Nov 26", independentObservations: 37, rawMentions: 49 },
    ],
    supportingObservations: [
      demoEvidence(
        "ev-06",
        "Reddit API (Demo)",
        "r/PetiteFashionAdvice denim fit breakdown",
        "If it fits my thighs there is a 3-inch gap at the lower back. Hemming wide-leg jeans ruins the leg taper every time.",
        "United States",
        "2026-11-19",
        "very_negative",
        "purchase_intention"
      ),
      demoEvidence(
        "ev-13",
        "CSV Review Sample (Demo)",
        "Returns reason analysis export",
        "Ordered three sizes across two lengths—still have to pay a tailor ₹600 to take in the waistband.",
        "India",
        "2026-11-25",
        "negative",
        "interest"
      ),
    ],
    linkedOpportunityIds: ["opp-fash-03"],
    isDemo: true,
    dataOrigin: "demo_seed",
    verificationStatus: "demonstration",
  },
  {
    id: "prob-beau-02",
    slug: "barrier-moisturizers-too-occlusive-for-acne-prone-skin",
    title: "Ceramide barrier-repair creams feel greasy and trigger clogged pores in humid or acne-prone routines",
    explanation:
      "Semantic clustering groups complaints like 'leaves a sticky film', 'feels heavy and suffocating', and 'breaks me out around the jaw' into one formulation gap: consumers recovering from retinoid or exfoliant overuse need lipid barrier restoration without heavy petrolatum/shea occlusives.",
    industrySlug: "beauty-skincare",
    industryName: "Beauty & Skincare",
    categorySlug: "barrier-moisturizers",
    categoryName: "Barrier-Repair Moisturizers",
    independentObservationCount: 158,
    rawMentionCount: 204,
    sourceChannels: ["Reddit API (Demo)", "CSV Review Sample (Demo)", "Public RSS (Demo)"],
    geographicContext: ["India", "United States", "European Union"],
    consumerSegments: ["Acne-Prone Retinoid Users", "Sensitive Combination Skin"],
    firstObservedAt: "2026-06-01",
    lastObservedAt: "2026-11-29",
    recentActivity30d: 44,
    sentiment: "negative",
    recurrence: "Recurring weekly with semantically clustered texture complaints",
    severity: "high",
    confidence: "high",
    activitySeries: [
      { period: "Jul 26", independentObservations: 20, rawMentions: 26 },
      { period: "Aug 26", independentObservations: 27, rawMentions: 35 },
      { period: "Sep 26", independentObservations: 33, rawMentions: 42 },
      { period: "Oct 26", independentObservations: 37, rawMentions: 48 },
      { period: "Nov 26", independentObservations: 41, rawMentions: 53 },
    ],
    supportingObservations: [
      demoEvidence(
        "ev-09",
        "Reddit API (Demo)",
        "r/SkincareAddiction barrier repair thread",
        "My moisturizer makes my skin feel greasy and leaves a sticky layer within an hour, yet gel moisturizers aren't enough when using adapalene.",
        "United States",
        "2026-11-25",
        "negative",
        "purchase_intention"
      ),
      demoEvidence(
        "ev-10",
        "CSV Review Sample (Demo)",
        "Sensitive skincare D2C reviews",
        "Why do all ceramide creams assume everyone has desert-dry winter skin? I hate how heavy this product feels in 30°C weather.",
        "India",
        "2026-11-27",
        "negative",
        "interest"
      ),
    ],
    linkedOpportunityIds: ["opp-beau-02"],
    isDemo: true,
    dataOrigin: "demo_seed",
    verificationStatus: "demonstration",
  },
  {
    id: "prob-fash-02",
    slug: "humid-climate-opaque-breathable-workwear",
    title: "Breathable summer linen and cotton workwear is frequently sheer or wrinkles within 30 minutes",
    explanation:
      "Urban professionals in humid metros (Mumbai, Bengaluru, Singapore, Austin) describe a persistent tradeoff: lightweight breathable shirts and trousers turn translucent under office lighting or require constant steaming, while structured synthetic blends trap heat and sweat odor during commutes.",
    industrySlug: "fashion-streetwear",
    industryName: "Fashion & Streetwear",
    categorySlug: "climate-adaptable-apparel",
    categoryName: "Humid-Climate & Breathable Apparel",
    independentObservationCount: 142,
    rawMentionCount: 191,
    sourceChannels: ["Reddit API (Demo)", "Public RSS (Demo)", "CSV Review Sample (Demo)"],
    geographicContext: ["India", "United States", "Southeast Asia"],
    consumerSegments: ["Urban Commuters", "Warm-Climate Office Professionals"],
    firstObservedAt: "2026-05-03",
    lastObservedAt: "2026-11-27",
    recentActivity30d: 38,
    sentiment: "negative",
    recurrence: "Consistent monthly demand across tropical & humid urban threads",
    severity: "high",
    confidence: "medium",
    activitySeries: [
      { period: "Jul 26", independentObservations: 22, rawMentions: 30 },
      { period: "Aug 26", independentObservations: 27, rawMentions: 36 },
      { period: "Sep 26", independentObservations: 29, rawMentions: 39 },
      { period: "Oct 26", independentObservations: 31, rawMentions: 41 },
      { period: "Nov 26", independentObservations: 33, rawMentions: 45 },
    ],
    supportingObservations: [
      demoEvidence(
        "ev-04",
        "Reddit API (Demo)",
        "r/IndianFashionAddicts summer office wear",
        "Every white linen shirt under ₹3,000 is completely see-through, and the polyester-viscose alternatives feel like a plastic bag in 80% humidity.",
        "India",
        "2026-11-15",
        "negative",
        "purchase_intention"
      ),
      demoEvidence(
        "ev-05",
        "CSV Review Sample (Demo)",
        "Commuter apparel feedback log",
        "Need trousers that drape like tailored wool but survive a humid train ride without clinging or creasing behind the knees.",
        "United States",
        "2026-11-21",
        "negative",
        "interest"
      ),
    ],
    linkedOpportunityIds: ["opp-fash-02"],
    isDemo: true,
    dataOrigin: "demo_seed",
    verificationStatus: "demonstration",
  },
  {
    id: "prob-beau-03",
    slug: "vitamin-c-dropper-oxidation-waste",
    title: "L-Ascorbic acid serums in clear or standard dropper bottles oxidize orange before half the bottle is used",
    explanation:
      "Consumers purchasing affordable active serums ($12–$32 / ₹599–₹1,499) report rapid oxidation, metallic odor, and leaking dropper collars during travel—leading to distrust of ingredient efficacy and weak repeat purchases.",
    industrySlug: "beauty-skincare",
    industryName: "Beauty & Skincare",
    categorySlug: "active-serums-packaging",
    categoryName: "Active Serums & Dispensing",
    independentObservationCount: 119,
    rawMentionCount: 152,
    sourceChannels: ["YouTube Comments (Demo)", "Reddit API (Demo)", "CSV Review Sample (Demo)"],
    geographicContext: ["United States", "India", "United Kingdom"],
    consumerSegments: ["Ingredient-Literate Skincare Buyers", "Budget Active Users"],
    firstObservedAt: "2026-06-22",
    lastObservedAt: "2026-11-26",
    recentActivity30d: 29,
    sentiment: "negative",
    recurrence: "Consistent bi-weekly dissatisfaction across serum reviews",
    severity: "moderate",
    confidence: "medium",
    activitySeries: [
      { period: "Jul 26", independentObservations: 18, rawMentions: 23 },
      { period: "Aug 26", independentObservations: 22, rawMentions: 28 },
      { period: "Sep 26", independentObservations: 25, rawMentions: 32 },
      { period: "Oct 26", independentObservations: 26, rawMentions: 33 },
      { period: "Nov 26", independentObservations: 28, rawMentions: 36 },
    ],
    supportingObservations: [
      demoEvidence(
        "ev-11",
        "YouTube Comments (Demo)",
        "Affordable Vitamin C stability test",
        "Mine arrived pale yellow and turned dark amber in three weeks because the glass dropper lets air in twice a day.",
        "India",
        "2026-11-20",
        "negative",
        "interest"
      ),
    ],
    linkedOpportunityIds: ["opp-beau-03"],
    isDemo: true,
    dataOrigin: "demo_seed",
    verificationStatus: "demonstration",
  },
];

const problemsById = Object.fromEntries(DEMO_PROBLEMS.map((p) => [p.id, p]));

export const DEMO_OPPORTUNITIES: ProductOpportunity[] = [
  {
    id: "opp-beau-01",
    slug: "sweatproof-no-sting-invisible-fluid-spf50",
    title: "Zero-Cast, No-Eye-Sting Humid-Climate Fluid SPF 50+ with Published Photostability Proof",
    industrySlug: "beauty-skincare",
    industryName: "Beauty & Skincare",
    categorySlug: "sunscreens-spf",
    categoryName: "Sunscreens & Daily SPF",
    primaryProblemId: "prob-beau-01",
    consumerProblemSolved:
      "Eliminates ash-grey cast on medium-to-deep skin tones, eye migration/stinging during humid commutes, and silicone-film pilling under daily moisturizers or makeup.",
    targetCustomer:
      "Daily SPF wearers (Fitzpatrick III–VI) in warm, humid urban markets seeking re-applicable non-greasy UV protection.",
    evidenceOfDemand:
      "231 independent demo observations (318 raw mentions deduplicated) with +100% 5-month activity growth and explicit brand-switching intent in sample discussions.",
    supportingComplaints: problemsById["prob-beau-01"].supportingObservations,
    existingCompetingSolutions:
      "Mass pharmacy chemical sunscreens (frequent eye sting & greasy finish) and indie gel sunscreens (often lack independent in-vivo SPF/PA test disclosures or sweat resistance).",
    identifiedMarketGap:
      "Lack of affordable ($14–$22 / ₹650–₹999) next-gen UV-filter fluid sunscreens that publish third-party ISO 24444 test certificates alongside verified zero-pilling compatibility tests.",
    proposedProductConcept:
      "Water-light hybrid emulsion utilizing photostable new-gen filters (Tinosorb S / Uvinul A Plus where permitted), zero volatile fragrance, ophthalmologist-tested no-sting base, packaged in an airless 50ml measured-dose pump with QR-linked batch SPF certification.",
    potentialDifferentiators: [
      "Batch-level third-party ISO 24444 & PA++++ verification QR code on carton",
      "Formulated without common eye-migrating filters (e.g., avobenzone/oxybenzone)",
      "Tested over top 10 niacinamide/hyaluronic serums for zero pilling",
    ],
    possiblePricePositioning:
      "Accessible Clinical D2C: ₹749–₹949 (India) / $18–$24 (US/UK) for 50ml [Hypothesis — requires WTP validation]",
    commercialRisks: [
      "Regional UV-filter regulatory approval differs sharply between FDA (US) and CDSCO/EU markets",
      "In-vivo SPF clinical testing adds upfront R&D cost and 8–12 week lead time",
      "High customer acquisition cost in crowded skincare ad auctions",
    ],
    recommendedValidationExperiment:
      "Run a 30-person humid-climate blind wear-test panel (Fitzpatrick IV–VI) comparing pilling & eye-sting against two category leaders, paired with a landing page waitlist testing price sensitivity at ₹749 vs ₹949.",
    explicitAssumptions: [
      "Assumes consumers value verifiable lab test transparency enough to switch from incumbent pharmacy brands.",
      "Price positioning is an untested hypothesis; no TAM or revenue projection is fabricated.",
      "Current evidence originates from the clearly labeled Demonstration Dataset until live connectors are synced.",
    ],
    sourceReferences: [
      "[DEMO SAMPLE] r/IndianSkincareAddicts sunscreen megathread",
      "[DEMO SAMPLE] Dermatologist SPF reapplication review",
      "[DEMO SAMPLE] D2C Skincare post-purchase survey batch",
    ],
    geography: "India, United States & United Kingdom",
    consumerSegment: "Oily / Humid-Climate Skincare Buyers",
    status: "validating",
    score: computeOpportunityScore(
      {
        problemRecurrence: 92,
        evidenceQuality: 88,
        demandMomentum: 90,
        competitiveWhitespace: 78,
        commercialRelevance: 89,
        feasibility: 68,
        dataCoverage: 82,
      },
      {
        problemRecurrence: "Highest independent observation count (231) across the beauty vertical.",
        evidenceQuality: "Specific, multi-channel failure modes (eye sting, pilling, cast) with switching intent.",
        demandMomentum: "Observations doubled from 31/mo to 62/mo across 5-month demo window.",
        competitiveWhitespace: "Crowded SKU shelf, but genuine trust gap around lab-verified sweatproof fluids.",
        commercialRelevance: "High repeat-purchase cadence (daily consumable, 45–60 day replenishment).",
        feasibility: "Moderate due to regulatory filter constraints and ISO testing timelines.",
        dataCoverage: "Well represented in India/US demo samples; EU coverage remains limited.",
      }
    ),
    isDemo: true,
    dataOrigin: "demo_seed",
    verificationStatus: "demonstration",
  },
  {
    id: "opp-fash-01",
    slug: "spec-verified-pre-shrunk-heavyweight-essential-tee",
    title: "Spec-Verified 250 GSM Pre-Shrunk Heavyweight Tee with Guaranteed Zero-Bacon Collar Rib",
    industrySlug: "fashion-streetwear",
    industryName: "Fashion & Streetwear",
    categorySlug: "heavyweight-essentials",
    categoryName: "Heavyweight Essentials & Tees",
    primaryProblemId: "prob-fash-01",
    consumerProblemSolved:
      "Resolves post-wash collar rippling, vertical shrinkage, and opaque fabric claims in mid-priced streetwear basics.",
    targetCustomer:
      "Quality-conscious streetwear & capsule-wardrobe buyers frustrated by disposable ₹1,500–₹2,500 / $30–$50 tees.",
    evidenceOfDemand:
      "184 independent demo observations (247 raw mentions deduplicated) rising from 19 to 57 monthly discussions, frequently mentioning wash-durability tests and willingness to switch.",
    supportingComplaints: problemsById["prob-fash-01"].supportingObservations,
    existingCompetingSolutions:
      "Fast-fashion oversized tees (inconsistent shrinkage), luxury blanks ($75–$110+, price-prohibitive), and D2C streetwear drops focusing on graphic prints over textile engineering.",
    identifiedMarketGap:
      "Transparent garment-engineering essentials in the $32–$44 / ₹1,699–₹2,199 tier publishing shrinkage tolerances (<2%), collar rib GSM (320+ GSM 1x1 cotton-elastane), and 20-wash test photos.",
    proposedProductConcept:
      "Core 4-colorway sanforized combed-cotton 250 GSM jersey tee featuring a 2.5cm double-needle bound collar rib with 5% Lycra recovery core, garment-washed prior to cutting, backed by a 1-year collar-shape replacement pledge.",
    potentialDifferentiators: [
      "Published lab wash-test card (shrinkage % after 20 home washes) on product page",
      "High-recovery 340 GSM neck rib engineered against collar warping",
      "Transparent mill origin & stitch-density specification sheet",
    ],
    possiblePricePositioning:
      "Premium Accessible Basics: ₹1,799–₹2,199 (India) / $34–$42 (US/UK) [Hypothesis — requires WTP validation]",
    commercialRisks: [
      "Higher CMT and pre-shrunk fabric waste compress initial batch gross margin",
      "Essentials face low initial visual differentiation in paid social creatives",
      "Size-curve inventory risk across 6 sizes and 4 colorways",
    ],
    recommendedValidationExperiment:
      "Produce 50 sample units across 2 silhouettes, run a documented 20-wash durability comparison against 3 popular competitors, and test pre-order deposit conversion via a dedicated spec-transparency landing page.",
    explicitAssumptions: [
      "Assumes 20-wash durability proof meaningfully lowers CAC and drives organic word-of-mouth.",
      "Replacement guarantee abuse rate is unknown and must be modeled after pilot.",
      "Evidence is from the Demonstration Dataset pending live Reddit/CSV ingestion.",
    ],
    sourceReferences: [
      "[DEMO SAMPLE] r/IndianFashionAddicts thread cluster",
      "[DEMO SAMPLE] Heavyweight blanks comparison video",
      "[DEMO SAMPLE] Post-purchase review batch #04",
    ],
    geography: "India, United States & United Kingdom",
    consumerSegment: "Gen Z Streetwear Buyers",
    status: "under_review",
    score: computeOpportunityScore(
      {
        problemRecurrence: 86,
        evidenceQuality: 85,
        demandMomentum: 88,
        competitiveWhitespace: 74,
        commercialRelevance: 84,
        feasibility: 86,
        dataCoverage: 79,
      },
      {
        problemRecurrence: "184 deduplicated complaints with clear 5-month upward trajectory.",
        evidenceQuality: "Specific physical failure criteria (collar bacon, cm shrinkage) verifiable in testing.",
        demandMomentum: "3x monthly increase in sample window (19 to 57 independent mentions).",
        competitiveWhitespace: "Many blanks exist, but few compete on verifiable collar & shrinkage warranties.",
        commercialRelevance: "Strong anchor SKU for repeat bundles and low-seasonality inventory.",
        feasibility: "High manufacturing feasibility with Tiruppur/Portugal knitwear mills.",
        dataCoverage: "Covers 3 geographies across 3 channels in demo sample.",
      }
    ),
    isDemo: true,
    dataOrigin: "demo_seed",
    verificationStatus: "demonstration",
  },
  {
    id: "opp-beau-02",
    slug: "weightless-ceramide-gel-milk-for-retinoid-acne-skin",
    title: "Non-Comedogenic Weightless Ceramide Gel-Milk for Acne-Prone & Humid-Climate Barrier Repair",
    industrySlug: "beauty-skincare",
    industryName: "Beauty & Skincare",
    categorySlug: "barrier-moisturizers",
    categoryName: "Barrier-Repair Moisturizers",
    primaryProblemId: "prob-beau-02",
    consumerProblemSolved:
      "Delivers 3:1:1 ceramide-cholesterol-fatty acid barrier repair without greasy, heavy, or pore-clogging occlusive bases.",
    targetCustomer:
      "Combination, oily, and acne-prone consumers using retinoids, benzoyl peroxide, or exfoliating acids.",
    evidenceOfDemand:
      "158 independent demo observations semantically clustered across 'greasy', 'sticky film', and 'heavy cream' complaints.",
    supportingComplaints: problemsById["prob-beau-02"].supportingObservations,
    existingCompetingSolutions:
      "Thick pharmacy barrier balms (too heavy for humid day wear) and basic hyaluronic gels (insufficient lipid barrier repair).",
    identifiedMarketGap:
      "True lamellar lipid-ratio barrier emulsion formulated in a breathable, silicone-light, fragrance-free milk-gel vehicle.",
    proposedProductConcept:
      "50ml airless pump barrier gel-milk combining ceramides NP/AP/EOP, 2% panthenol, and lightweight non-comedogenic emollients designed specifically to layer cleanly under daily SPF without shine.",
    potentialDifferentiators: [
      "Explicitly formulated without heavy waxes, shea butter, or essential oils",
      "Tested for zero pilling under matte and fluid sunscreens",
      "Clear comedogenicity & humidity-comfort wear ratings",
    ],
    possiblePricePositioning:
      "Mid-Tier Clinical: ₹599–₹799 (India) / $19–$26 (US/EU) [Hypothesis — requires WTP validation]",
    commercialRisks: [
      "Emulsion stability for true lamellar ceramides in ultra-light textures requires experienced formulation chemists",
      "High skepticism around 'non-comedogenic' marketing claims without real user trials",
    ],
    recommendedValidationExperiment:
      "Recruit 25 active tretinoin/adapalene users in humid cities for a 14-day split-face texture and irritation log comparing two bench emulsion viscosities.",
    explicitAssumptions: [
      "Assumes consumers actively distinguish lipid barrier repair from basic humectant hydration.",
      "Pricing and repeat cadence are hypotheses until validated with pilot cohort.",
    ],
    sourceReferences: [
      "[DEMO SAMPLE] r/SkincareAddiction barrier repair thread",
      "[DEMO SAMPLE] Sensitive skincare D2C reviews",
    ],
    geography: "India, United States & European Union",
    consumerSegment: "Acne-Prone Retinoid Users",
    status: "detected",
    score: computeOpportunityScore(
      {
        problemRecurrence: 81,
        evidenceQuality: 82,
        demandMomentum: 79,
        competitiveWhitespace: 83,
        commercialRelevance: 85,
        feasibility: 75,
        dataCoverage: 74,
      },
      {
        problemRecurrence: "158 deduplicated mentions coalesced via semantic texture clustering.",
        evidenceQuality: "Clear unmet need bridging heavy creams and weak gels.",
        demandMomentum: "Steady upward trend tied to growing retinoid/active adoption.",
        competitiveWhitespace: "Strong gap between occlusive pharmacy balms and hydrating gels.",
        commercialRelevance: "High cross-sell potential alongside SPF and active serums.",
        feasibility: "Achievable with established contract cosmetic labs; 12-week stability testing needed.",
        dataCoverage: "Moderate-to-good sample coverage across 3 regions.",
      }
    ),
    isDemo: true,
    dataOrigin: "demo_seed",
    verificationStatus: "demonstration",
  },
  {
    id: "opp-fash-03",
    slug: "dual-ratio-precision-inseam-denim-capsule",
    title: "Dual-Ratio (Standard & Contoured Waist) Denim Capsule in 3 True-Proportional Inseams",
    industrySlug: "fashion-streetwear",
    industryName: "Fashion & Streetwear",
    categorySlug: "denim-bottoms",
    categoryName: "Denim & Bottoms",
    primaryProblemId: "prob-fash-03",
    consumerProblemSolved:
      "Eliminates back-waist gapping and knee-break misalignment for petite, tall, and curvy body proportions.",
    targetCustomer:
      "Women and unisex denim buyers tired of high online return rates and ₹500–$35 tailoring bills per pair.",
    evidenceOfDemand:
      "163 independent demo observations with critical severity and persistent year-round dissatisfaction across US/UK/India.",
    supportingComplaints: problemsById["prob-fash-03"].supportingObservations,
    existingCompetingSolutions:
      "Mass denim retailers offering single-block grading with shortened hems rather than re-proportioned rises and knee breaks.",
    identifiedMarketGap:
      "Focused 2-silhouette D2C denim line offering explicit waist-to-hip ratio selection + 27\"/30\"/33\" true graded patterns.",
    proposedProductConcept:
      "100% rigid-look comfort denim (99% cotton, 1% elastane) in one straight and one wide-leg silhouette, engineered on two distinct hip-to-waist blocks and three proportional inseam grades.",
    potentialDifferentiators: [
      "Explicit hip-to-waist differential selector on PDP instead of vague size charts",
      "True proportional knee-point and rise grading per inseam",
      "Potential to reduce size-related returns versus industry baseline (hypothesis)",
    ],
    possiblePricePositioning:
      "Accessible Specialist Denim: ₹3,200–₹4,200 (India) / $78–$98 (US/UK) [Hypothesis]",
    commercialRisks: [
      "High SKU multiplication (waist × ratio × inseam) increases working capital and dead-stock risk",
      "Requires precision pattern-making and strict factory tolerance QC",
    ],
    recommendedValidationExperiment:
      "Conduct 20 structured fit-interview sessions and test a made-to-order 100-unit micro-batch pre-sale using a 3-measurement fit quiz before committing to stocked inventory.",
    explicitAssumptions: [
      "SKU inventory complexity can be mitigated initially via pre-order or micro-batch production.",
      "Return-rate reduction is an operational hypothesis requiring pilot measurement.",
    ],
    sourceReferences: [
      "[DEMO SAMPLE] r/PetiteFashionAdvice denim fit breakdown",
      "[DEMO SAMPLE] Returns reason analysis export",
    ],
    geography: "United States, United Kingdom & India",
    consumerSegment: "Petite & Tall Shoppers",
    status: "detected",
    score: computeOpportunityScore(
      {
        problemRecurrence: 84,
        evidenceQuality: 79,
        demandMomentum: 72,
        competitiveWhitespace: 86,
        commercialRelevance: 78,
        feasibility: 58,
        dataCoverage: 71,
      },
      {
        problemRecurrence: "163 independent complaints with critical personal frustration.",
        evidenceQuality: "Strong qualitative specificity; needs broader non-US review validation.",
        demandMomentum: "Consistent evergreen demand rather than hype-driven spike.",
        competitiveWhitespace: "Few indie D2C brands invest in dual-block true-proportion grading.",
        commercialRelevance: "High loyalty and repeat rate once a customer finds a reliable fit.",
        feasibility: "Lower score due to SKU matrix complexity and inventory capital intensity.",
        dataCoverage: "Heavier US/UK skew; Indian sizing benchmarks need dedicated CSV dataset.",
      }
    ),
    isDemo: true,
    dataOrigin: "demo_seed",
    verificationStatus: "demonstration",
  },
  {
    id: "opp-fash-02",
    slug: "opaque-double-weave-humid-commute-shirting",
    title: "Opaque Double-Weave Linen-Tencel Commuter Shirting for Tropical Humidity",
    industrySlug: "fashion-streetwear",
    industryName: "Fashion & Streetwear",
    categorySlug: "climate-adaptable-apparel",
    categoryName: "Humid-Climate & Breathable Apparel",
    primaryProblemId: "prob-fash-02",
    consumerProblemSolved:
      "Solves transparency and rapid creasing of summer linen while avoiding heat-trapping synthetic office shirts.",
    targetCustomer:
      "Urban professionals in humid metros needing crisp, opaque, breathable office-to-evening shirting.",
    evidenceOfDemand:
      "142 independent demo observations concentrated in humid metro discussions across India and US South.",
    supportingComplaints: problemsById["prob-fash-02"].supportingObservations,
    existingCompetingSolutions:
      "Standard 130 GSM sheer linen shirts or non-breathable polyester-cotton blends.",
    identifiedMarketGap:
      "Breathable 175 GSM linen-Tencel twill/double-weave shirts engineered specifically for opacity without an undershirt.",
    proposedProductConcept:
      "60% Tencel / 40% European flax linen relaxed-tailored shirt with underarm gusset ventilation and crease-recovery drape.",
    potentialDifferentiators: [
      "Verified opacity test on light colorways (white/ivory) without requiring inner vests",
      "Significantly lower crease retention than 100% plain-weave linen",
    ],
    possiblePricePositioning:
      "Mid-Premium Workwear: ₹2,800–₹3,600 (India) / $68–$85 (US) [Hypothesis]",
    commercialRisks: [
      "Custom linen-Tencel blends carry higher mill MOQs",
      "Seasonal demand peaks in Q2–Q3 in temperate markets (year-round in tropical metros)",
    ],
    recommendedValidationExperiment:
      "Ship 15 swatch + prototype kits to Mumbai/Bengaluru commuters for a 5-workday wear & crease diary.",
    explicitAssumptions: [
      "Assumes commuters are willing to pay a 25–35% premium over standard cotton shirts for opacity + breathability.",
    ],
    sourceReferences: [
      "[DEMO SAMPLE] r/IndianFashionAddicts summer office wear",
      "[DEMO SAMPLE] Commuter apparel feedback log",
    ],
    geography: "India, United States & Southeast Asia",
    consumerSegment: "Urban Commuters",
    status: "detected",
    score: computeOpportunityScore(
      {
        problemRecurrence: 76,
        evidenceQuality: 75,
        demandMomentum: 74,
        competitiveWhitespace: 81,
        commercialRelevance: 80,
        feasibility: 79,
        dataCoverage: 68,
      },
      {
        problemRecurrence: "142 independent complaints with steady tropical-city recurrence.",
        evidenceQuality: "Clear functional tradeoff stated repeatedly by commuters.",
        demandMomentum: "Consistent growth; partially seasonal outside tropical metros.",
        competitiveWhitespace: "Strong gap in verified opaque breathable light-color shirting.",
        commercialRelevance: "Direct fit for emerging Indian & US D2C minimalist apparel brands.",
        feasibility: "High feasibility via established linen-lyocell mills in India.",
        dataCoverage: "Moderate coverage; expand with Southeast Asia & Gulf metro sources.",
      }
    ),
    isDemo: true,
    dataOrigin: "demo_seed",
    verificationStatus: "demonstration",
  },
  {
    id: "opp-beau-03",
    slug: "airless-opaque-fresh-batch-vitamin-c-serum",
    title: "Opaque Airless-Pump Stabilized Vitamin C Serum with Printed Bottling Date",
    industrySlug: "beauty-skincare",
    industryName: "Beauty & Skincare",
    categorySlug: "active-serums-packaging",
    categoryName: "Active Serums & Dispensing",
    primaryProblemId: "prob-beau-03",
    consumerProblemSolved:
      "Prevents premature oxidation, dropper leakage, and efficacy loss in affordable Vitamin C serums.",
    targetCustomer:
      "Ingredient-literate skincare buyers frustrated by throwing away half-used amber-oxidized dropper bottles.",
    evidenceOfDemand: "119 independent demo observations citing premature oxidation and travel leaks.",
    supportingComplaints: problemsById["prob-beau-03"].supportingObservations,
    existingCompetingSolutions:
      "Mass-market dropper bottles ($10–$25) and luxury airless clinical serums ($85–$160).",
    identifiedMarketGap:
      "Sub-$25 / sub-₹999 stabilized Vitamin C packaged in UV-opaque nitrogen-flushed airless pumps with freshness date stamps.",
    proposedProductConcept:
      "15% L-Ascorbic + Ferulic + Vitamin E serum in a 30ml matte UV-blocking airless pump stamped with exact fill date.",
    potentialDifferentiators: [
      "Zero-dropper airless dispensing eliminates daily oxygen ingress",
      "Printed 'Filled On' freshness date and color-chart potency guarantee",
    ],
    possiblePricePositioning:
      "Accessible Clinical: ₹799–₹999 (India) / $20–$26 (US/UK) [Hypothesis]",
    commercialRisks: [
      "Airless packaging increases unit COGS by $0.45–$0.80 versus glass droppers",
      "Requires rapid inventory turnover to uphold freshness promise",
    ],
    recommendedValidationExperiment:
      "A/B test 'Airless Fresh-Date Guarantee' positioning vs standard dropper messaging on a 500-visitor concept survey.",
    explicitAssumptions: [
      "Assumes packaging oxidation anxiety is strong enough to drive brand switching in a crowded active-serum category.",
    ],
    sourceReferences: ["[DEMO SAMPLE] Affordable Vitamin C stability test"],
    geography: "India, United States & United Kingdom",
    consumerSegment: "Ingredient-Literate Skincare Buyers",
    status: "detected",
    score: computeOpportunityScore(
      {
        problemRecurrence: 71,
        evidenceQuality: 76,
        demandMomentum: 69,
        competitiveWhitespace: 72,
        commercialRelevance: 77,
        feasibility: 84,
        dataCoverage: 66,
      },
      {
        problemRecurrence: "119 independent mentions across reviews and video threads.",
        evidenceQuality: "Highly concrete packaging defect with visual proof (color change).",
        demandMomentum: "Steady rather than surging; mature active category.",
        competitiveWhitespace: "Moderate—some clinical brands use airless pumps at higher price points.",
        commercialRelevance: "Strong replenishment product if freshness builds trust.",
        feasibility: "High—off-the-shelf airless components and proven ferulic formulas exist.",
        dataCoverage: "Moderate sample size; expand with marketplace review CSV ingestion.",
      }
    ),
    isDemo: true,
    dataOrigin: "demo_seed",
    verificationStatus: "demonstration",
  },
];

export const DEMO_TRENDS: TrendSignal[] = [
  {
    id: "trd-01",
    title: "Transparent Lab-Verified SPF & Photostability Disclosures",
    summary:
      "Consumers increasingly ask for ISO 24444 / in-vivo lab certificates before buying D2C sunscreens instead of relying on influencer endorsements.",
    industrySlug: "beauty-skincare",
    industryName: "Beauty & Skincare",
    categoryName: "Sunscreens & Daily SPF",
    signalCategory: "ingredient",
    stage: "accelerating",
    highestEvidenceTier: "purchase_intention",
    geography: "India & United States",
    momentumPct: 64.2,
    confidence: "high",
    historicalSeries: [
      { period: "Jul 26", attention: 42, interest: 24, purchaseIntention: 9 },
      { period: "Aug 26", attention: 51, interest: 31, purchaseIntention: 13 },
      { period: "Sep 26", attention: 64, interest: 40, purchaseIntention: 19 },
      { period: "Oct 26", attention: 73, interest: 49, purchaseIntention: 24 },
      { period: "Nov 26", attention: 89, interest: 62, purchaseIntention: 33 },
    ],
    isDemo: true,
    dataOrigin: "demo_seed",
    verificationStatus: "demonstration",
  },
  {
    id: "trd-02",
    title: "Spec-Driven Garment Engineering (GSM, Rib Weight & Pre-Shrink Proof)",
    summary:
      "Streetwear buyers are shifting away from generic 'heavyweight oversized' copy toward explicit textile specifications and wash durability.",
    industrySlug: "fashion-streetwear",
    industryName: "Fashion & Streetwear",
    categoryName: "Heavyweight Essentials & Tees",
    signalCategory: "material",
    stage: "accelerating",
    highestEvidenceTier: "purchase_intention",
    geography: "India, US & UK",
    momentumPct: 48.5,
    confidence: "high",
    historicalSeries: [
      { period: "Jul 26", attention: 35, interest: 19, purchaseIntention: 7 },
      { period: "Aug 26", attention: 44, interest: 26, purchaseIntention: 11 },
      { period: "Sep 26", attention: 52, interest: 33, purchaseIntention: 15 },
      { period: "Oct 26", attention: 61, interest: 41, purchaseIntention: 19 },
      { period: "Nov 26", attention: 74, interest: 51, purchaseIntention: 26 },
    ],
    isDemo: true,
    dataOrigin: "demo_seed",
    verificationStatus: "demonstration",
  },
  {
    id: "trd-03",
    title: "Fragrance-Free Barrier-First Minimalist Routines",
    summary:
      "Post-exfoliation irritation is pushing skincare consumers from 8-step routines toward 3-step lipid-barrier essentials.",
    industrySlug: "beauty-skincare",
    industryName: "Beauty & Skincare",
    categoryName: "Barrier-Repair Moisturizers",
    signalCategory: "usage",
    stage: "consistent",
    highestEvidenceTier: "interest",
    geography: "Global",
    momentumPct: 21.4,
    confidence: "medium",
    historicalSeries: [
      { period: "Jul 26", attention: 60, interest: 39, purchaseIntention: 14 },
      { period: "Aug 26", attention: 63, interest: 42, purchaseIntention: 15 },
      { period: "Sep 26", attention: 65, interest: 44, purchaseIntention: 16 },
      { period: "Oct 26", attention: 69, interest: 47, purchaseIntention: 18 },
      { period: "Nov 26", attention: 73, interest: 50, purchaseIntention: 19 },
    ],
    isDemo: true,
    dataOrigin: "demo_seed",
    verificationStatus: "demonstration",
  },
  {
    id: "trd-04",
    title: "Ultra-Baggy Raw-Hem Graphic Streetwear Drops",
    summary:
      "High social attention but declining explicit purchase-intent mentions; indicators of aesthetic saturation and discounting.",
    industrySlug: "fashion-streetwear",
    industryName: "Fashion & Streetwear",
    categoryName: "Heavyweight Essentials & Tees",
    signalCategory: "aesthetic",
    stage: "potentially_oversaturated",
    highestEvidenceTier: "attention",
    geography: "US & India",
    momentumPct: -14.8,
    confidence: "medium",
    historicalSeries: [
      { period: "Jul 26", attention: 92, interest: 41, purchaseIntention: 14 },
      { period: "Aug 26", attention: 89, interest: 37, purchaseIntention: 12 },
      { period: "Sep 26", attention: 84, interest: 32, purchaseIntention: 9 },
      { period: "Oct 26", attention: 79, interest: 27, purchaseIntention: 7 },
      { period: "Nov 26", attention: 76, interest: 23, purchaseIntention: 6 },
    ],
    isDemo: true,
    dataOrigin: "demo_seed",
    verificationStatus: "demonstration",
  },
];

export const DEMO_COMPETITORS: CompetitorProfile[] = [
  {
    id: "comp-01",
    name: "Archetype D2C Streetwear Basics (Demo Benchmark A)",
    industrySlug: "fashion-streetwear",
    industryName: "Fashion & Streetwear",
    categoryName: "Heavyweight Essentials & Tees",
    targetGeography: "India & Global",
    pricePositioning: "₹1,699–₹2,499 ($28–$45)",
    commonFeatures: [
      "240 GSM jersey marketing",
      "Drop-shoulder boxy silhouette",
      "Rapid seasonal color drops",
    ],
    repeatedNegativeFeedback: [
      "Collar rib loosens and ripples after 3–5 home washes",
      "Inconsistent length grading across colorways",
    ],
    productLimitations: [
      "No published shrinkage tolerance",
      "Standard 100% cotton rib lacking elastane recovery",
    ],
    missingFeatures: ["Wash-durability warranty", "Tall & petite length options"],
    differentiationOpportunities: [
      "Publish 20-wash dimensional stability card",
      "Upgrade neck rib to 340 GSM cotton-elastane knit",
    ],
    sourceReferences: [problemsById["prob-fash-01"].supportingObservations[0]],
    isDemo: true,
    dataOrigin: "demo_seed",
    verificationStatus: "demonstration",
  },
  {
    id: "comp-02",
    name: "Archetype Indie Gel SPF Brand (Demo Benchmark B)",
    industrySlug: "beauty-skincare",
    industryName: "Beauty & Skincare",
    categoryName: "Sunscreens & Daily SPF",
    targetGeography: "India",
    pricePositioning: "₹499–₹699 ($7–$10)",
    commonFeatures: [
      "Lightweight gel finish",
      "Zero initial white cast",
      "Creator-led social distribution",
    ],
    repeatedNegativeFeedback: [
      "Migrates and stings eyes during humid commutes",
      "Pills when layered over hydrating serums",
      "Consumer skepticism around real outdoor UV protection",
    ],
    productLimitations: [
      "Weak sweat resistance",
      "No batch-level ISO 24444 report linked on packaging",
    ],
    missingFeatures: ["Verified photostability certification", "Airless measured-dose pump"],
    differentiationOpportunities: [
      "Lead with verifiable clinical SPF proof + no-sting humid wear-test results",
    ],
    sourceReferences: [problemsById["prob-beau-01"].supportingObservations[0]],
    isDemo: true,
    dataOrigin: "demo_seed",
    verificationStatus: "demonstration",
  },
];

export const DEMO_REPORTS: IntelligenceReportSummary[] = [
  {
    id: "rep-01",
    title: "Weekly Consumer Intelligence Brief — Fashion & Beauty",
    reportType: "Weekly Intelligence",
    industryName: "Fashion & Beauty",
    generatedAt: "2026-11-30",
    evidenceCount: 997,
    executiveSummary:
      "Demonstrates recurring durability friction in heavyweight essentials and accelerating demand for lab-verified humid-climate SPF formulations.",
    limitationsNote:
      "Generated exclusively from the labeled Demonstration Dataset. Connect Reddit/YouTube APIs or upload CSV data for live organizational intelligence.",
    isDemo: true,
    dataOrigin: "demo_seed",
    verificationStatus: "demonstration",
  },
  {
    id: "rep-02",
    title: "Beauty & Skincare Dissatisfaction Deep Dive (Humid Markets)",
    reportType: "Consumer Dissatisfaction",
    industryName: "Beauty & Skincare",
    generatedAt: "2026-11-24",
    evidenceCount: 508,
    executiveSummary:
      "Texture heaviness, eye stinging in SPF, and Vitamin C dropper oxidation represent the three highest-recurrence dissatisfaction themes in the demo corpus.",
    limitationsNote:
      "Demonstration sample only; commercial price hypotheses require live Validation Lab interviews.",
    isDemo: true,
    dataOrigin: "demo_seed",
    verificationStatus: "demonstration",
  },
];

export function filterProblems(
  problems: ConsumerProblem[],
  filters: Partial<IntelligenceFilters>
): ConsumerProblem[] {
  return problems.filter((p) => {
    if (filters.industry && filters.industry !== "all" && p.industrySlug !== filters.industry) {
      return false;
    }
    if (filters.category && filters.category !== "all" && p.categorySlug !== filters.category) {
      return false;
    }
    if (
      filters.geography &&
      filters.geography !== "All" &&
      !p.geographicContext.some((g) => g.toLowerCase().includes(filters.geography!.toLowerCase()))
    ) {
      return false;
    }
    if (
      filters.source &&
      filters.source !== "All" &&
      !p.sourceChannels.some((s) => s.toLowerCase().includes(filters.source!.toLowerCase()))
    ) {
      return false;
    }
    if (
      filters.segment &&
      filters.segment !== "All" &&
      !p.consumerSegments.some((s) => s.toLowerCase().includes(filters.segment!.toLowerCase()))
    ) {
      return false;
    }
    if (filters.search && filters.search.trim().length > 0) {
      const q = filters.search.trim().toLowerCase();
      const hay = `${p.title} ${p.explanation} ${p.categoryName} ${p.industryName}`.toLowerCase();
      if (!hay.includes(q)) return false;
    }
    return true;
  });
}

export function filterOpportunities(
  opportunities: ProductOpportunity[],
  filters: Partial<IntelligenceFilters>
): ProductOpportunity[] {
  return opportunities
    .filter((o) => {
      if (filters.industry && filters.industry !== "all" && o.industrySlug !== filters.industry) {
        return false;
      }
      if (filters.category && filters.category !== "all" && o.categorySlug !== filters.category) {
        return false;
      }
      if (
        filters.geography &&
        filters.geography !== "All" &&
        !o.geography.toLowerCase().includes(filters.geography.toLowerCase())
      ) {
        return false;
      }
      if (filters.status && filters.status !== "all" && o.status !== filters.status) {
        return false;
      }
      if (
        filters.segment &&
        filters.segment !== "All" &&
        !o.consumerSegment.toLowerCase().includes(filters.segment.toLowerCase())
      ) {
        return false;
      }
      if (filters.search && filters.search.trim().length > 0) {
        const q = filters.search.trim().toLowerCase();
        const hay = `${o.title} ${o.consumerProblemSolved} ${o.identifiedMarketGap} ${o.categoryName}`.toLowerCase();
        if (!hay.includes(q)) return false;
      }
      return true;
    })
    .sort((a, b) => b.score.totalScore - a.score.totalScore);
}
