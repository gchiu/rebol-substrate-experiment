# GL-ANDROID-PUSH: messages without Google and without another application

Status: 2 January 2027, experimental, branch `experiment/android-push`, kit
0.3.0. **Not yet run on a device or emulator.** S1, the service protocol and the
C host are unchanged.

| Word | Answer with `ok` |
|---|---|
| `push/setup NAME` | the person gave, changed or removed the address of a topic |
| `push/on NAME` | it listens, also after the device restarts; asks for permission to notify |
| `push/off NAME` | it does not listen any more |
| `push/status NAME` | off, waiting or connected; seconds since a sign of life; notifications on or off; battery free or restricted |
| `push/opened` | `'more NAME` each time the application is opened from a notification |
| `push/battery` | Android's list of battery restrictions was shown |
| `push/log NAME PAGE` | what happened and when, without address, title or text |

## How it works

`PushTransport.java` is the interface: `listen(since, sink)` and `stop()`.
`NtfyStream.java` is the only transport so far: one HTTPS answer that does not
end. Another, such as Firebase, is one class and one line in `Push.transport`.
`Push.java` keeps a transport connected and shows each message once. These three
use nothing of Android. `PushService.java` is the foreground service.

- **Glon never gets the address, the key or the text of a message.** It hears
  only that one was touched, and should read its source itself, with `https/get`.
  A false message can disturb, but not change what the application shows.
- Certificates and names are checked by Android's own rules. No redirect is
  followed. The key goes in the `Authorization` header only.
- After a break it asks for everything after the last message it has shown. It
  waits 5 seconds, then longer, up to 15 minutes; a new network ends the wait.
- No sign of life for 2 minutes ends a connection (ntfy sends one every 45
  seconds). About every 15 minutes Android wakes it for a look.
- On a locked screen only the application's name and "Open to see" are shown.
- Two channels: "Alerts", and "Connection", silent, which Android requires while
  it listens.

## What is promised

- **Each message at least once, and normally once.** It is shown, then noted. If
  the process dies between the two it is shown again under the same id, and
  replaces the notification. Messages with the same sender's mark (a tag `glon-` and
  16 hex digits) are shown once, also if the sender sent them twice.
- **Missed messages come as long as the server keeps them**: 12 hours on ntfy
  unless set otherwise. After a longer break, or if the server says that it left
  some out, a notification says that messages may be missing.
- **Nothing about time.** Android and phone makers may delay or stop it.

## What a package gets

Only with `services push`: INTERNET, ACCESS_NETWORK_STATE, POST_NOTIFICATIONS,
FOREGROUND_SERVICE, FOREGROUND_SERVICE_SPECIAL_USE, RECEIVE_BOOT_COMPLETED, one
service and one receiver, neither open to other applications. Others get none of
them. All packages of one kit share the same compiled code, so the unused classes
are in the others too, some kilobytes. No library was added.

Address and key are kept as for https: in private storage, not backed up, **not
encrypted**.

## Tested, on a desktop

- `python view/android/push_test.py --faults`: `Push.java` and `NtfyStream.java`
  against a TLS stand-in for an ntfy server, and faults made on purpose.
- `make -C view test-services`: the words, and that a touched message leads to
  a new `https/get` each time.
- `python view/android/kit_test.py`: permissions, service and receiver only in
  the package that asks for push.
- `python view/android/push_test/trial_test.py`: the tool for the trial below.

**Not tested: anything on Android itself.** One difference is known: a desktop's
`disconnect()` waits for a read that is under way, Android's is made to end it. If
that is wrong, changing networks costs up to 2 minutes instead of seconds.

## Trial on a phone

`view/android/apps/push.app` is the test application, `push_trial.py` sends made-up
messages and judges the log that the application copies.
