import { useState } from 'react'
import { Button, Label, ProgressBar } from 'react-aria-components'

import { useContinueDelivery, useStopDelivery } from '../api/resources'
import { HttpError } from '../api/session'
import { duration, howFar, isUnderWay, type Counted } from './sendStatus'

/** How far a send under way is, as the server counts it (task-127.5). */
function Progress({ send }: { send: Counted }) {
  const far = howFar(send)
  if (!far || far.of === 0) return null
  const left = far.of - far.done
  const said = `${far.done.toLocaleString()} of ${far.of.toLocaleString()}`
  return (
    <ProgressBar className="send-progress" value={far.done} maxValue={far.of} valueLabel={`${said} people`}>
      {({ percentage, valueText }) => (
        <>
          <Label>Progress</Label>
          <span>{valueText}</span>
          <span className="send-progress-track" aria-hidden="true">
            <span className="send-progress-fill" style={{ width: `${percentage}%` }} />
          </span>
          {send.send_speed != null && left > 0 && (
            // Not a forecast: other sends share the speed.
            <span className="send-progress-note muted">
              About {duration(left, send.send_speed)} left at your highest speed.
            </span>
          )}
        </>
      )}
    </ProgressBar>
  )
}

/**
 * A send that was started: how far it is, and stopping it, or continuing a
 * stopped one (ADR-213 point 8). `framed` where it is not in a card already.
 */
export function SendProgress({ id, send, framed = false }: { id: number; send: Counted; framed?: boolean }) {
  const { status } = send
  const stop = useStopDelivery(id)
  const goOn = useContinueDelivery(id)
  // Continue appears where Stop was, so a double click on Stop must not start
  // the send again: continuing asks once.
  const [asking, setAsking] = useState(false)
  const stopped = status === 'stopped'
  if (!stopped && !isUnderWay(status)) return null
  const action = stopped ? goOn : stop
  return (
    <section aria-label="Progress of the send" className={framed ? 'group group-body' : undefined}>
      <Progress send={send} />
      <p>
        {stopped
          ? 'Continuing checks the audience and consent again, and leaves out everyone already mailed. The content stays as it was; for a corrected email, plan a new send.'
          : status === 'stopping'
            ? 'Stopping: the emails being handed over right now still go out. If this takes more than a few minutes, stop it again.'
            : 'Stopping lets the emails being handed over right now go out, then nothing more. You can continue later.'}
      </p>
      {stopped && asking ? (
        <p className="btnrow">
          <Button onPress={() => setAsking(false)}>Not now</Button>
          <Button
            onPress={() => {
              setAsking(false)
              action.mutate()
            }}
          >
            Yes, mail everyone who is left
          </Button>
        </p>
      ) : (
        <Button onPress={() => (stopped ? setAsking(true) : action.mutate())} isDisabled={action.isPending}>
          {stopped ? 'Continue this send' : status === 'stopping' ? 'Stop again' : 'Stop this send'}
        </Button>
      )}
      {action.isError && (
        <p role="alert">
          {stopped ? 'Not continued' : 'Not stopped'}:{' '}
          {action.error instanceof HttpError ? action.error.detail : 'the request failed.'}
        </p>
      )}
    </section>
  )
}
