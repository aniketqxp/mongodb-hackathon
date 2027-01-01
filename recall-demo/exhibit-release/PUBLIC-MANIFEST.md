# Public candidate manifest

Candidate: `recall-demo` commit `2a8d4ce1cbbba08e74281d0ba24082bbf52e7a47`. The four built files below match that commit byte for byte. The license notice was added for this candidate; no built file was modified. This is a proposed static release, not a deployment.

## Publication inventory

Publish only the five files listed below, retaining their relative paths. This manifest is release documentation and may accompany the inventory. Existing `RELEASE.md`, `desktop.png`, `mobile.png`, repository files, source, dependencies, and capture profiles are outside the publication inventory. Hashes are of raw file bytes (SHA-1 is not a Git blob ID).

| Relative path | Bytes | SHA-256 | SHA-1 (raw) |
| --- | ---: | --- | --- |
| `index.html` | 417 | `3b9973a0842e0136a42e47a92ecb82aa011aeb96cfe10294632692d174d7ad5b` | `b6b7f8a8a9c2f442c4ebf4763cd9518a4a421c23` |
| `assets/index-DimfXAly.js` | 286979 | `0033c26f53696578d27809c55ec57b18d7722e4dc9f800d9332b9ff701c0cce6` | `d94cb0e053b1a08ce50b937fce6f9caecc2ddd19` |
| `assets/index-f8D-p3eb.css` | 21494 | `3cdb6ef2e4a0d8181a508d66698b2ddfe71f0ca485076cf3800cbba938d56afe` | `75aa728d91e8e4c1da02423f7db7934ed2a8020e` |
| `original-ui.png` | 131571 | `c1f994b60c2528836142bfa77b8ea956331f22684b660c89fb83a6f41a189568` | `a6ebc5db83e87cbb44e44304d610aa6889ea9c03` |
| `THIRD-PARTY-LICENSES.txt` | 3127 | `9ebdc737e36c6136e90e34bf128f7921aa3f029d627deb3adc6127eb0252a8c0` | `6cc2cd56687af9d4e14e9fd2cdee88a1fab4baff` |

## Inspection and provenance

- Reviewed the exact HTML, JavaScript, CSS and image bytes for private records and identifiers, credentials, external endpoints and source-map references. No concrete private record or credential was identified. Pattern-based inspection cannot establish the absence of every possible identifier.
- The HTML loads the listed local script and stylesheet. URL literals in the script are W3C namespace identifiers and a React error-documentation link, not application service endpoints. The module-preload polyfill can fetch module links; no hardcoded external application API was found. No source-map directives or map references were found in the scoped text files.
- The PNG was visually inspected and contains the synthetic governed-feed capture. Its chunks are IHDR, IDAT and IEND only, with no text or EXIF metadata and no trailing bytes.
- The exhibit identifies its cases as synthetic, credits Greatness, Aniket, David and Jasmine, and distinguishes the original team concept from Aniket's later browser simulation. Existing visual content and reported metrics are unchanged.
- Dependency versions and license texts were checked against the local package metadata, lockfile and installed package licenses. The notice includes the MIT texts for React, React DOM, Scheduler and Framer Motion. It also includes tslib's 0BSD text conservatively; inclusion of tslib code in the bundle was not established. Build tools are not listed as bundled solely because they built the candidate.

No rebuild, repeat implementation, or repeat runtime verification was performed; the candidate files did not change. The license notice and this inventory were added without deploying the exhibit.
