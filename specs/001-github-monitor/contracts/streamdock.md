# Contract: Stream Dock <-> GitHub Monitor

Plugin id `com.unotakashi.githubmonitor`; MiraBox Stream Dock 3.10.206 or later. The plugin connects to
`ws://127.0.0.1:<port>` and registers with `registerEvent` and the plugin UUID it was started with. Protocol
details (verified or upstream): the Stream Dock skill's `references/protocol.md`.

## Events handled

| Event | Actions | Fields used | What the plugin does |
|---|---|---|---|
| willAppear | all | context, action, payload.controller, payload.settings | create the controller, clear the title, draw `--`, subscribe to its feeds |
| willDisappear | all | context | unsubscribe (pollers stop when nobody follows them); drop the controller |
| deleteAction | all | context | the same, for good |
| didReceiveSettings | all | payload.settings | re-subscribe if the followed data changed; redraw |
| keyUp | key actions | payload.settings | open the action's page in the default browser; without a token the token help (`docs/token.md`); `showAlert` when there is nothing to open |
| dialRotate | repos, queue, contributions (knob) | payload.ticks | move through the list (weeks for the heatmap), stopping at the ends; redraw once for a burst of turns |
| dialUp | repos, queue, contributions (knob) | | open the shown item's page |
| touchTap (upstream) | repos, queue, contributions (knob) | | repos: open the repository itself; the others: the same as dialUp |
| sendToPlugin | all | payload.request | answer the property inspector (below) |

## Commands sent

| Command | When | Payload |
|---|---|---|
| setImage | after any change of the view model, never twice the same picture in a row | target 0, a PNG data URL of 144x144 (key) or 176x112 (knob) |
| setTitle | once on willAppear | `""` (the picture carries the text) |
| showAlert | a press with nothing to open (no repository chosen, nothing read yet) | |
| sendToPropertyInspector | answers | below |

No `openUrl`: pages open with the system browser from the plugin process (Python `webbrowser`), which works the
same on Windows and macOS without relying on an upstream-only command.

## Property inspector messages

| Direction | Message | Fields |
|---|---|---|
| inspector -> plugin | `{"request": "account"}` | |
| inspector -> plugin | `{"request": "connect", "token": "<token>"}` | sent once from a password field, which is cleared at once; never saved in settings |
| inspector -> plugin | `{"request": "disconnect"}` | removes the token from the credential store |
| inspector -> plugin | `{"request": "repos"}` | |
| plugin -> inspector | `{"account": {"connected": bool, "login": str, "source": "environment" / "keyring" / "file" / "", "expires": "YYYY-MM-DD" / ""}}` or `{"account": {...}, "error": "why"}` | never the token |
| plugin -> inspector | `{"repos": [{"id": "owner/name", "private": bool, "archived": bool, "actions": bool}]}` or `{"repos": [], "error": "why"}` | the lists for repository selects and exclusions |

## Manifest

Actions and controllers as in `com.unotakashi.githubmonitor.sdPlugin/manifest.json`: ci, overview, counts, alerts,
releases, status, budget (Keypad); repos, queue (Knob); contributions (Keypad and Knob). One property inspector page
(`propertyInspector/index.html`) shows the rows of the current action. Stream Dock reads the manifest only at
start-up.
