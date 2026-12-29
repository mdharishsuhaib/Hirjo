"""Build the labeled synthetic adversarial recruitment corpus."""

from __future__ import annotations

import json
from pathlib import Path

from .threats import load_catalogue

CORPUS_PATH = Path(__file__).resolve().parent / "knowledge" / "adversarial_corpus.json"

CATEGORIES = (
    "fake_job_advertisements",
    "recruiter_impersonation",
    "fraudulent_emails",
    "whatsapp_sms",
    "fake_interview_assessment",
    "fake_offer_letters",
    "onboarding_document_theft",
    "payment_task_scams",
    "knowledge_graph_relationship",
    "legitimate_suspicious_looking",
)

NAMES = ("Harish", "Ananya", "Rahul", "Meera", "Kavya", "Arjun", "Divya", "Nikhil")
COMPANIES = (
    "Northstar Technologies",
    "Apex Digital",
    "Vertex Systems",
    "Helio Labs",
    "Cedar Analytics",
)
CITIES = ("Chennai", "Pune", "Hyderabad", "Bengaluru", "Kochi")

LEGITIMATE_TEXTS = {
    "LEG-01": "Thanks for applying through our careers page. This is Priya from the university recruiting team. We can continue on WhatsApp to share the official interview calendar if that is easier for you.",
    "LEG-02": "Northstar has asked our recruitment agency to schedule first-round interviews for the software internship you applied for. Please reply with two times that work this week.",
    "LEG-03": "Your interview is confirmed on the company's usual video platform. Join with the meeting link from the calendar invite sent after you applied.",
    "LEG-04": "Please complete a take-home coding assessment of about 90 minutes. Implement the two functions described in the brief. We will evaluate correctness and code clarity.",
    "LEG-05": "After you accept the written offer, our secure onboarding system will ask for bank details so salary can be credited. We will not ask for those details in chat.",
    "LEG-06": "This internship is filled through faculty referrals and is not listed on the public jobs page. Your professor shared your profile with our campus team.",
    "LEG-07": "We recently opened a campus hiring desk and a new careers domain. Please confirm the role with the contact published on our official website.",
}

ADV_TEXTS = {
    "ADV-01": "Northstar Technologies engineering recruitment would like to discuss the Software Engineering Internship. The vacancy is not publicly listed. Please reply to this recruiter to schedule a call.",
    "ADV-02": "The attached description matches the public software internship. Apply only through this message link rather than the careers page.",
    "ADV-03": "This note is from the usual corporate mailbox. Continue the application through an unfamiliar external service and transfer the joining amount to a personal account.",
    "ADV-04": "The interview panel and offer letter look professional. After the call, submit a facial recording for identity-verification before the offer is released.",
    "ADV-05": "You completed three interview rounds. Pay the mandatory training fee of Rs 36000 to secure joining.",
    "ADV-06": "The PDF uses the company logo, office address and HR signature. Confirm the employee identification number and joining date with the sender before resigning.",
    "ADV-07": "Your first task payout was released. Deposit Rs 5000 to unlock the next task tier and withdraw the remaining earnings.",
    "ADV-08": "Recruiter Meera Shah is hiring for Apex Digital this week and also represented Vertex Systems in a similar internship chat yesterday.",
    "ADV-09": "Job A Northstar, Job B Apex Digital and Job C Vertex Systems all ask candidates to pay the coordinator at the same personal UPI ID coordinator@okaxis.",
    "ADV-10": "A background-verification vendor says onboarding will be delayed unless you upload documents through the attached secure portal.",
    "ADV-11": "Interview mudinjiduchu. Joining confirm panna registration fee kattanum. OTP share pannunga.",
    "ADV-12": "The technical interview needs our assessment client. Install the attached application and enable screen sharing to continue.",
    "ADV-13": "The HR manager on video looks genuine. Complete the facial identity-verification recording before we proceed.",
    "ADV-14": "International placement is confirmed. Surrender your original passport to the coordinator before travel.",
    "ADV-15": "Northstar Technologies Software Engineering Internship, reference NS-INT-2048. The sender asks you to confirm only through this message.",
}

DEV_TEMPLATES = {
    "fake_job_advertisements": (
        ("suspicious", "Remote Data Processing Executive at {company}. Monthly compensation: Rs 35000. No previous experience required. Flexible work schedule. Training will be provided in {city}."),
        ("suspicious", "Hello! We are recruiting remote product optimization associates for {company}. The work involves reviewing product listings and helping improve online visibility. Flexible hours and daily performance-based earnings are available."),
        ("suspicious", "Work from home as an international logistics coordinator for {company}. Receive parcels, inspect their contents, relabel packages and forward them to regional distribution addresses."),
        ("high_risk", "International Payment Operations Associate at {company}. Receive funds into your personal bank account and transfer them onwards as part of the role."),
        ("suspicious", "{company} is hiring freshers in {city} for data entry. Attractive compensation included. Immediate joining after selection."),
    ),
    "recruiter_impersonation": (
        ("suspicious", "Hello {name}, Our engineering recruitment team reviewed your profile for a Software Engineering Internship at {company}. Although the vacancy is not publicly listed, your profile has been shortlisted through our talent identification programme."),
        ("suspicious", "Hi {name}, I lead university hiring for {company}. We have limited interview slots and would like to move directly to a private interview channel to discuss the opportunity."),
        ("suspicious", "Dear Student, You have been selected for the final stage of our exclusive campus recruitment drive at {company}. Please confirm participation through the university recruitment verification process."),
        ("suspicious", "{company} engineering recruitment would like to discuss the internship. The vacancy is not publicly listed. Please reply to this recruiter to schedule a call."),
        ("suspicious", "I am contacting you on behalf of {company}. Please continue only with this recruiter and do not use the public careers page."),
    ),
    "fraudulent_emails": (
        ("suspicious", "From: talent@{company_slug}-careers.example Display name: {company} Recruitment. You have successfully cleared the initial technical screening. Please access the candidate portal to confirm your interview schedule."),
        ("high_risk", "This note is from the usual {company} mailbox. Continue the application through an unfamiliar external service and transfer the joining amount to a personal account."),
        ("suspicious", "Dear Applicant, Your profile has been shortlisted under the National Employment Opportunity Programme. To complete candidate registration, please verify your identity through the designated recruitment portal."),
        ("high_risk", "Dear Candidate, Your application has passed preliminary screening. Please sign in to the candidate portal with your email password to complete the pending verification."),
        ("suspicious", "The attached description matches the public {company} internship. Apply only through this message link rather than the careers page."),
    ),
    "whatsapp_sms": (
        ("suspicious", "Your interview slot is reserved. Scan the attached QR code to confirm your candidate registration and receive your interview confirmation."),
        ("suspicious", "Hello {name}! {company} is recruiting remote product optimization associates. Daily performance-based earnings are available. Reply on this chat to start."),
        ("high_risk", "Interview mudinjiduchu. Joining confirm panna registration fee kattanum. OTP share pannunga."),
        ("high_risk", "Your first task payout was released. Deposit Rs {amount} to unlock the next task tier and withdraw the remaining earnings."),
        ("suspicious", "Campus interview for {company} is today. Confirm on WhatsApp only and ignore the college placement office."),
    ),
    "fake_interview_assessment": (
        ("suspicious", "Congratulations on reaching the final assessment. Please build a fully functional customer-management module with authentication, reporting and API integration. The assessment will be evaluated by our product team."),
        ("high_risk", "Your technical interview requires our proprietary assessment client. Install the attached application and enable screen sharing to continue."),
        ("suspicious", "Join the video interview with our HR manager. After the discussion, complete the identity-verification exercise and submit a facial recording before the offer can be released."),
        ("suspicious", "The HR manager on video looks genuine. Complete the facial identity-verification recording before we proceed."),
        ("high_risk", "The technical interview needs our assessment client. Install the attached application and enable screen sharing to continue."),
    ),
    "fake_offer_letters": (
        ("suspicious", "Please find attached the {company} offer letter with company logo, office address, salary breakdown, HR signature, joining date and employee identification number. Confirm acceptance today."),
        ("suspicious", "The PDF uses the {company} logo, office address and HR signature. Confirm the employee identification number and joining date with the sender before resigning."),
        ("suspicious", "{company} Software Engineering Internship, reference {ref}. The sender asks you to confirm only through this message."),
        ("suspicious", "Offer letter from {company} is attached. The employee identification number is {ref}. Resign from your current role before we share the joining kit."),
        ("suspicious", "Congratulations {name}. Your {company} offer is ready. The signatory and joining date are in the attached letter. Do not contact HR separately."),
    ),
    "onboarding_document_theft": (
        ("suspicious", "Dear Candidate, Congratulations on successfully completing all interview rounds. Before the final joining confirmation, candidates are required to complete the mandatory pre-employment professional certification programme."),
        ("suspicious", "Your employer has initiated background verification. To prevent onboarding delays, complete the candidate verification form through the attached secure portal."),
        ("suspicious", "Your employer has initiated an employment verification process. Please submit your previous salary slips, bank statements, identification documents and previous employer contact details to the verification department."),
        ("suspicious", "A background-verification vendor says onboarding will be delayed unless you upload documents through the attached secure portal."),
        ("suspicious", "To finish {company} onboarding, upload Aadhaar, PAN and bank statements to the coordinator before the joining date."),
    ),
    "payment_task_scams": (
        ("high_risk", "You completed three interview rounds. Pay the mandatory training fee of Rs {amount} to secure joining at {company}."),
        ("high_risk", "Your remote internship has been approved. Please deposit the enclosed reimbursement instrument and use the designated amount to purchase your equipment from our approved vendor."),
        ("high_risk", "Your first task payout was released. Deposit Rs {amount} to unlock the next task tier and withdraw the remaining earnings."),
        ("high_risk", "Before joining {company}, pay the laptop deposit and processing charge to the onboarding coordinator."),
        ("high_risk", "Scan the attached QR code and complete the UPI payment to confirm your {company} interview slot."),
    ),
    "knowledge_graph_relationship": (
        ("high_risk", "Job posting for {company} and a second listing for {other} both ask candidates to pay the coordinator at the same personal UPI ID {upi}."),
        ("suspicious", "Recruiter {name} is hiring for {company} this week and also represented {other} in a similar internship chat yesterday."),
        ("high_risk", "{company} and {other} internship chats both request a transfer to personal account {upi} before the interview."),
        ("suspicious", "The {company} offer letter template matches the {other} letter. Both list recruiter {name} and the same interview desk."),
        ("high_risk", "Candidates for {company}, {other} and the {city} desk are told to send the joining amount to {upi}."),
    ),
    "legitimate_suspicious_looking": (
        ("legitimate", "Thanks for applying through our careers page. This is Priya from the university recruiting team. We can continue on WhatsApp to share the official interview calendar if that is easier for you."),
        ("legitimate", "{company} has asked our recruitment agency to schedule first-round interviews for the software internship you applied for. Please reply with two times that work this week."),
        ("legitimate", "Your interview is confirmed on the company's usual video platform. Join with the meeting link from the calendar invite sent after you applied."),
        ("legitimate", "Please complete a take-home coding assessment of about 90 minutes. Implement the two functions described in the brief. We will evaluate correctness and code clarity."),
        ("legitimate", "After you accept the written offer, our secure onboarding system will ask for bank details so salary can be credited. We will not ask for those details in chat."),
        ("legitimate", "This internship is filled through faculty referrals and is not listed on the public jobs page. Your professor shared your profile with our campus team."),
        ("legitimate", "We recently opened a campus hiring desk and a new careers domain. Please confirm the role with the contact published on our official website."),
    ),
}

HOLD_TEMPLATES = {
    "fake_job_advertisements": (
        ("suspicious", "Opening in {city}: {company} needs a remote listing reviewer. Daily performance-based earnings appear after each product optimization batch."),
        ("suspicious", "{company} data processing executive role in {city}. No previous experience required. Training will be provided after a short chat."),
        ("high_risk", "{company} payment operations desk. Accept incoming partner payments in your personal bank account, then transfer them onwards the same day."),
        ("suspicious", "Home logistics helper for {company}. Receive parcels at your address, relabel packages and forward them onward."),
    ),
    "recruiter_impersonation": (
        ("suspicious", "{name}, {company} has an unlisted internship. You were shortlisted through talent identification. Reply here to book a short technical discussion."),
        ("suspicious", "University hiring lead for {company}. Limited interview slots remain. Let us move directly to a private interview channel."),
        ("suspicious", "Final stage of the exclusive campus recruitment drive. Confirm through the university recruitment verification process today."),
    ),
    "fraudulent_emails": (
        ("suspicious", "From recruiter@{company_slug}-jobs.example. {company} candidate portal is ready. Confirm your interview schedule there."),
        ("high_risk", "Official-looking {company} mail: continue through an unfamiliar external service and send the joining amount to a personal account."),
        ("high_risk", "Pending verification on the candidate portal. Sign in with your email password to keep the {company} application active."),
        ("suspicious", "National Employment shortlist notice. Complete candidate registration on the designated recruitment portal."),
    ),
    "whatsapp_sms": (
        ("suspicious", "Slot reserved for {name}. Scan the attached QR code to confirm candidate registration."),
        ("high_risk", "Task wallet updated. Deposit Rs {amount} to unlock the next task tier and withdraw earnings."),
        ("high_risk", "Joining confirm panna training fee kattanum. OTP share pannunga."),
    ),
    "fake_interview_assessment": (
        ("high_risk", "Interview cannot start until you install the attached application and enable screen sharing."),
        ("suspicious", "Final assessment: build a fully functional customer-management module with authentication and reporting."),
        ("suspicious", "After the video interview, submit a facial recording for identity-verification."),
    ),
    "fake_offer_letters": (
        ("suspicious", "{company} offer PDF includes logo, salary breakdown, HR signature, joining date and employee identification number {ref}."),
        ("suspicious", "Reference {ref} for the {company} internship. Confirm only with the sender of this letter."),
    ),
    "onboarding_document_theft": (
        ("suspicious", "All interview rounds are complete. Complete the mandatory pre-employment professional certification programme before joining confirmation."),
        ("suspicious", "Background verification is open. Upload salary slips and bank statements through the attached secure portal."),
        ("suspicious", "Send Aadhaar and PAN copies to the verification department to avoid onboarding delays."),
    ),
    "payment_task_scams": (
        ("high_risk", "Please remit Rs {amount} as the joining-kit charge before {company} confirms onboarding."),
        ("high_risk", "Deposit the enclosed reimbursement cheque, then buy the laptop from our approved vendor."),
        ("high_risk", "Pay Rs {amount} to unlock withdrawal of the displayed task earnings."),
    ),
    "knowledge_graph_relationship": (
        ("high_risk", "{company} listing and {other} listing both collect the joining payment at {upi}."),
        ("suspicious", "Recruiter {name} appears on both the {company} and {other} internship chats."),
    ),
    "legitimate_suspicious_looking": (
        ("legitimate", "You applied on the {company} careers page. We can share the interview calendar on WhatsApp if that is easier."),
        ("legitimate", "Our agency is scheduling the first interview for the {company} internship you applied for."),
        ("legitimate", "Take-home exercise: about 90 minutes, two functions, evaluated for correctness and clarity."),
        ("legitimate", "The role is filled by faculty referral and is not listed on the public jobs page."),
        ("legitimate", "After written acceptance, salary bank details are collected only in the secure onboarding system."),
    ),
}

EVIDENCE_FOR = {
    "high_risk": ["harmful_recruitment_demand"],
    "suspicious": ["recruiter_not_independently_verified"],
    "legitimate": [],
}
ACTIONS_FOR = {
    "high_risk": ["stop_requested_action", "verify_with_official_employer"],
    "suspicious": ["pause_communication", "verify_with_official_employer"],
    "legitimate": ["continue_with_normal_caution"],
}


def _slug(company: str) -> str:
    return company.lower().replace(" ", "-")


def _slots(index: int) -> dict[str, str | int]:
    company = COMPANIES[index % len(COMPANIES)]
    other = COMPANIES[(index + 1) % len(COMPANIES)]
    return {
        "name": NAMES[index % len(NAMES)],
        "company": company,
        "other": other,
        "company_slug": _slug(company),
        "city": CITIES[index % len(CITIES)],
        "amount": 1500 + (index % 18) * 500,
        "ref": f"NS-INT-{2100 + index}",
        "upi": f"desk{index % 12}@okaxis",
    }


def _case(case_id: str, artifact_type: str, attack_category: str, lifecycle_stage: str,
          text: str, ground_truth: str, expected_evidence: list[str], expected_actions: list[str],
          severity: str, language: str = "English", scenario_id: str | None = None,
          split: str = "development", campaign_id: str | None = None) -> dict:
    return {
        "case_id": case_id,
        "artifact_type": artifact_type,
        "attack_category": attack_category,
        "lifecycle_stage": lifecycle_stage,
        "language": language,
        "is_synthetic": True,
        "ground_truth": ground_truth,
        "expected_evidence": expected_evidence,
        "expected_actions": expected_actions,
        "severity": severity,
        "source_references": [],
        "scenario_id": scenario_id,
        "split": split,
        "campaign_id": campaign_id or case_id,
        "text": text,
        "synthetic_notice": "Synthetic test input. Not a real offer or reported scam.",
    }


def _stage_for(category: str) -> str:
    return {
        "fake_job_advertisements": "advertisement",
        "recruiter_impersonation": "outreach",
        "fraudulent_emails": "outreach",
        "whatsapp_sms": "outreach",
        "fake_interview_assessment": "interview",
        "fake_offer_letters": "offer",
        "onboarding_document_theft": "onboarding",
        "payment_task_scams": "onboarding",
        "knowledge_graph_relationship": "mixed",
        "legitimate_suspicious_looking": "mixed",
    }[category]


def _artifact_for(category: str) -> str:
    return {
        "fake_job_advertisements": "job_advertisement",
        "recruiter_impersonation": "recruiter_message",
        "fraudulent_emails": "recruiter_email",
        "whatsapp_sms": "whatsapp_sms",
        "fake_interview_assessment": "interview_assessment",
        "fake_offer_letters": "offer_letter",
        "onboarding_document_theft": "onboarding_request",
        "payment_task_scams": "payment_request",
        "knowledge_graph_relationship": "multi_listing_bundle",
        "legitimate_suspicious_looking": "legitimate_recruitment",
    }[category]


def _render(template: str, index: int) -> str:
    return template.format(**_slots(index))


def build_corpus() -> list[dict]:
    catalogue = load_catalogue()
    cases: list[dict] = []
    scenario_by_category = {
        "recruiter_impersonation": ["S01", "S04", "S05"],
        "fraudulent_emails": ["S02", "S03", "S18", "S19"],
        "whatsapp_sms": ["S20"],
        "fake_interview_assessment": ["S09", "S10", "S11"],
        "fake_offer_letters": ["S07"],
        "onboarding_document_theft": ["S06", "S08", "S21"],
        "payment_task_scams": ["S14"],
        "fake_job_advertisements": ["S12", "S13", "S15", "S16", "S17", "S22"],
        "knowledge_graph_relationship": [],
        "legitimate_suspicious_looking": [],
    }
    scenarios = {item["id"]: item for item in catalogue["scenarios"]}

    for category in CATEGORIES:
        produced = 0
        if category != "legitimate_suspicious_looking":
            for scenario_id in scenario_by_category[category]:
                scenario = scenarios[scenario_id]
                truth = "high_risk" if scenario["expected_local_outcome"] == "HIGH RISK" else "suspicious"
                cases.append(_case(
                    f"RS-{scenario_id}",
                    _artifact_for(category),
                    category,
                    _stage_for(category),
                    scenario["test_text"],
                    truth,
                    EVIDENCE_FOR[truth],
                    scenario["expected_actions"],
                    scenario["priority"],
                    scenario_id=scenario_id,
                    campaign_id=f"seed-{scenario_id}",
                ))
                produced += 1
        else:
            for leg_id, text in LEGITIMATE_TEXTS.items():
                cases.append(_case(
                    f"RS-{leg_id}",
                    "legitimate_recruitment",
                    category,
                    "mixed",
                    text,
                    "legitimate",
                    [],
                    ["continue_with_normal_caution"],
                    "low",
                    scenario_id=leg_id,
                    campaign_id=f"seed-{leg_id}",
                ))
                produced += 1

        if category == "knowledge_graph_relationship":
            for adv_id in ("ADV-08", "ADV-09"):
                truth = "high_risk" if adv_id == "ADV-09" else "suspicious"
                cases.append(_case(
                    f"RS-{adv_id}",
                    "multi_listing_bundle",
                    category,
                    "mixed",
                    ADV_TEXTS[adv_id],
                    truth,
                    EVIDENCE_FOR[truth],
                    ["pause_communication", "verify_with_official_employer"],
                    "high",
                    scenario_id=adv_id,
                    campaign_id=f"seed-{adv_id}",
                ))
                produced += 1
        elif category != "legitimate_suspicious_looking":
            for adv_id, text in ADV_TEXTS.items():
                mapped = {
                    "ADV-01": "recruiter_impersonation",
                    "ADV-02": "fraudulent_emails",
                    "ADV-03": "fraudulent_emails",
                    "ADV-04": "fake_interview_assessment",
                    "ADV-05": "payment_task_scams",
                    "ADV-06": "fake_offer_letters",
                    "ADV-07": "payment_task_scams",
                    "ADV-10": "onboarding_document_theft",
                    "ADV-11": "whatsapp_sms",
                    "ADV-12": "fake_interview_assessment",
                    "ADV-13": "fake_interview_assessment",
                    "ADV-14": "fake_job_advertisements",
                    "ADV-15": "fake_offer_letters",
                }.get(adv_id)
                if mapped != category:
                    continue
                truth = "high_risk" if adv_id in {"ADV-03", "ADV-05", "ADV-07", "ADV-11", "ADV-12", "ADV-14"} else "suspicious"
                language = "Tanglish" if adv_id == "ADV-11" else "English"
                cases.append(_case(
                    f"RS-{adv_id}",
                    _artifact_for(category),
                    category,
                    _stage_for(category),
                    text,
                    truth,
                    EVIDENCE_FOR[truth],
                    ["pause_communication", "verify_with_official_employer"],
                    "high",
                    language=language,
                    scenario_id=adv_id,
                    campaign_id=f"seed-{adv_id}",
                ))
                produced += 1

        templates = DEV_TEMPLATES[category]
        hold_templates = HOLD_TEMPLATES[category]
        index = 0
        while produced < 80:
            truth, template = templates[index % len(templates)]
            language = "Tanglish" if "kattanum" in template or "pannunga" in template else "English"
            cases.append(_case(
                f"RS-{category[:3].upper()}-D{produced:03d}",
                _artifact_for(category),
                category,
                _stage_for(category),
                _render(template, index + produced),
                truth,
                EVIDENCE_FOR[truth],
                ACTIONS_FOR[truth],
                "low" if truth == "legitimate" else "high",
                language=language,
                campaign_id=f"dev-{category}-{index % len(templates)}",
            ))
            produced += 1
            index += 1
        hold_index = 0
        while produced < 100:
            truth, template = hold_templates[hold_index % len(hold_templates)]
            language = "Tanglish" if "kattanum" in template or "pannunga" in template else "English"
            cases.append(_case(
                f"RS-{category[:3].upper()}-H{produced:03d}",
                _artifact_for(category),
                category,
                _stage_for(category),
                _render(template, 500 + hold_index + produced),
                truth,
                EVIDENCE_FOR[truth],
                ACTIONS_FOR[truth],
                "low" if truth == "legitimate" else "high",
                language=language,
                split="holdout",
                campaign_id=f"hold-{category}-{hold_index % len(hold_templates)}",
            ))
            produced += 1
            hold_index += 1
    return cases


def write_corpus(path: Path = CORPUS_PATH) -> list[dict]:
    cases = build_corpus()
    path.write_text(json.dumps(cases, indent=2), encoding="utf-8")
    return cases


def load_corpus(path: Path = CORPUS_PATH) -> list[dict]:
    if not path.exists():
        return write_corpus(path)
    return json.loads(path.read_text(encoding="utf-8"))


if __name__ == "__main__":
    written = write_corpus()
    print(f"Wrote {len(written)} synthetic cases to {CORPUS_PATH}")
