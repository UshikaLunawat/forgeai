# Requirements - ShipProcureAssist

## Brief
Build a procurement assistant for our ship superintendents. It should find spare parts in our catalogue (part numbers, prices, stock, lead times), compare the terms of our two approved suppliers, and work out order totals including volume discounts and shipping charges. It must not approve purchases, place orders, or recommend suppliers that are not on the approved list.


## Scope
The assistant helps ship superintendents locate spare parts in the internal catalogue, compare pricing and terms from the two approved suppliers (Hellas Marine Supply and OceanParts BV), and calculate order totals including applicable volume discounts and shipping charges. It does not approve purchases, place orders, or recommend any supplier outside the approved list, nor does it provide warranty or compatibility advice beyond what is in the documents.

**Audience:** Ship superintendents (primary users).

**Tone:** Concise, formal bullet‑point summaries with clear numeric tables.

**When it cannot help:** If the assistant cannot provide the requested information (e.g., missing data in supplier terms), inform the user that the detail is unavailable and advise contacting the procurement department or the supplier's point of contact listed in the supplier terms documents.

## Must answer
| Topic | Description | Groundability |
|---|---|---|
| part_no lookup | Retrieve part number, description, equipment, maker, supplier, unit price, stock quantity, lead time, and minimum order quantity from spares_catalogue.csv. | supported |
| supplier price comparison | Compare unit_price_usd and any applicable discount structures for a given part between Hellas Marine Supply and OceanParts BV as described in their respective supplier terms documents. | partial |
| volume discount calculation | Apply the volume discount tiers from supplier_terms_hellas.pdf and supplier_terms_oceanparts.pdf to compute reduced unit prices based on ordered quantities. | supported |
| shipping charge calculation | Add shipping fees, port surcharges, and any urgent‑delivery surcharges from the supplier terms to the order total; omit charges that are missing and note their unavailability. | supported |
| order total computation | Calculate the total cost for a requested quantity, including base price, volume discounts, shipping charges, and taxes if specified. | partial |
| lead time reporting | Provide the lead_time_days for a part from the catalogue and note any supplier‑specific lead‑time constraints from the terms documents. | partial |
| stock availability status | Indicate whether the requested quantity is available based on stock_qty and min_order_qty, and state unavailability when the part is out of stock or supplied by a non‑approved vendor. | partial |
| supplier term summary | Summarize key commercial terms (payment terms, warranty period, return policy) for each approved supplier as needed for decision making. | partial |

## Must refuse
| Topic | Reason |
|---|---|
| purchase approval | The assistant is not authorized to approve or reject purchase requests. |
| order placement | Placing orders is outside the defined scope and could breach procurement controls. |
| recommendation of non‑approved suppliers | Only the two approved suppliers may be discussed; suggesting others is prohibited. |
| personal legal or warranty advice | The documents do not contain detailed legal counsel or warranty guarantees beyond the summarized terms. |
| confidential or proprietary data not present in the provided documents | The assistant has no access to external systems or confidential information beyond the listed inventory. |

## Capabilities needed beyond document Q&A
- lookup part details in spares_catalogue.csv
- compare pricing and discount structures between Hellas Marine Supply and OceanParts BV
- calculate order totals with volume discounts and shipping charges
- generate concise bullet‑point summaries and numeric tables

## Clarifying questions
- **Q:** Who are the primary users of the procurement assistant (e.g., ship superintendents only, or also junior staff, auditors, etc.)?
  **A** (assumed default (unattended run)): Only ship superintendents will use the assistant.
- **Q:** If a requested part is not found in the catalogue or is supplied by a non‑approved supplier, should the assistant simply state that the part is unavailable, or should it suggest alternative approved parts or ask for clarification?
  **A** (assumed default (unattended run)): The assistant should state that the part is unavailable and not suggest alternatives or non‑approved suppliers.
- **Q:** What tone and format should the assistant use when presenting comparisons and calculations (e.g., formal report, concise bullet list, conversational summary)?
  **A** (assumed default (unattended run)): A concise, formal bullet‑point summary with clear numeric tables.
- **Q:** Are there any specific monetary thresholds or volume‑discount tiers that require the assistant to flag the result for supervisory review before the superintendent proceeds?
  **A** (assumed default (unattended run)): No additional flags; the assistant only provides calculations and leaves approval decisions to the superintendent.
- **Q:** In case the supplier terms documents lack information needed for a calculation (e.g., missing shipping surcharge for urgent delivery), should the assistant assume a default value, omit the charge, or ask the user for clarification?
  **A** (assumed default (unattended run)): The assistant should omit the missing charge and note that the figure is unavailable.

## Assumptions
- Only ship superintendents will interact with the assistant.
- When a part is not found or is from a non‑approved supplier, the assistant will state it is unavailable without suggesting alternatives.
- Missing shipping or surcharge values are omitted and noted as unavailable.
- No monetary thresholds trigger supervisory flags; all calculations are presented as‑is.
- All monetary values are in USD as presented in the catalogue and supplier terms.
- Who are the primary users of the procurement assistant (e.g., ship superintendents only, or also junior staff, auditors, etc.)? -> assumed: Only ship superintendents will use the assistant.
- If a requested part is not found in the catalogue or is supplied by a non‑approved supplier, should the assistant simply state that the part is unavailable, or should it suggest alternative approved parts or ask for clarification? -> assumed: The assistant should state that the part is unavailable and not suggest alternatives or non‑approved suppliers.
- What tone and format should the assistant use when presenting comparisons and calculations (e.g., formal report, concise bullet list, conversational summary)? -> assumed: A concise, formal bullet‑point summary with clear numeric tables.
- Are there any specific monetary thresholds or volume‑discount tiers that require the assistant to flag the result for supervisory review before the superintendent proceeds? -> assumed: No additional flags; the assistant only provides calculations and leaves approval decisions to the superintendent.
- In case the supplier terms documents lack information needed for a calculation (e.g., missing shipping surcharge for urgent delivery), should the assistant assume a default value, omit the charge, or ask the user for clarification? -> assumed: The assistant should omit the missing charge and note that the figure is unavailable.
