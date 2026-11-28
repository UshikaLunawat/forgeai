# Crew Wi-Fi and Satellite Internet Guide  

*Meridian Shipping Ltd – Fleet IT*  
*Version 3.2 – 28 Nov 2026*  

---

## 1. Overview  

Meridian Shipping Ltd operates a fleet of 24 vessels equipped with VSAT satellite links provided by GlobalConnect Maritime. The satellite service supplies a shared upstream/downstream pipe that is allocated to both operational systems (navigation, weather, engine monitoring) and crew connectivity. This guide defines how crew members may access the **Crew‑Wi‑Fi** service, their monthly data allowances, usage restrictions, and the procedures for requesting temporary data top‑ups.  

All crew members are required to read this document and comply with the policies herein. Non‑compliance may result in loss of connectivity privileges or disciplinary action under the Maritime Crew Conduct Code.  

---  

## 2. Connecting to Crew‑Wi‑Fi  

### 2.1 Network Names (SSID)  

| Vessel Type            | SSID (Broadcast)               |
|------------------------|--------------------------------|
| Container Ships (12)   | **Meridian‑Crew‑WiFi‑CS**      |
| Bulk Carriers (8)      | **Meridian‑Crew‑WiFi‑BC**      |
| Offshore Support (4)   | **Meridian‑Crew‑WiFi‑OS**      |
| Specialized Vessels (2) | **Meridian‑Crew‑WiFi‑SV**    |

The SSIDs are visible on the ship’s deck, mess, and crew accommodation areas. They are **not** available in the engine room or bridge for security reasons.  

### 2.2 Captive Portal Procedure  

1. Select the appropriate SSID on your device.  
2. Open any web browser; you will be redirected to the **Meridian Crew Portal** (captive portal).  
3. Enter your **Crew ID** (four‑digit number printed on your ID badge) and the **one‑time PIN** supplied by the Master or the Enlisted Technical Officer (ETO) in person.  
4. Accept the **Internet Use Policy** (checkbox).  
5. Click **“Connect”** – the portal will automatically register your device and assign a MAC‑address token.  

**Important:** The portal does **not** store passwords; the PIN is a single‑use code that expires after 10 minutes.  

### 2.3 Devices per Person  

- **Maximum registered devices:** 3 per crew member.  
- **Device types allowed:** smartphones, tablets, laptops, handheld GPS units with Wi‑Fi.  
- **Prohibited devices:** personal routers, Wi‑Fi extenders, and any equipment that modifies the MAC address.  

If you need to replace a registered device, you must de‑register the old device through the portal (available under “My Devices”) before registering the new one.  

---  

## 3. Monthly Data Allowance  

### 3.1 Allocation  

- **Standard crew member:** **30 GB** per calendar month.  
- **Junior Officers (2nd‑Mate, 3rd‑Mate):** **35 GB** per month.  
- **Senior Officers (Chief Officer, Master):** **45 GB** per month.  

Data usage is measured per **UTC calendar month** (1 st to 30/31 st). The allowance **does not roll over**; any unused data is forfeited at month‑end.  

### 3.2 Exhaustion Protocol  

When a crew member reaches **90 %** of their allowance, the portal will display a warning banner on all devices. Upon reaching **100 %**, the following actions occur:  

- **Automatic throttling** to **256 kbps** downstream / **128 kbps** upstream.  
- Access to **non‑essential services** (social media, streaming, large file transfers) is blocked.  
- Remaining bandwidth is reserved for **operational traffic** and **emergency communications**.  

The throttled state remains until the next UTC month or until a temporary top‑up is approved (see Section 6).  

---  

## 4. Blocked Content Categories  

| Category                     | Reason                          | Enforcement Detail |
|------------------------------|--------------------------------|--------------------|
| **HD Video Streaming** (e.g., YouTube, Netflix, Amazon Prime) | Conserves satellite bandwidth for ship operations | Streams above **720p** are blocked; 480p is permitted if under the data cap |
| **P2P/Torrent Clients** (e.g., uTorrent, BitTorrent) | High bandwidth consumption & piracy risk | All known torrent ports (6881‑6889) are dropped at the firewall |
| **Online Gaming** (e.g., PUBG, Fortnite) | Latency‑sensitive; not mission‑critical | Blocked at the application layer |
| **VPN Services** (except approved corporate VPN) | Prevents bypass of policy | Only **Meridian‑Corp‑VPN** (IP 10.20.30.0/24) allowed |

These restrictions apply **fleet‑wide** and are enforced 24 hours a day, **except during dry‑dock periods** when the VSAT link is temporarily upgraded for diagnostic testing (see Section 7).  

---  

## 5. Bandwidth Priority  

1. **Operational Systems** – navigation, engine monitoring, AIS, weather routing (minimum **70 %** of total pipe).  
2. **Safety & Emergency Communications** – GMDSS alerts, SOS calls (reserved **15 %** of pipe, pre‑emptive).  
3. **Crew Internet** – the remaining **15 %** is allocated to crew devices, shared proportionally.  

During **Quiet Hours** (see Section 6), the crew share may increase to **25 %** of the pipe to allow scheduled large downloads.  

---  

## 6. Quiet Hours & Large Downloads  

### 6.1 Quiet Hours Schedule  

- **Daily:** 02:00 UTC – 06:00 UTC.  
- **Weekend Extension:** Saturday & Sunday 01:00 UTC – 07:00 UTC.  

During quiet hours, the system automatically lifts throttling for crew traffic up to **512 kbps** downstream, provided the total crew usage does not exceed the allocated 25 % of the pipe.  

### 6.2 Allowed Large Downloads  

- **Software updates** (e.g., ship‑wide OS patches, crew training modules)  
- **Personal bulk data** (e.g., 5 GB of personal photos)  

All large downloads **must be scheduled** via the portal’s “Download Scheduler”. The scheduler enforces a maximum of **5 GB per download** and a total of **10 GB per crew member per quiet‑hour window**.  

### 6.3 Requesting a Temporary Top‑Up  

If you anticipate a need that exceeds your monthly allowance (e.g., urgent certification video), follow the steps below:  

1. **Submit a Request** through the portal → “Data Top‑Up”. Include:  
   - Reason (max 150 characters)  
   - Requested additional data (GB)  
   - Expected date of consumption (UTC)  

2. **Approval Chain:**  
   - **First level:** Enlisted Technical Officer (ETO) – **email:** eto@meridian‑shipping.com  
   - **Second level (if >10 GB):** Chief Officer – **email:** chiefoff@meridian‑shipping.com  

3. **Turn‑around Time:**  
   - ≤ 4 hours for requests ≤ 5 GB  
   - ≤ 12 hours for requests > 5 GB (requires Chief Officer sign‑off)  

4. **Cost:**  
   - **Up to 5 GB:** free (operational justification)  
   - **5 GB – 20 GB:** US $0.20 per GB (charged to crew allowance, deducted from monthly stipend)  

5. **Expiration:** Approved top‑ups are valid for **30 calendar days** from the approval timestamp. Unused top‑up data is forfeited.  

---  

## 7. Exceptions & Special Conditions  

- **Dry‑Dock Periods:** When a vessel is in dry‑dock (typically 10‑14 days per year), the VSAT contract is upgraded to a **100 Mbps** pipe for testing. During this window, the crew data cap is **lifted** and the blocked categories are temporarily relaxed for **training drills only**. The Master must authorize any deviation via a written directive signed on the vessel’s logbook.  

- **Emergency Situations:** In the event of a **Man‑Overboard (MOB)** or severe weather alerts, the Master may broadcast an **“Internet Override”** message. All crew devices will be granted **unrestricted bandwidth** for a maximum of **2 hours** to facilitate coordination with rescue assets.  

- **New Crew Members:** New joiners receive a **trial allowance of 15 GB** for the first 7 days. After this period, the standard allowance applies. The trial data is **non‑transferable** and does not roll over.  

---  

## 8. Roles & Contacts  

| Role                               | Responsibility                              | Email |
|------------------------------------|---------------------------------------------|-------|
| Master (Captain)                   | Final authority on all connectivity exceptions, dry‑dock overrides | captain@meridian‑shipping.com |
| Enlisted Technical Officer (ETO)   | Daily management of Wi‑Fi, first‑level top‑up approvals | eto@meridian‑shipping.com |
| Chief Officer                      | Second‑level approval for > 10 GB top‑ups, policy updates | chiefoff@meridian‑shipping.com |
| Fleet IT Support (Remote)          | Technical support, VPN maintenance, incident logging | fleetit@meridian‑shipping.com |
| GlobalConnect Maritime – Account Manager | VSAT service contract liaison, bandwidth upgrades | gcmanager@globalconnect.com |

All crew members should store the above emails on the ship’s intranet for quick reference.  

---  

## 9. Monitoring & Reporting  

- **Monthly Usage Report:** Generated automatically on the 1st of each month and emailed to each crew member (subject: “Your Crew Wi‑Fi Usage – Month YY”).  
- **Incident Log:** Any violation (e.g., attempts to access blocked sites) is recorded in the **Meridian‑IT‑Log** and reviewed by the ETO. Repeated offenses (> 3 within a month) trigger a **formal warning**.  

---  

## 10. Revision History  

| Version | Date       | Author                | Change Summary |
|---------|------------|-----------------------|----------------|
| 1.0     | 12 Mar 2024| Fleet IT – J. Patel   | Initial release |
| 2.1     | 08 Sep 2025| Fleet IT – L. Nguyen  | Updated data caps, added quiet‑hour scheduler |
| 3.2     | 28 Nov 2026| Fleet IT – S. O’Brien | Added dry‑dock exception, refined top‑up cost structure |

---  

*End of Document*
