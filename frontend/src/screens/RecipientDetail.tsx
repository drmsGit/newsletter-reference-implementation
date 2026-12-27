import { Fragment } from 'react'
import { Link, useParams, useSearchParams } from 'react-router'

import { useRecipientActivity, useRecipientGroups, useSettings } from '../api/resources'
import Choice from '../components/Choice'
import ScreenState from '../components/ScreenState'
import { formatDate } from './Campaigns'

type Activity = NonNullable<ReturnType<typeof useRecipientActivity>['data']>
type Delivery = Activity['deliveries'][number]
type Group = NonNullable<ReturnType<typeof useRecipientGroups>['data']>['items'][number]

/**
 * One person: why did they get this (task-292; Manager Workflow interview
 * Q4.5). Their consent, which audiences they are in and why, and per mail what
 * was chosen for them, why, and what they did with it (task-440.3), from the
 * working brand. **Read-only, with a
 * planned end of life**: the CRM owns the person (ADR-120) and a projection
 * that can be edited is a second source of truth (ADR-126); this page exists
 * because the reasoning lives here, until a CRM can receive it.
 */
export default function RecipientDetail() {
  const { id } = useParams()
  const activity = useRecipientActivity(Number(id))
  return (
    // Column 3 of the recipients (task-372, render 38).
    <div className="detail">
      <div className="detail-scroll">
        <ScreenState query={activity}>{activity.data && <Person activity={activity.data} />}</ScreenState>
      </div>
    </div>
  )
}

function Person({ activity: a }: { activity: Activity }) {
  return (
    <>
      <div className="detail-head">
        <h2>{a.external_id}</h2>
        <p className="muted">
          Read-only: the CRM owns this person. This page shows why they were chosen and what they were sent.
        </p>
        <dl className="fact-list">
          <Fact name="Address">
            {a.addresses.length === 0 && <span className="muted">None</span>}
            {a.addresses.map((address, i) => (
              <div key={i}>
                {/* An email is readable; a push token is one long random line. */}
                {address.channel === 'email' ? address.value : `A device for ${address.channel}`}
                {address.status !== 'active' && <span className="muted"> · {address.status}, not used</span>}
              </div>
            ))}
          </Fact>
          <Fact name="Language">{a.language ?? <span className="muted">Not known</span>}</Fact>
          <Fact name="Status">{a.status}</Fact>
        </dl>
      </div>
      <Section title="What they were sent" note="By this brand, newest first: through which audience, what was chosen for them and why, and what they did with it.">
        {a.deliveries.length === 0 ? (
          <p className="muted">Nothing sent yet.</p>
        ) : (
          a.deliveries.map((d) => <Mail key={d.id} delivery={d} />)
        )}
        {a.deliveries.some((d) => (d.events as Event[]).some((e) => e.event_type === 'open')) && (
          <p className="muted">“Opened” can also be a mail program loading the images by itself.</p>
        )}
      </Section>
      <Section title="Consent" note="This brand, per channel and purpose.">
        <Table label="Consent" columns={['Channel', 'Purpose', 'Status', 'Source', 'Recorded']}>
          {a.consent_grid.map((cell) => {
            const c = cell as { channel: string; purpose: string; status: string | null; source?: string | null;
              recorded_at?: string | null }
            return (
              <tr key={`${c.channel}-${c.purpose}`}>
                <th scope="row">{c.channel}</th>
                <td>{c.purpose}</td>
                <td>{c.status ?? 'Not asked'}</td>
                <td className="muted">{c.source ?? ''}</td>
                <td className="muted">{c.recorded_at ? formatDate(c.recorded_at) : ''}</td>
              </tr>
            )
          })}
        </Table>
      </Section>
      <Groups recipientId={a.recipient_id} />
      <Section title="Interests" note="Their interest profile, one per person across brands.">
        {a.preferences.length === 0 ? (
          <p className="muted">No interests recorded.</p>
        ) : (
          <Table label="Interests" columns={['Category', 'Score']}>
            {a.preferences.map((p) => (
              <tr key={p.category_id}>
                <th scope="row">{p.category_name}</th>
                <td className="num">{p.score}</td>
              </tr>
            ))}
          </Table>
        )}
      </Section>
      <Section title="Consent history" note="Every brand, each event labelled with its brand.">
        <Table label="Consent history" columns={['Brand', 'Channel', 'Purpose', 'Status', 'Reason', 'Source', 'Recorded']}>
          {a.consent_history.map((e, i) => (
            <tr key={i}>
              <th scope="row">{e.brand_name ?? `Brand ${e.brand_id}`}</th>
              <td>{e.channel}</td>
              <td>{e.purpose}</td>
              <td>{e.status}</td>
              <td className="muted">{e.reason ? (OPT_OUT[e.reason] ?? e.reason) : ''}</td>
              <td className="muted">{e.source ?? ''}</td>
              <td className="muted">{formatDate(e.created_at)}</td>
            </tr>
          ))}
        </Table>
      </Section>
    </>
  )
}

type Event = {
  event_type: string
  occurred_at: string
  content_title?: string | null
  contributions: { category_name: string; base_weight: number }[]
}

/** The fixed list of ADR-208 point 3, as far as an opt-out carries it. */
const OPT_OUT: Record<string, string> = {
  unsubscribed: 'Unsubscribed',
  bounced: 'Address bounced',
  complained: 'Marked as spam',
  source_block: 'Blocked by the source',
  fatigue: 'Too many messages',
  cycle: 'In another cycle',
  paused_by_person: 'Paused by the person',
  manual: 'By hand',
  other: 'Other',
}

const STATUS: Record<string, string> = {
  created: 'Not sent yet',
  sending: 'Being sent',
  sent: 'Sent',
  failed: 'Not sent: it failed',
  excluded: 'Not sent',
  uncertain: 'Not known whether it arrived',
}

const DID: Record<string, string> = {
  delivered: 'Delivered',
  open: 'Opened',
  click: 'Clicked',
  bounce: 'Bounced',
  complaint: 'Marked as spam',
}

function Fact({ name, children }: { name: string; children: React.ReactNode }) {
  return (
    <div className="fact">
      <dt>{name}</dt>
      <dd>{children}</dd>
    </div>
  )
}

/** One mail or notification: how it came to them, and what it led to. */
function Mail({ delivery: d }: { delivery: Delivery }) {
  const done = whatTheyDid(d.events as Event[])
  return (
    <article aria-label={d.send_instance_name}>
      <h4 className="row-title">
        <Link to={`/deliveries/${d.send_instance_id}`}>{d.send_instance_name}</Link>
      </h4>
      <p className="muted">
        {STATUS[d.status] ?? d.status} · {d.channel} · {formatDate(d.sent_at ?? d.created_at)}
        {d.exclusion_reason && <> · because: {d.exclusion_reason}</>}
      </p>
      {d.audience_group_id != null && (
        <p>
          Through the audience <Link to={`/audiences/${d.audience_group_id}`}>{d.audience_group_name}</Link>
        </p>
      )}
      {/* One line per reason: most mails pick everything for the same one. */}
      {[...new Set((d.choices ?? []).map((c) => c.why))].map((why) => (
        <p key={why ?? ''}>
          Chosen for them:{' '}
          {(d.choices ?? []).filter((c) => c.why === why).map((c, i) => (
            <Fragment key={i}>
              {i > 0 && ' · '}
              <Link to={`/content/${c.content_record_id}`}>{c.content_title}</Link>
            </Fragment>
          ))}
          {why && <span className="muted section-why">{why}</span>}
        </p>
      ))}
      {done.map((line) => (
        <p key={line.what}>
          {line.what}
          {line.times > 1 && ` ${line.times} times`}
          <span className="muted"> · {formatDate(line.first)}</span>
          {line.raised.length > 0 && <> · raised their interest in {line.raised.join(', ')}</>}
        </p>
      ))}
    </article>
  )
}

/**
 * The events of one mail, oldest first, the same thing done twice as one line.
 * An event that taught nothing says so by leaving the interest out.
 */
function whatTheyDid(events: Event[]) {
  const lines = new Map<string, { what: string; times: number; first: string; raised: string[] }>()
  for (const e of [...events].reverse()) {
    const what = (DID[e.event_type] ?? e.event_type) + (e.content_title ? ` “${e.content_title}”` : '')
    const line = lines.get(what) ?? { what, times: 0, first: e.occurred_at, raised: [] }
    line.times += 1
    for (const c of e.contributions)
      if (c.base_weight > 0 && !line.raised.includes(c.category_name)) line.raised.push(c.category_name)
    lines.set(what, line)
  }
  return [...lines.values()]
}

/**
 * A table as render 38 draws it, without a header row: its column headers are
 * there for a screen reader only, and the first cell of each row names it
 * (task-392 item 17).
 */
function Table({ label, columns, children }: { label: string; columns: string[]; children: React.ReactNode }) {
  return (
    <table aria-label={label}>
      <thead className="sr-only">
        <tr>
          {columns.map((c) => (
            <th key={c} scope="col">{c}</th>
          ))}
        </tr>
      </thead>
      <tbody>{children}</tbody>
    </table>
  )
}

/** A part of the page: its title and what it covers on the ground, its rows in a card. */
function Section({ title, note, children }: { title: string; note: string; children: React.ReactNode }) {
  const id = `section-${title.toLowerCase().replace(/\W+/g, '-')}`
  return (
    <section aria-labelledby={id} className="detail-section person-section">
      <div>
        <h3 id={id} className="group-title">
          {title}
        </h3>
        <p className="muted section-note">{note}</p>
      </div>
      <div className="group card-rows">{children}</div>
    </section>
  )
}

const REASON: Record<string, (label: string | null | undefined) => string> = {
  rule: (label) => `Matched rule “${label}”`,
  pinned: () => 'Added by hand',
  excluded: (label) => `Removed by exclusion “${label}”`,
  not_agreed: (label) => `Not agreed to ${label}`,
}

/**
 * Which audiences they are in on one channel, and why (task-214). Worked out
 * for this person now, never stored; the channel is chosen as on the audience
 * screen — there is no channel-less answer (ADR-176 point 5).
 */
function Groups({ recipientId }: { recipientId: number }) {
  const [params, setParams] = useSearchParams()
  const settings = useSettings()
  const channels = (settings.data?.channels ?? []).filter((c) => c.available).map((c) => c.name)
  const channel = params.get('channel') ?? channels[0] ?? 'email'
  const groups = useRecipientGroups(recipientId, channel)
  return (
    <Section title="Audience groups" note="The groups that touch them, and why they are in or out.">
      {channels.length > 1 && (
        <div>
          <Choice
            label="Channel"
            options={channels.map((c) => ({ id: c, name: c }))}
            selected={channel}
            onChange={(next) => {
              const updated = new URLSearchParams(params)
              updated.set('channel', next)
              setParams(updated)
            }}
          />
        </div>
      )}
      <ScreenState query={groups}>
        {groups.data && groups.data.items.length === 0 ? (
          <p className="muted">No audience group touches them on {channel}.</p>
        ) : (
          <Table label="Audience groups" columns={['Group', 'In or out', 'Why']}>
            {groups.data?.items.map((g: Group) => (
              <tr key={g.group_id}>
                <th scope="row"><Link to={`/audiences/${g.group_id}`}>{g.group_name}</Link></th>
                <td>{g.member ? 'In' : 'Out'}</td>
                <td>{g.reasons.map((r) => (REASON[r.kind] ?? (() => r.kind))(r.label)).join(' · ')}</td>
              </tr>
            ))}
          </Table>
        )}
      </ScreenState>
      <p className="muted">As of now: a send works this out again when it goes out.</p>
    </Section>
  )
}
