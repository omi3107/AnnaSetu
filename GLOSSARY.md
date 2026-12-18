# AnnaSetu

AnnaSetu ("food bridge") moves safe surplus food from donors to verified organizations that feed people, before the food spoils. Use these exact words in code, docs and UI copy.

## People and organizations

**Donor**:
A licensed food business or institution that lists surplus food. Every Donor has a Donor Type.
_Avoid_: Giver, supplier, user

**Donor Type**:
The kind of Donor: Caterer, Venue, Function Organizer, Religious Place, Party Organizer, or Restaurant/Hotel. The list is configurable.
_Avoid_: Donor category, donor role

**Licensed Caterer**:
The FSSAI-licensed kitchen that cooked the food, named on a Listing when the Donor has no FSSAI number of its own (Function Organizer, Religious Place).
_Avoid_: Cook, vendor

**Organization**:
A verified legal entity that receives food, such as an NGO, shelter operator, food bank, community kitchen or government night shelter.
_Avoid_: NGO (an NGO is one kind of Organization), receiver, charity

**Site**:
A physical place run by an Organization where food is served, such as a night shelter or community kitchen.
_Avoid_: Shelter, kitchen, centre, location

**Sensitive Site**:
A Site serving women, families or children, whose exact address is hidden until a Volunteer Claims Plates going to it.
_Avoid_: Private site, hidden site

**Org Admin**:
The person who manages an Organization: its Sites, members and Volunteers.
_Avoid_: NGO admin, manager

**Site In-charge**:
The person responsible for one Site: its Headcount, accepting or rejecting Offers, and confirming Delivery.
_Avoid_: Shelter manager, site admin, receiver

**Volunteer**:
A member of an Organization who picks up food and delivers it to a Site.
_Avoid_: Driver, rider, delivery partner

**Platform Admin**:
An AnnaSetu staff member who verifies Organizations and handles support.
_Avoid_: Admin (ambiguous), superuser

**Verification Status**:
Where an Organization stands with the Platform Admin: Pending, Verified or Suspended.
_Avoid_: Approval state

**Availability**:
Whether a Volunteer is on duty and can receive Job alerts.
_Avoid_: Online, active

## Food and listing

**Listing**:
One Donor's offer of surplus food from one place at one time: its Dishes, Plates, Cooked Time, Holding State, photos and pickup window.
_Avoid_: Donation, post, batch, order

**Dish**:
One food item in a Listing, such as dal or rice.
_Avoid_: Item, menu item

**Food Category**:
A safety-relevant class of Dish, such as gravy, dairy, rice, sweets, cut fruit or meat.
_Avoid_: Food type (ambiguous with Diet)

**Indivisible Dish**:
A Dish that can't be divided before pickup, such as one handi of kheer. It still goes to every Site, divided at pickup by Plate ratio.
_Avoid_: Whole dish, single container

**Diet**:
Veg, Non-veg or Jain; set per Dish and accepted per Site.
_Avoid_: Food type, preference

**Plate**:
The unit of quantity: food for one person's meal. Other units (kg, litres, "1 handi") are converted to Plates.
_Avoid_: Portion, serving, meal (as a unit)

**Cooked Time**:
When the food finished cooking. Missing Cooked Time is treated as the worst case.
_Avoid_: Prep time, made at

**Holding State**:
How the food is being kept right now: Hot, Room Temperature or Chilled. Judged by people, not measured in °C.
_Avoid_: Temperature, warm, cold

**Speak-to-List**:
Creating a Listing by voice note (Hindi, English or Hinglish) plus photos, with AI filling the form and asking Follow-up Questions.
_Avoid_: Voice listing, voice order

**Turn**:
One Donor input while listing (a voice note or typed text) and what the system fills in from it. A Listing may take up to four Turns: the first plus three Follow-up answers.
_Avoid_: Message, round-trip

**Follow-up Question**:
A question the system asks the Donor, by voice or text, about a missing or unclear detail in a Listing.
_Avoid_: Prompt, clarification

**FSSAI Label**:
The label generated for each Listing with food name, source, date of preparation, last date of consumption and Diet.
_Avoid_: Tag, sticker

## Food safety

**High-risk Food Category**:
A Food Category that spoils fast at room temperature, such as gravy, dal, rice or dairy. It gets a shorter limit in the Safety Rules.
_Avoid_: Perishable, dangerous food

**Discard List**:
The Dishes FSSAI says must never be donated, such as cut fruit or scrambled egg. Food with such a Dish gets an Unsafe Verdict.
_Avoid_: Banned list, blacklist

**Reassessment**:
Running the Safety Rules again when a Volunteer judges the Holding State at pickup. It can only make Safe-until earlier.
_Avoid_: Recheck, re-verdict

**Safety Rules**:
The versioned set of time and temperature rules, based on FSSAI regulations, used to judge food. Each judgement records its Rules Version.
_Avoid_: Policy, logic

**Verdict**:
The Safety Rules' judgement of food: Safe, Caution or Unsafe, always with Reasons. A Verdict never blocks anything.
_Avoid_: Status, risk level, score

**Reason**:
A plain-language explanation attached to a Verdict or a Decision, such as "Cooked time missing: assumed worst case".
_Avoid_: Warning, note

**Safe-until**:
The latest time the food should be served, set by the Safety Rules from the riskiest Dish.
_Avoid_: Expiry, use-by, serve-by, deadline

**Spoilage Clock**:
The countdown from now to Safe-until, shown to everyone on the Job.
_Avoid_: Timer, countdown

**Expired**:
Food whose Safe-until has passed. A warning on the food, not a state; it never blocks anything.
_Avoid_: Spoiled, stale

**Decision**:
A person's explicit "I accept" or "I reject", with a Reason, at a step where food changes hands. Everyone on the Job is notified.
_Avoid_: Approval, override, confirmation

**Pickup Checklist**:
The questions a Volunteer answers at pickup (look, smell, packaging, Holding State, Diets kept apart) before making a Decision.
_Avoid_: Inspection form, QC

**Split Proof**:
The photo a Volunteer uploads after dividing an Indivisible Dish at pickup.
_Avoid_: Split photo, evidence

**Discard**:
Recording that food is thrown away instead of served, with a Reason.
_Avoid_: Dispose, waste, delete

**Audit Log**:
The permanent record of every step, Verdict and Decision: who, when, photos, checklist answers and Rules Version.
_Avoid_: History, activity feed

## Matching and delivery

**Meal Service**:
One meal a Site serves, with its time window, such as Lunch 12:00–15:00 or Dinner 19:00–01:00. A Meal Service belongs to the date it starts.
_Avoid_: Shift, slot, sitting

**Headcount**:
The number of people a Site expects to feed at one Meal Service.
_Avoid_: Capacity, occupancy

**Need**:
A Site's Headcount for a Meal Service minus Plates already delivered for it. Without that Headcount, an estimated Need from the Site's capacity is used.
_Avoid_: Demand, gap

**Match Score**:
The number that ranks Sites for a Listing, from Need, time margin, travel time, Volunteers ready, fairness and Reliability Score.
_Avoid_: Rank, priority

**Match Reason**:
The short "why this match" text shown with each Offer, such as "3.2 km, 80 waiting, 2 h to spare".
_Avoid_: Explanation, justification

**Share**:
The part of a Listing (Dishes and Plates) offered to one Site. One Share per Offer; a Listing that is not split has one Share.
_Avoid_: Split, leg, portion, allocation

**Reply Window**:
How long a Site In-charge has to decide on an Offer. It shrinks as Safe-until gets close.
_Avoid_: Timeout, deadline

**Expected Arrival**:
When the food should reach the Site: from the pickup estimate before a Volunteer is assigned, and from the Volunteer's live location after.
_Avoid_: ETA (in UI copy), arrival time

**Top-up Offer**:
An Offer of a small leftover amount (under the minimum Share) to a Site that already accepted a Share of the same Listing.
_Avoid_: Extra, bonus share

**Claim**:
A Volunteer taking a number of Plates from an accepted Share to carry. Each Claim creates one Job.
_Avoid_: Booking, pick (as a noun)

**Offer**:
A proposal of a Share to one Site, waiting for the Site In-charge's Decision within the Reply Window.
_Avoid_: Request, match, proposal

**Job**:
One Volunteer carrying the Plates they Claimed from one accepted Share, from the Donor's pickup point to the Site. A large Share has several Jobs.
_Avoid_: Task, trip, order, delivery

**Hand-over**:
The Volunteer's record, with a photo, that food was given to the Site. Not yet a Delivery.
_Avoid_: Drop-off, delivered (before confirmation)

**Delivery**:
The Site In-charge's confirmation that a Job's food arrived. Only confirmed Deliveries count in Impact.

**Site Outcome**:
What the Site did with delivered food: Served or Discarded.
_Avoid_: Result, usage
_Avoid_: Drop, receipt, completion

**Live Tracking**:
Showing a Volunteer's position on the map while they are on a Job, and only then.
_Avoid_: GPS, live location sharing

**Escalation**:
An automatic next step when something stalls (no reply, Spoilage Clock running low), following a fixed Escalation Ladder.
_Avoid_: Reminder, retry, fallback

**Escalation Ladder**:
The ordered steps for one stall situation, such as remind → offer to next Sites → Donor decides.
_Avoid_: Escalation policy, chain

**Reliability Score**:
A number showing how dependable a Donor, Site or Volunteer has been, used in the Match Score.
_Avoid_: Trust score, rating

## Impact

**Meal Served**:
One Plate in a confirmed Delivery. The headline unit of Impact.
_Avoid_: Meal saved, meal rescued, food saved

**Impact**:
What AnnaSetu achieved, counted only from confirmed Deliveries.
_Avoid_: Stats, metrics

**Estimated kg**:
The weight of food in confirmed Deliveries, from the Donor's stated kg/litres or converted from Plates. Always shown as an estimate.
_Avoid_: Food saved, weight rescued

## Later (Designed only)

**Pre-Pledge**:
A Donor's advance notice, up to 10 days ahead, of expected surplus from a planned event.
_Avoid_: Booking, reservation

**Soft Reserve**:
A tentative hold on a Site's Need for a Pre-Pledge, released if the Donor reports nothing left.
_Avoid_: Booking, hold

**Complaint**:
A voice or text report of a problem with food or a Job, escalated if not opened in 48 hours.
_Avoid_: Ticket, issue, report
