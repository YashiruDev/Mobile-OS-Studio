import { describe, expect, it, vi } from 'vitest'
import { createHandlers, isAllowedLink, type Desktop } from '../src/main/handlers'
import { METHODS } from '../src/shared/api'

function setup() {
  const request = vi.fn(async () => ({ status: 'SHA-256 matches', content: 'report' }))
  const desktop = {
    chooseFile: vi.fn(async () => 'C:\\fw.zip'),
    chooseFolder: vi.fn(async () => null),
    saveFile: vi.fn(async () => true),
    copy: vi.fn(),
    openExternal: vi.fn(async () => {})
  } satisfies Desktop
  const handlers = createHandlers(async () => ({ request, stop: async () => {} }) as never, desktop)
  return { handlers, request, desktop }
}

describe('IPC handlers', () => {
  it('has a handler for every exposed method and no others', () => {
    expect(Object.keys(setup().handlers).sort()).toEqual([...METHODS].sort())
  })

  it('rejects ids and actions that could reshape a route', async () => {
    const { handlers, request } = setup()
    for (const bad of ['1', 0, -1, 1.5, '1/../../x', null]) {
      await expect(handlers.removeFirmware(bad)).rejects.toThrow()
    }
    await expect(handlers.downloadAction(1, '../../settings')).rejects.toThrow()
    await expect(handlers.exportReport('exe')).rejects.toThrow()
    expect(request).not.toHaveBeenCalled()
  })

  it('takes file paths only from the system dialog', async () => {
    const { handlers, request } = setup()
    await handlers.verifyFirmwareFile(3, 'C:\\Windows\\secret')
    expect(request).toHaveBeenCalledWith('POST', '/api/firmware/3/verify', { path: 'C:\\fw.zip' }, expect.any(Number))
    await expect(handlers.updateSettings({ platform_tools_dir: 'C:\\evil' })).rejects.toThrow()
    await expect(handlers.chooseFolder('device_key_salt')).rejects.toThrow()
  })

  it('opens only approved links', async () => {
    const { handlers, desktop } = setup()
    for (const bad of ['http://www.oppo.com/', 'https://oppo.com.evil.example/', 'file:///c:/x', 'https://a@www.oppo.com/', 5]) {
      expect(isAllowedLink(bad)).toBe(false)
      await expect(handlers.openLink(bad)).rejects.toThrow()
    }
    await handlers.openLink('https://www.oppo.com/en/rom/')
    expect(desktop.openExternal).toHaveBeenCalledOnce()
  })
})
