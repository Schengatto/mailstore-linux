# Gmail (con App Password)

Server IMAP: imap.gmail.com
Porta: 993 (SSL/TLS)
Autenticazione: email completa (tu@gmail.com) + **App Password** (NON la password normale del tuo account Google).

## Perche' serve una App Password

Google ha disattivato l'accesso "Less Secure Apps" nel maggio 2022. L'unico modo
per usare IMAP con un client di terze parti e' generare una App Password specifica.

## Come ottenere una App Password Gmail

1. Attiva la verifica in 2 passaggi (2FA) sul tuo account Google se non l'hai gia' fatta:
   https://myaccount.google.com/signinoptions/two-step-verification
2. Vai su https://myaccount.google.com/apppasswords
3. Crea una password per l'app, dale un nome ("MailStore Linux") e copia la stringa di 16 caratteri generata
4. Incolla la stringa nell'app come password (gli spazi sono ignorati)

Importante: la App Password si vede una sola volta. Se la perdi, devi generarne una nuova.
