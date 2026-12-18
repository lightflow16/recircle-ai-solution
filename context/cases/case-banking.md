# Case A: Credit-Card Replacement & Digital Wallet Readiness

Card issuing
Replacement journey
Show a customer which replacement steps are verified, and which are still waiting.

#### Business situation

A card issuer replaces about 22,000 cards a quarter. In an illustrative review of 400 journeys, 19% stall before the digital-wallet token is active. A typical stall is a card that has been ordered, a PIN mailer that has not arrived, or a wallet step that is still waiting on the customer.

These figures are illustrative. They are not a record from a named issuer.

| Current challenge | What it causes |
| The same checklist is sent whatever the issuer has already done | Customers repeat a finished step or miss the one that is blocking the wallet. |
| Order, PIN, and wallet use different words | A customer can think the card is ready while the token is not. |
| Some questions look like a request for the card number | People may type a CVV into the wrong channel. |

How can the issuer show a verified replacement status, and send security-sensitive questions to a secure channel, without asking for a card number or starting a payment?

#### Constraints

- Do not request a card number, a CVV, or a password.
- Do not mark a wallet token active without a verified issuer event.
- Do not start a payment or authenticate the customer.

#### Success measures

- More replacement journeys reach an active wallet token without a repeat contact.
- Every status on screen cites an issuer event.
- Security-sensitive questions leave the guide and go to a secure channel.
