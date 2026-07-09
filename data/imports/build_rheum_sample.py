#!/usr/bin/env python3
"""
Build the 5 MCQology rheumatology samples into the app's question shapes.

Outputs (in this folder):
  - rheumatology-sample.friendly.json  (IMPORT-GUIDE schema — what a source batch looks like)
  - rheumatology-sample.admin.json     (Admin Console internal shape — what the DB / app stores)

The correct answer for each item is taken verbatim from the PDF's
"Correct Answer:" line — never inferred. Percentages / site chrome are dropped.
Explanation comparison tables are preserved as {type:'table'} blocks.
Figures are stored as {type:'image', src, caption}. (Note: the app renders
image blocks from `src`, so we use `src`, not the buggy convertOne `value`.)
"""
import json, os

SUBJECT = "Internal Medicine"   # the purchasable subject
TOPIC = "Rheumatology"          # topic within the subject (all five samples)

Q = []

# ---------------- Q1 — Antiphospholipid syndrome ----------------
Q.append({
    "id": "mcq-aps-01",
    "subject": SUBJECT,
    "topic": "Antiphospholipid syndrome",
    "status": "Published",
    "stem": "Which of the following conditions is most commonly associated with Antiphospholipid Syndrome (APS)?",
    "choices": [
        {"letter": "A", "text": "SLE (Systemic Lupus Erythematosus)"},
        {"letter": "B", "text": "RA (Rheumatoid Arthritis)"},
        {"letter": "C", "text": "IBD (Inflammatory Bowel Disease)"},
        {"letter": "D", "text": "Ankylosing spondylitis"},
        {"letter": "E", "text": "Hashimoto's thyroiditis"},
    ],
    "correct": "A",
    "image": "",
    "explanationBlocks": [
        {"type": "text", "value": "Antiphospholipid syndrome (APS) is an autoimmune disorder characterized by an increased risk of thrombosis and pregnancy-related complications (e.g., recurrent miscarriages) due to the presence of antiphospholipid antibodies (e.g., lupus anticoagulant, anticardiolipin antibodies)."},
        {"type": "text", "value": "While APS can occur as a primary condition, it is most frequently associated with other autoimmune diseases, with systemic lupus erythematosus (SLE) being the most common associated condition. Up to 40% of patients with SLE have antiphospholipid antibodies, and a significant proportion of these patients will eventually develop clinical manifestations of APS."},
    ],
    "wrongWhy": {
        "B": "RA (Rheumatoid Arthritis) can be associated with secondary APS, but this association is much less frequent than the association with SLE.",
        "C": "IBD (Inflammatory Bowel Disease) is an inflammatory condition of the gastrointestinal tract and is not typically linked to the production of antiphospholipid antibodies.",
        "D": "Ankylosing spondylitis is a seronegative spondyloarthropathy primarily involving the axial skeleton and is not a common cause or association of APS.",
        "E": "Hashimoto's thyroiditis is an autoimmune thyroid disease that, while common, does not have a strong clinical or epidemiological association with antiphospholipid syndrome.",
    },
})

# ---------------- Q2 — SLE / lupus nephritis ----------------
Q.append({
    "id": "mcq-sle-02",
    "subject": SUBJECT,
    "topic": "Systemic lupus erythematosus",
    "status": "Published",
    "stem": "A patient who has been treated for rheumatoid arthritis is prescribed medications. Two weeks later, she develops fever, hematuria, proteinuria, and hypertension.\n\nWhat diagnosis should be considered in this case?",
    "choices": [
        {"letter": "A", "text": "Reactive arthritis"},
        {"letter": "B", "text": "Nephritis of rheumatoid arthritis"},
        {"letter": "C", "text": "SLE (Systemic Lupus Erythematosus)"},
        {"letter": "D", "text": "Pseudogout"},
        {"letter": "E", "text": "Gout"},
    ],
    "correct": "C",
    "image": "",
    "explanationBlocks": [
        {"type": "text", "value": "The patient’s development of fever, hematuria, proteinuria, and hypertension after being treated for what was thought to be rheumatoid arthritis strongly suggests a diagnosis of Systemic Lupus Erythematosus (SLE) with associated lupus nephritis. SLE frequently presents with a symmetrical polyarthritis of the small joints that can be indistinguishable from RA in its early stages."},
        {"type": "text", "value": "However, the emergence of nephritic syndrome (hematuria and hypertension) and constitutional symptoms like fever indicates multisystem involvement, which is a hallmark of SLE. While certain RA medications (TNF-alpha inhibitors or sulfasalazine) can trigger drug-induced lupus erythematosus (DILE), renal involvement and fever are much more characteristic of idiopathic SLE, as DILE typically spares the kidneys and CNS."},
        {"type": "table", "title": "Differentiating the causes of arthritis with/without renal involvement",
         "headers": ["Condition", "Typical symptoms", "Renal involvement"],
         "rows": [
            ["SLE (Systemic Lupus Erythematosus)", "Fever, proteinuria, hematuria, hypertension, butterfly rash", "Lupus nephritis is common; can present with acute kidney dysfunction, proteinuria, and hypertension"],
            ["Reactive arthritis", "Joint pain, conjunctivitis, urethritis", "No significant renal involvement"],
            ["Rheumatoid arthritis", "Joint pain, swelling, morning stiffness", "Rare renal complications; may relate to long-standing disease or medications"],
            ["Pseudogout", "Acute joint pain and inflammation, usually in knees or wrists", "No renal involvement"],
            ["Gout", "Severe joint pain (commonly in the big toe)", "No significant renal involvement unless chronic urate nephropathy"],
         ]},
    ],
    "wrongWhy": {
        "A": "Reactive arthritis typically presents as an asymmetric oligoarthritis following a GI or genitourinary infection, often with uveitis and urethritis, but it does not cause nephritic syndrome or acute hypertension.",
        "B": "Nephritis of rheumatoid arthritis is not a recognized primary manifestation of RA; while RA patients can develop renal amyloidosis or medication-related injury (e.g., NSAIDs), the classic fever + hematuria + hypertension picture is diagnostic of lupus nephritis.",
        "D": "Pseudogout is a calcium pyrophosphate crystal arthropathy that typically presents as acute monoarthritis of a large joint (e.g., knee) and does not cause systemic inflammation or renal disease.",
        "E": "Gout results from monosodium urate crystal deposition and typically presents as an exquisitely painful monoarthritis (often podagra); while it can associate with CKD, it does not present as an acute nephritic syndrome with fever.",
    },
})

# ---------------- Q3 — Polymyositis ----------------
Q.append({
    "id": "mcq-pm-03",
    "subject": SUBJECT,
    "topic": "Idiopathic inflammatory myopathies",
    "status": "Published",
    "stem": "A 40-year-old woman presents with muscle weakness, difficulty climbing stairs, and muscle pain. Laboratory results show elevated muscle enzymes. The physician suspects polymyositis and is deciding on the most useful diagnostic test.\n\nWhich of the following tests is the most useful for diagnosing polymyositis?",
    "choices": [
        {"letter": "A", "text": "Elevated creatinine kinase"},
        {"letter": "B", "text": "ESR (Erythrocyte Sedimentation Rate)"},
        {"letter": "C", "text": "CRP (C-Reactive Protein)"},
        {"letter": "D", "text": "MRI of the muscles"},
        {"letter": "E", "text": "None of the above"},
    ],
    "correct": "A",
    "image": "",
    "explanationBlocks": [
        {"type": "text", "value": "In the initial evaluation of suspected idiopathic inflammatory myopathies such as polymyositis (PM) or dermatomyositis (DM), measurement of muscle enzymes is the most useful first-line diagnostic step. Creatinine kinase (CK) is typically elevated 2–100 times normal in active disease, reflecting significant skeletal muscle damage and necrosis."},
        {"type": "text", "value": "While a muscle biopsy remains the gold standard for definitive diagnosis (showing cell-mediated inflammatory infiltrates involving CD8+ T cells in the endomysium for PM), elevated CK levels are highly sensitive and provide crucial biochemical evidence to support the clinical suspicion of an inflammatory myopathy in a patient with symmetric proximal muscle weakness."},
        {"type": "table", "title": "Polymyositis",
         "headers": ["", "Features"],
         "rows": [
            ["Clinical presentation", "Symmetrical proximal muscle weakness; increasing difficulty climbing stairs, getting up from a chair, carrying heavy objects"],
            ["Pathologic features", "Elevated muscle enzymes (CK, aldolase); autoantibodies (ANA, anti–Jo-1); biopsy: endomysial mononuclear infiltrate, patchy necrosis"],
            ["Associated complications", "Interstitial lung disease; myocarditis"],
         ]},
    ],
    "wrongWhy": {
        "B": "ESR is a nonspecific marker of systemic inflammation that may be normal or only mildly elevated in polymyositis, making it far less useful than CK for targeted diagnosis.",
        "C": "CRP is another acute-phase reactant that, like ESR, does not specifically reflect muscle injury and may remain normal despite active myositis.",
        "D": "MRI of the muscles helps identify muscle edema/inflammation and can guide biopsy site selection, but it is not the primary diagnostic test for identifying myositis.",
        "E": "“None of the above” is incorrect because elevated creatinine kinase is indeed the most useful standard laboratory test among the choices provided.",
    },
})

# ---------------- Q4 — Familial Mediterranean Fever ----------------
Q.append({
    "id": "mcq-fmf-04",
    "subject": SUBJECT,
    "topic": "Familial Mediterranean Fever",
    "status": "Published",
    "stem": "A patient presents with recurrent fever and abdominal pain. The physician is trying to identify the most useful diagnostic clue to guide further investigation.\n\nWhat will guide you in the diagnosis?",
    "choices": [
        {"letter": "A", "text": "Family history of brother with a similar condition"},
        {"letter": "B", "text": "Family history of lupus"},
        {"letter": "C", "text": "Diabetes"},
        {"letter": "D", "text": "Recent travel to an endemic area"},
        {"letter": "E", "text": "History of recent surgery"},
    ],
    "correct": "A",
    "image": "",
    "explanationBlocks": [
        {"type": "text", "value": "The patient’s presentation of recurrent fever and abdominal pain is highly suggestive of Familial Mediterranean Fever (FMF), a hereditary autoinflammatory disorder characterized by episodic, self-limiting attacks of fever and painful polyserositis (most commonly peritonitis causing abdominal pain)."},
        {"type": "text", "value": "FMF is an autosomal recessive condition caused by mutations in the MEFV gene, so a family history of a sibling (such as a brother) with a similar condition is the most significant diagnostic clue. This genetic link is particularly strong in eastern Mediterranean populations (e.g., Jordan, Syria, Turkey), where carrier frequency is high. Recognizing this familial pattern narrows the differential to a specific inherited fever syndrome and can prevent unnecessary procedures such as appendectomy."},
        {"type": "table", "title": "Familial Mediterranean Fever (FMF)",
         "headers": ["", "Details"],
         "rows": [
            ["Definition", "Autosomal recessive autoinflammatory disease characterized by recurrent fever and serositis attacks."],
            ["Onset", "90% have their first attack before age 20. Each attack lasts 6–96 hours, sudden and acute."],
            ["Genetics", "Mutations in MEFV gene on chromosome 16 (short arm); encodes pyrin/marenostrin (in neutrophils/monocytes), regulating inflammation. Most common mutations: M694V, V726A. M694V linked to more severe disease and amyloidosis."],
            ["Clinical features", "Abdominal pain 95% (acute abdomen, peritonitis); monoarthritis 75% (knees, ankles, wrists); pleuritis/chest pain 30% (usually unilateral); pericarditis rare (1%). Can occur with fever or as fever alone."],
            ["Diagnosis clue", "Recurrent episodes of fever with serosal inflammation, especially with relevant ethnicity and positive genetic test."],
            ["Treatment", "Colchicine: aborts ~60% of attacks, reduces severity/frequency, prevents amyloidosis (the most serious complication). Dose 1–2 mg/day. NSAIDs may help during acute attacks."],
         ]},
        {"type": "image", "src": "assets/imported/q4_fmf.png", "caption": "Familial Mediterranean Fever — overview (background, symptoms, diagnosis, causes, treatment)."},
    ],
    "wrongWhy": {
        "B": "Family history of lupus increases the risk for SLE, which can cause serositis and fever, but SLE follows a more chronic, multisystem course (rash, joint pain, renal involvement) rather than the discrete, self-limited episodes seen in FMF.",
        "C": "Diabetes is a risk factor for various infections and vascular complications, but it does not specifically explain recurrent, self-resolving fever and abdominal pain episodes.",
        "D": "Recent travel to an endemic area is a key clue for infections like malaria or typhoid, but these usually present with continuous or progressive illness rather than the long-standing recurrent episodic pattern of FMF.",
        "E": "History of recent surgery would raise suspicion for postoperative complications (abscess, adhesions, infection), but would not explain recurrent episodes over a long period.",
    },
})

# ---------------- Q5 — Osteoarthritis management ----------------
Q.append({
    "id": "mcq-oa-05",
    "subject": SUBJECT,
    "topic": "Osteoarthritis",
    "status": "Published",
    "stem": "A 65-year-old female presents with bilateral knee pain, no morning stiffness, and a pain score of 6/10. The pain is relieved by rest and aggravated by movement.\n\nWhat is the next step in the management of this patient?",
    "choices": [
        {"letter": "A", "text": "Investigate further for RA (Rheumatoid Arthritis)"},
        {"letter": "B", "text": "Start acetaminophen every 6 hours as needed"},
        {"letter": "C", "text": "Prescribe strong analgesic (tramadol)"},
        {"letter": "D", "text": "Start corticosteroids"},
        {"letter": "E", "text": "Discharge home"},
    ],
    "correct": "B",
    "image": "",
    "explanationBlocks": [
        {"type": "text", "value": "The presentation of bilateral knee pain aggravated by movement and relieved by rest, in a patient over 50 with no morning stiffness, is highly characteristic of osteoarthritis (OA). Management of OA follows a stepwise approach, beginning with nonpharmacological measures (weight loss, exercise) and progressing to pharmacological therapy for pain control."},
        {"type": "text", "value": "While NSAIDs (topical or oral) are often first-line pharmacological treatment, acetaminophen remains a suitable option, especially considering the WHO pain ladder and individual patient risk profiles. In this question, initiating a scheduled analgesic like acetaminophen is the most appropriate next step to manage the patient’s 6/10 pain before escalating to stronger agents."},
        {"type": "table", "title": "Osteoarthritis vs Rheumatoid arthritis",
         "headers": ["Category", "Osteoarthritis", "Rheumatoid arthritis"],
         "rows": [
            ["Pathogenesis", "Mechanical wear-and-tear destroys articular cartilage (degenerative) → inflammation with inadequate repair (chondrocyte-mediated).", "Autoimmune inflammation induces pannus (proliferative granulation tissue) that erodes cartilage and bone."],
            ["Predisposing factors", "Age, female, obesity, joint trauma.", "Female, HLA-DR4, HLA-DRB1, tobacco smoking. Rheumatoid factor (IgM anti-IgG Fc, ~80%), anti-CCP antibody."],
            ["Presentation", "Pain in weight-bearing joints after use (end of day), improving with rest. Asymmetric. Knee cartilage loss begins medially (“bowlegged”). No systemic symptoms.", "Pain, swelling, morning stiffness >1 hour, improving with use. Symmetric. Systemic symptoms (fever, fatigue, weight loss). Extra-articular manifestations common."],
            ["Joint findings", "Osteophytes, joint space narrowing (asymmetric), subchondral sclerosis and cysts, loose bodies. Noninflammatory synovial fluid (WBC <2000/mm³). Heberden (DIP) and Bouchard (PIP) nodes, 1st CMC; not MCP.", "Erosions, juxta-articular osteopenia, soft-tissue swelling, subchondral cysts, symmetric joint space narrowing. Deformities: cervical subluxation, ulnar deviation, swan neck, boutonniere. Involves MCP, PIP, wrist; not DIP or 1st CMC."],
            ["Treatment", "Activity modification, acetaminophen, NSAIDs, intra-articular glucocorticoids.", "NSAIDs, glucocorticoids, DMARDs (methotrexate, sulfasalazine), biologics (e.g., TNF-α inhibitors)."],
         ]},
        {"type": "image", "src": "assets/imported/q5_oa.png", "caption": "Stepwise management of osteoarthritis."},
    ],
    "wrongWhy": {
        "A": "Investigating further for RA is unnecessary because the patient lacks RA hallmarks such as prolonged morning stiffness (typically >1 hour).",
        "C": "Prescribing a strong analgesic (tramadol) is inappropriate at this stage; opioids should be reserved for short-term relief in patients who have failed or cannot tolerate NSAIDs and acetaminophen, due to dependence and adverse-effect risks.",
        "D": "Starting corticosteroids is not the standard next step for routine OA; intra-articular glucocorticoid injections can give short-term relief of localized flares, but systemic corticosteroids are not indicated for osteoarthritis.",
        "E": "Discharging home without a management plan or analgesia is inappropriate, as the patient is symptomatic with a significant 6/10 pain score requiring intervention.",
    },
})

# ---------- Derive the friendly IMPORT-GUIDE shape from the admin shape ----------
def to_friendly(a):
    choices = []
    for c in a["choices"]:
        item = {"text": c["text"]}
        if c["letter"] == a["correct"]:
            item["correct"] = True
        choices.append(item)
    explanation = [b["value"] for b in a["explanationBlocks"] if b["type"] == "text"]
    return {
        "subject": a["subject"], "topic": a["topic"], "status": a["status"],
        "stem": a["stem"], "choices": choices, "explanation": explanation,
        "whyNot": a["wrongWhy"],
    }

# Per the owner's taxonomy: subject = Internal Medicine, topic = Rheumatology.
# (Each question's specific condition remains visible in its stem.)
for a in Q:
    a["subject"] = SUBJECT
    a["topic"] = TOPIC

here = os.path.dirname(os.path.abspath(__file__))
with open(os.path.join(here, "rheumatology-sample.admin.json"), "w") as f:
    json.dump(Q, f, ensure_ascii=False, indent=2)
with open(os.path.join(here, "rheumatology-sample.friendly.json"), "w") as f:
    json.dump([to_friendly(a) for a in Q], f, ensure_ascii=False, indent=2)

print(f"Built {len(Q)} questions.")
for a in Q:
    tables = sum(1 for b in a["explanationBlocks"] if b["type"] == "table")
    imgs = sum(1 for b in a["explanationBlocks"] if b["type"] == "image")
    print(f"  {a['id']:14s} correct={a['correct']} topic='{a['topic']}' tables={tables} figures={imgs}")
