---
name: native-build-without-root
description: "Build a C/C++ project with no root, toolchain, or deps."
version: 1.0.0
author: Demetrius
license: MIT
metadata:
  hermes:
    tags: [cmake, c++, build, no-root, userland, dependencies]
---

# Building a native project on a host you do not control

## When to use

Trigger on any request to clone, build, compile, or "make sure it runs"
for a native project — CMake, Make, autotools, Meson — when the host
may lack the toolchain or the dev headers, or when root is not
available. Also use it when a build fails on a missing header or a
missing library and you have to decide between installing, vendoring,
or working around.

Do not use it for interpreted projects (Python, Node, Elixir) where a
venv or a version manager is the answer, or for the user's own NixOS host,
where `nixos-project-dev-env` covers the declarative path.

## The class of work

Someone hands you a C/C++ (or other compiled) project and says "make
sure it compiles." The host is missing the build tool, the dev
headers, or a dependency, and you cannot install system-wide.

**Ask for root first.** the user grants sudo on request and prefers handing
over a password to receiving a fragile userland environment. Say which
command you need, once, and wait. Only build the userland path below
when root is genuinely unavailable or he has said he is not around. If
you do take the userland path, say so in the report — a prefix that
exists only on this box is a fact he needs.

## Procedure

1. **Clone, then inventory in ONE pass.** Tree shape, README, build
   file, entry point, per-file line counts. Do not read every file
   before you know whether it builds.
2. **Check the toolchain before assuming it exists.**
   `which cmake g++ make pkg-config ninja`. `command not found` here
   decides everything that follows.
3. **Check whether the project's vendored deps actually arrived.** A
   gitlink (mode `160000` in `git ls-files -s`) with no `.gitmodules`
   clones as an EMPTY directory, and the build fails later with a
   confusing missing-header error. See the pitfall below.
4. **Resolve the toolchain.** A missing build tool is usually a pip
   install away: `pip3 install --user --break-system-packages cmake`
   lands in `~/.local/bin`. Export that on `PATH` in every later call.
5. **Resolve system libraries into a private prefix.** No root, so
   `apt-get install` is out — but `apt-get download` needs no root, and
   `dpkg-deb -x` unpacks a `.deb` anywhere:
   ```bash
   mkdir -p ~/deps/debs && cd ~/deps/debs
   apt-get download libx11-dev libxrandr-dev libxi-dev libxcursor-dev \
                   libxinerama-dev libxext-dev libxrender-dev libxfixes-dev
   for d in *.deb; do dpkg-deb -x "$d" ~/deps/prefix; done
   ```
   Headers land in `prefix/usr/include`, libs in
   `prefix/usr/lib/x86_64-linux-gnu`.
6. **Build the dependency from source when no package fits.** Point it
   at the prefix and disable the backends you cannot satisfy:
   ```bash
   cmake -S glfw -B glfw/build -DCMAKE_INSTALL_PREFIX=$PREFIX \
     -DGLFW_BUILD_WAYLAND=OFF -DGLFW_BUILD_X11=ON \
     -DCMAKE_PREFIX_PATH=$PREFIX/usr \
     -DCMAKE_INCLUDE_PATH=$PREFIX/usr/include \
     -DCMAKE_LIBRARY_PATH=$PREFIX/usr/lib/x86_64-linux-gnu
   ```
   Turning OFF an optional backend is almost always faster than
   satisfying it. A missing `wayland-scanner` should cost you Wayland,
   not the whole build.
7. **Configure the project with the same three path variables.**
   `CMAKE_PREFIX_PATH`, `CMAKE_INCLUDE_PATH`, `CMAKE_LIBRARY_PATH`.
8. **Expect FetchContent to dominate the wall clock.** A
   `FetchContent_Declare` of a large C++ library is a multi-gigabyte
   clone plus its own configure pass — tens of minutes, and the output
   looks stalled while the size grows. Run it in the background with
   `notify=true` and do other reading meanwhile. Judge progress by
   `du -sh build/_deps`, not by whether the log moved.
9. **Build, then prove the artifact is real.** See below.
10. **Record the exact rebuild command in the report.** A prefix on
    this box is useless to the next session without the invocation.

## Pitfalls

- **A gitlink without `.gitmodules` clones empty.** `git submodule
  status` says "no submodule mapping found", and the directory is there
  but bare. Recover the pinned commit from `git ls-files -s <path>`
  (the SHA is the third field), fetch the upstream repo, `git checkout`
  that SHA, and copy the tree in. The pin is real even when the URL
  mapping is missing — do not assume the vendored dep is gone.
- **`#include`-ing a `.cpp` while also listing it in the build file
  defines every class twice.** When an entry point `#include`s
  implementation files directly, drop them from the source list. The
  duplicate definitions may still link, and the tell is a
  `#pragma once in main file` warning on each one.
- **A hardcoded relative asset path asserts when the cwd differs.**
  Font, config, and shader loads written as a relative path break the
  moment the binary is run from another directory. Probe with
  `std::ifstream` before loading, and fall back rather than assert.
- **`argv[i+1]` after a flag at the end of the argument list is an
  out-of-bounds read.** Bounds-check before indexing. It "works" until
  the flag is last.
- **A receive loop that re-arms only on success goes deaf after one
  error.** Re-arm unconditionally on every completion, including the
  error path, or the first dropped packet ends the session.
- **Never claim a build is verified because it compiled.** Compiling
  is step one. Run the binary.

## Proving it works

Compile-clean is not proof. In order of strength:

1. **Run the binary with a trivial flag** (`--help`) and read the
   output. Catches a binary that links but cannot start.
2. **Write a headless self-test that exercises the real class.** For a
   networked component, instantiate two instances in one process on
   loopback, send both directions, and assert the payloads arrive. This
   proves the actual production code path without a GUI or a second
   machine, and it stays in the repo as a re-runnable check.
3. **Boot the real GUI under Xvfb** when the app needs a window:
   `xvfb-run -a -s "-screen 0 1280x720x24" ./script.sh`. Assert the
   process is alive after a few seconds and that it holds the port
   (`ss -lunp | grep <port>`). A GUI that starts and binds is proven
   to boot; it is NOT proven to be clickable.
4. **State plainly what you could not verify.** No second machine means
   loopback only. No display means the interactive path is untested.
   Name the gap instead of implying coverage.

## Related

- `references/udp-peer-to-peer-and-nat.md` — transport design rules for a
  UDP peer-to-peer app: single socket, one datagram per message,
  validating network-supplied lengths, re-arming the receive loop, and
  what a loopback test does and does not prove.
- `principle-prove-it-works` — the stopping condition on verification.
- `nixos-project-dev-env` — the same class on the user's own NixOS host,
  where the answer is a declarative flake rather than a private prefix.
