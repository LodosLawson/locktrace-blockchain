use rayon::prelude::*;
use sha2::{Digest, Sha256};

use crate::merkle;

pub const MAX_HASH_BATCH: usize = 50_000;
pub const MAX_PAYLOAD_BYTES: usize = 1_048_576;
pub const MAX_CHAIN_VERIFY_BLOCKS: usize = 200_000;

/// Parallel SHA-256 hex hashing of pre-serialized canonical payloads.
/// Python owns canonical JSON formatting (SSOT), eliminating any cross-language serialization drift.
pub fn batch_sha256_hex(payloads: &[String]) -> Result<Vec<String>, String> {
    if payloads.len() > MAX_HASH_BATCH {
        return Err(format!(
            "batch_sha256_hex limit exceeded: {} > {}",
            payloads.len(),
            MAX_HASH_BATCH
        ));
    }
    for (idx, p) in payloads.iter().enumerate() {
        if p.len() > MAX_PAYLOAD_BYTES {
            return Err(format!(
                "Payload at index {} exceeds maximum size ({} > {} bytes)",
                idx,
                p.len(),
                MAX_PAYLOAD_BYTES
            ));
        }
    }

    let hashes: Vec<String> = payloads
        .par_iter()
        .map(|p| {
            let digest = Sha256::digest(p.as_bytes());
            hex::encode(digest)
        })
        .collect();

    Ok(hashes)
}

/// Fast zero-allocation leading-zero-bit check for API Human Challenge PoW.
/// Verifies SHA-256(f"{challenge_id}:{nonce}") has at least `difficulty_bits` leading zero bits.
pub fn verify_human_challenge_pow(challenge_id: &str, nonce: &str, difficulty_bits: u32) -> bool {
    if challenge_id.is_empty()
        || challenge_id.len() > 256
        || nonce.is_empty()
        || nonce.len() > 128
        || difficulty_bits == 0
        || difficulty_bits > 32
    {
        return false;
    }

    let mut hasher = Sha256::new();
    hasher.update(challenge_id.as_bytes());
    hasher.update(b":");
    hasher.update(nonce.as_bytes());
    let digest: [u8; 32] = hasher.finalize().into();

    let full_bytes = (difficulty_bits / 8) as usize;
    let rem_bits = (difficulty_bits % 8) as u8;

    for b in &digest[..full_bytes] {
        if *b != 0 {
            return false;
        }
    }
    if rem_bits > 0 {
        let mask = 0xFFu8 << (8 - rem_bits);
        if (digest[full_bytes] & mask) != 0 {
            return false;
        }
    }
    true
}

/// Pure cryptographic chain-linkage, PoW leading-zero, and Merkle-root verifier.
/// Tuple format: (block_index, expected_hash, previous_hash, declared_merkle_root, tx_hashes, min_leading_zeros)
/// Zero economic/business rules live here (single source of truth stays in Python).
pub fn verify_chain_links_batch(
    blocks: &[(u64, String, String, String, Vec<String>, u32)],
) -> Result<(bool, String), String> {
    if blocks.len() > MAX_CHAIN_VERIFY_BLOCKS {
        return Err(format!(
            "verify_chain_links_batch limit exceeded: {} > {}",
            blocks.len(),
            MAX_CHAIN_VERIFY_BLOCKS
        ));
    }
    if blocks.is_empty() {
        return Ok((true, "Empty chain slice verified.".to_string()));
    }

    // 1. Sequential index continuity & previous_hash linkage (O(N) fast scan)
    for i in 1..blocks.len() {
        let prev = &blocks[i - 1];
        let curr = &blocks[i];
        if prev.0.checked_add(1) != Some(curr.0) {
            return Ok((
                false,
                format!("Block index discontinuity: {} followed by {}", prev.0, curr.0),
            ));
        }
        if !curr.2.eq_ignore_ascii_case(&prev.1) {
            return Ok((
                false,
                format!("Broken previous_hash link at block #{}", curr.0),
            ));
        }
    }

    // 2. Parallel PoW leading-zero & Merkle root verification across all CPU cores
    let failure: Option<String> = blocks.par_iter().find_map_any(|blk| {
        let (idx, hash_hex, _prev_hash, merkle_hex, tx_hashes, min_zeros) = blk;

        if hash_hex.len() != 64 || !hash_hex.bytes().all(|b| b.is_ascii_hexdigit()) {
            return Some(format!("Invalid 64-char hex block hash at block #{}", idx));
        }

        if *idx > 0 && *min_zeros > 0 {
            let req = (*min_zeros as usize).min(64);
            if !hash_hex.as_bytes().iter().take(req).all(|&b| b == b'0') {
                return Some(format!(
                    "Block #{} hash does not meet {} leading-zero PoW target",
                    idx, req
                ));
            }
        }

        if tx_hashes.is_empty() {
            if !merkle_hex.eq_ignore_ascii_case("0000000000000000000000000000000000000000000000000000000000000000") {
                return Some(format!("Non-zero merkle root for empty block #{}", idx));
            }
        } else if merkle_hex.is_empty() {
            return Some(format!("Missing merkle root for non-empty block #{}", idx));
        } else {
            match merkle::compute_merkle_root(tx_hashes) {
                Ok(calc) => {
                    if !calc.eq_ignore_ascii_case(merkle_hex) {
                        return Some(format!("Merkle root mismatch at block #{}", idx));
                    }
                }
                Err(e) => {
                    return Some(format!("Merkle root error at block #{}: {}", idx, e));
                }
            }
        }
        None
    });

    match failure {
        Some(msg) => Ok((false, msg)),
        None => Ok((true, format!("Verified {} blocks cryptographically.", blocks.len()))),
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn test_batch_sha256_hex_matches_known_vector() {
        let out = batch_sha256_hex(&["hello".to_string(), "".to_string()]).unwrap();
        assert_eq!(
            out[0],
            "2cf24dba5fb0a30e26e83b2ac5b9e29e1b161e5c1fa7425e73043362938b9824"
        );
        assert_eq!(
            out[1],
            "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"
        );
    }

    #[test]
    fn test_human_challenge_pow_verification() {
        // Brute-force a tiny 8-bit nonce locally to verify bit checking
        let cid = "test-challenge-123";
        let mut winning = String::new();
        for n in 0..10_000u32 {
            let s = n.to_string();
            if verify_human_challenge_pow(cid, &s, 8) {
                winning = s;
                break;
            }
        }
        assert!(!winning.is_empty());
        assert!(verify_human_challenge_pow(cid, &winning, 8));
        assert!(!verify_human_challenge_pow("", &winning, 8));
        assert!(!verify_human_challenge_pow(cid, &winning, 33));
    }

    #[test]
    fn test_verify_chain_links_batch_valid_and_tampered() {
        let tx0 = "a".repeat(64);
        let tx1 = "b".repeat(64);
        let m0 = merkle::compute_merkle_root(&[tx0.clone()]).unwrap();
        let m1 = merkle::compute_merkle_root(&[tx1.clone()]).unwrap();
        let h0 = format!("000{}", "1".repeat(61));
        let h1 = format!("0000{}", "2".repeat(60));

        let valid = vec![
            (0, h0.clone(), "0".repeat(64), m0.clone(), vec![tx0.clone()], 0),
            (1, h1.clone(), h0.clone(), m1.clone(), vec![tx1.clone()], 4),
        ];
        let (ok, _) = verify_chain_links_batch(&valid).unwrap();
        assert!(ok);

        // Broken previous_hash link must fail
        let broken = vec![
            (0, h0.clone(), "0".repeat(64), m0, vec![tx0], 0),
            (1, h1, "f".repeat(64), m1, vec![tx1], 4),
        ];
        let (ok_bad, msg_bad) = verify_chain_links_batch(&broken).unwrap();
        assert!(!ok_bad);
        assert!(msg_bad.contains("previous_hash"));
    }
}
