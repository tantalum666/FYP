"""Bind the ordinary desk conversation to the owner's existing opt-in text history.

Store dialogue and opaque references. Only the original login can restore a private review.
"""

import json
from hashlib import sha256
from uuid import uuid4

from .calendar import iso
from .personal_context import fingerprint
from .rank import rank_rows, tokens
from .store import DomainError


class HomeHistory:
    def __init__(self, runtime):
        self.runtime, self.store = runtime, runtime.store
        with self.store.connection(write=True) as db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS home_conversation (
                    id INTEGER PRIMARY KEY CHECK(id=1), generation INTEGER NOT NULL,
                    thread TEXT REFERENCES conversations(id) ON DELETE SET NULL);
                CREATE INDEX IF NOT EXISTS home_message_page ON conversation_messages(conversation_id);
                CREATE TABLE IF NOT EXISTS home_turn_activity (
                    message_id TEXT PRIMARY KEY REFERENCES conversation_messages(id) ON DELETE CASCADE,
                    work TEXT NOT NULL);
                INSERT OR IGNORE INTO home_conversation VALUES(1,1,NULL);
                CREATE TRIGGER IF NOT EXISTS home_conversation_deleted BEFORE DELETE ON conversations
                WHEN OLD.id=(SELECT thread FROM home_conversation WHERE id=1)
                BEGIN UPDATE home_conversation SET thread=NULL,generation=generation+1 WHERE id=1; END;
            """)

    def _state(self, db):
        return db.execute("""SELECT h.generation,h.thread,p.save_text_history,p.save_voice_transcripts,p.epoch
            FROM home_conversation h JOIN personal_settings p ON p.id=h.id WHERE h.id=1""").fetchone()

    def status(self):
        with self.store.connection() as db:
            state = self._state(db)
            return {"enabled": bool(state["save_text_history"]), "generation": state["generation"]}

    def stamp(self, principal, *, spoken=False):
        if not principal or principal.get("kind") != "owner" or not principal.get("session"):
            return None
        with self.store.connection() as db:
            state = self._state(db)
            if (
                state["save_text_history"]
                and (not spoken or state["save_voice_transcripts"])
                and self.store.session_valid(principal["session"], db)
                and not self.store.settings(db)["hide_private"]
            ):
                return state["generation"], state["epoch"]
        return None

    def record(self, stamp, principal, chat, key, payload, reply, *, turn_work=None):
        proposal = reply.get("proposal") or {}
        browser = proposal.get("kind") == "browser_research"
        # Keep questions, preferences and comparisons in the opt-in transcript.
        # Never retain the checkout body, seller URL, tokens or ticket receipt here.
        flight = reply.get("live_flight_checkout") or {}
        shop = reply.get("shopping_order") if reply.get("kind") == "shopping_order" else None
        quote = (
            reply.get("kind") in {"real_shop_catalog","trip_plan","personal_plan","site_search"}
            or bool(shop and shop.get("id"))
            or (reply.get("kind") == "live_flight_checkout" and not flight.get("receipt")
                and flight.get("state") in {
                    "no_source", "source", "searching", "offers", "market_empty",
                    "review", "seller_only", "quote_verified",
                })
        )
        clarification = reply.get("kind") in {"clarify", "refused"} and not any(
            reply.get(field)
            for field in (
                "shopping_order",
                "flight_booking",
                "live_flight_checkout",
                "flight_alternatives",
                "approval_summary",
                "google_refresh_scope",
            )
        )
        if (
            not stamp
            or not chat
            or (
                reply.get("kind") not in {"reply", "public_page"} and not (browser or clarification or quote)
            )
            or (reply.get("saved") and not shop)
            or (proposal and not browser)
        ):
            return None
        answer = reply.get("message")
        if not isinstance(answer, str) or not answer.strip():
            return None
        if shop:
            # A price (or pending receipt) is a historical event. Only the
            # live order card may ask for a decision after a refresh.
            from .commerce_review import language_for
            zh = language_for(payload.message, payload.language) == "zh"
            if shop["state"] in {"quoted", "reprice"} and type(shop.get("review_minor")) is int:
                total = f"HK${shop['review_minor'] / 100:,.2f}"
                answer = f"当时的测试购物报价为 {total}。" if zh else f"The test basket was quoted at {total}."
            elif shop.get("receipt") or reply.get("saved"):
                answer = ("测试购物记录已更新。可在购买记录里查看最新状态。" if zh else
                          "The test basket was updated. Purchase history shows its latest status.")
        elif flight.get("state") == "searching" and (market := flight.get("market")):
            answer = " · ".join(filter(None, (
                " / ".join(market["origin"]) + " → " + " / ".join(market["destination"]),
                market.get("departure"), market.get("return_date"),
            )))
        return self.write_pair(
            stamp,
            principal,
            chat,
            key,
            payload.message,
            answer,
            payload.language,
            turn_work=turn_work,
            browser_proposal=proposal.get("id") if browser else None,
            hotel_review=(reply.get("hotel_checkout") or {}).get("id"),
            site_review=(reply.get("site_review") or {}).get("id"),
            flight_review=flight.get("id") if quote and flight.get("market") else None,
            shop_review=shop.get("id") if shop else None,
            trip_review=(reply.get("trip_plan") or {}).get("id"),
            personal_review=(reply.get("personal_plan") or {}).get("id"),
            external_text=reply.get("kind") == "public_page",
            display_only=quote or (clarification and bool(reply.get("error"))),
        )

    def write_pair(
        self,
        stamp,
        principal,
        chat,
        key,
        question,
        answer,
        language,
        *,
        spoken=False,
        turn_work=None,
        browser_proposal=None,
        hotel_review=None,
        site_review=None,
        flight_review=None,
        shop_review=None,
        trip_review=None,
        personal_review=None,
        external_text=False,
        display_only=False,
    ):
        if (
            not stamp
            or not chat
            or getattr(chat, "owner", None) != self.runtime.voice.conversations.owner(principal)
            or (chat.home_generation is not None and chat.home_generation != stamp[0])
        ):
            return None
        with self.store.connection(write=True) as db:
            state = self._state(db)
            if (
                not state["save_text_history"]
                or stamp != (state["generation"], state["epoch"])
                or (spoken and not state["save_voice_transcripts"])
                or not self.store.session_valid(principal["session"], db)
                or self.store.settings(db)["hide_private"]
            ):
                return None
            ref = site_review or personal_review or trip_review or browser_proposal or hotel_review or flight_review or shop_review
            kind = ("site_search" if site_review else "personal_plan" if personal_review else "trip_plan" if trip_review else "browser_research" if browser_proposal else "hotel_checkout" if hotel_review
                    else "live_flight_checkout" if flight_review else "shopping_order" if shop_review else None)
            thread = state["thread"]
            ids = [fingerprint(["home", key, role]) for role in ("user", "assistant")]
            if db.execute("SELECT 1 FROM conversation_messages WHERE id=?", (ids[0],)).fetchone():
                if spoken:
                    # Late, delivered caption fragments may complete a previously displayed pair.
                    for ident, content in zip(ids, (question, answer)):
                        db.execute(
                            "UPDATE conversation_messages SET content=? WHERE id=? AND conversation_id=? AND context_allowed=1",
                            (content[:8000], ident, thread),
                        )
                    if ref:
                        db.execute(
                            """UPDATE conversation_messages SET proposal_id=?,proposal_kind=?
                               WHERE id=? AND conversation_id=? AND proposal_kind IS NULL""",
                            (ref, kind, ids[1], thread),
                        )
                return ids
            now = iso(self.store.clock())
            if not thread:
                if db.execute("SELECT COUNT(*) FROM conversations").fetchone()[0] >= 30:
                    return None
                thread = uuid4().hex
                title = " ".join(question.split())[:80]
                db.execute(
                    "INSERT INTO conversations VALUES(?,?,?,1,?,?)",
                    (thread, title, language, now, now),
                )
                db.execute("UPDATE home_conversation SET thread=? WHERE id=1", (thread,))
            for ident, role, body in zip(ids, ("user", "assistant"), (question, answer)):
                db.execute(
                    """INSERT INTO conversation_messages
                    (id,conversation_id,role,content,created_at,mode,context_allowed,proposal_id,proposal_kind) VALUES(?,?,?,?,?,?,?,?,?)""",
                    (
                        ident,
                        thread,
                        role,
                        body[:8000],
                        now,
                        "voice_transcript"
                        if spoken
                        else "public_page"
                        if external_text
                        else "ordinary_text",
                        int(not (browser_proposal or external_text or display_only)),
                        ref if role == "assistant" else None,
                        kind if role == "assistant" else None,
                    ),
                )
            if turn_work is not None:
                db.execute(
                    "INSERT INTO home_turn_activity VALUES(?,?)", (ids[1], json.dumps(turn_work))
                )
            db.execute(
                "UPDATE conversations SET updated_at=?,version=version+1 WHERE id=?", (now, thread)
            )
            self.store.bump(db)
        chat.home_generation = stamp[0]
        return ids

    def previous_turn(self, principal, key, stamp):
        ids = [fingerprint(["home", key, role]) for role in ("user", "assistant")]
        with self.store.connection() as db:
            self.runtime.personal_context.require_owner_transaction(db, principal)
            state = self._state(db)
            if not state["save_text_history"] or (state["generation"], state["epoch"]) != stamp:
                return None
            row = db.execute(
                """SELECT m.created_at,a.work FROM conversation_messages m
                   JOIN home_turn_activity a ON a.message_id=m.id
                   WHERE m.id=? AND m.conversation_id=?""",
                (ids[1], state["thread"]),
            ).fetchone()
        if row:
            return {
                "history_ids": ids,
                "history_at": row["created_at"],
                "turn_work": json.loads(row["work"]),
            }
        return None

    def view(self, principal, before=None):
        with self.store.connection() as db:
            self.runtime.personal_context.require_owner_transaction(db, principal)
            state = self._state(db)
            thread = state["thread"] if state["save_text_history"] else None
            owner = sha256(principal["session"].encode()).hexdigest()
            rows = db.execute(
                """SELECT m.id,m.role,m.content AS body,m.created_at AS at,m.proposal_id,m.proposal_kind,
                          a.work,j.id AS job_id,h.chat AS hotel_chat,f.chat AS flight_chat,s.chat AS shop_chat,
                          site.chat AS site_chat
                   FROM conversation_messages m LEFT JOIN home_turn_activity a ON a.message_id=m.id
                   LEFT JOIN operations op ON m.proposal_kind='browser_research'
                        AND op.id='browser-research/prepare/' || m.proposal_id
                   LEFT JOIN computer_jobs j ON j.id=json_extract(op.response,'$.job.id')
                        AND json_extract(j.request,'$.session_hash')=?
                   LEFT JOIN sandbox_hotel_checkouts h ON m.proposal_kind='hotel_checkout'
                        AND h.id=m.proposal_id AND h.owner=? AND h.chat!=''
                   LEFT JOIN site_offer_reviews site ON m.proposal_kind='site_search'
                        AND site.id=m.proposal_id AND site.owner=? AND site.chat!=''
                        AND json_extract(site.data,'$.task_id') IS NULL
                        AND json_extract(site.data,'$.epoch')=(SELECT epoch FROM personal_settings WHERE id=1)
                   LEFT JOIN live_flight_checkouts f ON m.proposal_kind='live_flight_checkout'
                        AND f.id=m.proposal_id AND f.owner=? AND f.chat!=''
                        AND json_extract(f.data,'$.active')=1 AND json_extract(f.data,'$.task_id') IS NULL
                   LEFT JOIN sandbox_shop_orders s ON m.proposal_kind='shopping_order'
                        AND s.id=m.proposal_id AND s.owner=? AND s.chat!=''
                        AND json_extract(s.data,'$.task_id') IS NULL
                   WHERE m.conversation_id=? AND (? IS NULL OR m.rowid <
                     (SELECT rowid FROM conversation_messages WHERE conversation_id=? AND id=?))
                   ORDER BY m.rowid DESC LIMIT 41""",
                (owner, owner, owner, owner, owner, thread, before, thread, before),
            ).fetchall()
        turns = []
        for raw in reversed(rows[:40]):
            row = dict(raw)
            if work := row.pop("work"):
                row["turn_work"] = json.loads(work)
            ref = row.pop("proposal_id")
            kind = row.pop("proposal_kind")
            hotel_chat = row.pop("hotel_chat")
            site_chat = row.pop("site_chat")
            flight_chat = row.pop("flight_chat")
            shop_chat = row.pop("shop_chat")
            if ref and kind == "browser_research":
                row["browserProposal"] = ref
            elif ref and site_chat and kind == "site_search":
                row["siteReview"] = {"id": ref, "chat": site_chat}
            elif ref and hotel_chat and kind == "hotel_checkout":
                row["hotelReview"] = {"id": ref, "chat": hotel_chat}
            elif ref and flight_chat and kind == "live_flight_checkout":
                row["flightReview"] = {"id": ref, "chat": flight_chat}
                row["kind"] = kind
            elif ref and shop_chat and kind == "shopping_order":
                row.update(orderKey="shop/" + ref, commerceChat=shop_chat, kind=kind)
            elif ref and kind=="personal_plan":
                zh=any("\u4e00" <= ch <= "\u9fff" for ch in row["body"])
                if plan := self.runtime.personal_plans.history(ref, principal, zh):
                    row.update(personalPlan=plan, kind=kind)
            elif ref and kind=="trip_plan":
                zh=any("\u4e00" <= ch <= "\u9fff" for ch in row["body"])
                if plan := self.runtime.trip_plans.history(ref,principal,zh):
                    row.update(tripPlan=plan,kind=kind)
                else:
                    row["body"]=("历史方案，需重新查价。 " if zh else "Past itinerary. Recheck prices. ")+row["body"]
            if job := row.pop("job_id"):
                row["jobId"] = job
            turns.append(row)
        return {
            "enabled": bool(state["save_text_history"]),
            "generation": state["generation"],
            "live_id": self.live_id(principal, state["generation"])
            if state["save_text_history"]
            else None,
            "turns": turns,
            "older_cursor": turns[0]["id"] if len(rows) > 40 else None,
        }

    def live_id(self, principal, generation):
        chats = self.runtime.voice.conversations
        with chats.lock:
            chats.prune()
            current = max(
                (
                    c
                    for c in chats.entries.values()
                    if c.owner == chats.owner(principal)
                    and c.task_id is None
                    and c.home_generation == generation
                ),
                key=lambda c: c.touched,
                default=None,
            )
            return current.id if current else None

    def start_new(self, principal, generation, key):
        def apply(db):
            self.runtime.personal_context.require_owner_transaction(db, principal)
            state = self._state(db)
            if state["generation"] != generation:
                raise DomainError("VERSION_CONFLICT", 409)
            db.execute(
                "UPDATE home_conversation SET generation=generation+1,thread=NULL WHERE id=1"
            )
            return {"generation": generation + 1}

        return self.runtime.personal_context.operation(
            key, {"kind": "new_home_conversation", "generation": generation}, apply
        )

    def archive_live(self, db, chat):
        if not chat or chat.task_id or chat.home_generation is None:
            return False
        return bool(
            db.execute(
                """UPDATE home_conversation SET generation=generation+1,thread=NULL
            WHERE id=1 AND generation=? AND thread IS NOT NULL""",
                (chat.home_generation,),
            ).rowcount
        )

    def _permitted_thread(self, db, kind):
        state = self._state(db)
        settings = self.runtime.personal_context.settings(db)
        allowed = any(
            d["kind"] == kind and d["id"] in settings["approved_destinations"]
            for d in settings["destinations"]
        )
        if (
            not (
                state["save_text_history"]
                and state["thread"]
                and allowed
                and settings["use_text_history_in_ai"]
            )
            or self.store.settings(db)["hide_private"]
        ):
            return None
        return state["thread"]

    def permitted(self, db, kind):
        thread = self._permitted_thread(db, kind)
        return self.runtime.conversations.context(db, thread) if thread else []

    def user_statements(self, db, kind, limit, *, before=None):
        thread = self._permitted_thread(db, kind)
        return db.execute(
            """SELECT id,created_at,content FROM conversation_messages
               WHERE conversation_id=? AND role='user' AND context_allowed=1
               AND (? IS NULL OR created_at<=?)
               ORDER BY rowid DESC LIMIT ?""",
            (thread, before, before, limit),
        )

    def matching(self, db, kind, topic):
        """Search only this saved conversation's eligible owner statements."""
        common = {
            "the",
            "and",
            "was",
            "what",
            "were",
            "that",
            "with",
            "from",
            "this",
            "please",
            "about",
            "之前",
            "说过",
            "我们",
            "记得",
            "什么",
        }
        anchors = {t for t in tokens(topic) if len(t) >= (3 if t.isascii() else 2)} - common
        if not anchors:
            return []
        candidates = []
        for row in self.user_statements(db, kind, 100):
            if anchors.intersection(tokens(row["content"])):
                candidates.append(
                    {
                        "text": row["content"],
                        "time": row["created_at"],
                        "id": row["id"],
                        "payload": {
                            "role": "user",
                            "content": row["content"][:350],
                            "at": row["created_at"],
                        },
                    }
                )
        return rank_rows(topic, candidates, limit=3)

    def provider_turns(self, principal, kind):
        if not principal or principal.get("kind") != "owner" or not principal.get("session"):
            return []
        with self.store.connection() as db:
            if not self.store.session_valid(principal["session"], db):
                return []
            return [
                {"role": m["role"], "body": m["content"][:500]}
                for m in reversed(self.permitted(db, kind))
            ]

    def recall_for_question(self, principal, topic):
        if not principal or principal.get("kind") != "owner" or not principal.get("session"):
            return []
        with self.store.connection() as db:
            if not self.store.session_valid(principal["session"], db):
                return []
            return self.matching(db, "text", topic)


class SpokenHomeTurns:
    """Collect only captions actually released to the owner, never audio or raw provider events."""

    def __init__(self, history, principal, chat, session, language):
        self.history, self.principal, self.chat = history, principal, chat
        self.session, self.language = session, language
        self.stamp = history.stamp(principal, spoken=True) if chat and not chat.task_id else None
        self.groups = {}
        self.changed = set()
        self.interrupted_through = -1

    def delivered(self, event):
        if not self.stamp:
            return
        if event["type"] in {"interrupted", "error"}:
            self.interrupted_through = max(self.changed, default=self.interrupted_through)
            for group in self.changed:
                self.groups.pop(group, None)
            self.changed.clear()
        elif event["type"] in {"site_review", "hotel_checkout", "flight_checkout", "shopping_checkout", "trip_plan", "personal_plan"}:
            group = event.get("caption_group")
            source, reference = {
                "personal_plan": ("personal_plan","personal_review"),
                "trip_plan": ("trip_plan","trip_review"),
                "hotel_checkout": ("hotel_checkout", "hotel_review"),
                "site_review": ("site_review", "site_review"),
                "flight_checkout": ("live_flight_checkout", "flight_review"),
                "shopping_checkout": ("shopping_order", "shop_review"),
            }[event["type"]]
            review = (event.get(source) or {}).get("id")
            if type(group) is int and group in self.groups and isinstance(review, str):
                self.groups[group][reference] = review
                self.changed.add(group)
        elif event["type"] == "transcript":
            group, role, text = event.get("caption_group"), event.get("role"), event.get("text")
            if (
                type(group) is not int
                or group <= self.interrupted_through
                or role not in ("user", "assistant")
                or not isinstance(text, str)
            ):
                return
            pair = self.groups.setdefault(group, {"user": "", "assistant": ""})
            pair[role] = (
                text if event.get("caption_replace") or event.get("final") else pair[role] + text
            )[:8000]
            self.changed.add(group)
            if len(self.groups) > 40:
                retired = min(self.groups)
                del self.groups[retired]
                self.changed.discard(retired)
        elif event["type"] == "turn_complete":
            saved = []
            for group in sorted(self.changed):
                pair = self.groups[group]
                if pair["user"].strip() and pair["assistant"].strip():
                    ids = self.history.write_pair(
                        self.stamp,
                        self.principal,
                        self.chat,
                        f"voice/{self.session}/{group}",
                        pair["user"],
                        pair["assistant"],
                        self.language,
                        spoken=True,
                        hotel_review=pair.get("hotel_review"),
                        site_review=pair.get("site_review"),
                        flight_review=pair.get("flight_review"),
                        shop_review=pair.get("shop_review"),
                        trip_review=pair.get("trip_review"),
                        personal_review=pair.get("personal_review"),
                        display_only=bool(pair.get("personal_review") or pair.get("site_review")),
                        turn_work=event.get("turn_work")
                        if group == event.get("caption_group")
                        else None,
                    )
                    if ids:
                        saved.append({"caption_group": group, "history_ids": ids})
            self.changed.clear()
            return saved
