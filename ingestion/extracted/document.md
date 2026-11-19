<!-- PAGE: 1 -->
# **CRACKERS CUSTOMER SUPPORT KNOWLEDGE BASE** 

Complete operational reference for customer support teams and AI support systems 

**Version:** 2.0 **Effective date:** 17 November 2026 

**Document owner:** Crackers Customer Experience Operations 

Fictional company reference document. All company-specific policies, contact channels, service levels, fees and timelines in this document are illustrative operational values created for the Crackers demonstration knowledge base. 

INTERNAL SUPPORT REFERENCE 



<!-- PAGE: 2 -->
CRACKERS | CUSTOMER SUPPORT KNOWLEDGE BASE 

## **Document Control** 

|**Field**|**Details**|
|---|---|
|Document title|Crackers Customer Support Knowledge Base|
|Version|2.0|
|Status|Approved for demonstration and evaluation|
|Owner|Customer Experience Operations|
|Review cadence|Quarterly, and whenever a policy or workflow changes|
|Applies to|Customer Support, Team Leads, Finance, Logistics, Technical Support, Quality and Security|
|Primary use|Agent reference, retrieval-augmented generation (RAG), support workflow evaluation and training|



### **Important operating principle** 

**This knowledge base defines what Crackers officially promises and how its support teams operate.** General technical knowledge may help explain or troubleshoot a problem, but it must not be presented as a Crackers policy, guarantee, system capability or completed action unless this document or an authoritative live system supports that claim. 

### **How to use this document** 

- Use the relevant domain section to identify the applicable policy and approved support procedure. 

- Verify customer-, order-, payment- and shipment-specific facts in the corresponding live system. Do not infer live status from this static document. 

- If a policy does not cover the situation, explain the limitation and route the case to the appropriate owner. Do not invent an exception. 

- Use the escalation matrix for ownership and urgency. Escalation does not replace customer communication or ticket documentation. 

- Where a customer-protection obligation or applicable law provides a stronger right than an internal policy, follow the applicable requirement and escalate uncertainty to a Team Lead. 

## **Contents** 

|**Section**|**Domain**|
|---|---|
|1|Support channels, service standards and identity verification|
|2|Customer accounts and authentication|
|3|Orders and order management|
|4|Products, pricing and availability|
|5|Shipping, delivery and logistics|
|6|Returns, exchanges and refunds|
|7|Payments, billing and invoices|
|8|Website, app and technical support|
|9|General inquiries, complaints and customer communication|
|10|Escalation, ticket handling, security and quality controls|



Version 2.0  •  Page 2 



<!-- PAGE: 3 -->
CRACKERS | CUSTOMER SUPPORT KNOWLEDGE BASE 

## **1. Support Channels, Service Standards and Verification** 

This section defines how customers contact Crackers, what response standards apply and what checks are required before account- or order-specific information is disclosed. 

|**Item**|**Crackers standard**|
|---|---|
|Support email|support@crackers.example|
|Support phone|+91 80 4567 8900|
|Operating hours|Monday–Saturday, 9:00 AM–6:00 PM IST, excluding public holidays|
|Standard first response|Within 4 business hours for email and web tickets|
|Phone queue|Target answer within 3 minutes during operating hours; actual wait may vary|
|Critical security reports|Accepted through the support channel at any time and routed to Security immediately|
|Business day|Monday–Saturday, excluding public holidays|



### **Identity verification** 

Before disclosing order details, changing account information, initiating a refund to a new destination or discussing sensitive account activity, verify the customer using the registered email or mobile number and an order/account reference. Use an OTP or the approved verification workflow where the action requires stronger verification. 

- Never ask a customer to share their password, full card number, CVV, UPI PIN, bank OTP or account login OTP with an agent. 

- Do not disclose another person's order, address, phone number, payment details or account activity. 

- If verification fails, provide only general guidance and explain how the customer can complete verification. 

- For suspected account takeover, stop sensitive account changes and follow the Security escalation procedure. 

### **Service standards and communication** 

Agents should acknowledge the issue, summarize the customer's request, state the next action and provide a realistic update time. A response target is not a guaranteed resolution time. If a case is still open when the promised update time arrives, send a progress update even when the investigation has not concluded. 

## **2. Customer Accounts and Authentication** 

Account procedures cover registration, login, password recovery, OTP delivery, account access changes, suspicious activity and account deletion. 

|**Policy**|**Value**|
|---|---|
|Registration|Registered email address or mobile number, verified by OTP|
|OTP validity|5 minutes|
|OTP resend cooldown|60 seconds|
|Maximum OTP attempts|5 attempts per verification session|
|Login lockout|5 consecutive failed password attempts|
|Lockout duration|15 minutes|
|Password requirements|At least 8 characters, including uppercase, lowercase, number and special character|
|Password reset link|Valid for 15 minutes and single-use|
|Account deletion|Team Lead approval; target completion within 7 business days after verification|



Version 2.0  •  Page 3 



<!-- PAGE: 4 -->
CRACKERS | CUSTOMER SUPPORT KNOWLEDGE BASE 

### **2.1 Registration and verification** 

Customers can register using an email address or mobile number. The selected contact method must be verified before account activation. If the OTP expires, the customer should request a new one after the resend cooldown. If the OTP limit is reached, wait for the verification session to reset or contact support. 

### **2.2 Unable to log in or invalid session** 

Ask the customer to confirm they are using the registered login identifier and the current password. For an invalid-session error, recommend signing out, closing and reopening the app or browser, clearing site cookies for Crackers, and signing in again. On a browser, test a private window and a supported, updated browser. Do not claim that a session has been reset on the customer's behalf unless a support tool confirms it. 

### **2.3 Password reset failure** 

Confirm that the reset email or SMS was sent to the registered contact method. Ask the customer to check spam, promotions and blocked-message folders, request a fresh reset link, and use the newest link within 15 minutes. Older links may be invalid after a newer request. 

### **2.4 OTP not received** 

Ask the customer to verify the registered email/mobile, network connectivity, SMS blocking and email spam folders. Wait for the 60-second resend cooldown before retrying. If the OTP still does not arrive after two fresh requests, create a Technical Support ticket with the masked contact method, timestamps and delivery channel. 

### **2.5 Account locked** 

After five consecutive failed password attempts, the account is locked for 15 minutes. The customer should wait for the lockout period and then use password reset if the password is uncertain. Repeated lockouts or unexpected login activity should be reviewed by Security. 

### **2.6 Change registered email or mobile** 

Require successful identity verification. The new contact method must be verified before it replaces the existing one. If the customer cannot access the old registered contact method, route the request to Account Recovery for manual verification. Do not change account ownership based only on an email request. 

### **2.7 Suspicious login or unauthorized access** 

Treat reports of unknown logins, unexpected password-reset messages, changed account details or unauthorized orders as security-sensitive. Advise the customer to secure their email account, reset the Crackers password through the official flow and avoid sharing OTPs. Route immediately to Security and Risk. Do not disclose internal fraud signals. 

### **2.8 Account recovery and deletion** 

Account recovery requires identity verification and may require additional evidence reviewed by the Account Support team. Account deletion requests require verification and Team Lead approval. The target completion time is seven business days. Explain that deletion may be delayed where an order, refund, dispute, fraud review or legally required record retention remains unresolved. 

**Ticket fields:** customer ID or registered contact (masked), verification result, device/browser, exact error text, timestamp, steps already attempted and security indicators. 

## **3. Orders and Order Management** 

Use the Order Management System (OMS) for current order status, item details, quantities, order value, invoice availability and cancellation eligibility. 

Version 2.0  •  Page 4 



<!-- PAGE: 5 -->
CRACKERS | CUSTOMER SUPPORT KNOWLEDGE BASE 

|**Policy**|**Value**|
|---|---|
|Order confirmation|Usually within 10 minutes after successful order placement|
|Processing time|1–2 business days after successful payment|
|Delivery: major cities|3–5 business days after dispatch|
|Delivery: other serviceable locations|5–7 business days after dispatch|
|Tracking availability|Usually within 24 hours after dispatch|
|Modification|Allowed before the order reaches Packed status|
|Cancellation|Allowed before the order reaches Shipped status|
|Delay escalation|Investigate when 24 hours beyond the estimated delivery date|
|Lost-shipment investigation|Escalate when there has been no meaningful carrier update for 48 hours|
|Invoices|Available after successful order confirmation, subject to system availability|



### **Order statuses** 

Pending Payment → Confirmed → Processing → Packed → Shipped → Out for Delivery → Delivered. Other valid states include Cancelled, Return Requested, Returned, Refund Processing and Refunded. A status transition may be asynchronous; verify the latest OMS event and timestamp. 

### **3.1 Order placement and missing confirmation** 

Ask for the registered contact method, approximate order time and payment reference. Check the OMS before asking the customer to place another order. If payment is successful but no order exists, route to Payments/Finance with the payment reference; do not promise that an order has been created. 

### **3.2 Tracking and status discrepancy** 

Check the OMS for dispatch status and the Logistics System for tracking events. Tracking may take up to 24 hours after dispatch to become available. Explain the latest carrier event and timestamp. If the OMS and carrier status conflict, open a Logistics investigation. 

### **3.3 Order modification** 

Address, phone number or eligible item changes can be requested only before Packed status. Once packed, changes cannot be guaranteed because warehouse processing may already be complete. Never tell a customer that an order has been modified until the OMS confirms the update. 

### **3.4 Cancellation** 

Cancellation is available before Shipped status. Once shipped, the order cannot be cancelled through the standard workflow; after delivery, the customer may submit an eligible return request. If cancellation is confirmed, explain that refund processing follows the payment/refund timelines in Sections 6 and 7. 

### **3.5 Delay, missing delivery or delivered-but-not-received** 

Compare the estimated delivery date with the current carrier event. Start a Logistics investigation when the order is 24 hours beyond the estimate. If marked Delivered but not received, ask the customer to check with household members, reception/security and the delivery location, then raise a delivery dispute. Do not close the case solely because the carrier marked it delivered. 

Version 2.0  •  Page 5 



<!-- PAGE: 6 -->
CRACKERS | CUSTOMER SUPPORT KNOWLEDGE BASE 

### **3.6 Duplicate orders and failed orders** 

Check whether multiple OMS order IDs were created and whether each has a successful payment. For duplicate successful orders, ask whether the customer wants cancellation of an eligible unshipped order or assistance with a return after delivery. For failed orders with a debit, route the payment reference to Finance. 

### **3.7 Order history and invoices** 

Guide customers to Account → My Orders for order history. Invoices are available after order confirmation. If the invoice is missing or contains incorrect billing details, verify the OMS record and route the issue to Billing/Finance. Do not edit tax or invoice details manually. 

## **4. Products, Pricing and Availability** 

Product policy and catalogue facts should be sourced from the official Crackers catalogue. Prices and stock can change and must be checked against live systems. 

|**Policy**|**Value**|
|---|---|
|Authoritative product catalogue|Official Crackers website/app catalogue|
|Displayed price|Current listed price at checkout|
|Price changes|May change without prior notice|
|Inventory|Live inventory; availability can change before checkout|
|Stock reservation|Inventory is reserved only after successful order placement|
|Product images|Illustrative; minor visual differences may occur|
|Coupon stacking|One coupon per order unless the offer explicitly allows stacking|
|Coupon transfer|Coupons are non-transferable unless the offer states otherwise|
|Price adjustment|Not automatic after a successful order placement|



### **4.1 Product information and specifications** 

Use the catalogue for descriptions, dimensions, materials, compatibility, included accessories and care instructions. If a requested specification is not listed, do not guess. Route catalogue inaccuracies to Merchandising. 

### **4.2 Variants and availability** 

Confirm the exact product ID, variant, size, colour and quantity. 'In stock' does not guarantee inventory will remain available until checkout. A Notify Me option may be available for selected products, but it does not reserve stock or guarantee a restock date. 

### **4.3 Pricing discrepancy** 

Compare the product page price, cart price and checkout price, including discounts, taxes and delivery charges. The payable amount at the final checkout screen before payment is the amount the customer should review. If the same item shows inconsistent prices across screens, capture screenshots and route to Pricing/Technical Support. 

### **4.4 Promotions and coupon failures** 

Check validity dates, eligible products, minimum order value, customer eligibility, usage limits and exclusions. Only one coupon can be used unless the promotion explicitly allows stacking. Do not manually promise a discount or retroactive price adjustment. Escalate a suspected promotion configuration defect to the Promotions team. 

Version 2.0  •  Page 6 



<!-- PAGE: 7 -->
CRACKERS | CUSTOMER SUPPORT KNOWLEDGE BASE 

### **4.5 Product substitutions and recommendations** 

Do not substitute an item without customer consent. Recommendations must be based on listed product attributes. Avoid unsupported claims about safety, performance, health benefits, certifications or compatibility. 

## **5. Shipping, Delivery and Logistics** 

Use the Logistics System for tracking number, carrier, last scan, delivery attempts, current location and estimated delivery date. Use the OMS for order status and dispatch date. 

|**Policy**|**Value**|
|---|---|
|Standard shipping fee|I49 per order|
|Free shipping threshold|I999 or more|
|Threshold calculation|Eligible merchandise value after discounts and before taxes|
|Processing|1–2 business days after successful payment|
|Major-city delivery|3–5 business days after dispatch|
|Other serviceable locations|5–7 business days after dispatch|
|Tracking visibility|Usually within 24 hours after dispatch|
|Delivery attempts|Maximum 3 attempts, subject to carrier operations|
|Reattempt|Next available delivery day after a failed attempt, subject to carrier|
|Address change|Before Packed status only|
|Delay investigation|24 hours beyond estimated delivery date|
|Suspected lost shipment|48 hours without meaningful carrier updates|



### **5.1 Shipping fee and free delivery** 

Standard shipping is I49 per order. Shipping is free when eligible merchandise value after discounts and before taxes is at least I999. Check the checkout calculation for exclusions or campaign-specific terms. Do not calculate a refund or fee adjustment without checking the order record. 

### **5.2 Delivery estimate and tracking** 

Delivery estimates are measured from dispatch, not order placement. Major-city delivery generally takes 3–5 business days; other serviceable locations generally take 5–7 business days. Tracking usually appears within 24 hours of dispatch. Carrier scans may be delayed. 

### **5.3 Failed delivery attempts** 

The carrier may make up to three delivery attempts. The customer should check whether the address, phone number and access instructions are correct and remain reachable. A reattempt is subject to carrier availability. If all attempts fail, check whether the parcel is being returned to the warehouse. 

### **5.4 Incorrect or incomplete address** 

Before Packed status, an eligible address correction may be submitted through the OMS. After Packed or Shipped status, an address change cannot be guaranteed. Contact the carrier only through approved logistics workflows; do not give customers an unverified carrier phone number. 

Version 2.0  •  Page 7 



<!-- PAGE: 8 -->
CRACKERS | CUSTOMER SUPPORT KNOWLEDGE BASE 

### **5.5 PIN code serviceability** 

Check the live serviceability/checkout system. Do not infer serviceability from nearby PIN codes. If a PIN code is incorrectly marked serviceable or unavailable, capture the PIN code and route to Logistics Operations. 

### **5.6 Delayed or potentially lost shipment** 

Open a delay investigation when the order is 24 hours beyond its estimated delivery date. If no meaningful carrier update appears for 48 hours, classify it as a suspected lost shipment and escalate to Logistics. A replacement or refund is not guaranteed until the investigation outcome and applicable policy are confirmed. 

### **5.7 Damaged outer packaging** 

Ask the customer to retain the packaging and take clear photographs of the outer parcel, shipping label and visible damage. If the product itself is damaged or defective, follow Section 6. Do not ask the customer to discard the item or packaging before the investigation is complete. 

## **6. Returns, Exchanges and Refunds** 

This section defines the standard return workflow. Eligibility must be checked against the order, product category and current return rules. Applicable consumer rights take precedence over internal procedures. 

|**Policy**|**Value**|
|---|---|
|Standard return window|Within 7 calendar days of delivery for eligible products|
|Damaged/defective/wrong/missing item<br>report|Report within 48 hours of delivery for faster investigation; late reports may be reviewed<br>individually|
|Condition|Unused, unwashed, unaltered, with original tags, accessories and packaging where<br>applicable|
|Return pickup|Usually 2–4 business days after approval in serviceable PIN codes|
|Warehouse inspection|Within 2 business days after returned item reaches the warehouse|
|Exchange limit|One exchange per order line within the return window, subject to stock|
|Return fee: change of mind|I79, deducted from refund where applicable|
|Return fee: Crackers error|Free return pickup for damaged, defective or incorrect items|
|Refund initiation|Within 2 business days after successful inspection/approval|
|Prepaid refund credit|Usually 5–7 business days after initiation, depending on bank/payment provider|
|COD refund|Verified bank transfer or Crackers wallet, subject to customer choice and validation|
|Overdue refund escalation|Finance review if not credited within 7 business days after initiation|



### **6.1 Return eligibility** 

Eligible products may be returned within seven calendar days of delivery. The product should be unused, unwashed and unaltered, with original tags, accessories and packaging where applicable. Verify the product category and order line in the Returns System before approving a request. 

### **6.2 Non-returnable or restricted products** 

Unless the product listing or applicable law provides otherwise, the standard return workflow excludes personalized/custom-made products, digital goods, perishable goods, hygiene-sensitive products with a broken seal, and items explicitly marked final sale. A damaged, defective, unsafe or incorrectly supplied product must be reviewed rather than automatically rejected based only on a category label. 

Version 2.0  •  Page 8 



<!-- PAGE: 9 -->
CRACKERS | CUSTOMER SUPPORT KNOWLEDGE BASE 

### **6.3 Damaged, defective or wrong item** 

Ask the customer to report the issue within 48 hours of delivery for faster investigation. Request the order ID, affected item, a concise description and clear photographs showing the product, packaging and shipping label where relevant. Create a Quality/Returns case. Reports outside 48 hours may still be reviewed individually; do not state that the customer has automatically lost all rights. 

### **6.4 Missing item or missing parts** 

Confirm the order contents and shipment packaging. Ask which item or component is missing and whether the parcel appeared tampered with. Check warehouse packing records and shipment weight where available. Route suspected packing errors to Fulfilment and suspected tampering to Logistics/Security as appropriate. 

### **6.5 Return request and pickup** 

Create a return request against the correct order line. Explain the reason code, pickup/drop-off method, any applicable fee and expected next step. Pickup usually occurs within 2–4 business days after approval in serviceable PIN codes. If pickup is unavailable, offer an approved drop-off method where supported. Do not invent a pickup slot. 

### **6.6 Pickup failure** 

Check the pickup task status, address and carrier attempt notes. If the carrier did not arrive, reopen or reschedule the pickup through the Returns System. Do not ask the customer to ship the item independently unless an approved self-ship process and address are provided. 

### **6.7 Inspection and rejection** 

After warehouse receipt, inspection is targeted within two business days. If a return is rejected, explain the recorded reason and available review process. Provide evidence or inspection notes only where permitted. Route disputed inspection outcomes to the Returns Team Lead. Do not promise acceptance before inspection. 

### **6.8 Exchange** 

One exchange per order line may be requested within the return window, subject to product eligibility and stock. The replacement variant must be available. If it is unavailable, explain the available refund route. Do not create a second exchange outside the policy without Team Lead approval. 

### **6.9 Refunds for prepaid orders** 

After return approval and successful inspection, the refund is initiated within two business days to the original payment method. The bank or payment provider usually credits the amount within 5–7 business days after initiation. The refund reference or transaction status should be checked in the Payments System before giving a status update. 

### **6.10 Refunds for cash-on-delivery orders** 

For COD orders, refund may be issued through a verified bank transfer or Crackers wallet, subject to validation. Verify the customer's identity and destination details through the approved secure workflow. Never ask for a bank OTP, UPI PIN, CVV or password. 

### **6.11 Refund amount and shipping charges** 

For returns caused by a confirmed Crackers error (wrong, damaged or defective item, or fulfilment error), the standard return fee is waived and original shipping charges are refundable where applicable. For change-of-mind returns, the I79 return fee may be deducted and original shipping charges are generally non-refundable, unless the offer terms or applicable law require otherwise. Confirm the order-level calculation before quoting an amount. 

Version 2.0  •  Page 9 



<!-- PAGE: 10 -->
CRACKERS | CUSTOMER SUPPORT KNOWLEDGE BASE 

### **6.12 Refund delayed or failed** 

Check whether the refund is Initiated, Processing, Completed or Failed. If it is Completed, provide the approved reference number and advise the customer to check with their bank/payment provider. If Failed, route to Finance for retry or an approved alternative. If the amount has not been credited within seven business days after initiation, escalate to Finance. 

### **6.13 Refund after cancellation** 

Once cancellation is confirmed in the OMS, verify the payment/refund event. Refund timelines follow Section 7. Do not say a refund has been initiated solely because the order status is Cancelled; verify the refund transaction. 

## **7. Payments, Billing and Invoices** 

Payment investigations require the payment reference and transaction status. Never request authentication secrets or complete card details. 

|**Topic**|**Support handling**|
|---|---|
|Accepted methods|Methods displayed at checkout, which may include cards, UPI, net banking and supported wallets|
|Payment status|Verify in the Payment Gateway/Payments System|
|Failed payment with debit|Finance investigation; do not ask the customer to pay again until duplicate-charge risk is checked|
|Duplicate debit|Compare transaction IDs and settlement status; route to Finance|
|Refund credit|Use the refund status and reference from the Payments System|
|Invoice|Retrieve from OMS/Billing after successful order confirmation|
|Billing correction|Verify order and billing record; route to Billing/Finance|



### **7.1 Payment failed but amount debited** 

Collect the order ID if one exists, transaction reference, amount, payment time and payment method. Check whether the gateway shows Success, Pending, Failed or Reversed. If the payment is Pending, explain that the status must settle before a final outcome can be confirmed. Do not promise an exact bank reversal time unless the payment system provides one. 

### **7.2 Duplicate debit or duplicate payment** 

Ask for the transaction references and compare them against the order and gateway records. If two successful captures exist for one order, raise a Finance case. If one transaction is only pending or reversed, explain the recorded status. Do not assume two SMS debit alerts represent two settled charges. 

### **7.3 Payment successful but order missing** 

Check OMS and payment gateway records. If payment succeeded but no order was created, route to Finance and Order Operations for reconciliation. Do not ask the customer to place another order until the duplicate-order/duplicate-debit risk is assessed. 

### **7.4 Refund status and bank credit** 

Use the Payments System as the source of truth for refund initiation and completion. A completed gateway refund may take additional time to appear in the customer's bank account. Provide the approved refund reference. If the refund is failed or overdue, escalate to Finance. 

Version 2.0  •  Page 10 



<!-- PAGE: 11 -->
CRACKERS | CUSTOMER SUPPORT KNOWLEDGE BASE 

### **7.5 Invoice and tax details** 

Retrieve invoices through the account order history or approved Billing workflow. For incorrect invoice details, verify what was captured at checkout and whether correction is permitted. Agents must not edit tax identifiers, invoice amounts or issued documents outside the authorized billing process. 

### **7.6 Security of payment information** 

Never request or record full card numbers, CVV, UPI PIN, banking password, OTP or wallet credentials. If a customer sends such information, do not repeat it in the ticket; redact or handle it under the approved data-protection procedure. 

## **8. Website, App and Technical Support** 

Technical Support should isolate the issue, collect reproducible details and distinguish a customer-device problem from a service-side incident. General troubleshooting is guidance, not proof that a Crackers system has a particular defect. 

|**Issue**|**Initial troubleshooting**|
|---|---|
|App not opening|Restart app/device, check connectivity, update app, retry|
|Website not loading|Check connectivity, refresh, try private window and another supported browser|
|Login/session error|Sign out, close browser/app, clear Crackers site cookies/cache, sign in again|
|OTP issue|Verify registered contact, wait 60 seconds, check spam/SMS blocking, request one fresh OTP|
|Checkout failure|Check cart, address, serviceability and payment status before retrying|
|App crash|Record app version, OS/device, crash time and reproduction steps|



### **8.1 Minimum diagnostic information** 

Capture the exact error text, timestamp with timezone, affected feature, steps to reproduce, expected versus actual result, device model, operating system, browser/app version, network type and whether the issue occurs on another device or network. Request screenshots or screen recordings only when they do not expose passwords, OTPs, payment credentials or unrelated personal information. 

### **8.2 Browser and session problems** 

For website issues, ask the customer to use an updated supported browser, open a private window, clear site-specific cookies/cache and retry. If the issue persists across browsers or devices, capture the result and escalate to Technical Support. Do not ask the customer to disable security software or install untrusted tools. 

### **8.3 App installation and update** 

Guide customers to the official app store listing. Check the minimum supported OS and current app version from the release information. If an update is unavailable in the customer's store region, do not provide unofficial APKs or installation files. 

### **8.4 Checkout and cart errors** 

Check product availability, variant, quantity, address serviceability, coupon conditions and payment status. If the customer sees a debit, follow Section 7 before asking them to retry payment. Capture the cart/order reference and exact error. 

### **8.5 Suspected service outage** 

Compare reports across customers, devices and networks. If multiple users report the same failure, create or link an incident and notify the Technical Lead. Agents should communicate only the approved incident status and next update time. Never invent a restoration estimate. 

Version 2.0  •  Page 11 



<!-- PAGE: 12 -->
CRACKERS | CUSTOMER SUPPORT KNOWLEDGE BASE 

### **8.6 Technical escalation** 

Escalate reproducible defects, repeated failures after basic troubleshooting, data inconsistency, checkout/payment integration errors and suspected service-wide incidents. Include diagnostic evidence and actions already attempted. Do not expose internal logs, stack traces, credentials or infrastructure details to customers. 

## **9. General Inquiries, Complaints and Customer Communication** 

Use this section for questions that do not fit a specific operational workflow, including policies, contact details, feedback and service complaints. 

### **9.1 General product or service questions** 

Answer from the relevant product, order, shipping or policy section. If the answer depends on a live order, price, stock level, delivery estimate or payment state, check the authoritative system. If no reliable source is available, say that the detail needs confirmation. 

### **9.2 Complaint handling** 

Acknowledge the customer's concern without arguing or assigning blame. Restate the issue, confirm the desired outcome, explain the action being taken and provide a realistic update time. Record prior contacts and any commitments already made. 

### **9.3 Repeated contact or unresolved complaint** 

Review the complete ticket history before asking the customer to repeat information. Link duplicate tickets to the active case. If the customer has contacted support repeatedly without progress, route to a Team Lead for ownership review. 

### **9.4 Service recovery and goodwill** 

Agents must not promise cash compensation, vouchers, free products, fee waivers or policy exceptions unless an approved tool or authorized Team Lead confirms the offer. Record the reason and approval reference for any goodwill adjustment. 

### **9.5 Communication standards** 

Use clear, concise and respectful language. Avoid blaming the customer, carrier, bank or another team. Do not use absolute guarantees where a process depends on a third party. Separate confirmed facts from estimates and pending investigation. 

- Good: “The latest carrier scan was recorded yesterday at 6:20 PM. I have raised a logistics investigation and will update you by the next business day.” 

- Avoid: “Your parcel will definitely arrive tomorrow.” 

- Good: “The refund is marked as initiated. Banks generally take 5–7 business days after initiation to reflect the credit.” 

- Avoid: “The money is already in your account.” unless verified. 

## **10. Escalation, Ticket Handling, Security and Quality Controls** 

Escalation routes cases to the team authorized to investigate or decide them. The escalation target is an internal response/ownership target, not a promise that the customer issue will be fully resolved within that time. 

|**Issue category**|**Owner**|**Escalation target**|
|---|---|---|
|Delivery delay / missing shipment|Logistics Operations|Within 24 hours of qualifying delay|



Version 2.0  •  Page 12 



<!-- PAGE: 13 -->
CRACKERS | CUSTOMER SUPPORT KNOWLEDGE BASE 

|**Issue category**|**Owner**|**Escalation target**|
|---|---|---|
|Suspected lost parcel|Logistics Operations|After 48 hours without meaningful carrier<br>update|
|Refund overdue / payment error|Finance|Within 24 hours of escalation|
|App/website defect / repeated OTP failure|Technical Support|Within 48 hours|
|Product damage, defect or safety concern|Quality / Merchandising|Same business day; safety concern<br>prioritized immediately|
|Policy exception / repeated unresolved<br>complaint|Team Lead / Supervisor|Within 4 business hours|
|Account compromise / suspected fraud /<br>data privacy|Security and Risk|Immediate|
|Legal notice / media inquiry|Manager and Legal|Immediate; do not respond substantively<br>without authorization|



### **10.1 Ticket documentation** 

Every ticket should contain the customer identifier (masked where appropriate), order ID or transaction reference, issue category, concise problem statement, verification result, relevant timestamps, evidence, troubleshooting/actions taken, current status, assigned owner, next action and promised update time. 

### **10.2 Ticket status** 

Use New, In Progress, Waiting for Customer, Waiting for Internal Team, Resolved and Closed. A ticket should not be marked Resolved until the requested action is completed or the customer has received a clear outcome. Use Closed only after the resolution workflow and required documentation are complete. 

### **10.3 Escalation handoff** 

Before escalation, summarize the issue, facts verified, policy applied, evidence collected, steps already attempted, customer expectation, urgency and the specific decision or action required from the receiving team. Keep ownership clear; do not merely forward the conversation without context. 

### **10.4 Immediate security handling** 

Escalate suspected account takeover, unauthorized transactions, phishing, exposed credentials, privacy incidents or suspected fraud to Security and Risk immediately. Do not investigate beyond approved first-response steps, promise an outcome, or disclose internal security controls. Preserve relevant evidence according to internal procedures. 

### **10.5 Product safety and quality** 

Any report of injury, safety hazard, contamination, electrical/chemical risk or other potential harm must be prioritized and routed to Quality immediately. Do not minimize the report or recommend continued product use. Follow the approved safety incident procedure. 

### **10.6 Quality review and service metrics** 

Team Leads review a sample of tickets for accuracy, tone, verification, policy adherence, documentation and correct escalation. Suggested operational targets for this demonstration KB are: first contact resolution at least 75%; CSAT at least 90%; ticket reopen rate below 5%. These are internal performance targets, not customer-facing guarantees. 

### **10.7 Do not** 

Do not invent policy, claim a live action is complete without system confirmation, expose another customer's information, request authentication secrets, promise an unapproved refund/compensation, alter invoices manually, bypass identity verification or close an unresolved safety/security case. 

Version 2.0  •  Page 13 



<!-- PAGE: 14 -->
CRACKERS | CUSTOMER SUPPORT KNOWLEDGE BASE 

## **Appendix A. Source-of-Truth Map** 

The static knowledge base is not a substitute for operational systems. Retrieve live facts from the designated source. 

|**Information**|**Authoritative source**|
|---|---|
|Customer profile and verification state|Customer Account System|
|Order ID, items, quantities, order status, cancellation<br>eligibility, invoice link|Order Management System (OMS)|
|Current price, discount, stock, serviceability and coupon<br>eligibility|Catalogue / Pricing / Inventory / Checkout services|
|Tracking number, carrier scans, delivery attempts, current<br>location, EDD|Logistics System|
|Return request, pickup, warehouse receipt, inspection and<br>exchange status|Returns Management System|
|Payment capture, transaction status, refund initiation,<br>refund reference|Payment Gateway / Payments System|
|Published product and company policies|This knowledge base and approved policy updates|
|Service outage and incident status|Technical incident management system|



## **Appendix B. Suggested RAG Metadata** 

For chunk-level retrieval, preserve enough metadata to filter, cite and update content without confusing source documents with derived chunks. 

|**Field**|**Suggested type**|**Purpose**|
|---|---|---|
|chunk_id|Edm.String (key)|Stable unique identifier for a chunk|
|document_id|Edm.String|Stable source document identifier|
|document_title|Edm.String|Human-readable source title|
|domain|Edm.String|Accounts, Orders, Products, Shipping, Returns, Payments,<br>Technical, General, Escalation|
|section|Edm.String|Top-level section name|
|subsection|Edm.String|Specific procedure or policy|
|content|Edm.String|Chunk text used for keyword search and evidence|
|content_vector|Collection(Edm.Single)|Embedding vector for semantic similarity|
|page_number|Edm.Int32|Original PDF page number, if available|
|chunk_sequence|Edm.Int32|Chunk order within source document|
|version|Edm.String|Source policy/document version|
|effective_date|Edm.DateTimeOffset|Date the policy became effective|
|last_reviewed|Edm.DateTimeOffset|Last content review date|
|is_active|Edm.Boolean|Supports filtering obsolete policy chunks|
|source_uri|Edm.String|Stable source document location|



Version 2.0  •  Page 14 



<!-- PAGE: 15 -->
CRACKERS | CUSTOMER SUPPORT KNOWLEDGE BASE 

## **Appendix C. Retrieval and Answering Rules** 

- Retrieve by customer intent and relevant domain; use hybrid retrieval when both exact policy terms and semantic matching matter. 

- Keep policy chunks focused: one procedure, rule set or closely related FAQ per chunk. Preserve section headings and source metadata. 

- Treat retrieval scores as ranking signals, not calibrated probabilities of correctness. 

- Distinguish relevance (does this chunk concern the question?) from applicability (does this rule apply to this customer's product/order/status?). 

- If multiple policy versions appear, prefer the active effective version and exclude superseded content. 

- Use live system lookups for dynamic facts. Static KB text must not be used to fabricate order status, stock, price, payment or shipment details. 

- When evidence is incomplete, state what is known, identify what needs verification and route the case when required. Do not fill policy gaps with plausible-sounding rules. 

- Keep customer-facing responses separate from internal reasoning, diagnostic notes, retrieved evidence and escalation instructions. 

## **Appendix D. Document Change Log** 

|**Version**|**Date**|**Change**|
|---|---|---|
|1.0|Earlier baseline|Initial help-desk handbook with placeholder values and broad support topics.|
|2.0|17 November 2026|Consolidated complete domain-based KB; replaced demonstration placeholders with<br>consistent fictional policies, workflows, escalation ownership and RAG guidance.|



End of document 

Version 2.0  •  Page 15 

