# Media Activity Permit - service rules (fictional, for the demo)

These rules belong to a fictional "Demo Media Authority". They mirror the kind of rules a government licensing service applies. The app retrieves them (RAG) to explain each decision and to answer questions.

## R1 Required documents
An application for a Media Activity Permit must include all five documents: the application form, a trade licence, an office lease (tenancy contract), a manager appointment letter and a signed content policy declaration. If any document is missing, the application cannot be assessed and the applicant must be asked for the missing document.

## R2 Trade licence validity
The trade licence must be valid on the application date: its expiry date must be after the application date. An expired licence must be renewed before the permit can be issued.

## R3 Licensed activity
The licensed activities on the trade licence must include a media activity: media, publishing, advertising, content production or broadcasting. General trading alone does not qualify.

## R4 Company name consistency
The company name must be the same on the application form, the trade licence, the office lease (tenant), the manager appointment letter and the content policy declaration. Small differences in punctuation or legal suffix (LLC, FZ-LLC) are acceptable. A clearly different name must be corrected; a near match that could be the same company needs a human reviewer.

## R5 Licence number
The trade licence number entered on the application form must match the number printed on the trade licence.

## R6 Office lease period
The office lease must remain valid for at least 180 days after the application date.

## R7 Office location
The emirate of the leased office must match the emirate selected on the application form.

## R8 Appointed manager
The manager named on the application form must be the person named in the manager appointment letter.

## R9 Content policy declaration
The content policy declaration must be signed, and its signature date must fall within the 30 days before the application date.

## R10 Automatic approval and human review
An application is approved automatically only when every rule passes and the system's confidence in every value it relied on is at or above the auto-approve threshold (0.92 by default). Low-confidence readings, near-match names and anything the system cannot read are routed to a human reviewer, who sees the documents, the extracted values and the reason for the referral. Every decision, automatic or human, is written to the audit log.
