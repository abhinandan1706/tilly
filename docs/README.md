# Support Reply Assistant

An AI helper for customer support teams. It reads a customer's message, finds the help text
that answers it, suggests a reply, and sends risky, urgent or upset messages straight to a
person. **A person approves every reply; nothing is sent automatically.**

It is a working prototype on one computer, tested on sample and 2017 Twitter data. It has
not been used by a real support team yet.

## Which document to read

| If you want to... | Read |
|---|---|
| Understand the whole project: purpose, users, how it works, diagrams, results | [PROJECT_OVERVIEW.md](PROJECT_OVERVIEW.md) |
| Find a file and know what it does | [project_info.md](project_info.md) |
| Know **why** something was built a certain way | [understanding_the_project.md](understanding_the_project.md) |
| Continue the work: what was done, where it stopped, next steps | [PROJECT_HANDOFF.md](PROJECT_HANDOFF.md) |
| Take it to real stores: who to sell to, how it plugs in, what to build first | [BUSINESS_GUIDE.md](BUSINESS_GUIDE.md) |
| Run it, change settings, see every measurement | [README.md](../README.md) at the repo root |

## Start it

In PowerShell, from the repo root:

```powershell
.venv\Scripts\python -m uvicorn app.main:app
```

Then open:
- http://127.0.0.1:8000/chat for the **customer chat** (simple questions answered by the AI at once, the rest by an agent);
- http://127.0.0.1:8000/agent for the **agent inbox** (approve or edit the AI's suggested replies);
- http://127.0.0.1:8000/dashboard for the **manager dashboard**;
- http://127.0.0.1:8000 for the **test chat** (try questions and see why; tests stay out of the inbox and dashboard).
