---
name: principle-fix-root-causes
description: "Apply when debugging. Trace each symptom to its root cause and fix it there; reproduce first, ask why until you reach it, resist nil-check guards that silence crashes."
disable-model-invocation: true
---

# Fix Root Causes

When debugging, do not paper over symptoms. Trace every problem to its root cause and fix it there.

**Why:** Symptom fixes accumulate. Each workaround makes the system harder to reason about, and the real bug remains. Root-cause fixes are slower upfront but reduce total debugging time.

**Pattern:**
- Reproduce first (if you can't reproduce it, you can't verify your fix)
- Ask "why" until you hit the root cause
- Resist the urge to add guards (adding a nil check to silence a crash is a symptom fix)
- If a workaround needs a paragraph-long comment to justify it, the code is wrong (fix the code, not the comment)
- Check for the pattern, not just the instance (grep for the same pattern, fix all instances)
- When stuck, instrument. Don't guess (add logging, read the actual error)

**Decode the error, do not trust the reporter's label**

A reported symptom names a subsystem, and the name is often wrong. Someone says "the fuel pressure error" while the code actually reads "fuel metering system" (a lambda-trim fault in a different subsystem entirely). One session of chasing fuel pressure was built on a misremembered fault name.

**Why:** the label is the reporter's memory of a message, not the message. Working from it sends the whole investigation into the wrong subsystem, and every measurement taken there comes back clean, which feels like progress.

**Pattern:**
- Translate the raw identifier before forming a hypothesis: look up the code's own text, and look up the vendor-specific number too, not just the generic one.
- When the label and the code disagree, the code wins. Say so plainly rather than reconciling them.
- A wrong label invalidates prior work in that subsystem. Say that explicitly instead of quietly continuing.

**Read a set of codes together, not one at a time**

Two codes are often one fault, not two. A fuel-trim-out-of-range code alongside a slow-downstream-sensor code is a single causal chain: the slow sensor drives the trim correction to its limit. The giveaway is that the upstream signal still looks healthy, which reads as a contradiction until you see it as the signature of one fault.

**Pattern:**
- Group codes by shared cause before assigning repair paths. Two repair paths for one fault double the work and half the hit rate.
- A symptom that looks inconsistent with the code ("the mixture is fine, why is the lamp on?") is usually the fingerprint of the fault, not a reason to doubt it.
- One live observation that separates two candidate causes beats any amount of additional code reading.

**Restart bugs: suspect state before code**
Code doesn't change between runs. State does. When something "fails after restart," suspect stale persistent state first: config files, caches, lock files, serialized state. If clearing a state file restores behavior, prioritize state validation as the fix.

**`.NET` assembly load errors: suspect GAC state, not your working file**

When a managed executable fails with "Could not load file or assembly 'X, Version=Y...' — The module was expected to contain an assembly manifest", the broken copy is almost never the DLL next to your .exe. The CLR resolution order is **GAC first, then application base**. .NET Framework 4.x keeps strong-name-bound copies under `C:\Windows\Microsoft.NET\assembly\GAC_MSIL\` — when a Windows Update stages partially, the file size still matches but the strong-name signature is stripped (`PublicKeyToken=null` is the smoking gun via `[Reflection.AssemblyName]::GetAssemblyName(path)`). `sfc /scannow` and `DISM /RestoreHealth` reconcile only component-level mismatches and miss this. The repair is: identify the canonical file in `C:\Windows\WinSxS\msil_<asm>_*_none_<hash>\`, take ownership of the GAC dir, copy the canonical file into `C:\Windows\Microsoft.NET\assembly\GAC_MSIL\<asm>\v4.0_<ver>__<pubkey>\`. Recipe in skill `remote-windows-shell` → references.
