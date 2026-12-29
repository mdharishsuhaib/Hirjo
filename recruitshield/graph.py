"""Domain knowledge graph and multi-hop graph retrieval for recruitment fraud triage."""

from __future__ import annotations

import re
from functools import lru_cache
from typing import Iterable

import networkx as nx

SIGNAL_PATTERNS = {
    "urgency_pressure": re.compile(
        r"\b(?:urgent(?:ly)?|immediate\s+joining|within\s+\d+\s+hours?|today\s+only|limited\s+slots?|last\s+chance|expires?\s+today)\b",
        re.IGNORECASE,
    ),
    "task_scam_signal": re.compile(
        r"\b(?:part[- ]time|daily\s+(?:payout|income|earning)|like\s+videos|rate\s+(?:hotels|apps)|prepaid\s+task|recharge|telegram|whatsapp)\b",
        re.IGNORECASE,
    ),
    "overseas_offer": re.compile(
        r"\b(?:visa\s+(?:fee|processing|charges)|work\s+permit|overseas|abroad|dubai|uae|singapore|canada|uk\s+work|passport\s+copy)\b",
        re.IGNORECASE,
    ),
    "campus_internship_scam": re.compile(
        r"\b(?:internship|stipend|campus|fresher|training\s+kit|laptop\s+(?:deposit|fee)|certificate\s+fee)\b",
        re.IGNORECASE,
    ),
    "government_id_request": re.compile(
        r"\b(?:aadhaar|aadhar|pan\s+card|passport|kyc|passbook|bank\s+statement|cancelled\s+cheque)\b",
        re.IGNORECASE,
    ),
    "unrealistic_pay": re.compile(
        r"\b(?:earn\s+(?:rs\.?|inr|₹)?\s*\d[\d,]*\s*(?:daily|per\s+day)|guaranteed\s+(?:income|salary|job)|no\s+interview\s+(?:required|needed)|direct\s+selection)\b",
        re.IGNORECASE,
    ),
}

NODE_META = {
    # Signals
    "sig:fee_request": ("Fee / Deposit Request", "signal"),
    "sig:secret_request": ("OTP / PIN / Password Request", "signal"),
    "sig:off_platform_messaging_link": ("Telegram / WhatsApp Redirect", "signal"),
    "sig:free_webmail_contact": ("Free Webmail Recruiter", "signal"),
    "sig:url_shortener_link": ("Shortened URL", "signal"),
    "sig:upi_handle_present": ("UPI Handle Present", "signal"),
    "sig:urgency_pressure": ("Urgent Deadline Pressure", "signal"),
    "sig:task_scam_signal": ("Task-Based / Chat Job Pattern", "signal"),
    "sig:overseas_offer": ("Overseas Visa / Permit Claim", "signal"),
    "sig:campus_internship_scam": ("Internship / Training Kit Claim", "signal"),
    "sig:government_id_request": ("Early KYC / ID Document Ask", "signal"),
    "sig:unrealistic_pay": ("No-Interview / High Daily Pay", "signal"),
    "sig:statistical_flag": ("ML Classifier Flag", "signal"),
    "sig:privacy_redaction": ("Sensitive Identifiers Masked", "signal"),
    "sig:software_install": ("Interview Software Install Request", "signal"),
    "sig:money_mule": ("Personal-Account Money Movement", "signal"),
    "sig:personal_account_transfer": ("Payment to Personal Account", "signal"),
    "sig:equipment_check": ("Fake Equipment Reimbursement", "signal"),
    "sig:qr_payment": ("QR Payment or Confirmation", "signal"),
    "sig:qr_present": ("QR Code Confirmation Request", "signal"),
    "sig:passport_surrender": ("Passport Surrender Request", "signal"),
    "sig:credential_theft": ("Portal Password or OTP Ask", "signal"),
    "sig:task_unlock_deposit": ("Deposit to Unlock Tasks", "signal"),
    "sig:tanglish_fee": ("Mixed-Language Fee Demand", "signal"),
    "sig:off_platform_move": ("Off-Platform Interview Move", "signal"),
    "sig:lookalike_domain": ("Lookalike Recruitment Domain", "signal"),
    "sig:hidden_fee_language": ("Mandatory Certification Language", "signal"),
    "sig:identity_document_request": ("Identity Document Request", "signal"),
    "sig:biometric_request": ("Facial or Biometric Request", "signal"),
    "sig:assessment_scope": ("Oversized Assessment Scope", "signal"),
    "sig:task_earnings": ("Task or Rating Earnings Claim", "signal"),
    "sig:reshipping": ("Parcel Reshipping Duties", "signal"),
    "sig:government_branding": ("Government Recruitment Branding", "signal"),
    "sig:overseas_placement": ("Overseas Placement Claim", "signal"),
    "sig:unlisted_shortlist": ("Unlisted Shortlist Claim", "signal"),
    # Scam Typologies
    "typ:advance_fee": ("Advance-Fee Onboarding Scam", "typology"),
    "typ:credential_harvesting": ("OTP & Credential Takeover", "typology"),
    "typ:task_job_scam": ("Prepaid Task / Chat Job Scam", "typology"),
    "typ:domain_impersonation": ("Corporate Impersonation / Spoofing", "typology"),
    "typ:overseas_visa_scam": ("Fake Overseas Placement Scam", "typology"),
    "typ:campus_internship": ("Paid Internship Deposit Scam", "typology"),
    "typ:malware_interview": ("Malicious Interview Software", "typology"),
    "typ:money_mule": ("Money-Mule Job Recruitment", "typology"),
    "typ:identity_theft": ("Recruitment Identity Theft", "typology"),
    # Official Sources (doc_id without src: maps directly to advisories.json)
    "src:i4c_1930_golden_hour": ("I4C Helpline 1930", "source"),
    "src:i4c_ncrp_evidence_checklist": ("NCRP Evidence Guide", "source"),
    "src:npci_upi_pin_safety": ("NPCI UPI PIN Rules", "source"),
    "src:rbi_otp_credential_advisory": ("RBI OTP & KYC Advisory", "source"),
    "src:ncs_no_fee_recruitment": ("NCS No-Fee Policy", "source"),
    "src:mea_emigrate_overseas": ("MEA eMigrate Registry", "source"),
    "src:dot_chakshu_sancharsaathi": ("DoT Chakshu Portal", "source"),
    "src:aicte_internship_safety": ("AICTE Internship Safety", "source"),
    "src:certin_domain_impersonation": ("CERT-In Spoofing Guide", "source"),
    "src:i4c_task_job_scam": ("I4C Task Scam Alert", "source"),
    "src:mca_company_verification": ("MCA Corporate Check", "source"),
    "src:certin_identity_document_safety": ("CERT-In KYC Protection", "source"),
    "src:emscad_linguistic_patterns": ("EMSCAD Pattern Analysis", "source"),
    "src:dpdp_privacy_minimization": ("Local Data Minimization", "source"),
    # Actions & Reporting Authorities
    "act:halt_payment": ("Refuse Payment & PIN Entry", "action"),
    "act:verify_careers_portal": ("Verify on Official Careers Page", "action"),
    "act:preserve_evidence": ("Preserve Screenshots & UTR", "action"),
    "auth:ncrp_1930": ("Report: 1930 / cybercrime.gov.in", "authority"),
    "auth:chakshu_dot": ("Report: DoT Chakshu", "authority"),
    "auth:mea_emigrate": ("Verify: emigrate.gov.in", "authority"),
}

EDGES = [
    # Signal -> Typology
    ("sig:fee_request", "typ:advance_fee", "INDICATES"),
    ("sig:upi_handle_present", "typ:advance_fee", "PAYMENT_RAIL"),
    ("sig:urgency_pressure", "typ:advance_fee", "PRESSURE_TACTIC"),
    ("sig:campus_internship_scam", "typ:campus_internship", "INDICATES"),
    ("sig:fee_request", "typ:campus_internship", "MONETIZES"),
    ("sig:secret_request", "typ:credential_harvesting", "INDICATES"),
    ("sig:government_id_request", "typ:credential_harvesting", "EXPLOITS"),
    ("sig:upi_handle_present", "typ:credential_harvesting", "COERCED_WITH"),
    ("sig:off_platform_messaging_link", "typ:task_job_scam", "CHANNELS"),
    ("sig:task_scam_signal", "typ:task_job_scam", "INDICATES"),
    ("sig:unrealistic_pay", "typ:task_job_scam", "LURES_WITH"),
    ("sig:urgency_pressure", "typ:task_job_scam", "PRESSURE_TACTIC"),
    ("sig:free_webmail_contact", "typ:domain_impersonation", "INDICATES"),
    ("sig:url_shortener_link", "typ:domain_impersonation", "OBFUSCATES"),
    ("sig:statistical_flag", "typ:advance_fee", "CORROBORATES"),
    ("sig:statistical_flag", "typ:domain_impersonation", "CORROBORATES"),
    ("sig:overseas_offer", "typ:overseas_visa_scam", "INDICATES"),
    ("sig:fee_request", "typ:overseas_visa_scam", "MONETIZES"),
    ("sig:privacy_redaction", "src:dpdp_privacy_minimization", "APPLIES"),
    ("sig:software_install", "typ:malware_interview", "INDICATES"),
    ("sig:money_mule", "typ:money_mule", "INDICATES"),
    ("sig:personal_account_transfer", "typ:advance_fee", "PAYMENT_RAIL"),
    ("sig:equipment_check", "typ:advance_fee", "INDICATES"),
    ("sig:qr_payment", "typ:credential_harvesting", "INDICATES"),
    ("sig:qr_present", "typ:domain_impersonation", "OBFUSCATES"),
    ("sig:passport_surrender", "typ:overseas_visa_scam", "INDICATES"),
    ("sig:credential_theft", "typ:credential_harvesting", "INDICATES"),
    ("sig:task_unlock_deposit", "typ:task_job_scam", "MONETIZES"),
    ("sig:tanglish_fee", "typ:advance_fee", "INDICATES"),
    ("sig:off_platform_move", "typ:domain_impersonation", "CHANNELS"),
    ("sig:lookalike_domain", "typ:domain_impersonation", "INDICATES"),
    ("sig:hidden_fee_language", "typ:advance_fee", "INDICATES"),
    ("sig:identity_document_request", "typ:identity_theft", "INDICATES"),
    ("sig:biometric_request", "typ:identity_theft", "INDICATES"),
    ("sig:assessment_scope", "typ:campus_internship", "INDICATES"),
    ("sig:task_earnings", "typ:task_job_scam", "INDICATES"),
    ("sig:reshipping", "typ:money_mule", "INDICATES"),
    ("sig:government_branding", "typ:domain_impersonation", "INDICATES"),
    ("sig:overseas_placement", "typ:overseas_visa_scam", "INDICATES"),
    ("sig:unlisted_shortlist", "typ:domain_impersonation", "INDICATES"),
    # Typology -> Official Sources
    ("typ:advance_fee", "src:ncs_no_fee_recruitment", "CITES"),
    ("typ:advance_fee", "src:i4c_1930_golden_hour", "ESCALATES_TO"),
    ("typ:advance_fee", "src:npci_upi_pin_safety", "CITES"),
    ("typ:advance_fee", "src:i4c_ncrp_evidence_checklist", "CITES"),
    ("typ:credential_harvesting", "src:rbi_otp_credential_advisory", "CITES"),
    ("typ:credential_harvesting", "src:npci_upi_pin_safety", "CITES"),
    ("typ:credential_harvesting", "src:certin_identity_document_safety", "CITES"),
    ("typ:credential_harvesting", "src:dpdp_privacy_minimization", "CITES"),
    ("typ:task_job_scam", "src:i4c_task_job_scam", "CITES"),
    ("typ:task_job_scam", "src:dot_chakshu_sancharsaathi", "ESCALATES_TO"),
    ("typ:task_job_scam", "src:i4c_1930_golden_hour", "ESCALATES_TO"),
    ("typ:domain_impersonation", "src:certin_domain_impersonation", "CITES"),
    ("typ:domain_impersonation", "src:mca_company_verification", "CITES"),
    ("typ:domain_impersonation", "src:emscad_linguistic_patterns", "CITES"),
    ("typ:overseas_visa_scam", "src:mea_emigrate_overseas", "CITES"),
    ("typ:overseas_visa_scam", "src:i4c_ncrp_evidence_checklist", "CITES"),
    ("typ:campus_internship", "src:aicte_internship_safety", "CITES"),
    ("typ:campus_internship", "src:ncs_no_fee_recruitment", "CITES"),
    ("typ:malware_interview", "src:certin_domain_impersonation", "CITES"),
    ("typ:money_mule", "src:i4c_1930_golden_hour", "ESCALATES_TO"),
    ("typ:identity_theft", "src:certin_identity_document_safety", "CITES"),
    # Typology -> Actions & Reporting Authorities
    ("typ:advance_fee", "act:halt_payment", "MITIGATED_BY"),
    ("typ:advance_fee", "act:preserve_evidence", "MITIGATED_BY"),
    ("typ:advance_fee", "auth:ncrp_1930", "REPORTED_TO"),
    ("typ:credential_harvesting", "act:halt_payment", "MITIGATED_BY"),
    ("typ:credential_harvesting", "auth:ncrp_1930", "REPORTED_TO"),
    ("typ:task_job_scam", "act:halt_payment", "MITIGATED_BY"),
    ("typ:task_job_scam", "auth:chakshu_dot", "REPORTED_TO"),
    ("typ:task_job_scam", "auth:ncrp_1930", "REPORTED_TO"),
    ("typ:domain_impersonation", "act:verify_careers_portal", "MITIGATED_BY"),
    ("typ:domain_impersonation", "act:preserve_evidence", "MITIGATED_BY"),
    ("typ:overseas_visa_scam", "auth:mea_emigrate", "REPORTED_TO"),
    ("typ:overseas_visa_scam", "act:preserve_evidence", "MITIGATED_BY"),
    ("typ:campus_internship", "act:verify_careers_portal", "MITIGATED_BY"),
    ("typ:campus_internship", "auth:ncrp_1930", "REPORTED_TO"),
    ("typ:malware_interview", "act:verify_careers_portal", "MITIGATED_BY"),
    ("typ:money_mule", "act:halt_payment", "MITIGATED_BY"),
    ("typ:money_mule", "auth:ncrp_1930", "REPORTED_TO"),
    ("typ:identity_theft", "act:preserve_evidence", "MITIGATED_BY"),
    ("typ:identity_theft", "auth:ncrp_1930", "REPORTED_TO"),
]


@lru_cache(maxsize=1)
def build_knowledge_graph() -> nx.DiGraph:
    """Build the curated Hirjo recruitment-fraud knowledge graph."""
    graph = nx.DiGraph()
    for node_id, (label, kind) in NODE_META.items():
        graph.add_node(node_id, label=label, kind=kind)
    for src, dst, relation in EDGES:
        graph.add_edge(src, dst, relation=relation)
    return graph


def extract_signals(
    redacted_text: str,
    *,
    rule_codes: Iterable[str] = (),
    forensic_tags: Iterable[str] = (),
    ranking_flagged: bool = False,
    total_masked: int = 0,
) -> list[str]:
    """Extract normalized, non-PII risk and context signals from an inspected message."""
    signals = set(rule_codes) | set(forensic_tags)
    for name, pattern in SIGNAL_PATTERNS.items():
        if pattern.search(redacted_text):
            signals.add(name)
    if ranking_flagged:
        signals.add("statistical_flag")
    if total_masked > 0:
        signals.add("privacy_redaction")
    return sorted(signals)


def retrieve_graph_context(active_signals: Iterable[str], max_paths: int = 6) -> dict:
    """Run Personalized PageRank and multi-hop traversal on the knowledge graph."""
    graph = build_knowledge_graph()
    undirected = graph.to_undirected()

    signal_nodes = [f"sig:{sig}" for sig in active_signals if f"sig:{sig}" in graph and sig != "privacy_redaction"]
    if not signal_nodes:
        signal_nodes = ["sig:privacy_redaction"]

    personalization = {node: 0.0 for node in graph.nodes}
    weight = 1.0 / len(signal_nodes)
    for node in signal_nodes:
        personalization[node] = weight

    scores = nx.pagerank(undirected, alpha=0.82, personalization=personalization, max_iter=100)

    # Boost scores for RAG document alignment
    doc_boosts: dict[str, float] = {}
    max_doc_score = 0.0
    for node_id, score in scores.items():
        if node_id.startswith("src:"):
            doc_id = node_id.removeprefix("src:")
            doc_boosts[doc_id] = float(score)
            max_doc_score = max(max_doc_score, float(score))
    if max_doc_score > 0:
        doc_boosts = {k: round(v / max_doc_score, 4) for k, v in doc_boosts.items()}

    # Rank matched typologies reachable within 1-2 hops from active signals
    typologies = []
    for node_id in graph.nodes:
        if graph.nodes[node_id]["kind"] == "typology":
            direct_hits = [s for s in signal_nodes if graph.has_edge(s, node_id)]
            if direct_hits:
                typologies.append({
                    "id": node_id,
                    "label": graph.nodes[node_id]["label"],
                    "score": round(float(scores[node_id]), 4),
                    "matched_signals": [graph.nodes[s]["label"] for s in direct_hits],
                })
    typologies.sort(key=lambda item: (-item["score"], item["id"]))

    # Extract multi-hop reasoning paths: Signal -> Typology -> Action/Authority/Source
    reasoning_paths = []
    seen_paths = set()
    for sig_node in signal_nodes:
        for typ_node in graph.successors(sig_node):
            if graph.nodes[typ_node]["kind"] != "typology":
                continue
            rel1 = graph.edges[sig_node, typ_node]["relation"]
            for target in graph.successors(typ_node):
                rel2 = graph.edges[typ_node, target]["relation"]
                path_key = (sig_node, typ_node, target)
                if path_key in seen_paths:
                    continue
                seen_paths.add(path_key)
                reasoning_paths.append({
                    "score": round(float(scores[typ_node] + scores[target]), 4),
                    "nodes": [
                        {"id": sig_node, "label": graph.nodes[sig_node]["label"], "kind": "signal"},
                        {"id": typ_node, "label": graph.nodes[typ_node]["label"], "kind": "typology"},
                        {"id": target, "label": graph.nodes[target]["label"], "kind": graph.nodes[target]["kind"]},
                    ],
                    "relations": [rel1, rel2],
                    "summary": (
                        f"{graph.nodes[sig_node]['label']} --[{rel1}]--> "
                        f"{graph.nodes[typ_node]['label']} --[{rel2}]--> "
                        f"{graph.nodes[target]['label']}"
                    ),
                })
    reasoning_paths.sort(key=lambda p: (-p["score"], p["summary"]))
    reasoning_paths = reasoning_paths[:max_paths]

    # Build compact subgraph for interactive frontend visualization
    sub_nodes = set(signal_nodes)
    for typ in typologies[:3]:
        sub_nodes.add(typ["id"])
        for target in graph.successors(typ["id"]):
            if graph.nodes[target]["kind"] in ("action", "authority", "source"):
                sub_nodes.add(target)
    if len(sub_nodes) <= 2:
        # Ensure baseline verification subgraph is visible for legitimate/ambiguous checks
        sub_nodes.update([
            "typ:domain_impersonation",
            "src:mca_company_verification",
            "act:verify_careers_portal",
        ])
    # Cap visualization nodes to keep graph clean & legible
    ranked_sub_nodes = sorted(
        sub_nodes,
        key=lambda n: (0 if n in signal_nodes else 1, -scores.get(n, 0.0), n),
    )[:14]
    sub_set = set(ranked_sub_nodes)
    subgraph_nodes = [
        {
            "id": nid,
            "label": graph.nodes[nid]["label"],
            "kind": graph.nodes[nid]["kind"],
            "active": nid in signal_nodes,
            "score": round(float(scores.get(nid, 0.0)), 4),
        }
        for nid in ranked_sub_nodes
    ]
    subgraph_edges = [
        {
            "source": u,
            "target": v,
            "relation": data["relation"],
        }
        for u, v, data in graph.edges(data=True)
        if u in sub_set and v in sub_set
    ]

    return {
        "active_signals": [
            {"id": f"sig:{s}" if f"sig:{s}" in graph else s, "code": s, "label": graph.nodes.get(f"sig:{s}", {}).get("label", s)}
            for s in active_signals
        ],
        "matched_typologies": typologies[:4],
        "reasoning_paths": reasoning_paths,
        "doc_boosts": doc_boosts,
        "subgraph": {
            "nodes": subgraph_nodes,
            "edges": subgraph_edges,
            "total_graph_nodes": graph.number_of_nodes(),
            "total_graph_edges": graph.number_of_edges(),
        },
    }
