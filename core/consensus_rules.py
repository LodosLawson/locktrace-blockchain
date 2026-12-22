"""
LockTrace shared, dependency-free consensus rules.

The block between the BEGIN/END markers below is embedded byte-for-byte in
`node_runner.py` (which is distributed as a single standalone file). The test
`tests/test_v237_consensus_rules_parity.py` fails if the two copies diverge, so
`core/blockchain.py` (server) and `node_runner.py` (replica nodes) always enforce
identical transaction-to-signature binding rules.
"""

# >>> LOCKTRACE-SHARED-CONSENSUS-RULES BEGIN >>>
import hashlib as _cr_hashlib
import json as _cr_json
import math as _cr_math
import re as _cr_re
from decimal import Decimal as _CRDecimal, ROUND_HALF_UP as _CR_ROUND_HALF_UP

CR_TREASURY = "BCT_HAZINE_0000000000000000000000000000000000000000"
CR_BRIDGE_VAULT = "BCT_BRIDGE_VAULT_000000000000000000000000000000000"
CR_STAKE_VAULT = "BCT_STAKE_VAULT_00000000000000000000000000000000"
CR_ESCROW_VAULT = "BCT_BNS_ESCROW_0000000000000000000000000000000"
CR_PROTECTED_VAULTS = frozenset({CR_BRIDGE_VAULT, CR_STAKE_VAULT, CR_ESCROW_VAULT})

# Protocol constants (defaults mirror config.py). Consensus amounts are fixed protocol rules.
CR_PARAMS = {
    "network_name": "mainnet",
    "fee_percent": 0.01,
    "min_transfer_fee": 0.001,
    "space_post_fee": 0.10,
    "space_like_fee": 0.01,
    "space_comment_fee": 0.02,
    "space_follow_fee": 1.00,
    "post_royalty_transfer_fee": 0.50,
    "post_royalty_bulk_fee": 1000.0,
    "room_create_fees": (50.0, 25.0, 10.0),
    "room_avatar_seal_fee": 2.00,
    "room_transfer_fee": 0.50,
    "room_topic_fee": 0.25,
    "room_reply_fee": 0.05,
    "room_upvote_fee": 0.01,
    "bns_fees": (100.0, 50.0, 10.0),
    "bns_transfer_fee": 0.50,
    "bns_set_price_fee": 0.05,
    "bns_set_primary_fee": 0.05,
    "bns_cancel_offer_fee": 0.01,
    "bns_offer_fee": 0.05,
    "avatar_equip_fee": 0.20,
    "avatar_swap_fee": 0.40,
    "photo_report_fee": 2.00,
    "photo_like_fee": 0.05,
    "photo_comment_fee": 0.07,
}

CR_USER_TX_PREFIXES = {
    "space_post": ("SPACE_POST:",),
    "space_photo": ("SPACE_PHOTO:",),
    "photo_penalty": ("SPACE_PHOTO:",),
    "photo_report": ("PHOTO_REPORT:",),
    "space_like": ("SPACE_LIKE:",),
    "space_comment": ("SPACE_COMMENT:",),
    "space_follow": ("SPACE_FOLLOW:", "FOLLOW:"),
    "space_royalty_transfer": ("SPACE_ROYALTY_TRANSFER:", "POST_ROYALTY_TRANSFER:"),
    "space_royalty_transfer_all": ("SPACE_ROYALTY_TRANSFER_ALL:", "POST_ROYALTY_TRANSFER_ALL:"),
    "bns_register": ("BNS_REGISTER:", "BNS_REG:"),
    "bns_transfer": ("BNS_TRANSFER:",),
    "bns_set_price": ("BNS_SET_PRICE:", "BNS_PRICE:"),
    "bns_buy": ("BNS_BUY:",),
    "bns_set_primary": ("BNS_SET_PRIMARY:",),
    "bns_offer": ("BNS_OFFER:",),
    "bns_cancel_offer": ("BNS_CANCEL_OFFER:",),
    "bns_accept_offer": ("BNS_ACCEPT_OFFER:",),
    "bns_expire_offer": ("BNS_EXPIRE_OFFER:",),
    "room_create": ("ROOM_CREATE:",),
    "room_set_avatar": ("ROOM_SET_AVATAR:", "ROOM_AVATAR:"),
    "room_transfer": ("ROOM_TRANSFER:",),
    "room_topic": ("ROOM_TOPIC:",),
    "room_reply": ("ROOM_REPLY:",),
    "room_upvote": ("ROOM_UPVOTE:",),
    "room_verify": ("ROOM_VERIFY:",),
    "avatar_mint": ("AVATAR_MINT:",),
    "avatar_equip": ("AVATAR_EQUIP:",),
    "validator_stake": ("VALIDATOR_STAKE:",),
    "validator_unstake": ("VALIDATOR_UNSTAKE:",),
    "wallet_burn": ("WALLET_BURN:", "BURN_WALLET:"),
}

CR_TREASURY_RECEIVER_TYPES = frozenset({
    "space_post", "space_photo", "photo_penalty", "photo_report",
    "space_like", "space_comment", "space_follow",
    "space_royalty_transfer", "space_royalty_transfer_all",
    "bns_register", "bns_transfer", "bns_set_price", "bns_set_primary", "bns_cancel_offer",
    "room_create", "room_set_avatar", "room_transfer", "room_topic", "room_reply", "room_upvote", "room_verify",
    "avatar_mint", "avatar_equip", "wallet_burn",
})


# ---------------- On-chain photos (valid from SOCIAL_SPLIT_HEIGHT) ----------------
CR_PHOTO_TYPES = frozenset({"space_photo", "photo_penalty", "photo_report"})
# Public keys of the nodes whose photo check is accepted. Empty: no photo can be published.
CR_PHOTO_GATE_KEYS = (
    "9c40df8dd3e932bcc6004f05b1d28c6875fe39c4e1d4960cf154863fdb01eaee46a962c2626500415c4faf613772c1f54debf5a9191615b5a00efe2a5e5ebc34",  # main node, locktrace.space
)
CR_PHOTO_POST_PREFIX = "photo_"  # reserved: text posts cannot use it
CR_PHOTO_CODECS = frozenset({"avif", "webp", "jpeg"})
CR_PHOTO_MAX_BYTES = 256 * 1024
CR_PHOTO_MAX_PIXELS = 3_000_000
CR_PHOTO_MAX_EDGE = 2560
CR_PHOTO_BLOCK_MAX_COUNT = 3
CR_PHOTO_BLOCK_MAX_BYTES = 800 * 1024
CR_PHOTO_REPORTS_TO_BLUR = 3
_CR_HEX64 = _cr_re.compile(r"[0-9a-f]{64}")
_CR_SIGN_TAIL = _cr_re.compile(r"[0-9]{1,16}(\.[0-9]{1,9})?:[0-9]{1,12}")  # timestamp:account nonce


def cr_photo_media(extra):
    """The validated `media` reference of a photo transaction, or None."""
    media = extra.get("media") if isinstance(extra, dict) else None
    if not isinstance(media, dict) or set(media) != {"id", "bytes", "codec", "w", "h"}:
        return None
    if not isinstance(media["id"], str) or not _CR_HEX64.fullmatch(media["id"]):
        return None
    if any(type(media[k]) is not int for k in ("bytes", "w", "h")) or media["codec"] not in tuple(CR_PHOTO_CODECS):
        return None
    if not 0 < media["bytes"] <= CR_PHOTO_MAX_BYTES:
        return None
    if not (0 < media["w"] <= CR_PHOTO_MAX_EDGE and 0 < media["h"] <= CR_PHOTO_MAX_EDGE):
        return None
    return media if media["w"] * media["h"] <= CR_PHOTO_MAX_PIXELS else None


def cr_photo_amount_units(size_bytes) -> int:
    """0.10 BCT plus 1 BCT per started KB."""
    return cr_units(CR_PARAMS["space_post_fee"]) + ((int(size_bytes) + 1023) // 1024) * 100000000


def cr_photo_text_hash(content, bns_name="") -> str:
    return _cr_hashlib.sha256(f"{bns_name}\n{content}".encode("utf-8", "surrogatepass")).hexdigest()


def cr_photo_payload(network, author, media, text_hash) -> str:
    """What the author signs, followed by ":timestamp:nonce". The same signature backs either the photo or, if it is refused, the penalty."""
    amt_u = cr_photo_amount_units(media["bytes"])
    amount = f"{amt_u // 100000000}.{amt_u % 100000000:08d}"
    photo = f"{media['id']}:{media['bytes']}:{media['codec']}:{media['w']}x{media['h']}"
    return f"SPACE_PHOTO:{network}:{author}:{photo}:{amount}:{text_hash}"


def cr_is_photo_post(post_id) -> bool:
    return str(post_id or "").strip().startswith(CR_PHOTO_POST_PREFIX)


def cr_social_fee(tx_type, post_id="") -> float:
    """Price of a like or comment: photos cost more than text posts."""
    kind = {"space_like": "like", "space_comment": "comment"}[tx_type]
    return CR_PARAMS[("photo_" if cr_is_photo_post(post_id) else "space_") + kind + "_fee"]


def cr_photo_post_id(signed_payload) -> str:
    return CR_PHOTO_POST_PREFIX + _cr_hashlib.sha256(str(signed_payload).encode("utf-8", "surrogatepass")).hexdigest()[:32]


def cr_photo_gate_message(network, verdict, signed_payload, signature) -> str:
    """What a gate node signs: its verdict on exactly one signed upload."""
    sig = str(signature or "").strip().lower()
    sig = sig[2:] if sig.startswith("0x") else sig
    digest = _cr_hashlib.sha256(f"{signed_payload}:{sig}".encode("utf-8", "surrogatepass")).hexdigest()
    return f"PHOTO_GATE:{network}:{verdict}:{digest}"


def _cr_photo_binding_ok(tt, sender, amt_u, spl, ex, net) -> bool:
    parts = spl.split(":")
    tail = ":".join(parts[-2:])
    if not _CR_SIGN_TAIL.fullmatch(tail):
        return False
    if tt == "photo_report":
        post_id = ex.get("post_id")
        return (
            isinstance(post_id, str) and amt_u == cr_units(CR_PARAMS["photo_report_fee"])
            and spl == f"PHOTO_REPORT:{net}:{sender}:{post_id}:{tail}"
        )
    media = cr_photo_media(ex)
    if media is None or len(parts) != 11 or amt_u != cr_photo_amount_units(media["bytes"]):
        return False
    text_hash = parts[8]
    if tt == "space_photo":
        content, bns_name = ex.get("content"), ex.get("bns_name", "")
        if not isinstance(content, str) or len(content) > 280 or not isinstance(bns_name, str) or "\n" in bns_name:
            return False
        if text_hash != cr_photo_text_hash(content, bns_name) or ex.get("post_id") != cr_photo_post_id(spl):
            return False
        if cr_norm(ex.get("author", "")) != sender:
            return False
    elif not _CR_HEX64.fullmatch(text_hash) or "content" in ex or "post_id" in ex:
        return False
    return spl == cr_photo_payload(net, sender, media, text_hash) + ":" + tail


def cr_photo_tx_allowed(tx_type, extra, signature, block_index, active_height, verify_fn, network_name=None) -> bool:
    """Height gate for photo transactions, and the signed verdict of an allowed gate node."""
    if tx_type not in CR_PHOTO_TYPES:
        return True
    if int(block_index) < int(active_height):
        return False
    if tx_type == "photo_report":
        return True
    ex = extra if isinstance(extra, dict) else {}
    gate = ex.get("gate")
    if not isinstance(gate, dict) or set(gate) != {"verdict", "key", "sig"}:
        return False
    if gate["verdict"] not in (("publish", "blur") if tx_type == "space_photo" else ("reject",)):
        return False
    if gate["key"] not in CR_PHOTO_GATE_KEYS or not isinstance(gate["sig"], str):
        return False
    net = str(network_name if network_name is not None else CR_PARAMS["network_name"]).strip().lower() or "mainnet"
    return bool(verify_fn(gate["key"], cr_photo_gate_message(net, gate["verdict"], ex.get("signed_payload"), signature), gate["sig"]))


def cr_photo_block_fits(count, total_bytes) -> bool:
    return count <= CR_PHOTO_BLOCK_MAX_COUNT and total_bytes <= CR_PHOTO_BLOCK_MAX_BYTES


def cr_units(val) -> int:
    return int((_CRDecimal(str(val)) * _CRDecimal(100000000)).to_integral_value(rounding=_CR_ROUND_HALF_UP))


def cr_norm(addr) -> str:
    if not addr or not isinstance(addr, str):
        return ""
    clean = addr.strip()
    if len(clean) == 43 and clean[:3].upper() == "BCT" and all(c in "0123456789abcdefABCDEF" for c in clean[3:]):
        return "BCT" + clean[3:].lower()
    upper = clean.upper()
    if upper in ("GENESIS", "GENESIS_VAULT") or upper.startswith((
        "BCT_HAZINE_", "BCT_TREASURY_", "BCT_BURN_", "BCT_BRIDGE_VAULT_", "BCT_STAKE_VAULT_", "BCT_BNS_ESCROW_",
    )):
        return upper
    return clean


def cr_is_user_addr(addr) -> bool:
    a = cr_norm(addr)
    return len(a) == 43 and a.startswith("BCT") and all(c in "0123456789abcdef" for c in a[3:])


def cr_bns_key(name) -> str:
    s = str(name or "").strip().lower()
    while s.startswith("@"):
        s = s[1:]
    if s.endswith(".bct"):
        s = s[:-4]
    return s


def cr_num_units(tok):
    """Strict decimal token -> atomic units, or None (rejects '1e1', '.5', '+1', 'NaN')."""
    t = str(tok if tok is not None else "").strip()
    if not _cr_re.fullmatch(r"\d+(\.\d+)?", t):
        return None
    return cr_units(t)


def cr_field_bound(spl: str, value) -> bool:
    """True if `value` appears in the signed payload as one or more whole ':'-delimited fields."""
    v = str(value if value is not None else "")
    if v == "":
        return False
    return (":" + v + ":") in (str(spl) + ":")


def cr_parse_amount(val):
    if isinstance(val, bool):
        return None
    try:
        f = float(val)
    except (TypeError, ValueError):
        return None
    if not _cr_math.isfinite(f) or f < 0:
        return None
    return f


def cr_validate_social_cuts(tx_type, amount, fee, extra=None, receiver="") -> bool:
    """Fixed protocol amounts on social/room actions and atomic conservation of all cut fields."""
    amt_f = cr_parse_amount(amount)
    fee_f = cr_parse_amount(fee)
    if amt_f is None or fee_f is None:
        return False
    amt_u = cr_units(amt_f)
    fee_u = cr_units(fee_f)
    tt = str(tx_type or "transfer").strip().lower()
    ex = extra if isinstance(extra, dict) else {}
    is_sender_pays = (tt == "transfer" and ex.get("fee_mode") == "sender_pays")
    if not is_sender_pays and fee_u > amt_u:
        return False

    def _cut(key):
        if key not in ex or ex[key] is None:
            return 0
        f = cr_parse_amount(ex[key])
        return None if f is None else cr_units(f)

    t_cut = _cut("treasury_cut")
    a_cut = _cut("author_cut")
    c_cut = _cut("creator_cut")
    rc_cut = _cut("room_creator_cut")
    ta_cut = _cut("topic_author_cut")
    if None in (t_cut, a_cut, c_cut, rc_cut, ta_cut):
        return False
    norm_rec = cr_norm(receiver) if receiver else ""
    P = CR_PARAMS

    fixed = {
        "space_post": P["space_post_fee"],
        "space_like": P["space_like_fee"],
        "space_comment": P["space_comment_fee"],
        "space_follow": P["space_follow_fee"],
        "room_topic": P["room_topic_fee"],
        "room_reply": P["room_reply_fee"],
        "room_upvote": P["room_upvote_fee"],
    }
    if tt in fixed:
        # The photo price is only a candidate here; the caller checks it against the block height.
        photo_price = tt in ("space_like", "space_comment") and amt_u == cr_units(cr_social_fee(tt, ex.get("post_id")))
        if amt_u != cr_units(fixed[tt]) and not photo_price:
            return False
        if receiver and norm_rec != CR_TREASURY:
            return False
    if tt == "space_post" or tt in CR_PHOTO_TYPES:
        return (fee_u + t_cut) <= amt_u
    if tt in ("space_like", "space_comment", "room_upvote"):
        return a_cut <= (amt_u - fee_u) and (fee_u + a_cut + t_cut) <= amt_u
    if tt == "space_follow":
        return c_cut <= (amt_u - fee_u) and (fee_u + c_cut + t_cut) <= amt_u
    if tt == "room_topic":
        return (fee_u + rc_cut + t_cut) <= amt_u
    if tt == "room_reply":
        return (fee_u + ta_cut + rc_cut + t_cut) <= amt_u
    if tt in ("space_royalty_transfer", "space_royalty_transfer_all", "room_create", "room_set_avatar",
              "room_transfer", "bns_register", "bns_transfer", "avatar_mint", "avatar_equip"):
        return (fee_u + t_cut) <= amt_u
    return True


# Fee split from SOCIAL_SPLIT_HEIGHT: (block reward pool %, treasury %, royalty owner %).
CR_SPLIT_V2 = {
    "space_post": (50, 50, 0),
    "space_photo": (50, 50, 0),
    "photo_penalty": (50, 50, 0),
    "photo_report": (50, 50, 0),
    "space_like": (20, 0, 80),
    "space_comment": (20, 0, 80),
}


def cr_split_v2_units(tx_type, amount):
    """Exact (pool fee, treasury cut, royalty cut) in atomic units, or None for types without a v2 split."""
    pct = CR_SPLIT_V2.get(str(tx_type or ""))
    if pct is None:
        return None
    amt_u = cr_units(amount)
    pool_u = (amt_u * pct[0]) // 100
    royalty_u = (amt_u * pct[2]) // 100
    return pool_u, amt_u - pool_u - royalty_u, royalty_u


def cr_validate_split_v2(tx_type, amount, fee, extra=None) -> bool:
    """From SOCIAL_SPLIT_HEIGHT the price, the fee and every cut must equal the protocol rules exactly."""
    if str(tx_type or "") not in CR_SPLIT_V2:
        return True
    amt_f = cr_parse_amount(amount)
    fee_f = cr_parse_amount(fee)
    if amt_f is None or fee_f is None:
        return False
    ex = extra if isinstance(extra, dict) else {}
    if tx_type in ("space_like", "space_comment") and cr_units(amt_f) != cr_units(cr_social_fee(tx_type, ex.get("post_id"))):
        return False
    pool_u, treasury_u, royalty_u = cr_split_v2_units(tx_type, amt_f)
    expected = {
        "treasury_cut": treasury_u, "author_cut": royalty_u,
        "creator_cut": 0, "room_creator_cut": 0, "topic_author_cut": 0,
    }
    for key, want_u in expected.items():
        val = 0.0 if ex.get(key) is None else cr_parse_amount(ex.get(key))
        if val is None or cr_units(val) != want_u:
            return False
    return cr_units(fee_f) == pool_u


def cr_v4_reward_units(pool_u, split_fee_u, proposer_pct, validator_pct):
    """
    (block producer, validators, observers) shares of a V4 block's reward pool.
    `split_fee_u` is the part of the pool paid by CR_SPLIT_V2 actions. It is shared 40/40/20, so a post pays
    50% treasury, 40% node runners (20% producer, 20% validators) and 10% observers of the whole fee.
    The rest of the pool keeps the V4 percentages. Shares nobody earned stay in the treasury.
    """
    base_u = pool_u - split_fee_u
    return (
        (base_u * proposer_pct) // 100 + (split_fee_u * 40) // 100,
        (base_u * validator_pct) // 100 + (split_fee_u * validator_pct) // 100,
        (base_u * 10) // 100 + (split_fee_u * 20) // 100,
    )


def cr_royalty_target_ok(paid_to, owner, owner_burned, partial) -> bool:
    """From SOCIAL_SPLIT_HEIGHT royalties go to the on-chain owner; to the treasury only if that wallet is closed."""
    paid = cr_norm(paid_to or "")
    if owner is None:
        return bool(partial)
    if owner_burned:
        return paid == CR_TREASURY
    return paid == owner or bool(partial and paid == CR_TREASURY)


def cr_verify_payload_binding(tx_type, sender, receiver, amount, fee, signed_pl, extra=None, network_name=None) -> bool:
    """
    Binds a user transaction's ECDSA-signed payload to every value- or state-moving field of the
    transaction: tx_type (domain prefix), signer, receiver, exact atomic amount, protocol fee,
    network id, and the extra_data fields that the ledger / BNS / room / social state machines
    execute (names, offer ids, recipients, prices, content, variants). Any field that is executed
    but not committed to by the signature MUST be validated against chain state by the caller.
    """
    spl = str(signed_pl or "").strip()
    if not spl:
        return False
    spl_up = spl.upper()
    spl_low = spl.lower()
    tt = str(tx_type or "").strip()
    if tt != tt.lower() or not tt:
        return False
    ex = extra if isinstance(extra, dict) else {}
    P = CR_PARAMS
    net = str(network_name if network_name is not None else P["network_name"]).strip().lower() or "mainnet"

    amt_f = cr_parse_amount(amount)
    fee_f = cr_parse_amount(fee)
    if amt_f is None or fee_f is None:
        return False

    if tt == "transfer":
        if any(spl_up.startswith(p) for pfx in CR_USER_TX_PREFIXES.values() for p in pfx):
            return False
    else:
        allowed = CR_USER_TX_PREFIXES.get(tt)
        if not allowed or not any(spl_up.startswith(p) for p in allowed):
            return False

    norm_snd = cr_norm(sender)
    norm_rec = cr_norm(receiver)
    if not cr_validate_social_cuts(tt, amt_f, fee_f, ex, norm_rec):
        return False

    if tt == "validator_unstake":
        expected_signer = norm_rec
    elif tt == "bns_expire_offer":
        expected_signer = cr_norm(ex.get("actor", ""))
    else:
        expected_signer = norm_snd
    if not expected_signer or expected_signer.lower() not in spl_low:
        return False

    tx_amt_u = cr_units(amt_f)
    tx_fee_u = cr_units(fee_f)
    parts = spl.split(":")

    # ---------------- Native transfers ----------------
    if tt == "transfer":
        if tx_amt_u <= 0 or not norm_rec or norm_rec == norm_snd or norm_rec.lower() not in spl_low:
            return False
        # Every native transfer is created with fee_mode="sender_pays" (fee added on top of amount);
        # requiring it prevents a block producer from silently shifting the fee onto the receiver.
        fee_mode = ex.get("fee_mode")
        if fee_mode != "sender_pays":
            return False
        expected_fee_u = 0 if norm_rec == CR_BRIDGE_VAULT else cr_units(
            max(P["min_transfer_fee"], round(amt_f * P["fee_percent"], 8))
        )
        if tx_fee_u != expected_fee_u:
            return False
        evm_x = ex.get("evm_address")
        if evm_x is not None and evm_x != "":
            if norm_rec != CR_BRIDGE_VAULT or not cr_field_bound(spl_low, str(evm_x).strip().lower()):
                return False
        parsed_amt_u = None
        if spl.startswith("{") and spl.endswith("}"):
            try:
                jobj = _cr_json.loads(spl)
            except Exception:
                return False
            if not isinstance(jobj, dict) or "amount" not in jobj:
                return False
            j_amt = cr_parse_amount(jobj.get("amount"))
            if j_amt is None:
                return False
            parsed_amt_u = cr_units(j_amt)
            if cr_norm(jobj.get("sender", "")) != norm_snd or cr_norm(jobj.get("receiver", "")) != norm_rec:
                return False
            if "fee_mode" in jobj and jobj.get("fee_mode") != "sender_pays":
                return False
            if "fee" in jobj:
                j_fee = cr_parse_amount(jobj.get("fee"))
                if j_fee is None or cr_units(j_fee) != tx_fee_u:
                    return False
            for nk in ("network", "chain", "network_name"):
                if nk in jobj and str(jobj.get(nk) or "").strip().lower() != net:
                    return False
        elif len(parts) >= 5 and parts[0].upper() == "TX":
            if parts[1].strip().lower() != net:
                return False
            if cr_norm(parts[2]) != norm_snd or cr_norm(parts[3]) != norm_rec:
                return False
            parsed_amt_u = cr_num_units(parts[4])
        elif len(parts) >= 4 and parts[0].upper() == "TRANSFER":
            if cr_norm(parts[1]) != norm_snd or cr_norm(parts[2]) != norm_rec:
                return False
            parsed_amt_u = cr_num_units(parts[3])
        elif len(parts) >= 3 and cr_is_user_addr(parts[0]) and cr_norm(parts[1]) == norm_rec:
            if cr_norm(parts[0]) != norm_snd:
                return False
            parsed_amt_u = cr_num_units(parts[2])
        else:
            snd_rec = (norm_snd + norm_rec).lower()
            if snd_rec and spl_low.startswith(snd_rec):
                rest = spl[len(snd_rec):].split(":", 1)[0].strip()
                parsed_amt_u = cr_num_units(rest)
        if parsed_amt_u is None or parsed_amt_u != tx_amt_u:
            return False
        return True

    # ---------------- Non-transfer user actions ----------------
    if tx_fee_u > tx_amt_u:
        return False
    if tt in CR_TREASURY_RECEIVER_TYPES and norm_rec != CR_TREASURY:
        return False

    if tt in CR_PHOTO_TYPES:
        return _cr_photo_binding_ok(tt, norm_snd, tx_amt_u, spl, ex, net)

    def _tok(i):
        return parts[i].strip() if len(parts) > i else ""

    def _amt_tok(i):
        return cr_num_units(_tok(i))

    def _addr_or_handle_matches(tok, resolved_addr) -> bool:
        # A raw BCT address token must equal the executed address exactly. A handle token
        # (e.g. "@bob.bct") is resolved against chain state by the stateful validator.
        if cr_is_user_addr(tok):
            return cr_norm(tok) == cr_norm(resolved_addr)
        return bool(tok) and cr_is_user_addr(resolved_addr)

    def _name_bound(idx) -> bool:
        nm = ex.get("name")
        return bool(nm) and cr_bns_key(_tok(idx)) == cr_bns_key(nm)

    if tt == "space_post":
        if cr_norm(_tok(1)) != norm_snd:
            return False
        content = ex.get("content")
        if content is None or not cr_field_bound(spl, content):
            return False
        if ex.get("author") and cr_norm(ex.get("author")) != norm_snd:
            return False
    elif tt == "space_like":
        if cr_norm(_tok(1)) != norm_snd or not ex.get("post_id") or _tok(2) != str(ex.get("post_id")).strip():
            return False
        if ex.get("liker") and cr_norm(ex.get("liker")) != norm_snd:
            return False
    elif tt == "space_comment":
        if cr_norm(_tok(1)) != norm_snd or not ex.get("post_id") or _tok(2) != str(ex.get("post_id")).strip():
            return False
        content = ex.get("content")
        if content is None or not cr_field_bound(spl, content):
            return False
        if ex.get("commenter") and cr_norm(ex.get("commenter")) != norm_snd:
            return False
    elif tt == "space_follow":
        target_addr = cr_norm(ex.get("target", ""))
        if not (cr_is_user_addr(target_addr) or target_addr == CR_TREASURY):
            return False
        if cr_norm(_tok(1)) != norm_snd or cr_norm(_tok(2)) != target_addr:
            return False
        royalty_rec = cr_norm(ex.get("royalty_recipient") or target_addr)
        if royalty_rec not in (target_addr, CR_TREASURY):
            return False
    elif tt == "space_royalty_transfer":
        if tx_amt_u != cr_units(P["post_royalty_transfer_fee"]):
            return False
        if cr_norm(_tok(1)) != norm_snd or not ex.get("post_id") or _tok(2) != str(ex.get("post_id")).strip():
            return False
        if cr_norm(ex.get("from_address") or norm_snd) != norm_snd:
            return False
        if not _addr_or_handle_matches(_tok(3), ex.get("to_address", "")):
            return False
    elif tt == "space_royalty_transfer_all":
        if tx_amt_u != cr_units(P["post_royalty_bulk_fee"]):
            return False
        if cr_norm(_tok(1)) != norm_snd or cr_norm(ex.get("from_address") or norm_snd) != norm_snd:
            return False
        if not _addr_or_handle_matches(_tok(2), ex.get("to_address", "")):
            return False
    elif tt == "room_create":
        valid_totals = {cr_units(v) for v in P["room_create_fees"]} | {
            cr_units(float(v) + P["room_avatar_seal_fee"]) for v in P["room_create_fees"]
        }
        if tx_amt_u not in valid_totals or cr_norm(_tok(1)) != norm_snd:
            return False
        if ex.get("creator") and cr_norm(ex.get("creator")) != norm_snd:
            return False
    elif tt == "room_set_avatar":
        if tx_amt_u != cr_units(P["room_avatar_seal_fee"]) or cr_norm(_tok(1)) != norm_snd:
            return False
        if not ex.get("room_id") or _tok(2).upper() != str(ex.get("room_id")).strip().upper():
            return False
        if not ex.get("avatar_variant_id") or not cr_field_bound(spl, ex.get("avatar_variant_id")):
            return False
    elif tt == "room_transfer":
        if tx_amt_u != cr_units(P["room_transfer_fee"]) or cr_norm(_tok(1)) != norm_snd:
            return False
        if not ex.get("room_id") or _tok(2).upper() != str(ex.get("room_id")).strip().upper():
            return False
        if cr_norm(ex.get("from_address") or norm_snd) != norm_snd:
            return False
        if not _addr_or_handle_matches(_tok(3), ex.get("to_address", "")):
            return False
    elif tt == "room_topic":
        if cr_norm(_tok(1)) != norm_snd or not ex.get("room_id") or _tok(2).upper() != str(ex.get("room_id")).strip().upper():
            return False
        if ex.get("author") and cr_norm(ex.get("author")) != norm_snd:
            return False
        for fk in ("title", "content"):
            fv = ex.get(fk)
            if fv not in (None, "") and not cr_field_bound(spl, fv):
                return False
    elif tt == "room_reply":
        if cr_norm(_tok(1)) != norm_snd or not ex.get("topic_id") or _tok(2) != str(ex.get("topic_id")).strip():
            return False
        if ex.get("author") and cr_norm(ex.get("author")) != norm_snd:
            return False
        fv = ex.get("content")
        if fv not in (None, "") and not cr_field_bound(spl, fv):
            return False
    elif tt == "room_upvote":
        if cr_norm(_tok(1)) != norm_snd or not ex.get("topic_id") or _tok(2) != str(ex.get("topic_id")).strip():
            return False
        if ex.get("voter") and cr_norm(ex.get("voter")) != norm_snd:
            return False
    elif tt == "room_verify":
        if tx_amt_u != 0 or tx_fee_u != 0:
            return False
    elif tt == "bns_register":
        if tx_amt_u not in {cr_units(v) for v in P["bns_fees"]} or not _name_bound(1):
            return False
        if cr_norm(_tok(2)) != norm_snd or cr_norm(ex.get("owner") or norm_snd) != norm_snd:
            return False
        if len(parts) >= 4 and _amt_tok(3) is not None and _amt_tok(3) != tx_amt_u:
            return False
    elif tt == "bns_transfer":
        if tx_amt_u != cr_units(P["bns_transfer_fee"]) or not _name_bound(1):
            return False
        if cr_norm(_tok(2)) != norm_snd or cr_norm(ex.get("from_address") or norm_snd) != norm_snd:
            return False
        if not _addr_or_handle_matches(_tok(3), ex.get("to_address", "")):
            return False
    elif tt == "bns_set_price":
        if tx_amt_u != cr_units(P["bns_set_price_fee"]) or not _name_bound(1):
            return False
        if cr_norm(_tok(2)) != norm_snd or cr_norm(ex.get("owner") or norm_snd) != norm_snd:
            return False
        price_u = cr_parse_amount(ex.get("price"))
        if price_u is None or _amt_tok(3) is None or _amt_tok(3) != cr_units(price_u):
            return False
    elif tt == "bns_set_primary":
        if tx_amt_u != cr_units(P["bns_set_primary_fee"]) or not _name_bound(1):
            return False
        if cr_norm(_tok(2)) != norm_snd or cr_norm(ex.get("owner") or norm_snd) != norm_snd:
            return False
    elif tt == "bns_cancel_offer":
        if tx_amt_u != cr_units(P["bns_cancel_offer_fee"]) or not _name_bound(1):
            return False
        if cr_norm(_tok(2)) != norm_snd or not ex.get("offer_id") or _tok(3) != str(ex.get("offer_id")).strip():
            return False
        if cr_norm(ex.get("actor") or norm_snd) != norm_snd:
            return False
    elif tt == "bns_buy":
        if not _name_bound(1) or cr_norm(_tok(2)) != norm_snd or cr_norm(_tok(3)) != norm_rec:
            return False
        if _amt_tok(4) is None or _amt_tok(4) != tx_amt_u or tx_amt_u <= 0:
            return False
        if cr_norm(ex.get("seller") or norm_rec) != norm_rec or cr_norm(ex.get("buyer") or norm_snd) != norm_snd:
            return False
        if ex.get("price") is not None:
            pr = cr_parse_amount(ex.get("price"))
            if pr is None or cr_units(pr) != tx_amt_u:
                return False
        exp_fee = min(tx_amt_u, cr_units(max(0.001, round(amt_f * P["fee_percent"], 8))))
        if tx_fee_u != exp_fee:
            return False
    elif tt == "bns_offer":
        if ex.get("escrowed"):
            if norm_rec != CR_ESCROW_VAULT:
                return False
            of = cr_parse_amount(ex.get("offer_fee", P["bns_offer_fee"]))
            if of is None or cr_units(of) != cr_units(P["bns_offer_fee"]):
                return False
        elif norm_rec not in (CR_ESCROW_VAULT, CR_TREASURY):
            return False
        if not _name_bound(1) or cr_norm(_tok(2)) != norm_snd:
            return False
        if _amt_tok(3) is None or _amt_tok(3) != tx_amt_u or tx_amt_u < cr_units(0.1):
            return False
        if cr_norm(ex.get("bidder") or norm_snd) != norm_snd:
            return False
        if ex.get("amount") is not None:
            oa = cr_parse_amount(ex.get("amount"))
            if oa is None or cr_units(oa) != tx_amt_u:
                return False
    elif tt == "bns_accept_offer":
        if not _name_bound(1) or cr_norm(_tok(2)) != norm_snd or tx_amt_u <= 0:
            return False
        if not ex.get("offer_id") or _tok(3) != str(ex.get("offer_id")).strip():
            return False
        if cr_norm(ex.get("seller") or norm_snd) != norm_snd or cr_norm(ex.get("bidder") or norm_rec) != norm_rec:
            return False
        if len(parts) >= 6:
            if cr_norm(_tok(4)) != norm_rec or _amt_tok(5) is None or _amt_tok(5) != tx_amt_u:
                return False
        if ex.get("amount") is not None:
            aa = cr_parse_amount(ex.get("amount"))
            if aa is None or cr_units(aa) != tx_amt_u:
                return False
        exp_fee = min(tx_amt_u, cr_units(max(0.001, round(amt_f * P["fee_percent"], 8))))
        if tx_fee_u != exp_fee:
            return False
    elif tt == "bns_expire_offer":
        if norm_snd != CR_ESCROW_VAULT or tx_fee_u != 0 or tx_amt_u <= 0:
            return False
        if not _name_bound(1) or cr_norm(_tok(2)) != expected_signer:
            return False
        if not ex.get("offer_id") or _tok(3) != str(ex.get("offer_id")).strip():
            return False
    elif tt == "avatar_mint":
        if tx_amt_u <= 0 or cr_norm(_tok(1)) != norm_snd:
            return False
        if not ex.get("variant_id") or _tok(2) != str(ex.get("variant_id")).strip():
            return False
        if ex.get("price") is not None:
            mp = cr_parse_amount(ex.get("price"))
            if mp is None or cr_units(mp) != tx_amt_u:
                return False
    elif tt == "avatar_equip":
        if tx_amt_u not in {cr_units(P["avatar_equip_fee"]), cr_units(P["avatar_swap_fee"])}:
            return False
        if cr_norm(_tok(1)) != norm_snd:
            return False
        vid = ex.get("variant_id")
        if vid not in (None, "") and _tok(2) != str(vid).strip():
            return False
    elif tt == "validator_stake":
        if norm_rec != CR_STAKE_VAULT or tx_fee_u != 0 or tx_amt_u <= 0:
            return False
        if cr_norm(_tok(1)) != norm_snd or _amt_tok(2) is None or _amt_tok(2) != tx_amt_u:
            return False
    elif tt == "validator_unstake":
        if norm_snd != CR_STAKE_VAULT or tx_fee_u != 0 or tx_amt_u <= 0:
            return False
        if cr_norm(_tok(1)) != norm_rec or _amt_tok(2) is None or _amt_tok(2) != tx_amt_u:
            return False
    elif tt == "wallet_burn":
        if tx_fee_u != 0 or cr_norm(_tok(1)) != norm_snd:
            return False
    else:
        return False
    return True
# <<< LOCKTRACE-SHARED-CONSENSUS-RULES END <<<
