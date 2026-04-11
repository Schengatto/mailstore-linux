# IMAP generico

Per qualsiasi provider non in elenco. Devi conoscere:

- Server IMAP (es. imap.example.com)
- Porta (di solito 993 con SSL/TLS, oppure 143 con STARTTLS)
- Username (di solito email completa)
- Password

Se il tuo provider richiede certificati self-signed, l'app rifiutera' la connessione.
Per il momento (Fase 1) non c'e' un override; usa un provider con certificato valido.

Esempi noti:
- Aruba: imaps.aruba.it:993 (SSL)
- Register.it: imap.register.it:993 (SSL)
- Posteo: posteo.de:993 (SSL)
- mailbox.org: imap.mailbox.org:993 (SSL)
- Self-hosted Dovecot: di solito 993 SSL
