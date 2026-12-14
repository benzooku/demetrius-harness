# UDP peer-to-peer and NAT traversal

Design rules for a UDP peer-to-peer app that has to survive real
networks. Every rule here is a mechanism, not a style preference — the
failure it prevents is named.

## One socket, never two

Bind a single socket to the local port and use it for BOTH send and
receive.

A separate unbound "send" socket gets an ephemeral source port, so the
peer sees a different port than the one you listen on and its replies
land nowhere. This is the single most common reason a hand-rolled p2p
app "works once and then never again." Hole punching is impossible
while your outbound packets originate from a port you do not listen on.

## One datagram per message

Put the header and the body in the same datagram.

UDP guarantees neither ordering nor delivery. Splitting a message
across two datagrams means one lost packet desynchronizes the stream
permanently, and there is no sequence number to recover with. If a
message needs more than one datagram, add an explicit message id and a
reassembly buffer — do not assume the two arrive in order.

## Validate every length that arrives from the network

A `size` field in a received header is attacker-controlled input.

- Check the datagram is at least as long as the header before reading it.
- Check the declared body size against the bytes actually received.
- Cap it at a compile-time maximum.
- Return failure and drop the packet, rather than resizing a buffer to a
  number a stranger chose. A stray packet on your port should be a
  no-op, not a crash.

## Re-arm the receive loop unconditionally

Arm the next receive on EVERY completion, including the error path.

A loop that re-arms only on success goes permanently deaf after the
first dropped packet or the first malformed datagram. The symptom is
"it stopped receiving and never came back," and it looks like a network
problem rather than a control-flow one.

## Adopt an unknown sender as the peer

When a packet arrives from an endpoint you have not configured, store
that source endpoint as the peer.

This is what makes the NAT case work without a rendezvous server: the
side behind NAT dials out to a reachable address, the NAT opens a
mapping for that outbound flow, and the far end answers to the source
address it actually observed. Only one side needs to be reachable.

## Keepalive to hold the mapping open

NATs drop UDP mappings after roughly 30 seconds to a few minutes of
silence. Send a small ping on a timer well under that — 5 seconds is a
reasonable default — or an idle conversation goes unreachable.

Use a distinct message type for the ping so the receiving end can log
liveness without showing it in the message history.

## Thread safety across the network and UI threads

A queue filled from the network thread and drained from the UI thread
needs a mutex. Unsynchronized `std::queue` access is undefined
behavior that often appears to work on loopback and fails under load.

Drain the whole queue per frame, not one message per frame, or a busy
peer lags behind the display.

## Resolve off the UI thread

A synchronous DNS resolve on the UI thread freezes the window for the
duration of the lookup, and an unresolvable hostname blocks it for the
full timeout. Use `async_resolve`, or post the resolve onto the IO
context, and surface failures through the same channel as messages.

## Verify with a loopback self-test

Prove the transport without a second machine: construct two instances
in one process on different loopback ports, send in both directions,
assert the payloads arrive, and assert a full-size body survives.

Add a case where one instance knows nobody and the other dials it —
that exercises sender adoption, which is the NAT path. This catches
framing and re-arm bugs that a single-direction test misses.

A passing loopback test proves the code path. It does NOT prove NAT
traversal: both peers behind symmetric NAT still need a rendezvous
server. Say so rather than implying the test covers the internet.
