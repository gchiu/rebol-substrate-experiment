# GL-ANDROID-NET: the clock, and a small text over HTTPS

Status: 1 January 2027, experimental, branch `experiment/android-clock-https`,
kit 0.2.0. **Not yet run on a device or emulator.** S1, the service protocol
and the C host are unchanged.

| Word | Answer with `ok` | Android permission |
|---|---|---|
| `clock/now` | seconds since 1970; minutes east of UTC now | none |
| `https/get NAME` | the text, at most 4,000 bytes | INTERNET, ACCESS_NETWORK_STATE |
| `https/setup NAME` | nothing: an address was saved, or removed | none |

## Who decides where a request goes

The person, not the application. Glon names an entry; the person types its
address and key once into Android's own window. Glon code cannot read or choose
them. So an application with this service cannot send what it knows to a place
of its choosing, and a key cannot reach the screen, a file or the log of Glon.

- Only `https:` and only GET. No name, password, `?` or `#` in an address.
- Certificates and host names are checked by Android's own rules, always.
- **No redirect is followed**, so the key goes only to the address given.
- 10 seconds for everything; 4,000 bytes; UTF-8 text without control characters;
  an answer cut short is an error.
- No cookie is kept. The key goes in the `Authorization: Bearer` header.
- A new address does not keep the key of the old one.
- Address and key lie in the application's private storage, which is not backed
  up. They are **not encrypted there**: whoever has full control of the phone
  can read them. Keys should be read-only, and one for each phone.
- Answers and the log name the kind of failure, never address, key or text.

`unavailable` means that the device has no connection, so nothing is known about
the server. `denied` means that no address was given. Neither is a server fault.

## Files

`Fetch.java` is the request, and uses nothing of Android. `Addresses.java` is
the window and the storage. `Services.java` has one case for each word.

## Tested

- `python view/android/net_test.py --faults`: `Fetch.java` against TLS servers on
  the same computer. 50 checks: limits, slow, silent and endless servers,
  redirects, wrong, unknown and expired certificates, keys, addresses, stopping;
  and 11 faults made on purpose, all noticed.
- `make -C view test-services`: the words, with a host that answers as told.
- `python view/android/kit_test.py`: permissions only in a package that names the
  service.

**Not tested:** anything on Android itself: the address window, the storage, the
answer without a connection, and Android's own HTTPS client, which is not the
desktop's.
