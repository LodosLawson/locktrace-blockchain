# On-chain photos: design (draft 4, 2026-12-22)

Status: released with v2.39.0. The rules start at block 1509.

## Decisions made by the owner
- Compressed photo bytes are blockchain data. No outside storage, no automatic deletion.
- Price: 1 BCT per started KB + 0.10 BCT post fee. A photo report costs 2 BCT.
- A like on a photo costs 0.05 BCT and a comment 0.07 BCT (owner decision 2026-12-22). Text posts keep 0.01 and 0.02 BCT.
- Fee split from the activation height (owner decision 2026-12-21):
  - Posts, photos, photo reports and photo penalties: 50% treasury, 40% node runners, 10% observers.
  - Likes and comments on any post: 80% to the royalty owner, 20% to node runners and observers.
  - Always write the split as 50/40/10, never as "50% pool".
  - Built, waiting for the owner to confirm: the 40% is 20% block producer and 20% validators. The 20% of likes and comments is 8% producer, 8% validators and 4% observers.
  - A single validator gets less than its full share, as in V4 (40 falls to 25 points). Shares nobody earned stay in the treasury.
  - The exact 40/10 share needs V4 (block 2000, about 100 days away at 5 blocks a day). Before that the treasury gets its exact 50%, and nodes and observers share the other half by the V3 rule.
- First 5 rejected photos of a wallet are free. Later rejections cost the photo fee and pause uploads (15 min, then 1 day, 30-day window).
- Fully automatic. No human review. Likes and comments work as on text posts.
- V4 rewards activate at block 2000 as already coded.
- Only one node is live today; other VPSs and PCs will join later. Current VPS: 2 vCPU, 952 MB RAM.

## Facts in the current code
- `Block.hash` (v2+) covers the header only; `merkle_root` commits all transactions, in v3 including signatures.
- The server keeps every block and transaction in RAM. `node_runner.py` rewrites the whole chain JSON on each new block.
- HTTP body limit 1 MB. Nodes read at most 10 MB per response and fetch 100 blocks at a time; `len(blocks) < 100` means "end".
- `cr_validate_social_cuts` returns True for unknown transaction types. New types are therefore NOT rejected today by that function alone.
- `core/consensus_rules.py` is embedded byte-for-byte in `node_runner.py`.

## Proposal
### 1. Data layout
The photo is a mandatory block body section, separate from the transaction JSON (like segregated witness).
- Transaction `space_photo` has `extra_data.media = {id, bytes, codec, w, h}`; `id` is the full SHA-256 of the envelope bytes.
- The bytes live in table `chain_media(media_id PRIMARY KEY, bytes BLOB, size)` inside the same chain database, so the existing backup covers them.
- The Merkle root commits `media.id`, so it commits the bytes. A block is valid only when the node holds bytes with the same hash and size. A node must not advance past a block with missing media.
- Bytes are never kept in RAM with the chain; they are read on request.

### 2. Transactions (built; active from `SOCIAL_SPLIT_HEIGHT`, rejected before it)
| Type | Amount | Meaning |
|---|---|---|
| `space_photo` | 0.10 + ceil(bytes/1024) | publishes text and photo |
| `photo_penalty` | same amount as the refused photo | charged from the 6th rejection on; nothing is stored |
| `photo_report` | 2.00 | one per wallet and photo, not by its owner; 3 reports blur it |

Signed text, followed by `:timestamp:account nonce` as in all wallet actions:
- `SPACE_PHOTO:{network}:{author}:{media_id}:{bytes}:{codec}:{w}x{h}:{amount}:{sha256(handle newline text)}`
- `PHOTO_REPORT:{network}:{reporter}:{post_id}`

One signature backs either the photo or the penalty. `post_id` is derived from the signed text, so nobody can choose it.

### 3. AI verdict (built)
Scores can differ between CPUs, so they are not a consensus rule. A gate node signs `PHOTO_GATE:{network}:{verdict}:{sha256(signed text:user signature)}`.
- Verdicts: `publish` or `blur` for a photo, `reject` for a penalty.
- Allowed keys are in `CR_PHOTO_GATE_KEYS`, shared by server and node. It holds the key of the main node.
- The private key is read from the file in `BCT_PHOTO_GATE_KEY_FILE`. It must never enter Git.
- Blocks cannot prove that a rejection was the 6th one. That count is trusted to the gate node.

### 4. Limits
At most 3 photos and 800 KB of media per block. At most 256 KB per photo. 3 megapixels.

### 5. Sync
- `GET /api/v1/chain/media/<id>` returns raw bytes; nodes verify hash and size.
- Block ranges stay small because they only carry `media.id`.
- Nodes download media before accepting the block, with retries from several peers.
- Miners fetch the media of a block template before building on it.

### 6. Illegal content
Bytes stay on chain. Each node operator can refuse to SERVE one media id locally; the header and Merkle root stay verifiable.

## Progress
Built and tested locally:
- Fee split rule in the server and the node. It starts at `SOCIAL_SPLIT_HEIGHT` = 1509.
- From that height, like and comment royalties must go to the current royalty owner. They go to the treasury only if that wallet is closed. Block templates now drop stale royalty payments instead of sealing an invalid block.
- `chain_media` and `block_media` tables. A block and its photo bytes are saved in one database transaction or not at all.
- Photo, penalty and report transactions with the per-block limits. Extra photos wait for the next block.
- A post id that already exists is rejected, because it would move the royalties of the existing post.
- Signed texts with surrounding spaces are refused: the server accepted them, the node rejected the whole block.
- Server API: `GET /api/v1/photos/config`, `POST /api/v1/photos`, `GET /api/v1/photos/<media_id>`, `POST /api/v1/photos/<post_id>/report`. Files with camera or location data are refused. `withheld_photos.txt` in the data folder lists photos this operator does not serve (451).
- UI v2: photos are shared from the Space page only (owner decision 2026-12-22), with a quality slider and live price. The beta page, its API and its database code are removed.
- `pending_media.db` holds photos that wait for a block (64 MB limit).
- A block that could not be saved is withdrawn and not announced.
- Restoring from `blockchain.json` is refused when the chain contains photos, because that file has no photo bytes.

Follows, room upvotes and other room actions keep their current split.

## Work list from the storage and sync review (Neon, 2026-12-21)
1. Done: photo transactions, per-block limits and gate signature.
2. Done: media id is the full SHA-256.
3. Done: photo reading, caching and refusal list.
4. Done: signature, pause and balance are checked before the AI.
5. Done: `node_runner.py` downloads, checks, stores and serves photos, and does not mine a template whose photos it cannot get.
6. Not needed: photos are stored under their hash, so a reorganisation cannot remove a needed one.
7. Stop the automatic full `blockchain.json` export from `PHOTO_HEIGHT` on (memory use on the small VPS).
8. Snapshot sync: a node that skips old blocks also lacks their photos and must not claim a full archive.
9. Decided: a node with a missing photo keeps following the chain and retries, but does not attest that block.
10. All nodes and miners must be updated before `PHOTO_HEIGHT`.

## Open points
- No outside security review of this code exists: Carbon and the second Neon run were stopped without a report. Claude reviewed it alone.
- Two failures appeared once in a run of the new tests and never again in later runs (over 35). Cause not found.
- The start height is set right before release: it must be above the live height at that moment. Change them together with the release height.
