"""Document types the service expects, and the fields read from each."""

DOC_TYPES = {
    "application_form": {
        "title": "Application form",
        "keywords": ["application form", "media activity permit - application"],
        "fields": {
            "company_name": "Company name",
            "licence_number": "Trade licence number",
            "manager_name": "Appointed manager",
            "activity": "Requested activity",
            "emirate": "Emirate",
            "application_date": "Application date",
        },
    },
    "trade_licence": {
        "title": "Trade licence",
        "keywords": ["trade licence"],
        "fields": {
            "company_name": "Company name",
            "licence_number": "Licence number",
            "activities": "Licensed activities",
            "expiry_date": "Expiry date",
            "emirate": "Emirate",
        },
    },
    "office_lease": {
        "title": "Office lease",
        "keywords": ["tenancy contract", "office lease"],
        "fields": {
            "tenant_name": "Tenant",
            "emirate": "Emirate",
            "lease_end_date": "Lease end date",
        },
    },
    "manager_appointment": {
        "title": "Manager appointment letter",
        "keywords": ["manager appointment"],
        "fields": {
            "company_name": "Company name",
            "manager_name": "Appointed manager",
            "appointment_date": "Date",
        },
    },
    "content_declaration": {
        "title": "Content policy declaration",
        "keywords": ["content policy declaration"],
        "fields": {
            "company_name": "Company name",
            "signed_by": "Signed by",
            "signature_date": "Signature date",
            "signed": "Signature present",
        },
    },
}

DATE_FIELDS = {"application_date", "expiry_date", "lease_end_date", "appointment_date", "signature_date"}
CODE_FIELDS = {"licence_number"}
