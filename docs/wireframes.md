# Frontend wireframes (Week 1)

Wireframes for the first three screens: **login**, **my tickets** and **submit ticket**. Under each sketch is a screenshot of the built page (mock API, desktop width) and the decisions behind it.

The agent queue, ticket detail and admin dashboard come in Weeks 2 and 3.

---

## 1. Login

```
+--------------------------------------------------+
|                    [ logo ]                      |
|              Sign in to TicketSage               |
|      IT help for employees, agents and admins    |
|  +--------------------------------------------+  |
|  | ! Incorrect email or password   (on error) |  |
|  | Work email                                 |  |
|  | [______________________________________]   |  |
|  | Password                                   |  |
|  | [______________________________________]   |  |
|  | [               Sign in                ]   |  |
|  +--------------------------------------------+  |
|  + - - - - - - - - - - - - - - - - - - - - - +   |
|  | Demo accounts (mock API only)              |  |
|  | [Employee] [Support agent] [Admin]         |  |
|  + - - - - - - - - - - - - - - - - - - - - - +   |
+--------------------------------------------------+
```

- One sign-in page for all three roles. After sign-in, everyone lands on **My tickets** (role-based menus come in Week 2).
- A visitor who opens a deep link while signed out (e.g. `/tickets/new`) returns to it after signing in. After an explicit **Sign out**, the next user starts on My tickets instead.
- The demo-accounts box shows only while the mock API is on, so the demo can switch roles quickly.

![Login page](screenshots/frontend-login.png)

## 2. My tickets (employee home)

```
+--------------------------------------------------------------------------+
| [logo] TicketSage   My tickets | New ticket          Alex Rivera [Sign out]|
|                                                       Employee            |
+--------------------------------------------------------------------------+
| My tickets                                               [ New ticket ]  |
| Incidents and requests you have raised.                                  |
|                                                                          |
| +----------------------------------------------------------------------+ |
| | v Ticket INC-1004 was submitted.                          Dismiss    | |  (after submit)
| +----------------------------------------------------------------------+ |
| +----------+--------------------------+------------+----------+--------+ |
| | TICKET   | TITLE                    | CATEGORY   | PRIORITY | STATUS | |
| +----------+--------------------------+------------+----------+--------+ |
| | INC-1001 | VPN not connecting ...   | Network    | (High)   | (In pr)| |
| | Incident |                          |            |          |        | |
| | REQ-1002 | Need access to Salesforce| Access     | (Medium) | (Assig)| |
| +----------+--------------------------+------------+----------+--------+ |
+--------------------------------------------------------------------------+
```

- Newest first. Status and priority are colour-coded pills, so the list can be scanned quickly.
- A ticket with no priority yet shows **Pending triage**: the AI (Week 3) or an agent fills it in.
- States: loading spinner, error with **Try again**, and an empty state with a "Raise your first ticket" button.

![My tickets](screenshots/frontend-my-tickets.png)

![My tickets, empty state](screenshots/frontend-my-tickets-empty.png)

## 3. Submit a ticket

```
+------------------------------------------------------------+
| New ticket                                                 |
| Tell us what is going on. TicketSage routes it to the ...  |
| +--------------------------------------------------------+ |
| | What do you need help with?                            | |
| | (o) Something is broken     ( ) I need something       | |
| |     Report an incident          Make a service request | |
| | Title                                                  | |
| | [ e.g. VPN not connecting after password change ]      | |
| | Description                                            | |
| | [                                                  ]   | |
| | [                                                  ]   | |
| | What happened, when it started, any error messages.    | |
| | Category (optional)       Priority (optional)          | |
| | [Let TicketSage decide v] [Let TicketSage decide v]    | |
| | ------------------------------------------------------ | |
| |                              Cancel  [ Submit ticket ] | |
| +--------------------------------------------------------+ |
+------------------------------------------------------------+
```

- Incident vs. service request is the first choice, worded the way an employee thinks ("something is broken" / "I need something").
- Only title and description are required. Category and priority default to **Let TicketSage decide**, which is the point of AI triage: employees shouldn't have to know the support taxonomy.
- **Self-service answers (#56):** once the description has at least 10 characters and the employee stops typing for 800 ms, the form asks `POST /kb/suggest` (public KB documents only). An answer appears under the description as **Try this first**, with the cited articles and a **That fixed it** button that goes back to My tickets without creating a ticket. With no answer, or if the request fails or is rate limited, nothing is shown and the employee just submits.
- Validation runs on submit, the error text is linked to the field for screen readers, and each error clears as soon as the field is edited.

![Submit ticket](screenshots/frontend-new-ticket.png)

On a phone the header wraps and the form stacks into one column:

<img src="screenshots/frontend-new-ticket-mobile.png" alt="Submit ticket on a phone" width="300">
