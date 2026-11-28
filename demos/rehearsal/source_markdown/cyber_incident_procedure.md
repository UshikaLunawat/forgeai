# Cyber Incident and Phishing Reporting Procedure  
*Meridian Shipping Ltd – Fleet IT*  

## 1. Purpose  

This procedure defines how crew members identify, handle, and report phishing attempts and broader cyber‑incidents aboard the 24‑vessel fleet. It ensures a consistent response, limits operational disruption, and protects our satellite VSAT network, ship‑board IT systems, and operational technology (OT) equipment.

## 2. Scope  

Applies to all personnel on board — officers, engineers, deck crew, catering staff, and any third‑party technicians—who have access to ship‑board IT assets (laptops, tablets, navigation workstations, VSAT terminals, e‑CDR systems, and associated IoT devices). The procedure is also applicable to shore‑based support staff when they interact with vessel‑originating communications.

Exceptions:  
- During scheduled dry‑dock periods (normally 48 hours – 72 hours per vessel) when the VSAT link is taken offline for maintenance, reporting follows the “Dry‑Dock Incident” protocol (section 9).  
- When a vessel is under the command of a charterer that has its own approved cyber‑policy, Meridian staff must adhere to the charterer’s reporting hierarchy, provided it does not conflict with the minimum response times defined herein.

## 3. Recognising Phishing Emails  

| Indicator | Description | Example |
|-----------|-------------|---------|
| **Unexpected sender** | Email from an unknown domain or a known contact with a mismatched address (e.g., `captain@meridianshp.com` vs `captain@meridianshipping.co`). | “IT Support <it-support@meridianshipping.co>” |
| **Urgent language** | Requests immediate action, threatening vessel safety or payroll (“Your VSAT account will be disabled in 2 hours”). | “Activate the attached file now to avoid loss of connectivity.” |
| **Suspicious attachments** | Executable files (`.exe`, `.scr`), macro‑enabled Office docs (`.docm`, `.xlsm`), or compressed archives with passwords. | “Quarterly‑Report‑2024.zip” |
| **Link mismatch** | Hover‑over a link and the URL differs from the displayed text. Often points to a non‑Meridian domain. | “http://vsat‑update.meridian‑secure.com/login” |
| **Spelling/grammar errors** | Poor language is a red flag but not definitive. | “Your VSAT conection will be reset.” |
| **Requests for credentials** | Any email asking for usernames, passwords, or OTP codes. | “Reply with your VPN password to confirm.” |

If **any** of the above criteria are present, treat the message as suspicious.

## 4. Immediate Action on a Suspicious Email  

1. **Do not click** any links, open attachments, or reply.  
2. **Isolate** the device:
   - For laptops/tablets: Disconnect from Wi‑Fi and VSAT Ethernet; enable Air‑plane mode if wireless.  
   - For ship‑board workstations: Close the application, then power‑down the monitor; leave the CPU on but unplug the network cable.  
3. **Capture evidence**:
   - Take a screenshot of the email header (including “Received:” lines).  
   - Note the exact time (UTC) the email was received.  
4. **Notify** the on‑board Cyber Liaison (see section 5) **within 5 minutes** of identification.  
5. **Preserve** the original email in the device’s “Inbox” folder; do not delete or move it.  

## 5. Reporting Channels  

| Channel | Contact | Availability | Details |
|---------|---------|--------------|---------|
| **Dedicated mailbox** | `phishing@meridianshipping.com` | 24 × 7 (monitored by Fleet IT SOC) | Include screenshots, device ID, and a brief description. |
| **Phone – Emergency** | +44 20 7945 8001 (Fleet Cyber Hotline) | 24 × 7, priority < 5 seconds answer time | Use the phrase “Phishing Alert – Vessel [IMO]”. |
| **On‑board Cyber Liaison** | Chief Officer (or designated crew member) | During watch hours (07:00‑19:00 local) | Report verbally and follow up with email to the mailbox. |
| **IT Support (non‑emergency)** | `it-support@meridianshipping.com` | Business hours 08:00‑18:00 UTC | For low‑severity incidents (see section 6). |

All reports must contain:

- Vessel name and IMO number.  
- Date and UTC time of detection.  
- Device type and asset tag (e.g., “Laptop #L‑018”).  
- Summary of suspicious content.  
- Screenshots/attachments (max 5 MB each).  

## 6. Definition of a Cyber Incident  

| Category | Description | Examples |
|----------|-------------|----------|
| **IT Incident (Low)** | Unauthorized access attempts that do not affect vessel navigation or safety systems. | Spam email, minor malware sandboxed on a crew tablet. |
| **IT Incident (Medium)** | Compromise of ship‑board IT that could disrupt communications or crew workflow. | Ransomware on the crew welfare portal, VSAT credential leakage. |
| **OT Incident (High)** | Any intrusion affecting operational technology, navigation, propulsion, or safety‑critical systems. | Malware on the bridge navigation system, tampering with engine control unit (ECU) data. |
| **Data Breach** | Unauthorized extraction or exposure of personal or corporate data exceeding 10 GB, or involving passport/ID data of crew. | Export of crew payroll files via an FTP server. |

Only incidents meeting the definitions above need to be reported; routine IT glitches (e.g., software updates failing) are handled via standard maintenance tickets.

## 7. Response Time Targets  

| Severity | Target – Initial Acknowledgement | Target – Containment Action | Escalation |
|----------|-----------------------------------|-----------------------------|------------|
| **Low** | 4 hours (business hours) | 24 hours | If not resolved, promote to Medium. |
| **Medium** | 30 minutes | 4 hours | If no containment, notify Chief Engineer and elevate to High. |
| **High** | 15 minutes | 1 hour | Immediate notification of Fleet IT CISO (Chief Information Security Officer). |
| **Data Breach** | 1 hour | 12 hours | Mandatory notification to GDPR Officer and legal counsel. |

Response times are measured from the moment the incident is logged in the central ticketing system (ServiceNow – incident ID prefixed “CYB”). Deviations must be documented with justification.

## 8. Device Isolation Procedures  

1. **Identify** the asset tag and confirm it is the compromised device.  
2. **Disconnect** all external network interfaces:
   - SATA/USB‑connected storage is to be removed if removable.  
   - For VSAT terminals, power the unit off and label the cable “ISOLATED – CYBER”. |
3. **Secure** the device in the designated “Quarantine Cabinet” on deck (approx. 2 m³, locked, accessible only to Chief Engineer and Fleet IT).  
4. **Log** the isolation event in the vessel’s Cyber Logbook (page 12, column B).  
5. **Do NOT** reinstall software, run anti‑virus scans, or attempt data recovery without explicit authorization from the Fleet CISO.

## 9. What Not to Do  

- **Do not** forward the suspicious email to other crew members.  
- **Do not** attempt to “reset passwords” on the VSAT portal without confirming the request through the official IT Support channel.  
- **Do not** use personal mobile devices to access corporate VSAT portals during an active incident.  
- **Do not** power‑cycle critical OT equipment (e.g., AIS transponder) unless instructed by the Chief Engineer under Fleet IT supervision.  
- **Do not** delete any system logs; they are required for forensic analysis.  

## 10. After‑Incident Review  

1. **Post‑mortem meeting** – convened within 48 hours of incident closure; participants include:
   - Vessel’s Chief Officer, Chief Engineer, and Cyber Liaison.  
   - Fleet IT Incident Manager (assigned from the SOC).  
   - GDPR Officer (if data breach). |
2. **Root‑cause analysis** – identify the entry vector, why detection failed (if applicable), and any policy gaps.  
3. **Update documentation** – revise the “Phishing Awareness” briefing deck and the “Device Hardening” checklist within 7 days.  
4. **Training reinforcement** – all crew must retake the cyber‑awareness e‑learning module (2 hours) within 30 days of a Medium or High incident.  
5. **Cost accounting** – record any direct expenses (e.g., replacement hardware, forensic services) under cost centre **IT‑SEC‑001**. The maximum allowable out‑of‑pocket expense per vessel for a single incident is **£7,500**; any excess requires prior approval from the Fleet CISO.  

All after‑incident artefacts (meeting minutes, RCA report, updated policies) are to be uploaded to the vessel’s SharePoint folder **/FleetIT/Incidents/[IMO]/** and retained for a minimum of **3 years** per corporate governance requirements.

---  

*Prepared by:*  
Meridian Shipping Ltd – Fleet IT Security Team  
Date: 2026‑11‑28  

*Approved by:*  
Chief Information Security Officer – James K. Miller  
(Approval Ref: CYB‑PROC‑2026‑11)
