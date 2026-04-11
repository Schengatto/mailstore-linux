import { Provider } from '@shared/types';

export const PROVIDERS: Provider[] = [
  {
    id: 'tiscali',
    displayName: 'Tiscali',
    imapHost: 'imapmail.tiscali.it',
    imapPort: 993,
    useSsl: true,
    authType: 'password',
    setupNotesPath: 'docs/providers/tiscali.md',
    requiresAppPassword: false,
    brandColor: '#004aad',
  },
  {
    id: 'libero',
    displayName: 'Libero',
    imapHost: 'imapmail.libero.it',
    imapPort: 993,
    useSsl: true,
    authType: 'password',
    setupNotesPath: 'docs/providers/libero.md',
    requiresAppPassword: false,
    brandColor: '#ff6600',
  },
  {
    id: 'virgilio',
    displayName: 'Virgilio',
    imapHost: 'in.virgilio.it',
    imapPort: 993,
    useSsl: true,
    authType: 'password',
    setupNotesPath: 'docs/providers/virgilio.md',
    requiresAppPassword: false,
    brandColor: '#e4002b',
  },
  {
    id: 'alice',
    displayName: 'Alice / TIM',
    imapHost: 'imap.alice.it',
    imapPort: 993,
    useSsl: true,
    authType: 'password',
    setupNotesPath: 'docs/providers/alice.md',
    requiresAppPassword: false,
    brandColor: '#00457c',
  },
  {
    id: 'outlook',
    displayName: 'Outlook',
    imapHost: 'outlook.office365.com',
    imapPort: 993,
    useSsl: true,
    authType: 'password',
    setupNotesPath: 'docs/providers/outlook.md',
    requiresAppPassword: false,
    brandColor: '#0078d4',
  },
  {
    id: 'yahoo',
    displayName: 'Yahoo',
    imapHost: 'imap.mail.yahoo.com',
    imapPort: 993,
    useSsl: true,
    authType: 'app_password',
    setupNotesPath: 'docs/providers/yahoo.md',
    requiresAppPassword: true,
    brandColor: '#6001d2',
  },
  {
    id: 'gmail',
    displayName: 'Gmail',
    imapHost: 'imap.gmail.com',
    imapPort: 993,
    useSsl: true,
    authType: 'app_password',
    setupNotesPath: 'docs/providers/gmail.md',
    requiresAppPassword: true,
    brandColor: '#ea4335',
  },
  {
    id: 'generic_imap',
    displayName: 'IMAP Generico',
    imapHost: null,
    imapPort: 993,
    useSsl: true,
    authType: 'password',
    setupNotesPath: 'docs/providers/generic_imap.md',
    requiresAppPassword: false,
    brandColor: '#666666',
  },
];

export function getProvider(providerId: string): Provider {
  const provider = PROVIDERS.find((p) => p.id === providerId);
  if (!provider) {
    throw new Error(`Unknown provider: ${providerId}`);
  }
  return provider;
}
