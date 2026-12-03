# Iterate hackathon leaderboard

Public leaderboard for the Iterate hackathon in Helsinki, served by GitHub Pages from `docs/`.

Every participant appears under a random name, such as "Gentle Walrus", made from their email. Emails never reach the page. A participant types their email on the page to find their own row. Their browser turns the email into a lookup id and keeps only that id.

## Update the board

1. Download the board CSV from the capture page and put it in `private/`.
2. Run the update script. It writes `docs/board.json` and pushes.

```sh
./update.py --board private/board.csv --exclude lsc-test@example.com --push
```

- `--exclude` leaves one email off the board, for test uploads. Repeat it for several emails.
- `--final` marks the last update after the event closes.

`private/` and every CSV file are ignored by git. The script refuses to write the board when any field contains `@`.

## How the lookup works

- The lookup id is PBKDF2-SHA256 over the lowercased email, with the salt and iteration count stored in `board.json`.
- `update.py` and `docs/index.html` must use the same salt and iteration count.
- Anyone who already knows a participant's email can find that participant's row the same way. The page shows nobody's email, and the lookup id cannot be turned back into an email without guessing it.
