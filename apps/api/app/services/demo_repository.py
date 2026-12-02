"""Clearly labeled Demonstration Dataset repository for Phase 1.

CRITICAL INTEGRITY RULE:
Every record returned from this repository carries:
  - is_demo = True
  - data_origin = 'demo_seed'
  - verification_status = 'demonstration'
These records demonstrate platform workflows until live permitted connectors or
customer CSV uploads are connected.
"""
from __future__ import annotations

from app.schemas.intelligence import (
    ActivityPoint,
    CompetitorProfile,
    ConsumerProblem,
    EvidenceReference,
    OpportunityScoreDimensions,
    ProductOpportunity,
    TrendSignal,
)
from app.services.scoring import compute_opportunity_score

VERTICALS = [
    {
        "slug": "fashion-streetwear",
        "name": "Fashion & Streetwear",
        "is_primary_vertical": True,
        "categories": [
            {"slug": "denim-bottoms", "name": "Denim & Bottoms"},
            {"slug": "heavyweight-essentials", "name": "Heavyweight Essentials & Tees"},
            {"slug": "climate-adaptable-apparel", "name": "Humid-Climate & Breathable Apparel"},
        ],
    },
    {
        "slug": "beauty-skincare",
        "name": "Beauty & Skincare",
        "is_primary_vertical": True,
        "categories": [
            {"slug": "sunscreens-spf", "name": "Sunscreens & Daily SPF"},
            {"slug": "barrier-moisturizers", "name": "Barrier-Repair Moisturizers"},
            {"slug": "active-serums-packaging", "name": "Active Serums & Dispensing"},
        ],
    },
    {
        "slug": "lifestyle-consumer",
        "name": "Lifestyle & Consumer Products",
        "is_primary_vertical": False,
        "categories": [
            {"slug": "everyday-carry", "name": "Everyday Carry & Commute"},
        ],
    },
]


def _demo_evidence(
    eid: str,
    channel: str,
    label: str,
    excerpt: str,
    geo: str,
    observed_at: str,
    sentiment: str = "negative",
    demand_tier: str = "interest",
) -> EvidenceReference:
    return EvidenceReference(
        id=eid,
        source_channel=channel,
        source_label=f"[DEMO SAMPLE] {label}",
        source_url=None,
        excerpt=excerpt,
        geography=geo,
        observed_at=observed_at,
        sentiment=sentiment,  # type: ignore[arg-type]
        demand_tier=demand_tier,  # type: ignore[arg-type]
        is_deduplicated_canonical=True,
        is_demo=True,
        data_origin="demo_seed",
        verification_status="demonstration",
    )


DEMO_PROBLEMS: list[ConsumerProblem] = [
    ConsumerProblem(
        id="prob-fash-01",
        slug="heavyweight-tee-collar-warping-and-shrinkage",
        title="Mid-tier heavyweight tees lose collar structure and shrink vertically after 3–5 washes",
        explanation=(
            "Consumers purchasing ₹1,400–₹2,800 ($25–$55) 'heavyweight' 220–260 GSM streetwear T-shirts "
            "repeatedly report bacon-neck rib deformation and 1.5–2 inch vertical length shrinkage despite cold washes. "
            "Single-jersey fabric weight is marketed heavily, while pre-shrunk finishing and high-density 1x1 elastane-reinforced "
            "neck ribbing are frequently omitted to protect gross margins."
        ),
        industry_slug="fashion-streetwear",
        industry_name="Fashion & Streetwear",
        category_slug="heavyweight-essentials",
        category_name="Heavyweight Essentials & Tees",
        independent_observation_count=184,
        raw_mention_count=247,
        source_channels=["Reddit API (Demo)", "YouTube Comments (Demo)", "CSV Review Sample (Demo)"],
        geographic_context=["India", "United States", "United Kingdom"],
        consumer_segments=["Gen Z Streetwear Buyers", "Minimalist Everyday Wardrobe"],
        first_observed_at="2026-06-14",
        last_observed_at="2026-11-28",
        recent_activity_30d=49,
        sentiment="very_negative",
        recurrence="Recurring weekly across 3 independent sample channels",
        severity="high",
        confidence="high",
        activity_series=[
            ActivityPoint(period="2026-07", independent_observations=19, raw_mentions=26),
            ActivityPoint(period="2026-08", independent_observations=28, raw_mentions=39),
            ActivityPoint(period="2026-09", independent_observations=36, raw_mentions=48),
            ActivityPoint(period="2026-10", independent_observations=44, raw_mentions=59),
            ActivityPoint(period="2026-11", independent_observations=57, raw_mentions=75),
        ],
        supporting_observations=[
            _demo_evidence(
                "ev-01",
                "Reddit API (Demo)",
                "r/IndianFashionAddicts thread cluster",
                "Paid ₹1,999 for a 240 GSM oversized tee—felt great on day one, then after four cold washes the neck rib rippled and it turned boxy-short.",
                "India",
                "2026-11-18",
                "very_negative",
                "purchase_intention",
            ),
            _demo_evidence(
                "ev-02",
                "YouTube Comments (Demo)",
                "Heavyweight blanks comparison video",
                "Every D2C streetwear brand advertises GSM now, almost none specify collar rib weight or sanforized pre-shrink specs.",
                "United States",
                "2026-11-22",
                "negative",
                "interest",
            ),
            _demo_evidence(
                "ev-03",
                "CSV Review Sample (Demo)",
                "Post-purchase review batch #04",
                "Length shrank 4 cm after two air-dried washes. Would happily pay slightly more for a collar that stays flat past month two.",
                "United Kingdom",
                "2026-11-26",
                "negative",
                "purchase_intention",
            ),
        ],
        linked_opportunity_ids=["opp-fash-01"],
        is_demo=True,
        data_origin="demo_seed",
        verification_status="demonstration",
    ),
    ConsumerProblem(
        id="prob-fash-02",
        slug="humid-climate-opaque-breathable-workwear",
        title="Breathable summer linen and cotton workwear is frequently sheer or wrinkles within 30 minutes",
        explanation=(
            "Urban professionals in humid metros (Mumbai, Bengaluru, Singapore, Austin) describe a persistent tradeoff: "
            "lightweight breathable shirts and trousers turn translucent under office lighting or require constant steaming, "
            "while structured synthetic blends trap heat and sweat odor during commutes."
        ),
        industry_slug="fashion-streetwear",
        industry_name="Fashion & Streetwear",
        category_slug="climate-adaptable-apparel",
        category_name="Humid-Climate & Breathable Apparel",
        independent_observation_count=142,
        raw_mention_count=191,
        source_channels=["Reddit API (Demo)", "Public RSS (Demo)", "CSV Review Sample (Demo)"],
        geographic_context=["India", "United States", "Southeast Asia"],
        consumer_segments=["Urban Commuters", "Warm-Climate Office Professionals"],
        first_observed_at="2026-05-03",
        last_observed_at="2026-11-27",
        recent_activity_30d=38,
        sentiment="negative",
        recurrence="Consistent monthly surge in humid-climate threads",
        severity="high",
        confidence="medium",
        activity_series=[
            ActivityPoint(period="2026-07", independent_observations=22, raw_mentions=30),
            ActivityPoint(period="2026-08", independent_observations=27, raw_mentions=36),
            ActivityPoint(period="2026-09", independent_observations=29, raw_mentions=39),
            ActivityPoint(period="2026-10", independent_observations=31, raw_mentions=41),
            ActivityPoint(period="2026-11", independent_observations=33, raw_mentions=45),
        ],
        supporting_observations=[
            _demo_evidence(
                "ev-04",
                "Reddit API (Demo)",
                "r/IndianFashionAddicts summer office wear",
                "Every white linen shirt under ₹3,000 is completely see-through, and the polyester-viscose alternatives feel like a plastic bag in 80% humidity.",
                "India",
                "2026-11-15",
                "negative",
                "purchase_intention",
            ),
            _demo_evidence(
                "ev-05",
                "CSV Review Sample (Demo)",
                "Commuter apparel feedback log",
                "Need trousers that drape like tailored wool but survive a humid train ride without clinging or creasing behind the knees.",
                "United States",
                "2026-11-21",
                "negative",
                "interest",
            ),
        ],
        linked_opportunity_ids=["opp-fash-02"],
        is_demo=True,
        data_origin="demo_seed",
        verification_status="demonstration",
    ),
    ConsumerProblem(
        id="prob-fash-03",
        slug="petite-tall-curvy-denim-waist-gap",
        title="Standard denim grading causes severe back-waist gapping and inconsistent inseam lengths",
        explanation=(
            "Consumers with wider hip-to-waist ratios or non-average heights (under 5'3\" or over 5'9\") cite high return rates "
            "and mandatory tailoring costs when buying D2C straight-leg or wide-leg jeans. Brands frequently scale leg length "
            "without adjusting knee placement or rise geometry."
        ),
        industry_slug="fashion-streetwear",
        industry_name="Fashion & Streetwear",
        category_slug="denim-bottoms",
        category_name="Denim & Bottoms",
        independent_observation_count=163,
        raw_mention_count=219,
        source_channels=["Reddit API (Demo)", "YouTube Comments (Demo)", "CSV Review Sample (Demo)"],
        geographic_context=["United States", "United Kingdom", "India"],
        consumer_segments=["Petite & Tall Shoppers", "Curvy Proportion Buyers"],
        first_observed_at="2026-04-20",
        last_observed_at="2026-11-29",
        recent_activity_30d=41,
        sentiment="very_negative",
        recurrence="Persistent year-round complaint with high return frustration",
        severity="critical",
        confidence="high",
        activity_series=[
            ActivityPoint(period="2026-07", independent_observations=28, raw_mentions=38),
            ActivityPoint(period="2026-08", independent_observations=31, raw_mentions=42),
            ActivityPoint(period="2026-09", independent_observations=32, raw_mentions=43),
            ActivityPoint(period="2026-10", independent_observations=35, raw_mentions=47),
            ActivityPoint(period="2026-11", independent_observations=37, raw_mentions=49),
        ],
        supporting_observations=[
            _demo_evidence(
                "ev-06",
                "Reddit API (Demo)",
                "r/PetiteFashionAdvice denim fit breakdown",
                "If it fits my thighs there is a 3-inch gap at the lower back. Hemming wide-leg jeans ruins the leg taper every time.",
                "United States",
                "2026-11-19",
                "very_negative",
                "purchase_intention",
            ),
        ],
        linked_opportunity_ids=["opp-fash-03"],
        is_demo=True,
        data_origin="demo_seed",
        verification_status="demonstration",
    ),
    ConsumerProblem(
        id="prob-beau-01",
        slug="humid-climate-spf-pilling-white-cast-eye-sting",
        title="Daily SPF 50 sunscreens pill under makeup, leave ash-grey cast on medium-deep skin, or sting eyes in humidity",
        explanation=(
            "Skincare consumers in high-UV, humid regions consistently abandon daily sunscreen reapplication because "
            "affordable broad-spectrum formulas either leave a purple/grey mineral cast on Fitzpatrick IV–VI skin tones, "
            "migrate into eyes with sweat, or pill into flakes when layered over niacinamide or moisturizer."
        ),
        industry_slug="beauty-skincare",
        industry_name="Beauty & Skincare",
        category_slug="sunscreens-spf",
        category_name="Sunscreens & Daily SPF",
        independent_observation_count=231,
        raw_mention_count=318,
        source_channels=["Reddit API (Demo)", "YouTube Comments (Demo)", "CSV Review Sample (Demo)"],
        geographic_context=["India", "United States", "United Kingdom"],
        consumer_segments=["Medium-to-Deep Skin Tones", "Oily / Humid-Climate Skincare Buyers"],
        first_observed_at="2026-04-10",
        last_observed_at="2026-11-30",
        recent_activity_30d=68,
        sentiment="very_negative",
        recurrence="Accelerating weekly across skincare communities",
        severity="critical",
        confidence="high",
        activity_series=[
            ActivityPoint(period="2026-07", independent_observations=31, raw_mentions=43),
            ActivityPoint(period="2026-08", independent_observations=39, raw_mentions=54),
            ActivityPoint(period="2026-09", independent_observations=46, raw_mentions=63),
            ActivityPoint(period="2026-10", independent_observations=53, raw_mentions=73),
            ActivityPoint(period="2026-11", independent_observations=62, raw_mentions=85),
        ],
        supporting_observations=[
            _demo_evidence(
                "ev-07",
                "Reddit API (Demo)",
                "r/IndianSkincareAddicts sunscreen megathread",
                "Tried 6 viral gel sunscreens under ₹700—every single one either burns my eyes after 20 minutes of walking outside or balls up under tinted moisturizer.",
                "India",
                "2026-11-24",
                "very_negative",
                "purchase_intention",
            ),
            _demo_evidence(
                "ev-08",
                "YouTube Comments (Demo)",
                "Dermatologist SPF reapplication review",
                "Need an actual sweat-resistant fluid with transparent photostability test proof, not another greasy cream claiming 'invisible finish'.",
                "United States",
                "2026-11-28",
                "negative",
                "purchase_intention",
            ),
        ],
        linked_opportunity_ids=["opp-beau-01"],
        is_demo=True,
        data_origin="demo_seed",
        verification_status="demonstration",
    ),
    ConsumerProblem(
        id="prob-beau-02",
        slug="barrier-moisturizers-too-occlusive-for-acne-prone-skin",
        title="Ceramide barrier-repair creams feel greasy and trigger clogged pores in humid or acne-prone routines",
        explanation=(
            "Semantic clustering groups complaints like 'leaves a sticky film', 'feels heavy and suffocating', and "
            "'breaks me out around the jaw' into one formulation gap: consumers recovering from retinoid or exfoliant "
            "overuse need lipid barrier restoration without heavy petrolatum/shea occlusives."
        ),
        industry_slug="beauty-skincare",
        industry_name="Beauty & Skincare",
        category_slug="barrier-moisturizers",
        category_name="Barrier-Repair Moisturizers",
        independent_observation_count=158,
        raw_mention_count=204,
        source_channels=["Reddit API (Demo)", "CSV Review Sample (Demo)", "Public RSS (Demo)"],
        geographic_context=["India", "United States", "European Union"],
        consumer_segments=["Acne-Prone Retinoid Users", "Sensitive Combination Skin"],
        first_observed_at="2026-06-01",
        last_observed_at="2026-11-29",
        recent_activity_30d=44,
        sentiment="negative",
        recurrence="Recurring weekly with clustered texture complaints",
        severity="high",
        confidence="high",
        activity_series=[
            ActivityPoint(period="2026-07", independent_observations=20, raw_mentions=26),
            ActivityPoint(period="2026-08", independent_observations=27, raw_mentions=35),
            ActivityPoint(period="2026-09", independent_observations=33, raw_mentions=42),
            ActivityPoint(period="2026-10", independent_observations=37, raw_mentions=48),
            ActivityPoint(period="2026-11", independent_observations=41, raw_mentions=53),
        ],
        supporting_observations=[
            _demo_evidence(
                "ev-09",
                "Reddit API (Demo)",
                "r/SkincareAddiction barrier repair thread",
                "My moisturizer makes my skin feel greasy and leaves a sticky layer within an hour, yet gel moisturizers aren't enough when using adapalene.",
                "United States",
                "2026-11-25",
                "negative",
                "purchase_intention",
            ),
            _demo_evidence(
                "ev-10",
                "CSV Review Sample (Demo)",
                "Sensitive skincare D2C reviews",
                "Why do all ceramide creams assume everyone has desert-dry winter skin? I hate how heavy this product feels in 30°C weather.",
                "India",
                "2026-11-27",
                "negative",
                "interest",
            ),
        ],
        linked_opportunity_ids=["opp-beau-02"],
        is_demo=True,
        data_origin="demo_seed",
        verification_status="demonstration",
    ),
    ConsumerProblem(
        id="prob-beau-03",
        slug="vitamin-c-dropper-oxidation-waste",
        title="L-Ascorbic acid serums in clear or standard dropper bottles oxidize orange before half the bottle is used",
        explanation=(
            "Consumers purchasing affordable active serums ($12–$32 / ₹599–₹1,499) report rapid oxidation, metallic odor, "
            "and leaking dropper collars during travel—leading to distrust of ingredient efficacy and low repeat purchase rates."
        ),
        industry_slug="beauty-skincare",
        industry_name="Beauty & Skincare",
        category_slug="active-serums-packaging",
        category_name="Active Serums & Dispensing",
        independent_observation_count=119,
        raw_mention_count=152,
        source_channels=["YouTube Comments (Demo)", "Reddit API (Demo)", "CSV Review Sample (Demo)"],
        geographic_context=["United States", "India", "United Kingdom"],
        consumer_segments=["Ingredient-Literate Skincare Buyers", "Budget Active Users"],
        first_observed_at="2026-06-22",
        last_observed_at="2026-11-26",
        recent_activity_30d=29,
        sentiment="negative",
        recurrence="Consistent bi-weekly dissatisfaction across serum reviews",
        severity="moderate",
        confidence="medium",
        activity_series=[
            ActivityPoint(period="2026-07", independent_observations=18, raw_mentions=23),
            ActivityPoint(period="2026-08", independent_observations=22, raw_mentions=28),
            ActivityPoint(period="2026-09", independent_observations=25, raw_mentions=32),
            ActivityPoint(period="2026-10", independent_observations=26, raw_mentions=33),
            ActivityPoint(period="2026-11", independent_observations=28, raw_mentions=36),
        ],
        supporting_observations=[
            _demo_evidence(
                "ev-11",
                "YouTube Comments (Demo)",
                "Affordable Vitamin C stability test",
                "Mine arrived pale yellow and turned dark amber in three weeks because the glass dropper lets air in twice a day.",
                "India",
                "2026-11-20",
                "negative",
                "interest",
            ),
        ],
        linked_opportunity_ids=["opp-beau-03"],
        is_demo=True,
        data_origin="demo_seed",
        verification_status="demonstration",
    ),
]


def _build_demo_opportunities() -> list[ProductOpportunity]:
    problems_by_id = {p.id: p for p in DEMO_PROBLEMS}

    return [
        ProductOpportunity(
            id="opp-beau-01",
            slug="sweatproof-no-sting-invisible-fluid-spf50",
            title="Zero-Cast, No-Eye-Sting Humid-Climate Fluid SPF 50+ with Published Photostability Proof",
            industry_slug="beauty-skincare",
            industry_name="Beauty & Skincare",
            category_slug="sunscreens-spf",
            category_name="Sunscreens & Daily SPF",
            primary_problem_id="prob-beau-01",
            consumer_problem_solved=(
                "Eliminates ash-grey cast on medium-to-deep skin tones, eye migration/stinging during humid commutes, "
                "and silicone-film pilling under daily moisturizers or makeup."
            ),
            target_customer="Daily SPF wearers (Fitzpatrick III–VI) in warm, humid urban markets seeking re-applicable non-greasy UV protection.",
            evidence_of_demand=(
                "231 independent demo observations (318 raw mentions deduplicated) with +100% 5-month activity growth and "
                "explicit brand-switching intent in sample discussions."
            ),
            supporting_complaints=problems_by_id["prob-beau-01"].supporting_observations,
            existing_competing_solutions=(
                "Mass pharmacy chemical sunscreens (frequent eye sting & greasy finish) and indie gel sunscreens "
                "(often lack independent in-vivo SPF/PA test disclosures or sweat resistance)."
            ),
            identified_market_gap=(
                "Lack of affordable ($14–$22 / ₹650–₹999) next-gen UV-filter fluid sunscreens that publish third-party "
                "ISO 24444 test certificates alongside verified zero-pilling compatibility tests."
            ),
            proposed_product_concept=(
                "Water-light hybrid emulsion utilizing photostable new-gen filters (Tinosorb S / Uvinul A Plus where permitted), "
                "zero volatile fragrance, ophthalmologist-tested no-sting base, packaged in an airless 50ml measured-dose pump "
                "with QR-linked batch SPF certification."
            ),
            potential_differentiators=[
                "Batch-level third-party ISO 24444 & PA++++ verification QR code on carton",
                "Formulated without common eye-migrating filters (e.g., avobenzone/oxybenzone)",
                "Tested over top 10 niacinamide/hyaluronic serums for zero pilling",
            ],
            possible_price_positioning="Accessible Clinical D2C: ₹749–₹949 (India) / $18–$24 (US/UK) for 50ml [Hypothesis — requires WTP validation]",
            commercial_risks=[
                "Regional UV-filter regulatory approval differs sharply between FDA (US) and CDSCO/EU markets",
                "In-vivo SPF clinical testing adds upfront R&D cost and 8–12 week lead time",
                "High customer acquisition cost in crowded skincare ad auctions",
            ],
            recommended_validation_experiment=(
                "Run a 30-person humid-climate blind wear-test panel (Fitzpatrick IV–VI) comparing pilling & eye-sting "
                "against two category leaders, paired with a landing page waitlist testing price sensitivity at ₹749 vs ₹949."
            ),
            explicit_assumptions=[
                "Assumes consumers value verifiable lab test transparency enough to switch from incumbent pharmacy brands.",
                "Price positioning is an untested hypothesis; no TAM or revenue projection is claimed.",
                "Current evidence originates from the clearly labeled Demonstration Dataset until live connectors are synced.",
            ],
            source_references=[
                "[DEMO SAMPLE] r/IndianSkincareAddicts sunscreen megathread",
                "[DEMO SAMPLE] Dermatologist SPF reapplication review",
            ],
            geography="India & United States",
            consumer_segment="Oily / Humid-Climate Skincare Buyers",
            status="validating",
            score=compute_opportunity_score(
                OpportunityScoreDimensions(
                    problem_recurrence=92,
                    evidence_quality=88,
                    demand_momentum=90,
                    competitive_whitespace=78,
                    commercial_relevance=89,
                    feasibility=68,
                    data_coverage=82,
                ),
                rationales={
                    "problem_recurrence": "Highest independent observation count (231) across the beauty vertical.",
                    "evidence_quality": "Specific, multi-channel failure modes (eye sting, pilling, cast) with switching intent.",
                    "demand_momentum": "Observations doubled from 31/mo to 62/mo across 5-month demo window.",
                    "competitive_whitespace": "Crowded SKU shelf, but genuine trust gap around lab-verified sweatproof fluids.",
                    "commercial_relevance": "High repeat-purchase cadence (daily consumable, 45–60 day replenishment).",
                    "feasibility": "Moderate due to regulatory filter constraints and ISO testing timelines.",
                    "data_coverage": "Well represented in India/US demo samples; EU coverage remains limited.",
                },
            ),
            is_demo=True,
            data_origin="demo_seed",
            verification_status="demonstration",
        ),
        ProductOpportunity(
            id="opp-fash-01",
            slug="spec-verified-pre-shrunk-heavyweight-essential-tee",
            title="Spec-Verified 250 GSM Pre-Shrunk Heavyweight Tee with Guaranteed Zero-Bacon Collar Rib",
            industry_slug="fashion-streetwear",
            industry_name="Fashion & Streetwear",
            category_slug="heavyweight-essentials",
            category_name="Heavyweight Essentials & Tees",
            primary_problem_id="prob-fash-01",
            consumer_problem_solved=(
                "Resolves post-wash collar rippling, vertical shrinkage, and opaque fabric claims in mid-priced streetwear basics."
            ),
            target_customer="Quality-conscious streetwear & capsule-wardrobe buyers frustrated by disposable ₹1,500–₹2,500 / $30–$50 tees.",
            evidence_of_demand=(
                "184 independent demo observations (247 raw mentions deduplicated) rising from 19 to 57 monthly discussions, "
                "frequently mentioning wash-durability tests and willingness to switch."
            ),
            supporting_complaints=problems_by_id["prob-fash-01"].supporting_observations,
            existing_competing_solutions=(
                "Fast-fashion oversized tees (inconsistent shrinkage), luxury blanks ($75–$110+, price-prohibitive), "
                "and D2C streetwear drops focusing on graphic prints over textile engineering."
            ),
            identified_market_gap=(
                "Transparent garment-engineering essentials in the $32–$44 / ₹1,699–₹2,199 tier publishing shrinkage tolerances (<2%), "
                "collar rib GSM (320+ GSM 1x1 cotton-elastane), and 20-wash test photos."
            ),
            proposed_product_concept=(
                "Core 4-colorway sanforized combed-cotton 250 GSM jersey tee featuring a 2.5cm double-needle bound collar rib "
                "with 5% Lycra recovery core, garment-washed prior to cutting, backed by a 1-year collar-shape replacement pledge."
            ),
            potential_differentiators=[
                "Published lab wash-test card (shrinkage % after 20 home washes) on product page",
                "High-recovery 340 GSM neck rib engineered against collar warping",
                "Transparent mill origin & stitch-density specification sheet",
            ],
            possible_price_positioning="Premium Accessible Basics: ₹1,799–₹2,199 (India) / $34–$42 (US/UK) [Hypothesis — requires WTP validation]",
            commercial_risks=[
                "Higher CMT and pre-shrunk fabric waste compress initial batch gross margin",
                "Essentials face low initial visual differentiation in paid social creatives",
                "Size-curve inventory risk across 6 sizes and 4 colorways",
            ],
            recommended_validation_experiment=(
                "Produce 50 sample units across 2 silhouettes, run a documented 20-wash durability comparison against 3 popular "
                "competitors, and test pre-order deposit conversion via a dedicated spec-transparency landing page."
            ),
            explicit_assumptions=[
                "Assumes 20-wash durability proof meaningfully lowers CAC and drives organic word-of-mouth.",
                "Replacement guarantee abuse rate is unknown and must be modeled after pilot.",
                "Evidence is from the Demonstration Dataset pending live Reddit/CSV ingestion.",
            ],
            source_references=[
                "[DEMO SAMPLE] r/IndianFashionAddicts thread cluster",
                "[DEMO SAMPLE] Heavyweight blanks comparison video",
                "[DEMO SAMPLE] Post-purchase review batch #04",
            ],
            geography="India, United States & United Kingdom",
            consumer_segment="Gen Z Streetwear & Minimalist Buyers",
            status="under_review",
            score=compute_opportunity_score(
                OpportunityScoreDimensions(
                    problem_recurrence=86,
                    evidence_quality=85,
                    demand_momentum=88,
                    competitive_whitespace=74,
                    commercial_relevance=84,
                    feasibility=86,
                    data_coverage=79,
                ),
                rationales={
                    "problem_recurrence": "184 deduplicated complaints with clear 5-month upward trajectory.",
                    "evidence_quality": "Specific physical failure criteria (collar bacon, cm shrinkage) verifiable in testing.",
                    "demand_momentum": "3x monthly increase in sample window (19 to 57 independent mentions).",
                    "competitive_whitespace": "Many blanks exist, but few compete on verifiable collar & shrinkage warranties.",
                    "commercial_relevance": "Strong anchor SKU for repeat bundles and low-seasonality inventory.",
                    "feasibility": "High manufacturing feasibility with Tiruppur/Portugal knitwear mills.",
                    "data_coverage": "Covers 3 geographies across 3 channels in demo sample.",
                },
            ),
            is_demo=True,
            data_origin="demo_seed",
            verification_status="demonstration",
        ),
        ProductOpportunity(
            id="opp-beau-02",
            slug="weightless-ceramide-gel-milk-for-retinoid-acne-skin",
            title="Non-Comedogenic Weightless Ceramide Gel-Milk for Acne-Prone & Humid-Climate Barrier Repair",
            industry_slug="beauty-skincare",
            industry_name="Beauty & Skincare",
            category_slug="barrier-moisturizers",
            category_name="Barrier-Repair Moisturizers",
            primary_problem_id="prob-beau-02",
            consumer_problem_solved=(
                "Delivers 3:1:1 ceramide-cholesterol-fatty acid barrier repair without greasy, heavy, or pore-clogging occlusive bases."
            ),
            target_customer="Combination, oily, and acne-prone consumers using retinoids, benzoyl peroxide, or exfoliating acids.",
            evidence_of_demand=(
                "158 independent demo observations semantically clustered across 'greasy', 'sticky film', and 'heavy cream' complaints."
            ),
            supporting_complaints=problems_by_id["prob-beau-02"].supporting_observations,
            existing_competing_solutions=(
                "Thick pharmacy barrier balms (too heavy for humid day wear) and basic hyaluronic gels (insufficient lipid barrier repair)."
            ),
            identified_market_gap=(
                "True lamellar lipid-ratio barrier emulsion formulated in a breathable, silicone-light, fragrance-free milk-gel vehicle."
            ),
            proposed_product_concept=(
                "50ml airless pump barrier gel-milk combining ceramides NP/AP/EOP, 2% panthenol, and squalane-free lightweight "
                "emollients designed specifically to layer cleanly under daily SPF without shine."
            ),
            potential_differentiators=[
                "Explicitly formulated without heavy waxes, shea butter, or essential oils",
                "Tested for zero pilling under matte and fluid sunscreens",
                "Clear comedogenicity & humidity-comfort wear ratings",
            ],
            possible_price_positioning="Mid-Tier Clinical: ₹599–₹799 (India) / $19–$26 (US/EU) [Hypothesis — requires WTP validation]",
            commercial_risks=[
                "Emulsion stability for true lamellar ceramides in ultra-light textures requires experienced formulation chemists",
                "High skepticism around 'non-comedogenic' marketing claims without real user trials",
            ],
            recommended_validation_experiment=(
                "Recruit 25 active tretinoin/adapalene users in humid cities for a 14-day split-face texture and irritation log "
                "comparing two bench emulsion viscosities."
            ),
            explicit_assumptions=[
                "Assumes consumers actively distinguish lipid barrier repair from basic humectant hydration.",
                "Pricing and repeat cadence are hypotheses until validated with pilot cohort.",
            ],
            source_references=[
                "[DEMO SAMPLE] r/SkincareAddiction barrier repair thread",
                "[DEMO SAMPLE] Sensitive skincare D2C reviews",
            ],
            geography="India, United States & European Union",
            consumer_segment="Acne-Prone Retinoid Users",
            status="detected",
            score=compute_opportunity_score(
                OpportunityScoreDimensions(
                    problem_recurrence=81,
                    evidence_quality=82,
                    demand_momentum=79,
                    competitive_whitespace=83,
                    commercial_relevance=85,
                    feasibility=75,
                    data_coverage=74,
                ),
                rationales={
                    "problem_recurrence": "158 deduplicated mentions coalesced via semantic texture clustering.",
                    "evidence_quality": "Clear unmet need bridging heavy creams and weak gels.",
                    "demand_momentum": "Steady upward trend tied to growing retinoid/active adoption.",
                    "competitive_whitespace": "Strong gap between occlusive pharmacy balms and hydrating gels.",
                    "commercial_relevance": "High cross-sell potential alongside SPF and active serums.",
                    "feasibility": "Achievable with established contract cosmetic labs; 12-week stability testing needed.",
                    "data_coverage": "Moderate-to-good sample coverage across 3 regions.",
                },
            ),
            is_demo=True,
            data_origin="demo_seed",
            verification_status="demonstration",
        ),
        ProductOpportunity(
            id="opp-fash-03",
            slug="dual-ratio-precision-inseam-denim-capsule",
            title="Dual-Ratio (Standard & Contoured Waist) Denim Capsule in 3 True-Proportional Inseams",
            industry_slug="fashion-streetwear",
            industry_name="Fashion & Streetwear",
            category_slug="denim-bottoms",
            category_name="Denim & Bottoms",
            primary_problem_id="prob-fash-03",
            consumer_problem_solved=(
                "Eliminates back-waist gapping and knee-break misalignment for petite, tall, and curvy body proportions."
            ),
            target_customer="Women and unisex denim buyers tired of high online return rates and ₹500–$35 tailoring bills per pair.",
            evidence_of_demand=(
                "163 independent demo observations with critical severity and persistent year-round dissatisfaction across US/UK/India."
            ),
            supporting_complaints=problems_by_id["prob-fash-03"].supporting_observations,
            existing_competing_solutions=(
                "Mass denim retailers offering single-block grading with shortened hems rather than re-proportioned rises and knee breaks."
            ),
            identified_market_gap=(
                "Focused 2-silhouette D2C denim line offering explicit waist-to-hip ratio selection + 27\"/30\"/33\" true graded patterns."
            ),
            proposed_product_concept=(
                "100% rigid-look comfort denim (99% cotton, 1% elastane) in one straight and one wide-leg silhouette, "
                "engineered on two distinct hip-to-waist blocks and three proportional inseam grades."
            ),
            potential_differentiators=[
                "Explicit hip-to-waist differential selector on PDP instead of vague size charts",
                "True proportional knee-point and rise grading per inseam",
                "Potential to reduce size-related returns versus industry baseline (hypothesis)",
            ],
            possible_price_positioning="Accessible Specialist Denim: ₹3,200–₹4,200 (India) / $78–$98 (US/UK) [Hypothesis]",
            commercial_risks=[
                "High SKU multiplication (waist × ratio × inseam) increases working capital and dead-stock risk",
                "Requires precision pattern-making and strict factory tolerance QC",
            ],
            recommended_validation_experiment=(
                "Conduct 20 structured fit-interview sessions and test a made-to-order 100-unit micro-batch pre-sale "
                "using a 3-measurement fit quiz before committing to stocked inventory."
            ),
            explicit_assumptions=[
                "SKU inventory complexity can be mitigated initially via pre-order or micro-batch production.",
                "Return-rate reduction is an operational hypothesis requiring pilot measurement.",
            ],
            source_references=[
                "[DEMO SAMPLE] r/PetiteFashionAdvice denim fit breakdown",
            ],
            geography="United States, United Kingdom & India",
            consumer_segment="Petite, Tall & Curvy Buyers",
            status="detected",
            score=compute_opportunity_score(
                OpportunityScoreDimensions(
                    problem_recurrence=84,
                    evidence_quality=79,
                    demand_momentum=72,
                    competitive_whitespace=86,
                    commercial_relevance=78,
                    feasibility=58,
                    data_coverage=71,
                ),
                rationales={
                    "problem_recurrence": "163 independent complaints with critical personal frustration.",
                    "evidence_quality": "Strong qualitative specificity; needs broader non-US review validation.",
                    "demand_momentum": "Consistent evergreen demand rather than hype-driven spike.",
                    "competitive_whitespace": "Few indie D2C brands invest in dual-block true-proportion grading.",
                    "commercial_relevance": "High loyalty and repeat rate once a customer finds a reliable fit.",
                    "feasibility": "Lower score due to SKU matrix complexity and inventory capital intensity.",
                    "data_coverage": "Heavier US/UK skew; Indian sizing benchmarks need dedicated CSV dataset.",
                },
            ),
            is_demo=True,
            data_origin="demo_seed",
            verification_status="demonstration",
        ),
        ProductOpportunity(
            id="opp-fash-02",
            slug="opaque-double-weave-humid-commute-shirting",
            title="Opaque Double-Weave Linen-Tencel Commuter Shirting for Tropical Humidity",
            industry_slug="fashion-streetwear",
            industry_name="Fashion & Streetwear",
            category_slug="climate-adaptable-apparel",
            category_name="Humid-Climate & Breathable Apparel",
            primary_problem_id="prob-fash-02",
            consumer_problem_solved=(
                "Solves transparency and rapid creasing of summer linen while avoiding heat-trapping synthetic office shirts."
            ),
            target_customer="Urban professionals in humid metros needing crisp, opaque, breathable office-to-evening shirting.",
            evidence_of_demand="142 independent demo observations concentrated in humid metro discussions across India and US South.",
            supporting_complaints=problems_by_id["prob-fash-02"].supporting_observations,
            existing_competing_solutions="Standard 130 GSM sheer linen shirts or non-breathable polyester-cotton blends.",
            identified_market_gap="Breathable 175 GSM linen-Tencel twill/double-weave shirts engineered specifically for opacity without an undershirt.",
            proposed_product_concept="60% Tencel / 40% European flax linen relaxed-tailored shirt with underarm gusset ventilation and crease-recovery drape.",
            potential_differentiators=[
                "Verified opacity test on light colorways (white/ivory) without requiring inner vests",
                "Significantly lower crease retention than 100% plain-weave linen",
            ],
            possible_price_positioning="Mid-Premium Workwear: ₹2,800–₹3,600 (India) / $68–$85 (US) [Hypothesis]",
            commercial_risks=[
                "Custom linen-Tencel blends carry higher mill MOQs",
                "Seasonal demand peaks in Q2–Q3 in temperate markets (year-round in tropical metros)",
            ],
            recommended_validation_experiment="Ship 15 swatch + prototype kits to Mumbai/Bengaluru commuters for a 5-workday wear & crease diary.",
            explicit_assumptions=[
                "Assumes commuters are willing to pay a 25–35% premium over standard cotton shirts for opacity + breathability.",
            ],
            source_references=[
                "[DEMO SAMPLE] r/IndianFashionAddicts summer office wear",
                "[DEMO SAMPLE] Commuter apparel feedback log",
            ],
            geography="India & United States",
            consumer_segment="Urban Commuters",
            status="detected",
            score=compute_opportunity_score(
                OpportunityScoreDimensions(
                    problem_recurrence=76,
                    evidence_quality=75,
                    demand_momentum=74,
                    competitive_whitespace=81,
                    commercial_relevance=80,
                    feasibility=79,
                    data_coverage=68,
                ),
                rationales={
                    "problem_recurrence": "142 independent complaints with steady tropical-city recurrence.",
                    "evidence_quality": "Clear functional tradeoff stated repeatedly by commuters.",
                    "demand_momentum": "Consistent growth; partially seasonal outside tropical metros.",
                    "competitive_whitespace": "Strong gap in verified opaque breathable light-color shirting.",
                    "commercial_relevance": "Direct fit for emerging Indian & US D2C minimalist apparel brands.",
                    "feasibility": "High feasibility via established linen-lyocell mills in India.",
                    "data_coverage": "Moderate coverage; expand with Southeast Asia & Gulf metro sources.",
                },
            ),
            is_demo=True,
            data_origin="demo_seed",
            verification_status="demonstration",
        ),
        ProductOpportunity(
            id="opp-beau-03",
            slug="airless-opaque-fresh-batch-vitamin-c-serum",
            title="Opaque Airless-Pump Stabilized Vitamin C Serum with Printed Bottling Date",
            industry_slug="beauty-skincare",
            industry_name="Beauty & Skincare",
            category_slug="active-serums-packaging",
            category_name="Active Serums & Dispensing",
            primary_problem_id="prob-beau-03",
            consumer_problem_solved="Prevents premature oxidation, dropper leakage, and efficacy loss in affordable Vitamin C serums.",
            target_customer="Ingredient-literate skincare buyers frustrated by throwing away half-used amber-oxidized dropper bottles.",
            evidence_of_demand="119 independent demo observations citing premature oxidation and travel leaks.",
            supporting_complaints=problems_by_id["prob-beau-03"].supporting_observations,
            existing_competing_solutions="Mass-market dropper bottles ($10–$25) and luxury airless clinical serums ($85–$160).",
            identified_market_gap="Sub-$25 / sub-₹999 stabilized Vitamin C packaged in UV-opaque nitrogen-flushed airless pumps with freshness date stamps.",
            proposed_product_concept="15% L-Ascorbic + Ferulic + Vitamin E serum in a 30ml matte UV-blocking airless pump stamped with exact fill date.",
            potential_differentiators=[
                "Zero-dropper airless dispensing eliminates daily oxygen ingress",
                "Printed 'Filled On' freshness date and color-chart potency guarantee",
            ],
            possible_price_positioning="Accessible Clinical: ₹799–₹999 (India) / $20–$26 (US/UK) [Hypothesis]",
            commercial_risks=[
                "Airless packaging increases unit COGS by $0.45–$0.80 versus glass droppers",
                "Requires rapid inventory turnover to uphold freshness promise",
            ],
            recommended_validation_experiment="A/B test 'Airless Fresh-Date Guarantee' positioning vs standard dropper messaging on a 500-visitor concept survey.",
            explicit_assumptions=[
                "Assumes packaging oxidation anxiety is strong enough to drive brand switching in a crowded active-serum category.",
            ],
            source_references=["[DEMO SAMPLE] Affordable Vitamin C stability test"],
            geography="India, United States & United Kingdom",
            consumer_segment="Ingredient-Literate Skincare Buyers",
            status="detected",
            score=compute_opportunity_score(
                OpportunityScoreDimensions(
                    problem_recurrence=71,
                    evidence_quality=76,
                    demand_momentum=69,
                    competitive_whitespace=72,
                    commercial_relevance=77,
                    feasibility=84,
                    data_coverage=66,
                ),
                rationales={
                    "problem_recurrence": "119 independent mentions across reviews and video threads.",
                    "evidence_quality": "Highly concrete packaging defect with visual proof (color change).",
                    "demand_momentum": "Steady rather than surging; mature active category.",
                    "competitive_whitespace": "Moderate—some clinical brands use airless pumps at higher price points.",
                    "commercial_relevance": "Strong replenishment product if freshness builds trust.",
                    "feasibility": "High—off-the-shelf airless components and proven ferulic formulas exist.",
                    "data_coverage": "Moderate sample size; expand with marketplace review CSV ingestion.",
                },
            ),
            is_demo=True,
            data_origin="demo_seed",
            verification_status="demonstration",
        ),
    ]


DEMO_OPPORTUNITIES: list[ProductOpportunity] = _build_demo_opportunities()

DEMO_TRENDS: list[TrendSignal] = [
    TrendSignal(
        id="trd-01",
        title="Transparent Lab-Verified SPF & Photostability Disclosures",
        summary="Consumers are actively asking for ISO 24444 / in-vivo test certificates before buying D2C sunscreens rather than trusting influencer claims.",
        industry_slug="beauty-skincare",
        industry_name="Beauty & Skincare",
        category_name="Sunscreens & Daily SPF",
        signal_category="ingredient",
        stage="accelerating",
        highest_evidence_tier="purchase_intention",
        geography="India & Global",
        momentum_pct=64.2,
        confidence="high",
        historical_series=[
            {"period": "2026-07", "attention": 42, "interest": 24, "purchase_intention": 9},
            {"period": "2026-08", "attention": 51, "interest": 31, "purchase_intention": 13},
            {"period": "2026-09", "attention": 64, "interest": 40, "purchase_intention": 19},
            {"period": "2026-10", "attention": 73, "interest": 49, "purchase_intention": 24},
            {"period": "2026-11", "attention": 89, "interest": 62, "purchase_intention": 33},
        ],
        is_demo=True,
        data_origin="demo_seed",
        verification_status="demonstration",
    ),
    TrendSignal(
        id="trd-02",
        title="Spec-Driven Garment Engineering (GSM, Rib Weight & Pre-Shrink Proof)",
        summary="Streetwear shoppers are moving past generic 'oversized heavyweight' copy toward explicit textile specifications and post-wash durability.",
        industry_slug="fashion-streetwear",
        industry_name="Fashion & Streetwear",
        category_name="Heavyweight Essentials & Tees",
        signal_category="material",
        stage="accelerating",
        highest_evidence_tier="purchase_intention",
        geography="India, US & UK",
        momentum_pct=48.5,
        confidence="high",
        historical_series=[
            {"period": "2026-07", "attention": 35, "interest": 19, "purchase_intention": 7},
            {"period": "2026-08", "attention": 44, "interest": 26, "purchase_intention": 11},
            {"period": "2026-09", "attention": 52, "interest": 33, "purchase_intention": 15},
            {"period": "2026-10", "attention": 61, "interest": 41, "purchase_intention": 19},
            {"period": "2026-11", "attention": 74, "interest": 51, "purchase_intention": 26},
        ],
        is_demo=True,
        data_origin="demo_seed",
        verification_status="demonstration",
    ),
    TrendSignal(
        id="trd-03",
        title="Fragrance-Free Barrier-First Minimalist Routines",
        summary="Post-exfoliation skin-barrier fatigue is shifting interest from multi-step 8-product routines toward 3-step lipid-repair essentials.",
        industry_slug="beauty-skincare",
        industry_name="Beauty & Skincare",
        category_name="Barrier-Repair Moisturizers",
        signal_category="usage",
        stage="consistent",
        highest_evidence_tier="interest",
        geography="Global",
        momentum_pct=21.4,
        confidence="medium",
        historical_series=[
            {"period": "2026-07", "attention": 60, "interest": 39, "purchase_intention": 14},
            {"period": "2026-08", "attention": 63, "interest": 42, "purchase_intention": 15},
            {"period": "2026-09", "attention": 65, "interest": 44, "purchase_intention": 16},
            {"period": "2026-10", "attention": 69, "interest": 47, "purchase_intention": 18},
            {"period": "2026-11", "attention": 73, "interest": 50, "purchase_intention": 19},
        ],
        is_demo=True,
        data_origin="demo_seed",
        verification_status="demonstration",
    ),
    TrendSignal(
        id="trd-04",
        title="Ultra-Baggy Raw-Hem Graphic Streetwear Drops",
        summary="High social engagement but declining purchase-intent mentions; signs of aesthetic fatigue and heavy discounting.",
        industry_slug="fashion-streetwear",
        industry_name="Fashion & Streetwear",
        category_name="Heavyweight Essentials & Tees",
        signal_category="aesthetic",
        stage="potentially_oversaturated",
        highest_evidence_tier="attention",
        geography="US & India",
        momentum_pct=-14.8,
        confidence="medium",
        historical_series=[
            {"period": "2026-07", "attention": 92, "interest": 41, "purchase_intention": 14},
            {"period": "2026-08", "attention": 89, "interest": 37, "purchase_intention": 12},
            {"period": "2026-09", "attention": 84, "interest": 32, "purchase_intention": 9},
            {"period": "2026-10", "attention": 79, "interest": 27, "purchase_intention": 7},
            {"period": "2026-11", "attention": 76, "interest": 23, "purchase_intention": 6},
        ],
        is_demo=True,
        data_origin="demo_seed",
        verification_status="demonstration",
    ),
]

DEMO_COMPETITORS: list[CompetitorProfile] = [
    CompetitorProfile(
        id="comp-01",
        name="Archetype D2C Streetwear Basics (Demo Benchmark A)",
        industry_slug="fashion-streetwear",
        industry_name="Fashion & Streetwear",
        category_name="Heavyweight Essentials & Tees",
        target_geography="India & Global",
        price_positioning="₹1,699–₹2,499 ($28–$45)",
        common_features=["240 GSM jersey marketing", "Drop-shoulder boxy silhouette", "Rapid seasonal color drops"],
        repeated_negative_feedback=[
            "Collar rib loosens and waves after 3–5 home washes",
            "Inconsistent chest/length sizing across colorways",
        ],
        product_limitations=["No published shrinkage tolerance", "Standard 100% cotton rib without elastane recovery"],
        missing_features=["Wash-durability warranty", "Petite/tall length variants"],
        differentiation_opportunities=["Publish 20-wash dimensional stability report", "Upgrade neck rib to 340 GSM elastane-reinforced knit"],
        source_references=[DEMO_PROBLEMS[0].supporting_observations[0]],
        is_demo=True,
        data_origin="demo_seed",
        verification_status="demonstration",
    ),
    CompetitorProfile(
        id="comp-02",
        name="Archetype Indie Gel SPF Brand (Demo Benchmark B)",
        industry_slug="beauty-skincare",
        industry_name="Beauty & Skincare",
        category_name="Sunscreens & Daily SPF",
        target_geography="India",
        price_positioning="₹499–₹699 ($7–$10)",
        common_features=["Lightweight gel texture", "Zero initial white cast", "Influencer-heavy distribution"],
        repeated_negative_feedback=[
            "Stings eyes during outdoor humid commutes",
            "Pills when layered over hydrating serums or moisturizer",
            "Skepticism regarding real-world outdoor UV protection",
        ],
        product_limitations=["Limited sweat/water resistance", "No batch-level ISO 24444 report linked on packaging"],
        missing_features=["Verified photostability certification", "Airless measured-dose dispensing"],
        differentiation_opportunities=["Lead with verifiable clinical SPF proof + no-sting humid wear-test results"],
        source_references=[DEMO_PROBLEMS[3].supporting_observations[0]],
        is_demo=True,
        data_origin="demo_seed",
        verification_status="demonstration",
    ),
]
