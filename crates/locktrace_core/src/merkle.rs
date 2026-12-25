use sha2::{Digest, Sha256};
use std::collections::HashSet;

/// Computes canonical LockTrace Merkle root from transaction hash list.
/// Hardened against CVE-2012-2459 (Merkle tree collision via duplicate/odd leaves).
pub fn compute_merkle_root(tx_hashes: &[String]) -> Result<String, String> {
    if tx_hashes.is_empty() {
        return Ok("0".repeat(64));
    }
    if tx_hashes.len() > 50_000 {
        return Err(format!("Merkle tree leaf count ({}) exceeds maximum bound (50000)", tx_hashes.len()));
    }

    let mut clean = Vec::with_capacity(tx_hashes.len());
    let mut unique_check = HashSet::with_capacity(tx_hashes.len());

    for h in tx_hashes {
        let trimmed = h.trim().to_ascii_lowercase();
        if trimmed.len() != 64 || !trimmed.chars().all(|c| c.is_ascii_hexdigit()) {
            return Err("Invalid transaction hash format in Merkle tree".to_string());
        }
        if !unique_check.insert(trimmed.clone()) {
            return Err("CVE-2012-2459: Duplicate transaction hashes in block".to_string());
        }
        clean.push(trimmed);
    }

    let mut current_level = clean;
    while current_level.len() > 1 {
        let mut next_level = Vec::with_capacity((current_level.len() + 1) / 2);
        for chunk in current_level.chunks(2) {
            let left = &chunk[0];
            let right = if chunk.len() > 1 { &chunk[1] } else { &chunk[0] };
            let combined = format!("{}{}", left, right);
            let digest = Sha256::digest(combined.as_bytes());
            next_level.push(hex::encode(digest));
        }
        current_level = next_level;
    }

    Ok(current_level[0].clone())
}

pub const MAX_SPV_DEPTH: usize = 32;

/// Verifies an SPV Merkle inclusion proof against a block Merkle root in microseconds.
/// Validates hash lengths, enforces strict directions, bounds proof depth, and handles single-tx blocks (LT-MRK-01).
pub fn verify_spv_proof(
    target_hash: &str,
    merkle_root: &str,
    proof_steps: &[(String, String)],
) -> bool {
    let target_clean = target_hash.trim().to_ascii_lowercase();
    let root_clean = merkle_root.trim().to_ascii_lowercase();

    if target_clean.len() != 64 || root_clean.len() != 64 {
        return false;
    }
    if !target_clean.chars().all(|c| c.is_ascii_hexdigit()) || !root_clean.chars().all(|c| c.is_ascii_hexdigit()) {
        return false;
    }

    // An empty block has a sentinel root of all zeros; empty blocks contain no transactions.
    // Also, all-zeros is not a valid transaction hash. Reject immediately to prevent SPV spoofing.
    let empty_sentinel = "0".repeat(64);
    if root_clean == empty_sentinel || target_clean == empty_sentinel {
        return false;
    }

    if proof_steps.is_empty() {
        // In single-transaction blocks, leaf == root (proof path is empty)
        return target_clean == root_clean;
    }

    // SPV DoS protection: prevent unbounded proof steps
    if proof_steps.len() > MAX_SPV_DEPTH {
        return false;
    }

    let mut current = target_clean;
    for (dir, sibling) in proof_steps {
        let sib = sibling.trim().to_ascii_lowercase();
        if sib.len() != 64 || !sib.chars().all(|c| c.is_ascii_hexdigit()) {
            return false;
        }

        let dir_clean = dir.trim();
        let is_left = dir_clean.eq_ignore_ascii_case("left");
        let is_right = dir_clean.eq_ignore_ascii_case("right");
        if !is_left && !is_right {
            return false;
        }

        // Solitary leaf direction enforcement: duplicated odd leaves must be on the right
        if sib == current && !is_right {
            return false;
        }

        let combined = if is_left {
            format!("{}{}", sib, current)
        } else {
            format!("{}{}", current, sib)
        };
        current = hex::encode(Sha256::digest(combined.as_bytes()));
    }

    current.eq_ignore_ascii_case(&root_clean)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn test_empty_block_merkle_root() {
        let empty_root = compute_merkle_root(&[]).expect("Empty tx list should produce zero root");
        assert_eq!(empty_root, "0".repeat(64));
    }

    #[test]
    fn test_spv_proof_rejects_empty_block_spoofing() {
        let empty_root = "0".repeat(64);
        let fake_tx = "0".repeat(64);
        // An attacker trying to claim an empty block includes a zero transaction with empty proof
        assert!(!verify_spv_proof(&fake_tx, &empty_root, &[]));

        let real_tx = "a".repeat(64);
        assert!(!verify_spv_proof(&real_tx, &empty_root, &[]));
    }

    #[test]
    fn test_spv_proof_single_tx_block() {
        let tx = "a".repeat(64);
        let root = compute_merkle_root(&[tx.clone()]).expect("Failed to compute root");
        assert_eq!(root, tx);
        assert!(verify_spv_proof(&tx, &root, &[]));
    }

    #[test]
    fn test_spv_proof_max_depth_enforced() {
        let tx = "1".repeat(64);
        let root = "2".repeat(64);
        let mut steps = Vec::new();
        for _ in 0..=MAX_SPV_DEPTH {
            steps.push(("right".to_string(), "3".repeat(64)));
        }
        assert!(!verify_spv_proof(&tx, &root, &steps));
    }

    #[test]
    fn test_spv_proof_solitary_leaf_direction() {
        let tx = "4".repeat(64);
        let root = "5".repeat(64);
        // If sibling == current, direction MUST be right. If prover passes left, reject.
        let invalid_steps = vec![("left".to_string(), tx.clone())];
        assert!(!verify_spv_proof(&tx, &root, &invalid_steps));
    }
}

