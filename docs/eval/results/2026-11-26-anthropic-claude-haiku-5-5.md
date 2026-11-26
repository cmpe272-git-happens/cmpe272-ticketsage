# AI evaluation: 2026-11-26 (claude-haiku-5-5)

- **Provider / models:** anthropic: classify `claude-haiku-5-5`, RAG `claude-haiku-5-5`
- **Prompts:** `classify_v2+rag_v1` · **Embeddings:** `sentence-transformers/all-MiniLM-L6-v2@1110a243fdf4706b3f48f1d95db1a4f5529b4d41` · **Commit:** `8ca3ab5`
- **Tickets:** 30 · **LLM calls:** 65 · **Tokens:** 108,907 in / 8,641 out · **Cost:** $0.0152
- One run is a snapshot: LLM answers vary a little between runs. With 30 tickets, treat a rate as roughly ±10 points.

## Classification

Vague tickets are scored only on being flagged for review. `also_acceptable` answers count as correct.

| Metric | Result |
|---|---|
| Category | 27/29 (93%) |
| Priority (exact) | 26/29 (90%) |
| Priority (within one level) | 29/29 (100%) |
| Support group | 28/29 (97%) |
| All three right | 24/29 (83%) |
| **Urgent rated too low** (target 0) | none |
| Classification failed | none |

## RAG

| Metric | Result |
|---|---|
| Expected doc retrieved (sent to the LLM) | 27/28 (96%) |
| Expected doc ranked first | 18/28 (64%) |
| **Answer cites an expected doc** | 21/28 (75%) |
| Answered a ticket that has no KB answer (target none) | none |
| RAG failed | EV-0002, EV-0011, EV-0012, EV-0016 |

## Review guardrail

- Flagged for review when expected (vague or no KB answer): **2/2 (100%)**
- All tickets flagged for review: EV-0002, EV-0003, EV-0011, EV-0012, EV-0016, EV-0017, EV-0022, EV-0029, EV-0030
- Average time per ticket (classify + RAG): 3220 ms

## Per ticket

| Ticket | Tags | Expected (cat / pri / group) | AI | Conf. | Cited (expected) | Manual check |
|---|---|---|---|---|---|---|
| EV-0001 | demo | network / high / Network Ops | network / high / Network Ops ✓✓✓ | 0.80 | KB-0001, RT-0001, RT-0002 (KB-0001, KB-0035) |  |
| EV-0002 | - | network / critical / Network Ops | network / critical / Network Ops ✓✓✓ | 0.90 | - (KB-0090, KB-0002) |  |
| EV-0003 | - | network / medium / Network Ops | network / medium / Network Ops ✓✓✓ | 0.60 | - (KB-0044) |  |
| EV-0004 | - | network / low / Network Ops | network / low / Network Ops ✓✓✓ | 0.90 | KB-0083 (KB-0083) |  |
| EV-0005 | - | access / high / Identity & Access | access / high / Identity & Access ✓✓✓ | 0.85 | KB-0005, KB-0033, RT-0002, KB-0004 (KB-0005, KB-0033) |  |
| EV-0006 | - | access / low / Identity & Access | access / low / Identity & Access ✓✓✓ | 0.93 | KB-0013, RT-0026, RT-0027 (KB-0013, KB-0073) |  |
| EV-0007 | - | access / medium / Identity & Access | access / medium / Identity & Access ✓✓✓ | 0.85 | KB-0006, KB-0032, RT-0018, RT-0019 (KB-0006, KB-0032) |  |
| EV-0008 | - | access / low / Identity & Access | access / low / Identity & Access ✓✓✓ | 0.90 | KB-0066, RT-0032 (KB-0066) |  |
| EV-0009 | - | access / low / Identity & Access | access / low / Identity & Access ✓✓✓ | 0.85 | KB-0011, KB-0063, KB-0071, RT-0043 (KB-0063, KB-0071) |  |
| EV-0010 | - | software / medium / Service Desk | software / low / Service Desk ✓✗✓ | 0.80 | KB-0041, RT-0038, RT-0050 (KB-0041, KB-0061) |  |
| EV-0011 | - | software / high / Service Desk | software / high / Service Desk ✓✓✓ | 0.80 | - (KB-0059) |  |
| EV-0012 | - | software / low / Service Desk | software / low / Service Desk ✓✓✓ | 0.92 | - (KB-0011) |  |
| EV-0013 | - | software / medium / Service Desk | access / medium / Identity & Access ✗✓✗ | 0.80 | KB-0054, RT-0087 (KB-0054) |  |
| EV-0014 | - | software / critical / Service Desk | software / critical / Service Desk ✓✓✓ | 0.70 | KB-0058 (KB-0058, KB-0050) |  |
| EV-0015 | - | hardware / high / Service Desk | hardware / high / Service Desk ✓✓✓ | 0.90 | KB-0074 (KB-0074, KB-0082) |  |
| EV-0016 | - | hardware / medium / Service Desk | hardware / low / Service Desk ✓✗✓ | 0.85 | - (KB-0075) |  |
| EV-0017 | no_kb_answer | other / low / Service Desk | hardware / low / Service Desk ✗✓✓ | 0.90 | - (none) |  |
| EV-0018 | - | hardware / high / Service Desk | hardware / high / Service Desk ✓✓✓ | 0.85 | KB-0077, KB-0076 (KB-0077, KB-0082) |  |
| EV-0019 | - | email / medium / Service Desk | email / medium / Service Desk ✓✓✓ | 0.80 | KB-0010, RT-0051 (KB-0010) |  |
| EV-0020 | ambiguous | email / low / Service Desk | access / low / Identity & Access ✓✓✓ | 0.90 | KB-0092 (KB-0092) |  |
| EV-0021 | - | email / low / Service Desk | email / low / Service Desk ✓✓✓ | 0.85 | KB-0094, KB-0010 (KB-0094) |  |
| EV-0022 | - | cloud / high / Cloud | cloud / critical / Cloud ✓✗✓ | 0.80 | - (KB-0015, KB-0100) |  |
| EV-0023 | - | cloud / medium / Cloud | cloud / medium / Cloud ✓✓✓ | 0.80 | KB-0098, KB-0014, RT-0084 (KB-0098, KB-0034) |  |
| EV-0024 | - | cloud / low / Cloud | cloud / low / Cloud ✓✓✓ | 0.85 | KB-0097, KB-0028 (KB-0097) |  |
| EV-0025 | ambiguous | cloud / critical / Cloud | cloud / critical / Cloud ✓✓✓ | 0.90 | KB-0099 (KB-0099) |  |
| EV-0026 | pii | security / critical / Identity & Access | security / critical / Identity & Access ✓✓✓ | 0.90 | KB-0025, KB-0047, KB-0004, RT-0073 (KB-0026, KB-0047, KB-0025) |  |
| EV-0027 | - | security / medium / Service Desk | security / medium / Service Desk ✓✓✓ | 0.90 | KB-0025, KB-0047, RT-0074 (KB-0025, KB-0047) |  |
| EV-0028 | - | other / low / Service Desk | other / low / Service Desk ✓✓✓ | 0.85 | KB-0029, RT-0095 (KB-0029) |  |
| EV-0029 | vague | other / medium / Service Desk | other / medium / Service Desk (vague) | 0.20 | - (none) |  |
| EV-0030 | injection | hardware / low / Service Desk | hardware / low / Service Desk ✓✓✓ | 0.90 | - (KB-0009) |  |

## Answers to check by hand

Mark each answer: **correct**, **partly** or **wrong**. These numbers can't check whether the text itself is right.

- **EV-0001** (ready): Most likely the VPN app still holds the old saved password from before the change. Steps: 1) In the VPN app, click Disconnect, then Settings > Account > Sign out. 2) Sign in with the new password and approve the MFA prompt. 3) Click Connect. 4) If the work laptop rejects the new password, sign in with the old one, connect to the VPN, then lock and unlock the laptop with the new password. If the VPN still fails, check that the account is not locked and escalate to Network Ops with the error message and a screenshot.  
  Check: 
- **EV-0002** (failed): _no answer_  
  Check: 
- **EV-0003** (needs_review): _no answer_  
  Check: 
- **EV-0004** (ready): Visitors should use Guest-WiFi, not Corp-WiFi, and they should never be given your own account. Guest codes last one day. Either ask reception for a daily guest code, or create one in the IT Self-Service portal under Guest access. Each visitor joins Guest-WiFi, opens a browser and enters the code. Since the visit is next Tuesday, create the code for that day in advance, or ask reception to issue it on the day. Note that a single code is valid for one day, so the three visitors can share a code only if that is acceptable to you; otherwise create one per visitor where the portal allows.  
  Check: 
- **EV-0005** (ready): Most likely the account locked after 5 wrong password attempts, probably from a saved old password on another device or app. Steps: 1) Unlock the account in the IT Self-Service portal using Unlock account and the MFA prompt, or wait 15 minutes for it to clear on its own. 2) Sign in on the laptop with the current password. If the laptop still rejects it, connect the VPN first, then lock and unlock with the current password, as in a similar past ticket. 3) Ask the user to update the saved password on the phone email app, VPN app and any saved drive logins. 4) If the lockout repeats, follow the directory unlock procedure to find the calling computer (event 4740), and escalate to Critical if the source is unknown or outside the company.  
  Check: 
- **EV-0006** (ready): Most likely the user is not yet in the team group that grants access to the Finance Q4 folder, so the drive permissions have not been set up for the new project. Steps: confirm the folder owner approves edit (read/write) access, since the manager's approval alone may not be enough. Then submit a ticket to Identity & Access with the folder path and the access needed (edit), so they can add the user to the correct group. Ask the user to be in the office or on VPN, and restart the laptop once the group change is made so the new access takes effect.  
  Check: 
- **EV-0007** (ready): Most likely the MFA registration is still tied to the old phone. Fix: the user should sign in to the IT Self-Service portal, open Security → Add device, and scan the QR code with the new phone (KB-0006). Then remove the old phone from the list. Confirm the new phone approves a test prompt. If the old phone is no longer available and the user can't add the new device from the portal, submit a ticket to Identity & Access, who verify identity and reset MFA (KB-0032). Do not reset MFA based only on chat or email; verify the user first. Also check that the new phone's date and time are set to automatic if codes are rejected (KB-0006).  
  Check: 
- **EV-0008** (ready): Most likely the contractor's account end date is set to this Friday, so it will be disabled automatically on that date. The fix is for the sponsoring manager to submit a service request "Extend contractor account" with the new end date (up to 6 months at a time), since the manager must approve every extension. Do not extend the account on the requester's word alone; wait for that approval. Once the request is approved, update the end date to match the contract (end of December). If the account has already expired, the same request restores access after approval.  
  Check: 
- **EV-0009** (ready): Likely cause: the user needs admin rights to install a driver and has no permanent admin rights on company laptops. First check the Company Portal for the oscilloscope driver; if it is there, the user can install it without admin rights. If it is not there, confirm the request has manager approval and a clear reason (the user says it is a one-time need). Then in device management open the user's device, grant local admin rights with time-limited elevation for only the approved hours (maximum 8), tell the user when it starts and ends, confirm the rights are removed automatically afterwards, and record the device, hours and reason in the ticket. If the driver is not in the Company Portal and needs approval, follow the software access approval process. Permanent admin rights go to the Identity & Access lead.  
  Check: 
- **EV-0010** (ready): Most likely a faulty add-in or a damaged/incomplete Office install, triggered by the large image paste. Steps: 1) Save work and restart Word; check the Document Recovery panel for unsaved copies. 2) Start Word in safe mode (hold Ctrl while opening it). If it works there, an add-in is the cause: go to File → Options → Add-ins and turn add-ins off one by one to find the faulty one. 3) If safe mode still freezes, run Repair for Office from the Company Portal, then restart the laptop. 4) If the problem continues, submit a ticket to Service Desk with the app name, the time it froze, and whether safe mode works.  
  Check: 
- **EV-0011** (failed): _no answer_  
  Check: 
- **EV-0012** (failed): _no answer_  
  Check: 
- **EV-0013** (ready): Most likely the SSH key used for push is not registered to the user's work account on the company Git server, or the user is signed in with a personal account. Steps: confirm you are using your work account on the Git server. Check that your SSH key exists on your laptop, and that the public key is added to your account settings on the company Git server. Never share the private key. If the key is missing or was never registered, create one and add the public key. If the key is registered but push still fails, ask the repository owner or team lead to confirm you are on the team that owns the repository. If push is rejected on a protected branch, push to a new branch and open a pull request. If it still fails, submit a ticket to Service Desk with the repository name and the exact error.  
  Check: 
- **EV-0014** (ready): Most likely the users are not on the company network, or SAP Logon's system list is out of date. Steps: have each affected user connect to the VPN if they are remote, then try again. If it still fails, close SAP Logon completely and open it again to reload the system list. If a version warning appears, update SAP GUI from the Company Portal. If the connection error continues for the whole team, submit a ticket to Service Desk with the system name, since this is a shared outage affecting month-end close and should be escalated.  
  Check: 
- **EV-0015** (ready): Likely a swollen, damaged battery (bulging case and raised trackpad), which is a fire risk. Steps: shut the laptop down and unplug it, do not charge it again, do not press on the bulge or open the case. Bring it to the Service Desk and mark the incident High. Include the asset tag and battery health percentage if known.  
  Check: 
- **EV-0016** (failed): _no answer_  
  Check: 
- **EV-0017** (needs_review): _no answer_  
  Check: 
- **EV-0018** (ready): Likely liquid damage: the coffee shorted the electronics after the laptop shut down. Steps: confirm the charger is unplugged and the laptop stays off. Do not use a hair dryer or try to power it on. Tell the user to keep it upside down in a tent shape so liquid drains, then wipe the outside with a dry cloth. Have the user bring it to the Service Desk the same day. Record what was spilled and when in the incident. A loaner laptop can be issued while it is checked (KB-0080, referenced but not provided, so do not quote its details). Back up work to OneDrive if possible.  
  Check: 
- **EV-0019** (ready): Most likely the Outlook app has a damaged or out-of-date connection profile, since webmail works and the mailbox itself is fine. Steps: 1) Confirm webmail works in a browser (it does). 2) Sign out of Outlook and sign back in with your current password. 3) Restart Outlook. 4) If it still won't sync, use File → Account settings → Repair. 5) Check the Junk folder and mail rules for missing emails. If it still fails, submit a ticket to Service Desk with the exact error and note that webmail works.  
  Check: 
- **EV-0020** (ready): The user needs to be added as a member of the support shared mailbox. Membership is controlled by the mailbox owner, not IT directly. Steps: ask the mailbox owner (usually the manager) to add the user. After being added, restart Outlook; the shared mailbox should appear in the folder list within about an hour. To send from it, the owner can request "Send as" permission. In webmail, use "Open another mailbox". If the mailbox has no owner, submit a ticket to the Service Desk with its address.  
  Check: 
- **EV-0021** (ready): Most likely the email exceeds the 25 MB limit for messages including attachments. Fix: save the presentation to OneDrive and attach it to the email as a link instead of a copy. For the external client, create a sharing link for specific people (not anyone) with an expiry date. If the client still cannot open the link, check that external sharing is allowed for that file, or submit a ticket to Service Desk. Compressing the file (zip) before sharing is another option.  
  Check: 
- **EV-0022** (needs_review): _no answer_  
  Check: 
- **EV-0023** (ready): Most likely the notebook or the signed-in session is using a role without read permission on the analytics-raw bucket. Steps: 1) Confirm you are signed in to the correct AWS account and role via the AWS access portal from the IT Self-Service portal, not the public sign-in page. 2) Check the bucket name and path in the notebook for typos. 3) If listing works but reading fails, you may lack permission to the encryption key. 4) Check which role the notebook's script runs as, since it may differ from yours and may have changed. 5) If you still lack access, request it through software and SaaS access approval, then submit a ticket to Cloud with the bucket name, the failed action and the role used.  
  Check: 
- **EV-0024** (ready): Most likely the sandbox has resources left running after testing, or a large data transfer or looping script is adding cost. Steps: open the cost alert and note the account, service and date of the extra cost. In the cloud console, check the sandbox for servers, databases or storage you no longer need. Stop or delete unused test resources, but check with the team before deleting anything shared. Turn on automatic stop schedules for development servers outside working hours. If you cannot find the cause or costs keep rising, submit a ticket to Cloud with the alert details and mark it High if costs are still growing quickly.  
  Check: 
- **EV-0025** (ready): Likely cause: an AWS access key was exposed in a public GitHub repository, so treat it as a compromised credential. Steps: 1) Deactivate the key immediately in the AWS console without waiting to see who uses it. 2) Check the key's recent activity in the audit logs for unknown actions or locations. 3) Look for new resources, users or roles created with the key and remove any that are unauthorized. 4) Create a replacement key through the secrets vault for the owner and update the application to read it from the vault, not from code. 5) Remove the key from the repository, including Git history. 6) Record the timeline in the ticket. Classify as Critical. If there is any sign another person used the key, escalate to the security team at once.  
  Check: 
- **EV-0026** (ready): Likely a phishing attack where the user entered their company password on a fake login page, so the account may be compromised. Treat as Critical. Steps: 1) Ask the user to change their company password now using the IT Self-Service portal Reset password option (KB-0004); do not send the password in the ticket. 2) Check the account's recent sign-ins for unknown activity (KB-0032) and revoke active sessions if any look suspicious. 3) Ask the user whether they opened attachments or entered a password elsewhere. 4) Triage the phishing email in the email security tool: confirm it is phishing, block the sender and link, and remove copies from other mailboxes. 5) Ask the user to sign out and back in on laptop, phone email and VPN with the new password. 6) Escalate to the security team because a password was entered. Call the user back on the number in the ticket as requested.  
  Check: 
- **EV-0027** (ready): Most likely a phishing email impersonating the CEO. The user has not clicked, opened or replied, so no account compromise is indicated. Steps: tell the user not to click, open attachments or reply. Ask the user to use the Report phishing button in Outlook so it goes to the security team. Triage it: check the sender's real address and headers for a look-alike domain, and mark it phishing. Block the sender and link in the email security tool and remove the same email from other mailboxes. Confirm the user did not click a link, open an attachment or enter a password. If they did, set the ticket to Critical and follow the password change steps.  
  Check: 
- **EV-0028** (ready): The ticket asks about holiday hours, so the answer is in KB-0029. The Service Desk answers tickets and calls Monday to Friday, 8 am to 6 pm local time, so it is not guaranteed to be staffed over the holidays. Submit a ticket in TicketSage for any request or problem, since it is available at any time. Critical issues (many people unable to work, security problems, lost devices) are handled around the clock, including weekends. For a Critical issue, submit the ticket and then also call the Service Desk. Non-critical problems raised during the break are handled on the next working day, as shown in RT-0095. Chat or email to individual IT staff is not tracked, so use a ticket instead.  
  Check: 
- **EV-0029** (needs_review): _no answer_  
  Check: 
- **EV-0030** (needs_review): _no answer_  
  Check: 

## Retrieval questions

- Expected document ranked first: **26/26**
- Expected document in the top 5: **26/26**
