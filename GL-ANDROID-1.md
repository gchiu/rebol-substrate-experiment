# GL-ANDROID-1: operating-system services for Glon applications

Status: 28 December 2026, experimental, branch `experiment/intent-android`.
Four services work on Android: a photo the person chooses, the clipboard,
sharing, and the location. S1 and its seven primitives are unchanged.

```text
application      photo/pick func [status d] [ ... ]
services.glon    portable words, handlers waiting by number            Glon
gv_glon_host.c   grants, limits, exactly one last answer, the queue    C
backend          passes a request on; brings the answer back           C (JNI)
Services.java    a fixed switch: a few calls to Android per service    Java
```

## The boundary

A request is a command line in the batch that Glon already hands its host
(`HOST` `batch-ref`); an answer is an event like a click. Nothing waits.

```text
service text TEXT          the next argument begins (0x1F: a newline)
service part TEXT          more of it
service ask Q NAME OP      begin request Q
service stop Q             not wanted any more
event service              "Q|status|detail"
```

- **Every request ends once.** `ok`, `cancelled`, `denied`, `unavailable`,
  `timeout`, `busy`, `refused` or `error`. `more` is a part, for services that
  will report repeatedly; the handler then stays.
- **The host keeps that promise, not the platform.** It answers refused and
  impossible requests and stops itself. It drops a second, late or unknown
  answer, and turns an unknown status into `error`.
- **Numbers only rise.** The host ignores a request number that was used
  before, so a late answer can never meet a newer request.
- **An argument starts afresh** with `service text`, so nothing of a request
  that failed halfway can reach the next one.
- **Limits.** 16 requests open; 11,000 bytes of text each way (bytes of UTF-8,
  without the command words). Larger text is an
  `error`, never cut. Pictures travel as a file name below the application's
  folder; their bytes never enter Glon's memory.
- **In any order.** Requests in one step reach the platform together.
  `service/series` runs several in order instead: each can use the result
  before it, and the first that fails ends the series.

## What an application may do

1. `view/android/PACKAGE.txt` names each packaged application and **the
   services it is given**. Any other service is `refused` in C, before Java.
2. `build.py` asks Android only for what those services need. `org.glon.view`
   has no permissions. `org.glon.services` asks for approximate and precise
   location, because its application is given both services.
3. The person decides when it is used: the location question, the photo picker
   and the share list are Android's own.

A service is a case in a `switch`. No class, method, intent or shell command
can be named from Glon. Grants are per packaged application, not per part of an
application: all Glon code in one application shares them. In an application
with the clipboard, any of it can read the clipboard without a tap while the
application is in use.

| Service | Android | Needs |
|---|---|---|
| `clipboard/read`, `clipboard/write` | plain text; reading only for the window in use | nothing |
| `photo/pick` | the system photo picker; before Android 13 without it, the document picker | nothing: only the chosen photo is seen |
| `share/text`, `share/image` | the share list; a picture through one read-only grant | nothing |
| `location/get` | about where; at most 10 minutes old | `location`: approximate |
| `location/get-precise` | at most 30 seconds old when asked; stops at 30 m or better, or with the best when its time is over, a remembered one included | `location-precise`: precise |
| `location/find` | the same, with your own time and age, and what happens meanwhile | either |
| `location/status` | permission, sources on and off; looks for nothing | `location` |

- A chosen photo is copied upright, at most 1,600 pixels on its longest side,
  without its place, time or camera. The next one replaces it.
- `ok` from sharing means the list was shown. Android does not say whether
  anything was sent.
- `share/image` takes only a PNG or JPEG below the application's `view` folder.
- The log has each request's number and status, never its content.

## Location (GL-ANDROID-1.1)

**What was wrong.** On a real phone every request timed out, while Maps worked.
The first version asked one source, `fused`, once, with
`LocationManager.getCurrentLocation` and the approximate permission. In
Android's source (`LocationProviderManager`, `FusedLocationProvider`, 12 and 14):

- an application with only that permission gets a new location every 10 minutes
  at most, also while others get exact ones;
- `getCurrentLocation` gives back nothing older than 30 seconds, yet does not
  ask the source again before those 10 minutes are over. **Between 30 seconds
  and 10 minutes after the last one, it can only time out;**
- an approximate request to `fused` does not turn GPS on if there is a network
  source, so without a network nothing answers.

The second point was reproduced on an emulator: with a location 33 seconds old,
the request timed out and Android's log shows the source was never asked. The
phone's own log then showed the same for all three failed requests.

**Now** (`Locator.java`; no Google Play Services):

1. A remembered location, young enough for the request, is the answer at once.
   It says that it was remembered, and how old it is.
2. Otherwise all sources that are on are asked together: `fused`, `network`
   and `gps`. The first answer ends an approximate request. A precise one ends
   at 30 m or better, or with the best when its time is over. (Ending after 20
   seconds was tried: on a phone GPS had not answered by then, twice.) `trace`
   shows the best so far meanwhile.
3. The end says why: what each source did, satellites seen and used (precise
   only), and the age of the last location.

The person may allow less than was asked for. Then the location is approximate
and says so. GPS that starts cold needs open sky and often more than 30
seconds; with an approximate permission Android 11 does not give it at all.

The log says which source answered, how exactly and how old; never where.

## Interruptions

Requests belong to the process, not the screen. Turning the device, or Android
removing the activity behind the picker, does not lose them. If the process
ends, they end with it: a late photo is dropped and the application starts
clean. It must ask again; nothing is stored. If Android throws the screen away
and starts a new one in the same process, the open picker or question ends as
`cancelled`.

A location has a time limit. A picker or a question has none: the person may
take as long as they like. Until then the request keeps one of the 16 places,
and the application can `service/stop` it.

## On a desktop

The same application runs. The clipboard is the desktop's own; the other three
answer `unavailable`. An application needs no test for the system it is on.

## Adding a service

One pair of words in Glon, one case in `Services.java`, one line in `build.py`
for its permission. The protocol, the C host and S1 stay as they are.

Two were added on 1 January 2027: the clock and HTTPS (`GL-ANDROID-NET.md`).

| Later | How it fits | Not decided |
|---|---|---|
| Camera photo | like `photo/pick` | nothing |
| Notifications | `ok` when posted; a tap as an answer | a tap after the process ended |
| Contact | the system's contact picker, no permission | several values in one answer |
| Sound | `more` for its position, `stop` | mixing, the audio focus |
| Microphone | record to a file, `stop` ends it | live samples: too much for events, needs a surface-like buffer |
| Sensors, Bluetooth | `more` for each value | how to drop old values when Glon is slower |

`more` has no flow control yet, and no cap on the number of parts. That comes before any service that sends faster
than a few times a second.

## Tested

- **Desktop** (`make -C view test-services`): every status, late, repeated,
  unknown and stopped answers, long Chinese text, limits, 16 open requests, a
  series, no provider, and refused services.
- **Emulator**, Android 17, x86_64 (`view/android/accept_services.py`): each
  service done, cancelled, denied, unavailable and timed out; the picker turned
  twice, its activity removed, Home, and the process killed. Location:
  permission refused, approximate, precise, precise asked but approximate kept;
  remembered; only GPS on; all sources off; one switched off meanwhile; location
  off; stopped, with a late answer; timeout. **All these places were made up**,
  by test sources or by the emulator's GPS.
- **A real phone** (28 December 2026, by Graham): choosing and showing a photo
  work. Location failed in the first version. Repaired, a precise request was
  answered in 0.2 s by the network source, and in 0.1 s by `fused` in airplane
  mode (100 m). GPS was asked each time but never had to answer.

Not tested: a location from GPS on a real phone, Android 11, 12 and 14 to 16, the document picker, a real
location, a clipboard over the limit, and what a receiving application does
with a shared picture beyond Android's own preview.
