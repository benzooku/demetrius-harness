# Verifying a technical claim before it ships

Recipes for the § "Verify the user's own technical claims" rule. Use these
when a claim is about to be written into something that leaves the
machine (cover letter, email, bug report, PR comment, public post).

The goal is one command, one piece of evidence, ~10 seconds. If checking
is genuinely expensive, say so and let the user decide whether to hedge the
wording instead.

---

## TLS / certificate claims

The single most common misdiagnosis, because Firefox and Chrome show the
same interstitial for at least four distinct causes.

```bash
echo | openssl s_client -servername HOST -connect HOST:443 2>/dev/null \
  | openssl x509 -noout -subject -issuer -dates
```

Read the output against the claim:

| Output | Actual defect | Correct wording |
|---|---|---|
| `notAfter` in the past | expired | "das Zertifikat ist am <date> abgelaufen" |
| `subject` CN / SAN ≠ requested host | **hostname mismatch** | "das Zertifikat ist gültig, läuft aber auf CN=<x> und passt nicht zum Hostnamen" |
| `issuer` is self / unknown CA | untrusted chain | "das Zertifikat wird von keiner vertrauenswürdigen CA signiert" |
| connect fails entirely | no TLS listener / handshake failure | "der Host beendet den TLS-Handshake" |

Check SANs too — a cert can be valid for `example.com` and not
`www.example.com`:

```bash
echo | openssl s_client -servername HOST -connect HOST:443 2>/dev/null \
  | openssl x509 -noout -ext subjectAltName
```

Shared-hosting default certs (`*.hpress.de`, `*.plesk.page`,
`*.hostingprovider.tld`) in the subject are a strong tell for
"subdomain was pointed at the host, TLS config never finished."

## HTTP behaviour claims

`curl` is enough. Use `-k` to look past a TLS error at the app layer,
and check both schemes — they often differ:

```bash
curl -skI https://HOST | head -8          # status + headers, TLS ignored
curl -skI https://HOST | grep -i ^location # where a 3xx actually goes
curl -sI  http://HOST  | head -4           # plaintext often behaves differently
```

Do **not** infer intent from a redirect to `/login.php`. Login-gating
says nothing about whether a page is publicly advertised — verify that
separately by finding (or failing to find) a public link to it. This is
exactly the inference that was wrong in the inovex case.

## Availability / "X is down" claims

```bash
curl -sS -o /dev/null -w "%{http_code} %{time_total}s\n" URL
```

A single failing request from one machine is not "X is down". It could
be local DNS, a captive portal, or geo-routing. If the claim is going
into something public, check from a second angle (different host in the
same domain, or a public status page) before writing "your service is
down".

## Version / deprecation claims

Never cite from memory. Check the actual artifact:

```bash
curl -sS https://registry.npmjs.org/PKG | python3 -c \
  'import json,sys; d=json.load(sys.stdin); print(d["dist-tags"])'
mix hex.info PKG
pip index versions PKG
```

## Screenshot evidence from the user

When the user sends a screenshot to settle a question, read it as primary
evidence and update your position out loud. In the inovex session the
screenshot resolved my objection in one message. Don't relitigate a
point a screenshot just answered.

## Wording pattern for a corrected claim

Keep it to the observed defect, in this order: what the user sees →
what the actual cause is → no speculation.

> Beim Aufruf von design.inovex.de bricht der Browser die
> TLS-Verbindung ab. Das Zertifikat ist gültig, läuft aber auf
> CN=basic-three.hpress.de und passt damit nicht zum Hostnamen.

Three facts, all verified, no theory about why. This is the shape to
aim for.
