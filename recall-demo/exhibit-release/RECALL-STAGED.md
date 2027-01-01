# Recall staged candidate

Staged 2026-12-31 at approximately 01:32 ET, following the owner's Publish Recall selection. Reference: #799 / PR #800 `fb0e4859734437874a73a1f89a5197b73c08dafe`; manifest identifies candidate build commit `2a8d4ce1cbbba08e74281d0ba24082bbf52e7a47`.

- Team: `team_BSEzGUO22gwTJ9Px4ylzG8vS` (Hobby)
- Project: `aniket-recall`, `prj_MjOYlq0Min2rzfsPfPvHu3RXrwQs`
- Deployment: `dpl_HJuQeXDMwEvgnCE9MTDTnmtw75uF`
- Candidate: https://aniket-recall-64nby58ya-aniketqxps-projects.vercel.app
- Target: production, staged with `--skip-domain`; CLI returned `productionUrl: null`. No promotion or domain attachment was performed.
- Status: READY, independently confirmed by `vercel inspect`. Framework Other; Git not connected. No rebuild was invoked. The CLI reported a basic plan-default build machine and a two-second platform build stage.

## Exact upload inventory

Raw SHA-1 and SHA-256 were computed on the isolated static root before upload and matched the manifest and requested SHA-1s. The CLI dry run reported exactly these five files, 443,588 bytes total, and the same SHA-1s; no files were ignored.

| Path | Bytes | Raw SHA-1 | Raw SHA-256 |
| --- | ---: | --- | --- |
| `index.html` | 417 | `b6b7f8a8a9c2f442c4ebf4763cd9518a4a421c23` | `3b9973a0842e0136a42e47a92ecb82aa011aeb96cfe10294632692d174d7ad5b` |
| `assets/index-DimfXAly.js` | 286979 | `d94cb0e053b1a08ce50b937fce6f9caecc2ddd19` | `0033c26f53696578d27809c55ec57b18d7722e4dc9f800d9332b9ff701c0cce6` |
| `assets/index-f8D-p3eb.css` | 21494 | `75aa728d91e8e4c1da02423f7db7934ed2a8020e` | `3cdb6ef2e4a0d8181a508d66698b2ddfe71f0ca485076cf3800cbba938d56afe` |
| `original-ui.png` | 131571 | `a6ebc5db83e87cbb44e44304d610aa6889ea9c03` | `c1f994b60c2528836142bfa77b8ea956331f22684b660c89fb83a6f41a189568` |
| `THIRD-PARTY-LICENSES.txt` | 3127 | `6cc2cd56687af9d4e14e9fd2cdee88a1fab4baff` | `9ebdc737e36c6136e90e34bf128f7921aa3f029d627deb3adc6127eb0252a8c0` |

## Checks and limitations

- The deployment CLI returned READY, production target, and Vercel Authentication protection. A separate inspect confirmed READY and the candidate URL.
- An unauthenticated HTTP request to the actual candidate returned 302 to Vercel authentication. `vercel curl` also returned 302 in this environment. This does not verify page rendering or served bytes.
- The in-app browser host was unavailable. A native Chrome attempt encountered detected user input and then could not capture its window state. The candidate page, interactive recall, and mobile layout were therefore not verified in a browser. No claim of runtime success is made.
- The manifest, other screenshots, source, private records, and dependencies were not in the isolated upload root. No paid resource was intentionally provisioned; the team reports the Hobby plan. The hub was not changed.
