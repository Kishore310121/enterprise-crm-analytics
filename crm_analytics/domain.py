"""Business vocabulary shared by the generator, metrics and UI.

The company, people and numbers are fictional. "Helixa Cloud" is an invented
B2B SaaS vendor that sells field-service software to businesses across India.
"""
from __future__ import annotations

COMPANY_NAME = "Helixa Cloud"
CURRENCY_SYMBOL = "₹"

REGIONS = ["North", "South", "East", "West"]

CITIES_BY_REGION = {
    "North": ["Delhi", "Gurugram", "Noida", "Chandigarh", "Jaipur", "Lucknow"],
    "South": ["Bengaluru", "Chennai", "Hyderabad", "Kochi", "Coimbatore", "Mysuru"],
    "East": ["Kolkata", "Bhubaneswar", "Guwahati", "Patna", "Ranchi"],
    "West": ["Mumbai", "Pune", "Ahmedabad", "Surat", "Nagpur", "Indore"],
}

BUSINESS_UNITS = ["SMB", "Mid-Market", "Enterprise", "Partner Channel"]

INDUSTRIES = [
    "Manufacturing", "Logistics", "Retail", "Facilities Management", "Telecom",
    "Utilities", "Construction", "Healthcare Services", "Hospitality", "Education",
]

OPEN_STAGES = ["Prospecting", "Qualification", "Demo Scheduled", "Proposal", "Negotiation"]
WON_STAGE = "Closed Won"
LOST_STAGE = "Closed Lost"
CLOSED_STAGES = [WON_STAGE, LOST_STAGE]
ALL_STAGES = OPEN_STAGES + CLOSED_STAGES

STAGE_PROBABILITY = {
    "Prospecting": 10,
    "Qualification": 20,
    "Demo Scheduled": 40,
    "Proposal": 60,
    "Negotiation": 80,
    WON_STAGE: 100,
    LOST_STAGE: 0,
}

OPPORTUNITY_TYPES = ["New Business", "Upsell", "Renewal"]
LEAD_SOURCES = ["Inbound", "Outbound", "Referral", "Partner", "Event"]
LOSS_REASONS = ["Price", "Chose competitor", "No decision", "Timing", "Missing feature"]

ACTIVITY_TYPES = ["Call", "Email", "Meeting", "Demo", "Follow-up"]
ACTIVITY_COMPLETED = "Completed"
ACTIVITY_SCHEDULED = "Scheduled"
ACTIVITY_NO_SHOW = "No-show"
