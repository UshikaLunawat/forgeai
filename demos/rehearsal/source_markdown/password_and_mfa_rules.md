# Password and Multi‑Factor Authentication Rules  

*Meridian Shipping Ltd – Fleet IT*  
*Effective: 1 December 2026 – Review: 1 December 2027*  

---  

## 1. Scope and Authority  

1.1 **Applicability** – This policy applies to all crew members, shore‑based staff, contractors, and third‑party vendors who access any Meridian Shipping Ltd (MSL) information system on the fleet, including but not limited to:  

* Vessel bridge consoles (navigation, AIS, ECDIS)  
* Engine‑room control panels (monitoring, control, and reporting systems)  
* Personal laptops, tablets, and smartphones used on board  
* Shore‑based network, corporate VPN, and the VSAT satellite gateway  

1.2 **Responsibility** – The Fleet IT Manager, **Simon Patel** (s.patel@meridianship.com), is the policy owner. All exceptions must be approved in writing by the Fleet IT Manager and the Chief Operating Officer, **Laura Chen** (l.chen@meridianship.com).  

1.3 **Enforcement** – Non‑compliance may result in disciplinary action up to and including termination of employment or contract, and may trigger removal of VSAT access privileges.  

---  

## 2. Minimum Password Length and Complexity  

2.1 **Length** – All passwords must be **minimum 12 characters**.  

2.2 **Character Classes** – Passwords must contain characters from **at least three of the following four categories**:  

| Category | Example |
|----------|---------|
| Uppercase letters (A‑Z) | **G** |
| Lowercase letters (a‑z) | **t** |
| Digits (0‑9) | **7** |
| Special characters (!@#$%^&*‑+=) | **%** |

2.3 **Prohibited Elements** – Passwords must **not** contain:  

* The user’s surname, crew ID, vessel name, or any part of the email address.  
* Repeated characters (e.g., “aaa”, “111”).  
* Common dictionary words longer than five characters (e.g., “voyage”, “marine”).  

2.4 **Password Strength Meter** – All password entry screens (on‑board terminals, ship‑wide portals, and the corporate VPN) shall enforce a real‑time strength meter. A password must achieve a **“Strong”** rating (≥ 80 % on the meter) before it can be saved.  

---  

## 3. Password Rotation Rules  

3.1 **Maximum Age** – Passwords must be changed **every 90 days**.  

3.2 **Reuse Restriction** – The last **six** passwords may not be reused.  

3.3 **Expiration Notification** – Users will receive an automated email **seven days** before expiry and a **daily reminder** thereafter until the password is updated.  

3.4 **Grace Period** – If a password is not changed within **48 hours** after the final reminder, the account will be **temporarily locked** and the user must contact IT Support (see § 5).  

3.5 **Exceptions** – During a scheduled **dry‑dock period** (minimum 14 days), crew may retain the same password if a **Dry‑Dock Exception Form** is signed by the Chief Engineer and the Fleet IT Manager. The form must be submitted to IT Support no later than **02 December 2026** for the upcoming dry‑dock schedule.  

---  

## 4. Approved Password Manager  

4.1 **Tool** – All crew and shore staff must store passwords in the company‑approved password manager **1Password Business** (admin account: itadmin@meridianship.com).  

4.2 **Configuration** –  

* Master password must meet the same complexity rules as § 2.  
* Two‑factor authentication (MFA) must be enabled for the 1Password account.  
* Export of passwords in plain text is prohibited; any attempt triggers an automatic security alert.  

4.3 **Prohibited Tools** – Use of unapproved tools (e.g., browsers’ built‑in password storage, KeePass, LastPass) is forbidden and will be logged as a policy violation.  

---  

## 5. Multi‑Factor Authentication (MFA)  

5.1 **Supported MFA Apps** – The only approved MFA applications are:  

| App | Platform | Registration Email |
|-----|----------|---------------------|
| **Microsoft Authenticator** | iOS / Android | mfa@meridianship.com |
| **Duo Mobile** | iOS / Android | mfa@meridianship.com |
| **Authy** | iOS / Android / Desktop | mfa@meridianship.com |

5.2 **Enforcement Points** – MFA is required when accessing any of the following:  

* VSAT satellite gateway portal (ssh.meridianship.com)  
* Corporate VPN (vpn.meridianship.com)  
* Bridge and engine‑room control interfaces (both on‑board and remote)  
* Any privileged account (e.g., admin, super‑user, root)  

5.3 **Optional MFA** – For non‑privileged email (Outlook Web) and crew‑only intranet sites, MFA is **recommended** but not mandatory.  

5.4 **MFA Reset Procedure** – If a crew member loses the MFA device, they must:  

1. Complete the **MFA Recovery Form** (available on the intranet).  
2. Obtain a written signature from the Ship’s Captain and the Chief Engineer.  
3. Submit the signed form to **it.support@meridianship.com**.  
4. The IT team will reset the MFA within **4 hours** of receipt.  

---  

## 6. Account Lockout & Recovery  

6.1 **Lockout Threshold** – After **5** consecutive failed login attempts, the account is locked for **15 minutes**.  

6.2 **Permanent Lockout** – If the lockout recurs **three** times within a 24‑hour window, the account is placed in **permanent lockout** pending manual verification.  

6.3 **Recovery Steps** –  

* Contact **IT Support** via the ship’s internal phone line (**+61 2 5555 2200**) or email (**it.support@meridianship.com**).  
* Provide crew ID, vessel name, and a recent **photo ID** (passport or seaman’s book).  
* IT will verify identity and, if approved, reset the password and require a mandatory password change at next login.  

6.4 **Cost Implications** – The cost of an emergency VSAT re‑authentication session is **AU$250** per incident; repeated lockouts may be charged to the vessel’s operating budget.  

---  

## 7. Shared Bridge / Engine‑Room Accounts  

7.1 **Purpose** – Shared accounts are only permitted for **monitor‑only** access (e.g., “bridge_monitor” or “engine_view”).  

7.2 **Credential Management** –  

* Shared passwords must be stored exclusively in 1Password under the “Shared Vessel” vault.  
* Access to the vault is restricted to the Vessel Captain, Chief Engineer, and the designated **Bridge Officer** or **Engine Officer**.  

7.3 **Audit Logging** – All actions performed with a shared account are logged with the actual user’s device ID. Any privileged command (e.g., “engine_restart”) is prohibited from a shared account.  

7.4 **Expiration** – Shared passwords expire **every 60 days** and are automatically regenerated by the IT automation script. The new credentials are pushed to the vault with a notification to the authorized users.  

7.5 **Exception – Emergency Situations** – In a critical emergency (e.g., loss of main navigation system), the Chief Engineer may temporarily enable “engine_admin” on the affected vessel for up to **2 hours**. This must be recorded in the **Emergency Access Log** (log ID: EA‑2026‑####) and reported to the Fleet IT Manager within **24 hours**.  

---  

## 8. Prohibited Communication of Passwords  

8.1 **Never** transmit passwords via:  

* Ship‑to‑ship VHF radio or internal PA system  
* Email (including internal corporate mail)  
* SMS or instant‑messaging apps (WhatsApp, Signal, Teams)  

8.2 **Secure Alternatives** – Use the approved 1Password “Share” feature or verbally convey passwords **only** in a secured face‑to‑face meeting, documented with a signed acknowledgment form.  

8.3 **Incident Reporting** – Any breach of this rule must be reported immediately to **security@meridianship.com**. Failure to report will be treated as a separate violation.  

---  

## 9. Consequences of Non‑Compliance  

| Violation | First Occurrence | Repeated Violation (within 12 months) |
|-----------|------------------|----------------------------------------|
| Weak password (fails complexity) | Mandatory password reset within 24 h; written warning | Suspension of VSAT access for 48 h; formal disciplinary record |
| Missed password rotation | 7‑day reminder; mandatory reset | Loss of VPN privileges until compliance; possible demotion |
| Use of unapproved password manager | Immediate removal of the application; audit | Termination of employment/contract |
| Failure to use MFA on privileged access | Access denied; reset required | Removal from privileged groups; possible termination |
| Sharing passwords via radio/email | Security incident report; mandatory training | Termination of employment (crew) or contract (vendor) |
| Unauthorized use of shared bridge/engine‑room account | Account lockout; investigation | Permanent revocation of shared‑account rights; possible legal action |

All disciplinary actions are recorded in the **Human Resources Information System (HRIS)** under the employee’s profile.  

---  

## 10. Review and Amendment  

10.1 **Annual Review** – The Fleet IT Manager will conduct an annual review of this document, incorporating feedback from the Security Committee, audit findings, and regulatory changes (e.g., IMO Resolution 1080).  

10.2 **Amendments** – Any amendment requires:  

* Documentation of the change rationale.  
* Approval signature from the Fleet IT Manager and the Chief Operating Officer.  
* Distribution to all crew and staff via the **Meridian Intranet** and **Shipboard Bulletin** within **5 business days** of approval.  

---  

*Prepared by:*  
**Simon Patel** – Fleet IT Manager  
*Date:* 28 November 2026  

*Approved by:*  
**Laura Chen** – Chief Operating Officer  

---
