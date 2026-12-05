# Local image vulnerability findings

Verified 5 December 2026 with Trivy 0.77.0 against exported linux/amd64 Docker images. Hosted CI is **UNVERIFIED**. This is a snapshot of the scanner database, not a guarantee about future advisories or exploitability.

The initial scan reported **255 package/advisory findings**, including **12 HIGH findings with available fixes**. The rebuilt runtime reported **193 findings**, all without a fixed distro version advertised by this scan; **0 fixable HIGH/CRITICAL findings** remained. Counts include the same advisory affecting multiple installed packages.

## Changes and gate

- Upgraded distro packages during the runtime build, resolving the available OpenSSL and zstd fixes and additional lower-severity fixes.
- Moved uv/uvx into a build-only stage; those binaries are no longer in the published runtime. The pinned builder itself was not separately scanned as a release artifact.
- Inspected the initial image: vulnerable msgpack/urllib3 code was inside pip's vendored packages, not the app's locked urllib3 2.8.0. Removed unused pip and the ensurepip bundled wheel from the runtime, including their packaged code. The application virtualenv remains.
- No Trivy ignore rules were added. Both scans use `--ignorefile /dev/null`. The full JSON report has no severity or fix-status filter. Only the publication gate uses `--ignore-unfixed --severity HIGH,CRITICAL --exit-code 1`.

## Initially blocking findings

| Advisory | Package | Initial version | Advertised fix | Resolution |
| --- | --- | --- | --- | --- |
| CVE-2026-107494 | libssl3t64 | 3.5.9-1~deb13u1 | 3.5.10-1~deb13u1 | Resolved by distro package security update |
| CVE-2026-124709 | libssl3t64 | 3.5.9-1~deb13u1 | 3.5.10-1~deb13u1 | Resolved by distro package security update |
| CVE-2026-124851 | libzstd1 | 1.5.7+dfsg-1 | 1.5.7+dfsg-1+deb13u1 | Resolved by distro package security update |
| CVE-2026-107494 | openssl | 3.5.9-1~deb13u1 | 3.5.10-1~deb13u1 | Resolved by distro package security update |
| CVE-2026-124709 | openssl | 3.5.9-1~deb13u1 | 3.5.10-1~deb13u1 | Resolved by distro package security update |
| CVE-2026-107494 | openssl-provider-legacy | 3.5.9-1~deb13u1 | 3.5.10-1~deb13u1 | Resolved by distro package security update |
| CVE-2026-124709 | openssl-provider-legacy | 3.5.9-1~deb13u1 | 3.5.10-1~deb13u1 | Resolved by distro package security update |
| CVE-2026-114613 | msgpack | 1.1.2 | 1.2.3 | Removed unused pip/ensurepip packaged code from runtime |
| GHSA-6v7p-g79w-8964 | msgpack | 1.1.2 | 1.2.1 | Removed unused pip/ensurepip packaged code from runtime |
| CVE-2025-47273 | setuptools | 70.3.0 | 78.1.1 | Removed unused pip/ensurepip packaged code from runtime |
| CVE-2026-97687 | urllib3 | 2.7.0 | 2.8.0 | Removed unused pip/ensurepip packaged code from runtime |
| CVE-2026-97689 | urllib3 | 2.7.0 | 2.8.0 | Removed unused pip/ensurepip packaged code from runtime |

## Every initial finding and its disposition

`No fixed version` means the scanner did not advertise an available fixed release for this package in this ecosystem. It is not an exemption or a claim that the issue is harmless. Unfixed findings do not block this specifically requested gate.

| Advisory | Component | Severity | Initial version | Advertised fix | Disposition |
| --- | --- | --- | --- | --- | --- |
| CVE-2011-3374 | debian: apt | LOW | 3.0.4 | No fixed version | No fixed distro version advertised; retain and track upstream/distro security updates |
| TEMP-0841856-B18BAF | debian: bash | LOW | 5.2.37-2+b10 | No fixed version | No fixed distro version advertised; retain and track upstream/distro security updates |
| CVE-2026-76642 | debian: bsdutils | HIGH | 1:2.41.5-0+deb13u1 | No fixed version | No fixed distro version advertised; retain and track upstream/distro security updates |
| CVE-2026-78408 | debian: bsdutils | HIGH | 1:2.41.5-0+deb13u1 | No fixed version | No fixed distro version advertised; retain and track upstream/distro security updates |
| CVE-2026-78409 | debian: bsdutils | HIGH | 1:2.41.5-0+deb13u1 | No fixed version | No fixed distro version advertised; retain and track upstream/distro security updates |
| CVE-2026-78410 | debian: bsdutils | HIGH | 1:2.41.5-0+deb13u1 | No fixed version | No fixed distro version advertised; retain and track upstream/distro security updates |
| CVE-2026-3184 | debian: bsdutils | MEDIUM | 1:2.41.5-0+deb13u1 | No fixed version | No fixed distro version advertised; retain and track upstream/distro security updates |
| CVE-2022-0563 | debian: bsdutils | LOW | 1:2.41.5-0+deb13u1 | No fixed version | No fixed distro version advertised; retain and track upstream/distro security updates |
| CVE-2017-18018 | debian: coreutils | LOW | 9.7-3 | No fixed version | No fixed distro version advertised; retain and track upstream/distro security updates |
| CVE-2025-5278 | debian: coreutils | LOW | 9.7-3 | No fixed version | No fixed distro version advertised; retain and track upstream/distro security updates |
| CVE-2026-56391 | debian: coreutils | LOW | 9.7-3 | No fixed version | No fixed distro version advertised; retain and track upstream/distro security updates |
| CVE-2026-56392 | debian: coreutils | LOW | 9.7-3 | No fixed version | No fixed distro version advertised; retain and track upstream/distro security updates |
| CVE-2026-102473 | debian: dash | LOW | 0.5.12-12 | No fixed version | No fixed distro version advertised; retain and track upstream/distro security updates |
| CVE-2026-102474 | debian: dash | LOW | 0.5.12-12 | No fixed version | No fixed distro version advertised; retain and track upstream/distro security updates |
| CVE-2026-53910 | debian: diffutils | LOW | 1:3.10-4 | No fixed version | No fixed distro version advertised; retain and track upstream/distro security updates |
| CVE-2026-91094 | debian: dpkg | UNKNOWN | 1.22.22 | No fixed version | No fixed distro version advertised; retain and track upstream/distro security updates |
| CVE-2026-102010 | debian: gcc-14-base | MEDIUM | 14.2.0-19 | No fixed version | No fixed distro version advertised; retain and track upstream/distro security updates |
| CVE-2026-114690 | debian: gcc-14-base | MEDIUM | 14.2.0-19 | No fixed version | No fixed distro version advertised; retain and track upstream/distro security updates |
| CVE-2026-114691 | debian: gcc-14-base | MEDIUM | 14.2.0-19 | No fixed version | No fixed distro version advertised; retain and track upstream/distro security updates |
| CVE-2026-115455 | debian: gcc-14-base | MEDIUM | 14.2.0-19 | No fixed version | No fixed distro version advertised; retain and track upstream/distro security updates |
| CVE-2026-125709 | debian: gcc-14-base | MEDIUM | 14.2.0-19 | No fixed version | No fixed distro version advertised; retain and track upstream/distro security updates |
| CVE-2026-95619 | debian: gcc-14-base | MEDIUM | 14.2.0-19 | No fixed version | No fixed distro version advertised; retain and track upstream/distro security updates |
| CVE-2026-115456 | debian: gcc-14-base | LOW | 14.2.0-19 | No fixed version | No fixed distro version advertised; retain and track upstream/distro security updates |
| CVE-2026-54369 | debian: libacl1 | HIGH | 2.3.2-2+b1 | No fixed version | No fixed distro version advertised; retain and track upstream/distro security updates |
| CVE-2026-54370 | debian: libacl1 | MEDIUM | 2.3.2-2+b1 | No fixed version | No fixed distro version advertised; retain and track upstream/distro security updates |
| CVE-2011-3374 | debian: libapt-pkg7.0 | LOW | 3.0.4 | No fixed version | No fixed distro version advertised; retain and track upstream/distro security updates |
| CVE-2026-54371 | debian: libattr1 | MEDIUM | 1:2.5.2-3 | No fixed version | No fixed distro version advertised; retain and track upstream/distro security updates |
| CVE-2026-76642 | debian: libblkid1 | HIGH | 2.41.5-0+deb13u1 | No fixed version | No fixed distro version advertised; retain and track upstream/distro security updates |
| CVE-2026-78408 | debian: libblkid1 | HIGH | 2.41.5-0+deb13u1 | No fixed version | No fixed distro version advertised; retain and track upstream/distro security updates |
| CVE-2026-78409 | debian: libblkid1 | HIGH | 2.41.5-0+deb13u1 | No fixed version | No fixed distro version advertised; retain and track upstream/distro security updates |
| CVE-2026-78410 | debian: libblkid1 | HIGH | 2.41.5-0+deb13u1 | No fixed version | No fixed distro version advertised; retain and track upstream/distro security updates |
| CVE-2026-3184 | debian: libblkid1 | MEDIUM | 2.41.5-0+deb13u1 | No fixed version | No fixed distro version advertised; retain and track upstream/distro security updates |
| CVE-2022-0563 | debian: libblkid1 | LOW | 2.41.5-0+deb13u1 | No fixed version | No fixed distro version advertised; retain and track upstream/distro security updates |
| CVE-2026-42250 | debian: libbz2-1.0 | MEDIUM | 1.0.8-6 | No fixed version | No fixed distro version advertised; retain and track upstream/distro security updates |
| CVE-2026-115819 | debian: libc-bin | MEDIUM | 2.41-12+deb13u5 | No fixed version | No fixed distro version advertised; retain and track upstream/distro security updates |
| CVE-2026-121757 | debian: libc-bin | MEDIUM | 2.41-12+deb13u5 | No fixed version | No fixed distro version advertised; retain and track upstream/distro security updates |
| CVE-2026-121758 | debian: libc-bin | MEDIUM | 2.41-12+deb13u5 | No fixed version | No fixed distro version advertised; retain and track upstream/distro security updates |
| CVE-2026-124024 | debian: libc-bin | MEDIUM | 2.41-12+deb13u5 | No fixed version | No fixed distro version advertised; retain and track upstream/distro security updates |
| CVE-2026-84243 | debian: libc-bin | MEDIUM | 2.41-12+deb13u5 | No fixed version | No fixed distro version advertised; retain and track upstream/distro security updates |
| CVE-2010-4756 | debian: libc-bin | LOW | 2.41-12+deb13u5 | No fixed version | No fixed distro version advertised; retain and track upstream/distro security updates |
| CVE-2018-20796 | debian: libc-bin | LOW | 2.41-12+deb13u5 | No fixed version | No fixed distro version advertised; retain and track upstream/distro security updates |
| CVE-2019-1010022 | debian: libc-bin | LOW | 2.41-12+deb13u5 | No fixed version | No fixed distro version advertised; retain and track upstream/distro security updates |
| CVE-2019-1010023 | debian: libc-bin | LOW | 2.41-12+deb13u5 | No fixed version | No fixed distro version advertised; retain and track upstream/distro security updates |
| CVE-2019-1010024 | debian: libc-bin | LOW | 2.41-12+deb13u5 | No fixed version | No fixed distro version advertised; retain and track upstream/distro security updates |
| CVE-2019-1010025 | debian: libc-bin | LOW | 2.41-12+deb13u5 | No fixed version | No fixed distro version advertised; retain and track upstream/distro security updates |
| CVE-2019-9192 | debian: libc-bin | LOW | 2.41-12+deb13u5 | No fixed version | No fixed distro version advertised; retain and track upstream/distro security updates |
| CVE-2026-100290 | debian: libc-bin | LOW | 2.41-12+deb13u5 | No fixed version | No fixed distro version advertised; retain and track upstream/distro security updates |
| CVE-2026-126765 | debian: libc-bin | LOW | 2.41-12+deb13u5 | No fixed version | No fixed distro version advertised; retain and track upstream/distro security updates |
| CVE-2026-115819 | debian: libc6 | MEDIUM | 2.41-12+deb13u5 | No fixed version | No fixed distro version advertised; retain and track upstream/distro security updates |
| CVE-2026-121757 | debian: libc6 | MEDIUM | 2.41-12+deb13u5 | No fixed version | No fixed distro version advertised; retain and track upstream/distro security updates |
| CVE-2026-121758 | debian: libc6 | MEDIUM | 2.41-12+deb13u5 | No fixed version | No fixed distro version advertised; retain and track upstream/distro security updates |
| CVE-2026-124024 | debian: libc6 | MEDIUM | 2.41-12+deb13u5 | No fixed version | No fixed distro version advertised; retain and track upstream/distro security updates |
| CVE-2026-84243 | debian: libc6 | MEDIUM | 2.41-12+deb13u5 | No fixed version | No fixed distro version advertised; retain and track upstream/distro security updates |
| CVE-2010-4756 | debian: libc6 | LOW | 2.41-12+deb13u5 | No fixed version | No fixed distro version advertised; retain and track upstream/distro security updates |
| CVE-2018-20796 | debian: libc6 | LOW | 2.41-12+deb13u5 | No fixed version | No fixed distro version advertised; retain and track upstream/distro security updates |
| CVE-2019-1010022 | debian: libc6 | LOW | 2.41-12+deb13u5 | No fixed version | No fixed distro version advertised; retain and track upstream/distro security updates |
| CVE-2019-1010023 | debian: libc6 | LOW | 2.41-12+deb13u5 | No fixed version | No fixed distro version advertised; retain and track upstream/distro security updates |
| CVE-2019-1010024 | debian: libc6 | LOW | 2.41-12+deb13u5 | No fixed version | No fixed distro version advertised; retain and track upstream/distro security updates |
| CVE-2019-1010025 | debian: libc6 | LOW | 2.41-12+deb13u5 | No fixed version | No fixed distro version advertised; retain and track upstream/distro security updates |
| CVE-2019-9192 | debian: libc6 | LOW | 2.41-12+deb13u5 | No fixed version | No fixed distro version advertised; retain and track upstream/distro security updates |
| CVE-2026-100290 | debian: libc6 | LOW | 2.41-12+deb13u5 | No fixed version | No fixed distro version advertised; retain and track upstream/distro security updates |
| CVE-2026-126765 | debian: libc6 | LOW | 2.41-12+deb13u5 | No fixed version | No fixed distro version advertised; retain and track upstream/distro security updates |
| CVE-2026-102010 | debian: libgcc-s1 | MEDIUM | 14.2.0-19 | No fixed version | No fixed distro version advertised; retain and track upstream/distro security updates |
| CVE-2026-114690 | debian: libgcc-s1 | MEDIUM | 14.2.0-19 | No fixed version | No fixed distro version advertised; retain and track upstream/distro security updates |
| CVE-2026-114691 | debian: libgcc-s1 | MEDIUM | 14.2.0-19 | No fixed version | No fixed distro version advertised; retain and track upstream/distro security updates |
| CVE-2026-115455 | debian: libgcc-s1 | MEDIUM | 14.2.0-19 | No fixed version | No fixed distro version advertised; retain and track upstream/distro security updates |
| CVE-2026-125709 | debian: libgcc-s1 | MEDIUM | 14.2.0-19 | No fixed version | No fixed distro version advertised; retain and track upstream/distro security updates |
| CVE-2026-95619 | debian: libgcc-s1 | MEDIUM | 14.2.0-19 | No fixed version | No fixed distro version advertised; retain and track upstream/distro security updates |
| CVE-2026-115456 | debian: libgcc-s1 | LOW | 14.2.0-19 | No fixed version | No fixed distro version advertised; retain and track upstream/distro security updates |
| CVE-2026-76642 | debian: liblastlog2-2 | HIGH | 2.41.5-0+deb13u1 | No fixed version | No fixed distro version advertised; retain and track upstream/distro security updates |
| CVE-2026-78408 | debian: liblastlog2-2 | HIGH | 2.41.5-0+deb13u1 | No fixed version | No fixed distro version advertised; retain and track upstream/distro security updates |
| CVE-2026-78409 | debian: liblastlog2-2 | HIGH | 2.41.5-0+deb13u1 | No fixed version | No fixed distro version advertised; retain and track upstream/distro security updates |
| CVE-2026-78410 | debian: liblastlog2-2 | HIGH | 2.41.5-0+deb13u1 | No fixed version | No fixed distro version advertised; retain and track upstream/distro security updates |
| CVE-2026-3184 | debian: liblastlog2-2 | MEDIUM | 2.41.5-0+deb13u1 | No fixed version | No fixed distro version advertised; retain and track upstream/distro security updates |
| CVE-2022-0563 | debian: liblastlog2-2 | LOW | 2.41.5-0+deb13u1 | No fixed version | No fixed distro version advertised; retain and track upstream/distro security updates |
| TEMP-0000000-071C74 | debian: liblzma5 | UNKNOWN | 5.8.1-1+deb13u2 | No fixed version | No fixed distro version advertised; retain and track upstream/distro security updates |
| TEMP-0000000-6EAC3E | debian: liblzma5 | UNKNOWN | 5.8.1-1+deb13u2 | No fixed version | No fixed distro version advertised; retain and track upstream/distro security updates |
| TEMP-0000000-BA0480 | debian: liblzma5 | UNKNOWN | 5.8.1-1+deb13u2 | No fixed version | No fixed distro version advertised; retain and track upstream/distro security updates |
| CVE-2026-76642 | debian: libmount1 | HIGH | 2.41.5-0+deb13u1 | No fixed version | No fixed distro version advertised; retain and track upstream/distro security updates |
| CVE-2026-78408 | debian: libmount1 | HIGH | 2.41.5-0+deb13u1 | No fixed version | No fixed distro version advertised; retain and track upstream/distro security updates |
| CVE-2026-78409 | debian: libmount1 | HIGH | 2.41.5-0+deb13u1 | No fixed version | No fixed distro version advertised; retain and track upstream/distro security updates |
| CVE-2026-78410 | debian: libmount1 | HIGH | 2.41.5-0+deb13u1 | No fixed version | No fixed distro version advertised; retain and track upstream/distro security updates |
| CVE-2026-3184 | debian: libmount1 | MEDIUM | 2.41.5-0+deb13u1 | No fixed version | No fixed distro version advertised; retain and track upstream/distro security updates |
| CVE-2022-0563 | debian: libmount1 | LOW | 2.41.5-0+deb13u1 | No fixed version | No fixed distro version advertised; retain and track upstream/distro security updates |
| CVE-2025-69720 | debian: libncursesw6 | HIGH | 6.5+20250216-2 | No fixed version | No fixed distro version advertised; retain and track upstream/distro security updates |
| CVE-2025-6141 | debian: libncursesw6 | LOW | 6.5+20250216-2 | No fixed version | No fixed distro version advertised; retain and track upstream/distro security updates |
| CVE-2026-54411 | debian: libpam-modules | MEDIUM | 1.7.0-5 | No fixed version | No fixed distro version advertised; retain and track upstream/distro security updates |
| CVE-2026-137898 | debian: libpam-modules | LOW | 1.7.0-5 | No fixed version | No fixed distro version advertised; retain and track upstream/distro security updates |
| CVE-2026-54411 | debian: libpam-modules-bin | MEDIUM | 1.7.0-5 | No fixed version | No fixed distro version advertised; retain and track upstream/distro security updates |
| CVE-2026-137898 | debian: libpam-modules-bin | LOW | 1.7.0-5 | No fixed version | No fixed distro version advertised; retain and track upstream/distro security updates |
| CVE-2026-54411 | debian: libpam-runtime | MEDIUM | 1.7.0-5 | No fixed version | No fixed distro version advertised; retain and track upstream/distro security updates |
| CVE-2026-137898 | debian: libpam-runtime | LOW | 1.7.0-5 | No fixed version | No fixed distro version advertised; retain and track upstream/distro security updates |
| CVE-2026-54411 | debian: libpam0g | MEDIUM | 1.7.0-5 | No fixed version | No fixed distro version advertised; retain and track upstream/distro security updates |
| CVE-2026-137898 | debian: libpam0g | LOW | 1.7.0-5 | No fixed version | No fixed distro version advertised; retain and track upstream/distro security updates |
| TEMP-0000000-402D17 | debian: libseccomp2 | UNKNOWN | 2.6.0-2 | No fixed version | No fixed distro version advertised; retain and track upstream/distro security updates |
| TEMP-0000000-414660 | debian: libseccomp2 | UNKNOWN | 2.6.0-2 | No fixed version | No fixed distro version advertised; retain and track upstream/distro security updates |
| TEMP-0000000-43231F | debian: libseccomp2 | UNKNOWN | 2.6.0-2 | No fixed version | No fixed distro version advertised; retain and track upstream/distro security updates |
| TEMP-0000000-AE2C66 | debian: libseccomp2 | UNKNOWN | 2.6.0-2 | No fixed version | No fixed distro version advertised; retain and track upstream/distro security updates |
| TEMP-0000000-ED49F3 | debian: libseccomp2 | UNKNOWN | 2.6.0-2 | No fixed version | No fixed distro version advertised; retain and track upstream/distro security updates |
| TEMP-0000000-F88C7E | debian: libseccomp2 | UNKNOWN | 2.6.0-2 | No fixed version | No fixed distro version advertised; retain and track upstream/distro security updates |
| TEMP-0000000-FCA4C0 | debian: libseccomp2 | UNKNOWN | 2.6.0-2 | No fixed version | No fixed distro version advertised; retain and track upstream/distro security updates |
| CVE-2026-76642 | debian: libsmartcols1 | HIGH | 2.41.5-0+deb13u1 | No fixed version | No fixed distro version advertised; retain and track upstream/distro security updates |
| CVE-2026-78408 | debian: libsmartcols1 | HIGH | 2.41.5-0+deb13u1 | No fixed version | No fixed distro version advertised; retain and track upstream/distro security updates |
| CVE-2026-78409 | debian: libsmartcols1 | HIGH | 2.41.5-0+deb13u1 | No fixed version | No fixed distro version advertised; retain and track upstream/distro security updates |
| CVE-2026-78410 | debian: libsmartcols1 | HIGH | 2.41.5-0+deb13u1 | No fixed version | No fixed distro version advertised; retain and track upstream/distro security updates |
| CVE-2026-3184 | debian: libsmartcols1 | MEDIUM | 2.41.5-0+deb13u1 | No fixed version | No fixed distro version advertised; retain and track upstream/distro security updates |
| CVE-2022-0563 | debian: libsmartcols1 | LOW | 2.41.5-0+deb13u1 | No fixed version | No fixed distro version advertised; retain and track upstream/distro security updates |
| CVE-2026-119373 | debian: libsqlite3-0 | HIGH | 3.46.1-7+deb13u2 | No fixed version | No fixed distro version advertised; retain and track upstream/distro security updates |
| CVE-2026-119374 | debian: libsqlite3-0 | HIGH | 3.46.1-7+deb13u2 | No fixed version | No fixed distro version advertised; retain and track upstream/distro security updates |
| CVE-2026-119379 | debian: libsqlite3-0 | HIGH | 3.46.1-7+deb13u2 | No fixed version | No fixed distro version advertised; retain and track upstream/distro security updates |
| CVE-2026-119371 | debian: libsqlite3-0 | MEDIUM | 3.46.1-7+deb13u2 | No fixed version | No fixed distro version advertised; retain and track upstream/distro security updates |
| CVE-2026-119372 | debian: libsqlite3-0 | MEDIUM | 3.46.1-7+deb13u2 | No fixed version | No fixed distro version advertised; retain and track upstream/distro security updates |
| CVE-2026-119375 | debian: libsqlite3-0 | MEDIUM | 3.46.1-7+deb13u2 | No fixed version | No fixed distro version advertised; retain and track upstream/distro security updates |
| CVE-2026-119376 | debian: libsqlite3-0 | MEDIUM | 3.46.1-7+deb13u2 | No fixed version | No fixed distro version advertised; retain and track upstream/distro security updates |
| CVE-2026-119378 | debian: libsqlite3-0 | MEDIUM | 3.46.1-7+deb13u2 | No fixed version | No fixed distro version advertised; retain and track upstream/distro security updates |
| CVE-2026-119591 | debian: libsqlite3-0 | MEDIUM | 3.46.1-7+deb13u2 | No fixed version | No fixed distro version advertised; retain and track upstream/distro security updates |
| CVE-2026-50812 | debian: libsqlite3-0 | MEDIUM | 3.46.1-7+deb13u2 | No fixed version | No fixed distro version advertised; retain and track upstream/distro security updates |
| CVE-2026-50813 | debian: libsqlite3-0 | MEDIUM | 3.46.1-7+deb13u2 | No fixed version | No fixed distro version advertised; retain and track upstream/distro security updates |
| CVE-2021-45346 | debian: libsqlite3-0 | LOW | 3.46.1-7+deb13u2 | No fixed version | No fixed distro version advertised; retain and track upstream/distro security updates |
| CVE-2025-70873 | debian: libsqlite3-0 | LOW | 3.46.1-7+deb13u2 | No fixed version | No fixed distro version advertised; retain and track upstream/distro security updates |
| CVE-2026-119377 | debian: libsqlite3-0 | LOW | 3.46.1-7+deb13u2 | No fixed version | No fixed distro version advertised; retain and track upstream/distro security updates |
| CVE-2026-107494 | debian: libssl3t64 | HIGH | 3.5.9-1~deb13u1 | 3.5.10-1~deb13u1 | Resolved by distro package security update |
| CVE-2026-124709 | debian: libssl3t64 | HIGH | 3.5.9-1~deb13u1 | 3.5.10-1~deb13u1 | Resolved by distro package security update |
| CVE-2026-107496 | debian: libssl3t64 | MEDIUM | 3.5.9-1~deb13u1 | 3.5.10-1~deb13u1 | Resolved by distro package security update |
| CVE-2026-121482 | debian: libssl3t64 | MEDIUM | 3.5.9-1~deb13u1 | 3.5.10-1~deb13u1 | Resolved by distro package security update |
| CVE-2026-35190 | debian: libssl3t64 | MEDIUM | 3.5.9-1~deb13u1 | 3.5.10-1~deb13u1 | Resolved by distro package security update |
| CVE-2026-84786 | debian: libssl3t64 | MEDIUM | 3.5.9-1~deb13u1 | 3.5.10-1~deb13u1 | Resolved by distro package security update |
| CVE-2026-95690 | debian: libssl3t64 | MEDIUM | 3.5.9-1~deb13u1 | No fixed version | No fixed distro version advertised; retain and track upstream/distro security updates |
| CVE-2026-95691 | debian: libssl3t64 | MEDIUM | 3.5.9-1~deb13u1 | 3.5.10-1~deb13u1 | Resolved by distro package security update |
| CVE-2026-95692 | debian: libssl3t64 | MEDIUM | 3.5.9-1~deb13u1 | 3.5.10-1~deb13u1 | Resolved by distro package security update |
| CVE-2026-107493 | debian: libssl3t64 | LOW | 3.5.9-1~deb13u1 | 3.5.10-1~deb13u1 | Resolved by distro package security update |
| CVE-2026-120666 | debian: libssl3t64 | LOW | 3.5.9-1~deb13u1 | 3.5.10-1~deb13u1 | Resolved by distro package security update |
| CVE-2026-121481 | debian: libssl3t64 | LOW | 3.5.9-1~deb13u1 | No fixed version | No fixed distro version advertised; retain and track upstream/distro security updates |
| CVE-2026-84785 | debian: libssl3t64 | LOW | 3.5.9-1~deb13u1 | 3.5.10-1~deb13u1 | Resolved by distro package security update |
| CVE-2026-88822 | debian: libssl3t64 | LOW | 3.5.9-1~deb13u1 | 3.5.10-1~deb13u1 | Resolved by distro package security update |
| CVE-2026-88823 | debian: libssl3t64 | LOW | 3.5.9-1~deb13u1 | 3.5.10-1~deb13u1 | Resolved by distro package security update |
| CVE-2026-102010 | debian: libstdc++6 | MEDIUM | 14.2.0-19 | No fixed version | No fixed distro version advertised; retain and track upstream/distro security updates |
| CVE-2026-114690 | debian: libstdc++6 | MEDIUM | 14.2.0-19 | No fixed version | No fixed distro version advertised; retain and track upstream/distro security updates |
| CVE-2026-114691 | debian: libstdc++6 | MEDIUM | 14.2.0-19 | No fixed version | No fixed distro version advertised; retain and track upstream/distro security updates |
| CVE-2026-115455 | debian: libstdc++6 | MEDIUM | 14.2.0-19 | No fixed version | No fixed distro version advertised; retain and track upstream/distro security updates |
| CVE-2026-125709 | debian: libstdc++6 | MEDIUM | 14.2.0-19 | No fixed version | No fixed distro version advertised; retain and track upstream/distro security updates |
| CVE-2026-95619 | debian: libstdc++6 | MEDIUM | 14.2.0-19 | No fixed version | No fixed distro version advertised; retain and track upstream/distro security updates |
| CVE-2026-115456 | debian: libstdc++6 | LOW | 14.2.0-19 | No fixed version | No fixed distro version advertised; retain and track upstream/distro security updates |
| CVE-2026-16742 | debian: libsystemd0 | HIGH | 257.13-1~deb13u1 | No fixed version | No fixed distro version advertised; retain and track upstream/distro security updates |
| CVE-2026-15059 | debian: libsystemd0 | MEDIUM | 257.13-1~deb13u1 | No fixed version | No fixed distro version advertised; retain and track upstream/distro security updates |
| CVE-2013-4392 | debian: libsystemd0 | LOW | 257.13-1~deb13u1 | No fixed version | No fixed distro version advertised; retain and track upstream/distro security updates |
| CVE-2023-31437 | debian: libsystemd0 | LOW | 257.13-1~deb13u1 | No fixed version | No fixed distro version advertised; retain and track upstream/distro security updates |
| CVE-2023-31438 | debian: libsystemd0 | LOW | 257.13-1~deb13u1 | No fixed version | No fixed distro version advertised; retain and track upstream/distro security updates |
| CVE-2023-31439 | debian: libsystemd0 | LOW | 257.13-1~deb13u1 | No fixed version | No fixed distro version advertised; retain and track upstream/distro security updates |
| CVE-2025-69720 | debian: libtinfo6 | HIGH | 6.5+20250216-2 | No fixed version | No fixed distro version advertised; retain and track upstream/distro security updates |
| CVE-2025-6141 | debian: libtinfo6 | LOW | 6.5+20250216-2 | No fixed version | No fixed distro version advertised; retain and track upstream/distro security updates |
| CVE-2026-16742 | debian: libudev1 | HIGH | 257.13-1~deb13u1 | No fixed version | No fixed distro version advertised; retain and track upstream/distro security updates |
| CVE-2026-15059 | debian: libudev1 | MEDIUM | 257.13-1~deb13u1 | No fixed version | No fixed distro version advertised; retain and track upstream/distro security updates |
| CVE-2013-4392 | debian: libudev1 | LOW | 257.13-1~deb13u1 | No fixed version | No fixed distro version advertised; retain and track upstream/distro security updates |
| CVE-2023-31437 | debian: libudev1 | LOW | 257.13-1~deb13u1 | No fixed version | No fixed distro version advertised; retain and track upstream/distro security updates |
| CVE-2023-31438 | debian: libudev1 | LOW | 257.13-1~deb13u1 | No fixed version | No fixed distro version advertised; retain and track upstream/distro security updates |
| CVE-2023-31439 | debian: libudev1 | LOW | 257.13-1~deb13u1 | No fixed version | No fixed distro version advertised; retain and track upstream/distro security updates |
| CVE-2026-76642 | debian: libuuid1 | HIGH | 2.41.5-0+deb13u1 | No fixed version | No fixed distro version advertised; retain and track upstream/distro security updates |
| CVE-2026-78408 | debian: libuuid1 | HIGH | 2.41.5-0+deb13u1 | No fixed version | No fixed distro version advertised; retain and track upstream/distro security updates |
| CVE-2026-78409 | debian: libuuid1 | HIGH | 2.41.5-0+deb13u1 | No fixed version | No fixed distro version advertised; retain and track upstream/distro security updates |
| CVE-2026-78410 | debian: libuuid1 | HIGH | 2.41.5-0+deb13u1 | No fixed version | No fixed distro version advertised; retain and track upstream/distro security updates |
| CVE-2026-3184 | debian: libuuid1 | MEDIUM | 2.41.5-0+deb13u1 | No fixed version | No fixed distro version advertised; retain and track upstream/distro security updates |
| CVE-2022-0563 | debian: libuuid1 | LOW | 2.41.5-0+deb13u1 | No fixed version | No fixed distro version advertised; retain and track upstream/distro security updates |
| CVE-2026-124851 | debian: libzstd1 | HIGH | 1.5.7+dfsg-1 | 1.5.7+dfsg-1+deb13u1 | Resolved by distro package security update |
| CVE-2026-76642 | debian: login | HIGH | 1:4.16.0-2+really2.41.5-0+deb13u1 | No fixed version | No fixed distro version advertised; retain and track upstream/distro security updates |
| CVE-2026-78408 | debian: login | HIGH | 1:4.16.0-2+really2.41.5-0+deb13u1 | No fixed version | No fixed distro version advertised; retain and track upstream/distro security updates |
| CVE-2026-78409 | debian: login | HIGH | 1:4.16.0-2+really2.41.5-0+deb13u1 | No fixed version | No fixed distro version advertised; retain and track upstream/distro security updates |
| CVE-2026-78410 | debian: login | HIGH | 1:4.16.0-2+really2.41.5-0+deb13u1 | No fixed version | No fixed distro version advertised; retain and track upstream/distro security updates |
| CVE-2026-3184 | debian: login | MEDIUM | 1:4.16.0-2+really2.41.5-0+deb13u1 | No fixed version | No fixed distro version advertised; retain and track upstream/distro security updates |
| CVE-2022-0563 | debian: login | LOW | 1:4.16.0-2+really2.41.5-0+deb13u1 | No fixed version | No fixed distro version advertised; retain and track upstream/distro security updates |
| CVE-2007-5686 | debian: login.defs | LOW | 1:4.17.4-2 | No fixed version | No fixed distro version advertised; retain and track upstream/distro security updates |
| CVE-2024-56433 | debian: login.defs | LOW | 1:4.17.4-2 | No fixed version | No fixed distro version advertised; retain and track upstream/distro security updates |
| CVE-2026-135901 | debian: login.defs | LOW | 1:4.17.4-2 | 1:4.17.4-2+deb13u1 | Resolved by distro package security update |
| TEMP-0628843-DBAD28 | debian: login.defs | LOW | 1:4.17.4-2 | No fixed version | No fixed distro version advertised; retain and track upstream/distro security updates |
| CVE-2026-76642 | debian: mount | HIGH | 2.41.5-0+deb13u1 | No fixed version | No fixed distro version advertised; retain and track upstream/distro security updates |
| CVE-2026-78408 | debian: mount | HIGH | 2.41.5-0+deb13u1 | No fixed version | No fixed distro version advertised; retain and track upstream/distro security updates |
| CVE-2026-78409 | debian: mount | HIGH | 2.41.5-0+deb13u1 | No fixed version | No fixed distro version advertised; retain and track upstream/distro security updates |
| CVE-2026-78410 | debian: mount | HIGH | 2.41.5-0+deb13u1 | No fixed version | No fixed distro version advertised; retain and track upstream/distro security updates |
| CVE-2026-3184 | debian: mount | MEDIUM | 2.41.5-0+deb13u1 | No fixed version | No fixed distro version advertised; retain and track upstream/distro security updates |
| CVE-2022-0563 | debian: mount | LOW | 2.41.5-0+deb13u1 | No fixed version | No fixed distro version advertised; retain and track upstream/distro security updates |
| CVE-2025-69720 | debian: ncurses-base | HIGH | 6.5+20250216-2 | No fixed version | No fixed distro version advertised; retain and track upstream/distro security updates |
| CVE-2025-6141 | debian: ncurses-base | LOW | 6.5+20250216-2 | No fixed version | No fixed distro version advertised; retain and track upstream/distro security updates |
| CVE-2025-69720 | debian: ncurses-bin | HIGH | 6.5+20250216-2 | No fixed version | No fixed distro version advertised; retain and track upstream/distro security updates |
| CVE-2025-6141 | debian: ncurses-bin | LOW | 6.5+20250216-2 | No fixed version | No fixed distro version advertised; retain and track upstream/distro security updates |
| CVE-2026-107494 | debian: openssl | HIGH | 3.5.9-1~deb13u1 | 3.5.10-1~deb13u1 | Resolved by distro package security update |
| CVE-2026-124709 | debian: openssl | HIGH | 3.5.9-1~deb13u1 | 3.5.10-1~deb13u1 | Resolved by distro package security update |
| CVE-2026-107496 | debian: openssl | MEDIUM | 3.5.9-1~deb13u1 | 3.5.10-1~deb13u1 | Resolved by distro package security update |
| CVE-2026-121482 | debian: openssl | MEDIUM | 3.5.9-1~deb13u1 | 3.5.10-1~deb13u1 | Resolved by distro package security update |
| CVE-2026-35190 | debian: openssl | MEDIUM | 3.5.9-1~deb13u1 | 3.5.10-1~deb13u1 | Resolved by distro package security update |
| CVE-2026-84786 | debian: openssl | MEDIUM | 3.5.9-1~deb13u1 | 3.5.10-1~deb13u1 | Resolved by distro package security update |
| CVE-2026-95690 | debian: openssl | MEDIUM | 3.5.9-1~deb13u1 | No fixed version | No fixed distro version advertised; retain and track upstream/distro security updates |
| CVE-2026-95691 | debian: openssl | MEDIUM | 3.5.9-1~deb13u1 | 3.5.10-1~deb13u1 | Resolved by distro package security update |
| CVE-2026-95692 | debian: openssl | MEDIUM | 3.5.9-1~deb13u1 | 3.5.10-1~deb13u1 | Resolved by distro package security update |
| CVE-2026-107493 | debian: openssl | LOW | 3.5.9-1~deb13u1 | 3.5.10-1~deb13u1 | Resolved by distro package security update |
| CVE-2026-120666 | debian: openssl | LOW | 3.5.9-1~deb13u1 | 3.5.10-1~deb13u1 | Resolved by distro package security update |
| CVE-2026-121481 | debian: openssl | LOW | 3.5.9-1~deb13u1 | No fixed version | No fixed distro version advertised; retain and track upstream/distro security updates |
| CVE-2026-84785 | debian: openssl | LOW | 3.5.9-1~deb13u1 | 3.5.10-1~deb13u1 | Resolved by distro package security update |
| CVE-2026-88822 | debian: openssl | LOW | 3.5.9-1~deb13u1 | 3.5.10-1~deb13u1 | Resolved by distro package security update |
| CVE-2026-88823 | debian: openssl | LOW | 3.5.9-1~deb13u1 | 3.5.10-1~deb13u1 | Resolved by distro package security update |
| CVE-2026-107494 | debian: openssl-provider-legacy | HIGH | 3.5.9-1~deb13u1 | 3.5.10-1~deb13u1 | Resolved by distro package security update |
| CVE-2026-124709 | debian: openssl-provider-legacy | HIGH | 3.5.9-1~deb13u1 | 3.5.10-1~deb13u1 | Resolved by distro package security update |
| CVE-2026-107496 | debian: openssl-provider-legacy | MEDIUM | 3.5.9-1~deb13u1 | 3.5.10-1~deb13u1 | Resolved by distro package security update |
| CVE-2026-121482 | debian: openssl-provider-legacy | MEDIUM | 3.5.9-1~deb13u1 | 3.5.10-1~deb13u1 | Resolved by distro package security update |
| CVE-2026-35190 | debian: openssl-provider-legacy | MEDIUM | 3.5.9-1~deb13u1 | 3.5.10-1~deb13u1 | Resolved by distro package security update |
| CVE-2026-84786 | debian: openssl-provider-legacy | MEDIUM | 3.5.9-1~deb13u1 | 3.5.10-1~deb13u1 | Resolved by distro package security update |
| CVE-2026-95690 | debian: openssl-provider-legacy | MEDIUM | 3.5.9-1~deb13u1 | No fixed version | No fixed distro version advertised; retain and track upstream/distro security updates |
| CVE-2026-95691 | debian: openssl-provider-legacy | MEDIUM | 3.5.9-1~deb13u1 | 3.5.10-1~deb13u1 | Resolved by distro package security update |
| CVE-2026-95692 | debian: openssl-provider-legacy | MEDIUM | 3.5.9-1~deb13u1 | 3.5.10-1~deb13u1 | Resolved by distro package security update |
| CVE-2026-107493 | debian: openssl-provider-legacy | LOW | 3.5.9-1~deb13u1 | 3.5.10-1~deb13u1 | Resolved by distro package security update |
| CVE-2026-120666 | debian: openssl-provider-legacy | LOW | 3.5.9-1~deb13u1 | 3.5.10-1~deb13u1 | Resolved by distro package security update |
| CVE-2026-121481 | debian: openssl-provider-legacy | LOW | 3.5.9-1~deb13u1 | No fixed version | No fixed distro version advertised; retain and track upstream/distro security updates |
| CVE-2026-84785 | debian: openssl-provider-legacy | LOW | 3.5.9-1~deb13u1 | 3.5.10-1~deb13u1 | Resolved by distro package security update |
| CVE-2026-88822 | debian: openssl-provider-legacy | LOW | 3.5.9-1~deb13u1 | 3.5.10-1~deb13u1 | Resolved by distro package security update |
| CVE-2026-88823 | debian: openssl-provider-legacy | LOW | 3.5.9-1~deb13u1 | 3.5.10-1~deb13u1 | Resolved by distro package security update |
| CVE-2007-5686 | debian: passwd | LOW | 1:4.17.4-2 | No fixed version | No fixed distro version advertised; retain and track upstream/distro security updates |
| CVE-2024-56433 | debian: passwd | LOW | 1:4.17.4-2 | No fixed version | No fixed distro version advertised; retain and track upstream/distro security updates |
| CVE-2026-135901 | debian: passwd | LOW | 1:4.17.4-2 | 1:4.17.4-2+deb13u1 | Resolved by distro package security update |
| TEMP-0628843-DBAD28 | debian: passwd | LOW | 1:4.17.4-2 | No fixed version | No fixed distro version advertised; retain and track upstream/distro security updates |
| CVE-2026-9538 | debian: perl-base | HIGH | 5.40.1-6+deb13u1 | No fixed version | No fixed distro version advertised; retain and track upstream/distro security updates |
| CVE-2026-15534 | debian: perl-base | MEDIUM | 5.40.1-6+deb13u1 | No fixed version | No fixed distro version advertised; retain and track upstream/distro security updates |
| CVE-2026-82560 | debian: perl-base | MEDIUM | 5.40.1-6+deb13u1 | No fixed version | No fixed distro version advertised; retain and track upstream/distro security updates |
| CVE-2011-4116 | debian: perl-base | LOW | 5.40.1-6+deb13u1 | No fixed version | No fixed distro version advertised; retain and track upstream/distro security updates |
| CVE-2026-40558 | debian: perl-base | UNKNOWN | 5.40.1-6+deb13u1 | No fixed version | No fixed distro version advertised; retain and track upstream/distro security updates |
| TEMP-0517018-A83CE6 | debian: sysvinit-utils | LOW | 3.14-4 | No fixed version | No fixed distro version advertised; retain and track upstream/distro security updates |
| CVE-2026-18477 | debian: tar | MEDIUM | 1.35+dfsg-3.1 | No fixed version | No fixed distro version advertised; retain and track upstream/distro security updates |
| CVE-2026-18508 | debian: tar | MEDIUM | 1.35+dfsg-3.1 | No fixed version | No fixed distro version advertised; retain and track upstream/distro security updates |
| CVE-2026-5704 | debian: tar | MEDIUM | 1.35+dfsg-3.1 | No fixed version | No fixed distro version advertised; retain and track upstream/distro security updates |
| CVE-2005-2541 | debian: tar | LOW | 1.35+dfsg-3.1 | No fixed version | No fixed distro version advertised; retain and track upstream/distro security updates |
| TEMP-0290435-0B57B5 | debian: tar | LOW | 1.35+dfsg-3.1 | No fixed version | No fixed distro version advertised; retain and track upstream/distro security updates |
| CVE-2026-76642 | debian: util-linux | HIGH | 2.41.5-0+deb13u1 | No fixed version | No fixed distro version advertised; retain and track upstream/distro security updates |
| CVE-2026-78408 | debian: util-linux | HIGH | 2.41.5-0+deb13u1 | No fixed version | No fixed distro version advertised; retain and track upstream/distro security updates |
| CVE-2026-78409 | debian: util-linux | HIGH | 2.41.5-0+deb13u1 | No fixed version | No fixed distro version advertised; retain and track upstream/distro security updates |
| CVE-2026-78410 | debian: util-linux | HIGH | 2.41.5-0+deb13u1 | No fixed version | No fixed distro version advertised; retain and track upstream/distro security updates |
| CVE-2026-3184 | debian: util-linux | MEDIUM | 2.41.5-0+deb13u1 | No fixed version | No fixed distro version advertised; retain and track upstream/distro security updates |
| CVE-2022-0563 | debian: util-linux | LOW | 2.41.5-0+deb13u1 | No fixed version | No fixed distro version advertised; retain and track upstream/distro security updates |
| CVE-2026-114613 | python-pkg: msgpack | HIGH | 1.1.2 | 1.2.3 | Removed unused pip/ensurepip packaged code from runtime |
| GHSA-6v7p-g79w-8964 | python-pkg: msgpack | HIGH | 1.1.2 | 1.2.1 | Removed unused pip/ensurepip packaged code from runtime |
| CVE-2025-47273 | python-pkg: setuptools | HIGH | 70.3.0 | 78.1.1 | Removed unused pip/ensurepip packaged code from runtime |
| CVE-2026-59890 | python-pkg: setuptools | MEDIUM | 70.3.0 | 83.0.0 | Removed unused pip/ensurepip packaged code from runtime |
| GHSA-xmj3-9gf7-h52w | python-pkg: setuptools | LOW | 70.3.0 | 84.1.0 | Removed unused pip/ensurepip packaged code from runtime |
| CVE-2026-97687 | python-pkg: urllib3 | HIGH | 2.7.0 | 2.8.0 | Removed unused pip/ensurepip packaged code from runtime |
| CVE-2026-97689 | python-pkg: urllib3 | HIGH | 2.7.0 | 2.8.0 | Removed unused pip/ensurepip packaged code from runtime |
| CVE-2026-97688 | python-pkg: urllib3 | MEDIUM | 2.7.0 | 2.8.0 | Removed unused pip/ensurepip packaged code from runtime |
| CVE-2023-49092 | rustbinary: rsa | MEDIUM | 0.9.10 | 0.10.0 | uv/uvx removed from runtime; build-only tooling |
| GHSA-2mjx-qc3c-rqvc | rustbinary: rustls | MEDIUM | 0.23.43 | 0.23.45 | uv/uvx removed from runtime; build-only tooling |
| GHSA-c8m5-c952-6cm4 | rustbinary: rustls | MEDIUM | 0.23.43 | 0.23.46, 0.24.0-dev.2 | uv/uvx removed from runtime; build-only tooling |
| GHSA-h2v8-394m-p7vv | rustbinary: rustls | LOW | 0.23.43 | 0.23.46, 0.24.0-dev.2 | uv/uvx removed from runtime; build-only tooling |
| GHSA-w44r-93j7-qv28 | rustbinary: rustls | LOW | 0.23.43 | 0.23.46, 0.24.0-dev.2 | uv/uvx removed from runtime; build-only tooling |
| CVE-2026-104843 | rustbinary: uv | MEDIUM | 0.12.7 | 0.12.18 | uv/uvx removed from runtime; build-only tooling |
| CVE-2023-49092 | rustbinary: rsa | MEDIUM | 0.9.10 | 0.10.0 | uv/uvx removed from runtime; build-only tooling |
| GHSA-2mjx-qc3c-rqvc | rustbinary: rustls | MEDIUM | 0.23.43 | 0.23.45 | uv/uvx removed from runtime; build-only tooling |
| GHSA-c8m5-c952-6cm4 | rustbinary: rustls | MEDIUM | 0.23.43 | 0.23.46, 0.24.0-dev.2 | uv/uvx removed from runtime; build-only tooling |
| GHSA-h2v8-394m-p7vv | rustbinary: rustls | LOW | 0.23.43 | 0.23.46, 0.24.0-dev.2 | uv/uvx removed from runtime; build-only tooling |
| GHSA-w44r-93j7-qv28 | rustbinary: rustls | LOW | 0.23.43 | 0.23.46, 0.24.0-dev.2 | uv/uvx removed from runtime; build-only tooling |
| CVE-2026-104843 | rustbinary: uv | MEDIUM | 0.12.7 | 0.12.18 | uv/uvx removed from runtime; build-only tooling |

## Remaining scan counts

| Severity | Package/advisory findings |
| --- | ---: |
| CRITICAL | 0 |
| HIGH | 47 |
| MEDIUM | 62 |
| LOW | 72 |
| UNKNOWN | 12 |

All remaining findings are retained above. No advisory was suppressed. Keep the complete JSON as the hosted scan artifact after the first real run; the local reports were used to produce this inventory. Rescan after any image/dependency change and when the advisory database changes.
