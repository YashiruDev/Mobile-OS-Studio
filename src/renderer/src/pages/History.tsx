import { Page, Table, usePoll, when } from '../ui'

export function History() {
  const log = usePoll(() => window.studio.listOperations(), 5000)
  const catalog = usePoll(() => window.studio.operationCatalog(), 3_600_000)
  return (
    <Page title="Operation History" intro="The audit log of this installation">
      <Table
        head={['Time', 'Operation', 'Risk', 'Result', 'Detail']}
        empty="No operations recorded."
        rows={(log.data ?? []).map((op) => [when(op.created_at), op.kind, op.risk, op.status, op.detail])}
      />
      <h2>What the app can and cannot do</h2>
      <Table
        head={['Operation', 'Description', 'Risk', 'Requires', 'State']}
        empty=""
        rows={(catalog.data ?? []).map((op) => [
          op.title, op.description, op.risk, `${op.permissions}; ${op.compatibility}`,
          op.enabled ? 'Available' : 'Disabled'
        ])}
      />
    </Page>
  )
}
