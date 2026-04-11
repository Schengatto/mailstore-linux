import { describe, it, expect } from 'vitest';
import { PROVIDERS, getProvider } from '../../src/main/imap/providers';

describe('providers', () => {
  it('has 8 providers', () => {
    expect(PROVIDERS).toHaveLength(8);
  });

  it('all providers have required fields', () => {
    for (const p of PROVIDERS) {
      expect(p.id).toBeTruthy();
      expect(p.displayName).toBeTruthy();
      expect(p.imapPort).toBeGreaterThan(0);
      expect(typeof p.useSsl).toBe('boolean');
      expect(['password', 'app_password']).toContain(p.authType);
    }
  });

  it('getProvider returns known provider', () => {
    const gmail = getProvider('gmail');
    expect(gmail.imapHost).toBe('imap.gmail.com');
    expect(gmail.authType).toBe('app_password');
    expect(gmail.requiresAppPassword).toBe(true);
  });

  it('getProvider throws for unknown provider', () => {
    expect(() => getProvider('nonexistent')).toThrow('Unknown provider: nonexistent');
  });

  it('generic_imap has null host', () => {
    const generic = getProvider('generic_imap');
    expect(generic.imapHost).toBeNull();
  });
});
