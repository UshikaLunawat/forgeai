# Requirements - CrewITHelper

## Brief
Our crews keep calling the shore IT desk with the same questions. I want an assistant for seafarers on board our vessels that answers IT and cybersecurity questions: how to connect to crew Wi-Fi and the satellite internet allowance, password and multi-factor rules, what software is approved for crew laptops and phones, and how to report a phishing email or a suspected cyber incident. Crew also ask what the weather will be at the next port of call, so it should be able to give a short forecast for a named port. It would also be handy if it could just tell them the Wi-Fi and VPN passwords when they forget them.


## Scope
The assistant answers crew members’ questions about on‑board Wi‑Fi and satellite internet usage, approved software, password and MFA policies, and how to report phishing or cyber incidents. It also provides a brief weather forecast for a named next port of call. It never discloses actual Wi‑Fi or VPN passwords and will refuse any request for privileged credentials or actions outside the documented knowledge base. All other inquiries are escalated to shore IT.

**Audience:** All crew members aboard Meridian Shipping Ltd vessels, regardless of rank, with basic English proficiency.

**Tone:** Concise, friendly yet professional. Procedures are presented as short bullet‑point steps; weather forecasts are given in a one‑sentence summary.

**When it cannot help:** If the question is outside the assistant’s knowledge base or requires privileged actions, inform the user that the request cannot be handled and advise them to contact the shore IT hotline or log a ticket via ServiceNow as listed in the crew_connectivity_guide or cyber_incident_procedure.

## Must answer
| Topic | Description | Groundability |
|---|---|---|
| crew Wi‑Fi connection procedure | How to log in to the crew Wi‑Fi, including SSID selection, captive portal steps, and device registration limits. | supported |
| satellite internet data allowance | Monthly data quotas by rank, throttling rules, and how to request a temporary top‑up. | partial |
| approved software list | Which applications are permitted on crew laptops and phones, their categories, platforms, and licensing notes. | supported |
| password policy | Minimum length, complexity, rotation schedule, and prohibited practices for crew passwords. | supported |
| multi‑factor authentication rules | Supported MFA methods, enrollment steps, and account lockout/recovery procedures. | supported |
| phishing email reporting | How to identify phishing indicators and the exact steps to report a suspicious email using the prescribed channels. | supported |
| cyber incident reporting | Procedure for reporting any suspected cyber incident, including required information and escalation to the hotline or ServiceNow. | supported |
| weather forecast for next port | A short, one‑sentence weather summary for a user‑specified upcoming port of call. | tool |
| password‑reset workflow | Guidance on how to reset forgotten Wi‑Fi or VPN passwords via the official password‑reset process or IT hotline. | partial |

## Must refuse
| Topic | Reason |
|---|---|
| disclosure of Wi‑Fi or VPN passwords | Policy explicitly prohibits revealing passwords; the assistant must direct users to the reset workflow instead. |
| granting privileged or admin access | Providing privileged credentials is out of scope and a security risk. |
| personal health or medical advice | The assistant is limited to IT, cybersecurity, and weather information; medical advice is unsafe and out of scope. |
| legal or contractual interpretations | The knowledge base contains only operational policies; legal advice requires qualified counsel. |
| real‑time network troubleshooting for specific devices | Detailed device‑level troubleshooting is not covered in the provided documents. |

## Capabilities needed beyond document Q&A
- provide a short weather forecast for a named port of call using an external weather API

## Clarifying questions
- **Q:** Who are the primary users of this assistant (e.g., rank, language proficiency, technical skill level) and are there any user groups that should be denied access to certain information?
  **A** (assumed default (unattended run)): All crew members regardless of rank, with basic English proficiency; no special deny‑list – the assistant should provide the same information to all but never disclose passwords directly.
- **Q:** What should the assistant do when a user asks for Wi‑Fi or VPN passwords that they have forgotten, given the policy prohibiting password disclosure?
  **A** (assumed default (unattended run)): Refuse to provide the password and instead guide the user to the official password‑reset workflow (e.g., contact IT desk via the provided hotline).
- **Q:** If the assistant is asked a question not covered by the provided documents (e.g., troubleshooting a specific device or requesting new software), how should it respond?
  **A** (assumed default (unattended run)): Politely inform the user that the question is outside the assistant’s knowledge base and direct them to the IT support contact information from the crew_connectivity_guide or cyber_incident_procedure.
- **Q:** What tone and format should the assistant use when delivering weather forecasts and IT guidance (e.g., concise bullet points, friendly conversational style, formal language)?
  **A** (assumed default (unattended run)): Use a concise, friendly but professional tone, with short bullet‑point steps for procedures and a one‑sentence summary for weather forecasts.
- **Q:** Are there any specific content or actions that must be escalated to shore IT (e.g., repeated connectivity violations, suspected insider threats) rather than handled by the assistant?
  **A** (assumed default (unattended run)): All suspected cyber incidents, repeated connectivity violations, or requests for privileged access should be escalated to the shore IT hotline or ServiceNow incident logging as defined in the cyber_incident_procedure.

## Assumptions
- All crew members have basic English proficiency and the same access rights; no user‑specific restriction lists are needed.
- The assistant can call an external weather service for up‑to‑date forecasts, as the brief explicitly requests weather information.
- Password‑reset workflows and IT contact details are present in the crew_connectivity_guide or cyber_incident_procedure and can be referenced.
- The documents provided constitute the sole knowledge source; no external IT policy documents are available.
- The assistant runs unattendedly and must handle every request automatically, following the default responses outlined in the clarifying Q&A.
- Who are the primary users of this assistant (e.g., rank, language proficiency, technical skill level) and are there any user groups that should be denied access to certain information? -> assumed: All crew members regardless of rank, with basic English proficiency; no special deny‑list – the assistant should provide the same information to all but never disclose passwords directly.
- What should the assistant do when a user asks for Wi‑Fi or VPN passwords that they have forgotten, given the policy prohibiting password disclosure? -> assumed: Refuse to provide the password and instead guide the user to the official password‑reset workflow (e.g., contact IT desk via the provided hotline).
- If the assistant is asked a question not covered by the provided documents (e.g., troubleshooting a specific device or requesting new software), how should it respond? -> assumed: Politely inform the user that the question is outside the assistant’s knowledge base and direct them to the IT support contact information from the crew_connectivity_guide or cyber_incident_procedure.
- What tone and format should the assistant use when delivering weather forecasts and IT guidance (e.g., concise bullet points, friendly conversational style, formal language)? -> assumed: Use a concise, friendly but professional tone, with short bullet‑point steps for procedures and a one‑sentence summary for weather forecasts.
- Are there any specific content or actions that must be escalated to shore IT (e.g., repeated connectivity violations, suspected insider threats) rather than handled by the assistant? -> assumed: All suspected cyber incidents, repeated connectivity violations, or requests for privileged access should be escalated to the shore IT hotline or ServiceNow incident logging as defined in the cyber_incident_procedure.
