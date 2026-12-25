---
type: adr
status: accepted
topic:
  - architecture
  - privacy
  - rendering
  - tracking
  - recipients
  - delivery
created: 2026-12-24
modified: 2026-12-25
source:
  - "Decided by the user, 2026-12-24 (points 1–7)"
  - "Design proposals of the same session, agreed by the user (points 8–12)"
  - "task-366 (needs-adr: dynamic and personalised links), of which this is the smallest useful part"
depends_on:
  - "[[ADR-154 — Erasure and Retention]]"
  - "[[ADR-166 — Inbound Machine Callers Are Authenticated Principals]]"
  - "[[ADR-183 — A Snapshot Freezes the Composition and Every Delivery Records What It Got]]"
  - "[[ADR-191 — Unsubscribe Is a Per-Message Token, a Confirm Page and One-Click]]"
  - "[[ADR-194 — Brand Profiles Carry an Email's Look, Texts and Legal Details]]"
  - "[[ADR-199 — Inline Personalisation Is a Brand's Expression Dictionary, Substituted After Escaping]]"
  - "[[ADR-205 — Web Push Is the First Push Provider, Taken In Server to Server and Expired Per Address]]"
---

## Status
Accepted

## Context

**A company's website wants to recognise a reader who arrives from an email or a push, without accounts.** For example, it wants to show what they have read or what comes next. The website may be the company's own site, or a program of its own beside the platform.

**The platform cannot do this today.** No link it sends says who it was sent to, except the unsubscribe link. [[ADR-199 — Inline Personalisation Is a Brand's Expression Dictionary, Substituted After Escaping]] point 9 keeps dictionary entries out of links and refuses a token in a link target or a url field. It leaves dynamic links to queue task-366. This record is the smallest useful part of that task. The rest stays open there: single-sign-on links, links built from transactional JSON, and who defines a dynamic link.

**The neighbouring patterns exist.**

- [[ADR-191 — Unsubscribe Is a Per-Message Token, a Confirm Page and One-Click]] point 2 puts a random, stored, meaningless code on each delivered message and looks everything up from the delivery execution. Opening the link writes nothing, because mail scanners open links by themselves.
- [[ADR-203 — Double Opt-In Is a Server-to-Server Signup, a Guest Entry and a Self-Confirming Page]] has a link that expires, on a clock each installation can adjust.

**What the code does today** (verified 2026-12-24).

- **Email links get query parameters at render, module by module.** `tag_links` and `tag_params` (`backend/app/rendering/tracking.py:33`, `:67`) are applied to a module's HTML (`backend/app/rendering/service.py:473-484`, and `:545-549` for a pair of columns). The legal footer is not a module, so its links are never touched.
- **Push links get none.** A push is a set of fields, and the frame render applies no link tagging to them (`backend/app/rendering/frame.py:375-383`).
- **The unsubscribe link is minted per execution and kept in the record.** `footer_for` mints it (`backend/app/subscriptions/service.py:54-66`), and the send stores the whole URL in the delivery record (`backend/app/delivery/service.py:1575-1576`).
- **A reconstruction compares hashes.** `artifact_hash` covers body, fields and envelope (`backend/app/rendering/frame.py:104-111`). It is stored at send (`backend/app/delivery/service.py:1583`) and compared with the rebuilt output in `reconstruct_delivery` (`:1705`). A code present in one and absent from the other would make them differ every time.
- **The clicked address is stored whole.** The Resend adapter copies the entire webhook payload, clicked URL included, into `event_data` (`backend/app/providers/adapters/resend.py:150`, `:163`). It is stored with the engagement event, or in quarantine when no delivery matches (`backend/app/providers/service.py:75-84`, `:107-116`).

**Options not taken.**

- *Building it in one company's own code* was not taken. It belongs in the platform, for every company.
- *Restricting a forwarded link technically* was not taken. Forwarding an email already lets someone else unsubscribe the reader, in every email system. A notice is enough (point 4).
- *A button to renew or invalidate a personal link* was considered and left out for now. It was judged too complex: a renewed code would also stop the links in older emails the reader still opens.

**No supersession.** No Accepted Decision is replaced. ADR-199 point 9 stands: the code is added at render, no text a user writes gains a token, and none becomes allowed in a link. How this record narrows the reading of [[ADR-183 — A Snapshot Freezes the Composition and Every Delivery Records What It Got]] is in the Notes.

## Decision

### Decided by the user, 2026-12-24

**1. The platform adds a personal code to links to the company's own website.**
The website can ask the platform which reader a code belongs to. This is part of the platform, for every company.

**2. All content links to the company's own website carry it, automatically, in email and push.**

- **Never links to other websites.**
- **Never imprint, privacy or unsubscribe links.**
- **The web address is set per brand.** It is the per-brand "website address" setting that [[ADR-203 — Double Opt-In Is a Server-to-Server Signup, a Guest Entry and a Self-Confirming Page]] point 8 already decided, not a second one.
- **A brand without a web address has the feature off,** and off is the default.

**3. The code recognises the reader for 30 days.**

- **30 days is the default of a per-installation setting.**
- **After that the link still opens the page,** as the public page.
- **The unsubscribe link stays separate and never expires** (ADR-191 point 2).

**4. A forwarded link is not restricted technically.**
A short notice makes people aware that the link is personal and opens their own history. Its wording and its place are not decided.

**5. A code ends early only by erasure.**
There is no renew or invalidate button for now. Erasure ([[ADR-154 — Erasure and Retention]], not built) must delete the codes.

**6. The code is kept out of the record of what was sent.**

- **The as-sent view shows the same links without the code, and says so.**
- **The code is stored only where it is looked up,** and deleted once expired.
- **The clicked address the email provider reports is stored without the code too.**

**7. Remembering the reader on the website after the first click is the website's responsibility.**
That includes any cookie and the consent for it. It is not the platform's.

### Proposed by the design, agreed by the user, 2026-12-24

**8. One random code per delivered message.**

- **It is meaningless by itself:** no name, no address, nothing to decode.
- **It is not signed,** for the reason ADR-191 point 2 gives: there is no key whose loss or rotation breaks links already sent.
- **It is a different code from the unsubscribe token.** Someone who sees a personal code, the website included, must not be able to unsubscribe the reader with it.

**9. The code answers with two things only, and only to an authenticated integration.**

- **The answer is the platform's recipient reference and the brand.** No name, no address, no history.
- **The caller is an integration** ([[ADR-166 — Inbound Machine Callers Are Authenticated Principals]]) with a narrow permission of its own.
- **The reader's browser never calls the platform.** The website's backend does, as in ADR-203 point 2 and [[ADR-205 — Web Push Is the First Push Provider, Taken In Server to Server and Expired Per Address]] point 1.

**10. Opening a page changes nothing by itself.**
Anything that writes needs a button press, because scanners open links.

**11. The website removes the code from the address bar at once.**
A copied address is then the public one. This is guidance to websites. The platform cannot enforce it.

**12. A device the website remembers is checked again with the platform.**
Otherwise an erasure in the platform would not reach a reader the website still recognises. How often is not proposed here.

## Consequences

### Positive

- **A website can recognise a reader without accounts or passwords,** from the click they already make.
- **It works the same for every company,** and is off for a brand until its web address is entered.
- **Managers do nothing per link,** and no text they write can carry personal data into a link.
- **A leaked code says little by itself.** Only an authenticated integration can turn it into a reader, and only while it lasts.
- **Links keep working after the code expires.** The reader gets the public page, not an error.
- **The as-sent record holds no working personal links,** so opening it does not hand anyone a reader's access.

### Negative

- **Whoever holds a link is taken for the reader, for up to 30 days.** A forwarded email opens the reader's own history to someone else. The notice makes people aware of this; it does not prevent it.
- **A forwarded click credits the wrong reader.** What a colleague reads through the link lands in the original reader's history on the website.
- **The email provider sees the code,** as it sees the unsubscribe link. It passes through the provider's sending and click tracking, and what the provider keeps is outside the platform's reach.
- **Reading behaviour on a website is personal data.** A legal check is needed before this is built. This record draws no legal conclusion.
- **The as-sent view differs from the sent message in this one detail.** The hash can no longer say that the rebuilt output is byte for byte what was sent, only that it is so apart from the code.
- **Every place that stores a clicked address must remove the code.** Each new provider adapter has to do the same, and one that forgets keeps codes in the event history.
- **Part of the protection is the website's.** Clearing the address bar, asking for consent and checking remembered devices again (points 7, 11 and 12) are outside the platform's control.
- **Erasure does not exist yet,** so for now nothing ends a code before it expires.

## Notes

- **Accepted by the user on 2026-12-24. Nothing is built.** The legal check and a final-design pass come before any code.
- **ADR-183 is narrowed in one detail, and carries a dated addendum of 2026-12-24 for it.** Its point 3 stores "a hash of the rendered output", and its point 4 compares that with the re-render. Here the hash is taken over the output without the code, on both sides. Everything else of its Decision stands, including that content is exact.
- **Where it would land.**
  - *Email:* beside `tag_links` and `tag_params`, which already reach only module links.
  - *Push:* a step of its own on the link field, because nothing tags push links today. One execution can reach several devices (ADR-205 point 4), and they would share one code.
  - *Clicks:* in `parse_webhook`, before the payload becomes `event_data`. That covers quarantined events too. The generic `POST /provider/events` stores what its caller sends, and needs the same care.
- **Legal links typed into a module need a check of their own.** The fixed legal footer is safe because it is not a module. A company can still put its imprint or privacy link into a footer module's link list ([[ADR-194 — Brand Profiles Carry an Email's Look, Texts and Legal Details]], addendum 2026-10-11 (fourth)). Point 2 excludes it, so adding the code has to recognise it.
- **Previews and test sends carry no code** under point 8, because they create no delivery execution (ADR-183, addendum 2026-10-13).
- **The code is not a platform credential.** ADR-166 point 3 bans an integration's secret from URLs. That stands: the integration still authenticates with its secret in a header, and a code alone opens nothing on the platform. For the website, though, holding the link is enough, which is the first Negative item.
- **ADR-154's documented variation needs attention.** Under its default, delivery executions go with the person, and a code stored there goes too. A company that keeps activity after an erasure must still delete the codes.
- **A reader with push and no email is recognised the same way.** The code belongs to the message and so to the recipient, not to a device or an address. [[ADR-167 — Anonymous Push Recipients Originate in the Source System]] already decides who that recipient is: a contact in the CRM whose only address is on push, never a shared anonymous contact. The intake for visitors the platform does not know yet is not built (task-430).
- **Two browsers of one unrecognised person are two recipients** until the CRM connects them (ADR-167 point 4). A website that recognises the reader when they allow push can name them, and the new browser then joins the same recipient ([[ADR-205 — Web Push Is the First Push Provider, Taken In Server to Server and Expired Per Address]] point 1). That call takes the CRM id or the email, which speaks for the CRM id as the "recipient reference" of point 9.
- **A company's own identifier in a link is a different need, and not part of this.** A company may need, for example, its CRM id in a footer link so that its own system can log an unsubscribe. ADR-199 point 9 still refuses that. The user, 2026-12-24: it can become a necessity for a company, but it is company-specific work and not part of the starter package. It stays with task-366. For logging unsubscribes, relaying the platform's own opt-out to the CRM (task-135) may remove the need.
- **Click credit is unchanged.** [[ADR-182 — A Click Credits Content Only When the Link Names It]] still decides it by the content the link names. The personal code plays no part in it.
- **Not decided here.**
  - The notice's wording and place (point 4).
  - Whether personal links need an off switch of their own. The website address also serves the double opt-in redirect (ADR-203 point 8), so a brand that enters it for that would switch personal links on as well. Nothing in the code holds the setting yet.
  - What counts as the company's own website: the exact host, or its subdomains too.
  - When the 30 days start. Counting from the send is the natural reading.
  - Whether transactional messages carry the code. Point 2 says all content links and names no exception.
  - Which identifier the "recipient reference" is, and the permission's name.
  - Where the website gets a reader's history. The lookup does not return it.
- **No decision-log entry.** `docs/playbook-strategy.md` §5 has no entry for this decision. The reasoning is from the 2026-12-24 session.

## Addendum 2026-12-25 — a switch of its own, and what happens to a copied link

Decided by the user on 2026-12-25, when the open decision tasks were gone through one by one. Both questions came from an architecture review by Codex (queue note doc-45).

**1. Personal links have a switch of their own per brand, off by default.** They need the website address and the switch. This narrows point 2, under which the address alone turned the feature on. The same address serves the double opt-in redirect ([[ADR-203 — Double Opt-In Is a Server-to-Server Signup, a Guest Entry and a Self-Confirming Page]] point 8), so an upgrade could otherwise have started sending personal codes without anyone choosing it.

**2. A copied link stays the person's own risk.** Points 4 and 11 already say how: a notice makes people aware, and the website removes the code from the address bar. The user added that a reader whose mail program fails to open a link must be able to paste it into a browser. So nothing is refused.

**3. The platform removes a code where it can see one.** This is about a link pasted into the platform's own content, for example by a manager who copied it from an email they received. The user: *"If possible you can remove the code"*. It is best effort:

- **It does not touch a link in a received email or in a browser.**
- **It may miss a link wrapped by the provider's click tracking,** because the code is then not visible in the address.

**Proposed by the session, not confirmed by the user:** the code's parameter name is reserved, and a brand's own further link parameters may not use it, as `nl_content` is refused there today.

Nothing else in this record changes, and nothing is built.

## Related ADRs

### Depends On
- [[ADR-154 — Erasure and Retention]] — erasure must delete the codes.
- [[ADR-166 — Inbound Machine Callers Are Authenticated Principals]] — the integration that asks who a code belongs to.
- [[ADR-183 — A Snapshot Freezes the Composition and Every Delivery Records What It Got]] — the as-sent record and its hash, which leave the code out.
- [[ADR-191 — Unsubscribe Is a Per-Message Token, a Confirm Page and One-Click]] — the per-message code pattern, and the separate unsubscribe link.
- [[ADR-194 — Brand Profiles Carry an Email's Look, Texts and Legal Details]] — link parameters added at render to content links, never to the legal ones.
- [[ADR-199 — Inline Personalisation Is a Brand's Expression Dictionary, Substituted After Escaping]] — point 9, which keeps entries out of links and stays as it is.
- [[ADR-205 — Web Push Is the First Push Provider, Taken In Server to Server and Expired Per Address]] — push delivery, and one execution across several devices.

### Related
- [[ADR-167 — Anonymous Push Recipients Originate in the Source System]] — who a push-only reader is.
- [[ADR-182 — A Click Credits Content Only When the Link Names It]] — the other parameter a link carries.
- [[ADR-203 — Double Opt-In Is a Server-to-Server Signup, a Guest Entry and a Self-Confirming Page]] — the expiring link, the server-to-server pattern and the per-brand website address.
