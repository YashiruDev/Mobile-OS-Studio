import type { DeviceSnapshot } from '../../../shared/api'
import { Page, Table, useAction, usePoll } from '../ui'

const MODES = [
  ['Normal Android', 'The phone is running as usual. Windows may show it for charging or file transfer.'],
  ['ADB', 'Android with USB debugging on and this computer authorized on the phone.'],
  ['Fastboot', 'A bootloader interface. Not every phone offers it, and support differs between models.'],
  ['Recovery', 'A separate maintenance environment on the phone. Its menu differs between manufacturers.'],
  ['Sideload', 'Recovery waiting to receive an update package. This app never sends one.'],
  ['Preloader / boot ROM', 'Low-level chip interfaces that appear briefly over USB. This app sends nothing to them.']
]

const CHECKLIST = [
  'Back up anything you can still reach. A repair may erase data.',
  'Charge the phone and use a data cable connected directly to the computer.',
  'Note the model number from the box, label or Settings > About device.',
  'Know the OPPO and Google accounts on the phone. Account protection cannot be bypassed.',
  'Keep proof of purchase for an authorized service centre.'
]

export function RecoveryCenter({ snapshot }: { snapshot: DeviceSnapshot | null }) {
  const links = usePoll(() => window.studio.listLinks(), 3_600_000)
  const action = useAction()
  return (
    <Page title="Recovery Center" intro="Safe checks and official guidance. This app does not change the phone.">
      <h2>Device recovery status</h2>
      <Table
        head={['Device', 'Mode', 'Driver', 'Next step']}
        empty="No phone detected. Try another data cable and USB port, then check Windows Device Manager."
        rows={(snapshot?.devices ?? []).map((d) => [
          d.identification.label,
          d.mode,
          d.driver ?? 'Not available',
          d.usb?.driverProblem
            ? 'Fix the driver first (see below).'
            : d.identification.supported
              ? 'Use the official OPPO options below.'
              : 'Confirm the exact model before following any instructions.'
        ])}
      />
      <h2>If Windows does not recognize the phone</h2>
      <ol>
        <li>Try another data cable and a port directly on the computer.</li>
        <li>Open Windows Device Manager and look for a warning sign on the phone or "Unknown device".</li>
        <li>Run Windows Update, including optional driver updates.</li>
        <li>For help with drivers, ask OPPO support. Avoid driver packs from unknown websites.</li>
      </ol>
      <h2>Official guidance for the OPPO A18 (CPH2591)</h2>
      <p>
        If the phone starts, update it from Settings (Software Update). If it does not, use OPPO's official
        tool or an authorized service centre. No button sequence or flashing procedure has been verified for this
        model, so none is given here. Other OPPO models may behave differently.
      </p>
      <ul className="plain">
        {links.data?.map((link) => (
          <li key={link.url}>
            <button className="link" onClick={() => action.run(() => window.studio.openLink(link.url))}>
              {link.title}
            </button>{' '}
            <small>{link.url}</small>
          </li>
        ))}
      </ul>
      {action.view}
      <h2>Preparation checklist</h2>
      <ul className="plain">
        {CHECKLIST.map((item) => (
          <li key={item}><label className="check"><input type="checkbox" /> {item}</label></li>
        ))}
      </ul>
      <h2>Connection modes</h2>
      <Table head={['Mode', 'What it means']} empty="" rows={MODES} />
    </Page>
  )
}
