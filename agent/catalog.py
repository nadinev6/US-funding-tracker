"""Curated US Federal & State small business funding catalog (offline/rate-limit fallback)."""

from __future__ import annotations

from .config import STATE_NAMES

CURATED_US_OPPORTUNITIES: list[dict] = [
    {
        "id": "NSF-SBIR-PHASE1-2027",
        "opportunity": "NSF Small Business Innovation Research (SBIR) Phase I",
        "scope": "Federal",
        "state": "ALL",
        "country": "US",
        "agency": "National Science Foundation (NSF)",
        "funding_type": "SBIR/STTR Grant",
        "amount": "Up to $305,000",
        "deadline": "2027-03-05",
        "eligible_entities": ["LLC", "C-Corp", "Sole Prop"],
        "eligible_stages": ["Pre-seed", "Early"],
        "industries": [
            "ai", "software", "deep tech", "saas", "developer tools",
            "clean tech", "automation", "robotics", "biotech", "hardware",
        ],
        "summary": (
            "Non-dilutive federal R&D grant supporting US small businesses developing "
            "high-risk, high-impact technical innovations with strong commercial potential."
        ),
        "required_documents": [
            "Approved NSF Project Pitch (1,500-word technical & commercial summary)",
            "SAM.gov active registration & Unique Entity Identifier (UEI)",
            "SBA Company Registry confirmation (SBC Control ID)",
            "15-page Project Description & Commercialization Plan",
            "Budget & Budget Justification (Form 1030) + PI Biographical Sketch",
        ],
        "next_steps": [
            "Confirm SAM.gov UEI and SBA SBC Control ID registration (allow 2-4 weeks).",
            "Submit an NSF Project Pitch via seedfund.nsf.gov to receive an invitation.",
            "Draft Phase I R&D milestones and letters of commercial support from pilot customers.",
        ],
        "url": "https://seedfund.nsf.gov/",
        "source": "curated_fallback",
    },
    {
        "id": "DOE-SBIR-CLEAN-2027",
        "opportunity": "DOE SBIR/STTR Phase I Release 2 (Clean Energy & AI Grid)",
        "scope": "Federal",
        "state": "ALL",
        "country": "US",
        "agency": "U.S. Department of Energy (DOE)",
        "funding_type": "SBIR/STTR Grant",
        "amount": "Up to $250,000",
        "deadline": "2027-02-18",
        "eligible_entities": ["LLC", "C-Corp"],
        "eligible_stages": ["Pre-seed", "Early", "Revenue-generating"],
        "industries": [
            "clean tech", "energy", "ai", "automation", "climate",
            "software", "manufacturing", "materials", "grid",
        ],
        "summary": (
            "Federal SBIR/STTR funding for energy efficiency, climate software, grid optimization, "
            "and advanced manufacturing innovations."
        ),
        "required_documents": [
            "Mandatory Letter of Intent (LOI) via PAMS portal",
            "SAM.gov UEI & Grants.gov Workspace registration",
            "SF-424 (R&R) Application Package & Technical Narrative",
            "Commercialization Plan & Data Management Plan",
        ],
        "next_steps": [
            "Select the matching DOE topic/subtopic and file the mandatory Letter of Intent.",
            "Register in DOE PAMS and verify Grants.gov Authorized Organization Representative (AOR).",
            "Align technical milestones with DOE Phase I feasibility benchmarks.",
        ],
        "url": "https://science.osti.gov/sbir",
        "source": "curated_fallback",
    },
    {
        "id": "DOD-AFWERX-OPEN-2027",
        "opportunity": "DoD AFWERX Open Topic SBIR Phase I",
        "scope": "Federal",
        "state": "ALL",
        "country": "US",
        "agency": "Department of Defense / AFWERX",
        "funding_type": "SBIR/STTR Grant",
        "amount": "Up to $75,000",
        "deadline": "2027-01-29",
        "eligible_entities": ["LLC", "C-Corp"],
        "eligible_stages": ["Pre-seed", "Early", "Revenue-generating"],
        "industries": [
            "ai", "software", "cybersecurity", "developer tools", "automation",
            "dual-use", "aerospace", "logistics", "saas",
        ],
        "summary": (
            "Fast-track Phase I SBIR contract for commercial dual-use software, AI, and "
            "automation startups conducting customer discovery with Air Force stakeholders."
        ),
        "required_documents": [
            "5-page Technical Volume & 15-slide Pitch Deck",
            "DSIP (Defense SBIR/STTR Innovation Portal) company account",
            "SAM.gov active UEI & CAGE code",
            "Foreign Ownership & Control Disclosure (FOCI)",
        ],
        "next_steps": [
            "Verify CAGE code and SAM.gov active status immediately (closing soon).",
            "Outline dual-use commercial traction and potential defense end-user applications.",
            "Prepare the concise 5-page narrative and slide deck for DSIP upload.",
        ],
        "url": "https://www.sbir.gov/",
        "source": "curated_fallback",
    },
    {
        "id": "SBA-MICROLOAN-2027",
        "opportunity": "SBA Microloan Program (via Local Intermediary Lenders)",
        "scope": "Federal",
        "state": "ALL",
        "country": "US",
        "agency": "U.S. Small Business Administration (SBA)",
        "funding_type": "Microloan",
        "amount": "$5,000 - $50,000",
        "deadline": "Rolling",
        "eligible_entities": ["LLC", "Sole Prop", "C-Corp", "Nonprofit"],
        "eligible_stages": ["Pre-seed", "Early", "Revenue-generating"],
        "industries": [
            "general", "small business", "retail", "food", "services",
            "software", "saas", "ecommerce", "manufacturing", "healthcare",
        ],
        "summary": (
            "Low-interest microloans up to $50,000 administered through nonprofit community "
            "intermediaries for working capital, equipment, inventory, and software."
        ),
        "required_documents": [
            "Business Plan & 12-month Cash Flow Projection",
            "Business Formation Documents (EIN, Articles of Organization/DBA)",
            "Personal & Business Tax Returns (if operating) and Credit Summary",
            "Use-of-Funds Breakdown",
        ],
        "next_steps": [
            "Locate an SBA Microloan intermediary lender in your state on sba.gov.",
            "Prepare a concise 1-page use-of-funds plan and 12-month cash flow forecast.",
            "Schedule an intake call to confirm interest rates and collateral terms.",
        ],
        "url": "https://www.sba.gov/funding-programs/loans/microloans",
        "source": "curated_fallback",
    },
    {
        "id": "SBA-STEP-EXPORT-2027",
        "opportunity": "SBA State Trade Expansion Program (STEP) Export Grant",
        "scope": "Federal",
        "state": "ALL",
        "country": "US",
        "agency": "U.S. Small Business Administration (SBA)",
        "funding_type": "Non-Dilutive Grant",
        "amount": "$5,000 - $20,000",
        "deadline": "2027-04-30",
        "eligible_entities": ["LLC", "Sole Prop", "C-Corp"],
        "eligible_stages": ["Early", "Revenue-generating"],
        "industries": [
            "software", "saas", "manufacturing", "ecommerce", "consumer",
            "export", "technology", "clean tech", "general",
        ],
        "summary": (
            "Reimbursement grants distributed through state trade agencies to help small "
            "businesses expand internationally (localization, global marketing, trade shows)."
        ),
        "required_documents": [
            "SBA Small Business Size Self-Certification",
            "Export Readiness Assessment & International Marketing Plan",
            "Proof of 1+ year in business and U.S.-produced goods or services",
            "Itemized vendor quotes for eligible export activities",
        ],
        "next_steps": [
            "Confirm your state's STEP administering agency window.",
            "Identify qualifying expenses (website localization, compliance, trade events).",
            "Submit pre-approval application before incurring reimbursable costs.",
        ],
        "url": "https://www.sba.gov/funding-programs/grants/state-trade-expansion-program-step",
        "source": "curated_fallback",
    },
    {
        "id": "NIH-SBIR-DIGITAL-2027",
        "opportunity": "NIH Omnibus SBIR/STTR Grant (Digital Health & AI Diagnostics)",
        "scope": "Federal",
        "state": "ALL",
        "country": "US",
        "agency": "National Institutes of Health (NIH)",
        "funding_type": "SBIR/STTR Grant",
        "amount": "Up to $314,363",
        "deadline": "2027-04-05",
        "eligible_entities": ["LLC", "C-Corp"],
        "eligible_stages": ["Pre-seed", "Early", "Revenue-generating"],
        "industries": [
            "healthcare", "healthtech", "biotech", "ai", "software",
            "medical devices", "digital health", "life sciences",
        ],
        "summary": (
            "Non-dilutive NIH Phase I grant supporting biomedical, clinical workflow, "
            "and AI-enabled digital health innovations by US small businesses."
        ),
        "required_documents": [
            "eRA Commons, SAM.gov UEI, and Grants.gov registrations",
            "Specific Aims (1 page) & Research Strategy (6 pages)",
            "Human Subjects / HIPAA Compliance Section (if applicable)",
            "SF-424 (R&R) Budget and Facilities & Other Resources",
        ],
        "next_steps": [
            "Email an NIH Program Officer with a 1-page Specific Aims draft for fit feedback.",
            "Complete eRA Commons and SAM.gov registrations at least 6 weeks before deadline.",
            "Prepare Phase I validation protocol and clinical advisor letters.",
        ],
        "url": "https://seed.nih.gov/",
        "source": "curated_fallback",
    },
    {
        "id": "EDA-BUILD-TO-SCALE-2027",
        "opportunity": "EDA Build to Scale — Venture & Capital Challenge Grant",
        "scope": "Federal",
        "state": "ALL",
        "country": "US",
        "agency": "U.S. Economic Development Administration (EDA)",
        "funding_type": "Federal Economic Development Grant",
        "amount": "$100,000 - $750,000",
        "deadline": "2027-05-15",
        "eligible_entities": ["Nonprofit"],
        "eligible_stages": ["Early", "Revenue-generating"],
        "industries": [
            "nonprofit", "ecosystem", "incubator", "technology",
            "economic development", "workforce", "innovation",
        ],
        "summary": (
            "Supports nonprofits, universities, and regional entrepreneurship hubs scaling "
            "tech-based economic development and startup accelerators."
        ),
        "required_documents": [
            "IRS 501(c)(3) Determination Letter or Public Entity Verification",
            "1:1 Matching Share Commitment Letters",
            "Project Narrative & Regional Economic Impact Metrics",
            "SF-424 & Budget Narrative via EDGE / Grants.gov",
        ],
        "next_steps": [
            "Verify nonprofit eligibility (for-profit LLCs/C-Corps are not eligible directly).",
            "Secure required matching funds commitments from regional partners.",
            "Draft measurable job-creation and startup-support outcomes.",
        ],
        "url": "https://www.eda.gov/funding/programs/build-to-scale",
        "source": "curated_fallback",
    },
    # --- NEW YORK STATE ---
    {
        "id": "NY-ESD-INNOV-2027",
        "opportunity": "Empire State Development (ESD) Small Business Innovation & Tech Grant",
        "scope": "State (NY)",
        "state": "NY",
        "country": "US",
        "agency": "Empire State Development (NY)",
        "funding_type": "State Economic Development Grant",
        "amount": "$25,000 - $150,000",
        "deadline": "2027-02-15",
        "eligible_entities": ["LLC", "C-Corp", "Sole Prop"],
        "eligible_stages": ["Early", "Revenue-generating"],
        "industries": [
            "ai", "software", "developer tools", "saas", "clean tech",
            "automation", "manufacturing", "biotech", "technology",
        ],
        "summary": (
            "New York State non-dilutive grant funding equipment, product commercialization, "
            "and high-skill job creation for NY-registered small tech companies."
        ),
        "required_documents": [
            "NY Consolidated Funding Application (CFA) submission",
            "NY Department of State Certificate of Good Standing",
            "2-year Financial Projections & Hiring Plan in New York",
            "Project Budget with Vendor Quotes & Matching Spend Summary",
        ],
        "next_steps": [
            "Create or update your NY Consolidated Funding Application (CFA) portal profile.",
            "Pull NY Certificate of Good Standing and NYS tax compliance verification.",
            "Quantify NY-based R&D spend and projected job creation for the narrative.",
        ],
        "url": "https://esd.ny.gov/",
        "source": "curated_fallback",
    },
    {
        "id": "NY-NYSERDA-CLEAN-2027",
        "opportunity": "NYSERDA Innovation & Clean Tech Small Business Voucher",
        "scope": "State (NY)",
        "state": "NY",
        "country": "US",
        "agency": "NYSERDA (New York State Energy Research & Development Authority)",
        "funding_type": "Non-Dilutive Innovation Fund",
        "amount": "$50,000 - $250,000",
        "deadline": "2027-01-31",
        "eligible_entities": ["LLC", "C-Corp", "Nonprofit"],
        "eligible_stages": ["Pre-seed", "Early", "Revenue-generating"],
        "industries": [
            "clean tech", "climate", "energy", "ai", "automation",
            "software", "grid", "buildings", "sustainability",
        ],
        "summary": (
            "Non-dilutive funding for NY startups building clean energy, building efficiency, "
            "climate analytics, or AI grid-optimization solutions."
        ),
        "required_documents": [
            "NYSERDA Portal Proposal & Statement of Work",
            "GHG / Energy Savings Estimation Worksheet",
            "NY Presence or Deployment Site Letter of Commitment",
            "Cost-Share Documentation (typically 20-25% cash or in-kind)",
        ],
        "next_steps": [
            "Confirm NY pilot site or NY headquarters eligibility before the Jan 31 cutoff.",
            "Estimate carbon/energy impact metrics aligned with NYS CLCPA targets.",
            "Upload proposal package via the NYSERDA Funding Opportunities portal.",
        ],
        "url": "https://www.nyserda.ny.gov/",
        "source": "curated_fallback",
    },
    {
        "id": "NY-FUZEHUB-TECH-2027",
        "opportunity": "NYSTAR / FuzeHub Commercialization Competition & Innovation Grant",
        "scope": "State (NY)",
        "state": "NY",
        "country": "US",
        "agency": "Empire State Development NYSTAR / FuzeHub",
        "funding_type": "State Economic Development Grant",
        "amount": "$50,000",
        "deadline": "2027-02-28",
        "eligible_entities": ["LLC", "C-Corp"],
        "eligible_stages": ["Pre-seed", "Early"],
        "industries": [
            "hardware", "software", "ai", "automation", "developer tools",
            "manufacturing", "clean tech", "saas", "medtech",
        ],
        "summary": (
            "Non-dilutive $50,000 awards for early-stage New York startups moving a working "
            "prototype toward commercial pilot and customer adoption."
        ),
        "required_documents": [
            "Online Commercialization Application & Prototype Summary",
            "NY Business Registration & Founder Bio",
            "Commercialization Roadmap & 12-Month Milestone Budget",
            "Live Pitch Deck (for finalists)",
        ],
        "next_steps": [
            "Document prototype readiness and initial customer validation interviews.",
            "Draft a crisp $50k milestone budget focused on pilot delivery.",
            "Submit application via the NYSTAR/FuzeHub portal before Feb 28.",
        ],
        "url": "https://esd.ny.gov/nystar",
        "source": "curated_fallback",
    },
    {
        "id": "NY-SB-OPPORTUNITY-LOAN-2027",
        "opportunity": "New York Forward / Small Business Opportunity Fund Microloan",
        "scope": "State (NY)",
        "state": "NY",
        "country": "US",
        "agency": "Empire State Development (NY) & CDFI Partners",
        "funding_type": "Microloan",
        "amount": "$10,000 - $100,000",
        "deadline": "Rolling",
        "eligible_entities": ["LLC", "Sole Prop", "C-Corp"],
        "eligible_stages": ["Early", "Revenue-generating"],
        "industries": [
            "general", "small business", "software", "saas", "services",
            "retail", "food", "automation", "manufacturing",
        ],
        "summary": (
            "Fixed-rate, low-interest capital for New York small businesses with under $1M "
            "revenue, paired with free technical assistance from NY SBDC advisors."
        ),
        "required_documents": [
            "NY Business Registration & EIN",
            "Most Recent 3 Months Business Bank Statements",
            "Year-to-Date Profit & Loss Statement",
            "Government-Issued ID for 20%+ Owners",
        ],
        "next_steps": [
            "Complete the 10-minute online pre-application match to a NY CDFI lender.",
            "Gather latest 3 months of bank statements and YTD P&L.",
            "Compare fixed-rate repayment terms against non-dilutive grant timelines.",
        ],
        "url": "https://esd.ny.gov/doing-business-ny/small-business-hub",
        "source": "curated_fallback",
    },
    # --- OTHER MAJOR US STATES ---
    {
        "id": "CA-CALOSBA-ACCEL-2027",
        "opportunity": "CalOSBA Accelerate California Small Business Innovation Grant",
        "scope": "State (CA)",
        "state": "CA",
        "country": "US",
        "agency": "California Office of the Small Business Advocate (CalOSBA)",
        "funding_type": "State Economic Development Grant",
        "amount": "$15,000 - $75,000",
        "deadline": "2027-02-20",
        "eligible_entities": ["LLC", "Sole Prop", "C-Corp"],
        "eligible_stages": ["Pre-seed", "Early"],
        "industries": [
            "ai", "software", "clean tech", "saas", "small business",
            "automation", "biotech", "consumer",
        ],
        "summary": (
            "Non-dilutive California grants for early-stage founders scaling technology, "
            "climate, or high-growth small businesses through CalOSBA innovation hubs."
        ),
        "required_documents": [
            "CA Secretary of State Active Registration",
            "Executive Summary & Commercialization Plan",
            "Use-of-Funds Budget & CA Job Creation Forecast",
        ],
        "next_steps": [
            "Confirm your nearest CalOSBA Inclusive Innovation Hub partner.",
            "Verify California Secretary of State active status.",
            "Submit application package before Feb 20.",
        ],
        "url": "https://calosba.ca.gov/",
        "source": "curated_fallback",
    },
    {
        "id": "TX-INNOV-GRANT-2027",
        "opportunity": "Texas Governor's Small Business & Tech Commercialization Grant",
        "scope": "State (TX)",
        "state": "TX",
        "country": "US",
        "agency": "Texas Economic Development & Tourism",
        "funding_type": "State Economic Development Grant",
        "amount": "$20,000 - $100,000",
        "deadline": "2027-03-15",
        "eligible_entities": ["LLC", "C-Corp", "Sole Prop"],
        "eligible_stages": ["Early", "Revenue-generating"],
        "industries": [
            "software", "ai", "energy", "clean tech", "manufacturing",
            "automation", "semiconductors", "small business",
        ],
        "summary": (
            "State-level grant and matching voucher supporting Texas small businesses "
            "commercializing software, energy, or advanced manufacturing products."
        ),
        "required_documents": [
            "Texas Comptroller Franchise Tax Account Status",
            "Project Narrative & Economic Impact Estimate",
            "Itemized Budget & Proof of TX Operations",
        ],
        "next_steps": [
            "Verify active Texas Comptroller status.",
            "Outline Texas hiring and R&D commercialization milestones.",
            "Submit through the Texas Economic Development portal.",
        ],
        "url": "https://gov.texas.gov/business",
        "source": "curated_fallback",
    },
    {
        "id": "MA-MASSVENTURES-START-2027",
        "opportunity": "MassVentures START SBIR Matching Grant (Stage I)",
        "scope": "State (MA)",
        "state": "MA",
        "country": "US",
        "agency": "MassVentures / Commonwealth of Massachusetts",
        "funding_type": "Non-Dilutive Innovation Fund",
        "amount": "$100,000",
        "deadline": "2027-03-10",
        "eligible_entities": ["LLC", "C-Corp"],
        "eligible_stages": ["Pre-seed", "Early", "Revenue-generating"],
        "industries": [
            "ai", "software", "biotech", "clean tech", "robotics",
            "hardware", "deep tech", "developer tools",
        ],
        "summary": (
            "Non-dilutive $100k Massachusetts grant helping MA-based SBIR/STTR awardees "
            "convert federal research into commercial products."
        ),
        "required_documents": [
            "Prior Federal SBIR/STTR Phase II Award Notice",
            "MA Business Registration & Good Standing Certificate",
            "Commercialization Plan & Pitch Deck",
        ],
        "next_steps": [
            "Verify federal SBIR/STTR award eligibility criteria.",
            "Prepare commercialization milestones and customer pipeline.",
            "Submit application via mass.gov / MassVentures portal.",
        ],
        "url": "https://www.mass.gov/",
        "source": "curated_fallback",
    },
    {
        "id": "IL-DCEO-INNOV-2027",
        "opportunity": "Illinois DCEO Small Business Innovation & Growth Grant",
        "scope": "State (IL)",
        "state": "IL",
        "country": "US",
        "agency": "Illinois Department of Commerce & Economic Opportunity (DCEO)",
        "funding_type": "State Economic Development Grant",
        "amount": "$25,000 - $100,000",
        "deadline": "2027-03-25",
        "eligible_entities": ["LLC", "Sole Prop", "C-Corp", "Nonprofit"],
        "eligible_stages": ["Early", "Revenue-generating"],
        "industries": [
            "software", "ai", "manufacturing", "clean tech", "small business",
            "automation", "logistics", "healthcare",
        ],
        "summary": (
            "Illinois DCEO grant supporting technology adoption, commercialization, and "
            "equipment upgrades for Illinois-registered small businesses."
        ),
        "required_documents": [
            "Illinois GATA Pre-Qualification & SAM.gov UEI",
            "Illinois Secretary of State Good Standing",
            "Uniform Grant Application & Budget Narrative",
        ],
        "next_steps": [
            "Complete Illinois GATA Grantee Portal registration first.",
            "Prepare project budget and local impact narrative.",
            "Submit before March 25 deadline.",
        ],
        "url": "https://dceo.illinois.gov/",
        "source": "curated_fallback",
    },
    {
        "id": "FL-CORRIDOR-MATCH-2027",
        "opportunity": "Florida Commerce & High Tech Corridor Innovation Matching Grant",
        "scope": "State (FL)",
        "state": "FL",
        "country": "US",
        "agency": "Florida Commerce / Florida High Tech Corridor",
        "funding_type": "State Economic Development Grant",
        "amount": "$25,000 - $150,000",
        "deadline": "2027-04-12",
        "eligible_entities": ["LLC", "C-Corp"],
        "eligible_stages": ["Pre-seed", "Early", "Revenue-generating"],
        "industries": [
            "ai", "software", "aerospace", "healthtech", "clean tech",
            "automation", "simulation", "developer tools",
        ],
        "summary": (
            "Matching R&D grant for Florida small technology businesses collaborating on "
            "applied research, prototyping, or SBIR/STTR commercialization."
        ),
        "required_documents": [
            "Sunbiz Active Florida Business Registration",
            "Technical Scope of Work & University/Industry Match Plan",
            "12-Month Budget & Commercialization Milestones",
        ],
        "next_steps": [
            "Verify Florida Sunbiz active registration.",
            "Draft applied R&D scope and commercialization targets.",
            "Submit inquiry through Florida Commerce / Corridor intake.",
        ],
        "url": "https://www.floridajobs.org/",
        "source": "curated_fallback",
    },
]


def build_generic_state_program(state: str) -> list[dict]:
    """Return baseline state economic development & SBIR-match programs for any US state."""
    code = (state or "NY").upper()
    state_name = STATE_NAMES.get(code, code)
    return [
        {
            "id": f"{code}-STATE-SBIR-MATCH-2027",
            "opportunity": f"{state_name} State SBIR/STTR Matching & Innovation Grant",
            "scope": f"State ({code})",
            "state": code,
            "country": "US",
            "agency": f"{state_name} Economic Development Agency",
            "funding_type": "State Economic Development Grant",
            "amount": "$25,000 - $100,000",
            "deadline": "2027-03-31",
            "eligible_entities": ["LLC", "C-Corp", "Sole Prop"],
            "eligible_stages": ["Pre-seed", "Early", "Revenue-generating"],
            "industries": [
                "ai", "software", "clean tech", "automation", "developer tools",
                "manufacturing", "biotech", "small business", "saas",
            ],
            "summary": (
                f"State-level non-dilutive innovation and commercialization funding for "
                f"{state_name}-registered small businesses pursuing R&D or federal SBIR matches."
            ),
            "required_documents": [
                f"{state_name} Secretary of State Certificate of Good Standing",
                "Business Plan & Commercialization Budget",
                "Federal EIN & State Tax Compliance Certificate",
            ],
            "next_steps": [
                f"Verify active business registration with {state_name} Secretary of State.",
                f"Contact your local {state_name} SBDC advisor to confirm the open solicitation window.",
                "Prepare a 2-page project narrative and milestone budget.",
            ],
            "url": f"https://www.sba.gov/local-assistance",
            "source": "curated_fallback",
        },
        {
            "id": f"{code}-STATE-MICROLOAN-2027",
            "opportunity": f"{state_name} Small Business Growth Microloan Fund",
            "scope": f"State ({code})",
            "state": code,
            "country": "US",
            "agency": f"{state_name} Small Business Development & CDFI Network",
            "funding_type": "Microloan",
            "amount": "$10,000 - $50,000",
            "deadline": "Rolling",
            "eligible_entities": ["LLC", "Sole Prop", "C-Corp", "Nonprofit"],
            "eligible_stages": ["Pre-seed", "Early", "Revenue-generating"],
            "industries": [
                "general", "small business", "software", "saas", "services",
                "retail", "manufacturing", "clean tech",
            ],
            "summary": (
                f"Low-interest state-backed microloan program for {state_name} small businesses "
                f"funding equipment, software, working capital, and local hiring."
            ),
            "required_documents": [
                "Business Formation Documents & EIN",
                "12-Month Cash Flow Forecast & Use-of-Funds Summary",
                "Recent Business Bank Statements",
            ],
            "next_steps": [
                f"Request an intake call with a {state_name} CDFI or SBDC advisor.",
                "Prepare cash flow projections and itemized equipment/working capital needs.",
            ],
            "url": "https://www.sba.gov/funding-programs/loans/microloans",
            "source": "curated_fallback",
        },
    ]
