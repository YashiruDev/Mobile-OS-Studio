import path from 'node:path'
import { describe, expect, it } from 'vitest'
import { isTrustedUrl, resolveBundlePath } from '../src/main/security'

describe('isTrustedUrl', () => {
  it('accepts only the packaged bundle', () => {
    expect(isTrustedUrl('app://bundle/index.html')).toBe(true)
    for (const url of ['app://other/index.html', 'https://bundle/', 'file:///index.html', 'junk']) {
      expect(isTrustedUrl(url)).toBe(false)
    }
  })

  it('accepts only the dev server origin in development', () => {
    const dev = 'http://localhost:5173'
    expect(isTrustedUrl('http://localhost:5173/index.html', dev)).toBe(true)
    expect(isTrustedUrl('http://localhost:9999/', dev)).toBe(false)
  })
})

describe('resolveBundlePath', () => {
  const root = path.resolve('bundle-root')

  it('maps files inside the bundle', () => {
    expect(resolveBundlePath(root, '/')).toBe(path.join(root, 'index.html'))
    expect(resolveBundlePath(root, '/assets/a.js')).toBe(path.join(root, 'assets', 'a.js'))
  })

  it('refuses traversal and malformed paths', () => {
    for (const bad of ['/..%2f..%2fsecret', '/%2e%2e%2fsecret', '/%00', '/%zz']) {
      expect(resolveBundlePath(root, bad)).toBeNull()
    }
  })
})
