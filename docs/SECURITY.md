# Security boundary

No secrets are committed. Environment values are not logged; the token is excluded
from Settings repr. Telegram transport errors deliberately suppress URL details,
because Bot API URLs contain tokens. Numeric sender and private-chat IDs must both
match. Unauthorized updates cannot reach broker command dispatch.

`.gitignore` excludes local environments, secrets, data, logs and databases. This
is not encryption. Restrict the repository working directory/state/backups to the
owner's Windows user, use full-disk encryption, and do not place them in public sync
folders. Account details and financial records are sensitive even without passwords.
The SQLite online backup API avoids unsafe copying of only a WAL database file.
No automatic off-host backup or retention scheduler is installed.

Single-state-directory lock prevents accidental duplicate local pollers. After an
unclean exit the lock can remain: prove no bot process exists before removing it.
Distinct state directories or another machine bypass this local lock; do not run
multiple copies against one bot/account. Distributed locking is not implemented.

Emergency state persists. No reset/unlock command is provided. `/closeall` cannot
close manual positions because it does not submit any request at all. Future
ownership-sensitive operations must consider netting accounts: magic/comment alone
cannot safely disentangle merged manual and automated exposure. Use a dedicated
account, and require a reviewed policy or hedging mode before execution approval.

Do not install untrusted EAs/scripts or publish diagnostic output containing account
identifiers. Rotate exposed tokens immediately. No security audit certification is
claimed; dependency pins and CI are a baseline, not a substitute for review.


## Ledger and offline simulation additions

Actual local ledger stores account identifiers, financial records and broker comments;
these are not passwords but must remain private. Account/Telegram owner/bot binding
prevents a state directory or queued message from silently moving to another identity.
Notify delivery is at-least-once for queued messages; consumers may see duplicate or
stale messages after an outage. It is not a distributed exactly-once event protocol.

Schema migrations, unresolved ownership and unknown risk all fail closed. Offline
report/backup commands pause and invalidate session freshness rather than proving
broker health. A first-observed daily baseline must not be relabelled verified midnight
equity. The normal healthy loop now takes local daily online backups; off-host backup,
retention, automated ACL hardening and financial data encryption are not installed.

PowerShell token entry is hidden and not written to disk, but Windows process environment
still contains the token in memory. Do not run untrusted code under that account. No
signed installer/security audit certification is claimed. Script parsing in CI is not
proof of safe runtime on an owner's particular desktop configuration.

Offline simulator bundle file references are restricted to the bundle directory.
Hashes detect changes relative to supplied inputs, not authenticity or honest strategy
code. Evidence labels must never be interpreted as independent broker certification.
